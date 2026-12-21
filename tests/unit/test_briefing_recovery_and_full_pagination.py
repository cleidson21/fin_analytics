"""Adversarial tests for R3.1 P0 fixes:
- Post-yield internal errors are NOT masked as 403 INTELLIGENCE_OWNER_REQUIRED.
- Explicit, auditable recovery of abandoned RUNNING briefings (live OS lock / in-process
  guard prevents false recovery; no timeout heuristic; conditional UPDATE blocks late
  finalization; prior SUCCEEDED attempts are preserved).
- Full-universe pagination & total across >500 records under Wealth, Pierre, Hybrid,
  revocation, and multi-owner isolation.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.intelligence import router as intelligence_router
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services import (
    deterministic_intelligence_orchestrator as orchestrator,
    intelligence_authorization as authz,
    persistent_briefing_runs as pbr,
)
from backend.application.services.deterministic_intelligence import build_insights

FIXED_NOW = datetime(2026, 12, 15, 22, 0, 0, tzinfo=timezone.utc)


def _user(uid=None) -> UserResponseDTO:
    return UserResponseDTO(
        id=uid or uuid4(),
        name="Titular R3.1",
        email="r31@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=FIXED_NOW,
        last_login_at=FIXED_NOW,
    )


def _file_session(tmp_path: Path) -> Session:
    db_path = tmp_path / "briefings_r31.sqlite"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    session = Session(engine)
    pbr.ensure_briefing_runs_table_for_tests(session)
    return session


def _memory_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session = Session(engine)
    pbr.ensure_briefing_runs_table_for_tests(session)
    return session


def _sample_snapshot(month: str = "2026-11") -> dict:
    return build_insights(
        month=month,
        budget={
            "planned_brl": "2500.00",
            "realized_brl": "1800.00",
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


def test_post_yield_internal_error_is_not_masked_as_403_owner_required(monkeypatch):
    """P0 #2: an unexpected exception after yield must propagate as 500, never 403."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    owner = _user()
    monkeypatch.setattr(authz, "SessionLocal", lambda: Session(engine))
    monkeypatch.setattr(authz.SingleTenantUserScopeGuard, "resolve", lambda self, db, uid: uid)

    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: owner

    @app.get("/boom")
    def boom(ctx: authz.IntelligenceSessionContext = Depends(authz.require_intelligence_session)):
        raise TypeError("unexpected internal bug after yield")

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/boom")
    assert resp.status_code == 500


