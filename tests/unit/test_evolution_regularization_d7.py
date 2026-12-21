"""D7 evidence and non-equivalent baseline behavior in disposable SQLite."""
from datetime import date
from decimal import Decimal
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.api.routers.governance import ConfirmImportRequest, preview_import_destination
from backend.application.services.evolution_regularization import (
    EvolutionRegularizationError, admit_observed_baseline, bind_evidence,
    preview_evidence_binding, preview_observed_baseline,
)
from backend.integrations.myprofit.parser import MyProfitParser
from backend.application.services.planning_portfolio_source_resolver import (
    PlanningPortfolioSourceResolver, PortfolioTemporalMode,
)
from backend.application.use_cases.governance import UploadImportUseCase
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.evolution_regularization import (
    MyProfitEvolutionEvidenceBindingModel, PortfolioEvolutionBaselineRowModel,
)
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from scripts import guarded_migration_db as ops
from tests.unit.test_evolution_revision_d1 import _prepare


OLD = b"Data;Patrim\xc3\xb4nio\nJan-2024;R$ 1000,00\n"
NEW = b"Data;Patrim\xc3\xb4nio\nJan-2024;R$ 1200,00\n"
THIRD = b"Data;Patrim\xc3\xb4nio\nJan-2024;R$ 1300,00\n"
NEGATIVE = ("Data;Patrimônio;Op. Finalizadas\n"
            "Jan-2024;R$ 1000,00;-R$ 10,50\n").encode()


def _d7_db(tmp_path, monkeypatch):
    path, owner = _prepare(tmp_path, monkeypatch)
    command.upgrade(Config("alembic.ini"), "d7a4b8c2e610")
    return path, owner


async def _upload(session, owner, content=NEW):
    result = await UploadImportUseCase(session).execute(
        str(owner), "MYPROFIT_EVOLUCAO", content, "synthetic-evolution.csv")
    return (await session.get(SyncLogModel, result["run_id"]))


