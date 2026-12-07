"""MyProfit source evidence may attach to an existing event without rewriting it."""
from datetime import date, datetime, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.api.routers.governance import (ConfirmImportRequest, confirm_import,
                                            get_import_detail, get_import_divergences,
                                            preview_import_destination, upload_import,
                                            ConflictExclusion)
from backend.application.services.income_read import read_income
from backend.application.services.myprofit_import_assessment import _stored_match
from backend.application.services.myprofit_import_assessment import resolve_proventos_exclusions
from backend.core.config import settings
from backend.domain.enums.provider_type import ProviderType
from backend.domain.enums.user_role import UserRole
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel


def _migrated_synthetic_db(tmp_path, monkeypatch):
    path = tmp_path / "myprofit-evidence.db"
    url = f"sqlite:///{path.as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    engine = sa.create_engine(url)
    SyncLogModel.__table__.create(engine)
    config = Config("alembic.ini")
    command.upgrade(config, "08aabd3f3f30")
    with engine.begin() as connection:
        for table in ("transactions", "accounts", "categories"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
    command.upgrade(config, "8a1fe46d6dcc")
    with engine.begin() as connection:
        connection.connection.driver_connection.executescript(
            Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8"))
    command.upgrade(config, "9f3c7d21a6b4")
    owner = uuid4()
    now = datetime(2024, 2, 1, tzinfo=timezone.utc)
    with Session(engine) as db:
        db.add(UserModel(id=owner, name="Synthetic", email="synthetic@example.test",
                         hashed_password="unused", is_active=True, is_verified=True,
                         role=UserRole.VIEWER, created_at=now))
        evolution = SyncLogModel(id=str(uuid4()), user_id=str(owner),
                                 provider=ProviderType.MYPROFIT_EVOLUCAO,
                                 status=SyncStatus.SUCCESS, provider_metadata={})
        old_income = SyncLogModel(id=str(uuid4()), user_id=str(owner),
                                  provider=ProviderType.MYPROFIT_PROVENTOS,
                                  status=SyncStatus.SUCCESS, provider_metadata={})
        asset = AssetModel(id=str(uuid4()), ticker="SYN3", name="Synthetic",
                           asset_class="STOCK", currency="BRL", source="TEST",
                           is_active=1, created_at=now, updated_at=now)
        db.add_all((evolution, old_income, asset))
        db.flush()
        db.add(PortfolioSnapshotModel(account_id="synthetic-portfolio", reference_month="2024-01",
                                      patrimonio=Decimal("1000"), run_id=evolution.id,
                                      source_type="MYPROFIT_EVOLUCAO", created_at=now, updated_at=now))
        event = IncomeEventModel(id=str(uuid4()), account_id="synthetic-portfolio",
                                 asset_id=asset.id, event_type="DIVIDENDO",
                                 payment_date=date(2024, 1, 15), ex_date=date(2024, 1, 10),
                                 quantity=Decimal("100"), value_per_unit=Decimal("1"),
                                 gross_amount=Decimal("100"), yoc=None, dy=None,
                                 run_id=old_income.id, source_type="MYPROFIT_PROVENTOS",
                                 created_at=now, updated_at=now)
        db.add(event)
        db.commit()
        old_id, event_id = old_income.id, event.id
    engine.dispose()
    return path, owner, old_id, event_id


@pytest.mark.asyncio
async def test_existing_event_receives_new_source_evidence_without_losing_old_run(tmp_path, monkeypatch):
    path, owner, old_run_id, event_id = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    user = SimpleNamespace(id=owner)
    csv = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
           'SYN3,"R$ 100,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n').encode()
    try:
        for _ in range(2):
            async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                uploaded = await upload_import(
                    source_type="MYPROFIT_PROVENTOS", file=UploadFile(file=BytesIO(csv), filename="synthetic.csv"),
                    raw_text=None, declared_effective_date=None, declared_export_scope=None,
                    declared_native_currency=None, declared_custody=None, declared_export_date=None,
                    current_user=user, session=session)
                request = ConfirmImportRequest(account_id="synthetic-portfolio")
                detail = await get_import_detail(uploaded["run_id"], current_user=user,
                                                 session=session)
                assert detail["canonical_account_id"] == "synthetic-portfolio"
                preview = await preview_import_destination(uploaded["run_id"], request,
                                                           current_user=user, session=session)
                assert preview["state"] == "READY"
                assert preview["new"] == 0 and preview["existing_new_evidence"] == 1
                await session.rollback()
                confirmed = await confirm_import(uploaded["run_id"], request,
                                                 current_user=user, session=session)
                assert confirmed["report"]["existing"] == 1
                assert confirmed["report"]["inserted"] == 0
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            events = db.query(IncomeEventModel).all()
            assert len(events) == 1 and events[0].id == event_id
            assert events[0].run_id == old_run_id
            result = read_income(db, owner, date(2024, 2, 1))["recorded_myprofit"]
            assert result["included_count"] == 1
            assert result["totals_by_currency_and_type"][0]["current_year"] == "100.00"
            assert result["amount_basis"] == "RECEIVED_UNSPECIFIED_GROSS_OR_NET"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_monetary_conflict_is_blocked_before_ledger_write(tmp_path, monkeypatch):
    path, owner, old_run_id, event_id = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    csv = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
           'SYN3,"R$ 101,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n').encode()
    user = SimpleNamespace(id=owner)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            uploaded = await upload_import(
                source_type="MYPROFIT_PROVENTOS", file=UploadFile(file=BytesIO(csv), filename="synthetic.csv"),
                raw_text=None, declared_effective_date=None, declared_export_scope=None,
                declared_native_currency=None, declared_custody=None, declared_export_date=None,
                current_user=user, session=session)
            request = ConfirmImportRequest(account_id="synthetic-portfolio")
            preview = await preview_import_destination(uploaded["run_id"], request,
                                                       current_user=user, session=session)
            assert preview["state"] == "BLOCKED" and preview["conflicts"] == 1
            conflict = next(item for item in preview["items"] if item["status"] == "CONFLICT")
            assert conflict["reason"] == "PAYMENT_AMOUNT_DIFFERS"
            assert conflict["comparison"]["existing_amount"] == "100.00"
            assert conflict["comparison"]["source_amount"] == "101.00"
            assert conflict["comparison"]["difference"] == "1.00"
            assert conflict["comparison"]["source_presentation_currency"] == "BRL"
            assert conflict["comparison"]["existing_currency"] is None
            await session.rollback()
            with pytest.raises(HTTPException) as error:
                await confirm_import(uploaded["run_id"], request, current_user=user, session=session)
            assert error.value.status_code == 409
        with Session(sa.create_engine(f"sqlite:///{path.as_posix()}")) as db:
            event = db.query(IncomeEventModel).one()
            assert event.id == event_id and event.run_id == old_run_id
            assert event.gross_amount == Decimal("100.00")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_global_native_currency_and_event_date_are_rejected_before_upload(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    user = SimpleNamespace(id=owner)
    csv = b"Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            for overrides in ({"declared_native_currency": "BRL"},
                              {"declared_effective_date": "2026-12-05"}):
                args = dict(source_type="MYPROFIT_PROVENTOS", file=UploadFile(file=BytesIO(csv), filename="synthetic.csv"),
                            raw_text=None, declared_effective_date=None, declared_export_date=None,
                            declared_export_scope=None, declared_native_currency=None,
                            declared_custody=None, current_user=user, session=session)
                args.update(overrides)
                with pytest.raises(HTTPException) as error:
                    await upload_import(**args)
                assert error.value.status_code == 422
            valid = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
                     'AGG,"R$ 0,91",DIVIDENDO,04/12/2026,30/11/2026,"R$ 1,94",0.681\n').encode()
            uploaded = await upload_import(source_type="MYPROFIT_PROVENTOS",
                file=UploadFile(file=BytesIO(valid), filename="synthetic.csv"), raw_text=None,
                declared_effective_date=None, declared_export_date="2026-12-05",
                declared_export_scope="Carteira", declared_native_currency=None,
                declared_custody=None, current_user=user, session=session)
            run = await session.get(SyncLogModel, uploaded["run_id"])
            assert run.provider_metadata["declarations"] == {"export_date": "2026-12-05", "export_scope": "Carteira"}
            row = run.provider_metadata["staging_rows"][0]
            assert row["data_pgto"] == "2026-12-04"
            assert row["presentation_currency_source"] == "BRL"
            assert row["payment_currency_source"] is None
    finally:
        await engine.dispose()


