"""In-memory, synthetic-only execution rehearsal for existing deterministic briefings.

No scheduler, route, database write, durable history, or external delivery is
attached. This must not be used as an operational execution authority.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from threading import Lock
from typing import Callable
from uuid import UUID, uuid4

from backend.application.services.deterministic_intelligence import render_briefing


def _period_key(kind: str, reference: date) -> str:
    if kind == "DAILY":
        return reference.isoformat()
    if kind == "WEEKLY":
        return (reference - timedelta(days=reference.weekday())).isoformat()
    if kind == "MONTHLY":
        return reference.strftime("%Y-%m")
    raise ValueError("ISOLATED_BRIEFING_KIND_INVALID")


class IsolatedBriefingRuns:
    """Exercise deduplication and overlap on explicit synthetic snapshots."""

    def __init__(self, renderer: Callable = render_briefing):
        self._renderer = renderer
        self._lock = Lock()
        self._runs: dict[tuple[str, str, str], list[dict]] = {}

    def execute(self, *, owner_id: UUID, kind: str, reference: date, snapshot: dict) -> dict:
        if not isinstance(owner_id, UUID) or not isinstance(reference, date):
            raise ValueError("ISOLATED_BRIEFING_IDENTITY_INVALID")
        period = _period_key(kind, reference)
        if snapshot.get("month") != reference.strftime("%Y-%m"):
            raise ValueError("ISOLATED_BRIEFING_PERIOD_MISMATCH")
        key = (owner_id.hex, kind, period)
        with self._lock:
            prior = self._runs.get(key, [])
            if prior and prior[-1]["state"] in {"RUNNING", "SUCCEEDED"}:
                return {"state": "OVERLAP_BLOCKED" if prior[-1]["state"] == "RUNNING"
                        else "ALREADY_COMPLETED", "run_id": prior[-1]["run_id"],
                        "period_key": period, "briefing": None}
            record = {"run_id": str(uuid4()), "owner_id": owner_id.hex, "kind": kind,
                      "period_key": period, "attempt": len(prior) + 1,
                      "state": "RUNNING", "started_at": datetime.now(timezone.utc).isoformat(),
                      "finished_at": None, "failure_code": None}
            self._runs.setdefault(key, []).append(record)
        try:
            briefing = self._renderer(snapshot, kind, today=reference)
        except Exception:
            with self._lock:
                record.update(state="FAILED", finished_at=datetime.now(timezone.utc).isoformat(),
                              failure_code="DETERMINISTIC_RENDER_FAILED")
            return {"state": "FAILED", "run_id": record["run_id"],
                    "period_key": period, "briefing": None}
        with self._lock:
            record.update(state="SUCCEEDED", finished_at=datetime.now(timezone.utc).isoformat())
        return {"state": "SUCCEEDED", "run_id": record["run_id"],
                "period_key": period, "briefing": briefing}

    def history(self, owner_id: UUID) -> list[dict]:
        if not isinstance(owner_id, UUID):
            raise ValueError("ISOLATED_BRIEFING_IDENTITY_INVALID")
        with self._lock:
            return [row.copy() for (owner, _, _), rows in self._runs.items()
                    if owner == owner_id.hex for row in rows]
