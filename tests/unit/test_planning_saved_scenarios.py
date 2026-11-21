from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.planning_saved_scenarios import router
from backend.application.services.saved_scenarios import utc_now
from backend.core.config import settings
from backend.database.session import get_db
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.saved_scenario_tables import creation_receipts, saved_scenarios


URL = "/saved-scenarios"
START = datetime(2026, 11, 21, tzinfo=timezone.utc)
PREVIOUS = "b7e2d1a4c9f3"
REVISION = "6fd2e1b4a9c7"
PAYLOAD = {
    "name": " Cenário sintético ",
    "projection": {
        "initial_wealth": {"source": "USER_PROVIDED_SCENARIO", "amount": "9007199254740993.33",
                           "observed_at": "2026-11-19T12:30:00.125-03:00"},
        "assumptions": {
            "as_of_date": "2026-11-20", "scenario_monthly_contribution": "25.50",
            "expected_return_rate": "0.00000000000001", "return_type": "NOMINAL", "output_mode": "REAL",
            "inflation_rate": "0.0400", "horizon_months": 12, "target_date": None,
            "rate_basis": "EFFECTIVE_ANNUAL", "contribution_timing": "END_OF_MONTH",
        },
    },
}


@pytest.fixture
def migrated(tmp_path, monkeypatch):
    db = tmp_path / "synthetic-scenarios.sqlite"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db.as_posix()}")
    engine = sa.create_engine(f"sqlite:///{db.as_posix()}")

    @sa.event.listens_for(engine, "connect")
    def enforce_fk(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    UserModel.__table__.create(engine)
    config = Config("alembic.ini")
    command.stamp(config, PREVIOUS)
    command.upgrade(config, REVISION)
    yield engine, config
    engine.dispose()


@pytest.fixture
def api(migrated):
    engine, _ = migrated
    identities = {label: uuid4() for label in ("owner", "other")}
    with engine.begin() as connection:
        for label, identity in identities.items():
            connection.execute(UserModel.__table__.insert().values(
                id=identity, email=f"{label}@example.test", name=label, hashed_password="synthetic",
                role="VIEWER", is_active=True, is_verified=True, created_at=START,
            ))
    app = FastAPI()
    app.include_router(router)
    clock = [START]

    def auth(request: Request):
        identity = identities.get(request.headers.get("X-Test-Identity"))
        if identity is None:
            raise HTTPException(401)
        return SimpleNamespace(id=identity)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides.update({get_current_user: auth, get_db: session, utc_now: lambda: clock[0]})
    return TestClient(app), clock, engine


def headers(key="initial", identity="owner"):
    return {"Idempotency-Key": key, "X-Test-Identity": identity}


def create(client, key="initial", payload=PAYLOAD, identity="owner"):
    return client.post(URL, json=payload, headers=headers(key, identity))


def test_migration_roundtrip(migrated):
    engine, config = migrated
    for table in (saved_scenarios, creation_receipts):
        inspected = sa.inspect(engine)
        assert inspected.has_table(table.name)
        assert inspected.get_foreign_keys(table.name)[0]["referred_table"] == "users"
        assert {c["name"] for c in inspected.get_columns(table.name)} == set(table.c.keys())
    command.downgrade(config, PREVIOUS)
    assert set(sa.inspect(engine).get_table_names()) == {"users", "alembic_version"}
    command.upgrade(config, REVISION)
    assert sa.inspect(engine).has_table(saved_scenarios.name)


def test_lifecycle_exact_values_and_non_enumeration(api):
    client, _, engine = api
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=headers()).json() == []
    created = create(client)
    assert created.status_code == 201
    path = f"{URL}/{created.json()['id']}"
    assert create(client).json() == created.json()
    with Session(engine) as separate_connection:
        assert separate_connection.scalar(sa.select(sa.func.count()).select_from(saved_scenarios)) == 1
    current = client.get(path, headers=headers()).json()
    assert current["name"] == PAYLOAD["name"].strip()
    assert current["provenance"] == "ASSUMPTION"
    assert current["projection"]["assumptions"] == PAYLOAD["projection"]["assumptions"]
    assert current["projection"]["initial_wealth"]["amount"] == PAYLOAD["projection"]["initial_wealth"]["amount"]
    assert datetime.fromisoformat(current["projection"]["initial_wealth"]["observed_at"]) == datetime.fromisoformat(
        PAYLOAD["projection"]["initial_wealth"]["observed_at"]
    )
    assert "owner_id" not in current
    assert client.get(URL, headers=headers(identity="other")).json() == []
    other = headers(identity="other")
    absent = client.get(f"{URL}/{uuid4()}", headers=headers())
    for response in (client.get(path, headers=other),
                     client.put(path, headers=other, json={**PAYLOAD, "expected_revision": 1}),
                     client.delete(f"{path}?expected_revision=1", headers=other)):
        assert response.status_code == 404 and response.json() == absent.json()

    update = {**PAYLOAD, "name": "Atualizado", "expected_revision": 1}
    assert client.put(path, headers=headers(), json=update).json()["revision"] == 2
    assert client.put(path, headers=headers(), json=update).status_code == 409
    assert client.delete(f"{path}?expected_revision=1", headers=headers()).status_code == 409
    assert create(client).json() == created.json()
    assert client.get(path, headers=headers()).json()["name"] == "Atualizado"
    deleted = client.delete(f"{path}?expected_revision=2", headers=headers())
    assert deleted.status_code == 204 and not deleted.content
    assert create(client).json() == absent.json()
    assert client.get(path, headers=headers()).json() == absent.json()