def test_storage_precision_and_missing_source_remain_distinct():
    assert _stored_match(Decimal("0.1234"), "0.12344", 4) == "STORAGE_PRECISION"
    assert _stored_match(Decimal("0.00"), None, 2) == "MISSING_SIDE"
    assert _stored_match(Decimal("10.00"), "11.00", 2) == "DIFFERENT"


@pytest.mark.asyncio
async def test_explicit_partial_confirmation_links_only_unconflicted_evidence(tmp_path, monkeypatch):
    path, owner, old_run_id, old_event_id = _migrated_synthetic_db(tmp_path, monkeypatch)
    sync_engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(sync_engine) as db:
        old = db.get(IncomeEventModel, old_event_id)
        second = IncomeEventModel(id=str(uuid4()), account_id=old.account_id,
            asset_id=old.asset_id, event_type="DIVIDENDO", payment_date=date(2024, 1, 16),
            ex_date=date(2024, 1, 11), quantity=Decimal("100"),
            value_per_unit=Decimal("1.5"), gross_amount=Decimal("150"),
            run_id=old_run_id, source_type="MYPROFIT_PROVENTOS",
            created_at=old.created_at, updated_at=old.updated_at)
        second_id = second.id
        db.add(second)
        db.commit()
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    user = SimpleNamespace(id=owner)
    csv = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
           'SYN3,"R$ 101,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n'
           'SYN3,"R$ 150,00",DIVIDENDO,16/01/2024,11/01/2024,"R$ 1,50",100\n').encode()
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            uploaded = await upload_import(source_type="MYPROFIT_PROVENTOS",
                file=UploadFile(file=BytesIO(csv), filename="synthetic.csv"), raw_text=None,
                declared_effective_date=None, declared_export_date=None,
                declared_export_scope=None, declared_native_currency=None,
                declared_custody=None, current_user=user, session=session)
            base = ConfirmImportRequest(account_id="synthetic-portfolio")
            preview = await preview_import_destination(uploaded["run_id"], base,
                current_user=user, session=session)
            conflict = next(item for item in preview["items"] if item["status"] == "CONFLICT")
            assert preview["state"] == "BLOCKED" and preview["existing_new_evidence"] == 1
            with pytest.raises(HTTPException) as blocked:
                await confirm_import(uploaded["run_id"], base, current_user=user, session=session)
            assert blocked.value.status_code == 409
            decision = ConflictExclusion(source_line_no=conflict["source_line_no"],
                decision_fingerprint=conflict["decision_fingerprint"], reason="Manter valor anterior; divergência não esclarecida")
            requested = ConfirmImportRequest(account_id="synthetic-portfolio",
                expected_revision=preview["revision"], conflict_exclusions=[decision],
                acknowledge_partial=True)
            partial = await preview_import_destination(uploaded["run_id"], requested,
                current_user=user, session=session)
            assert partial["state"] == "READY" and partial["excluded_conflicts"] == 1
            assert partial["unresolved_conflicts"] == 0
            requested.expected_decision_digest = partial["decision_digest"]
            await session.rollback()
            confirmed = await confirm_import(uploaded["run_id"], requested,
                current_user=user, session=session)
            assert confirmed["report"]["inserted"] == 0
            assert confirmed["report"]["existing"] == 1
            assert confirmed["report"]["excluded_by_owner"] == 1
            repeated = await confirm_import(uploaded["run_id"], requested,
                current_user=user, session=session)
            assert repeated["already_confirmed"] is True
            changed_reason = requested.model_copy(deep=True)
            changed_reason.conflict_exclusions[0].reason = "Motivo diferente"
            with pytest.raises(HTTPException) as different:
                await confirm_import(uploaded["run_id"], changed_reason,
                    current_user=user, session=session)
            assert different.value.status_code == 409
            audit = await get_import_divergences(uploaded["run_id"], account_id=None,
                current_user=user, session=session)
            assert len(audit["divergences"]) == 1
            assert audit["divergences"][0]["state"] == "EXCLUDED_FROM_CONFIRMATION"
            assert audit["divergences"][0]["actor_id"] == str(owner)
        with Session(sync_engine) as db:
            events = db.query(IncomeEventModel).all()
            assert len(events) == 2 and db.get(IncomeEventModel, old_event_id).gross_amount == Decimal("100.00")
            run = db.get(SyncLogModel, uploaded["run_id"])
            assert len(run.provider_metadata["evidence_links"]) == 1
            assert run.provider_metadata["evidence_links"][0]["record_id"] == second_id
            measure = read_income(db, owner, date(2024, 2, 1))["recorded_myprofit"]
            assert measure["included_count"] == 1
            assert measure["excluded_conflict_count"] == 1
            assert measure["totals_by_currency_and_type"][0]["current_year"] == "150.00"
    finally:
        await engine.dispose()
        sync_engine.dispose()


