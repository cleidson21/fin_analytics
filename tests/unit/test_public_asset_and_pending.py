"""Admission and operational queue contracts without provider or financial writes."""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from backend.application.services.governance_pending_read import read_governance_pending
from backend.application.services.market_radar_read import read_market_radar
from backend.application.services.public_asset_read import read_public_asset
from backend.domain.enums.provider_type import ProviderType
from backend.domains.market.technical import DailyPrice
from backend.infrastructure.persistence.models.sync_log import SyncStatus
from backend.integrations.brapi.provider import BrapiHistory


def _prices(gap=False):
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    return tuple(DailyPrice("B3", "PETR4", "BRL", "ADJUSTED", date(2026, 12, day),
                            Decimal(value), now, "BRAPI_FREE", gap and day == 2)
                 for day, value in ((1, "10"), (2, "11")))


def test_public_asset_does_not_require_position_or_invent_current_quote():
    result = read_public_asset("B3", "PETR4", BrapiHistory("AVAILABLE", _prices()))
    assert result["history"]["last_observed"]["value"] == "11"
    assert result["history"]["freshness"] == "UNKNOWN"
    assert result["quote"]["value"] is None
    assert result["fundamentals"]["state"] == "NOT_LINKED"
    assert result["private_position"]["state"] == "NOT_INCLUDED"
    assert result["portfolio_valuation_authority"] is False


def test_public_asset_admission_and_provider_failure_remain_distinct():
    with pytest.raises(ValueError, match="NOT_ADMITTED"):
        read_public_asset("B3", "KNCR11", BrapiHistory("AVAILABLE", _prices()))
    result = read_public_asset("B3", "PETR4", BrapiHistory("QUOTA_LIMITED", reason="HTTP_429"))
    assert result["history"]["state"] == "UNAVAILABLE"
    assert result["history"]["provider_state"] == "QUOTA_LIMITED"
    assert result["history"]["currency"] is None


def test_known_session_gap_suppresses_unjustified_price_change():
    result = read_market_radar(market="B3", symbol="PETR4", observations=_prices(gap=True),
                               source_admitted=True)
    assert result["price_change"] is None


def _run(run_id, user, status, metadata=None):
    return SimpleNamespace(id=run_id, user_id=user, provider=ProviderType.MYPROFIT_PROVENTOS,
                           status=status, start_time=datetime(2026, 12, 11, tzinfo=timezone.utc),
                           provider_metadata=metadata or {})


def test_pending_queue_is_paginated_minimized_and_deduplicated():
    decision = {"source_line_no": 11, "decision_fingerprint": "b" * 64,
                "conflict_reason": "PAYMENT_AMOUNT_DIFFERS", "reason": "owner private explanation"}
    logs = [_run("run-a", "owner", SyncStatus.RUNNING, {"source_sha256": "a" * 64,
                "parse_report": {"total_rows": 2}, "staging_rows": [{"private": "do not expose"}]}),
            _run("run-b", "owner", SyncStatus.SUCCESS,
                 {"conflict_resolution": {"decisions": [decision, decision], "decided_at": "2026-12-11T10:00:00Z"}})]
    first = read_governance_pending(logs, page=1, page_size=1)
    second = read_governance_pending(logs, page=2, page_size=1)
    assert first["total"] == 2 and first["has_next"] is True
    assert second["total"] == 2 and second["has_next"] is False
    assert first["summary"]["documentary_divergence"] == 1
    assert "owner private explanation" not in str(first) + str(second)
    assert "do not expose" not in str(first) + str(second)
    assert {item["nature"] for item in first["items"] + second["items"]} == {
        "FINANCIAL_REVIEW", "FINANCIAL_DIVERGENCE"}


def test_pending_queue_excludes_voluntary_cancellation_and_includes_partial():
    logs = [_run("cancel", "owner", SyncStatus.FAILED, {"cancellation": {"contract": "IMPORT_STAGING_CANCEL.v1"}}),
            _run("partial", "owner", SyncStatus.PARTIAL, {"source_sha256": "a" * 64}),
            _run("failed", "owner", SyncStatus.FAILED, {})]
    result = read_governance_pending(logs, page=1, page_size=20)
    assert {item["run_id"] for item in result["items"]} == {"partial", "failed"}
    assert result["summary"]["financial_review"] == 1
    assert result["summary"]["technical_failure"] == 1
