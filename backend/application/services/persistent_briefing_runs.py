"""Persistent, owner-scoped, on-demand deterministic briefing runs.

Reuses IsolatedBriefingRuns period-key semantics and deterministic_intelligence
rendering. Enforces:
- Explicit SQLite schema probing (never auto-mutating operational databases).
- Fail-closed OS kernel execution locks differentiating legitimate contention
  (409 BRIEFING_LOCK_CONTENTION), permission denial (503 BRIEFING_LOCK_PERMISSION_DENIED),
  filesystem errors (503 BRIEFING_LOCK_FILESYSTEM_ERROR), and mechanism unavailability
  (503 BRIEFING_LOCK_MECHANISM_UNAVAILABLE) — never allowing lockless execution on file DBs.
- BEGIN IMMEDIATE locking and conditional UPDATEs (WHERE state = 'RUNNING') against
  concurrent overlap and late finalization.
- Explicit, auditable recovery of proven-abandoned RUNNING rows with durable persistence
  of actor, timestamp, previous state, transition, reason, and abandonment proof inside
  the existing e4b6a2c9d713 table (zero new Alembic heads).
- Full-universe streaming pagination without arbitrary row caps.
"""
from __future__ import annotations

import errno
import json
import os
import threading
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.application.services.deterministic_intelligence import (
    BRIEFING_TYPES,
    render_briefing,
)
from backend.application.services.isolated_briefing_runs import _period_key as _calendar_period_key

if os.name == "nt":
    try:
        import msvcrt as _OS_LOCK_MODULE
    except ImportError:  # pragma: no cover
        _OS_LOCK_MODULE = None
else:
    try:
        import fcntl as _OS_LOCK_MODULE
    except ImportError:  # pragma: no cover
        _OS_LOCK_MODULE = None


TABLE_NAME = "deterministic_briefing_runs"
RECOVERY_FAILURE_CODE = "INTERRUPTED_PROCESS_RECOVERED"
RECOVERY_AUDIT_RECORD_TYPE = "BRIEFING_RECOVERY_AUDIT.v1"

_ACTIVE_RUNS_LOCK = threading.Lock()
_ACTIVE_BRIEFING_RUNS: set[str] = set()