def test_partial_decision_requires_one_eligible_line_current_revision_and_reason():
    item = {"source_line_no": 11, "status": "CONFLICT", "reason": "PAYMENT_AMOUNT_DIFFERS",
            "record_id": "old-event", "decision_fingerprint": "a" * 64,
            "comparison": {"existing_amount": "0.89", "source_amount": "0.91"}}
    assessment = {"source_sha256": "b" * 64, "revision": "c" * 64,
                  "conflicts": 1, "state": "BLOCKED", "items": [item]}
    decision = {"source_line_no": 11, "decision_fingerprint": "a" * 64,
                "reason": "Manter registro anterior"}
    for altered, revision, acknowledged in (
        ([decision], "d" * 64, True),
        ([{**decision, "reason": "  "}], "c" * 64, True),
        ([{**decision, "decision_fingerprint": "e" * 64}], "c" * 64, True),
        ([decision, decision], "c" * 64, True),
        ([decision], "c" * 64, False),
    ):
        with pytest.raises(ValueError):
            resolve_proventos_exclusions(assessment, altered,
                expected_revision=revision, acknowledge_partial=acknowledged)
    incompatible = {**assessment, "items": [{**item, "reason": "AMBIGUOUS_DESTINATION"}]}
    with pytest.raises(ValueError):
        resolve_proventos_exclusions(incompatible, [decision],
            expected_revision="c" * 64, acknowledge_partial=True)


