"""Provider-agnostic normalization contracts for Pluggy, historical Pierre, and Smart Import OFX/CSV (V4-01.2 + V4-02A).

Invariants:
- Reuses `backend/domains/data_hub/adapters.py` (`ParseResult`) without duplicating parsers.
- Preserves exact `Decimal` amounts, observed balances (never coercing absence to zero), and exact `raw_status`.
- Explicit statuses: `POSTED`, `PENDING`, `CANCELLED`, `UNKNOWN` (unknown external statuses are
  NEVER promoted to `POSTED`).
- Separates `purchase_date` (when provided), installment `occurred_on`, and `official_due_date`
  (ONLY when official bill due date evidence exists).
- Preserves source temporal/version evidence (`source_updated_at`, `source_version`) for safe
  out-of-order reconciliation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from typing import Any

from backend.domains.data_hub.contracts import ParseResult

_IN_FLIGHT_PENDING_DAYS = 7
_POSTED_ALIASES = frozenset({"POSTED", "CONFIRMED", "SETTLED", "COMPLETED"})
_PENDING_ALIASES = frozenset({"PENDING"})
_CANCELLED_ALIASES = frozenset({"CANCELLED", "CANCELED", "VOIDED", "REVERSED_CANCELLED"})
_DEFAULT_PLUGGY_RESOURCES = ("ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS")


def _exact_decimal(raw: Any) -> Decimal:
    if isinstance(raw, Decimal):
        val = raw
    else:
        try:
            val = Decimal(str(raw).strip())
        except (InvalidOperation, ValueError, TypeError) as err:
            raise ValueError(f"Invalid exact Decimal value: {raw!r}") from err
    if not val.is_finite():
        raise ValueError(f"Non-finite Decimal value: {raw!r}")
    return val


def _iso_date(raw: str | date | datetime) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    return date.fromisoformat(str(raw).strip()[:10])


def _optional_iso_date(raw: Any) -> date | None:
    if raw is None or str(raw).strip() == "":
        return None
    return _iso_date(raw)


def pluggy_bill_forecast_date(raw: dict[str, Any]) -> str | None:
    """Return a valid billing month. Pluggy supplies it inside creditCardMetadata."""
    metadata = raw.get("creditCardMetadata")
    value = metadata.get("billForecastDate") if isinstance(metadata, dict) else None
    if isinstance(value, str) and len(value) == 7 and value.isascii():
        try:
            if date.fromisoformat(f"{value}-01").strftime("%Y-%m") == value:
                return value
        except ValueError:
            pass
    return None


def _stable_hash(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class NormalizedConnection:
    provider: str
    external_item_id: str
    institution_name: str
    institution_code: str | None = None
    connector_kind: str = "OPEN_FINANCE"
    transport_mode: str = "SIMULATED"
    authorized_resources: tuple[str, ...] = _DEFAULT_PLUGGY_RESOURCES
    consent_state: str = "ACTIVE"
    consent_granted_at: str | None = None
    consent_expires_at: str | None = None
    last_synced_at: str | None = None


@dataclass(frozen=True)
class NormalizedAccount:
    external_account_id: str
    name: str
    account_type: str
    currency_code: str
    institution_name: str
    canonical_hint_key: str | None = None
    masked_number: str | None = None


@dataclass(frozen=True)
class NormalizedBalance:
    external_account_id: str
    balance_type: str  # BANK_CURRENT | BANK_AVAILABLE | CREDIT_CARD_CURRENT | CREDIT_LIMIT | AVAILABLE_CREDIT_LIMIT | INVESTMENT_TOTAL
    amount: Decimal | None  # None = unavailable in source (NEVER coerced to 0!)
    currency_code: str
    reference_at: str
    availability_state: str  # AVAILABLE | UNAVAILABLE_IN_SOURCE | STALE
    freshness_state: str = "FRESH"
    raw_payload: dict[str, Any] = field(default_factory=dict)

    @property
    def idempotency_hash(self) -> str:
        return _stable_hash(
            {
                "kind": "BALANCE",
                "acct": self.external_account_id,
                "balance_type": self.balance_type,
                "amount": format(self.amount, "f") if self.amount is not None else None,
                "currency": self.currency_code,
                "reference_at": self.reference_at,
                "availability": self.availability_state,
            }
        )


@dataclass(frozen=True)
class NormalizedTransaction:
    external_account_id: str
    external_record_id: str | None
    provider_id: str | None
    occurred_on: date
    posted_on: date | None
    amount: Decimal
    currency_code: str
    direction: str
    status: str  # POSTED | PENDING | CANCELLED | UNKNOWN
    raw_status: str
    status_interpretation: str
    raw_description: str
    merchant_name: str | None = None
    raw_provider_category_id: str | None = None
    raw_provider_category_name: str | None = None
    installment_number: int | None = None
    total_installments: int | None = None
    bill_external_id: str | None = None
    purchase_date: date | None = None
    official_due_date: date | None = None
    bill_forecast_date: str | None = None
    source_updated_at: str | None = None
    source_version: int | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)

    @property
    def idempotency_hash(self) -> str:
        """Hash of ALL financially relevant source fields; only identical payloads match within a connection."""
        return _stable_hash(
            {
                "kind": "TRANSACTION",
                "acct": self.external_account_id,
                "ext_id": self.external_record_id,
                "provider_id": self.provider_id,
                "date": self.occurred_on.isoformat(),
                "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
                "official_due_date": self.official_due_date.isoformat() if self.official_due_date else None,
                "amount": format(self.amount, "f"),
                "currency": self.currency_code,
                "direction": self.direction,
                "status": self.status,
                "raw_status": self.raw_status,
                "desc": self.raw_description,
                "merchant": self.merchant_name,
                "cat_id": self.raw_provider_category_id,
                "cat_name": self.raw_provider_category_name,
                "bill_id": self.bill_external_id,
                "inst_num": self.installment_number,
                "inst_tot": self.total_installments,
                **({"bill_forecast_date": self.bill_forecast_date} if self.bill_forecast_date else {}),
                **({"operation_type": self.raw_payload["operationType"]} if self.raw_payload.get("operationType") else {}),
                "source_updated_at": self.source_updated_at,
                "source_version": self.source_version,
            }
        )


@dataclass(frozen=True)
class NormalizedInvestmentPosition:
    external_account_id: str
    external_record_id: str | None
    instrument_code: str | None
    instrument_name: str
    asset_class: str
    quantity: Decimal | None
    unit_value: Decimal | None
    balance: Decimal | None
    amount_original: Decimal | None
    average_price: Decimal | None
    cost_basis_status: str
    currency_code: str
    as_of_date: date
    raw_payload: dict[str, Any] = field(default_factory=dict)

    @property
    def idempotency_hash(self) -> str:
        return _stable_hash(
            {
                "kind": "INVESTMENT_POSITION",
                "acct": self.external_account_id,
                "ext_id": self.external_record_id,
                "code": self.instrument_code,
                "name": self.instrument_name,
                "as_of": self.as_of_date.isoformat(),
                "balance": format(self.balance, "f") if self.balance is not None else None,
                "avg": format(self.average_price, "f") if self.average_price is not None else None,
            }
        )


@dataclass(frozen=True)
class NormalizedCoverage:
    external_account_id: str
    resource_kind: str
    coverage_state: str
    freshness_state: str = "FRESH"
    period_start: date | None = None
    period_end: date | None = None
    record_count: int = 0
    reason_code: str | None = None
    limitations: tuple[str, ...] = ()


@dataclass(frozen=True)
class NormalizedBatch:
    source_namespace: str
    connection: NormalizedConnection
    accounts: tuple[NormalizedAccount, ...]
    transactions: tuple[NormalizedTransaction, ...]
    investments: tuple[NormalizedInvestmentPosition, ...]
    coverages: tuple[NormalizedCoverage, ...]
    retrieved_at: str
    balances: tuple[NormalizedBalance, ...] = ()
    as_of_date: date | None = None
    requested_resources: tuple[str, ...] = ()


def _map_pluggy_account_type(raw_type: str, raw_subtype: str | None = None) -> str:
    t = (raw_type or "").strip().upper()
    s = (raw_subtype or "").strip().upper()
    if t == "CREDIT" or "CREDIT" in s:
        return "CREDIT_CARD"
    if "SAVING" in s:
        return "SAVINGS"
    if t == "INVESTMENT":
        return "INVESTMENT"
    return "CHECKING"


def _interpret_external_status(
    *,
    raw_status: str | None,
    account_type: str,
    occurred_on: date,
    as_of_date: date,
    has_bill_evidence: bool,
    has_installment_meta: bool,
    future_billing_month: bool = False,
) -> tuple[str, str, str]:
    """Preserve exact external status without promoting unknown/cancelled states to POSTED."""
    raw_clean = str(raw_status).strip() if raw_status is not None and str(raw_status).strip() else "UNKNOWN"
    st = raw_clean.upper()

    if st in _POSTED_ALIASES:
        return "POSTED", raw_clean, "CONFIRMED_POSTED"
    if st in _CANCELLED_ALIASES:
        return "CANCELLED", raw_clean, "CANCELLED_BY_SOURCE"
    if st in _PENDING_ALIASES:
        if account_type == "CREDIT_CARD" and has_installment_meta and (
            occurred_on > as_of_date or future_billing_month
        ):
            return "PENDING", raw_clean, "OBSERVED_FUTURE_INSTALLMENT"
        age = as_of_date - occurred_on
        if account_type == "CREDIT_CARD" and (age > timedelta(days=_IN_FLIGHT_PENDING_DAYS) or not has_bill_evidence):
            return "PENDING", raw_clean, "PENDING_UNVERIFIED_HISTORY"
        if age > timedelta(days=_IN_FLIGHT_PENDING_DAYS):
            return "PENDING", raw_clean, "PENDING_UNVERIFIED_HISTORY"
        return "PENDING", raw_clean, "PENDING_IN_FLIGHT"

    return "UNKNOWN", raw_clean, "EXTERNAL_STATUS_UNKNOWN"


def _extract_account_balances(
    raw_acct: dict[str, Any],
    *,
    ext_id: str,
    acct_type: str,
    currency_code: str,
    retrieved_at: str,
) -> list[NormalizedBalance]:
    """Extract observed balances preserving Decimal, type separation, timestamp, and explicit absence."""
    out: list[NormalizedBalance] = []
    ref_at = str(raw_acct.get("balanceUpdatedAt") or raw_acct.get("updatedAt") or retrieved_at)
    freshness = str(raw_acct.get("balanceFreshness") or "FRESH").upper()
    if freshness not in {"FRESH", "STALE", "UNKNOWN"}:
        freshness = "UNKNOWN"

    def _emit(btype: str, raw_val: Any, source_key: str) -> None:
        if raw_val is None:
            out.append(
                NormalizedBalance(
                    external_account_id=ext_id,
                    balance_type=btype,
                    amount=None,
                    currency_code=currency_code,
                    reference_at=ref_at,
                    availability_state="UNAVAILABLE_IN_SOURCE",
                    freshness_state=freshness,
                    raw_payload={"accountId": ext_id, "field": source_key, "value": None, "reference_at": ref_at},
                )
            )
            return
        dec = _exact_decimal(raw_val)
        out.append(
            NormalizedBalance(
                external_account_id=ext_id,
                balance_type=btype,
                amount=dec,
                currency_code=currency_code,
                reference_at=ref_at,
                availability_state="STALE" if freshness == "STALE" else "AVAILABLE",
                freshness_state=freshness,
                raw_payload={
                    "accountId": ext_id,
                    "field": source_key,
                    "value": format(dec, "f"),
                    "currencyCode": currency_code,
                    "reference_at": ref_at,
                },
            )
        )

    if acct_type in {"CHECKING", "SAVINGS", "CASH"}:
        if "balance" in raw_acct:
            _emit("BANK_CURRENT", raw_acct.get("balance"), "balance")
        bank_data = raw_acct.get("bankData") or {}
        if "availableBalance" in bank_data:
            _emit("BANK_AVAILABLE", bank_data.get("availableBalance"), "bankData.availableBalance")
        elif "availableBalance" in raw_acct:
            _emit("BANK_AVAILABLE", raw_acct.get("availableBalance"), "availableBalance")
    elif acct_type == "CREDIT_CARD":
        if "balance" in raw_acct:
            _emit("CREDIT_CARD_CURRENT", raw_acct.get("balance"), "balance")
        credit_data = raw_acct.get("creditData") or {}
        if "creditLimit" in credit_data:
            _emit("CREDIT_LIMIT", credit_data.get("creditLimit"), "creditData.creditLimit")
        elif "creditLimit" in raw_acct:
            _emit("CREDIT_LIMIT", raw_acct.get("creditLimit"), "creditLimit")
        if "availableCreditLimit" in credit_data:
            _emit("AVAILABLE_CREDIT_LIMIT", credit_data.get("availableCreditLimit"), "creditData.availableCreditLimit")
        elif "availableCreditLimit" in raw_acct:
            _emit("AVAILABLE_CREDIT_LIMIT", raw_acct.get("availableCreditLimit"), "availableCreditLimit")
    elif acct_type == "INVESTMENT":
        if "balance" in raw_acct:
            _emit("INVESTMENT_TOTAL", raw_acct.get("balance"), "balance")

    return out


def normalize_pluggy_payload(
    payload: dict[str, Any],
    *,
    as_of_date: date | None = None,
) -> NormalizedBatch:
    """Normalize a synthetic Pluggy item/accounts/balances/transactions/bills/investments payload."""
    ref_date = as_of_date or datetime.now(timezone.utc).date()
    retrieved_at = str(payload.get("retrieved_at") or datetime.now(timezone.utc).isoformat())
    item = payload["item"]
    raw_auth_res = item.get("authorized_resources")
    auth_resources = (
        tuple(str(r).strip().upper() for r in raw_auth_res if str(r).strip())
        if raw_auth_res is not None
        else _DEFAULT_PLUGGY_RESOURCES
    )
    conn = NormalizedConnection(
        provider="PLUGGY",
        external_item_id=str(item["id"]),
        institution_name=str(item.get("institution_name") or item.get("connector_name") or "Instituição Pluggy"),
        institution_code=item.get("institution_code"),
        connector_kind=str(item.get("connector_kind") or "OPEN_FINANCE"),
        transport_mode=str(item.get("transport_mode") or "SIMULATED"),
        authorized_resources=auth_resources,
        consent_state=str(item.get("consent_state") if item.get("consent_state") is not None else "ACTIVE"),
        consent_granted_at=item.get("consent_granted_at"),
        consent_expires_at=item.get("consent_expires_at"),
        last_synced_at=item.get("last_updated_at"),
    )

    accounts: list[NormalizedAccount] = []
    balances: list[NormalizedBalance] = []
    acct_types: dict[str, str] = {}
    for raw_acct in payload.get("accounts", []):
        ext_id = str(raw_acct["id"])
        acct_type = _map_pluggy_account_type(str(raw_acct.get("type", "BANK")), raw_acct.get("subtype"))
        currency = str(raw_acct.get("currencyCode") or "BRL").upper()
        acct_types[ext_id] = acct_type
        accounts.append(
            NormalizedAccount(
                external_account_id=ext_id,
                name=str(raw_acct.get("name") or f"Conta {ext_id}"),
                account_type=acct_type,
                currency_code=currency,
                institution_name=conn.institution_name,
                canonical_hint_key=raw_acct.get("canonical_hint_key"),
                masked_number=raw_acct.get("number"),
            )
        )
        balances.extend(
            _extract_account_balances(
                raw_acct,
                ext_id=ext_id,
                acct_type=acct_type,
                currency_code=currency,
                retrieved_at=retrieved_at,
            )
        )

    bills_by_account: dict[str, list[dict[str, Any]]] = {}
    bill_due_by_id: dict[tuple[str, str], date] = {}
    for bill in payload.get("bills", []):
        bills_by_account.setdefault(str(bill["accountId"]), []).append(bill)
        if bill.get("id") and bill.get("dueDate"):
            bill_due_by_id[(str(bill["accountId"]), str(bill["id"]))] = _iso_date(bill["dueDate"])

    txs: list[NormalizedTransaction] = []
    tx_dates_by_acct: dict[str, list[date]] = {}
    missing_provider_id_accts: set[str] = set()
    pending_unverified_accts: set[str] = set()
    future_installment_accts: set[str] = set()

    for raw_tx in payload.get("transactions", []):
        ext_acct_id = str(raw_tx["accountId"])
        acct_type = acct_types.get(ext_acct_id, "CHECKING")
        occ = _iso_date(raw_tx["date"])
        tx_dates_by_acct.setdefault(ext_acct_id, []).append(occ)

        raw_amt = _exact_decimal(raw_tx["amount"])
        raw_type = str(raw_tx.get("type") or "").strip().upper()
        if raw_type == "DEBIT":
            signed_amt = -abs(raw_amt)
            direction = "DEBIT"
        elif raw_type == "CREDIT":
            signed_amt = abs(raw_amt)
            direction = "CREDIT"
        else:
            signed_amt = raw_amt
            direction = "DEBIT" if signed_amt < 0 else "CREDIT"

        provider_id = raw_tx.get("providerId")
        if not provider_id:
            missing_provider_id_accts.add(ext_acct_id)

        cc_meta = raw_tx.get("creditCardMetadata") or {}
        inst_num = cc_meta.get("installmentNumber")
        inst_tot = cc_meta.get("totalInstallments")
        purchase_date = _optional_iso_date(cc_meta.get("purchaseDate") or raw_tx.get("purchaseDate"))
        raw_bill_id = cc_meta.get("billId") or raw_tx.get("billId")
        bill_ext_id = str(raw_bill_id) if raw_bill_id else None
        forecast_month = pluggy_bill_forecast_date(raw_tx) if acct_type == "CREDIT_CARD" else None
        official_due = _optional_iso_date(raw_tx.get("officialDueDate"))
        if official_due is None and bill_ext_id:
            official_due = bill_due_by_id.get((ext_acct_id, bill_ext_id))

        has_bill_ev = bill_ext_id is not None
        has_installment = type(inst_num) is int and type(inst_tot) is int and 1 <= inst_num <= inst_tot and inst_tot > 1
        future_billing = bool(
            has_installment and inst_num > 1 and forecast_month
            and forecast_month > ref_date.strftime("%Y-%m")
        )
        status, raw_st, status_interp = _interpret_external_status(
            raw_status=raw_tx.get("status"),
            account_type=acct_type,
            occurred_on=occ,
            as_of_date=ref_date,
            has_bill_evidence=has_bill_ev,
            has_installment_meta=has_installment,
            future_billing_month=future_billing,
        )
        if status_interp == "PENDING_UNVERIFIED_HISTORY":
            pending_unverified_accts.add(ext_acct_id)
        elif status_interp == "OBSERVED_FUTURE_INSTALLMENT":
            future_installment_accts.add(ext_acct_id)

        raw_ver = raw_tx.get("sourceVersion") if raw_tx.get("sourceVersion") is not None else raw_tx.get("version")
        src_ver = int(raw_ver) if isinstance(raw_ver, int) else None
        src_upd = raw_tx.get("updatedAt") or raw_tx.get("updated_at")

        txs.append(
            NormalizedTransaction(
                external_account_id=ext_acct_id,
                external_record_id=str(raw_tx["id"]),
                provider_id=str(provider_id) if provider_id else None,
                occurred_on=occ,
                posted_on=occ if status == "POSTED" else None,
                amount=signed_amt,
                currency_code=str(raw_tx.get("currencyCode") or "BRL").upper(),
                direction=direction,
                status=status,
                raw_status=raw_st,
                status_interpretation=status_interp,
                raw_description=str(raw_tx.get("description") or raw_tx.get("descriptionRaw") or "").strip()[:240],
                merchant_name=(raw_tx.get("merchant") or {}).get("name")
                if isinstance(raw_tx.get("merchant"), dict)
                else raw_tx.get("merchantName"),
                raw_provider_category_id=str(raw_tx["categoryId"]) if raw_tx.get("categoryId") else None,
                raw_provider_category_name=str(raw_tx["category"]) if raw_tx.get("category") else None,
                installment_number=inst_num,
                total_installments=inst_tot,
                bill_external_id=bill_ext_id,
                purchase_date=purchase_date,
                official_due_date=official_due,
                bill_forecast_date=forecast_month,
                source_updated_at=str(src_upd) if src_upd else None,
                source_version=src_ver,
                raw_payload=dict(raw_tx),
            )
        )

    investments: list[NormalizedInvestmentPosition] = []
    inv_accts: set[str] = set()
    inv_missing_cost_accts: set[str] = set()
    for raw_inv in payload.get("investments", []):
        ext_acct_id = str(raw_inv.get("accountId") or (accounts[0].external_account_id if accounts else "inv-default"))
        inv_accts.add(ext_acct_id)
        avg_raw = raw_inv.get("averagePrice")
        avg_dec = _exact_decimal(avg_raw) if avg_raw is not None else None
        cost_status = "AVAILABLE" if avg_dec is not None else "UNAVAILABLE_IN_SOURCE"
        if avg_dec is None:
            inv_missing_cost_accts.add(ext_acct_id)
        investments.append(
            NormalizedInvestmentPosition(
                external_account_id=ext_acct_id,
                external_record_id=str(raw_inv["id"]) if raw_inv.get("id") else None,
                instrument_code=raw_inv.get("code"),
                instrument_name=str(raw_inv.get("name") or "Ativo observado"),
                asset_class=str(raw_inv.get("type") or "UNKNOWN").upper(),
                quantity=_exact_decimal(raw_inv["quantity"]) if raw_inv.get("quantity") is not None else None,
                unit_value=_exact_decimal(raw_inv["value"]) if raw_inv.get("value") is not None else None,
                balance=_exact_decimal(raw_inv["balance"]) if raw_inv.get("balance") is not None else None,
                amount_original=(
                    _exact_decimal(raw_inv["amountOriginal"])
                    if raw_inv.get("amountOriginal") is not None
                    else None
                ),
                average_price=avg_dec,
                cost_basis_status=cost_status,
                currency_code=str(raw_inv.get("currencyCode") or "BRL").upper(),
                as_of_date=_iso_date(raw_inv.get("date") or ref_date),
                raw_payload=dict(raw_inv),
            )
        )

    balances_by_acct: dict[str, list[NormalizedBalance]] = {}
    for b in balances:
        balances_by_acct.setdefault(b.external_account_id, []).append(b)

    coverages: list[NormalizedCoverage] = []
    explicit_cov_overrides = payload.get("coverage_overrides") or {}
    for acct in accounts:
        ext_id = acct.external_account_id
        # Balances coverage
        acct_bals = balances_by_acct.get(ext_id, [])
        if acct_bals:
            has_val = any(b.amount is not None for b in acct_bals)
            is_stale = any(b.freshness_state == "STALE" for b in acct_bals)
            bal_state = "STALE" if (has_val and is_stale) else ("AVAILABLE" if has_val else "UNAVAILABLE")
            coverages.append(
                NormalizedCoverage(
                    external_account_id=ext_id,
                    resource_kind="BALANCES",
                    coverage_state=bal_state,
                    freshness_state="STALE" if is_stale else "FRESH",
                    record_count=len(acct_bals),
                    reason_code=None if has_val else "BALANCE_UNAVAILABLE_IN_SOURCE",
                    limitations=(
                        ()
                        if has_val
                        else ("Saldo observado não informado pela fonte; mantido ausente (nunca zerado).",)
                    ),
                )
            )

        dates = tx_dates_by_acct.get(ext_id, [])
        lims: list[str] = []
        if ext_id in missing_provider_id_accts:
            lims.append("Identificador bancário providerId ausente; continuidade em reconexão requer revisão.")
        if ext_id in pending_unverified_accts:
            lims.append(
                "Lançamentos históricos marcados como PENDING no cartão não comprovam compras em processamento nem fatura fechada."
            )
        if ext_id in future_installment_accts:
            lims.append(
                "Parcelas futuras observadas na fonte ficam separadas de despesas realizadas e não geram estimativas."
            )
        if dates:
            coverages.append(
                NormalizedCoverage(
                    external_account_id=ext_id,
                    resource_kind="TRANSACTIONS",
                    coverage_state="PARTIAL" if lims else "AVAILABLE",
                    freshness_state="FRESH",
                    period_start=min(dates),
                    period_end=max(dates),
                    record_count=len(dates),
                    reason_code="PENDING_OR_NO_PROVIDER_ID" if lims else None,
                    limitations=tuple(lims),
                )
            )
        elif payload.get("transactions_queried_empty"):
            coverages.append(
                NormalizedCoverage(
                    external_account_id=ext_id,
                    resource_kind="TRANSACTIONS",
                    coverage_state="EMPTY_CONFIRMED",
                    freshness_state="FRESH",
                    record_count=0,
                    reason_code="NO_TRANSACTIONS_IN_WINDOW",
                    limitations=(),
                )
            )
        if acct.account_type == "CREDIT_CARD":
            acct_bills = bills_by_account.get(ext_id, [])
            bill_override = explicit_cov_overrides.get(f"{ext_id}:BILLS")
            if acct_bills:
                bill_state = "AVAILABLE"
                bill_reason = None
                bill_lims: tuple[str, ...] = ()
            elif bill_override:
                bill_state = str(bill_override.get("state", "UNAVAILABLE"))
                bill_reason = bill_override.get("reason_code")
                bill_lims = tuple(bill_override.get("limitations") or ())
            else:
                bill_state = "UNAVAILABLE"
                bill_reason = "BILLS_NOT_RETURNED_BY_PROVIDER"
                bill_lims = (
                    "Faturas fechadas indisponíveis na fonte; parcelas futuras seguem visíveis sem inventar vencimento.",
                )
            coverages.append(
                NormalizedCoverage(
                    external_account_id=ext_id,
                    resource_kind="BILLS",
                    coverage_state=bill_state,
                    freshness_state="FRESH",
                    record_count=len(acct_bills),
                    reason_code=bill_reason,
                    limitations=bill_lims,
                )
            )
        if ext_id in inv_accts:
            inv_lims = []
            if ext_id in inv_missing_cost_accts:
                inv_lims.append(
                    "Preço médio e custo de aquisição indisponíveis na fonte; mantidos como desconhecidos (use MyProfit para custo)."
                )
            if payload.get("investment_events_unknown_subtype"):
                inv_lims.append(
                    "Eventos de provento retornados apenas como INTEREST genérico (subtipo desconhecido)."
                )
            coverages.append(
                NormalizedCoverage(
                    external_account_id=ext_id,
                    resource_kind="INVESTMENTS",
                    coverage_state="PARTIAL" if inv_lims else "AVAILABLE",
                    freshness_state="FRESH",
                    record_count=sum(1 for i in investments if i.external_account_id == ext_id),
                    reason_code="COST_BASIS_UNAVAILABLE" if ext_id in inv_missing_cost_accts else None,
                    limitations=tuple(inv_lims),
                )
            )

    req_res: list[str] = []
    if accounts:
        req_res.append("ACCOUNTS")
    if balances:
        req_res.append("BALANCES")
    if txs:
        req_res.append("TRANSACTIONS")
    if investments:
        req_res.append("INVESTMENTS")

    return NormalizedBatch(
        source_namespace="PLUGGY",
        connection=conn,
        accounts=tuple(accounts),
        transactions=tuple(txs),
        investments=tuple(investments),
        coverages=tuple(coverages),
        retrieved_at=retrieved_at,
        balances=tuple(balances),
        as_of_date=ref_date,
        requested_resources=tuple(req_res),
    )


def normalize_pierre_historical_payload(payload: dict[str, Any]) -> NormalizedBatch:
    """Normalize a synthetic historical Pierre export for future controlled V3 -> V4 migration."""
    retrieved_at = str(payload.get("retrieved_at") or datetime.now(timezone.utc).isoformat())
    ref_date = _iso_date(retrieved_at)
    conn = NormalizedConnection(
        provider="PIERRE_HISTORICAL",
        external_item_id=str(payload.get("snapshot_id") or "pierre-hist-snapshot"),
        institution_name=str(payload.get("institution_name") or "Histórico Pierre V3"),
        connector_kind="HISTORICAL",
        transport_mode="HISTORICAL",
        authorized_resources=("ACCOUNTS", "TRANSACTIONS"),
        consent_state="STATIC_FILE",
        last_synced_at=retrieved_at,
    )
    accounts: list[NormalizedAccount] = []
    acct_types: dict[str, str] = {}
    for raw_acct in payload.get("accounts", []):
        raw_t = str(raw_acct.get("type") or "CHECKING").upper()
        acct_type = "CREDIT_CARD" if "CREDIT" in raw_t or "CARD" in raw_t else "CHECKING"
        ext_id = str(raw_acct["external_id"])
        acct_types[ext_id] = acct_type
        accounts.append(
            NormalizedAccount(
                external_account_id=ext_id,
                name=str(raw_acct["name"]),
                account_type=acct_type,
                currency_code=str(raw_acct.get("currency") or "BRL").upper(),
                institution_name=str(raw_acct.get("bank") or conn.institution_name),
                canonical_hint_key=raw_acct.get("canonical_hint_key"),
            )
        )

    txs: list[NormalizedTransaction] = []
    dates_by_acct: dict[str, list[date]] = {}
    for raw_tx in payload.get("transactions", []):
        ext_acct = str(raw_tx["account_external_id"])
        occ = _iso_date(raw_tx["date"])
        dates_by_acct.setdefault(ext_acct, []).append(occ)
        raw_amt = _exact_decimal(raw_tx["amount"])
        tx_type = str(raw_tx.get("type") or "DEBIT").upper()
        signed_amt = -abs(raw_amt) if tx_type == "DEBIT" else abs(raw_amt)
        direction = "DEBIT" if signed_amt < 0 else "CREDIT"
        inst_num = raw_tx.get("installment_number")
        inst_tot = raw_tx.get("total_installments")
        status, raw_st, interp = _interpret_external_status(
            raw_status=raw_tx.get("status") or "POSTED",
            account_type=acct_types.get(ext_acct, "CHECKING"),
            occurred_on=occ,
            as_of_date=ref_date,
            has_bill_evidence=bool(raw_tx.get("bill_id")),
            has_installment_meta=(inst_num is not None or inst_tot is not None),
        )
        txs.append(
            NormalizedTransaction(
                external_account_id=ext_acct,
                external_record_id=str(raw_tx["external_id"]),
                provider_id=None,
                occurred_on=occ,
                posted_on=occ if status == "POSTED" else None,
                amount=signed_amt,
                currency_code=str(raw_tx.get("currency") or "BRL").upper(),
                direction=direction,
                status=status,
                raw_status=raw_st,
                status_interpretation=interp,
                raw_description=str(raw_tx.get("description") or "").strip()[:240],
                merchant_name=raw_tx.get("merchant_name"),
                raw_provider_category_id=None,
                raw_provider_category_name=raw_tx.get("category"),
                installment_number=inst_num,
                total_installments=inst_tot,
                bill_external_id=raw_tx.get("bill_id"),
                raw_payload=dict(raw_tx),
            )
        )

    coverages = [
        NormalizedCoverage(
            external_account_id=acct.external_account_id,
            resource_kind="TRANSACTIONS",
            coverage_state="PARTIAL",
            freshness_state="STALE",
            period_start=min(dates_by_acct[acct.external_account_id]) if dates_by_acct.get(acct.external_account_id) else None,
            period_end=max(dates_by_acct[acct.external_account_id]) if dates_by_acct.get(acct.external_account_id) else None,
            record_count=len(dates_by_acct.get(acct.external_account_id, [])),
            reason_code="HISTORICAL_MIGRATION_SNAPSHOT",
            limitations=("Recorte histórico estático do Pierre (somente evidência observada para migração).",),
        )
        for acct in accounts
    ]

    return NormalizedBatch(
        source_namespace="PIERRE_HISTORICAL",
        connection=conn,
        accounts=tuple(accounts),
        transactions=tuple(txs),
        investments=(),
        coverages=tuple(coverages),
        retrieved_at=retrieved_at,
        as_of_date=ref_date,
        requested_resources=("ACCOUNTS", "TRANSACTIONS"),
    )


def normalize_smart_import_parse_result(
    parsed: ParseResult,
    *,
    account_name: str,
    account_type: str = "CHECKING",
    institution_name: str | None = None,
    canonical_hint_key: str | None = None,
) -> NormalizedBatch:
    """Adapt a Smart Import OFX/CSV `ParseResult` directly into the neutral V4 envelope."""
    ns = "CSV" if parsed.file_format.value == "CSV_VERSIONED" else "OFX"
    retrieved_at = datetime.now(timezone.utc).isoformat()
    inst = institution_name or parsed.scope.institution_code
    conn = NormalizedConnection(
        provider=ns,
        external_item_id=f"{ns.lower()}:{parsed.scope.institution_code}:{parsed.document_sha256[:12]}",
        institution_name=inst,
        institution_code=parsed.scope.institution_code,
        connector_kind="FILE",
        transport_mode="FILE",
        authorized_resources=("ACCOUNTS", "TRANSACTIONS"),
        consent_state="STATIC_FILE",
        last_synced_at=retrieved_at,
    )
    acct = NormalizedAccount(
        external_account_id=parsed.scope.external_account_id,
        name=account_name,
        account_type=account_type,
        currency_code=parsed.scope.declared_currency,
        institution_name=inst,
        canonical_hint_key=canonical_hint_key,
    )
    txs: list[NormalizedTransaction] = []
    dates: list[date] = []
    for entry in parsed.entries:
        dates.append(entry.effective_date)
        direction = "DEBIT" if entry.amount < 0 else "CREDIT"
        txs.append(
            NormalizedTransaction(
                external_account_id=entry.external_account_id,
                external_record_id=entry.fitid,
                provider_id=None,
                occurred_on=entry.effective_date,
                posted_on=entry.effective_date,
                amount=entry.amount,
                currency_code=entry.currency,
                direction=direction,
                status="POSTED",
                raw_status="POSTED",
                status_interpretation="CONFIRMED_POSTED",
                raw_description=entry.description,
                merchant_name=None,
                raw_provider_category_id=None,
                raw_provider_category_name=None,
                raw_payload={
                    "row_number": entry.row_number,
                    "parser_id": entry.parser_id,
                    "parser_version": entry.parser_version,
                    "document_sha256": entry.document_sha256,
                    "entry_type": entry.entry_type,
                    "fitid": entry.fitid,
                },
            )
        )

    lims = list(parsed.coverage_notes)
    if parsed.invalid_rows:
        lims.append(f"{len(parsed.invalid_rows)} linha(s) inválida(s) rejeitada(s) pelo parser.")
    cov = NormalizedCoverage(
        external_account_id=acct.external_account_id,
        resource_kind="TRANSACTIONS",
        coverage_state="PARTIAL" if lims else "AVAILABLE",
        freshness_state="FRESH",
        period_start=parsed.scope.statement_start_date or (min(dates) if dates else None),
        period_end=parsed.scope.statement_end_date or (max(dates) if dates else None),
        record_count=len(txs),
        reason_code="FILE_PARTIAL_OR_INVALID_ROWS" if lims else None,
        limitations=tuple(lims),
    )
    return NormalizedBatch(
        source_namespace=ns,
        connection=conn,
        accounts=(acct,),
        transactions=tuple(txs),
        investments=(),
        coverages=(cov,),
        retrieved_at=retrieved_at,
        as_of_date=max(dates) if dates else None,
        requested_resources=("ACCOUNTS", "TRANSACTIONS"),
    )