BRIEFING_RUNS_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS deterministic_briefing_runs (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    month TEXT NOT NULL,
    reference_date TEXT NOT NULL,
    period_key TEXT NOT NULL,
    idempotency_key TEXT,
    state TEXT NOT NULL CHECK (state IN ('RUNNING', 'SUCCEEDED', 'FAILED')),
    attempt INTEGER NOT NULL CHECK (attempt >= 1),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    failure_code TEXT,
    coverage TEXT,
    methodology TEXT,
    sources_json TEXT,
    limitations_json TEXT,
    briefing_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_briefing_runs_owner_started
    ON deterministic_briefing_runs (owner_id, started_at DESC);
CREATE INDEX IF NOT EXISTS ix_briefing_runs_owner_kind_period
    ON deterministic_briefing_runs (owner_id, kind, period_key);
CREATE UNIQUE INDEX IF NOT EXISTS ux_briefing_runs_owner_idempotency
    ON deterministic_briefing_runs (owner_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_briefing_runs_one_running
    ON deterministic_briefing_runs (owner_id, kind, period_key)
    WHERE state = 'RUNNING';
"""


class BriefingRunError(Exception):
    def __init__(self, status_code: int, code: str):
        super().__init__(code)
        self.status_code = status_code
        self.code = code


class BriefingLockError(BriefingRunError):
    """Fail-closed lock acquisition error with explicit cause classification."""


def compute_period_key(kind: str, reference_date: date, month: str) -> str:
    """Reuse IsolatedBriefingRuns calendar keys for DAILY/WEEKLY/MONTHLY and month keys for thematic kinds."""
    if kind not in BRIEFING_TYPES:
        raise BriefingRunError(422, "BRIEFING_TYPE_INVALID")
    if kind in {"DAILY", "WEEKLY", "MONTHLY"}:
        if kind == "MONTHLY":
            return month
        return _calendar_period_key(kind, reference_date)
    return month


def require_briefing_runs_schema(db: Session) -> None:
    """Fail closed with 503 if the coordinated Alembic migration has not been applied."""
    exists = db.execute(
        text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:name"),
        {"name": TABLE_NAME},
    ).scalar_one_or_none()
    if exists is None:
        raise BriefingRunError(503, "BRIEFING_RUNS_SCHEMA_PENDING")


def ensure_briefing_runs_table_for_tests(db: Session) -> None:
    """Test-only helper for disposable SQLite databases; never called by HTTP routers."""
    for statement in (s.strip() for s in BRIEFING_RUNS_TABLE_DDL.strip().split(";") if s.strip()):
        db.execute(text(statement))
    db.commit()


def _now_iso(clock: Callable[[], datetime]) -> str:
    return clock().astimezone(timezone.utc).isoformat(timespec="microseconds")


def _safe_json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


def _sqlite_storage_target(db: Session) -> tuple[str, Path | None]:
    """Resolve whether SQLite 'main' is FILE-backed or MEMORY; fail closed on PRAGMA errors."""
    try:
        rows = db.execute(text("PRAGMA database_list")).all()
    except SQLAlchemyError:
        raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE") from None
    for row in rows:
        name = row[1] if len(row) > 1 else None
        raw_path = row[2] if len(row) > 2 else None
        if name == "main":
            if isinstance(raw_path, str) and raw_path.strip() and raw_path != ":memory:":
                return "FILE", Path(raw_path).resolve()
            return "MEMORY", None
    raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")


def _lease_file_path(db_file: Path, run_id: str) -> Path:
    safe_id = "".join(ch for ch in run_id if ch.isalnum() or ch in {"-", "_"})
    if not safe_id:
        raise BriefingLockError(503, "BRIEFING_LOCK_FILESYSTEM_ERROR")
    return db_file.parent / ".briefing_run_leases" / f"{safe_id}.lock"


def _classify_open_error(err: BaseException) -> BriefingLockError:
    if isinstance(err, PermissionError) or getattr(err, "errno", None) in {errno.EACCES, errno.EPERM}:
        return BriefingLockError(503, "BRIEFING_LOCK_PERMISSION_DENIED")
    return BriefingLockError(503, "BRIEFING_LOCK_FILESYSTEM_ERROR")


def _classify_lock_syscall_error(err: BaseException) -> BriefingLockError:
    if isinstance(err, (NotImplementedError, AttributeError)):
        return BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
    err_no = getattr(err, "errno", None)
    win_err = getattr(err, "winerror", None)
    if os.name == "nt":
        # Windows msvcrt.locking(LK_NBLCK) raises PermissionError (EACCES / winerror 33 or 32)
        # or EDEADLK (36) when another handle/process holds the byte-range lock.
        if err_no in {errno.EACCES, errno.EDEADLK} or win_err in {33, 32}:
            return BriefingLockError(409, "BRIEFING_LOCK_CONTENTION")
        if err_no in {errno.ENOSYS, errno.ENOLCK, errno.EINVAL}:
            return BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
        return BriefingLockError(503, "BRIEFING_LOCK_FILESYSTEM_ERROR")
    # POSIX fcntl.flock(LOCK_EX | LOCK_NB)
    if err_no in {errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES}:
        return BriefingLockError(409, "BRIEFING_LOCK_CONTENTION")
    if err_no in {errno.ENOSYS, errno.ENOLCK, getattr(errno, "EOPNOTSUPP", -1), errno.EINVAL}:
        return BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
    return BriefingLockError(503, "BRIEFING_LOCK_FILESYSTEM_ERROR")


def _acquire_os_lock(path: Path) -> int:
    """Acquire a non-blocking exclusive OS kernel lock on *path* or fail closed with BriefingLockError."""
    if _OS_LOCK_MODULE is None:
        raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
    if os.name == "nt" and not hasattr(_OS_LOCK_MODULE, "locking"):
        raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
    if os.name != "nt" and not hasattr(_OS_LOCK_MODULE, "flock"):
        raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    except OSError as err:
        raise _classify_open_error(err) from None

    try:
        if os.name == "nt":
            try:
                if os.fstat(fd).st_size == 0:
                    os.lseek(fd, 0, os.SEEK_SET)
                    os.write(fd, b"1")
                os.lseek(fd, 0, os.SEEK_SET)
            except OSError as err:
                raise _classify_open_error(err) from None
            try:
                _OS_LOCK_MODULE.locking(fd, _OS_LOCK_MODULE.LK_NBLCK, 1)
            except (OSError, NotImplementedError, AttributeError) as err:
                raise _classify_lock_syscall_error(err) from None
        else:
            try:
                _OS_LOCK_MODULE.flock(fd, _OS_LOCK_MODULE.LOCK_EX | _OS_LOCK_MODULE.LOCK_NB)
            except (OSError, NotImplementedError, AttributeError) as err:
                raise _classify_lock_syscall_error(err) from None
        return fd
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _release_os_lock(fd: int, path: Path, *, unlink: bool = True) -> None:
    try:
        if _OS_LOCK_MODULE is not None:
            if os.name == "nt" and hasattr(_OS_LOCK_MODULE, "locking"):
                os.lseek(fd, 0, os.SEEK_SET)
                _OS_LOCK_MODULE.locking(fd, _OS_LOCK_MODULE.LK_UNLCK, 1)
            elif os.name != "nt" and hasattr(_OS_LOCK_MODULE, "flock"):
                _OS_LOCK_MODULE.flock(fd, _OS_LOCK_MODULE.LOCK_UN)
    except OSError:
        pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
    if unlink:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


@contextmanager
def _active_run_lease(db: Session, run_id: str) -> Iterator[None]:
    """Fail-closed execution lease: in-process registry + mandatory OS kernel lock on file DBs.

    Never yields without a held OS lock when the database is file-backed.
    If the process crashes or is killed abruptly, the OS kernel immediately releases
    the byte-range/flock lock so recovery can prove abandonment without timeouts.
    """
    storage_kind, db_file = _sqlite_storage_target(db)
    lock_fd: int | None = None
    lock_path: Path | None = None

    with _ACTIVE_RUNS_LOCK:
        if run_id in _ACTIVE_BRIEFING_RUNS:
            raise BriefingLockError(409, "BRIEFING_LOCK_CONTENTION")
        _ACTIVE_BRIEFING_RUNS.add(run_id)
    try:
        if storage_kind == "FILE":
            if db_file is None:
                raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
            lock_path = _lease_file_path(db_file, run_id)
            lock_fd = _acquire_os_lock(lock_path)
        yield
    finally:
        if lock_fd is not None and lock_path is not None:
            _release_os_lock(lock_fd, lock_path, unlink=True)
        with _ACTIVE_RUNS_LOCK:
            _ACTIVE_BRIEFING_RUNS.discard(run_id)


@contextmanager
def _acquire_recovery_proof_lease(
    db: Session,
    run_id: str,
    *,
    external_liveness_probe: Callable[[str], bool] | None = None,
) -> Iterator[str]:
    """Prove abandonment without timeout heuristics and hold the OS lease during recovery commit.

    Raises:
    - BriefingRunError(409, "BRIEFING_RUN_STILL_ACTIVE") if active in-process, per external
      probe, or held by another live OS process (legitimate contention).
    - BriefingLockError(503, ...) if the lock mechanism, permissions, or filesystem fail
      (fail closed: NEVER declare abandonment when liveness cannot be verified).
    """
    with _ACTIVE_RUNS_LOCK:
        if run_id in _ACTIVE_BRIEFING_RUNS:
            raise BriefingRunError(409, "BRIEFING_RUN_STILL_ACTIVE")

    if external_liveness_probe is not None and external_liveness_probe(run_id):
        raise BriefingRunError(409, "BRIEFING_RUN_STILL_ACTIVE")

    storage_kind, db_file = _sqlite_storage_target(db)
    if storage_kind == "MEMORY":
        yield "IN_PROCESS_REGISTRY_INACTIVE_MEMORY_DB"
        return

    if db_file is None:
        raise BriefingLockError(503, "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")

    lock_path = _lease_file_path(db_file, run_id)
    try:
        existed_before = lock_path.exists()
    except OSError as err:
        raise _classify_open_error(err) from None

    # Acquire exclusive OS lock regardless of whether the file already existed so
    # filesystem/permission/mechanism errors fail closed AND concurrent recoveries serialize.
    try:
        fd = _acquire_os_lock(lock_path)
    except BriefingLockError as err:
        if err.code == "BRIEFING_LOCK_CONTENTION":
            raise BriefingRunError(409, "BRIEFING_RUN_STILL_ACTIVE") from None
        raise

    proof_code = (
        "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE"
        if existed_before
        else "OS_LEASE_ABSENT_AND_IN_PROCESS_INACTIVE"
    )
    committed = False
    try:
        yield proof_code
        committed = True
    finally:
        # Only unlink the lock file if recovery actually committed; an aborted/403/404
        # attempt must never remove an existing lease file.
        _release_os_lock(fd, lock_path, unlink=committed or not existed_before)


def _parse_limitations_and_recovery(raw_limitations: str | None) -> tuple[list[str], dict[str, Any] | None]:
    """Decode limitations_json cleanly: list[str] for normal runs, or durable recovery audit dict."""
    parsed = _safe_json_loads(raw_limitations, [])
    if isinstance(parsed, dict) and parsed.get("record_type") == RECOVERY_AUDIT_RECORD_TYPE:
        return [], {
            "actor_id": parsed.get("actor_id"),
            "recovered_at": parsed.get("recovered_at"),
            "previous_state": parsed.get("previous_state"),
            "new_state": parsed.get("new_state"),
            "transition": parsed.get("transition"),
            "reason": parsed.get("reason"),
            "abandonment_proof": parsed.get("abandonment_proof"),
        }
    if isinstance(parsed, list):
        return [str(item) for item in parsed], None
    return [], None


def _serialize_summary(row: dict[str, Any]) -> dict[str, Any]:
    limitations, recovery = _parse_limitations_and_recovery(row.get("limitations_json"))
    return {
        "run_id": row["id"],
        "kind": row["kind"],
        "month": row["month"],
        "reference_date": row["reference_date"],
        "period_key": row["period_key"],
        "state": row["state"],
        "attempt": row["attempt"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "failure_code": row["failure_code"],
        "coverage": row["coverage"],
        "methodology": row["methodology"],
        "sources": _safe_json_loads(row.get("sources_json"), []),
        "limitations": limitations,
        "recovery": recovery,
        "persisted": True,
        "historical_mode": "PERSISTED_SNAPSHOT",
    }


def _serialize_detail(row: dict[str, Any]) -> dict[str, Any]:
    summary = _serialize_summary(row)
    briefing = _safe_json_loads(row.get("briefing_json"), None)
    return {
        **summary,
        "briefing": briefing,
    }


def _sanitize_briefing_payload(briefing: dict[str, Any]) -> dict[str, Any]:
    """Keep strictly authorized briefing fields; never persist arbitrary or raw rows."""
    return {
        "kind": briefing["kind"],
        "reference_date": briefing["reference_date"],
        "month": briefing["month"],
        "state": briefing["state"],
        "sources": list(briefing.get("sources") or []),
        "coverage": briefing.get("coverage"),
        "limitations": list(briefing.get("limitations") or []),
        "content": briefing["content"],
        "generated_at": briefing["generated_at"],
        "methodology": briefing.get("methodology", "DETERMINISTIC_TEMPLATE.v1"),
        "llm_used": False,
    }


class PersistentBriefingRunsService:
    """Owner-scoped persistent deterministic briefing execution, recovery, history, and detail."""

    def __init__(
        self,
        *,
        renderer: Callable[..., dict[str, Any]] = render_briefing,
        clock: Callable[[], datetime] | None = None,
        external_liveness_probe: Callable[[str], bool] | None = None,
    ) -> None:
        self._renderer = renderer
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._external_liveness_probe = external_liveness_probe

    def execute_run(
        self,
        db: Session,
        owner_id: UUID,
        *,
        kind: str,
        month: str,
        reference_date: date,
        snapshot: dict[str, Any],
        idempotency_key: str | None = None,
        force_refresh: bool = False,
        begin_write: Callable[[], None] | None = None,
        run_id_override: str | None = None,
    ) -> dict[str, Any]:
        require_briefing_runs_schema(db)
        if kind not in BRIEFING_TYPES:
            raise BriefingRunError(422, "BRIEFING_TYPE_INVALID")
        if snapshot.get("month") != month:
            raise BriefingRunError(422, "BRIEFING_PERIOD_MISMATCH")
        clean_key = idempotency_key.strip() if isinstance(idempotency_key, str) and idempotency_key.strip() else None
        if clean_key is not None and len(clean_key) > 128:
            raise BriefingRunError(422, "BRIEFING_IDEMPOTENCY_KEY_INVALID")

        owner_hex = UUID(str(owner_id)).hex
        period_key = compute_period_key(kind, reference_date, month)
        run_id = run_id_override or str(uuid4())

        # Fail-closed execution lease acquired BEFORE any RUNNING row is written.
        with _active_run_lease(db, run_id):
            # Phase 1: Atomic check & RUNNING reservation under writer lock
            try:
                if begin_write is not None:
                    begin_write()
                else:
                    db.rollback()
                    db.execute(text("BEGIN IMMEDIATE"))

                if clean_key is not None:
                    existing_by_key = db.execute(
                        text(
                            f"SELECT * FROM {TABLE_NAME} "
                            "WHERE owner_id = :owner AND idempotency_key = :key LIMIT 1"
                        ),
                        {"owner": owner_hex, "key": clean_key},
                    ).mappings().first()
                    if existing_by_key is not None:
                        row_dict = dict(existing_by_key)
                        db.rollback()
                        if row_dict["kind"] != kind or row_dict["period_key"] != period_key:
                            raise BriefingRunError(409, "BRIEFING_IDEMPOTENCY_CONFLICT")
                        if row_dict["state"] == "RUNNING":
                            raise BriefingRunError(409, "BRIEFING_RUN_OVERLAP_BLOCKED")
                        return {
                            **_serialize_detail(row_dict),
                            "idempotent_replay": True,
                        }

                prior_rows = db.execute(
                    text(
                        f"SELECT * FROM {TABLE_NAME} "
                        "WHERE owner_id = :owner AND kind = :kind AND period_key = :period "
                        "ORDER BY attempt DESC"
                    ),
                    {"owner": owner_hex, "kind": kind, "period": period_key},
                ).mappings().all()

                if any(row["state"] == "RUNNING" for row in prior_rows):
                    db.rollback()
                    raise BriefingRunError(409, "BRIEFING_RUN_OVERLAP_BLOCKED")

                if not force_refresh:
                    latest_succeeded = next((dict(r) for r in prior_rows if r["state"] == "SUCCEEDED"), None)
                    if latest_succeeded is not None:
                        db.rollback()
                        return {
                            **_serialize_detail(latest_succeeded),
                            "idempotent_replay": True,
                        }

                attempt = (prior_rows[0]["attempt"] + 1) if prior_rows else 1
                started_at = _now_iso(self._clock)
                db.execute(
                    text(
                        f"INSERT INTO {TABLE_NAME} "
                        "(id, owner_id, kind, month, reference_date, period_key, idempotency_key, "
                        "state, attempt, started_at) "
                        "VALUES (:id, :owner, :kind, :month, :ref_date, :period, :key, 'RUNNING', :attempt, :started)"
                    ),
                    {
                        "id": run_id,
                        "owner": owner_hex,
                        "kind": kind,
                        "month": month,
                        "ref_date": reference_date.isoformat(),
                        "period": period_key,
                        "key": clean_key,
                        "attempt": attempt,
                        "started": started_at,
                    },
                )
                db.commit()
            except BriefingRunError:
                raise
            except SQLAlchemyError:
                db.rollback()
                raise BriefingRunError(503, "BRIEFING_RUN_WRITE_UNAVAILABLE") from None

            # Phase 2: Deterministic render & conditional finalize (WHERE state = 'RUNNING')
            try:
                rendered = _sanitize_briefing_payload(
                    self._renderer(snapshot, kind, today=reference_date)
                )
                finished_at = _now_iso(self._clock)
                if begin_write is not None:
                    begin_write()
                else:
                    db.rollback()
                    db.execute(text("BEGIN IMMEDIATE"))
                update_res = db.execute(
                    text(
                        f"UPDATE {TABLE_NAME} "
                        "SET state = 'SUCCEEDED', finished_at = :finished, failure_code = NULL, "
                        "coverage = :coverage, methodology = :methodology, "
                        "sources_json = :sources, limitations_json = :limitations, briefing_json = :briefing "
                        "WHERE id = :id AND owner_id = :owner AND state = 'RUNNING'"
                    ),
                    {
                        "id": run_id,
                        "owner": owner_hex,
                        "finished": finished_at,
                        "coverage": rendered["coverage"],
                        "methodology": rendered["methodology"],
                        "sources": json.dumps(rendered["sources"], ensure_ascii=False),
                        "limitations": json.dumps(rendered["limitations"], ensure_ascii=False),
                        "briefing": json.dumps(rendered, ensure_ascii=False),
                    },
                )
                if update_res.rowcount != 1:
                    db.rollback()
                    raise BriefingRunError(409, "BRIEFING_RUN_STATE_CONFLICT")
                db.commit()
            except BriefingRunError:
                raise
            except Exception:
                finished_at = _now_iso(self._clock)
                try:
                    db.rollback()
                    db.execute(text("BEGIN IMMEDIATE"))
                    fail_res = db.execute(
                        text(
                            f"UPDATE {TABLE_NAME} "
                            "SET state = 'FAILED', finished_at = :finished, failure_code = :code "
                            "WHERE id = :id AND owner_id = :owner AND state = 'RUNNING'"
                        ),
                        {
                            "id": run_id,
                            "owner": owner_hex,
                            "finished": finished_at,
                            "code": "DETERMINISTIC_RENDER_FAILED",
                        },
                    )
                    if fail_res.rowcount == 1:
                        db.commit()
                    else:
                        db.rollback()
                except SQLAlchemyError:
                    db.rollback()
                row = db.execute(
                    text(f"SELECT * FROM {TABLE_NAME} WHERE id = :id AND owner_id = :owner"),
                    {"id": run_id, "owner": owner_hex},
                ).mappings().first()
                if row is not None:
                    return {**_serialize_detail(dict(row)), "idempotent_replay": False}
                raise BriefingRunError(503, "BRIEFING_RUN_WRITE_UNAVAILABLE") from None

            stored = db.execute(
                text(f"SELECT * FROM {TABLE_NAME} WHERE id = :id AND owner_id = :owner"),
                {"id": run_id, "owner": owner_hex},
            ).mappings().one()
            return {
                **_serialize_detail(dict(stored)),
                "idempotent_replay": False,
            }

    def recover_abandoned_run(
        self,
        db: Session,
        owner_id: UUID,
        run_id: str,
        *,
        reason: str,
        acknowledge_abandonment: bool,
        begin_write: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        """Explicitly and auditably transition a proven-abandoned RUNNING row to FAILED.

        Invariants:
        - Requires explicit ``acknowledge_abandonment=True`` and non-empty ``reason`` (5..240 chars).
        - Proves abandonment without timeout heuristics and fails closed on any lock/FS/permission error.
        - Atomically persists actor_id, recovered_at, previous_state, transition, reason, and
          abandonment_proof inside ``limitations_json`` on the existing e4b6a2c9d713 table.
        - Conditional UPDATE (``WHERE id = :id AND owner_id = :owner AND state = 'RUNNING'``)
          prevents overwriting an active or already-finalized row.
        - Preserves all previous SUCCEEDED / FAILED rows untouched.
        """
        require_briefing_runs_schema(db)
        if not acknowledge_abandonment:
            raise BriefingRunError(422, "BRIEFING_RECOVERY_ACK_REQUIRED")
        clean_reason = reason.strip() if isinstance(reason, str) else ""
        if len(clean_reason) < 5 or len(clean_reason) > 240:
            raise BriefingRunError(422, "BRIEFING_RECOVERY_REASON_INVALID")

        owner_uuid = UUID(str(owner_id))
        owner_hex = owner_uuid.hex

        # Pre-verify ownership and RUNNING state before touching any OS lease file
        pre_row = db.execute(
            text(f"SELECT state FROM {TABLE_NAME} WHERE id = :id AND owner_id = :owner"),
            {"id": run_id, "owner": owner_hex},
        ).mappings().first()
        if pre_row is None:
            raise BriefingRunError(404, "BRIEFING_RUN_NOT_FOUND")
        if pre_row["state"] != "RUNNING":
            raise BriefingRunError(409, "BRIEFING_RUN_NOT_RUNNING")

        # Hold exclusive OS lock throughout recovery verification + conditional UPDATE commit
        with _acquire_recovery_proof_lease(
            db,
            run_id,
            external_liveness_probe=self._external_liveness_probe,
        ) as proof_code:
            try:
                if begin_write is not None:
                    begin_write()
                else:
                    db.rollback()
                    db.execute(text("BEGIN IMMEDIATE"))

                row = db.execute(
                    text(f"SELECT * FROM {TABLE_NAME} WHERE id = :id AND owner_id = :owner"),
                    {"id": run_id, "owner": owner_hex},
                ).mappings().first()
                if row is None:
                    db.rollback()
                    raise BriefingRunError(404, "BRIEFING_RUN_NOT_FOUND")
                if row["state"] != "RUNNING":
                    db.rollback()
                    raise BriefingRunError(409, "BRIEFING_RUN_NOT_RUNNING")

                previous_state = str(row["state"])
                finished_at = _now_iso(self._clock)
                recovery_audit_payload = {
                    "record_type": RECOVERY_AUDIT_RECORD_TYPE,
                    "actor_id": str(owner_uuid),
                    "recovered_at": finished_at,
                    "previous_state": previous_state,
                    "new_state": "FAILED",
                    "transition": f"{previous_state}->FAILED",
                    "failure_code": RECOVERY_FAILURE_CODE,
                    "reason": clean_reason,
                    "abandonment_proof": proof_code,
                }
                update_res = db.execute(
                    text(
                        f"UPDATE {TABLE_NAME} "
                        "SET state = 'FAILED', finished_at = :finished, failure_code = :code, "
                        "limitations_json = :audit_json "
                        "WHERE id = :id AND owner_id = :owner AND state = 'RUNNING'"
                    ),
                    {
                        "id": run_id,
                        "owner": owner_hex,
                        "finished": finished_at,
                        "code": RECOVERY_FAILURE_CODE,
                        "audit_json": json.dumps(recovery_audit_payload, ensure_ascii=False),
                    },
                )
                if update_res.rowcount != 1:
                    db.rollback()
                    raise BriefingRunError(409, "BRIEFING_RUN_NOT_RUNNING")
                db.commit()
            except BriefingRunError:
                raise
            except SQLAlchemyError:
                db.rollback()
                raise BriefingRunError(503, "BRIEFING_RUN_WRITE_UNAVAILABLE") from None

        stored = db.execute(
            text(f"SELECT * FROM {TABLE_NAME} WHERE id = :id AND owner_id = :owner"),
            {"id": run_id, "owner": owner_hex},
        ).mappings().one()
        return {
            **_serialize_detail(dict(stored)),
            "recovered": True,
            "recovery_reason": clean_reason,
            "abandonment_proof": proof_code,
        }

    def list_runs(
        self,
        db: Session,
        owner_id: UUID,
        *,
        kind: str | None = None,
        month: str | None = None,
        limit: int = 20,
        offset: int = 0,
        allowed_kinds: Iterable[str] | None = None,
        row_filter: Callable[[dict[str, Any]], bool] | None = None,
    ) -> dict[str, Any]:
        """List persisted runs with exact pagination and total across the full authorized universe."""
        require_briefing_runs_schema(db)
        if kind is not None and kind not in BRIEFING_TYPES:
            raise BriefingRunError(422, "BRIEFING_TYPE_INVALID")
        owner_hex = UUID(str(owner_id)).hex
        where_clauses = ["owner_id = :owner"]
        params: dict[str, Any] = {"owner": owner_hex}
        if kind is not None:
            where_clauses.append("kind = :kind")
            params["kind"] = kind
        if month is not None:
            where_clauses.append("month = :month")
            params["month"] = month

        if allowed_kinds is not None:
            kinds_tuple = tuple(sorted(set(allowed_kinds)))
            if not kinds_tuple:
                return {"items": [], "total": 0, "limit": limit, "offset": offset}
            kind_placeholders = []
            for idx, k in enumerate(kinds_tuple):
                pname = f"ak_{idx}"
                kind_placeholders.append(f":{pname}")
                params[pname] = k
            where_clauses.append(f"kind IN ({', '.join(kind_placeholders)})")

        where_sql = " AND ".join(where_clauses)
        summary_cols = (
            "id, owner_id, kind, month, reference_date, period_key, state, attempt, "
            "started_at, finished_at, failure_code, coverage, methodology, "
            "sources_json, limitations_json"
        )

        # Fast SQL pagination when no per-row source filter is needed
        if row_filter is None:
            total = db.execute(
                text(f"SELECT count(*) FROM {TABLE_NAME} WHERE {where_sql}"),
                params,
            ).scalar_one()
            rows = db.execute(
                text(
                    f"SELECT {summary_cols} FROM {TABLE_NAME} WHERE {where_sql} "
                    "ORDER BY started_at DESC, attempt DESC, id DESC LIMIT :limit OFFSET :offset"
                ),
                {**params, "limit": limit, "offset": offset},
            ).mappings().all()
            return {
                "items": [_serialize_summary(dict(row)) for row in rows],
                "total": int(total),
                "limit": limit,
                "offset": offset,
            }

        # Exact full-universe streaming filter (NO 500-row cap, never loads briefing_json)
        cursor = db.execute(
            text(
                f"SELECT id, kind, sources_json FROM {TABLE_NAME} WHERE {where_sql} "
                "ORDER BY started_at DESC, attempt DESC, id DESC"
            ),
            params,
        ).mappings()

        matched_total = 0
        page_ids: list[str] = []
        end_index = offset + limit
        for row in cursor:
            candidate = {
                "kind": row["kind"],
                "sources": _safe_json_loads(row.get("sources_json"), []),
            }
            if not row_filter(candidate):
                continue
            if offset <= matched_total < end_index:
                page_ids.append(row["id"])
            matched_total += 1

        if not page_ids:
            return {
                "items": [],
                "total": matched_total,
                "limit": limit,
                "offset": offset,
            }

        id_params: dict[str, Any] = {"owner": owner_hex}
        id_placeholders: list[str] = []
        for idx, rid in enumerate(page_ids):
            pname = f"pid_{idx}"
            id_placeholders.append(f":{pname}")
            id_params[pname] = rid

        fetched_rows = db.execute(
            text(
                f"SELECT {summary_cols} FROM {TABLE_NAME} "
                f"WHERE owner_id = :owner AND id IN ({', '.join(id_placeholders)})"
            ),
            id_params,
        ).mappings().all()
        by_id = {row["id"]: _serialize_summary(dict(row)) for row in fetched_rows}
        ordered_items = [by_id[rid] for rid in page_ids if rid in by_id]
        return {
            "items": ordered_items,
            "total": matched_total,
            "limit": limit,
            "offset": offset,
        }

    def get_run_detail(self, db: Session, owner_id: UUID, run_id: str) -> dict[str, Any]:
        require_briefing_runs_schema(db)
        owner_hex = UUID(str(owner_id)).hex
        row = db.execute(
            text(f"SELECT * FROM {TABLE_NAME} WHERE id = :id AND owner_id = :owner"),
            {"id": run_id, "owner": owner_hex},
        ).mappings().first()
        if row is None:
            raise BriefingRunError(404, "BRIEFING_RUN_NOT_FOUND")
        return _serialize_detail(dict(row))