@pytest.mark.asyncio
async def test_partial_confirmation_rejects_changed_destination_and_foreign_owner(tmp_path, monkeypatch):
    path, owner, _, event_id = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    csv = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
           'SYN3,"R$ 101,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n').encode()
    user = SimpleNamespace(id=owner)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            uploaded = await upload_import(source_type="MYPROFIT_PROVENTOS",
                file=UploadFile(file=BytesIO(csv), filename="synthetic.csv"), raw_text=None,
                declared_effective_date=None, declared_export_date=None,
                declared_export_scope=None, declared_native_currency=None,
                declared_custody=None, current_user=user, session=session)
            base = ConfirmImportRequest(account_id="synthetic-portfolio")
            preview = await preview_import_destination(uploaded["run_id"], base,
                current_user=user, session=session)
            conflict = preview["items"][0]
            decision = ConflictExclusion(source_line_no=conflict["source_line_no"],
                decision_fingerprint=conflict["decision_fingerprint"], reason="Manter histórico anterior")
            partial_request = ConfirmImportRequest(account_id="synthetic-portfolio",
                expected_revision=preview["revision"], conflict_exclusions=[decision],
                acknowledge_partial=True)
            partial = await preview_import_destination(uploaded["run_id"], partial_request,
                current_user=user, session=session)
            partial_request.expected_decision_digest = partial["decision_digest"]
            await session.rollback()
            foreign = SimpleNamespace(id=uuid4())
            with pytest.raises(HTTPException) as denied:
                await confirm_import(uploaded["run_id"], partial_request,
                    current_user=foreign, session=session)
            assert denied.value.status_code in {403, 404}
            await session.rollback()
            event = await session.get(IncomeEventModel, event_id)
            event.quantity = Decimal("99")
            await session.commit()
            with pytest.raises(HTTPException) as stale:
                await confirm_import(uploaded["run_id"], partial_request,
                    current_user=user, session=session)
            assert stale.value.status_code == 409
            await session.rollback()
            run = await session.get(SyncLogModel, uploaded["run_id"])
            assert run.status == SyncStatus.RUNNING
            assert (run.provider_metadata or {}).get("evidence_links") is None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_partial_confirmation_rolls_back_new_event_when_linking_fails(tmp_path, monkeypatch):
    path, owner, _, old_event_id = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    user = SimpleNamespace(id=owner)
    csv = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
           'SYN3,"R$ 101,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n'
           'SYN3,"R$ 50,00",DIVIDENDO,17/01/2024,12/01/2024,"R$ 0,50",100\n').encode()
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            uploaded = await upload_import(source_type="MYPROFIT_PROVENTOS",
                file=UploadFile(file=BytesIO(csv), filename="synthetic.csv"), raw_text=None,
                declared_effective_date=None, declared_export_date=None,
                declared_export_scope=None, declared_native_currency=None,
                declared_custody=None, current_user=user, session=session)
            initial = await preview_import_destination(uploaded["run_id"],
                ConfirmImportRequest(account_id="synthetic-portfolio"), current_user=user, session=session)
            conflict = next(item for item in initial["items"] if item["status"] == "CONFLICT")
            request = ConfirmImportRequest(account_id="synthetic-portfolio",
                expected_revision=initial["revision"], acknowledge_partial=True,
                conflict_exclusions=[ConflictExclusion(source_line_no=conflict["source_line_no"],
                    decision_fingerprint=conflict["decision_fingerprint"], reason="Manter valor anterior")])
            preview = await preview_import_destination(uploaded["run_id"], request,
                current_user=user, session=session)
            request.expected_decision_digest = preview["decision_digest"]
            await session.rollback()
            from backend.application.use_cases.confirm_myprofit_proventos import ConfirmMyProfitProventosSyncUseCase
            original = ConfirmMyProfitProventosSyncUseCase.execute
            async def fail_after_financial_insert(self, *args, **kwargs):
                report = await original(self, *args, **kwargs)
                assert report["inserted"] == 1
                raise RuntimeError("synthetic evidence-link failure")
            monkeypatch.setattr(ConfirmMyProfitProventosSyncUseCase, "execute", fail_after_financial_insert)
            with pytest.raises(HTTPException) as failure:
                await confirm_import(uploaded["run_id"], request, current_user=user, session=session)
            assert failure.value.status_code == 500
            await session.rollback()
            rows = (await session.execute(sa.select(IncomeEventModel))).scalars().all()
            assert len(rows) == 1 and rows[0].id == old_event_id
            run = await session.get(SyncLogModel, uploaded["run_id"])
            assert run.status == SyncStatus.RUNNING
            assert (run.provider_metadata or {}).get("conflict_resolution") is None
    finally:
        await engine.dispose()
