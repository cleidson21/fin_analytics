"""Offline Meu Pluggy contract experiment. Standard library; never calls the API.

Run: python project/wealth-intelligence/research/lab_open_finance_02.py
All identities and amounts below are synthetic. No persistence or confirmation path.
"""

from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import parse_qs


class LabError(Exception):
    """A bounded, non-financial failure in the experimental reader."""


@dataclass(frozen=True)
class Scope:
    institution: str
    item_id: str
    owner: str
    products: frozenset[str]
    consent_expires_at: datetime | None = None
    revoked: bool = False


def money(value: Any) -> str | None:
    """Keep the provider's decimal text, with no float-based computation."""
    if value is None:
        return None
    if isinstance(value, float) or isinstance(value, bool):
        raise LabError("UNSAFE_MONETARY_TYPE")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise LabError("INVALID_MONEY") from error
    if not parsed.is_finite():
        raise LabError("INVALID_MONEY")
    return str(parsed)


class FakeTransport:
    """Deliberately rejects any path outside the documented read subset."""

    def __init__(self, fixtures: dict[str, Any], now: datetime):
        self.fixtures = fixtures
        self.now = now
        self.calls: list[str] = []
        self.auth_count = 0
        self.error: str | None = None

    def auth(self, client_id: str, client_secret: str) -> tuple[str, datetime]:
        self.auth_count += 1
        if not client_id or not client_secret:
            raise LabError("AUTH_FAILED")
        return (f"synthetic-key-{self.auth_count}", self.now + timedelta(hours=2))

    def get(self, path: str, token: str) -> dict[str, Any]:
        if not token.startswith("synthetic-key-"):
            raise LabError("UNAUTHORIZED")
        if not path.startswith(("/accounts?itemId=", "/v2/transactions?accountId=", "/v2/investments?itemId=")):
            raise LabError("PATH_NOT_ADMITTED")
        self.calls.append(path)
        if self.error:
            error, self.error = self.error, None
            raise LabError(error)
        if path not in self.fixtures:
            raise LabError("FIXTURE_MISSING")
        # parse_float=Decimal models a JSON HTTP boundary without binary float loss.
        return json.loads(json.dumps(self.fixtures[path]), parse_float=Decimal)