@pytest.mark.asyncio
async def test_recovered_original_binds_without_rewriting_run_or_staging(tmp_path, monkeypatch):
    path, owner = _d7_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            prior = (await session.execute(sa.select(SyncLogModel).where(
                SyncLogModel.provider == "MYPROFIT_EVOLUCAO",
                SyncLogModel.status == SyncStatus.SUCCESS))).scalar_one()
            prior_meta = dict(prior.provider_metadata)
            prior_meta.pop("source_sha256", None)
            prior_meta["declarations"] = {}
            prior.provider_metadata = prior_meta
            await session.commit()
            source = await _upload(session, owner)
            initial = await preview_import_destination(source.id,
                ConfirmImportRequest(account_id="synthetic-portfolio"),
                current_user=SimpleNamespace(id=owner), session=session)
            assert initial["state"] == "BLOCKED"
            assert initial["items"][0]["reason"] == "EVOLUTION_VERSIONS_NOT_COMPARABLE"
            with pytest.raises(EvolutionRegularizationError, match="D7_FILE_HASH_MISMATCH"):
                await preview_evidence_binding(session, source, owner, "synthetic-portfolio",
                                               OLD, "Carteira", "BRL")
            prior_preview = await preview_evidence_binding(session, prior, owner,
                "synthetic-portfolio", OLD, "Carteira", "BRL")
            assert prior_preview["recorded_sha256"] is None
            assert prior_preview["independently_recalculated_sha256"] == sha256(OLD).hexdigest()
            await session.execute(sa.text("BEGIN IMMEDIATE"))
            await bind_evidence(session, prior, owner, "synthetic-portfolio", OLD,
                                "Carteira", "BRL", prior_preview["digest"])
            await session.commit()
            source_preview = await preview_evidence_binding(session, source, owner,
                "synthetic-portfolio", NEW, "Carteira", "BRL")
            assert source_preview["recorded_sha256"] == source_preview["independently_recalculated_sha256"]
            await session.execute(sa.text("BEGIN IMMEDIATE"))
            await bind_evidence(session, source, owner, "synthetic-portfolio", NEW,
                                "Carteira", "BRL", source_preview["digest"])
            await session.commit()
            eligible = await preview_import_destination(source.id,
                ConfirmImportRequest(account_id="synthetic-portfolio"),
                current_user=SimpleNamespace(id=owner), session=session)
            assert eligible["items"][0]["review_eligible"] is True
            assert eligible["items"][0]["reason"] == "MONTHLY_VALUES_DIFFER"
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            assert db.query(MyProfitEvolutionEvidenceBindingModel).count() == 2
            assert db.get(SyncLogModel, prior.id).provider_metadata == prior_meta
            assert db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01")).patrimonio == Decimal("1000.00")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_explicit_observed_baseline_is_atomic_idempotent_and_temporal(tmp_path, monkeypatch):
    path, owner = _d7_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            source = await _upload(session, owner)
            source_id = source.id
            with pytest.raises(EvolutionRegularizationError, match="D7_OWNER_MISMATCH"):
                await preview_observed_baseline(session, source, uuid4(), "synthetic-portfolio",
                                                NEW, "Carteira", "BRL", "Nova base sintética")
            with pytest.raises(EvolutionRegularizationError, match="D7_EXPORT_SCOPE_REQUIRED"):
                await preview_observed_baseline(session, source, owner, "synthetic-portfolio",
                                                NEW, "", "BRL", "Nova base sintética")
            with pytest.raises(EvolutionRegularizationError, match="D7_FILE_HASH_MISMATCH"):
                await preview_observed_baseline(session, source, owner, "synthetic-portfolio",
                                                OLD, "Carteira", "BRL", "Nova base sintética")
            with pytest.raises(EvolutionRegularizationError, match="D7_DOCUMENT_IDENTITY_OR_CURRENCY_INVALID"):
                await preview_observed_baseline(session, source, owner, "synthetic-portfolio",
                                                NEW, "Carteira", "USD", "Nova base sintética")
            preview = await preview_observed_baseline(session, source, owner, "synthetic-portfolio",
                NEW, "Carteira", "BRL", "Nova base sintética")
            assert preview["state"] == "READY" and preview["source_rows"] == 1
            assert preview["effects"][0]["before"]["patrimonio"] == "1000.00"
            assert preview["effects"][0]["after"]["patrimonio"] == "1200.00"
            assert preview["authority"] == "SOURCE_OBSERVED"
            with pytest.raises(EvolutionRegularizationError, match="D7_BASELINE_PREVIEW_STALE"):
                await admit_observed_baseline(session, source, owner, "synthetic-portfolio",
                    NEW, "Carteira", "BRL", "Nova base sintética", "0" * 64)
            await session.rollback()
            await session.execute(sa.text("BEGIN IMMEDIATE"))
            source = await session.get(SyncLogModel, source_id)
            result = await admit_observed_baseline(session, source, owner, "synthetic-portfolio",
                NEW, "Carteira", "BRL", "Nova base sintética", preview["digest"])
            await session.commit()
            assert result["state"] == "CONFIRMED" and result["changed_months"] == 1
            repeat = await admit_observed_baseline(session, source, owner, "synthetic-portfolio",
                NEW, "Carteira", "BRL", "Nova base sintética", preview["digest"])
            assert repeat["already_confirmed"] is True
            with pytest.raises(EvolutionRegularizationError, match="D7_ALREADY_CONFIRMED_DIFFERENTLY"):
                await admit_observed_baseline(session, source, owner, "synthetic-portfolio",
                    NEW, "Carteira", "BRL", "Outra decisão", preview["digest"])
            next_run = await _upload(session, owner, THIRD)
            next_id = next_run.id
            next_preview = await preview_evidence_binding(session, next_run, owner,
                "synthetic-portfolio", THIRD, "Carteira", "BRL")
            await session.rollback()
            await session.execute(sa.text("BEGIN IMMEDIATE"))
            next_run = await session.get(SyncLogModel, next_id)
            await bind_evidence(session, next_run, owner, "synthetic-portfolio", THIRD,
                                "Carteira", "BRL", next_preview["digest"])
            await session.commit()
            later_d1 = await preview_import_destination(next_id,
                ConfirmImportRequest(account_id="synthetic-portfolio"),
                current_user=SimpleNamespace(id=owner), session=session)
            assert later_d1["items"][0]["review_eligible"] is True
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            assert db.query(PortfolioEvolutionBaselineRowModel).count() == 1
            assert db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01")).patrimonio == Decimal("1200.00")
            strict = PlanningPortfolioSourceResolver()
            latest = PlanningPortfolioSourceResolver(
                temporal_mode=PortfolioTemporalMode.LATEST_KNOWN_FOR_MONTH)
            assert strict.resolve(db, owner, date(2024, 2, 28)).amount == Decimal("1000.00")
            assert latest.resolve(db, owner, date(2024, 2, 28)).amount == Decimal("1200.00")
            with pytest.raises(RuntimeError, match="Downgrade would discard"):
                command.downgrade(Config("alembic.ini"), "c28e7b51d492")
    finally:
        await engine.dispose()


