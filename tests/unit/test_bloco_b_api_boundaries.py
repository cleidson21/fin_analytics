"""The new read and transient simulation surfaces require an authenticated user."""

from fastapi.testclient import TestClient

from backend.main import app


def test_new_surfaces_reject_anonymous_requests():
    paths = [
        "/api/v1/intelligence/insights",
        "/api/v1/intelligence/briefings/MONTHLY",
        "/api/v1/intelligence/ask?intent=BUDGET",
        "/api/v1/operations/status",
        "/api/v1/operations/database",
        "/api/v1/operations/backups",
        "/api/v1/governance/reconciliation/diagnostics",
        "/api/v1/investments/allocation/manual-simulation/classes",
    ]
    with TestClient(app) as client:
        for path in paths:
            assert client.get(path).status_code == 401, path
        assert client.post("/api/v1/investments/allocation/manual-simulation", json={}).status_code == 401


def test_credentialed_cors_accepts_only_local_frontend_origin():
    with TestClient(app) as client:
        allowed = client.options("/api/v1/operations/status", headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        })
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
        denied = client.options("/api/v1/operations/status", headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        })
        assert denied.status_code == 400
        assert "access-control-allow-origin" not in denied.headers