def test_idempotency_canonicalization_expiry_and_owner_scope(api):
    client, clock, _ = api
    initial = create(client).json()
    equivalent = deepcopy(PAYLOAD)
    equivalent["name"] = equivalent["name"].strip()
    equivalent["projection"]["initial_wealth"]["observed_at"] = "2026-11-19T15:30:00.125Z"
    equivalent["projection"]["assumptions"]["scenario_monthly_contribution"] = "25.5"
    clock[0] = START + timedelta(hours=24, microseconds=-1)
    assert create(client, payload=equivalent).json() == initial
    assert create(client, payload={**PAYLOAD, "name": "Diferente"}).status_code == 409
    assert create(client, key="new").json()["id"] != initial["id"]
    assert create(client, identity="other").status_code == 201
    clock[0] = START + timedelta(hours=24)
    assert create(client).json()["id"] != initial["id"]


def test_concurrent_requests_create_once_and_update_once(api):
    client, _, _ = api
    with ThreadPoolExecutor(max_workers=4) as workers:
        replies = list(workers.map(lambda _: create(client), range(4)))
        assert sorted(response.status_code for response in replies) == [200, 200, 200, 201]
        assert len({response.json()["id"] for response in replies}) == 1
        path = f"{URL}/{replies[0].json()['id']}"
        updates = list(workers.map(
            lambda i: client.put(path, json={**PAYLOAD, "name": f"Cenário {i}", "expected_revision": 1},
                                 headers=headers()), range(4),
        ))
    assert sorted(response.status_code for response in updates) == [200, 409, 409, 409]


@pytest.mark.parametrize("key,value", [("amount", "0.001"), ("amount", 0), ("amount", "-1"),
                                        ("source", "GOAL_CURRENT_AMOUNT"), ("observed_at", "2026-11-20T12:00:00")])
def test_invalid_or_unauthorized_premises(api, key, value):
    client, _, _ = api
    invalid = deepcopy(PAYLOAD)
    invalid["projection"]["initial_wealth"][key] = value
    assert create(client, payload=invalid).status_code == 422
    assert create(client, payload={**PAYLOAD, "owner_id": str(uuid4())}).status_code == 422
    assert client.get(URL, headers=headers()).json() == []


def test_failed_write_rolls_back_receipt_and_incompatible_scenario_remains_deletable(api):
    client, _, engine = api
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER synthetic_failure BEFORE INSERT ON planning_saved_scenarios "
            "BEGIN SELECT RAISE(ABORT, 'synthetic private database error'); END"
        )
    failed = create(client)
    assert failed.status_code == 500 and "synthetic private" not in failed.text
    with engine.begin() as connection:
        assert connection.scalar(sa.select(sa.func.count()).select_from(creation_receipts)) == 0
        connection.exec_driver_sql("DROP TRIGGER synthetic_failure")
    created = create(client)
    assert created.status_code == 201
    path = f"{URL}/{created.json()['id']}"
    with engine.begin() as connection:
        connection.execute(sa.update(saved_scenarios).values(contract_version=2))
    assert client.get(path, headers=headers()).status_code == 409
    assert client.get(URL, headers=headers()).json()[0]["contract_version"] == 2
    assert client.delete(f"{path}?expected_revision=1", headers=headers()).status_code == 204
