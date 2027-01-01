"""Offline Pluggy Passport pilot contract; synthetic fixtures, no network or writes.

Run from the repository root:
    python project/wealth-intelligence/research/lab_open_finance_03.py

This extends the Open Finance 02 fake transport/reader. It is not an API client.
"""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from lab_open_finance_02 import FakeTransport, LabError, Reader, Scope, money, preview


def utc_instant(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as error:
        raise LabError("INVALID_WATERMARK") from error
    if parsed.tzinfo is None:
        raise LabError("WATERMARK_TIMEZONE_REQUIRED")
    return parsed.astimezone(timezone.utc)


class PilotTransport(FakeTransport):
    """Allow only one exact synthetic Item read beyond the OF02 read subset."""

    def __init__(self, fixtures: dict[str, Any], now: datetime, item_id: str):
        super().__init__(fixtures, now)
        self.item_path = f"/items/{item_id}"

    def get(self, path: str, token: str) -> dict[str, Any]:
        if path != self.item_path:
            return super().get(path, token)
        if not token.startswith("synthetic-key-"):
            raise LabError("UNAUTHORIZED")
        self.calls.append(path)
        if self.error:
            error, self.error = self.error, None
            raise LabError(error)
        if path not in self.fixtures:
            raise LabError("FIXTURE_MISSING")
        return json.loads(json.dumps(self.fixtures[path]), parse_float=Decimal)


class PilotReader(Reader):
    """Bounded observational reader; the scope is a synthetic prior assertion.

    No real account ownership or bank consent can be proved by this laboratory.
    """

    def item(self) -> dict[str, Any]:
        item = self._get(f"/items/{self.scope.item_id}", "ITEM")
        if item.get("id") != self.scope.item_id:
            raise LabError("ITEM_SCOPE_MISMATCH")
        if item.get("status") == "LOGIN_ERROR":
            raise LabError("ITEM_LOGIN_ERROR")
        if item.get("status") not in {"UPDATED", "PARTIAL_SUCCESS"}:
            raise LabError("ITEM_NOT_READY")
        expiry = item.get("consentExpiresAt")
        if expiry is not None and self.now >= utc_instant(expiry):
            raise LabError("CONSENT_EXPIRED")
        return {"item_id": self.scope.item_id, "status": item["status"],
                "coverage": "PARTIAL" if item["status"] == "PARTIAL_SUCCESS" else "REPORTED_READY",
                "consent_expires_at": expiry}

    def accounts(self) -> list[dict[str, Any]]:
        self.item()
        return super().accounts()

    def investments(self) -> list[dict[str, Any]]:
        self.item()
        return super().investments()

    def transactions_since(self, account_id: str, *, created_at_from: str,
                           max_rows: int = 1000) -> list[dict[str, Any]]:
        """Read a bounded incremental window. It never claims full coverage."""
        if max_rows < 1 or max_rows > 1500:
            raise LabError("ROW_BUDGET_INVALID")
        watermark = utc_instant(created_at_from)
        accounts = [row for row in self.accounts() if row["id"] == account_id]
        if len(accounts) != 1:
            raise LabError("ACCOUNT_NOT_OWNED")
        account = accounts[0]
        selector = urlencode({"accountId": account_id,
                              "createdAtFrom": watermark.isoformat(timespec="milliseconds").replace("+00:00", "Z")})
        rows = self._pages("/v2/transactions", selector, "TRANSACTIONS")
        if len(rows) > max_rows:
            raise LabError("ROW_BUDGET_EXCEEDED")
        result: list[dict[str, Any]] = []
        for row in rows:
            if row.get("accountId") != account_id or not row.get("id"):
                raise LabError("TRANSACTION_SCOPE_MISMATCH")
            source_date = row.get("date")
            try:
                date.fromisoformat(source_date[:10])
            except (TypeError, ValueError) as error:
                raise LabError("INVALID_SOURCE_DATE") from error
            currency = row.get("currencyCode") or account["currency"]
            if account["currency"] and currency != account["currency"]:
                raise LabError("CURRENCY_MISMATCH")
            result.append({
                "identity": (account["institution"], account["item_id"], account_id, row["id"]),
                "provider_id": row.get("providerId"), "source_date": source_date,
                "source_created_at": row.get("createdAt"), "source_updated_at": row.get("updatedAt"),
                "amount": money(row.get("amount")), "currency": currency,
                "status": row.get("status"), "retrieved_at": self.now.isoformat(),
                "authority": "EXTERNAL_OBSERVATION", "coverage": "INCREMENTAL_PARTIAL",
            })
        return result


class PilotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2027, 1, 2, tzinfo=timezone.utc)
        self.scope = Scope("synthetic-nubank", "item-a", "synthetic-owner",
                           frozenset({"ITEM", "ACCOUNTS", "TRANSACTIONS"}))
        self.account = {"id": "account-a", "itemId": "item-a", "type": "BANK", "currencyCode": "BRL"}
        self.query = "/v2/transactions?accountId=account-a&createdAtFrom=2027-01-01T00%3A00%3A00.000Z"
        self.fixtures: dict[str, Any] = {
            "/items/item-a": {"id": "item-a", "status": "UPDATED",
                               "consentExpiresAt": "2027-02-01T00:00:00Z"},
            "/accounts?itemId=item-a": {"results": [self.account]},
            self.query: {"results": [{"id": "tx-a", "accountId": "account-a", "amount": -17.25,
                                      "currencyCode": "BRL", "date": "2026-12-31T00:00:00.000Z",
                                      "createdAt": "2027-01-01T02:00:00.000Z", "status": "POSTED"}],
                         "next": None},
        }
        self.transport = PilotTransport(self.fixtures, self.now, "item-a")
        self.reader = PilotReader(self.transport, self.scope, now=self.now, max_pages=2)

    def read(self) -> list[dict[str, Any]]:
        return self.reader.transactions_since("account-a", created_at_from="2027-01-01T00:00:00Z")

    def test_incremental_source_date_and_decimal_are_not_promoted(self) -> None:
        rows = self.read()
        self.assertEqual(rows[0]["amount"], "-17.25")
        self.assertEqual(rows[0]["source_date"], "2026-12-31T00:00:00.000Z")
        self.assertEqual(rows[0]["authority"], "EXTERNAL_OBSERVATION")
        self.assertEqual(rows[0]["coverage"], "INCREMENTAL_PARTIAL")
        self.assertEqual(preview(rows, rows)[0]["state"], "UNCHANGED")
        self.assertEqual(len(self.transport.calls), 3)

    def test_consent_status_and_expiry_fail_closed(self) -> None:
        for status in ("LOGIN_ERROR", "UPDATING"):
            self.fixtures["/items/item-a"]["status"] = status
            with self.assertRaises(LabError):
                self.read()
        self.fixtures["/items/item-a"]["status"] = "UPDATED"
        self.fixtures["/items/item-a"]["consentExpiresAt"] = "2027-01-01T00:00:00Z"
        with self.assertRaisesRegex(LabError, "CONSENT_EXPIRED"):
            self.read()
        self.reader.scope = Scope("synthetic-nubank", "item-a", "synthetic-owner", self.scope.products,
                                  revoked=True)
        with self.assertRaisesRegex(LabError, "CONSENT_REVOKED"):
            self.read()

    def test_account_currency_and_cursor_scope_fail_closed(self) -> None:
        with self.assertRaisesRegex(LabError, "ACCOUNT_NOT_OWNED"):
            self.reader.transactions_since("account-other", created_at_from="2027-01-01T00:00:00Z")
        self.fixtures[self.query]["results"][0]["currencyCode"] = "USD"
        with self.assertRaisesRegex(LabError, "CURRENCY_MISMATCH"):
            self.read()
        self.fixtures[self.query]["results"][0]["currencyCode"] = "BRL"
        self.fixtures[self.query]["next"] = "?accountId=account-other&after=cursor"
        with self.assertRaisesRegex(LabError, "CURSOR_SCOPE_MISMATCH"):
            self.read()

    def test_budgets_errors_and_reconnection_review(self) -> None:
        with self.assertRaisesRegex(LabError, "WATERMARK_TIMEZONE_REQUIRED"):
            self.reader.transactions_since("account-a", created_at_from="2027-01-01T00:00:00")
        self.reader.max_pages = 1
        self.fixtures[self.query]["next"] = "?accountId=account-a&createdAtFrom=2027-01-01T00%3A00%3A00.000Z&after=x"
        with self.assertRaisesRegex(LabError, "PAGE_BUDGET_EXCEEDED"):
            self.read()
        self.fixtures[self.query]["next"] = None
        self.transport.error = "429"
        with self.assertRaisesRegex(LabError, "429"):
            self.read()
        old = {"identity": ("synthetic-nubank", "item-a", "account-a", "tx-a")}
        new = {"identity": ("synthetic-nubank", "item-b", "account-b", "tx-z")}
        self.assertEqual(preview([new], [old])[0]["state"], "NEW_OR_RECONNECTED")


if __name__ == "__main__":
    unittest.main()
