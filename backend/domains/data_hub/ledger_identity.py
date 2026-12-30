"""Canonical-account identity and read-only ledger access for the Data Hub.

The effective canonical ledger is the Pierre `accounts`/`transactions` pair
(`backend.domains.pierre.models`) with COMPOSITE identity `(provider, external_id)`.
Data Hub NEVER writes to it: a certified Pierre inventory (ADR-031) admits only the
`pierre`/`PIERRE` namespaces, so foreign rows would revoke the certified scope for the
whole ledger. Data Hub facts live in `data_hub_observed_entries` with per-row provenance.

A canonical account is therefore addressed by an opaque, exact key `"<provider>:<external_id>"`
(provider never contains ':'; external_id may). Keys are compared byte-for-byte — never
case-folded and never stripped of punctuation — because distinct accounts may differ only
by such characters.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable
from uuid import UUID

from sqlalchemy import distinct, select
from sqlalchemy.orm import Session

from backend.domains.data_hub.contracts import DataHubError, DataHubErrorCode
from backend.domains.pierre.models import Account, Transaction

PIERRE_ACCOUNT_KIND = "PIERRE_ACCOUNT"
PIERRE_NAMESPACES = frozenset({"pierre", "PIERRE"})
_MAX_KEY_PART = 96
_DEBIT_TYPES = frozenset({"DEBIT", "OUTFLOW", "SAIDA", "EXPENSE", "PAYMENT"})
_CREDIT_TYPES = frozenset({"CREDIT", "INFLOW", "ENTRADA", "INCOME", "DEPOSIT"})


def owner_key(owner_id: UUID) -> str:
    """Owner storage key: 32-char lowercase hex, identical to `users.id` and briefing runs."""
    return owner_id.hex


@dataclass(frozen=True)
class LedgerAccountRef:
    provider: str
    external_id: str

    @property
    def key(self) -> str:
        return f"{self.provider}:{self.external_id}"


@dataclass(frozen=True)
class LedgerAccount:
    ref: LedgerAccountRef
    name: str
    account_type: str
    observed_currencies: tuple[str, ...]

    @property
    def currency_code(self) -> str:
        """Sole observed currency, otherwise empty: Pierre accounts carry no declared currency."""
        return self.observed_currencies[0] if len(self.observed_currencies) == 1 else ""


def make_account_key(provider: str, external_id: str) -> str:
    return LedgerAccountRef(provider, external_id).key


def parse_account_key(raw: str | None) -> LedgerAccountRef:
    """Decode an opaque canonical-account key; never normalizes or guesses."""
    text = (raw or "").strip()
    provider, sep, external_id = text.partition(":")
    if (
        not sep
        or provider not in PIERRE_NAMESPACES
        or not external_id
        or len(external_id) > _MAX_KEY_PART
        or any(ord(ch) < 32 for ch in external_id)
    ):
        raise DataHubError(DataHubErrorCode.ACCOUNT_NOT_FOUND, status_code=404)
    return LedgerAccountRef(provider, external_id)


def _observed_currencies(db: Session, ref: LedgerAccountRef) -> tuple[str, ...]:
    rows = db.execute(
        select(distinct(Transaction.currency)).where(
            Transaction.account_provider == ref.provider,
            Transaction.account_external_id == ref.external_id,
        )
    ).scalars()
    return tuple(sorted({str(c).strip().upper() for c in rows if c}))


def load_ledger_account(db: Session, ref: LedgerAccountRef) -> LedgerAccount:
    row = db.execute(
        select(Account.provider, Account.external_id, Account.name, Account.type).where(
            Account.provider == ref.provider, Account.external_id == ref.external_id
        )
    ).first()
    if row is None:
        raise DataHubError(DataHubErrorCode.ACCOUNT_NOT_FOUND, status_code=404)
    return LedgerAccount(
        ref=ref,
        name=str(row.name),
        account_type=str(row.type),
        observed_currencies=_observed_currencies(db, ref),
    )


def list_ledger_accounts(db: Session) -> list[LedgerAccount]:
    rows = db.execute(
        select(Account.provider, Account.external_id, Account.name, Account.type).order_by(
            Account.name.asc(), Account.provider.asc(), Account.external_id.asc()
        )
    ).all()
    return [
        LedgerAccount(
            ref=LedgerAccountRef(str(r.provider), str(r.external_id)),
            name=str(r.name),
            account_type=str(r.type),
            observed_currencies=_observed_currencies(
                db, LedgerAccountRef(str(r.provider), str(r.external_id))
            ),
        )
        for r in rows
        if str(r.provider) in PIERRE_NAMESPACES
    ]


def signed_ledger_amount(tx_type: str | None, amount: Decimal) -> Decimal:
    """Express a Pierre amount with explicit sign for comparison with statement rows.

    Pierre stores principal magnitudes with a DEBIT/CREDIT `type`. Unknown types keep the
    stored sign untouched so that an unrecognized semantic never flips a value silently.
    """
    kind = (tx_type or "").strip().upper()
    if kind in _DEBIT_TYPES:
        return -abs(amount)
    if kind in _CREDIT_TYPES:
        return abs(amount)
    return amount


def decimal_or_none(text: str | None) -> Decimal | None:
    try:
        value = Decimal(str(text))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return value if value.is_finite() else None


def iter_currencies(values: Iterable[str | None]) -> tuple[str, ...]:
    return tuple(sorted({str(v).strip().upper() for v in values if v}))
