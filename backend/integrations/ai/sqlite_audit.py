"""Synthetic-only transactional audit store; never opens operational SQLite."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
from contextlib import ExitStack
from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Mapping
from uuid import uuid4

from backend.application.ai_runtime.audit import (
    AIAuditEvent, AuditStage, AuditError, AuditFallback, AuditToolExecution,
    PseudonymousScopeIdentity,
)
from backend.application.ai_runtime.contracts import (
    CanonicalValue, CostUsage, LatencyUsage, PolicyVersion, TokenUsage, ValidationSummary,
    freeze_canonical_value, require_identifier,
)
from backend.application.ports.ai_audit_telemetry import (
    AIAuditSink, AuditGuarantee, DurableAuditReceipt,
)
from backend.application.services.ai_audit_telemetry import (
    AuditEmissionErrorCode, RequiredAuditError,
)
from backend.database.disposable import require_disposable_sqlite_path
from backend.integrations.ai.audit_configuration import PrivateAuditConfiguration
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.audit_capacity import (
    MAX_EVENT_BYTES, CapacityDiagnostic, CapacityState, RetentionDiagnostic,
    admission, calendar_anniversary, growth_pages, measure,
)

AUDIT_SCHEMA_OBJECTS = frozenset({('table', 'header'), ('table', 'events'),
    ('index', 'sqlite_autoindex_events_1'), ('index', 'sqlite_autoindex_events_2')})


def _safe_error() -> RequiredAuditError:
    return RequiredAuditError(AuditEmissionErrorCode.REQUIRED_AUDIT_EMISSION_FAILED)


def _canonical(value):
    # Called only on the exact, closed audit-event dataclass, never on requests.
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (datetime, Decimal)):
        return value.isoformat() if isinstance(value, datetime) else str(value)
    if is_dataclass(value):
        if type(value) not in {
            AIAuditEvent, AuditError, AuditFallback, AuditToolExecution,
            PseudonymousScopeIdentity, CostUsage, LatencyUsage, PolicyVersion,
            TokenUsage, ValidationSummary,
        }:
            raise TypeError("Unsupported audit contract extension.")
        return {field.name: _canonical(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, tuple):
        return [_canonical(item) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("Unsupported audit metadata.")


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


@dataclass(frozen=True)
class VerifiedAuditRecord:
    sequence: int
    key_id: str
    chain_mac: str
    metadata: Mapping[str, CanonicalValue]


@dataclass(frozen=True)
class AuditInspection:
    records: tuple[VerifiedAuditRecord, ...]
    unresolved_request_ids: tuple[str, ...]


@dataclass(frozen=True)
class AuditChainSnapshot:
    store_id: str
    chain_id: str
    sequence: int
    chain_mac: str
    key_id: str
    chain_keys: tuple[str, ...]
    scope_keys: tuple[str, ...]
    prefix_macs: tuple[str, ...]
    unresolved_count: int

    def point(self):
        return {name: getattr(self, name) for name in ('store_id', 'chain_id', 'sequence', 'chain_mac', 'key_id')}


class _StorageConnection(sqlite3.Connection):
    """Keep validated native directory/database handles until SQLite is closed."""

    storage_stack = None
    storage_lease = None

    def close(self):
        try:
            super().close()
        finally:
            stack, self.storage_stack = self.storage_stack, None
            if stack is not None:
                stack.close()


class SQLiteDemoAuditSink(AIAuditSink):
    """Explicit disposable prototype with per-record key IDs and no purge/replay.

    No connection remains open between calls. All writers serialize through
    SQLite; each append verifies the prior state inside the write transaction.
    The key ring must retain all historical keys. Reopening never initializes a
    missing store: creation requires exclusive create=True.
    """

    _admitted_storage_type: type = DisposableAuditStorage

    def __init__(self, path: Path, *, keys: dict[str, bytes] | None = None,
                 active_key_id: str | None = None, create: bool = False,
                 configuration: PrivateAuditConfiguration | None = None,
                 storage: DisposableAuditStorage | None = None, preservation=None) -> None:
        self._path = Path(path)
        self._configuration = configuration
        self._storage = storage
        self._policy = None
        self.last_capacity_diagnostic = None
        self.preservation = preservation
        try:
            if configuration is not None:
                if type(configuration) is not PrivateAuditConfiguration:
                    raise ValueError
                self._policy = configuration.storage_policy
            if self._policy is not None and storage is None:
                raise ValueError
            if preservation is not None:
                from backend.integrations.ai.audit_preservation import AuditPreservation
                if type(preservation) is not AuditPreservation or self._policy is None or create:
                    raise ValueError
                preservation.check_separation(storage)
            if storage is not None:
                if type(storage) is not self._admitted_storage_type or self._path != storage.path:
                    raise ValueError
                if configuration is not None and not configuration.path.is_relative_to(storage.key_directory):
                    raise ValueError
                storage.validate()
            if configuration is not None:
                if type(configuration) is not PrivateAuditConfiguration or keys is not None or active_key_id is not None:
                    raise ValueError
                configuration.assert_current()
                keys = configuration.chain_keys
                active_key_id = configuration.active_chain_key_id
            self._active = active_key_id
            self._keys = dict(keys)
            require_identifier(active_key_id, "active_key_id")
            if not keys or active_key_id not in keys:
                raise ValueError
            for key_id, key in keys.items():
                require_identifier(key_id, "key_id")
                if type(key) is not bytes or len(key) < 32:
                    raise ValueError
            self._validate_path()
            if create:
                # Never modify or initialize a preexisting file/schema.
                with ExitStack() as stack:
                    if storage is not None:
                        stack.enter_context(storage.hold())
                    with self._path.open("xb"):
                        pass
                    self._initialize()
            elif not self._path.is_file():
                raise ValueError
            self.verify()
        except Exception:
            raise _safe_error() from None

    @property
    def guarantee(self) -> AuditGuarantee:
        return AuditGuarantee.DURABLE

    @property
    def retention_days(self) -> int | None:
        """Configured isolated policy only; no expiration or deletion is executed."""
        return self._configuration.retention_days if self._configuration is not None else None

    def _validate_path(self) -> None:
        require_disposable_sqlite_path(self._path, allow_memory=False)

    def _connect(self, *, read_only: bool = False):
        if self._configuration is not None:
            self._configuration.assert_current()
        self._validate_path()
        stack = ExitStack()
        try:
            lease = stack.enter_context(self._storage.hold()) if self._storage is not None else None
            if self.preservation is not None and self._path.with_name(self._path.name + '-journal').exists():
                raise _safe_error()
            # mode=rw forbids silent recreation after deletion.
            connection = sqlite3.connect(
                self._path.as_uri() + ("?mode=ro" if read_only else "?mode=rw"), uri=True,
                timeout=1, isolation_level=None, factory=_StorageConnection)
        except BaseException:
            stack.close()
            raise
        connection.storage_stack, connection.storage_lease = stack, lease
        try:
            if lease is not None:
                connection.execute("PRAGMA temp_store=MEMORY")
            if read_only:
                connection.execute("PRAGMA query_only=ON")
            else:
                connection.execute("PRAGMA synchronous=FULL")
                if connection.execute("PRAGMA synchronous").fetchone()[0] != 2:
                    raise ValueError
            if connection.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                raise ValueError
            return connection
        except BaseException:
            connection.close()
            raise

    def _mac(self, key_id: str, domain: str, material) -> str:
        return hmac.new(self._keys[key_id],
                        ("finanalytics.demo-audit.v1/" + domain + "\x00" + _json(material)).encode(),
                        hashlib.sha256).hexdigest()

    def _seal_head(self, store_id, sequence, chain_mac) -> str:
        return _json({"key_id": self._active, "mac": self._mac(
            self._active, "head", [store_id, sequence, chain_mac, self._active],
        )})

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._admit_write(connection, pending_results=0)
            connection.execute("CREATE TABLE header (id INTEGER PRIMARY KEY CHECK(id=1), "
                               "store_id TEXT NOT NULL, key_id TEXT NOT NULL, genesis TEXT NOT NULL, "
                               "head_seq INTEGER NOT NULL, head_mac TEXT NOT NULL, seal TEXT NOT NULL)")
            connection.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, event_id TEXT UNIQUE NOT NULL, "
                               "request_id TEXT NOT NULL, stage TEXT NOT NULL, key_id TEXT NOT NULL, "
                               "previous TEXT NOT NULL, payload TEXT NOT NULL, mac TEXT NOT NULL, "
                               "UNIQUE(request_id, stage))")
            store_id = uuid4().hex
            genesis = self._mac(self._active, "genesis", [store_id])
            seal = self._seal_head(store_id, 0, genesis)
            connection.execute("INSERT INTO header VALUES (1,?,?,?,?,?,?)",
                               (store_id, self._active, genesis, 0, genesis, seal))
            self._commit(connection)
        finally:
            connection.close()

    def _commit(self, connection) -> None:
        if self._configuration is not None:
            self._configuration.assert_current()
        if connection.storage_lease is not None:
            connection.storage_lease.check()
        if self._policy is not None:
            self._capacity(connection, pending_results=connection.p4_pending_results, current_writes=0)
        connection.commit()
        if connection.storage_lease is not None:
            connection.storage_lease.check()
        if self._policy is not None:
            self._capacity(connection, pending_results=connection.p4_pending_results, current_writes=0)

    def _capacity(self, connection, *, pending_results, current_writes=1, refuse_blocked=True):
        try:
            snapshot = measure(connection, self._policy)
            diagnostic = admission(snapshot, self._policy,
                page_size=connection.execute('PRAGMA page_size').fetchone()[0],
                pending_results=pending_results, current_writes=current_writes)
            self.last_capacity_diagnostic = diagnostic
            if diagnostic.state is CapacityState.BLOCKED and refuse_blocked:
                raise _safe_error()
            return diagnostic
        except RequiredAuditError:
            raise
        except Exception:
            self.last_capacity_diagnostic = self._unavailable_capacity()
            raise _safe_error() from None

    def _unavailable_capacity(self):
        return CapacityDiagnostic(datetime.now(timezone.utc), self._policy.capacity_bytes,
                                  CapacityState.UNAVAILABLE, 'STORAGE_UNVERIFIABLE')

    def _admit_write(self, connection, *, pending_results):
        if self._policy is None:
            return
        self._capacity(connection, pending_results=pending_results)
        pages = connection.execute('PRAGMA page_count').fetchone()[0]
        page_size = connection.execute('PRAGMA page_size').fetchone()[0]
        maximum = pages + growth_pages(page_size, self._policy.capacity_bytes)
        if connection.execute(f'PRAGMA max_page_count={maximum}').fetchone()[0] != maximum:
            raise _safe_error()
        connection.p4_pending_results = pending_results

    def capacity_diagnostic(self) -> CapacityDiagnostic:
        """Local metadata-only observation. Failed measurement never grants admission."""
        if self._policy is None:
            raise _safe_error()
        self.last_capacity_diagnostic = None
        try:
            connection = self._connect(read_only=True)
            try:
                connection.execute('BEGIN')
                _, _, unresolved = self._verified_rows(connection)
                return self._capacity(connection, pending_results=len(unresolved), current_writes=0, refuse_blocked=False)
            finally:
                connection.close()
        except Exception:
            diagnostic = self._unavailable_capacity()
            self.last_capacity_diagnostic = diagnostic
            return diagnostic

    def retention_diagnostic(self, *, as_of: datetime) -> RetentionDiagnostic:
        """Calendar anniversaries signal review. Historical records and keys stay intact."""
        if self._policy is None or type(as_of) is not datetime or as_of.utcoffset() != timedelta(0):
            raise _safe_error()
        inspection = self.inspect()
        completed = (datetime.fromisoformat(record.metadata['completed_at']) for record in inspection.records)
        overdue = sum(value.year <= as_of.year - 2 and calendar_anniversary(value) < as_of
                      for value in completed)
        return RetentionDiagnostic(as_of, self._policy.retention_months, len(inspection.records),
                                   overdue, len(self._keys))

    def _verified_rows(self, connection):
        if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError
        headers = connection.execute("SELECT store_id,key_id,genesis,head_seq,head_mac,seal FROM header").fetchall()
        if len(headers) != 1:
            raise ValueError
        store_id, key_id, genesis, head_seq, head_mac, seal = headers[0]
        if not hmac.compare_digest(genesis, self._mac(key_id, "genesis", [store_id])):
            raise ValueError
        # Genesis retains its creation key. New heads use only the active key;
        # historical VERIFY_ONLY keys must never sign new data after rotation.
        # CF's original bare-MAC seal remains readable without a schema migration.
        if re.fullmatch(r"[a-f0-9]{64}", seal):
            signature = seal
            expected_seal = self._mac(key_id, "head", [store_id, head_seq, head_mac])
        else:
            head = json.loads(seal)
            if type(head) is not dict or set(head) != {"key_id", "mac"}:
                raise ValueError
            signature = head["mac"]
            expected_seal = self._mac(head["key_id"], "head", [store_id, head_seq, head_mac, head["key_id"]])
        if not hmac.compare_digest(signature, expected_seal):
            raise ValueError
        rows = connection.execute("SELECT seq,event_id,request_id,stage,key_id,previous,payload,mac FROM events ORDER BY seq").fetchall()
        previous = genesis
        intentions = {}
        seen_events = set()
        seen_stages = set()
        for expected, row in enumerate(rows, 1):
            seq, event_id, request_id, stage, record_key, prior, payload, mac = row
            if seq != expected or prior != previous or stage not in {s.value for s in AuditStage}:
                raise ValueError
            if event_id in seen_events or (request_id, stage) in seen_stages:
                raise ValueError
            seen_events.add(event_id)
            seen_stages.add((request_id, stage))
            if not hmac.compare_digest(mac, self._mac(record_key, "event", [store_id, *row[:-1]])):
                raise ValueError
            data = json.loads(payload)
            if self._configuration is not None and data["scope"]["key_id"] not in self._configuration.scope_keys:
                raise ValueError
            if (data["event_id"], data["request_id"], data["stage"]) != (event_id, request_id, stage):
                raise ValueError
            identity = tuple(data[name] for name in (
                "scope", "correlation_id", "provider_id", "model_id", "task_kind", "task_version",
                "execution_mode", "policy_versions", "output_schema_id", "output_schema_version",
                "authorized_tool_ids", "technical_reference_ids", "started_at",
            ))
            if stage == AuditStage.INTENT.value:
                intentions[request_id] = identity
            elif intentions.pop(request_id, None) != identity:
                raise ValueError
            previous = mac
        if head_seq != len(rows) or head_mac != previous:
            raise ValueError
        return headers[0], rows, tuple(intentions)

    def verify(self) -> tuple[str, ...]:
        """Verify entire store and return unresolved request IDs; never replay."""
        try:
            connection = self._connect(read_only=True)
            try:
                connection.execute("BEGIN")
                header, rows, unresolved = self._verified_rows(connection)
                if self.preservation is not None:
                    self.preservation.require_verified(self._snapshot(header, rows, unresolved))
                return unresolved
            finally:
                connection.close()
        except Exception:
            raise _safe_error() from None

    def _snapshot(self, header, rows, unresolved):
        store_id, genesis_key, genesis, sequence, chain_mac, seal = header
        head_key = genesis_key if re.fullmatch(r'[a-f0-9]{64}', seal) else json.loads(seal)['key_id']
        return AuditChainSnapshot(store_id, genesis, sequence, chain_mac, head_key,
            tuple(sorted({genesis_key, head_key, *(row[4] for row in rows)})),
            tuple(sorted({json.loads(row[6])['scope']['key_id'] for row in rows})),
            (genesis, *(row[7] for row in rows)), len(unresolved))

    def chain_snapshot(self) -> AuditChainSnapshot:
        """Raw HMAC-verified evidence for diagnosis, including contained P5 states."""
        try:
            connection = self._connect(read_only=True)
            try:
                connection.execute('BEGIN')
                return self._snapshot(*self._verified_rows(connection))
            finally:
                connection.close()
        except Exception:
            raise _safe_error() from None

    def inspect(self) -> AuditInspection:
        """Verify and expose immutable allowlisted metadata in one read-only snapshot."""
        try:
            connection = self._connect(read_only=True)
            try:
                connection.execute("BEGIN")
                _, rows, unresolved = self._verified_rows(connection)
                return AuditInspection(tuple(
                    VerifiedAuditRecord(row[0], row[4], row[7],
                                        freeze_canonical_value(json.loads(row[6]), "audit_metadata"))
                    for row in rows
                ), unresolved)
            finally:
                connection.close()
        except Exception:
            raise _safe_error() from None

    def emit(self, event: AIAuditEvent) -> None:
        self.record_confirmed(event)

    def record_confirmed(self, event: AIAuditEvent) -> DurableAuditReceipt:
        try:
            with ExitStack() as stack:
                if self.preservation is not None:
                    stack.enter_context(self._storage.hold())
                return self._record_confirmed(event)
        except Exception:
            raise _safe_error() from None

    def _record_confirmed(self, event: AIAuditEvent) -> DurableAuditReceipt:
        if self._policy is not None:
            self.last_capacity_diagnostic = self._unavailable_capacity()
        try:
            if type(event) is not AIAuditEvent:
                raise TypeError
            if not re.fullmatch(r"scope\.hmac-sha256\.[a-f0-9]{64}", event.scope.scope_id):
                raise ValueError
            payload = _json(_canonical(event))
            if self._policy is not None and len(payload.encode('ascii')) > MAX_EVENT_BYTES:
                self.last_capacity_diagnostic = CapacityDiagnostic(datetime.now(timezone.utc),
                    self._policy.capacity_bytes, CapacityState.BLOCKED, 'EVENT_ENVELOPE_EXCEEDED')
                raise _safe_error()
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                header, _, unresolved = self._verified_rows(connection)
                if self._policy is not None:
                    if set(connection.execute('SELECT type,name FROM sqlite_schema')) != AUDIT_SCHEMA_OBJECTS:
                        raise _safe_error()
                    pending = len(unresolved) + 1
                    if event.stage is AuditStage.RESULT:
                        if event.request_id not in unresolved:
                            raise _safe_error()
                        pending = len(unresolved) - 1
                    self._admit_write(connection, pending_results=pending)
                store_id, _, _, head_seq, previous, _ = header
                seq = head_seq + 1
                values = (seq, event.event_id, event.request_id, event.stage.value,
                          self._active, previous, payload)
                mac = self._mac(self._active, "event", [store_id, *values])
                transition = None
                if self.preservation is not None:
                    before = self._snapshot(header, (), ()) if not head_seq else self._snapshot(*self._verified_rows(connection))
                    self.preservation.require_verified(before)
                    if event.stage is AuditStage.INTENT and unresolved:
                        raise _safe_error()
                    target = dict(before.point(), sequence=seq, chain_mac=mac, key_id=self._active)
                    transition = self.preservation.prepare(before, target)
                connection.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?)", (*values, mac))
                connection.execute("UPDATE header SET head_seq=?,head_mac=?,seal=? WHERE id=1",
                                   (seq, mac, self._seal_head(store_id, seq, mac)))
                self._verified_rows(connection)  # Enforce lifecycle before committing.
                self._commit(connection)
            finally:
                connection.close()  # Uncommitted transactions roll back atomically.
            self._confirm(event, seq, mac, payload)
            if self.preservation is not None:
                self.preservation.finish(transition, self.chain_snapshot())
            return DurableAuditReceipt(event.event_id, event.request_id, event.stage, seq, mac)
        except Exception:
            diagnostic = self.last_capacity_diagnostic
            if self._policy is not None and (diagnostic is None or diagnostic.state is not CapacityState.BLOCKED):
                self.last_capacity_diagnostic = self._unavailable_capacity()
            raise _safe_error() from None

    def _confirm(self, event, sequence, mac, payload) -> None:
        connection = self._connect(read_only=True)
        try:
            connection.execute("BEGIN")
            _, rows, _ = self._verified_rows(connection)
            row = rows[sequence - 1]
            if (row[1], row[6], row[7]) != (event.event_id, payload, mac):
                raise ValueError
            if self._policy is not None:
                self._capacity(connection, pending_results=len(self._verified_rows(connection)[2]), current_writes=0)
        finally:
            connection.close()
