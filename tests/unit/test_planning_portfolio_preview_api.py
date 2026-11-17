"""R6 Journey B over real synthetic ADR-023 rows, with no operational database."""
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import planning
from backend.database.base import Base
from backend.database.session import get_db
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.sync_log import SyncLogModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.main import app
from test_planning_portfolio_source_resolver import _persist, _run, _snapshot
from test_planning_api_portfolio_source import _current_user, _portfolio_fact, _projection_payload, USER_ID

URL = "/api/v1/planning/portfolio-source-preview?as_of_date=2026-11-12"


@pytest.fixture
def preview_client():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine, tables=[UserModel.__table__, SyncLogModel.__table__, PortfolioSnapshotModel.__table__])
    db = sessionmaker(bind=engine)()
    app.dependency_overrides[get_current_user] = _current_user
    app.dependency_overrides[get_db] = lambda: db
    try:
        with TestClient(app) as client:
            yield client, db, engine
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def seed(db, amount="87654.32", month="2026-10", updated=None):
    _persist(db, USER_ID, [_run("synthetic-run", USER_ID)],
             [_snapshot("synthetic-scope", month, amount, "synthetic-run", updated or datetime(2026, 11, 1))])


@pytest.mark.parametrize("amount", ["87654.32", "0.00"])
def test_available_preview_is_exact_minimal_and_select_only(preview_client, monkeypatch, amount):
    client, db, engine = preview_client
    seed(db, amount)
    statements = []
    event.listen(engine, "before_cursor_execute", lambda conn, cursor, sql, *args: statements.append(sql))
    before = db.connection().exec_driver_sql("SELECT total_changes()").scalar()
    from backend.domains.planning.readers import PlanningHealthReadAdapter
    monkeypatch.setattr(PlanningHealthReadAdapter, "get_monthly_facts", Mock(side_effect=AssertionError("Health prohibited")))
    forward = Mock(side_effect=AssertionError("No calculation during preview"))
    app.dependency_overrides[planning.get_forward_projection_engine] = forward
    response = client.get(URL)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "availability": "AVAILABLE", "source": "INVESTMENT_PORTFOLIO_SNAPSHOT",
        "scope": "INVESTMENT_PORTFOLIO", "amount": amount, "currency": "BRL",
        "as_of_date": "2026-11-12", "reference_month": "2026-10",
        "source_type": "MYPROFIT_EVOLUCAO", "snapshot_version_updated_at": "2026-11-01T00:00:00",
    }
    assert db.connection().exec_driver_sql("SELECT total_changes()").scalar() == before
    assert all(sql.lstrip().upper().startswith("SELECT") for sql in statements)
    assert not forward.called
    assert db.get(UserModel, USER_ID).last_login_at is None


@pytest.mark.parametrize("kind,code", [
    ("empty", "PORTFOLIO_PREVIEW_NO_DATA"),
    ("future-month", "PORTFOLIO_PREVIEW_NO_ELIGIBLE_AS_OF"),
    ("later-version", "PORTFOLIO_PREVIEW_NO_ELIGIBLE_AS_OF"),
])
def test_no_data_and_cutoff_never_become_zero(preview_client, kind, code):
    client, db, _ = preview_client
    if kind == "empty":
        _persist(db, USER_ID)
    else:
        seed(db, month="2026-12" if kind == "future-month" else "2026-10",
             updated=datetime(2026, 11, 13) if kind == "later-version" else None)
    response = client.get(URL)
    assert response.status_code == 422
    assert response.json() == {"detail": {"code": code}}
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("kind", ["different-tenant", "multiple-users", "foreign-run"])
def test_ownership_failure_is_forbidden_and_non_enumerating(preview_client, kind):
    client, db, _ = preview_client
    other = uuid4()
    if kind == "different-tenant":
        _persist(db, other)
    elif kind == "multiple-users":
        _persist(db, USER_ID, extra_users=[other])
    else:
        _persist(db, USER_ID, [_run("private-run", other)],
                 [_snapshot("private-scope", "2026-10", "10", "private-run", datetime(2026, 11, 1))])
    response = client.get(URL)
    assert response.status_code == 403
    assert response.json() == {"detail": {"code": "PORTFOLIO_PREVIEW_FORBIDDEN"}}


def test_unauthenticated_request_is_refused(preview_client):
    client, _, _ = preview_client
    del app.dependency_overrides[get_current_user]
    assert client.get(URL).status_code == 401


def test_inconsistent_source_and_read_failure_have_distinct_safe_errors(preview_client, monkeypatch):
    client, db, _ = preview_client
    _persist(db, USER_ID, snapshots=[_snapshot("private-scope", "2026-10", "10", None, datetime(2026, 11, 1))])
    assert client.get(URL).json() == {"detail": {"code": "PORTFOLIO_PREVIEW_UNAVAILABLE"}}
    monkeypatch.setattr(planning.PlanningPortfolioSourceResolver, "resolve", Mock(side_effect=OSError("private database path")))
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "PORTFOLIO_PREVIEW_READ_FAILED"}}


@pytest.mark.parametrize("query", ["as_of_date=invalid", "as_of_date=2026-11-12&amount=12", "as_of_date=2026-11-12&as_of_date=2026-11-13"])
def test_invalid_query_is_refused(preview_client, query):
    client, db, _ = preview_client
    seed(db)
    assert client.get("/api/v1/planning/portfolio-source-preview?" + query).status_code == 422


def test_calculation_resolves_again_after_changed_preview(preview_client):
    client, db, _ = preview_client
    seed(db)
    assert client.get(URL).json()["amount"] == "87654.32"
    snapshot = db.get(PortfolioSnapshotModel, ("synthetic-scope", "2026-10"))
    snapshot.patrimonio = Decimal("98765.43")
    snapshot.updated_at = datetime(2026, 11, 2)
    db.commit()
    payload = _projection_payload()
    payload["assumptions"]["as_of_date"] = "2026-11-12"
    response = client.post("/api/v1/planning/projection", json=payload)
    assert response.status_code == 200
    assert response.json()["initial_wealth_fact"]["amount"] == "98765.43"
    payload["initial_wealth"]["amount"] = "87654.32"
    assert client.post("/api/v1/planning/projection", json=payload).status_code == 422


def test_decimal_scale_is_not_rounded_by_preview_dto(preview_client):
    client, _, _ = preview_client
    resolver = Mock()
    resolver.resolve.return_value = _portfolio_fact(Decimal("123.4567"))
    app.dependency_overrides[planning.get_planning_portfolio_source_resolver] = lambda: resolver
    assert client.get(URL).json()["amount"] == "123.4567"
