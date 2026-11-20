"""Planning SGS 432 contract over disposable observations and acquisition evidence."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.planning_selic_reference import planning_selic_now
from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.database.session import get_db
from backend.domains.external_context import RegistryKey, Unit
from backend.infrastructure.persistence.models.external_context import (
    ExternalObservationVersionModel,
    ExternalSeriesSyncStateModel,
)
from backend.main import app
from test_external_reference_context import _event
from test_planning_goal_context_api import _current_user


NOW = datetime(2026, 11, 19, 18, tzinfo=timezone.utc)
TODAY = NOW.date()
URL = "/api/v1/planning/selic-reference?as_of_date=2026-11-19"


@pytest.fixture
def selic_client():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    ExternalObservationVersionModel.__table__.create(engine)
    ExternalSeriesSyncStateModel.__table__.create(engine)
    overrides = app.dependency_overrides.copy()
    app.dependency_overrides.update({
        get_db: _session_factory(engine),
        get_current_user: _current_user,
        planning_selic_now: lambda: NOW,
    })
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides)
        engine.dispose()


def _session_factory(engine):
    def get_session():
        with Session(engine) as session:
            yield session
    return get_session


def seed(engine, *, amount="12.35", period=TODAY, instant=NOW - timedelta(minutes=1)):
    with Session(engine) as session:
        store = ExternalObservationStoreService(session, utc_clock=lambda: instant)
        return store.ingest(_event(
            registry_key=RegistryKey.BCB_SGS_SELIC_TARGET,
            value_text=amount,
            period_start=period,
            period_end=period,
            known_from=instant,
        ).observation).event


def test_current_observation_is_decimal_exact_read_only_and_attributed(selic_client):
    client, engine = selic_client
    recorded = seed(engine)
    statements = []
    event.listen(engine, "before_cursor_execute", lambda conn, cursor, sql, *args: statements.append(sql))
    response = client.get(URL)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["status"] == "AVAILABLE"
    assert body["freshness"] == "CURRENT"
    assert body["observation"] == {
        "provider": "BCB_SGS", "series_id": "432", "unit": "PERCENT_PER_YEAR",
        "value": "12.35", "observation_date": TODAY.isoformat(),
        "known_from": recorded.known_from.isoformat().replace("+00:00", "Z"),
        "source_url": recorded.observation.provenance.source_url,
        "license_id": recorded.observation.provenance.license_id,
    }
    assert statements and all(sql.lstrip().upper().startswith("SELECT") for sql in statements)


@pytest.mark.parametrize(("which", "status"), [
    ("absent", "NO_OBSERVATION"),
    ("future", "NO_OBSERVATION"),
    ("unknown-at-consultation", "NO_OBSERVATION"),
    ("stale-coverage", "UNCONFIRMED_FRESHNESS"),
    ("invalid-rate", "INVALID_OBSERVATION"),
])
def test_unavailable_reference_does_not_get_a_copyable_status(selic_client, which, status):
    client, engine = selic_client
    if which == "future":
        seed(engine, period=TODAY + timedelta(days=1))
    elif which == "unknown-at-consultation":
        seed(engine, instant=NOW + timedelta(minutes=1))
    elif which == "stale-coverage":
        seed(engine, period=TODAY - timedelta(days=1))
    elif which == "invalid-rate":
        seed(engine, amount="-100.00")

    response = client.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == status
    assert body["freshness"] != "CURRENT"
    assert (body["observation"] is not None) == (which == "stale-coverage")


@pytest.mark.parametrize("which", ["series", "unit"])
def test_incompatible_reference_is_refused(selic_client, monkeypatch, which):
    client, engine = selic_client
    recorded = seed(engine)
    if which == "series":
        recorded = _event()
    else:
        observation = replace(recorded.observation, content=replace(recorded.observation.content, unit=Unit.PERCENT_PER_DAY))
        recorded = replace(recorded, observation=observation)
    monkeypatch.setattr(ExternalObservationStoreService, "get_latest_series_as_of", lambda *a, **k: recorded)
    assert client.get(URL).json()["status"] == "INVALID_OBSERVATION"


def test_out_of_scope_dates_and_series_parameters_do_not_access_store(selic_client, monkeypatch):
    client, _ = selic_client
    def forbidden(*args, **kwargs):
        pytest.fail("Read boundary must not run")
    monkeypatch.setattr(ExternalObservationStoreService, "get_latest_series_as_of", forbidden)
    for day in (date(2026, 11, 18), date(2026, 11, 20)):
        assert client.get(f"/api/v1/planning/selic-reference?as_of_date={day}").json()["status"] == "DATE_OUT_OF_SCOPE"
    assert client.get(URL + "&series_id=11").status_code == 422
    assert client.get(URL + "&as_of_date=2026-11-19").status_code == 422


def test_authentication_and_sanitized_storage_errors(selic_client, monkeypatch):
    client, _ = selic_client
    del app.dependency_overrides[get_current_user]
    assert client.get(URL).status_code == 401
    app.dependency_overrides[get_current_user] = _current_user

    def broken(*args, **kwargs):
        raise RuntimeError("private storage detail")
    monkeypatch.setattr(ExternalObservationStoreService, "get_latest_series_as_of", broken)
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "SELIC_REFERENCE_READ_FAILED"}}
    assert response.headers["cache-control"] == "no-store"
