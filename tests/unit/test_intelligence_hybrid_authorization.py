"""Domain-exact hybrid authorization tests for Deterministic Intelligence and persisted briefings.

Validates:
- Banking-only queries require Pierre scope and do not require Wealth scope.
- Wealth-only queries require wealth.read when WEALTH_SCOPE_ENABLED=True and do not require Pierre.
- Hybrid queries require BOTH domains.
- Persisted briefings re-validate LIVE certificates so revocation/expiry can never be bypassed.
- Cross-owner isolation prevents another user from reading persisted briefing runs.
"""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.intelligence import router as intelligence_router
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services import (
    deterministic_intelligence_orchestrator as orchestrator,
    intelligence_authorization as authz,
)
from backend.application.services.persistent_briefing_runs import (
    ensure_briefing_runs_table_for_tests,
)

FIXED_NOW = datetime(2026, 12, 14, 21, 0, 0, tzinfo=timezone.utc)


def _user(uid=None) -> UserResponseDTO:
    return UserResponseDTO(
        id=uid or uuid4(),
        name="Titular Teste",
        email="titular@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=FIXED_NOW,
        last_login_at=FIXED_NOW,
    )


def _memory_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session = Session(engine)
    ensure_briefing_runs_table_for_tests(session)
    return session


def _fake_banking_scope(db: Session, owner_id):
    return SimpleNamespace(
        db=db,
        owner_id=owner_id,
        certificate=SimpleNamespace(owner_id=owner_id, accounts=()),
    )


def _fake_wealth_scope(db: Session, owner_id):
    return SimpleNamespace(
        db=db,
        owner_id=owner_id,
        certificate=SimpleNamespace(owner_id=owner_id),
    )


class _StubCashflowQuery:
    def __init__(self, counter):
        self._counter = counter

    def get_monthly_observed_cashflow(self, db, month):
        self._counter["banking"] += 1
        return {
            "income_brl": "6000.00",
            "expense_brl": "3100.00",
            "transaction_count": 3,
            "provisional": False,
            "coverage": "GOVERNED_RECORDS_ONLY",
        }


def _stub_readers(monkeypatch):
    """Stub domain readers so tests verify authorization boundaries deterministically."""
    called = {"banking": 0, "wealth": 0, "monitor_domains": []}

    def fake_budget(month, user, scope):
        called["banking"] += 1
        return {
            "planned_brl": "2000.00",
            "realized_brl": "1200.00",
            "partial_month": False,
            "categories": [],
        }

    def fake_recurrences(*, as_of, include_occurrences=True, current_user, scope):
        assert include_occurrences is False
        called["banking"] += 1
        return None

    def fake_completeness(db, cert, months, current_month):
        called["banking"] += 1
        return {months[0]: {"state": "COMPLETE"}}

    def fake_monitor(user, scope, domain="ALL"):
        called["monitor_domains"].append(domain)
        return []

    def fake_income(db, user_id, ref_today):
        called["wealth"] += 1
        return {
            "state": "AVAILABLE",
            "month": "2026-11",
            "totals": [{"currency": "BRL", "amount": "450.00"}],
        }

    def fake_market_registry():
        called["wealth"] += 1
        return []

    def fake_pending(db, user_id):
        called["wealth"] += 1
        return []

    monkeypatch.setattr(orchestrator, "monthly_budget", fake_budget)
    monkeypatch.setattr(
        orchestrator,
        "GovernedFinancialQuery",
        lambda resolver: _StubCashflowQuery(called),
    )
    monkeypatch.setattr(orchestrator, "LedgerMoneyResolver", lambda accounts: None)
    monkeypatch.setattr(orchestrator, "list_recurring_expenses", fake_recurrences)
    monkeypatch.setattr(orchestrator, "read_monthly_completeness", fake_completeness)
    monkeypatch.setattr(orchestrator, "list_monitor_occurrences", fake_monitor)
    monkeypatch.setattr(orchestrator, "read_income", fake_income)
    monkeypatch.setattr(orchestrator, "market_registry", fake_market_registry)
    monkeypatch.setattr(orchestrator, "pending_myprofit_imports", fake_pending)
    monkeypatch.setattr(orchestrator, "_read_goal_monitoring_summary", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "_read_optional_observed_composition", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "WealthHomeReadService", lambda: SimpleNamespace(read=lambda *a, **kw: (_ for _ in ()).throw(ValueError("skip"))))
    return called


