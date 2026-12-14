"""D1 review runs against disposable SQLite and the official Alembic chain."""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.api.routers.governance import ConfirmImportRequest, confirm_import, preview_import_destination
from backend.application.services.planning_portfolio_source_resolver import (
    PlanningPortfolioSourceResolver, PortfolioTemporalMode,
)
from backend.application.use_cases.governance import UploadImportUseCase
from backend.application.use_cases.confirm_myprofit_evolucao import ConfirmMyProfitEvolucaoSyncUseCase
from backend.core.config import settings
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.portfolio_evolution_revision import PortfolioEvolutionRevisionModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from tests.unit.test_myprofit_evidence_link import _migrated_synthetic_db


def _prepare(tmp_path, monkeypatch, *, migrate=True, old_scope="Carteira", old_currency="BRL"):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(engine) as db:
        old = db.query(SyncLogModel).filter(SyncLogModel.provider == "MYPROFIT_EVOLUCAO").one()
        old.provider_metadata = {
            "source_type": "MYPROFIT_EVOLUCAO", "source_sha256": "a" * 64,
            "declarations": {"export_scope": old_scope},
            "staging_rows": [{"reference_month": "2024-01", "source_line_no": 2,
                              "patrimonio": "1000.00",
                              "moeda_apresentacao_fonte": old_currency,
                              "monetary_source_text": {"patrimonio": "R$ 1000,00"}}],
        }
        db.commit()
    if migrate:
        command.upgrade(Config("alembic.ini"), "c28e7b51d492")
    engine.dispose()
    return path, owner


async def _upload(session, owner, scope="Carteira"):
    return await UploadImportUseCase(session).execute(
        str(owner), "MYPROFIT_EVOLUCAO", b"Data;Patrim\xc3\xb4nio\nJan-2024;R$ 1200,00\n",
        "synthetic-evolution.csv", {"export_scope": scope})


async def _decision(session, owner, run_id, action):
    request = ConfirmImportRequest(account_id="synthetic-portfolio")
    preview = await preview_import_destination(run_id, request,
        current_user=SimpleNamespace(id=owner), session=session)
    assert preview["state"] == "BLOCKED"
    item = preview["items"][0]
    assert item["review_eligible"] is True
    decision = {"source_line_no": item["source_line_no"],
                "decision_fingerprint": item["decision_fingerprint"],
                "action": action, "reason": "Revisão sintética explícita"}
    request = ConfirmImportRequest(account_id="synthetic-portfolio",
        expected_revision=preview["revision"], evolution_decisions=[decision],
        acknowledge_evolution_review=True)
    reviewed = await preview_import_destination(run_id, request,
        current_user=SimpleNamespace(id=owner), session=session)
    assert reviewed["state"] == "READY"
    return ConfirmImportRequest(**{**request.model_dump(),
        "expected_decision_digest": reviewed["decision_digest"]})


@pytest.mark.asyncio
@pytest.mark.parametrize("action,expected", [("KEEP_EXISTING", "1000.00"),
                                              ("ADMIT_SOURCE", "1200.00")])
async def test_explicit_whole_month_review_is_append_only_idempotent_and_temporal(
        tmp_path, monkeypatch, action, expected):
    path, owner = _prepare(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            run_id = (await _upload(session, owner))["run_id"]
            request = await _decision(session, owner, run_id, action)
            await session.rollback()
            result = await confirm_import(run_id, request,
                current_user=SimpleNamespace(id=owner), session=session)
            assert result["success"] is True and result["report"]["revised"] == 1
            repeated = await confirm_import(run_id, request,
                current_user=SimpleNamespace(id=owner), session=session)
            assert repeated["already_confirmed"] is True
            different = ConfirmImportRequest(**{**request.model_dump(),
                "evolution_decisions": [{**request.model_dump()["evolution_decisions"][0],
                                          "action": "KEEP_EXISTING" if action == "ADMIT_SOURCE" else "ADMIT_SOURCE"}]})
            with pytest.raises(HTTPException) as error:
                await confirm_import(run_id, different,
                    current_user=SimpleNamespace(id=owner), session=session)
            assert error.value.status_code == 409
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            snapshot = db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01"))
            assert snapshot.patrimonio == Decimal(expected)
            history = db.query(PortfolioEvolutionRevisionModel).all()
            assert len(history) == 1 and history[0].decision == action
            assert history[0].before_json != history[0].after_json
            assert history[0].owner_id == owner and history[0].actor_id == owner
            assert db.get(SyncLogModel, run_id).status == SyncStatus.SUCCESS
            strict = PlanningPortfolioSourceResolver()
            latest = PlanningPortfolioSourceResolver(
                temporal_mode=PortfolioTemporalMode.LATEST_KNOWN_FOR_MONTH)
            assert strict.resolve(db, owner, date(2024, 2, 28)).amount == Decimal("1000.00")
            assert latest.resolve(db, owner, date(2024, 2, 28)).amount == Decimal(expected)
            assert strict.resolve(db, owner, datetime.now(timezone.utc).date()).amount == Decimal(expected)
            with pytest.raises(sa.exc.DatabaseError):
                db.execute(sa.update(PortfolioEvolutionRevisionModel).values(reason="tamper"))
            db.rollback()
        if action == "ADMIT_SOURCE":
            with pytest.raises(RuntimeError, match="discard evolution revision history"):
                command.downgrade(Config("alembic.ini"), "9f3c7d21a6b4")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_mismatched_scope_or_missing_migration_never_updates_month(tmp_path, monkeypatch):
    path, owner = _prepare(tmp_path, monkeypatch, migrate=False)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            run_id = (await _upload(session, owner))["run_id"]
            request = await _decision(session, owner, run_id, "ADMIT_SOURCE")
            with pytest.raises(HTTPException) as error:
                await confirm_import(run_id, request,
                    current_user=SimpleNamespace(id=owner), session=session)
            assert error.value.status_code == 409
            assert error.value.detail == {"code": "EVOLUTION_REVISION_SCHEMA_PENDING"}
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            second = (await _upload(session, owner, scope="Partial"))["run_id"]
            preview = await preview_import_destination(second,
                ConfirmImportRequest(account_id="synthetic-portfolio"),
                current_user=SimpleNamespace(id=owner), session=session)
            assert preview["items"][0]["review_eligible"] is False
            assert preview["items"][0]["reason"] == "EVOLUTION_VERSIONS_NOT_COMPARABLE"
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            assert db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01")).patrimonio == Decimal("1000.00")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_unknown_or_different_presentation_currency_is_not_reviewable(tmp_path, monkeypatch):
    path, owner = _prepare(tmp_path, monkeypatch, old_currency="USD")
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine)() as session:
            run_id = (await _upload(session, owner))["run_id"]
            preview = await preview_import_destination(run_id,
                ConfirmImportRequest(account_id="synthetic-portfolio"),
                current_user=SimpleNamespace(id=owner), session=session)
            assert preview["items"][0]["reason"] == "EVOLUTION_VERSIONS_NOT_COMPARABLE"
            assert preview["items"][0]["review_eligible"] is False
    finally:
        await engine.dispose()


