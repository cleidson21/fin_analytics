from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
from pathlib import Path
from datetime import datetime, timezone
import hashlib

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.application.services.income_read import (
    IncomePayment, source_matched_currency, summarize_recorded_myprofit,
)
from backend.domains.wealth.desired_allocation import validate_desired_allocation
from backend.integrations.myprofit.parser import MyProfitParser
from backend.application.use_cases.governance import UploadImportUseCase
from backend.api.routers.investments import (DesiredAllocationInput, get_desired_allocation,
                                             set_desired_allocation, get_desired_allocation_revisions)
from backend.core.config import settings
from backend.domain.enums.user_role import UserRole
from backend.infrastructure.persistence.models.sync_log import SyncLogModel
from backend.infrastructure.persistence.models.user import UserModel


def test_myprofit_future_staging_preserves_decimal_and_source_vs_native_currency():
    csv = ("Ativo;Qtd;Preço médio;Preço atual;Total investido;Total atual;Corretora;Câmbio compra\n"
           "TEST3;2;R$ 0,15;R$ 0,20;R$ 0,30;R$ 0,40;Corretora sintética;5,123456\n").encode()
    rows, report = MyProfitParser(csv).parse_ativos()
    assert report["errors"] == []
    assert rows[0]["total_atual"] == "0.40"
    assert rows[0]["preco_atual"] == "0.20"
    assert rows[0]["total_investido"] == "0.30"
    assert rows[0]["cambio_compra"] == "5.123456"
    assert rows[0]["moeda_apresentacao_fonte"] == "BRL"
    assert rows[0]["moeda_nativa_fonte"] is None
    assert rows[0]["custodia"] is None
    assert rows[0]["corretora"] == "Corretora sintética"
    assert rows[0]["source_line_no"] == 2
    assert rows[0]["monetary_source_text"]["total_atual"] == "R$ 0,40"


def test_myprofit_proventos_zero_usd_and_absence_are_distinct():
    content = ("Ativo;Recebido;Tipo;Data pgto.;Data COM;Valor por cota;Cotas\n"
               "SYN3;US$ 0,00;DIVIDENDO;01/01/2026;30/12/2025;US$ 0,00;1\n"
               "SYN4;;DIVIDENDO;01/01/2026;30/12/2025;US$ 1,00;1\n").encode()
    rows, report = MyProfitParser(content).parse_proventos()
    assert len(rows) == 1
    assert rows[0]["recebido"] == "0.00"
    assert rows[0]["moeda_recebido_fonte"] == "USD"
    assert rows[0]["source_line_no"] == 2
    assert report["valid_rows"] == 1 and report["total_rows"] == 2


@pytest.mark.asyncio
async def test_upload_binds_original_bytes_digest_declarations_and_staging_to_run():
    content = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
               'SYN3,"R$ 100,00",DIVIDENDO,01/01/2026,30/12/2025,"R$ 1,00",100\n').encode()
    class SyntheticSession:
        log = None
        def add(self, log):
            self.log = log
        async def commit(self):
            self.log.id = "synthetic-run"
    session = SyntheticSession()
    result = await UploadImportUseCase(session).execute(
        "synthetic-user", "MYPROFIT_PROVENTOS", content, "synthetic.csv",
        {"effective_date": "2026-01-01", "export_scope": "Synthetic partial scope"})
    metadata = session.log.provider_metadata
    assert result["run_id"] == "synthetic-run"
    assert result["source_sha256"] == hashlib.sha256(content).hexdigest()
    assert metadata["source_sha256"] == result["source_sha256"]
    assert metadata["staging_rows"][0]["staging_ordinal"] == 1
    assert metadata["staging_rows"][0]["recebido"] == "100.00"
    assert metadata["staging_rows"][0]["moeda_recebido_fonte"] == "BRL"
    assert metadata["declarations"] == {"effective_date": "2026-01-01", "export_scope": "Synthetic partial scope"}


@pytest.mark.asyncio
async def test_future_upload_rejects_duplicate_source_identity_before_staging_write():
    csv = ("Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n"
           'SYN3,"R$ 100,00",DIVIDENDO,01/01/2026,30/12/2025,"R$ 1,00",100\n'
           'SYN3,"R$ 100,00",DIVIDENDO,01/01/2026,30/12/2025,"R$ 1,00",100\n').encode()
    class NoWriteSession:
        def add(self, _):
            raise AssertionError("duplicate source reached persistence")
    with pytest.raises(ValueError, match="duplicadas"):
        await UploadImportUseCase(NoWriteSession()).execute("synthetic", "MYPROFIT_PROVENTOS", csv, "synthetic.csv")


def test_income_requires_unique_source_row_and_preserves_unknown_basis():
    row = {"ativo": "SYN3", "tipo": "DIVIDENDO", "data_pgto": "2026-01-15",
           "data_com": "2026-01-10", "recebido": "100.00", "moeda_recebido_fonte": "BRL",
           "monetary_source_text": {"recebido": "R$ 100,00"}}
    event = SimpleNamespace(account_id="synthetic", event_type="DIVIDENDO", payment_date=date(2026, 1, 15),
                            ex_date=date(2026, 1, 10), gross_amount=Decimal("100.00"))
    run = SimpleNamespace(provider_metadata={"source_sha256": "a" * 64,
                           "confirmed_account_id": "synthetic", "staging_rows": [row]})
    assert source_matched_currency(event, "SYN3", run) == "BRL"
    row["monetary_source_text"] = {"recebido": "100,00"}
    assert source_matched_currency(event, "SYN3", run) is None
    row["monetary_source_text"] = {"recebido": "R$ 100,00"}
    run.provider_metadata["staging_rows"].append(row.copy())
    assert source_matched_currency(event, "SYN3", run) is None
    run.provider_metadata.pop("source_sha256")
    assert source_matched_currency(event, "SYN3", run) is None


