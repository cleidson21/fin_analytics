"""The new read and transient simulation surfaces require an authenticated user."""

from fastapi.testclient import TestClient

from backend.main import app


def test_new_surfaces_reject_anonymous_requests():
    paths = [
        "/api/v1/intelligence/insights",
        "/api/v1/intelligence/briefings/MONTHLY",
        "/api/v1/intelligence/ask?intent=BUDGET",
        "/api/v1/operations/status",
        "/api/v1/investments/allocation/manual-simulation/classes",
    ]
    with TestClient(app) as client:
        for path in paths:
            assert client.get(path).status_code == 401, path
        assert client.post("/api/v1/investments/allocation/manual-simulation", json={}).status_code == 401
