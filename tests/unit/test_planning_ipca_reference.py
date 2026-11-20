"""Authenticated read of SGS 433 over disposable monthly observations."""

from dataclasses import replace
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.planning_ipca_reference import planning_ipca_now
from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.database.session import get_db
from backend.domains.external_context import RegistryKey, Unit
from backend.infrastructure.persistence.models.external_context import (
    ExternalObservationVersionModel,
    ExternalSeriesSyncStateModel,
)
from backend.infrastructure.persistence.repositories.external_context import ExternalSeriesSyncStateRepository
from backend.main import app
from test_external_reference_context import _event
from test_planning_goal_context_api import _current_user
from test_planning_selic_reference import NOW, TODAY, _session_factory


KEY = RegistryKey.BCB_SGS_IPCA_MONTHLY
URL = f"/api/v1/planning/ipca-reference?as_of_date={TODAY}"
OCTOBER = (date(2026, 10, 1), date(2026, 10, 31))


@pytest.fixture
def ipca_client():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    ExternalObservationVersionModel.__table__.create(engine)
    ExternalSeriesSyncStateModel.__table__.create(engine)
    overrides = app.dependency_overrides.copy()
    app.dependency_overrides.update({
        get_db: _session_factory(engine),
        get_current_user: _current_user,
        planning_ipca_now: lambda: NOW,
    })
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides)
        engine.dispose()


def seed(engine, *, amount="0.35", period=OCTOBER, instant=NOW - timedelta(minutes=1), covered=False):
    with Session(engine) as session:
        store = ExternalObservationStoreService(session, utc_clock=lambda: instant)
        recorded = store.ingest(_event(
            registry_key=KEY,
            value_text=amount,
            period_start=period[0],
            period_end=period[1],
            known_from=instant,
        ).observation).event
        if covered:
            state = store.get_sync_state(KEY)
            ExternalSeriesSyncStateRepository(session).save(replace(state, coverage_end=TODAY))
            session.commit()
        return recorded


@pytest.mark.parametrize("amount", ["0.35", "0.00", "-0.05"])
def test_monthly_read_preserves_exact_signed_value_period_and_provenance(ipca_client, amount):
    client, engine = ipca_client
    recorded = seed(engine, amount=amount, covered=True)
    statements = []
    event.listen(engine, "before_cursor_execute", lambda conn, cursor, sql, *args: statements.append(sql))
    response = client.get(URL)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert (body["status"], body["freshness"]) == ("AVAILABLE", "CURRENT")
    assert body["observation"] == {
        "provider": "BCB_SGS", "series_id": "433", "unit": "PERCENT_MONTHLY_CHANGE",
        "source_name": "IBGE", "value": amount, "reference_period_end": "2026-10-31",
        "known_from": recorded.known_from.isoformat().replace("+00:00", "Z"),
        "source_url": recorded.observation.provenance.source_url,
        "license_id": recorded.observation.provenance.license_id,
    }
    assert statements and all(sql.lstrip().upper().startswith("SELECT") for sql in statements)


@pytest.mark.parametrize("scenario", ["absent", "future-period", "future-knowledge"])
def test_no_observation_outside_both_cuts(ipca_client, scenario):
    client, engine = ipca_client
    if scenario == "future-period":
        seed(engine, period=(date(2026, 11, 1), date(2026, 11, 30)))
    if scenario == "future-knowledge":
        seed(engine, instant=NOW + timedelta(minutes=1))
    body = client.get(URL).json()
    assert body["status"] == "NO_OBSERVATION"
    assert body["observation"] is body["freshness"] is None


def test_last_known_without_coverage_is_informative_only(ipca_client):
    client, engine = ipca_client
    seed(engine)
    body = client.get(URL).json()
    assert (body["status"], body["freshness"]) == ("UNCONFIRMED_FRESHNESS", "UNKNOWN")
    assert body["observation"]["value"] == "0.35"


@pytest.mark.parametrize("field", ["series", "unit"])
def test_incompatible_observations_are_not_exposed(ipca_client, monkeypatch, field):
    client, engine = ipca_client
    recorded = seed(engine)
    observation = recorded.observation
    if field == "series":
        recorded = _event()
    else:
        content = replace(observation.content, unit=Unit.PERCENT_PER_DAY)
        recorded = replace(recorded, observation=replace(observation, content=content))
    monkeypatch.setattr(ExternalObservationStoreService, "get_latest_series_as_of", lambda *a, **k: recorded)
    body = client.get(URL).json()
    assert body["status"] == "INVALID_OBSERVATION"
    assert body["observation"] is None


@pytest.mark.parametrize("invalid_fields", [
    {"value_text": "NaN"},
    {"source_url": "https://example.test"},
])
def test_corrupt_content_or_provenance_is_refused_by_existing_store(ipca_client, invalid_fields):
    client, engine = ipca_client
    seed(engine)
    with engine.begin() as connection:
        connection.execute(update(ExternalObservationVersionModel).values(**invalid_fields))
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "IPCA_REFERENCE_READ_FAILED"}}


def test_authentication_out_of_scope_and_storage_failure(ipca_client, monkeypatch):
    client, _ = ipca_client
    del app.dependency_overrides[get_current_user]
    assert client.get(URL).status_code == 401
    app.dependency_overrides[get_current_user] = _current_user

    def broken(*args, **kwargs):
        raise RuntimeError("private storage detail")

    monkeypatch.setattr(ExternalObservationStoreService, "get_latest_series_as_of", broken)
    for day in (TODAY - timedelta(days=1), TODAY + timedelta(days=1)):
        assert client.get(f"/api/v1/planning/ipca-reference?as_of_date={day}").json()["status"] == "DATE_OUT_OF_SCOPE"
    assert client.get(URL + "&series_id=432").status_code == 422
    assert client.get(URL + f"&as_of_date={TODAY}").status_code == 422
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "IPCA_REFERENCE_READ_FAILED"}}
    assert response.headers["cache-control"] == "no-store"
