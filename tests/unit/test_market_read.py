from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from backend.application.services.market_read import market_registry, read_market_series
from backend.domains.external_context import RegistryKey


def test_market_registry_only_admitted_series():
    items = market_registry()
    assert {item["key"] for item in items} == {key.value for key in RegistryKey}
    assert {item["key"]: item["series_id"] for item in items}["BCB_SGS_SELIC_TARGET"] == "432"
    assert {item["key"]: item["series_id"] for item in items}["BCB_SGS_SELIC_EFFECTIVE"] == "11"
    assert {item["key"]: item["unit"] for item in items}["BCB_SGS_SELIC_TARGET"] != {
        item["key"]: item["unit"] for item in items}["BCB_SGS_SELIC_EFFECTIVE"]


def test_market_empty_history_is_unavailable(monkeypatch):
    store = Mock()
    store.list_series_history_as_of.return_value = ()
    store.get_latest_series_as_of.return_value = None
    store.get_sync_state.return_value = None
    monkeypatch.setattr("backend.application.services.market_read.ExternalObservationStoreService",
                        lambda *args, **kwargs: store)
    result = read_market_series(Mock(), RegistryKey.BCB_SGS_CDI, days=30,
                                at=datetime(2026, 12, 2, tzinfo=timezone.utc))
    assert result["last_known"] is None
    assert result["history"] == []
    assert result["value_status"] == "UNAVAILABLE"
    assert result["freshness"] != "CURRENT"
    assert store.list_series_history_as_of.call_args.kwargs["start"].isoformat() == "2026-11-03"
    with pytest.raises(ValueError):
        read_market_series(Mock(), RegistryKey.BCB_SGS_CDI, days=31)
