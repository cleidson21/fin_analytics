from types import SimpleNamespace
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import market
from backend.database.session import get_db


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
