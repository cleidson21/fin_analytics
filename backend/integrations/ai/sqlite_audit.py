"""Synthetic-only transactional audit store; never opens operational SQLite."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
from dataclasses import fields, is_dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from uuid import uuid4

from backend.application.ai_runtime.audit import (
    AIAuditEvent, AuditStage, AuditError, AuditFallback, AuditToolExecution,
    PseudonymousScopeIdentity,
)
from backend.application.ai_runtime.contracts import (
    CostUsage, LatencyUsage, PolicyVersion, TokenUsage, ValidationSummary, require_identifier,
)
from backend.application.ports.ai_audit_telemetry import (
    AIAuditSink, AuditGuarantee, DurableAuditReceipt,
)
from backend.application.services.ai_audit_telemetry import (
    AuditEmissionErrorCode, RequiredAuditError,
)
from backend.database.disposable import require_disposable_sqlite_path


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


class SQLiteDemoAuditSink(AIAuditSink):
    """Explicit disposable prototype with per-record key IDs and no purge/replay.

    No connection remains open between calls. All writers serialize through
    SQLite; each append verifies the prior state inside the write transaction.
    The key ring must retain all historical keys. Reopening never initializes a
    missing store: creation requires exclusive create=True.
    """

    def __init__(self, path: Path, *, keys: dict[str, bytes], active_key_id: str,
                 create: bool = False) -> None:
        self._path = Path(path)
        self._active = active_key_id
        try:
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

    def _validate_path(self) -> None:
        require_disposable_sqlite_path(self._path, allow_memory=False)

    def _connect(self):
        self._validate_path()
        # mode=rw forbids silent recreation after deletion.
        connection = sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True,
                                     timeout=1, isolation_level=None)
        try:
            connection.execute("PRAGMA synchronous=FULL")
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

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("CREATE TABLE header (id INTEGER PRIMARY KEY CHECK(id=1), "
                               "store_id TEXT NOT NULL, key_id TEXT NOT NULL, genesis TEXT NOT NULL, "
                               "head_seq INTEGER NOT NULL, head_mac TEXT NOT NULL, seal TEXT NOT NULL)")
            connection.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, event_id TEXT UNIQUE NOT NULL, "
                               "request_id TEXT NOT NULL, stage TEXT NOT NULL, key_id TEXT NOT NULL, "
                               "previous TEXT NOT NULL, payload TEXT NOT NULL, mac TEXT NOT NULL, "
                               "UNIQUE(request_id, stage))")
            store_id = uuid4().hex
            genesis = self._mac(self._active, "genesis", [store_id])
            seal = self._mac(self._active, "head", [store_id, 0, genesis])
            connection.execute("INSERT INTO header VALUES (1,?,?,?,?,?,?)",
                               (store_id, self._active, genesis, 0, genesis, seal))
            self._commit(connection)
        finally:
            connection.close()

    def _commit(self, connection) -> None:
        connection.commit()

    def _verified_rows(self, connection):
        if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError
        headers = connection.execute("SELECT store_id,key_id,genesis,head_seq,head_mac,seal FROM header").fetchall()
        if len(headers) != 1:
            raise ValueError
        store_id, key_id, genesis, head_seq, head_mac, seal = headers[0]
        if not hmac.compare_digest(genesis, self._mac(key_id, "genesis", [store_id])):
            raise ValueError
        # Head uses the creation key so active-key rotation preserves genesis.
        if not hmac.compare_digest(seal, self._mac(key_id, "head", [store_id, head_seq, head_mac])):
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
            connection = self._connect()
            try:
                connection.execute("BEGIN")
                return self._verified_rows(connection)[2]
            finally:
                connection.close()
        except Exception:
            raise _safe_error() from None

    def emit(self, event: AIAuditEvent) -> None:
        self.record_confirmed(event)

    def record_confirmed(self, event: AIAuditEvent) -> DurableAuditReceipt:
        try:
            if type(event) is not AIAuditEvent:
                raise TypeError
            if not re.fullmatch(r"scope\.hmac-sha256\.[a-f0-9]{64}", event.scope.scope_id):
                raise ValueError
            payload = _json(_canonical(event))
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                header, _, _ = self._verified_rows(connection)
                store_id, creation_key, _, head_seq, previous, _ = header
                seq = head_seq + 1
                values = (seq, event.event_id, event.request_id, event.stage.value,
                          self._active, previous, payload)
                mac = self._mac(self._active, "event", [store_id, *values])
                connection.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?)", (*values, mac))
                connection.execute("UPDATE header SET head_seq=?,head_mac=?,seal=? WHERE id=1",
                                   (seq, mac, self._mac(creation_key, "head", [store_id, seq, mac])))
                self._verified_rows(connection)  # Enforce lifecycle before committing.
                self._commit(connection)
            finally:
                connection.close()  # Uncommitted transactions roll back atomically.
            self._confirm(event, seq, mac, payload)
            return DurableAuditReceipt(event.event_id, event.request_id, event.stage, seq, mac)
        except Exception:
            raise _safe_error() from None

    def _confirm(self, event, sequence, mac, payload) -> None:
        connection = self._connect()
        try:
            connection.execute("BEGIN")
            _, rows, _ = self._verified_rows(connection)
            row = rows[sequence - 1]
            if (row[1], row[6], row[7]) != (event.event_id, payload, mac):
                raise ValueError
        finally:
            connection.close()