def _make_app(db: Session, active_user_holder: dict) -> TestClient:
    app = FastAPI()
    app.include_router(intelligence_router, prefix="/api/v1")

    def override_user():
        return active_user_holder["user"]

    def override_session():
        return authz.IntelligenceSessionContext(db=db, owner_id=active_user_holder["user"].id)

    app.dependency_overrides[get_current_user] = override_user
    app.dependency_overrides[authz.require_intelligence_session] = override_session
    return TestClient(app)


def test_wealth_only_allowed_without_pierre_and_never_touches_banking(monkeypatch):
    db = _memory_session()
    owner = _user()
    called = _stub_readers(monkeypatch)
    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", True)
    monkeypatch.setattr(authz, "_try_resolve_banking", lambda *a, **kw: None)
    monkeypatch.setattr(
        authz,
        "_try_resolve_wealth",
        lambda d, uid, cap: (_fake_wealth_scope(d, uid), None),
    )

    client = _make_app(db, {"user": owner})

    # Wealth-only insights succeed without Pierre
    res = client.get("/api/v1/intelligence/insights?month=2026-11&domain=WEALTH")
    assert res.status_code == 200
    assert called["wealth"] > 0
    assert called["banking"] == 0
    assert called["monitor_domains"][-1] == "MACRO"

    # Wealth-only briefing succeeds without Pierre
    res_b = client.get("/api/v1/intelligence/briefings/PORTFOLIO?month=2026-11")
    assert res_b.status_code == 200

    # Banking-only query is rejected with 403
    res_denied = client.get("/api/v1/intelligence/insights?month=2026-11&domain=BANKING")
    assert res_denied.status_code == 403
    assert res_denied.json()["detail"]["code"] == "INTELLIGENCE_BANKING_SCOPE_DENIED"

    # Hybrid query is rejected with 403
    res_hybrid = client.get("/api/v1/intelligence/insights?month=2026-11&domain=ALL")
    assert res_hybrid.status_code == 403
    assert res_hybrid.json()["detail"]["code"] == "INTELLIGENCE_BANKING_SCOPE_DENIED"


def test_banking_only_allowed_without_wealth_and_never_touches_wealth(monkeypatch):
    db = _memory_session()
    owner = _user()
    called = _stub_readers(monkeypatch)
    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", True)
    monkeypatch.setattr(
        authz,
        "_try_resolve_banking",
        lambda d, uid, cap: _fake_banking_scope(d, uid),
    )
    monkeypatch.setattr(authz, "_try_resolve_wealth", lambda *a, **kw: (None, None))

    client = _make_app(db, {"user": owner})

    # Banking-only insights succeed without Wealth
    res = client.get("/api/v1/intelligence/insights?month=2026-11&domain=BANKING")
    assert res.status_code == 200
    assert called["banking"] > 0
    assert called["wealth"] == 0
    assert called["monitor_domains"][-1] == "BUDGET"

    # Banking-only briefing succeeds
    res_b = client.get("/api/v1/intelligence/briefings/BUDGET?month=2026-11")
    assert res_b.status_code == 200

    # Banking-only intent succeeds
    res_q = client.get("/api/v1/intelligence/ask?intent=BUDGET&month=2026-11")
    assert res_q.status_code == 200
    assert res_q.json()["intent"] == "BUDGET"

    # Wealth-only query is rejected with 403
    res_w = client.get("/api/v1/intelligence/insights?month=2026-11&domain=WEALTH")
    assert res_w.status_code == 403
    assert res_w.json()["detail"]["code"] == "WEALTH_SCOPE_UNAVAILABLE"

    # Hybrid query is rejected with 403
    res_h = client.get("/api/v1/intelligence/briefings/MONTHLY?month=2026-11")
    assert res_h.status_code == 403
    assert res_h.json()["detail"]["code"] == "WEALTH_SCOPE_UNAVAILABLE"