class Reader:
    def __init__(self, transport: FakeTransport, scope: Scope, *, now: datetime, max_pages: int = 3):
        self.transport = transport
        self.scope = scope
        self.now = now
        self.max_pages = max_pages
        self.token: str | None = None
        self.token_expires_at = now

    def _check(self, product: str) -> None:
        if self.scope.revoked:
            raise LabError("CONSENT_REVOKED")
        if self.scope.consent_expires_at and self.now >= self.scope.consent_expires_at:
            raise LabError("CONSENT_EXPIRED")
        if product not in self.scope.products:
            raise LabError("PRODUCT_NOT_CONSENTED")
        if not self.scope.owner or not self.scope.institution or not self.scope.item_id:
            raise LabError("SCOPE_INCOMPLETE")

    def _get(self, path: str, product: str) -> dict[str, Any]:
        self._check(product)
        if not self.token or self.now >= self.token_expires_at:
            self.token, self.token_expires_at = self.transport.auth("synthetic-id", "synthetic-secret")
        return self.transport.get(path, self.token)

    def accounts(self) -> list[dict[str, Any]]:
        path = f"/accounts?itemId={self.scope.item_id}"
        rows = self._get(path, "ACCOUNTS").get("results")
        if not isinstance(rows, list):
            raise LabError("BAD_ACCOUNTS_RESPONSE")
        normalized = []
        for row in rows:
            if row.get("itemId") != self.scope.item_id or not row.get("id"):
                raise LabError("ACCOUNT_SCOPE_MISMATCH")
            normalized.append({"id": row["id"], "item_id": self.scope.item_id,
                               "institution": self.scope.institution, "type": row.get("type"),
                               "currency": row.get("currencyCode")})
        return normalized

    def _pages(self, base: str, selector: str, product: str) -> list[dict[str, Any]]:
        path = f"{base}?{selector}"
        seen: set[str] = set()
        rows: list[dict[str, Any]] = []
        for _ in range(self.max_pages):
            if path in seen:
                raise LabError("CURSOR_LOOP")
            seen.add(path)
            page = self._get(path, product)
            if not isinstance(page.get("results"), list):
                raise LabError("BAD_PAGE")
            rows.extend(page["results"])
            following = page.get("next")
            if following is None:
                return rows
            if not isinstance(following, str) or not following.startswith("?"):
                raise LabError("BAD_CURSOR")
            query = parse_qs(following[1:], keep_blank_values=True)
            expected = dict(parse_qs(selector))
            if (set(query) != set(expected) | {"after"} or len(query["after"]) != 1
                    or not query["after"][0]
                    or any(query.get(k) != value for k, value in expected.items())):
                raise LabError("CURSOR_SCOPE_MISMATCH")
            path = base + following  # Opaque next query is used verbatim.
        raise LabError("PAGE_BUDGET_EXCEEDED")

    def transactions(self, account: dict[str, Any]) -> list[dict[str, Any]]:
        if account not in self.accounts():
            raise LabError("ACCOUNT_NOT_OWNED")
        rows = self._pages("/v2/transactions", f"accountId={account['id']}", "TRANSACTIONS")
        result = []
        for row in rows:
            if row.get("accountId") != account["id"] or not row.get("id"):
                raise LabError("TRANSACTION_SCOPE_MISMATCH")
            result.append({"identity": (account["institution"], account["item_id"],
                                        account["id"], row["id"]),
                           "provider_id": row.get("providerId"), "date": row.get("date"),
                           "amount": money(row.get("amount")), "currency": account["currency"],
                           "status": row.get("status"), "coverage": "PARTIAL" if row.get("amount") is None else "OBSERVED"})
        return result

    def investments(self) -> list[dict[str, Any]]:
        rows = self._pages("/v2/investments", f"itemId={self.scope.item_id}", "INVESTMENTS")
        result = []
        for row in rows:
            if row.get("itemId") != self.scope.item_id or not row.get("id"):
                raise LabError("INVESTMENT_SCOPE_MISMATCH")
            result.append({"identity": (self.scope.institution, self.scope.item_id, row["id"]),
                           "amount": money(row.get("amount")), "currency": row.get("currencyCode"),
                           "coverage": "PARTIAL" if row.get("amount") is None or not row.get("currencyCode") else "OBSERVED"})
        return result