def test_running_recovery_enforces_live_lease_explicit_ack_conditional_update_and_preserves_prior_runs(
    tmp_path: Path, monkeypatch
):
    """P0 #4: prove abandonment safely (no timeout heuristic), block late finalization, preserve history."""
    db = _file_session(tmp_path)
    owner = _user()
    other_owner = _user()
    service = pbr.PersistentBriefingRunsService(clock=lambda: FIXED_NOW)
    snap = _sample_snapshot("2026-11")

    # 1. Record a prior SUCCEEDED attempt (attempt=1) that MUST be preserved untouched
    prior = service.execute_run(
        db,
        owner.id,
        kind="BUDGET",
        month="2026-11",
        reference_date=date(2026, 12, 15),
        snapshot=snap,
        idempotency_key="prior-ok",
    )
    assert prior["state"] == "SUCCEEDED"
    assert prior["attempt"] == 1

    # 2. Seed an interrupted RUNNING attempt (attempt=2) with NO active lock
    abandoned_id = str(uuid4())
    db.execute(
        text(
            f"INSERT INTO {pbr.TABLE_NAME} "
            "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
            "VALUES (:id, :owner, 'BUDGET', '2026-11', '2026-12-15', '2026-11', 'RUNNING', 2, :started)"
        ),
        {"id": abandoned_id, "owner": owner.id.hex, "started": FIXED_NOW.isoformat()},
    )
    db.commit()

    # Overlap MUST still be blocked while RUNNING (never silently auto-recovered)
    with pytest.raises(pbr.BriefingRunError) as overlap_exc:
        service.execute_run(
            db,
            owner.id,
            kind="BUDGET",
            month="2026-11",
            reference_date=date(2026, 12, 15),
            snapshot=snap,
            force_refresh=True,
        )
    assert overlap_exc.value.status_code == 409
    assert overlap_exc.value.code == "BRIEFING_RUN_OVERLAP_BLOCKED"

    # 3. While an OS kernel lease OR in-process lock is held, recovery MUST be denied (409)
    with pbr._active_run_lease(db, abandoned_id):
        with pytest.raises(pbr.BriefingRunError) as active_exc:
            service.recover_abandoned_run(
                db,
                owner.id,
                abandoned_id,
                reason="Tentativa durante execução ativa",
                acknowledge_abandonment=True,
            )
        assert active_exc.value.status_code == 409
        assert active_exc.value.code == "BRIEFING_RUN_STILL_ACTIVE"

    # Also prove external OS lock alone blocks recovery even if not in _ACTIVE_BRIEFING_RUNS
    lock_path = pbr._lease_file_path(tmp_path / "briefings_r31.sqlite", abandoned_id)
    held_fd = pbr._acquire_os_lock(lock_path)
    assert held_fd is not None
    try:
        with pytest.raises(pbr.BriefingRunError) as os_lock_exc:
            service.recover_abandoned_run(
                db,
                owner.id,
                abandoned_id,
                reason="Outro processo ainda segurando lock OS",
                acknowledge_abandonment=True,
            )
        assert os_lock_exc.value.status_code == 409
        assert os_lock_exc.value.code == "BRIEFING_RUN_STILL_ACTIVE"
    finally:
        # Simulate process exit / OS releasing lock while lockfile remains on disk
        pbr._release_os_lock(held_fd, lock_path, unlink=False)

    # 4. Missing explicit ack -> 422; another owner -> 404
    with pytest.raises(pbr.BriefingRunError) as ack_exc:
        service.recover_abandoned_run(
            db,
            owner.id,
            abandoned_id,
            reason="Sem aceite",
            acknowledge_abandonment=False,
        )
    assert ack_exc.value.status_code == 422
    assert ack_exc.value.code == "BRIEFING_RECOVERY_ACK_REQUIRED"

    with pytest.raises(pbr.BriefingRunError) as other_exc:
        service.recover_abandoned_run(
            db,
            other_owner.id,
            abandoned_id,
            reason="Outro titular tentando recuperar",
            acknowledge_abandonment=True,
        )
    assert other_exc.value.status_code == 404

    # 5. Explicit recovery succeeds now that OS lease was released, preserving attempt=1!
    recovered = service.recover_abandoned_run(
        db,
        owner.id,
        abandoned_id,
        reason="Processo interrompido durante execução anterior.",
        acknowledge_abandonment=True,
    )
    assert recovered["state"] == "FAILED"
    assert recovered["failure_code"] == pbr.RECOVERY_FAILURE_CODE
    assert recovered["recovered"] is True
    assert recovered["abandonment_proof"] == "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE"

    # Prior attempt=1 MUST remain completely intact
    prior_after = service.get_run_detail(db, owner.id, prior["run_id"])
    assert prior_after["state"] == "SUCCEEDED"
    assert prior_after["briefing"] == prior["briefing"]

    # New execution (attempt=3) now succeeds cleanly
    next_run = service.execute_run(
        db,
        owner.id,
        kind="BUDGET",
        month="2026-11",
        reference_date=date(2026, 12, 15),
        snapshot=snap,
        idempotency_key="after-recovery",
        force_refresh=True,
    )
    assert next_run["state"] == "SUCCEEDED"
    assert next_run["attempt"] == 3

    # 6. Late finalization protection: simulate a renderer whose RUNNING row gets
    #    externally marked FAILED mid-flight -> conditional UPDATE MUST reject with 409!
    def racing_renderer(snapshot_arg, kind_arg, today=None):
        db.execute(
            text(
                f"UPDATE {pbr.TABLE_NAME} "
                "SET state = 'FAILED', finished_at = :fin, failure_code = :code "
                "WHERE owner_id = :owner AND state = 'RUNNING'"
            ),
            {
                "fin": FIXED_NOW.isoformat(),
                "code": pbr.RECOVERY_FAILURE_CODE,
                "owner": owner.id.hex,
            },
        )
        db.commit()
        return pbr.render_briefing(snapshot_arg, kind_arg, today=today)

    racing_service = pbr.PersistentBriefingRunsService(
        renderer=racing_renderer, clock=lambda: FIXED_NOW
    )
    with pytest.raises(pbr.BriefingRunError) as conflict_exc:
        racing_service.execute_run(
            db,
            owner.id,
            kind="BUDGET",
            month="2026-11",
            reference_date=date(2026, 12, 15),
            snapshot=snap,
            idempotency_key="late-writer",
            force_refresh=True,
        )
    assert conflict_exc.value.status_code == 409
    assert conflict_exc.value.code == "BRIEFING_RUN_STATE_CONFLICT"


