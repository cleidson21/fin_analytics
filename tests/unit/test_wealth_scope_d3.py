"""D3 certificate checks use a disposable SQLite database and private test files."""
from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request
from types import SimpleNamespace
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.application.services.local_ledger_scope import database_identity, fingerprint
from backend.application.services.wealth_scope import WealthScopeDenied, resolve_wealth_scope
from backend.core.config import settings
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.domain.enums.provider_type import ProviderType
from backend.api.routers.governance import (
    _require_canonical_myprofit_account, get_governance_imports, get_import_detail)
from backend.api.dependencies import wealth as wealth_dependency
from backend.api.dependencies.auth import get_current_user
from backend.api.routers import monitor
from backend.api.routers.investments import router as investments_router
from tests.unit.test_myprofit_evidence_link import _migrated_synthetic_db


def _certificate(tmp_path, monkeypatch, db, owner, account="synthetic-portfolio",
                 *, expired=False, revoked=False):
    installation_id, generation = str(uuid4()), str(uuid4())
    installation = tmp_path / "wealth-installation.json"
    certificate = tmp_path / "wealth-certificate.json"
    installation.write_text(json.dumps({"installation_id": installation_id,
                                        "generation": generation}), encoding="utf-8")
    now = datetime.now(timezone.utc)
    payload = {"version": 1, "certificate_id": str(uuid4()),
               "installation_id": installation_id, "generation": generation,
               "owner_id": str(owner), "database_identity": database_identity(db),
               "account_id": account, "account_evidence": "Explicit synthetic owner review",
               "capabilities": ["wealth.read", "wealth.import", "wealth.write"],
               "issued_at": (now - timedelta(days=2)).isoformat(),
               "expires_at": (now - timedelta(days=1) if expired else now + timedelta(days=1)).isoformat(),
               "revoked": revoked}
    certificate.write_text(json.dumps({"payload": payload,
        "signature": fingerprint("wealth-scope-certificate-v1", payload)}), encoding="utf-8")
    monkeypatch.setattr(settings, "WEALTH_SCOPE_INSTALLATION_FILE", str(installation))
    monkeypatch.setattr(settings, "WEALTH_SCOPE_CERTIFICATE_FILE", str(certificate))
    return installation, certificate


def test_wealth_scope_independent_of_pierre_and_revocable(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(engine) as db:
        installation, certificate = _certificate(tmp_path, monkeypatch, db, owner)
        monkeypatch.setattr(settings, "PIERRE_API_KEY", None)
        monkeypatch.setattr(settings, "LOCAL_LEDGER_CERTIFICATE_FILE", None)
        assert resolve_wealth_scope(db, owner, "wealth.read").account_id == "synthetic-portfolio"
        monkeypatch.setattr(settings, "WEALTH_SCOPE_ENABLED", True)
        monkeypatch.setattr(wealth_dependency, "SessionLocal", sessionmaker(bind=engine))
        request = Request({"type": "http", "method": "GET",
                           "route": SimpleNamespace(name="observed_composition")})
        dependency = wealth_dependency.require_wealth_scope(request, SimpleNamespace(id=owner))
        assert next(dependency).certificate.account_id == "synthetic-portfolio"
        with pytest.raises(StopIteration):
            next(dependency)
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, uuid4(), "wealth.read")
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, owner, "history")
        installation.write_text(json.dumps({"installation_id": str(uuid4()),
                                            "generation": str(uuid4())}), encoding="utf-8")
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, owner, "wealth.read")
        _certificate(tmp_path, monkeypatch, db, owner, revoked=True)
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, owner, "wealth.read")
    engine.dispose()


def test_wealth_scope_rejects_expiry_and_foreign_account(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(engine) as db:
        _certificate(tmp_path, monkeypatch, db, owner, expired=True)
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, owner, "wealth.read")
        _certificate(tmp_path, monkeypatch, db, owner, account="foreign-account")
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, owner, "wealth.read")
    engine.dispose()