def test_persisted_briefings_block_access_after_scope_revocation_or_expiry(monkeypatch):
    db = _memory_session()
    owner_a = _user()
    owner_b = _user()
    _stub_readers(monkeypatch)
    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", True)

    grants = {"banking": True, "wealth": True}
    monkeypatch.setattr(
        authz,
        "_try_resolve_banking",
        lambda d, uid, cap: _fake_banking_scope(d, uid) if grants["banking"] else None,
    )
    monkeypatch.setattr(
        authz,
        "_try_resolve_wealth",
        lambda d, uid, cap: (_fake_wealth_scope(d, uid), None) if grants["wealth"] else (None, None),
    )

    holder = {"user": owner_a}
    client = _make_app(db, holder)

    # Create persisted MONTHLY (hybrid) and BUDGET (banking) and PORTFOLIO (wealth) runs
    r_monthly = client.post(
        "/api/v1/intelligence/briefings/runs",
        json={"kind": "MONTHLY", "month": "2026-11", "idempotency_key": "hybrid-1"},
    )
    assert r_monthly.status_code == 200
    monthly_id = r_monthly.json()["run_id"]

    r_budget = client.post(
        "/api/v1/intelligence/briefings/runs",
        json={"kind": "BUDGET", "month": "2026-11", "idempotency_key": "banking-1"},
    )
    assert r_budget.status_code == 200
    budget_id = r_budget.json()["run_id"]

    r_portfolio = client.post(
        "/api/v1/intelligence/briefings/runs",
        json={"kind": "PORTFOLIO", "month": "2026-11", "idempotency_key": "wealth-1"},
    )
    assert r_portfolio.status_code == 200
    portfolio_id = r_portfolio.json()["run_id"]

    # With both grants active, list returns all 3
    list_all = client.get("/api/v1/intelligence/briefings/runs")
    assert list_all.status_code == 200
    assert {item["run_id"] for item in list_all.json()["items"]} == {
        monthly_id,
        budget_id,
        portfolio_id,
    }

    # Revoke Wealth scope: persisted MONTHLY & PORTFOLIO cannot be read; only BUDGET remains visible!
    grants["wealth"] = False
    assert client.get(f"/api/v1/intelligence/briefings/runs/{monthly_id}").status_code == 403
    assert client.get(f"/api/v1/intelligence/briefings/runs/{portfolio_id}").status_code == 403
    assert client.get(f"/api/v1/intelligence/briefings/runs/{budget_id}").status_code == 200

    list_banking_only = client.get("/api/v1/intelligence/briefings/runs")
    assert list_banking_only.status_code == 200
    assert [item["run_id"] for item in list_banking_only.json()["items"]] == [budget_id]

    # Revoke Banking and restore Wealth: only PORTFOLIO remains visible!
    grants["banking"] = False
    grants["wealth"] = True
    assert client.get(f"/api/v1/intelligence/briefings/runs/{budget_id}").status_code == 403
    assert client.get(f"/api/v1/intelligence/briefings/runs/{monthly_id}").status_code == 403
    assert client.get(f"/api/v1/intelligence/briefings/runs/{portfolio_id}").status_code == 200

    list_wealth_only = client.get("/api/v1/intelligence/briefings/runs")
    assert list_wealth_only.status_code == 200
    assert [item["run_id"] for item in list_wealth_only.json()["items"]] == [portfolio_id]

    # Revoke BOTH scopes: list returns 403 (fail-closed)
    grants["wealth"] = False
    assert client.get("/api/v1/intelligence/briefings/runs").status_code == 403

    # Restore both scopes and verify cross-owner isolation (owner B cannot see owner A's runs)
    grants["banking"] = True
    grants["wealth"] = True
    holder["user"] = owner_b
    assert client.get(f"/api/v1/intelligence/briefings/runs/{monthly_id}").status_code == 404
    assert client.get("/api/v1/intelligence/briefings/runs").json()["items"] == []
