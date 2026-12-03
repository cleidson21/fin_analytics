"""Synthetic public-file and income fixtures; operational source evidence is separate."""
import io
import zipfile
from datetime import date
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from backend.application.services.income_read import IncomePayment, read_income, summarize_payments
from backend.core.config import settings
from backend.domain.enums.provider_type import ProviderType
from backend.domain.enums.user_role import UserRole
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.external.cvm_public_adapter import read_cvm_demo


def _zip(members: dict[str, str]) -> bytes:
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in members.items():
            archive.writestr(name, body.encode("latin-1"))
    return target.getvalue()


def test_cvm_dfp_decimal_scale_versions_and_same_period_margin():
    stem = "dfp_cia_aberta"
    main = "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;DT_RECEB\n"
    main += "33.000.167/0001-01;2025-12-31;2;Public Company;009512;2026-03-05\n"
    columns = "CNPJ_CIA;DT_REFER;VERSAO;CD_CVM;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA\n"
    def row(code, value, start=""):
        return f"33.000.167/0001-01;2025-12-31;2;009512;REAL;MIL;ÚLTIMO;{start};2025-12-31;{code};Fact;{value}\n"
    members = {
        f"{stem}_2025.csv": main,
        f"{stem}_BPA_con_2025.csv": columns + row("1", "100.25"),
        f"{stem}_BPP_con_2025.csv": columns + row("2.01", "20") + row("2.02", "30") + row("2.03", "50.25"),
        f"{stem}_DRE_con_2025.csv": columns + row("3.01", "80.125", "2025-01-01") + row("3.11", "-8.0125", "2025-01-01") + row("3.01", "90", "2025-10-01"),
    }
    data = _zip(members)
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=data))) as client:
        result = read_cvm_demo("PETROBRAS_DFP_2025", client)
    assert result["version"] == "2"
    assert len(result["facts"]) == 6
    revenue = next(row for row in result["facts"] if row["account_code"] == "3.01")
    assert Decimal(revenue["normalized_value"]) == Decimal("80125.000")
    assert Decimal(result["derived_net_margin_percent"]) == Decimal("-10")
    assert result["instrument_mapping"] == "UNVERIFIED"


def test_cvm_rejects_unadmitted_dataset_and_oversized_public_file():
    with pytest.raises(ValueError, match="NOT_ADMITTED"):
        read_cvm_demo("ALL_CVM_HISTORY")
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(
        200, headers={"content-length": "999999999"}, content=b"not a zip"))) as client:
        with pytest.raises(ValueError, match="DOWNLOAD_LIMIT"):
            read_cvm_demo("PETROBRAS_DFP_2025", client)


def test_income_months_unknown_currency_and_future_dates_never_become_zero():
    def payment(identifier, when, amount, currency=None, basis="RECEIVED_UNSPECIFIED_GROSS_OR_NET"):
        return IncomePayment(identifier, when, "asset", "PETR4", "STOCK", "DIVIDENDO",
                             Decimal(amount), currency, basis, "synthetic-run", "MYPROFIT_PROVENTOS")
    model = summarize_payments((payment("1", date(2026, 1, 10), "10.05"),
                                payment("2", date(2026, 3, 10), "0"),
                                payment("3", date(2027, 1, 1), "4")), date(2026, 12, 3))
    assert [month["month"] for month in model["monthly"]] == ["2026-01", "2026-03"]
    assert all(month["amount"] is None for month in model["monthly"])
    assert model["excluded_future_dated_count"] == 1
    assert model["state"] == "PARTIAL"


def test_income_comparable_certified_basis_uses_decimal_and_preserves_zero():
    rows = (IncomePayment("1", date(2026, 1, 1), "a", "A", "STOCK", "DIVIDENDO",
                          Decimal("1.20"), "BRL", "NET", "r", "source"),
            IncomePayment("2", date(2026, 1, 2), "a", "A", "STOCK", "JCP",
                          Decimal("0.00"), "BRL", "NET", "r", "source"))
    result = summarize_payments(rows, date(2026, 2, 1))
    assert result["monthly"][0]["amount"] == "1.20"
    assert result["monthly"][0]["currency"] == "BRL"


def test_income_uses_official_schema_and_guarded_portfolio_scope(tmp_path, monkeypatch):
    """Import authorship alone never makes an unrelated MyProfit account readable."""
    url = f"sqlite:///{(tmp_path / 'income.db').as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    engine = sa.create_engine(url)
    SyncLogModel.__table__.create(engine)
    config = Config("alembic.ini")
    command.upgrade(config, "08aabd3f3f30")
    with engine.begin() as connection:
        for table in ("transactions", "accounts", "categories"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
    command.upgrade(config, "8a1fe46d6dcc")
    legacy = Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8")
    with engine.begin() as connection:
        connection.connection.driver_connection.executescript(legacy)
    command.upgrade(config, "5a42c9d1e730")
    owner = uuid4()
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    with Session(engine) as db:
        db.add(UserModel(id=owner, name="Synthetic", email="income@example.test",
                         hashed_password="unused", is_active=True, is_verified=True,
                         role=UserRole.VIEWER, created_at=now))
        evolution_run, income_run = str(uuid4()), str(uuid4())
        db.add_all([
            SyncLogModel(id=evolution_run, user_id=str(owner), provider=ProviderType.MYPROFIT_EVOLUCAO,
                         status=SyncStatus.SUCCESS, start_time=now),
            SyncLogModel(id=income_run, user_id=str(owner), provider=ProviderType.MYPROFIT_PROVENTOS,
                         status=SyncStatus.SUCCESS, start_time=now),
        ])
        db.add(PortfolioSnapshotModel(account_id="synthetic-investment-scope", reference_month="2026-11",
                                      patrimonio=Decimal("100"), run_id=evolution_run,
                                      source_type="MYPROFIT_EVOLUCAO", created_at=now, updated_at=now))
        asset_id = str(uuid4())
        db.add(AssetModel(id=asset_id, ticker="SYNTH3", asset_class="STOCK", currency="BRL",
                          source="MYPROFIT_PROVENTOS"))
        db.add(IncomeEventModel(id=str(uuid4()), account_id="synthetic-investment-scope",
                                asset_id=asset_id, event_type="DIVIDENDO", payment_date=date(2026, 11, 20),
                                quantity=Decimal("1"), value_per_unit=Decimal("1.25"),
                                gross_amount=Decimal("1.25"), run_id=income_run,
                                source_type="MYPROFIT_PROVENTOS", created_at=now, updated_at=now))
        db.commit()
        result = read_income(db, owner, date(2026, 12, 3))
        assert result["observed_event_count"] == 1
        assert result["monthly"][0]["amount"] is None
        # Same authenticated importer, different logical account: still denied.
        db.add(IncomeEventModel(id=str(uuid4()), account_id="other-investment-scope",
                                asset_id=asset_id, event_type="JCP", payment_date=date(2026, 11, 21),
                                quantity=Decimal("1"), value_per_unit=Decimal("2"),
                                gross_amount=Decimal("2"), run_id=income_run,
                                source_type="MYPROFIT_PROVENTOS", created_at=now, updated_at=now))
        db.commit()
        with pytest.raises(ValueError, match="INCOME_SCOPE_OR_PROVENANCE_INCONSISTENT"):
            read_income(db, owner, date(2026, 12, 3))
