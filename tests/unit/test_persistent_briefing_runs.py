"""Unit tests for persistent, owner-scoped deterministic briefing runs."""
from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from backend.application.services.deterministic_intelligence import build_insights
from backend.application.services.persistent_briefing_runs import (
    BriefingRunError,
    PersistentBriefingRunsService,
    ensure_briefing_runs_table_for_tests,
)


def _sample_snapshot(month: str = "2026-11") -> dict:
    return build_insights(
        month=month,
        budget={
            "planned_brl": "1000.00",
            "realized_brl": "800.00",
            "partial_month": False,
            "categories": [],
        },
        cashflow={
            "income_brl": "5000.00",
            "expense_brl": "3200.00",
            "transaction_count": 4,
            "provisional": False,
            "coverage": "GOVERNED_RECORDS_ONLY",
        },
        occurrences=[],
        recurrences=None,
        completeness={"state": "COMPLETE"},
        income=None,
        market=None,
        pending_imports=[],
        wealth_home=None,
    )


def _db() -> Session:
    engine = create_engine("sqlite:///:memory:")
    session = Session(engine)
    return session


def test_schema_missing_fails_closed_with_503():
    db = _db()
    service = PersistentBriefingRunsService()
    with pytest.raises(BriefingRunError) as exc:
        service.list_runs(db, uuid4())
    assert exc.value.status_code == 503
    assert exc.value.code == "BRIEFING_RUNS_SCHEMA_PENDING"


def test_execute_idempotent_replay_force_refresh_and_owner_isolation():
    db = _db()
    ensure_briefing_runs_table_for_tests(db)
    owner_a, owner_b = uuid4(), uuid4()
    service = PersistentBriefingRunsService(
        clock=lambda: datetime(2026, 12, 14, 21, 0, 0, tzinfo=timezone.utc)
    )
    snap = _sample_snapshot("2026-11")

    first = service.execute_run(
        db,
        owner_a,
        kind="MONTHLY",
        month="2026-11",
        reference_date=date(2026, 12, 14),
        snapshot=snap,
        idempotency_key="req-monthly-2026-11",
    )
    assert first["state"] == "SUCCEEDED"
    assert first["attempt"] == 1
    assert first["persisted"] is True
    assert first["historical_mode"] == "PERSISTED_SNAPSHOT"
    assert first["idempotent_replay"] is False
    assert first["briefing"]["llm_used"] is False
    assert "MONTHLY_BUDGET" in first["sources"]

    # Replay with same idempotency_key returns original run without duplicating
    replay = service.execute_run(
        db,
        owner_a,
        kind="MONTHLY",
        month="2026-11",
        reference_date=date(2026, 12, 14),
        snapshot=snap,
        idempotency_key="req-monthly-2026-11",
    )
    assert replay["run_id"] == first["run_id"]
    assert replay["idempotent_replay"] is True

    # Conflicting idempotency_key with different kind raises 409
    with pytest.raises(BriefingRunError) as conflict_exc:
        service.execute_run(
            db,
            owner_a,
            kind="BUDGET",
            month="2026-11",
            reference_date=date(2026, 12, 14),
            snapshot=snap,
            idempotency_key="req-monthly-2026-11",
        )
    assert conflict_exc.value.status_code == 409
    assert conflict_exc.value.code == "BRIEFING_IDEMPOTENCY_CONFLICT"

    # Explicit force_refresh creates attempt 2 while keeping attempt 1 in history
    second = service.execute_run(
        db,
        owner_a,
        kind="MONTHLY",
        month="2026-11",
        reference_date=date(2026, 12, 14),
        snapshot=snap,
        force_refresh=True,
    )
    assert second["attempt"] == 2
    assert second["run_id"] != first["run_id"]
    assert second["idempotent_replay"] is False

    listed = service.list_runs(db, owner_a, month="2026-11")
    assert listed["total"] == 2
    assert [item["attempt"] for item in listed["items"]] == [2, 1]

    # Owner B cannot see Owner A's history or detail
    assert service.list_runs(db, owner_b)["total"] == 0
    with pytest.raises(BriefingRunError) as not_found:
        service.get_run_detail(db, owner_b, first["run_id"])
    assert not_found.value.status_code == 404
    assert not_found.value.code == "BRIEFING_RUN_NOT_FOUND"


def test_overlap_blocked_when_running_and_failure_recorded_cleanly():
    db = _db()
    ensure_briefing_runs_table_for_tests(db)
    owner = uuid4()
    # Simulate an in-flight RUNNING execution for the same period
    db.execute(
        text(
            "INSERT INTO deterministic_briefing_runs "
            "(id, owner_id, kind, month, reference_date, period_key, state, attempt, started_at) "
            "VALUES ('in-flight', :owner, 'MONTHLY', '2026-11', '2026-12-14', '2026-11', 'RUNNING', 1, '2026-12-14T21:00:00Z')"
        ),
        {"owner": owner.hex},
    )
    db.commit()

    service = PersistentBriefingRunsService()
    with pytest.raises(BriefingRunError) as overlap:
        service.execute_run(
            db,
            owner,
            kind="MONTHLY",
            month="2026-11",
            reference_date=date(2026, 12, 14),
            snapshot=_sample_snapshot("2026-11"),
        )
    assert overlap.value.status_code == 409
    assert overlap.value.code == "BRIEFING_RUN_OVERLAP_BLOCKED"

    # Renderer exception records FAILED with minimized failure code
    failing_service = PersistentBriefingRunsService(
        renderer=lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("sensitive detail"))
    )
    failed = failing_service.execute_run(
        db,
        owner,
        kind="BUDGET",
        month="2026-11",
        reference_date=date(2026, 12, 14),
        snapshot=_sample_snapshot("2026-11"),
    )
    assert failed["state"] == "FAILED"
    assert failed["failure_code"] == "DETERMINISTIC_RENDER_FAILED"
    assert failed["briefing"] is None
