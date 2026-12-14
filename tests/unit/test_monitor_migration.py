"""MON.v1 additive schema on the official Alembic chain, never the real DB."""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.wealth import require_wealth_scope
from backend.api.routers import monitor
from backend.domains.market.monitor import MonitorFact
from backend.domain.enums.user_role import UserRole


@pytest.mark.parametrize("kind,unit,currency", [
    ("ASSET_PRICE", "PRICE", "BRL"), ("RSI14", "RSI", None),
])
def test_rule_without_operational_evaluator_cannot_be_created(kind, unit, currency):
    from fastapi import HTTPException
    body = monitor.RuleInput(kind=kind, entity_key="B3:PETR4", operator="GT",
                             threshold="10", unit=unit, currency=currency)
    with pytest.raises(HTTPException) as error:
        monitor._validate_input(body)
    assert error.value.status_code == 422
    assert error.value.detail == {"code": "MONITOR_EVALUATOR_UNAVAILABLE"}
from backend.infrastructure.persistence.models.sync_log import SyncLogModel
from backend.infrastructure.persistence.models.user import UserModel


def test_monitor_chain_owner_audit_and_idempotent_occurrence(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'monitor.db').as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    engine = sa.create_engine(url)
    SyncLogModel.__table__.create(engine)
    config = Config("alembic.ini")
    command.upgrade(config, "08aabd3f3f30")
    with engine.begin() as connection:
        for table in ("transactions", "accounts", "categories"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
    command.upgrade(config, "8a1fe46d6dcc")
    legacy = Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8")
    with engine.begin() as connection:
        connection.connection.driver_connection.executescript(legacy)
    command.upgrade(config, "5a42c9d1e730")

    owner, other = uuid4(), uuid4()
    with Session(engine) as db:
        for identity, email in ((owner, "monitor1@example.test"), (other, "monitor2@example.test")):
            db.add(UserModel(id=identity, name="Synthetic", email=email, hashed_password="unused",
                             is_active=True, is_verified=True, role=UserRole.VIEWER,
                             created_at=datetime(2026, 12, 1, tzinfo=timezone.utc)))
        db.flush()
        values = {"id": uuid4().hex, "owner": owner.hex, "now": datetime.now(timezone.utc).isoformat()}
        db.execute(sa.text("INSERT INTO monitor_rules(id,user_id,kind,entity_key,operator,threshold,unit,state,revision,created_at,updated_at) "
                           "VALUES (:id,:owner,'MACRO','BCB_SGS_CDI','GT','10','PERCENT_PER_DAY','ENABLED',1,:now,:now)"), values)
        db.execute(sa.text("INSERT INTO monitor_rule_events(rule_id,user_id,revision,action,snapshot_json,changed_at) "
                           "VALUES (:id,:owner,1,'CREATE','{}',:now)"), values)
        assert db.execute(sa.text("SELECT count(*) FROM monitor_rules WHERE user_id=:owner"),
                          {"owner": other.hex}).scalar_one() == 0
        with pytest.raises(sa.exc.IntegrityError):
            with db.begin_nested():
                db.execute(sa.text("INSERT INTO monitor_rule_events(rule_id,user_id,revision,action,snapshot_json,changed_at) "
                                   "VALUES (:id,:owner,1,'CREATE','{}',:now)"), values)
        with pytest.raises(sa.exc.DatabaseError):
            with db.begin_nested():
                db.execute(sa.text("UPDATE monitor_rule_events SET action='UPDATE' WHERE rule_id=:id"), values)
        db.commit()
    with Session(engine) as db:
        class Scope:
            def __init__(self, session):
                self.db = session

            def begin_write(self, _capability):
                self.db.rollback()
                self.db.execute(sa.text("BEGIN IMMEDIATE"))

        scope = Scope(db)
        app = FastAPI()
        app.include_router(monitor.router, prefix="/api/v1")
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner)
        app.dependency_overrides[require_wealth_scope] = lambda: scope
        monkeypatch.setattr(monitor, "_fact", lambda *_: MonitorFact(
            "12.5", "PERCENT_PER_DAY", None, "2026-12-03", "BCB_SGS", "AVAILABLE", "observation:1"))
        client = TestClient(app)
        body = {"kind": "MACRO", "entity_key": "BCB_SGS_CDI", "operator": "GT", "threshold": "10",
                "unit": "PERCENT_PER_DAY", "currency": None, "state": "ENABLED", "expected_revision": 0}
        created = client.post("/api/v1/monitor/rules", json=body)
        assert created.status_code == 200, created.text
        rule_id = created.json()["id"]
        assert any(item["id"] == rule_id for item in client.get("/api/v1/monitor/rules").json()["rules"])
        updated = client.put(f"/api/v1/monitor/rules/{rule_id}", json={**body, "threshold": "11", "expected_revision": 1})
        assert updated.status_code == 200
        assert updated.json()["revision"] == 2
        assert client.put(f"/api/v1/monitor/rules/{rule_id}", json={**body, "expected_revision": 1}).status_code == 409
        first = client.post(f"/api/v1/monitor/rules/{rule_id}/evaluate").json()
        second = client.post(f"/api/v1/monitor/rules/{rule_id}/evaluate").json()
        assert first["state"] == second["state"] == "SATISFIED"
        assert first["occurrence_id"] == second["occurrence_id"]
        assert len(client.get("/api/v1/monitor/occurrences").json()) == 1
        assert client.post(f"/api/v1/monitor/occurrences/{first['occurrence_id']}/ack").json() == {
            "acknowledged": True}
        assert client.post(f"/api/v1/monitor/occurrences/{first['occurrence_id']}/ack").status_code == 200
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=other)
        assert client.get("/api/v1/monitor/occurrences").json() == []
        assert client.post(f"/api/v1/monitor/rules/{rule_id}/evaluate").status_code == 404
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "5a42c9d1e730"


def test_monitor_schema_probe_prevents_real_schema_write(tmp_path):
    engine = sa.create_engine(f"sqlite:///{(tmp_path / 'older.db').as_posix()}")
    app = FastAPI()
    app.include_router(monitor.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid4())
    with Session(engine) as db:
        app.dependency_overrides[require_wealth_scope] = lambda: SimpleNamespace(db=db)
        response = TestClient(app).get("/api/v1/monitor/rules")
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "MONITOR_SCHEMA_PENDING"
