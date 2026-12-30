"""Official briefing migration against disposable, fully migrated SQLite."""
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.orm import Session

from backend.application.services.persistent_briefing_runs import (
    BriefingRunError, PersistentBriefingRunsService,
)
from scripts import guarded_migration_db as ops
from tests.unit.test_evolution_revision_d1 import _prepare
from tests.unit.test_persistent_briefing_runs import _sample_snapshot

REVISION = "e4b6a2c9d713"
PARENT = "d7a4b8c2e610"


def _migrated(tmp_path, monkeypatch):
    path, owner = _prepare(tmp_path, monkeypatch)
    command.upgrade(Config("alembic.ini"), PARENT)
    return path, owner


def test_briefing_migration_is_linear_preserves_old_tables_and_downgrades_empty(tmp_path, monkeypatch):
    path, _ = _migrated(tmp_path, monkeypatch)
    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    heads = scripts.get_heads()
    assert len(heads) == 1
    assert REVISION in {revision.revision for revision in scripts.iterate_revisions(heads[0], "base")}
    assert scripts.get_revision(REVISION).down_revision == PARENT
    before = ops.snapshot(path)
    command.upgrade(Config("alembic.ini"), REVISION)
    after = ops.snapshot(path)
    assert after["schema"] == REVISION
    assert after["integrity"] == ["ok"]
    assert after["foreign_key_violations"] == []
    for table, fingerprint in before["tables"].items():
        assert after["tables"][table] == fingerprint
    command.downgrade(Config("alembic.ini"), PARENT)
    restored = ops.snapshot(path)
    assert restored["schema"] == PARENT
    for table, fingerprint in before["tables"].items():
        assert restored["tables"][table] == fingerprint


def test_guarded_three_revision_path_on_backup_preserves_origin_rows(tmp_path, monkeypatch):
    path, _ = _prepare(tmp_path, monkeypatch, migrate=False)
    backup_path = tmp_path / "rehearsal.sqlite"
    origin = ops.snapshot(path)
    assert ops.chain(path, PARENT, Path.cwd())["linear_path"] == [
        "c28e7b51d492", PARENT,
    ]
    chain = ops.chain(path, REVISION, Path.cwd())
    assert chain["linear_path"] == ["c28e7b51d492", PARENT, REVISION]
    ops.backup(path, backup_path)
    command.upgrade(Config("alembic.ini"), REVISION)
    rehearsal = ops.snapshot(path)
    assert rehearsal["schema"] == REVISION and rehearsal["integrity"] == ["ok"]
    assert rehearsal["foreign_key_violations"] == []
    assert ops.compare(backup_path, path)["original_columns_and_rows_preserved"] is True
    assert ops.snapshot(backup_path) == origin


def test_migrated_briefing_schema_enforces_identity_attempts_overlap_and_history(tmp_path, monkeypatch):
    path, owner = _migrated(tmp_path, monkeypatch)
    command.upgrade(Config("alembic.ini"), REVISION)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(engine) as db:
        db.execute(sa.text("PRAGMA foreign_keys=ON"))
        service = PersistentBriefingRunsService(
            clock=lambda: datetime(2026, 12, 14, 21, 0, tzinfo=timezone.utc))
        snapshot = _sample_snapshot()
        first = service.execute_run(db, owner, kind="MONTHLY", month="2026-11",
                                    reference_date=date(2026, 12, 14), snapshot=snapshot,
                                    idempotency_key="first-request")
        repeated = service.execute_run(db, owner, kind="MONTHLY", month="2026-11",
                                       reference_date=date(2026, 12, 14), snapshot=snapshot,
                                       idempotency_key="first-request")
        assert first["state"] == "SUCCEEDED" and repeated["run_id"] == first["run_id"]
        second = service.execute_run(db, owner, kind="MONTHLY", month="2026-11",
                                     reference_date=date(2026, 12, 14), snapshot=snapshot,
                                     force_refresh=True)
        assert second["attempt"] == 2 and second["run_id"] != first["run_id"]
        assert service.get_run_detail(db, owner, first["run_id"])["briefing"] == first["briefing"]
        assert service.list_runs(db, uuid4())["total"] == 0

        db.execute(sa.text(
            "INSERT INTO deterministic_briefing_runs "
            "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
            "VALUES (:id, :owner, 'MONTHLY', '2026-11', '2026-12-14', '2026-11', "
            "'RUNNING', 3, '2026-12-01T00:00:00+00:00')"),
            {"id": str(uuid4()), "owner": owner.hex})
        db.commit()
        with pytest.raises(BriefingRunError, match="BRIEFING_RUN_OVERLAP_BLOCKED"):
            service.execute_run(db, owner, kind="MONTHLY", month="2026-11",
                                reference_date=date(2026, 12, 14), snapshot=snapshot,
                                force_refresh=True)
        with pytest.raises(sa.exc.IntegrityError):
            db.execute(sa.text(
                "INSERT INTO deterministic_briefing_runs "
                "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
                "VALUES (:id, :owner, 'MONTHLY', '2026-11', '2026-12-14', '2026-11', "
                "'RUNNING', 4, '2026-12-14T21:00:00+00:00')"),
                {"id": str(uuid4()), "owner": owner.hex})
        db.rollback()
        assert service.get_run_detail(db, owner, first["run_id"])["state"] == "SUCCEEDED"
        with pytest.raises(sa.exc.IntegrityError):
            db.execute(sa.text(
                "INSERT INTO deterministic_briefing_runs "
                "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
                "VALUES (:id, :owner, 'MONTHLY', '2026-11', '2026-12-14', '2026-11', "
                "'RUNNING', 5, '2026-12-14T21:00:00+00:00')"),
                {"id": str(uuid4()), "owner": uuid4().hex})
        db.rollback()
    with pytest.raises(RuntimeError, match="Downgrade would discard"):
        command.downgrade(Config("alembic.ini"), PARENT)
    engine.dispose()


