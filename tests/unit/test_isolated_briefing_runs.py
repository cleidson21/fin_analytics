"""The periodic rehearsal stores metadata only and never dispatches work."""
from datetime import date
from threading import Event, Thread
from uuid import uuid4

from backend.application.services.isolated_briefing_runs import IsolatedBriefingRuns


def _snapshot(month="2026-12"):
    return {"month": month, "state": "AVAILABLE", "insights": [], "facts": [], "limitations": []}


def test_real_deterministic_briefing_is_idempotent_per_owner_and_month():
    runs = IsolatedBriefingRuns()
    owner, other = uuid4(), uuid4()
    first = runs.execute(owner_id=owner, kind="MONTHLY", reference=date(2026, 12, 10), snapshot=_snapshot())
    repeated = runs.execute(owner_id=owner, kind="MONTHLY", reference=date(2026, 12, 20), snapshot=_snapshot())
    separate = runs.execute(owner_id=other, kind="MONTHLY", reference=date(2026, 12, 10), snapshot=_snapshot())
    assert first["state"] == "SUCCEEDED" and first["briefing"]["llm_used"] is False
    assert repeated == {"state": "ALREADY_COMPLETED", "run_id": first["run_id"],
                        "period_key": "2026-12", "briefing": None}
    assert separate["state"] == "SUCCEEDED" and separate["run_id"] != first["run_id"]
    assert len(runs.history(owner)) == 1 and len(runs.history(other)) == 1
    assert "briefing" not in runs.history(owner)[0]


def test_running_period_blocks_overlap_then_failure_allows_explicit_retry():
    entered, release = Event(), Event()
    attempts = []

    def renderer(snapshot, kind, *, today):
        attempts.append(1)
        entered.set()
        release.wait(timeout=5)
        if len(attempts) == 1:
            raise RuntimeError("private synthetic failure details")
        return {"kind": kind, "llm_used": False}

    runs = IsolatedBriefingRuns(renderer)
    owner = uuid4()
    result = []
    thread = Thread(target=lambda: result.append(runs.execute(
        owner_id=owner, kind="WEEKLY", reference=date(2026, 12, 10), snapshot=_snapshot())))
    thread.start()
    assert entered.wait(timeout=5)
    blocked = runs.execute(owner_id=owner, kind="WEEKLY", reference=date(2026, 12, 11), snapshot=_snapshot())
    assert blocked["state"] == "OVERLAP_BLOCKED" and len(attempts) == 1
    release.set()
    thread.join(timeout=5)
    assert result[0]["state"] == "FAILED"
    retry = runs.execute(owner_id=owner, kind="WEEKLY", reference=date(2026, 12, 12), snapshot=_snapshot())
    assert retry["state"] == "SUCCEEDED" and retry["run_id"] != result[0]["run_id"]
    history = runs.history(owner)
    assert [row["attempt"] for row in history] == [1, 2]
    assert history[0]["failure_code"] == "DETERMINISTIC_RENDER_FAILED"
    assert "private synthetic failure details" not in str(history)
