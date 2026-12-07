from types import SimpleNamespace
from uuid import UUID
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import market
from backend.database.session import get_db
from backend.domains.market.technical import DailyPrice
from backend.integrations.brapi.provider import BrapiHistory


def _client(owner_allowed=True):
    app = FastAPI()
    app.include_router(market.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=UUID(int=1))
    app.dependency_overrides[get_db] = lambda: object()
    if not owner_allowed:
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=UUID(int=2))
    return app


def test_market_get_requires_auth_and_admitted_registry(monkeypatch):
    app = _client()
    monkeypatch.setattr(market, "_owner", lambda db, user: None)
    def read(db, key, days):
        if days not in {30, 90, 365, 730}:
            raise ValueError("period")
        return {"key": key.value, "days": days}
    monkeypatch.setattr(market, "read_market_series", read)
    client = TestClient(app)
    assert len(client.get("/api/v1/market/indicators").json()) == 5
    assert client.get("/api/v1/market/indicators/BCB_SGS_SELIC_TARGET?days=30").json() == {
        "key": "BCB_SGS_SELIC_TARGET", "days": 30}
    assert client.get("/api/v1/market/indicators/NOT_ADMITTED").status_code == 404
    assert client.get("/api/v1/market/indicators/BCB_SGS_SELIC_TARGET?days=31").status_code == 422
    app.dependency_overrides.pop(get_current_user)
    assert client.get("/api/v1/market/indicators").status_code == 401


def test_market_owner_isolation_and_local_refresh_boundary(monkeypatch):
    app = _client(owner_allowed=False)
    def denied(db, user):
        raise HTTPException(403, detail={"code": "MARKET_OWNER_REQUIRED"})
    monkeypatch.setattr(market, "_owner", denied)
    client = TestClient(app)
    assert client.get("/api/v1/market/indicators").status_code == 403
    assert client.post("/api/v1/market/indicators/BCB_SGS_CDI/refresh").status_code == 403


def test_radar_is_owner_scoped_and_never_requests_unadmitted_provider(monkeypatch):
    app = _client()
    monkeypatch.setattr(market, "_owner", lambda db, user: None)
    class Result:
        def first(self):
            return ("ABCD3",)
    class Database:
        def execute(self, query):
            assert "watchlist_entries" in str(query)
            return Result()
    app.dependency_overrides[get_db] = Database
    monkeypatch.setattr(market, "market_data_service", None, raising=False)
    client = TestClient(app)
    response = client.get("/api/v1/market/radar/B3/ABCD3")
    assert response.status_code == 200
    assert response.json()["state"] == "SOURCE_NOT_ADMITTED"
    assert response.json()["last_observed"] is None
    class Missing:
        def execute(self, query):
            return SimpleNamespace(first=lambda: None)
    app.dependency_overrides[get_db] = Missing
    assert client.get("/api/v1/market/radar/B3/ABCD3").status_code == 404
    assert client.get("/api/v1/market/radar/UNKNOWN/ABCD3").status_code == 422
    app.dependency_overrides.pop(get_current_user)
    assert client.get("/api/v1/market/radar/B3/ABCD3").status_code == 401


def test_explore_requires_explicit_distinct_admitted_assets_and_auth(monkeypatch):
    app = _client()
    monkeypatch.setattr(market, "_owner", lambda db, user: None)
    class Database:
        def rollback(self):
            pass
    app.dependency_overrides[get_db] = Database
    calls = []
    class Service:
        def get_brapi_adjusted_history(self, market_key, symbol, period):
            calls.append((market_key, symbol, period))
            prices = [DailyPrice("B3", symbol, "BRL", "ADJUSTED", date(2026, 12, day),
                                 Decimal(str(value)), datetime(2026, 12, 3, tzinfo=timezone.utc), "BRAPI_FREE")
                      for day, value in ((1, 100), (2, 110))]
            return BrapiHistory("AVAILABLE", tuple(prices))
    monkeypatch.setattr(market, "market_data_service", Service())
    client = TestClient(app)
    body = {"assets": [{"market": "B3", "symbol": symbol} for symbol in ("PETR4", "VALE3")],
            "period": "3mo"}
    response = client.post("/api/v1/market/explore/compare", json=body)
    assert response.status_code == 200
    assert response.json()["base_date"] == "2026-12-01"
    assert len(calls) == 2
    assert client.post("/api/v1/market/explore/compare", json={**body, "assets": [body["assets"][0]] * 2}).status_code == 422
    assert client.post("/api/v1/market/explore/compare", json={**body, "assets": [body["assets"][0]]}).status_code == 422
    assert client.post("/api/v1/market/explore/compare", json={**body, "assets": [
        body["assets"][0], {"market": "B3", "symbol": "UNKNOWN"}]}).status_code == 422
    assert len(calls) == 2
    app.dependency_overrides.pop(get_current_user)
    assert client.post("/api/v1/market/explore/compare", json=body).status_code == 401


