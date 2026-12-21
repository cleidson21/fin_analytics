"""R3.2 adversarial tests for briefing execution lock fail-closed guarantees,
independent OS multi-process concurrency + abrupt kill recovery, durable recovery
justification surviving restart, and pre-e4b6a2c9d713 module isolation.
"""
from __future__ import annotations

import errno
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import ai_assistant
from backend.api.routers.intelligence import router as intelligence_router
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services import (
    deterministic_intelligence_orchestrator as orchestrator,
    intelligence_authorization as authz,
    persistent_briefing_runs as pbr,
)
from backend.application.services.deterministic_intelligence import build_insights

FIXED_NOW = datetime(2026, 12, 16, 14, 0, 0, tzinfo=timezone.utc)
REPO_ROOT = Path(__file__).resolve().parents[2]


def _user(uid=None) -> UserResponseDTO:
    return UserResponseDTO(
        id=uid or uuid4(),
        name="Titular R3.2",
        email="r32@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=FIXED_NOW,
        last_login_at=FIXED_NOW,
    )


def _sample_snapshot(month: str = "2026-11") -> dict:
    return build_insights(
        month=month,
        budget={
            "planned_brl": "3000.00",
            "realized_brl": "2100.00",
            "partial_month": False,
            "categories": [],
        },
        cashflow=None,
        occurrences=[],
        recurrences=None,
        completeness={"state": "COMPLETE"},
        income=None,
        market=None,
        pending_imports=[],
        wealth_home=None,
    )


def _open_file_db(db_path: Path, *, init_table: bool = True):
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    session = Session(engine)
    if init_table:
        pbr.ensure_briefing_runs_table_for_tests(session)
    return engine, session


def test_lock_acquisition_fails_closed_across_contention_permission_filesystem_and_mechanism(
    tmp_path: Path, monkeypatch
):
    """P0 #1: NEVER execute without OS lock; differentiate all 4 failure causes cleanly."""
    db_path = tmp_path / "lock_fail_closed.sqlite"
    engine, db = _open_file_db(db_path)
    try:
        owner = _user()
        service = pbr.PersistentBriefingRunsService(clock=lambda: FIXED_NOW)
        snap = _sample_snapshot("2026-11")

        # 1. Legitimate contention -> 409 BRIEFING_LOCK_CONTENTION, zero rows written
        contended_run_id = str(uuid4())
        lock_path = pbr._lease_file_path(db_path, contended_run_id)
        held_fd = pbr._acquire_os_lock(lock_path)
        try:
            with pytest.raises(pbr.BriefingRunError) as exc:
                service.execute_run(
                    db,
                    owner.id,
                    kind="BUDGET",
                    month="2026-11",
                    reference_date=date(2026, 12, 16),
                    snapshot=snap,
                    run_id_override=contended_run_id,
                )
            assert exc.value.status_code == 409
            assert exc.value.code == "BRIEFING_LOCK_CONTENTION"
        finally:
            pbr._release_os_lock(held_fd, lock_path, unlink=True)

        assert db.execute(text(f"SELECT count(*) FROM {pbr.TABLE_NAME}")).scalar_one() == 0

        # 2. Insufficient permissions -> 503 BRIEFING_LOCK_PERMISSION_DENIED, zero rows written
        def fail_perm(*args, **kwargs):
            raise PermissionError(errno.EACCES, "Permission denied")

        monkeypatch.setattr(os, "open", fail_perm)
        with pytest.raises(pbr.BriefingRunError) as perm_exc:
            service.execute_run(
                db,
                owner.id,
                kind="BUDGET",
                month="2026-11",
                reference_date=date(2026, 12, 16),
                snapshot=snap,
            )
        assert perm_exc.value.status_code == 503
        assert perm_exc.value.code == "BRIEFING_LOCK_PERMISSION_DENIED"
        monkeypatch.undo()
        assert db.execute(text(f"SELECT count(*) FROM {pbr.TABLE_NAME}")).scalar_one() == 0

        # 3. Filesystem failure (read-only / I/O error) -> 503 BRIEFING_LOCK_FILESYSTEM_ERROR
        def fail_fs(*args, **kwargs):
            raise OSError(errno.EROFS, "Read-only file system")

        monkeypatch.setattr(os, "open", fail_fs)
        with pytest.raises(pbr.BriefingRunError) as fs_exc:
            service.execute_run(
                db,
                owner.id,
                kind="BUDGET",
                month="2026-11",
                reference_date=date(2026, 12, 16),
                snapshot=snap,
            )
        assert fs_exc.value.status_code == 503
        assert fs_exc.value.code == "BRIEFING_LOCK_FILESYSTEM_ERROR"
        monkeypatch.undo()
        assert db.execute(text(f"SELECT count(*) FROM {pbr.TABLE_NAME}")).scalar_one() == 0

        # 4. Mechanism unavailable (OS locking module absent) -> 503 BRIEFING_LOCK_MECHANISM_UNAVAILABLE
        monkeypatch.setattr(pbr, "_OS_LOCK_MODULE", None)
        with pytest.raises(pbr.BriefingRunError) as mech_exc:
            service.execute_run(
                db,
                owner.id,
                kind="BUDGET",
                month="2026-11",
                reference_date=date(2026, 12, 16),
                snapshot=snap,
            )
        assert mech_exc.value.status_code == 503
        assert mech_exc.value.code == "BRIEFING_LOCK_MECHANISM_UNAVAILABLE"

        # Recovery MUST ALSO fail closed when lock mechanism is unavailable (never assumes abandoned!)
        seeded_id = str(uuid4())
        db.execute(
            text(
                f"INSERT INTO {pbr.TABLE_NAME} "
                "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
                "VALUES (:id, :owner, 'BUDGET', '2026-11', '2026-12-16', '2026-11', 'RUNNING', 1, :started)"
            ),
            {"id": seeded_id, "owner": owner.id.hex, "started": FIXED_NOW.isoformat()},
        )
        db.commit()
        with pytest.raises(pbr.BriefingRunError) as rec_mech_exc:
            service.recover_abandoned_run(
                db,
                owner.id,
                seeded_id,
                reason="Tentativa sem mecanismo de lock disponível",
                acknowledge_abandonment=True,
            )
        assert rec_mech_exc.value.status_code == 503
        assert rec_mech_exc.value.code == "BRIEFING_LOCK_MECHANISM_UNAVAILABLE"
        monkeypatch.undo()
    finally:
        db.close()
        engine.dispose()


