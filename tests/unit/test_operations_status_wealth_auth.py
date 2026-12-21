"""Unit tests for read-only wealth_authorization status in /operations/status."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from backend.api.routers import operations_status
from backend.application.services.wealth_scope import WealthScopeDenied


def test_wealth_authorization_disabled_legacy_fallback(monkeypatch):
    monkeypatch.setattr(operations_status.settings, "WEALTH_SCOPE_ENABLED", False)
    result = operations_status.wealth_authorization_status(None, uuid4())
    assert result == {
        "enabled": False,
        "state": "DISABLED_LEGACY_FALLBACK",
        "expires_at": None,
        "days_remaining": None,
        "expiry_attention": False,
        "capabilities": [],
    }


def test_wealth_authorization_valid_without_private_identifiers(monkeypatch):
    monkeypatch.setattr(operations_status.settings, "WEALTH_SCOPE_ENABLED", True)
    expires = datetime.now(timezone.utc) + timedelta(days=20)
    fake_cert = SimpleNamespace(
        certificate_id=uuid4(),
        account_id="acc-private-123",
        account_evidence="private-evidence",
        expires_at=expires,
        capabilities=frozenset({"wealth.read", "wealth.write"}),
    )
    monkeypatch.setattr(
        operations_status,
        "resolve_wealth_scope",
        lambda db, owner_id, cap: fake_cert,
    )

    result = operations_status.wealth_authorization_status(None, uuid4())
    assert result["enabled"] is True
    assert result["state"] == "VALID"
    assert result["expires_at"] == expires.isoformat()
    assert result["days_remaining"] >= 19
    assert result["expiry_attention"] is False
    assert result["capabilities"] == ["wealth.read", "wealth.write"]
    # Must never leak private identifiers or paths
    serialized = str(result)
    assert "acc-private-123" not in serialized
    assert "private-evidence" not in serialized
    assert str(fake_cert.certificate_id) not in serialized


def test_wealth_authorization_denied_returns_unavailable(monkeypatch):
    monkeypatch.setattr(operations_status.settings, "WEALTH_SCOPE_ENABLED", True)

    def _deny(db, owner_id, cap):
        raise WealthScopeDenied("denied")

    monkeypatch.setattr(operations_status, "resolve_wealth_scope", _deny)
    result = operations_status.wealth_authorization_status(None, uuid4())
    assert result == {
        "enabled": True,
        "state": "UNAVAILABLE",
        "expires_at": None,
        "days_remaining": None,
        "expiry_attention": False,
        "capabilities": [],
    }