def test_radar_uses_explicit_brapi_observations_without_portfolio_authority(monkeypatch):
    app = _client()
    monkeypatch.setattr(market, "_owner", lambda db, user: None)
    class Database:
        def execute(self, query):
            return SimpleNamespace(first=lambda: ("PETR4",))
        def rollback(self):
            pass
    app.dependency_overrides[get_db] = Database
    calls = []
    class Service:
        def get_brapi_adjusted_history(self, market_key, symbol, period="3mo", *, force=False):
            calls.append((market_key, symbol, force))
            prices = tuple(DailyPrice("B3", "PETR4", "BRL", "ADJUSTED", date(2026, 12, day),
                                      Decimal(str(value)), datetime(2026, 12, 3, tzinfo=timezone.utc),
                                      "BRAPI_FREE") for day, value in ((1, 100), (2, 110)))
            return BrapiHistory("AVAILABLE", prices)
    monkeypatch.setattr(market, "market_data_service", Service())
    client = TestClient(app)
    response = client.get("/api/v1/market/radar/B3/PETR4?refresh=true")
    assert response.status_code == 200
    assert response.json()["last_observed"]["value"] == "110"
    assert response.json()["portfolio_valuation_authority"] is False
    assert response.json()["coverage"] == "OBSERVED_SESSIONS_ONLY"
    assert calls == [("B3", "PETR4", True)]


def test_cvm_public_fact_route_is_bounded_authenticated_and_not_ticker_joined(monkeypatch):
    app = _client()
    monkeypatch.setattr(market, "_owner", lambda db, user: None)
    class Database:
        def rollback(self):
            pass
    app.dependency_overrides[get_db] = Database
    calls = []
    class Service:
        def get_cvm_public_facts(self, dataset):
            calls.append(dataset)
            return {"state": "AVAILABLE", "entity_kind": "COMPANY",
                    "instrument_mapping": "UNVERIFIED", "facts": []}
    monkeypatch.setattr(market, "market_data_service", Service())
    client = TestClient(app)
    result = client.get("/api/v1/market/fundamentals/cvm/PETROBRAS_DFP_2025")
    assert result.status_code == 200
    assert result.json()["instrument_mapping"] == "UNVERIFIED"
    assert calls == ["PETROBRAS_DFP_2025"]
    assert client.get("/api/v1/market/fundamentals/cvm/ANY_TICKER").status_code == 404
    assert calls == ["PETROBRAS_DFP_2025"]
    app.dependency_overrides.pop(get_current_user)
    assert client.get("/api/v1/market/fundamentals/cvm/PETROBRAS_DFP_2025").status_code == 401


def test_official_news_and_annual_fundamentals_require_owner_and_auth(monkeypatch):
    app = _client()
    monkeypatch.setattr(market, "_owner", lambda db, user: None)
    class Database:
        def rollback(self):
            pass
    app.dependency_overrides[get_db] = Database
    calls = []
    class Service:
        def get_cvm_official_events(self):
            calls.append("ipe")
            return {"state": "AVAILABLE", "events": [], "instrument_mapping": "UNVERIFIED"}
        def get_cvm_fca_instrument_evidence(self, year=2026):
            calls.append(f"fca-{year}")
            return {"state": "AVAILABLE", "links": [{"symbol": "PETR4", "as_of": "2026-01-01"}]}
        def get_cvm_annual_comparison(self):
            calls.append("annual")
            return {"state": "PARTIAL", "metrics": {}, "instrument_mapping": "UNVERIFIED"}
    monkeypatch.setattr(market, "market_data_service", Service())
    client = TestClient(app)
    assert client.get("/api/v1/market/news/cvm").json()["instrument_mapping"] == "UNVERIFIED"
    agenda = client.get("/api/v1/market/announced-distributions/cvm").json()
    assert agenda["state"] == "EVIDENCE_REQUIRED"
    assert agenda["announced_events"] == []
    assert client.get("/api/v1/market/instruments/cvm-fca").json()["links"][0]["as_of"] == "2026-01-01"
    assert client.get("/api/v1/market/instruments/cvm-fca?year=2024").status_code == 200
    assert client.get("/api/v1/market/instruments/cvm-fca?year=2023").status_code == 422
    assert client.get("/api/v1/market/fundamentals/cvm-annual-comparison").json()["state"] == "PARTIAL"
    assert calls == ["ipe", "ipe", "fca-2026", "fca-2024", "annual"]
    app.dependency_overrides.pop(get_current_user)
    assert client.get("/api/v1/market/news/cvm").status_code == 401
    assert client.get("/api/v1/market/announced-distributions/cvm").status_code == 401
    assert client.get("/api/v1/market/instruments/cvm-fca").status_code == 401
    assert client.get("/api/v1/market/fundamentals/cvm-annual-comparison").status_code == 401
    assert calls == ["ipe", "ipe", "fca-2026", "fca-2024", "annual"]
