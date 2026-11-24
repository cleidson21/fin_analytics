"""Resolve BRL ledger values from existing source data and reviewed account authority."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel

from backend.domains.pierre.models import Transaction


ACCOUNT_AMOUNT_FIELD = "amount_in_account_currency"
ACCOUNT_AMOUNT_STALE = "_finanalytics_account_amount_stale"
CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("9999999999.99")


class IncompatibleCurrency(ValueError):
    code = "INCOMPATIBLE_CURRENCY"


class LedgerMoney(BaseModel):
    original_amount: Decimal
    original_currency: str | None
    brl_amount: Decimal | None = None
    normalized_currency: Literal["BRL"] | None = None
    source: Literal["ORIGINAL_BRL", "PIERRE_ACCOUNT_AMOUNT"] | None = None
    status: Literal["REPORTED", "PROVISIONAL", "UNAVAILABLE"]
    reason: Literal["ORIGINAL_CURRENCY_INVALID", "ACCOUNT_CURRENCY_NOT_AUTHORIZED",
                    "ACCOUNT_AMOUNT_INVALID"] | None = None


@dataclass
class BrlTotal:
    value: Decimal | None = Decimal("0.00")
    provisional: bool = False

    def add(self, money: LedgerMoney, *, absolute: bool = True) -> None:
        if self.value is None or money.brl_amount is None:
            self.value = None
            self.provisional = False
            return
        self.value += abs(money.brl_amount) if absolute else money.brl_amount
        self.provisional |= money.status == "PROVISIONAL"


class LedgerMoneyResolver:
    def __init__(self, accounts=()):
        # The caller supplies accounts from an already verified certificate.
        self._brl_accounts = {
            (account.provider, account.external_id)
            for account in accounts
            if account.monetary_authority is not None
            and account.monetary_authority.currency == "BRL"
        }

    def resolve(self, tx: Transaction) -> LedgerMoney:
        original = {"original_amount": tx.amount, "original_currency": tx.currency}
        status = "PROVISIONAL" if tx.status == "PENDING" else "REPORTED"
        if tx.currency == "BRL":
            return LedgerMoney(**original, brl_amount=tx.amount, normalized_currency="BRL",
                               source="ORIGINAL_BRL", status=status)
        if (not tx.currency or len(tx.currency) != 3 or not tx.currency.isascii()
                or not tx.currency.isalpha() or not tx.currency.isupper() or tx.currency == "XXX"):
            return LedgerMoney(**original, status="UNAVAILABLE", reason="ORIGINAL_CURRENCY_INVALID")
        if (tx.account_provider, tx.account_external_id) not in self._brl_accounts:
            return LedgerMoney(**original, status="UNAVAILABLE", reason="ACCOUNT_CURRENCY_NOT_AUTHORIZED")
        value = self._account_amount(tx)
        if value is None:
            return LedgerMoney(**original, status="UNAVAILABLE", reason="ACCOUNT_AMOUNT_INVALID")
        return LedgerMoney(**original, brl_amount=value, normalized_currency="BRL",
                           source="PIERRE_ACCOUNT_AMOUNT", status=status)

    @staticmethod
    def _account_amount(tx: Transaction) -> Decimal | None:
        try:
            payload = json.loads(tx.extra_json or "{}", parse_float=Decimal)
            if not isinstance(payload, dict) or payload.get(ACCOUNT_AMOUNT_STALE):
                return None
            raw = payload.get(ACCOUNT_AMOUNT_FIELD)
            if type(raw) not in (str, int, Decimal):
                return None
            amount = Decimal(raw)
            if (not amount.is_finite() or abs(amount) > MAX_AMOUNT
                    or amount != amount.quantize(CENT)):
                return None
            if (amount < 0 < tx.amount or tx.amount < 0 < amount
                    or (tx.amount == 0 and amount != 0)):
                return None
            return amount.quantize(CENT)
        except (ValueError, InvalidOperation):
            return None

    def total(self, transactions: Iterable[Transaction], *, absolute: bool = True) -> BrlTotal:
        total = BrlTotal()
        for tx in transactions:
            total.add(self.resolve(tx), absolute=absolute)
            if total.value is None:
                break
        return total