def test_recorded_myprofit_measure_uses_decimal_and_separates_event_types():
    def payment(identifier, day, amount, currency="BRL", kind="DIVIDENDO"):
        return IncomePayment(identifier, day, "asset", "SYN3", "STOCK", kind, Decimal(amount),
                             currency, "RECEIVED_UNSPECIFIED_GROSS_OR_NET", "run", "MYPROFIT_PROVENTOS")
    rows = (payment("1", date(2026, 1, 1), "100"), payment("2", date(2026, 1, 2), "150"),
            payment("3", date(2026, 1, 3), "250"), payment("4", date(2026, 1, 4), "50", kind="AMORTIZACAO"),
            payment("5", date(2026, 1, 5), "20", currency=None), payment("6", date(2027, 1, 1), "70"))
    result = summarize_recorded_myprofit(rows, date(2026, 12, 4))
    assert result["included_count"] == 4
    assert result["excluded_unverified_count"] == 1
    assert result["excluded_future_count"] == 1
    dividends = next(group for group in result["totals_by_currency_and_type"] if group["event_type"] == "DIVIDENDO")
    assert dividends["current_year"] == "500"
    assert dividends["trailing_12_months"] == "500"
    assert dividends["observed_month_average"] == "500"
    assert result["amount_basis"] == "RECEIVED_UNSPECIFIED_GROSS_OR_NET"


def test_desired_allocation_exact_decimal_sum_no_duplicates_or_implicit_normalization():
    valid = validate_desired_allocation([{"asset_class": "STOCK", "percent": "33.3333"},
                                         {"asset_class": "FIXED_INCOME", "percent": "66.6667"}])
    assert sum((Decimal(item["percent"]) for item in valid), Decimal(0)) == 100
    for items in ([{"asset_class": "STOCK", "percent": "99.99"}],
                  [{"asset_class": "STOCK", "percent": "100.01"}],
                  [{"asset_class": "STOCK", "percent": "-1"}, {"asset_class": "FII", "percent": "101"}],
                  [{"asset_class": "STOCK", "percent": "50"}, {"asset_class": "STOCK", "percent": "50"}]):
        with pytest.raises(ValueError):
            validate_desired_allocation(items)


def test_desired_allocation_official_migration_owner_revision_and_audit(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'desired.db').as_posix()}"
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
        connection.connection.driver_connection.executescript(Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8"))
    command.upgrade(config, "5a42c9d1e730")
    with Session(engine) as parent_db:
        parent_scope = SimpleNamespace(db=parent_db)
        assert get_desired_allocation(SimpleNamespace(id=uuid4()), parent_scope)["state"] == "PENDING_MIGRATION"
    command.upgrade(config, "9f3c7d21a6b4")
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    owner, other = uuid4(), uuid4()
    now = datetime(2026, 12, 4, tzinfo=timezone.utc)
    with Session(engine) as db:
        db.add_all([UserModel(id=uid, name="Synthetic", email=f"{uid}@example.test",
                              hashed_password="unused", is_active=True, is_verified=True,
                              role=UserRole.VIEWER, created_at=now) for uid in (owner, other)])
        db.commit()
        def begin_write(capability):
            assert capability == "governance.write"
            db.rollback()
            db.execute(sa.text("BEGIN IMMEDIATE"))
        scope = SimpleNamespace(db=db, begin_write=begin_write)
        user, stranger = SimpleNamespace(id=owner), SimpleNamespace(id=other)
        assert get_desired_allocation(user, scope)["state"] == "NOT_DEFINED"
        first = set_desired_allocation(DesiredAllocationInput(expected_revision=0, classes=[
            {"asset_class": "STOCK", "percent": "40"}, {"asset_class": "FIXED_INCOME", "percent": "60"}]), user, scope)
        assert first["revision"] == 1
        assert get_desired_allocation(stranger, scope)["state"] == "NOT_DEFINED"
        with pytest.raises(HTTPException) as conflict:
            set_desired_allocation(DesiredAllocationInput(expected_revision=0, classes=[
                {"asset_class": "STOCK", "percent": "100"}]), user, scope)
        assert conflict.value.status_code == 409
        second = set_desired_allocation(DesiredAllocationInput(expected_revision=1, classes=[
            {"asset_class": "STOCK", "percent": "50"}, {"asset_class": "FIXED_INCOME", "percent": "50"}]), user, scope)
        assert second["revision"] == 2
        revisions = get_desired_allocation_revisions(user, scope)["revisions"]
        assert [item["revision"] for item in revisions] == [2, 1]
        assert revisions[1]["classes"] == first["classes"]
        with pytest.raises(sa.exc.DatabaseError):
            db.execute(sa.text("DELETE FROM desired_allocation_revisions WHERE user_id=:owner"), {"owner": owner.hex})
        db.rollback()