def test_wealth_scope_rejects_ambiguous_two_owner_database(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(engine) as db:
        _certificate(tmp_path, monkeypatch, db, owner)
        original = db.get(UserModel, owner)
        db.add(UserModel(id=uuid4(), email="other-synthetic@example.invalid",
            name="Synthetic Other", hashed_password="unused", is_active=True,
            is_verified=True, role=original.role, created_at=datetime.now(timezone.utc)))
        db.commit()
        with pytest.raises(WealthScopeDenied):
            resolve_wealth_scope(db, owner, "wealth.read")
    engine.dispose()


def test_legacy_investment_reads_require_wealth_when_enabled():
    guarded = {
        "/evolution/summary", "/evolution/history", "/dashboard/allocation",
        "/dividends/history", "/dividends/breakdown", "/asset/{ticker}",
    }
    for route in investments_router.routes:
        if route.path in guarded:
            assert any(dependency.call is wealth_dependency.require_wealth_when_enabled
                       for dependency in route.dependant.dependencies)


def test_macro_monitor_works_without_pierre_but_budget_requires_both_domains(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(engine) as db:
        _certificate(tmp_path, monkeypatch, db, owner)
    monkeypatch.setattr(settings, "WEALTH_SCOPE_ENABLED", True)
    monkeypatch.setattr(settings, "PIERRE_API_KEY", None)
    monkeypatch.setattr(wealth_dependency, "SessionLocal", sessionmaker(bind=engine))
    app = FastAPI()
    app.include_router(monitor.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner)
    client = TestClient(app)
    assert client.get("/api/v1/monitor/rules?domain=MACRO").status_code == 200
    assert client.get("/api/v1/monitor/occurrences?domain=MACRO").json() == []
    assert client.get("/api/v1/monitor/rules").status_code == 403
    macro = {"kind": "MACRO", "entity_key": "BCB_SGS_CDI", "operator": "GT",
             "threshold": "10", "unit": "PERCENT_PER_DAY", "state": "ENABLED",
             "expected_revision": 0}
    assert client.post("/api/v1/monitor/rules", json=macro).status_code == 200
    budget = {**macro, "kind": "BUDGET_PERCENT", "entity_key": "2024-01|pierre|food",
              "unit": "PERCENT"}
    denied = client.post("/api/v1/monitor/rules", json=budget)
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "MONITOR_PIERRE_SCOPE_UNAVAILABLE"
    engine.dispose()


@pytest.mark.asyncio
async def test_owned_certificate_bootstraps_ativos_and_proventos_only_for_its_account(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    sync = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(sync) as db:
        db.execute(sa.delete(IncomeEventModel))
        db.execute(sa.delete(PositionSnapshotModel))
        db.execute(sa.delete(PortfolioSnapshotModel))
        db.execute(sa.delete(SyncLogModel))
        db.commit()
        _certificate(tmp_path, monkeypatch, db, owner, account="explicit-synthetic-account")
    monkeypatch.setattr(settings, "WEALTH_SCOPE_ENABLED", True)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine)() as session:
            for provider in (ProviderType.MYPROFIT_ATIVOS, ProviderType.MYPROFIT_PROVENTOS):
                await _require_canonical_myprofit_account(
                    session, owner, "explicit-synthetic-account", provider)
            with pytest.raises(HTTPException) as denied:
                await _require_canonical_myprofit_account(
                    session, owner, "another-account", ProviderType.MYPROFIT_ATIVOS)
            assert denied.value.status_code == 403
    finally:
        await engine.dispose()
        sync.dispose()


@pytest.mark.asyncio
async def test_myprofit_run_list_uses_wealth_without_pierre(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    sync = sa.create_engine(f"sqlite:///{path.as_posix()}")
    with Session(sync) as db:
        _certificate(tmp_path, monkeypatch, db, owner)
    monkeypatch.setattr(settings, "WEALTH_SCOPE_ENABLED", True)
    monkeypatch.setattr(settings, "PIERRE_API_KEY", None)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            session.add(SyncLogModel(id="wealth-run", user_id=str(owner),
                provider=ProviderType.MYPROFIT_EVOLUCAO, status=SyncStatus.RUNNING,
                provider_metadata={"filename": "synthetic.csv"}))
            await session.commit()
            result = await get_governance_imports(limit=10, offset=0, status=None,
                q="synthetic.csv", source_domain="MYPROFIT", current_user=SimpleNamespace(id=owner),
                session=session)
            assert result["total"] == 1
            assert result["items"][0]["id"] == "wealth-run"
            detail = await get_import_detail("wealth-run", SimpleNamespace(id=owner), session)
            assert detail["id"] == "wealth-run" and detail["correction_impact"] is None
            session.add(SyncLogModel(id="pierre-run", user_id=str(owner),
                provider=ProviderType.PIERRE, status=SyncStatus.SUCCESS,
                provider_metadata={"filename": "synthetic-ledger.csv"}))
            await session.commit()
            with pytest.raises(HTTPException) as denied:
                await get_import_detail("pierre-run", SimpleNamespace(id=owner), session)
            assert denied.value.status_code == 403
    finally:
        await engine.dispose()
        sync.dispose()
