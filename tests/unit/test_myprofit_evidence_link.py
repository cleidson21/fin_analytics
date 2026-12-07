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
                                            get_import_detail, preview_import_destination, upload_import)
from backend.application.services.income_read import read_income
from backend.application.services.myprofit_import_assessment import _stored_match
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