def test_d7_migration_preserves_old_tables_and_empty_downgrade(tmp_path, monkeypatch):
    path, _ = _prepare(tmp_path, monkeypatch)
    before = ops.snapshot(path)
    command.upgrade(Config("alembic.ini"), "d7a4b8c2e610")
    after = ops.snapshot(path)
    assert after["schema"] == "d7a4b8c2e610"
    assert after["integrity"] == ["ok"] and after["foreign_key_violations"] == []
    for table, fingerprint in before["tables"].items():
        assert after["tables"][table] == fingerprint
    command.downgrade(Config("alembic.ini"), "c28e7b51d492")
    assert ops.snapshot(path)["schema"] == "c28e7b51d492"


def test_negative_closed_operations_are_parsed_without_changing_old_staging():
    rows, report = MyProfitParser(NEGATIVE).parse_evolucao()
    assert report["errors"] == []
    assert rows[0]["op_finalizadas"] == "-10.50"


@pytest.mark.asyncio
async def test_recovered_file_cannot_certify_legacy_staging_that_omitted_negative_value(tmp_path, monkeypatch):
    path, owner = _d7_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            prior = (await session.execute(sa.select(SyncLogModel).where(
                SyncLogModel.provider == "MYPROFIT_EVOLUCAO",
                SyncLogModel.status == SyncStatus.SUCCESS))).scalar_one()
            metadata = dict(prior.provider_metadata)
            metadata["source_sha256"] = sha256(NEGATIVE).hexdigest()
            prior.provider_metadata = metadata
            await session.commit()
            with pytest.raises(EvolutionRegularizationError, match="D7_STAGING_VALUES_MISMATCH"):
                await preview_evidence_binding(session, prior, owner, "synthetic-portfolio",
                                               NEGATIVE, "Carteira", "BRL")
            assert (await session.execute(sa.select(MyProfitEvolutionEvidenceBindingModel))).first() is None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_baseline_rejects_stale_destination_and_rolls_back_on_write_failure(tmp_path, monkeypatch):
    path, owner = _d7_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            source = await _upload(session, owner)
            source_id = source.id
            preview = await preview_observed_baseline(session, source, owner, "synthetic-portfolio",
                NEW, "Carteira", "BRL", "Nova base sintética")
            old = await session.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01"))
            old.patrimonio = Decimal("1001.00")
            await session.commit()
            await session.execute(sa.text("BEGIN IMMEDIATE"))
            with pytest.raises(EvolutionRegularizationError, match="D7_BASELINE_PREVIEW_STALE"):
                await admit_observed_baseline(session, source, owner, "synthetic-portfolio",
                    NEW, "Carteira", "BRL", "Nova base sintética", preview["digest"])
            await session.rollback()
            old.patrimonio = Decimal("1000.00")
            await session.commit()
            await session.execute(sa.text("CREATE TRIGGER reject_d7_update BEFORE UPDATE ON portfolio_snapshots "
                                          "BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END"))
            await session.commit()
            source = await session.get(SyncLogModel, source_id)
            retry_preview = await preview_observed_baseline(session, source, owner,
                "synthetic-portfolio", NEW, "Carteira", "BRL", "Nova base sintética")
            await session.rollback()
            await session.execute(sa.text("BEGIN IMMEDIATE"))
            source = await session.get(SyncLogModel, source_id)
            with pytest.raises(sa.exc.IntegrityError):
                await admit_observed_baseline(session, source, owner, "synthetic-portfolio",
                    NEW, "Carteira", "BRL", "Nova base sintética", retry_preview["digest"])
                await session.flush()
            await session.rollback()
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            assert db.query(PortfolioEvolutionBaselineRowModel).count() == 0
            assert db.get(PortfolioSnapshotModel, ("synthetic-portfolio", "2024-01")).patrimonio == Decimal("1000.00")
            assert db.get(SyncLogModel, source_id).status == SyncStatus.RUNNING
    finally:
        await engine.dispose()