def test_independent_multiprocess_concurrency_abrupt_kill_and_durable_recovery_across_restart(
    tmp_path: Path,
):
    """P0 #1 & P0 #2: Real OS child process holds lock, blocks overlap & premature recovery,
    gets killed abruptly, then recovery persists actor/date/transition/reason across restart."""
    db_path = tmp_path / "multiprocess_briefings.sqlite"
    ready_marker = tmp_path / "worker_ready.json"
    owner = _user()
    child_run_id = str(uuid4())

    # Initialize SQLite DB file & schema
    init_engine, init_db = _open_file_db(db_path)
    init_db.close()
    init_engine.dispose()

    # Independent OS child process that starts execute_run, commits RUNNING under real OS lock,
    # writes ready_marker, and blocks inside renderer until abruptly killed.
    child_script = f"""
import json, time
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from backend.application.services.deterministic_intelligence import build_insights
from backend.application.services.persistent_briefing_runs import PersistentBriefingRunsService

db_path = Path({str(db_path)!r})
marker = Path({str(ready_marker)!r})
engine = create_engine(f"sqlite:///{{db_path}}", connect_args={{"check_same_thread": False}})
db = Session(engine)
snap = build_insights(
    month="2026-11",
    budget={{"planned_brl": "3000.00", "realized_brl": "2100.00", "partial_month": False, "categories": []}},
    cashflow=None, occurrences=[], recurrences=None, completeness={{"state": "COMPLETE"}},
    income=None, market=None, pending_imports=[], wealth_home=None,
)

def holding_renderer(snapshot, kind, today=None):
    marker.write_text(json.dumps({{"run_id": {child_run_id!r}}}), encoding="utf-8")
    time.sleep(60)

service = PersistentBriefingRunsService(
    renderer=holding_renderer,
    clock=lambda: datetime(2026, 12, 16, 14, 0, 0, tzinfo=timezone.utc),
)
service.execute_run(
    db,
    UUID({str(owner.id)!r}),
    kind="BUDGET",
    month="2026-11",
    reference_date=date(2026, 12, 16),
    snapshot=snap,
    run_id_override={child_run_id!r},
)
"""

    child = subprocess.Popen(
        [sys.executable, "-c", child_script],
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        # Wait for independent child process to commit RUNNING and hold its OS kernel lock
        deadline = time.monotonic() + 15.0
        while not ready_marker.exists():
            if child.poll() is not None:
                out, err = child.communicate(timeout=5)
                raise AssertionError(f"Child exited early: stdout={out} stderr={err}")
            if time.monotonic() > deadline:
                raise AssertionError("Timed out waiting for child worker to acquire lock")
            time.sleep(0.05)

        engine1, db1 = _open_file_db(db_path, init_table=False)
        try:
            service1 = pbr.PersistentBriefingRunsService(clock=lambda: FIXED_NOW)
            snap = _sample_snapshot("2026-11")

            # While child is alive, overlapping execute_run MUST be blocked (409)
            with pytest.raises(pbr.BriefingRunError) as overlap_exc:
                service1.execute_run(
                    db1,
                    owner.id,
                    kind="BUDGET",
                    month="2026-11",
                    reference_date=date(2026, 12, 16),
                    snapshot=snap,
                    force_refresh=True,
                )
            assert overlap_exc.value.status_code == 409
            assert overlap_exc.value.code == "BRIEFING_RUN_OVERLAP_BLOCKED"

            # While child is alive, recovery MUST be denied by real OS kernel lock contention (409)
            with pytest.raises(pbr.BriefingRunError) as still_active_exc:
                service1.recover_abandoned_run(
                    db1,
                    owner.id,
                    child_run_id,
                    reason="Tentativa enquanto processo filho ainda está vivo",
                    acknowledge_abandonment=True,
                )
            assert still_active_exc.value.status_code == 409
            assert still_active_exc.value.code == "BRIEFING_RUN_STILL_ACTIVE"
        finally:
            db1.close()
            engine1.dispose()

        # Kill child process abruptly (SIGKILL / TerminateProcess) — OS kernel releases lock immediately!
        child.kill()
        child.wait(timeout=10)

        # Immediately recover WITHOUT waiting for any timeout
        engine2, db2 = _open_file_db(db_path, init_table=False)
        recovery_reason = "Processo worker encerrado abruptamente em validação multi-processo."
        try:
            service2 = pbr.PersistentBriefingRunsService(clock=lambda: FIXED_NOW)
            recovered = service2.recover_abandoned_run(
                db2,
                owner.id,
                child_run_id,
                reason=recovery_reason,
                acknowledge_abandonment=True,
            )
            assert recovered["state"] == "FAILED"
            assert recovered["failure_code"] == pbr.RECOVERY_FAILURE_CODE
            assert recovered["abandonment_proof"] == "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE"
            assert recovered["recovery"]["reason"] == recovery_reason
            assert recovered["recovery"]["actor_id"] == str(owner.id)
            assert recovered["recovery"]["previous_state"] == "RUNNING"
            assert recovered["recovery"]["new_state"] == "FAILED"
            assert recovered["recovery"]["transition"] == "RUNNING->FAILED"
            assert recovered["limitations"] == []
        finally:
            db2.close()
            engine2.dispose()

        # Simulate FULL restart: open brand new SQLAlchemy engine & session and query detail + list!
        engine3, db3 = _open_file_db(db_path, init_table=False)
        try:
            service3 = pbr.PersistentBriefingRunsService(clock=lambda: FIXED_NOW)
            reloaded = service3.get_run_detail(db3, owner.id, child_run_id)
            assert reloaded["state"] == "FAILED"
            assert reloaded["failure_code"] == pbr.RECOVERY_FAILURE_CODE
            assert reloaded["limitations"] == []
            assert reloaded["recovery"] == {
                "actor_id": str(owner.id),
                "recovered_at": reloaded["finished_at"],
                "previous_state": "RUNNING",
                "new_state": "FAILED",
                "transition": "RUNNING->FAILED",
                "reason": recovery_reason,
                "abandonment_proof": "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE",
            }

            listed = service3.list_runs(db3, owner.id, limit=10, offset=0)
            assert listed["total"] == 1
            assert listed["items"][0]["recovery"]["reason"] == recovery_reason
            assert listed["items"][0]["recovery"]["actor_id"] == str(owner.id)
            assert listed["items"][0]["recovery"]["transition"] == "RUNNING->FAILED"
        finally:
            db3.close()
            engine3.dispose()
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=5)


