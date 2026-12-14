"""Legacy investment HTTP regressions on an actual disposable SQLite database.

The former MagicMock tests could not exercise ownership joins or date filters.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.database import get_db_session
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.database.base import Base
from backend.domain.enums.provider_type import ProviderType
from backend.domain.enums.user_role import UserRole
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from backend.main import app
from backend.application.services.myprofit_owner_scope import owned_myprofit_scope, MyProfitOwnerScopeDenied
from backend.api.routers.intelligence import _optional_portfolio_fact
from backend.application.exceptions.planning_portfolio_source_error import (
    PlanningPortfolioSourceUnavailableError, PortfolioSourceFailure,
)
from fastapi import HTTPException


@pytest.fixture
def investment_client(tmp_path):
    path = tmp_path / "legacy-investments.db"
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine, tables=[
        UserModel.__table__, SyncLogModel.__table__, AssetModel.__table__,
        PortfolioSnapshotModel.__table__, PositionSnapshotModel.__table__, IncomeEventModel.__table__,
    ])
    owner = uuid4()
    now = date.today()
    observed = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    with engine.begin() as connection:
        from sqlalchemy.orm import Session
        with Session(bind=connection) as db:
            db.add(UserModel(id=owner, email="owner@example.test", name="Synthetic owner",
                             hashed_password="unusable", is_active=True, is_verified=True,
                             role=UserRole.VIEWER, created_at=observed))
            db.add_all([
                SyncLogModel(id="evolution", user_id=str(owner), provider=ProviderType.MYPROFIT_EVOLUCAO,
                             status=SyncStatus.SUCCESS, start_time=observed, end_time=observed),
                SyncLogModel(id="positions", user_id=str(owner), provider=ProviderType.MYPROFIT_ATIVOS,
                             status=SyncStatus.SUCCESS, start_time=observed, end_time=observed),
                SyncLogModel(id="income", user_id=str(owner), provider=ProviderType.MYPROFIT_PROVENTOS,
                             status=SyncStatus.SUCCESS, start_time=observed, end_time=observed),
                SyncLogModel(id="foreign-income", user_id=str(uuid4()), provider=ProviderType.MYPROFIT_PROVENTOS,
                             status=SyncStatus.SUCCESS, start_time=observed, end_time=observed),
            ])
            asset = AssetModel(ticker="SYNTH3", asset_class="STOCK", source="MYPROFIT_IMPORT")
            db.add(asset)
            db.flush()
            db.add(PortfolioSnapshotModel(account_id="owned-account", reference_month=now.strftime("%Y-%m"),
                                          patrimonio=Decimal("1000"), source_type="MYPROFIT_EVOLUCAO",
                                          run_id="evolution", created_at=observed, updated_at=observed))
            db.add(PositionSnapshotModel(account_id="owned-account", asset_id=asset.id,
                                         reference_date=now.replace(day=1).isoformat(), quantity=Decimal("2"),
                                         avg_price=Decimal("10"), current_value=Decimal("25"),
                                         source_type="MYPROFIT_ATIVOS", run_id="positions"))
            for identifier, account, run, payment in [
                ("past", "owned-account", "income", now.replace(day=1)),
                ("future", "owned-account", "income", date(now.year + 1, now.month, 1)),
                ("foreign", "foreign-account", "foreign-income", now.replace(day=1)),
            ]:
                db.add(IncomeEventModel(id=identifier, account_id=account, asset_id=asset.id,
                                        event_type="DIVIDENDO", payment_date=payment, ex_date=None,
                                        quantity=Decimal("2"), value_per_unit=Decimal("0.5"),
                                        gross_amount=Decimal("1.00"), source_type="MYPROFIT_PROVENTOS",
                                        run_id=run, created_at=observed, updated_at=observed))
            db.flush()
    engine.dispose()
    async_engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    factory = async_sessionmaker(async_engine, expire_on_commit=False)

    async def session_override():
        async with factory() as session:
            yield session

    async def user_override():
        return UserResponseDTO(id=owner, email="owner@example.test", name="Synthetic owner",
                               role=UserRole.VIEWER, is_active=True, is_verified=True,
                               created_at=observed, last_login_at=None)

    app.dependency_overrides[get_db_session] = session_override
    app.dependency_overrides[get_current_user] = user_override
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        import asyncio
        asyncio.run(async_engine.dispose())


def test_legacy_reads_reject_other_account_and_mixed_valuation(investment_client):
    for path in ("evolution/summary", "evolution/history", "dividends/history",
                 "dividends/breakdown", "dashboard/allocation", "asset/SYNTH3"):
        response = investment_client.get(f"/api/v1/investments/{path}",
                                         params={"account_id": "foreign-account", "include_market": "false"})
        assert response.status_code == 403, path
    assert investment_client.get("/api/v1/investments/dashboard/allocation").status_code == 409


def test_legacy_realized_income_excludes_future_and_other_account(investment_client):
    summary = investment_client.get("/api/v1/investments/evolution/summary")
    assert summary.status_code == 200
    assert summary.json()["current_wealth_decimal"] == "1000.00"
    assert summary.json()["total_invested"] is None
    assert summary.json()["yield_on_cost_pct"] is None
    assert summary.json()["alpha_vs_ibov"] is None
    history = investment_client.get("/api/v1/investments/dividends/history")
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["recorded_amount"] == "1.00"
    assert history.json()[0]["currency"] is None
    assert history.json()[0]["valor"] is None
    detail = investment_client.get("/api/v1/investments/asset/SYNTH3?include_market=false")
    assert detail.status_code == 200
    assert len(detail.json()["dividends"]["items"]) == 1
    assert detail.json()["position"]["valor_atual"] is None
    assert detail.json()["position"]["reported_current_value"] == "25.00"
    assert investment_client.get("/api/v1/investments/asset/UNKNOWN?include_market=false").status_code == 404


def test_intelligence_distinguishes_missing_data_from_broken_provenance():
    def absent():
        raise PlanningPortfolioSourceUnavailableError("missing", reason=PortfolioSourceFailure.NO_DATA)

    def inconsistent():
        raise PlanningPortfolioSourceUnavailableError("inconsistent", reason=PortfolioSourceFailure.UNAVAILABLE)

    assert _optional_portfolio_fact(absent) is None
    with pytest.raises(HTTPException) as error:
        _optional_portfolio_fact(inconsistent)
    assert error.value.status_code == 503


@pytest.mark.asyncio
async def test_malformed_owner_identity_fails_closed_before_database_access():
    with pytest.raises(MyProfitOwnerScopeDenied):
        await owned_myprofit_scope(None, "not-a-uuid", None)