def test_full_universe_pagination_over_500_records_across_domains_revocation_and_owners(monkeypatch):
    """P0 #5: eliminate the 500-row cap before domain filtering across >500 records."""
    db = _memory_session()
    owner_a = _user()
    owner_b = _user()

    # Seed 620 rows for owner_a:
    # - 100 older BUDGET (BANKING-only) runs (started earlier)
    # - 520 newer MONTHLY (HYBRID) runs (started later)
    # - 15 PORTFOLIO (WEALTH-only) runs
    # Plus 30 runs for owner_b (cross-owner isolation)
    base_time = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    rows_to_insert = []
    idx = 0

    for i in range(100):
        idx += 1
        rows_to_insert.append(
            {
                "id": f"budget-{i:04d}",
                "owner": owner_a.id.hex,
                "kind": "BUDGET",
                "month": "2026-10",
                "ref_date": "2026-10-15",
                "period": "2026-10",
                "attempt": i + 1,
                "started": (base_time + timedelta(minutes=idx)).isoformat(),
                "finished": (base_time + timedelta(minutes=idx, seconds=1)).isoformat(),
                "sources": json.dumps(["MONTHLY_BUDGET"]),
            }
        )

    for i in range(15):
        idx += 1
        rows_to_insert.append(
            {
                "id": f"portfolio-{i:04d}",
                "owner": owner_a.id.hex,
                "kind": "PORTFOLIO",
                "month": "2026-10",
                "ref_date": "2026-10-15",
                "period": "2026-10",
                "attempt": i + 1,
                "started": (base_time + timedelta(minutes=idx)).isoformat(),
                "finished": (base_time + timedelta(minutes=idx, seconds=1)).isoformat(),
                "sources": json.dumps(["INCOME_MYPROFIT"]),
            }
        )

    # 520 newer MONTHLY runs placed AFTER the 115 BUDGET/PORTFOLIO runs so a naive
    # LIMIT 500 before filtering would completely hide all 100 BUDGET & 15 PORTFOLIO rows!
    for i in range(520):
        idx += 1
        rows_to_insert.append(
            {
                "id": f"monthly-{i:04d}",
                "owner": owner_a.id.hex,
                "kind": "MONTHLY",
                "month": "2026-11",
                "ref_date": "2026-11-15",
                "period": "2026-11",
                "attempt": i + 1,
                "started": (base_time + timedelta(minutes=idx)).isoformat(),
                "finished": (base_time + timedelta(minutes=idx, seconds=1)).isoformat(),
                "sources": json.dumps(["MONTHLY_BUDGET", "INCOME_MYPROFIT"]),
            }
        )

    for i in range(30):
        idx += 1
        rows_to_insert.append(
            {
                "id": f"other-{i:04d}",
                "owner": owner_b.id.hex,
                "kind": "BUDGET",
                "month": "2026-11",
                "ref_date": "2026-11-15",
                "period": "2026-11",
                "attempt": i + 1,
                "started": (base_time + timedelta(minutes=idx)).isoformat(),
                "finished": (base_time + timedelta(minutes=idx, seconds=1)).isoformat(),
                "sources": json.dumps(["MONTHLY_BUDGET"]),
            }
        )

    for item in rows_to_insert:
        item["briefing"] = '{"llm_used":false}'

    db.execute(
        text(
            f"INSERT INTO {pbr.TABLE_NAME} "
            "(id, owner_id, kind, month, reference_date, period_key, state, attempt, "
            "started_at, finished_at, sources_json, briefing_json) "
            "VALUES (:id, :owner, :kind, :month, :ref_date, :period, 'SUCCEEDED', :attempt, "
            ":started, :finished, :sources, :briefing)"
        ),
        rows_to_insert,
    )
    db.commit()

    grants = {"banking": True, "wealth": False}
    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", True)
    monkeypatch.setattr(
        authz,
        "_try_resolve_banking",
        lambda d, uid, cap: SimpleNamespace(db=d, owner_id=uid) if grants["banking"] else None,
    )
    monkeypatch.setattr(
        authz,
        "_try_resolve_wealth",
        lambda d, uid, cap: (SimpleNamespace(db=d, owner_id=uid), None) if grants["wealth"] else (None, None),
    )

    holder = {"user": owner_a}
    app = FastAPI()
    app.include_router(intelligence_router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: holder["user"]
    app.dependency_overrides[authz.require_intelligence_session] = lambda: authz.IntelligenceSessionContext(
        db=db, owner_id=holder["user"].id
    )
    client = TestClient(app)

    # 1. Banking-only (Wealth revoked): MUST find all 100 older BUDGET runs past the 520 newer MONTHLY runs!
    res_bank_p1 = client.get("/api/v1/intelligence/briefings/runs?limit=25&offset=0")
    assert res_bank_p1.status_code == 200
    body_p1 = res_bank_p1.json()
    assert body_p1["total"] == 100
    assert len(body_p1["items"]) == 25
    assert all(item["kind"] == "BUDGET" for item in body_p1["items"])
    assert body_p1["items"][0]["run_id"] == "budget-0099"

    res_bank_last = client.get("/api/v1/intelligence/briefings/runs?limit=25&offset=75")
    assert res_bank_last.status_code == 200
    assert res_bank_last.json()["total"] == 100
    assert len(res_bank_last.json()["items"]) == 25
    assert res_bank_last.json()["items"][-1]["run_id"] == "budget-0000"

    # 2. Wealth-only (Pierre revoked): MUST find all 15 PORTFOLIO runs past the 520 newer MONTHLY runs!
    grants["banking"] = False
    grants["wealth"] = True
    res_wealth = client.get("/api/v1/intelligence/briefings/runs?limit=10&offset=0")
    assert res_wealth.status_code == 200
    assert res_wealth.json()["total"] == 15
    assert len(res_wealth.json()["items"]) == 10
    assert all(item["kind"] == "PORTFOLIO" for item in res_wealth.json()["items"])

    # 3. Hybrid (both active): MUST report exact total = 635 and paginate past 500!
    grants["banking"] = True
    grants["wealth"] = True
    res_hybrid_page = client.get("/api/v1/intelligence/briefings/runs?limit=50&offset=600")
    assert res_hybrid_page.status_code == 200
    assert res_hybrid_page.json()["total"] == 635
    assert len(res_hybrid_page.json()["items"]) == 35

    # 4. Owner B isolation: sees ONLY its 30 BUDGET runs (never owner_a's 635)
    holder["user"] = owner_b
    res_b = client.get("/api/v1/intelligence/briefings/runs?limit=50&offset=0")
    assert res_b.status_code == 200
    assert res_b.json()["total"] == 30
    assert all(item["run_id"].startswith("other-") for item in res_b.json()["items"])

    # 5. Revoking write authorization blocks POST /recover with 403
    holder["user"] = owner_a
    running_id = str(uuid4())
    db.execute(
        text(
            f"INSERT INTO {pbr.TABLE_NAME} "
            "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
            "VALUES (:id, :owner, 'PORTFOLIO', '2026-11', '2026-12-15', '2026-11', 'RUNNING', 1, :started)"
        ),
        {"id": running_id, "owner": owner_a.id.hex, "started": FIXED_NOW.isoformat()},
    )
    db.commit()

    grants["wealth"] = False
    denied_recover = client.post(
        f"/api/v1/intelligence/briefings/runs/{running_id}/recover",
        json={"acknowledge_abandonment": True, "reason": "Tentativa sem escopo Wealth"},
    )
    assert denied_recover.status_code == 403

    grants["wealth"] = True
    ok_recover = client.post(
        f"/api/v1/intelligence/briefings/runs/{running_id}/recover",
        json={"acknowledge_abandonment": True, "reason": "Execução interrompida após queda do processo"},
    )
    assert ok_recover.status_code == 200
    assert ok_recover.json()["state"] == "FAILED"
    assert ok_recover.json()["failure_code"] == pbr.RECOVERY_FAILURE_CODE
    assert ok_recover.json()["recovered"] is True