def test_pre_migration_briefings_unavailability_does_not_compromise_other_modules(monkeypatch):
    """P1 #4: Before e4b6a2c9d713 is applied, persisted briefing endpoints fail closed (503)
    while insights, non-persisted briefings, ask, advisor, and explainer remain 200 OK."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    db = Session(engine)  # Deliberately NO deterministic_briefing_runs table!
    owner = _user()

    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", False)
    monkeypatch.setattr(
        authz,
        "_try_resolve_banking",
        lambda d, uid, cap: SimpleNamespace(
            db=d, owner_id=uid, certificate=SimpleNamespace(owner_id=uid, accounts=())
        ),
    )
    monkeypatch.setattr(orchestrator, "monthly_budget", lambda *a, **kw: {
        "planned_brl": "2000.00", "realized_brl": "1100.00", "partial_month": False, "categories": []
    })
    monkeypatch.setattr(
        orchestrator,
        "GovernedFinancialQuery",
        lambda resolver: SimpleNamespace(get_monthly_observed_cashflow=lambda *a, **kw: None),
    )
    monkeypatch.setattr(orchestrator, "LedgerMoneyResolver", lambda accounts: None)
    monkeypatch.setattr(orchestrator, "list_recurring_expenses", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "read_monthly_completeness", lambda *a, **kw: {})
    monkeypatch.setattr(orchestrator, "list_monitor_occurrences", lambda *a, **kw: [])
    monkeypatch.setattr(orchestrator, "read_income", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "market_registry", lambda: [])
    monkeypatch.setattr(orchestrator, "pending_myprofit_imports", lambda *a, **kw: [])
    monkeypatch.setattr(orchestrator, "_read_goal_monitoring_summary", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "_read_optional_observed_composition", lambda *a, **kw: None)
    monkeypatch.setattr(
        orchestrator,
        "WealthHomeReadService",
        lambda: SimpleNamespace(read=lambda *a, **kw: (_ for _ in ()).throw(ValueError("skip"))),
    )

    app = FastAPI()
    app.include_router(intelligence_router, prefix="/api/v1")
    app.include_router(ai_assistant.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[authz.require_intelligence_session] = lambda: authz.IntelligenceSessionContext(
        db=db, owner_id=owner.id
    )
    client = TestClient(app)

    # Persisted briefing endpoints fail closed with 503 BRIEFING_RUNS_SCHEMA_PENDING
    assert client.get("/api/v1/intelligence/briefings/runs").status_code == 503
    assert client.get("/api/v1/intelligence/briefings/runs").json()["detail"]["code"] == "BRIEFING_RUNS_SCHEMA_PENDING"
    res_post = client.post("/api/v1/intelligence/briefings/runs", json={"kind": "BUDGET", "month": "2026-11"})
    assert res_post.status_code == 503
    assert res_post.json()["detail"]["code"] == "BRIEFING_RUNS_SCHEMA_PENDING"
    res_rec = client.post(
        f"/api/v1/intelligence/briefings/runs/{uuid4()}/recover",
        json={"acknowledge_abandonment": True, "reason": "Teste sem tabela"},
    )
    assert res_rec.status_code == 503
    assert res_rec.json()["detail"]["code"] == "BRIEFING_RUNS_SCHEMA_PENDING"

    # All other modules remain 100% operational!
    assert client.get("/api/v1/intelligence/insights?month=2026-11").status_code == 200
    assert client.get("/api/v1/intelligence/briefings/BUDGET?month=2026-11").status_code == 200
    assert client.get("/api/v1/intelligence/ask?intent=BUDGET&month=2026-11").status_code == 200
    assert client.post("/api/v1/ai/advisor/analyze", json={"month": "2026-11", "domain": "BANKING"}).status_code == 200
    assert (
        client.post(
            "/api/v1/ai/explain-projection",
            json={
                "scenario_id": "pre-mig-check",
                "initial_wealth": {
                    "source": "USER_PROVIDED_SCENARIO",
                    "amount": "50000.00",
                    "observed_at": "2026-12-16T14:00:00Z",
                },
                "assumptions": {
                    "as_of_date": "2026-12-16",
                    "scenario_monthly_contribution": "1000.00",
                    "expected_return_rate": "0.10",
                    "return_type": "NOMINAL",
                    "output_mode": "NOMINAL",
                    "inflation_rate": None,
                    "horizon_months": 12,
                    "target_date": None,
                    "rate_basis": "EFFECTIVE_ANNUAL",
                    "contribution_timing": "END_OF_MONTH",
                },
            },
        ).status_code
        == 200
    )
