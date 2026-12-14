"""Read-only local diagnostics must preserve scope and avoid private paths."""

from uuid import uuid4
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.api.routers.operations_status import database_diagnostic, ai_runtime_status


def test_ai_status_is_explicitly_unprobed_and_does_not_imply_consent():
    assert ai_runtime_status() == {
        "execution_policy": "LIVE_GATED",
        "deterministic_state": "IMPLEMENTED_NOT_PROBED",
        "ollama_state": "SUSPENDED_NOT_PROBED",
        "remote_consent_state": "NOT_EVALUATED",
    }
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus


def test_database_diagnostic_reports_owned_runs_without_paths():
    engine = create_engine("sqlite:///:memory:")
    owner, other = uuid4(), uuid4()
    with engine.begin() as db:
        db.execute(text("CREATE TABLE alembic_version (version_num TEXT NOT NULL)"))
        db.execute(text("INSERT INTO alembic_version VALUES ('9f3c7d21a6b4')"))
        db.execute(text("CREATE TABLE sync_logs (id TEXT, user_id TEXT NOT NULL)"))
        db.execute(text("INSERT INTO sync_logs VALUES ('a', :owner), ('b', :other)"),
                   {"owner": str(owner), "other": str(other)})
    with Session(engine) as db:
        result = database_diagnostic(db, str(owner), deep=True)
    assert result["schema_version"] == "9f3c7d21a6b4"
    assert result["owned_import_runs"] == 1
    assert result["quick_check"] == "ok"
    assert result["foreign_key_issues"] == 0
    assert result["database_file_bytes"] is None
    assert result["backups"]["paths_disclosed"] is False
    assert "9f3c7d21a6b4" in result["available_revisions"]
    assert "database_path" not in result
    assert "backup_path" not in result
    with Session(engine) as db:
        light = database_diagnostic(db, str(owner))
    assert light["check_kind"] == "NOT_RUN_LIGHT_DIAGNOSTIC"
    assert light["quick_check"] is None and light["foreign_key_issues"] is None


def test_reconciliation_diagnostic_is_owner_scoped_and_keeps_unknown_distinct_from_zero():
    engine = create_engine("sqlite:///:memory:", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    SyncLogModel.__table__.create(engine)
    owner, other = uuid4(), uuid4()
    with Session(engine) as db:
        db.add_all([
            SyncLogModel(user_id=str(owner), provider=ProviderType.MYPROFIT_PROVENTOS,
                         status=SyncStatus.RUNNING, provider_metadata={"source_sha256": "synthetic"}),
            SyncLogModel(user_id=str(other), provider=ProviderType.MYPROFIT_PROVENTOS,
                         status=SyncStatus.RUNNING, provider_metadata={"source_sha256": "other"}),
        ])
        db.commit()
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner)
        app.dependency_overrides[require_certified_legacy_financial_scope] = lambda: SimpleNamespace(db=db)
        try:
            with TestClient(app) as client:
                response = client.get("/api/v1/governance/reconciliation/diagnostics")
            assert response.status_code == 200
            body = response.json()
            assert len(body["items"]) == 1
            assert body["items"][0]["documentary_divergence_count"] is None
            assert body["items"][0]["has_source_hash"] is False
            assert body["cross_source_matching"] == "NOT_CONTRACTED"
        finally:
            app.dependency_overrides.clear()