def preview(current: list[dict[str, Any]], prior: list[dict[str, Any]],
            other_source_keys: set[tuple[str, ...]] = frozenset()) -> list[dict[str, Any]]:
    """Read-only effects. No cross-source or post-reconnection merge."""
    previous = {tuple(row["identity"]): row for row in prior}
    seen: set[tuple[str, ...]] = set()
    effects = []
    for row in current:
        key = tuple(row["identity"])
        if key in seen:
            state = "DUPLICATE_IN_PAGE_SET"
        elif key in other_source_keys:
            state = "REVIEW_CROSS_SOURCE"
        elif key not in previous:
            state = "NEW_OR_RECONNECTED"
        elif row == previous[key]:
            state = "UNCHANGED"
        else:
            state = "CHANGED_REVIEW"
        seen.add(key)
        effects.append({"identity": key, "state": state})
    return effects


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 21, tzinfo=timezone.utc)
        self.scope = Scope("synthetic-bank", "item-a", "synthetic-owner",
                           frozenset({"ACCOUNTS", "TRANSACTIONS", "INVESTMENTS"}))
        self.account = {"id": "account-a", "itemId": "item-a", "type": "BANK", "currencyCode": "BRL"}
        self.fixtures = {
            "/accounts?itemId=item-a": {"results": [self.account]},
            "/v2/transactions?accountId=account-a": {"results": [
                {"id": "tx-1", "accountId": "account-a", "amount": -12.34, "date": "2026-12-01", "status": "POSTED"}],
                "next": "?accountId=account-a&after=opaque-1"},
            "/v2/transactions?accountId=account-a&after=opaque-1": {"results": [
                {"id": "tx-2", "accountId": "account-a", "amount": None, "date": "2026-12-02", "status": "PENDING"}], "next": None},
            "/v2/investments?itemId=item-a": {"results": [
                {"id": "inv-1", "itemId": "item-a", "amount": 1.23456789, "currencyCode": "USD"}], "next": None},
        }
        self.transport = FakeTransport(self.fixtures, self.now)
        self.reader = Reader(self.transport, self.scope, now=self.now)

    def test_auth_expiry_and_explicit_consent(self):
        self.reader.accounts()
        self.assertEqual(self.transport.auth_count, 1)
        self.reader.accounts()
        self.assertEqual(self.transport.auth_count, 1)
        self.reader.now += timedelta(hours=2)
        self.transport.now += timedelta(hours=2)
        self.reader.accounts()
        self.assertEqual(self.transport.auth_count, 2)
        self.reader.scope = Scope("synthetic-bank", "item-a", "synthetic-owner", self.scope.products, revoked=True)
        with self.assertRaisesRegex(LabError, "CONSENT_REVOKED"):
            self.reader.accounts()

    def test_discovery_cursor_decimal_partial_and_currency(self):
        account = self.reader.accounts()[0]
        rows = self.reader.transactions(account)
        self.assertEqual([row["amount"] for row in rows], ["-12.34", None])
        self.assertEqual([row["coverage"] for row in rows], ["OBSERVED", "PARTIAL"])
        investments = self.reader.investments()
        self.assertEqual(investments[0]["amount"], "1.23456789")
        self.assertEqual(investments[0]["currency"], "USD")

    def test_scope_and_cursor_tampering_fail_closed(self):
        account = self.reader.accounts()[0]
        with self.assertRaisesRegex(LabError, "ACCOUNT_NOT_OWNED"):
            self.reader.transactions({**account, "id": "account-b"})
        self.fixtures["/v2/transactions?accountId=account-a"]["next"] = "?accountId=account-b&after=opaque-1"
        with self.assertRaisesRegex(LabError, "CURSOR_SCOPE_MISMATCH"):
            self.reader.transactions(account)

    def test_cursor_loop_and_page_budget(self):
        account = self.reader.accounts()[0]
        self.fixtures["/v2/transactions?accountId=account-a&after=opaque-1"]["next"] = "?accountId=account-a&after=opaque-1"
        with self.assertRaisesRegex(LabError, "CURSOR_LOOP"):
            self.reader.transactions(account)
        self.reader.max_pages = 1
        with self.assertRaisesRegex(LabError, "PAGE_BUDGET_EXCEEDED"):
            self.reader.transactions(account)

    def test_rate_timeout_and_expired_consent(self):
        for code in ("429", "TIMEOUT"):
            self.transport.error = code
            with self.assertRaisesRegex(LabError, code):
                self.reader.accounts()
        self.reader.scope = Scope("synthetic-bank", "item-a", "synthetic-owner", self.scope.products,
                                  self.now - timedelta(seconds=1))
        with self.assertRaisesRegex(LabError, "CONSENT_EXPIRED"):
            self.reader.accounts()

    def test_reconnect_idempotence_and_cross_source(self):
        old = {"identity": ("synthetic-bank", "item-a", "account-a", "tx-1"), "amount": "12.00"}
        same = dict(old)
        changed = {**old, "amount": "13.00"}
        reconnected = {"identity": ("synthetic-bank", "item-b", "account-b", "tx-new"), "amount": "12.00"}
        self.assertEqual(preview([same], [old])[0]["state"], "UNCHANGED")
        self.assertEqual(preview([changed], [old])[0]["state"], "CHANGED_REVIEW")
        self.assertEqual(preview([reconnected], [old])[0]["state"], "NEW_OR_RECONNECTED")
        self.assertEqual(preview([same, same], [old])[1]["state"], "DUPLICATE_IN_PAGE_SET")
        self.assertEqual(preview([same], [], {old["identity"]})[0]["state"], "REVIEW_CROSS_SOURCE")

    def test_invalid_money_and_missing_product(self):
        for value in (float("nan"), "Infinity", "not-money"):
            with self.assertRaises(LabError):
                money(value)
        self.reader.scope = Scope("synthetic-bank", "item-a", "synthetic-owner", frozenset({"ACCOUNTS"}))
        with self.assertRaisesRegex(LabError, "PRODUCT_NOT_CONSENTED"):
            self.reader.investments()


if __name__ == "__main__":
    unittest.main()