def test_evolution_revision_migration_up_and_empty_down_only(tmp_path, monkeypatch):
    path, _ = _prepare(tmp_path, monkeypatch, migrate=False)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with engine.connect() as connection:
        before = connection.exec_driver_sql("SELECT account_id, reference_month, patrimonio "
            "FROM portfolio_snapshots ORDER BY account_id, reference_month").all()
    command.upgrade(Config("alembic.ini"), "c28e7b51d492")
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT account_id, reference_month, patrimonio "
            "FROM portfolio_snapshots ORDER BY account_id, reference_month").all() == before
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == "c28e7b51d492"
    command.downgrade(Config("alembic.ini"), "9f3c7d21a6b4")
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT account_id, reference_month, patrimonio "
            "FROM portfolio_snapshots ORDER BY account_id, reference_month").all() == before
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == "9f3c7d21a6b4"
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
    engine.dispose()


def test_guarded_ops_rehearsal_preserves_existing_logical_tables(tmp_path, monkeypatch):
    from pathlib import Path
    from scripts import guarded_migration_db as ops

    path, _ = _prepare(tmp_path, monkeypatch, migrate=False)
    assert ops.snapshot(path)["schema"] == "9f3c7d21a6b4"
    assert ops.chain(path, "c28e7b51d492", Path.cwd())["direct_successor"] is True
    backup = tmp_path / "private-synthetic-backup.db"
    restored = tmp_path / "synthetic-rehearsal.db"
    first = ops.backup(path, backup)
    assert len(first["sha256"]) == 64 and first["snapshot"]["integrity"] == ["ok"]
    ops.backup(backup, restored)
    # The pytest process disables private dotenv before imports. Run the
    # official Alembic chain in-process against the restored disposable copy.
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{restored.as_posix()}")
    command.upgrade(Config("alembic.ini"), "c28e7b51d492")
    result = ops.snapshot(restored)
    assert result["schema"] == "c28e7b51d492"
    assert result["integrity"] == ["ok"] and result["foreign_key_violations"] == []
    assert ops.compare(backup, restored)["original_columns_and_rows_preserved"] is True
    assert ops.snapshot(path)["schema"] == "9f3c7d21a6b4"


@pytest.mark.asyncio
async def test_changed_destination_invalidates_review_without_financial_write(tmp_path, monkeypatch):
    path, owner = _prepare(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            run_id = (await _upload(session, owner))["run_id"]
            request = await _decision(session, owner, run_id, "ADMIT_SOURCE")
            await session.rollback()
            sync_engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
            with Session(sync_engine) as db:
                snapshot = db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01"))
                snapshot.patrimonio = Decimal("1100.00")
                db.commit()
            sync_engine.dispose()
            with pytest.raises(HTTPException) as error:
                await confirm_import(run_id, request,
                    current_user=SimpleNamespace(id=owner), session=session)
            assert error.value.status_code == 409
            await session.rollback()
            with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
                assert db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01")).patrimonio == Decimal("1100.00")
                assert db.get(SyncLogModel, run_id).status == SyncStatus.RUNNING
                assert db.query(PortfolioEvolutionRevisionModel).count() == 0
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_revision_insert_failure_rolls_back_snapshot_and_run(tmp_path, monkeypatch):
    path, owner = _prepare(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            run_id = (await _upload(session, owner))["run_id"]
            request = await _decision(session, owner, run_id, "ADMIT_SOURCE")
            await session.rollback()
            sync_engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
            with sync_engine.begin() as connection:
                connection.exec_driver_sql("CREATE TRIGGER synthetic_revision_failure "
                    "BEFORE INSERT ON portfolio_evolution_revisions "
                    "BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
            with pytest.raises(HTTPException) as error:
                await confirm_import(run_id, request,
                    current_user=SimpleNamespace(id=owner), session=session)
            assert error.value.status_code == 500
            with Session(sync_engine) as db:
                assert db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01")).patrimonio == Decimal("1000.00")
                assert db.get(SyncLogModel, run_id).status == SyncStatus.RUNNING
                assert db.query(PortfolioEvolutionRevisionModel).count() == 0
            sync_engine.dispose()
    finally:
        await engine.dispose()
