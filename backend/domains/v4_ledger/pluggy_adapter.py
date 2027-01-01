"""FinAnalytics V4-02A — Simulated Pluggy Adapter & Resumable Paginated Sync Engine.

Security & Governance invariants:
- ZERO real Pluggy API calls or network access (`transport_mode='SIMULATED'` only; `LIVE` fails closed).
- Uses an injectable `PluggyTransportProtocol` so tests can verify pagination, transient faults,
  cursor atomicity, idempotent retry, and concurrent consent revocation deterministically.
- Enforces BOTH app owner authorization AND banking connection consent BEFORE capture AND
  immediately BEFORE writing each page inside SQLite `BEGIN IMMEDIATE`.
- Commits each page of transactions AND its `v4_sync_cursors` advancement in ONE atomic
  transaction; failed pages NEVER advance the cursor and NEVER mark a run `COMPLETED`.
- Preserves observed balances (`Decimal`, currency, balance type, reference timestamp, provenance,
  freshness, explicit NULL absence), purchase_date vs installment occurred_on vs official_due_date,
  and future observed installments (`OBSERVED_FUTURE_INSTALLMENT`) without projections.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import inspect
import json
from typing import Any, Callable, Protocol, Sequence
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.domains.v4_ledger.authorization import (
    V4AuthorizationError,
    V4ConsentError,
    require_v4_owner_authorization,
    revoke_v4_connection_consent,
    validate_connection_consent,
)
from backend.domains.v4_ledger.models import (
    V4AccountExternalLinkModel,
    V4ConnectionModel,
    V4InvestmentProbeModel,
    V4ResourceCoverageModel,
    V4SyncCursorModel,
    V4SyncRunModel,
)
from backend.domains.v4_ledger.normalizers import normalize_pluggy_payload
from backend.domains.v4_ledger.schema import ensure_v4_schema_ready
from backend.domains.v4_ledger.service import (
    require_v4_ledger_mode,
    _acquire_sqlite_write_lock,
    _ingest_batch_in_tx,
    _latest_owner_balances,
)

SIMULATED_NUBANK_ITEM_ID = "sim-pluggy-nubank-item-01"
SIMULATED_AS_OF_DATE = date(2027, 1, 1)


class V4PluggyLiveDisabledError(PermissionError):
    """Raised if any code path attempts to invoke live Pluggy API during V4-02A."""


class PluggyTransientTransportError(RuntimeError):
    """Simulated transient connector error used to verify resumable partial sync."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class PluggyTransactionsPage:
    page: int
    total_pages: int
    transactions: tuple[dict[str, Any], ...]
    next_cursor: str | None


class PluggyTransportProtocol(Protocol):
    transport_mode: str

    def fetch_item(self, external_item_id: str) -> dict[str, Any]: ...

    def fetch_accounts(self, external_item_id: str) -> list[dict[str, Any]]: ...

    def fetch_transactions_page(
        self, external_item_id: str, external_account_id: str, *, page: int
    ) -> PluggyTransactionsPage: ...

    def fetch_bills(self, external_item_id: str, external_account_id: str) -> list[dict[str, Any]]: ...

    def fetch_investments(self, external_item_id: str) -> list[dict[str, Any]]: ...


class SimulatedPluggyNubankTransport:
    """Deterministic, zero-network simulated Pluggy Nubank transport with realistic pagination & nuances."""

    transport_mode = "SIMULATED"

    def __init__(
        self,
        *,
        retrieved_at: str = "2027-01-01T10:35:00Z",
        fail_on_account_page: tuple[str, int] | None = None,
        fail_once: bool = True,
    ) -> None:
        self.retrieved_at = retrieved_at
        self._fail_on_account_page = fail_on_account_page
        self._fail_once = fail_once
        self._failed_once_already = False

    def fetch_item(self, external_item_id: str) -> dict[str, Any]:
        return {
            "id": external_item_id,
            "institution_name": "Nubank (Simulado)",
            "institution_code": "0260",
            "connector_kind": "OPEN_FINANCE",
            "transport_mode": "SIMULATED",
            "consent_state": "ACTIVE",
            "consent_granted_at": "2027-01-01T09:00:00Z",
            "consent_expires_at": "2027-12-31T23:59:59Z",
            "last_updated_at": self.retrieved_at,
            "authorized_resources": ["ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS"],
        }

    def fetch_accounts(self, external_item_id: str) -> list[dict[str, Any]]:
        _ = external_item_id
        return [
            {
                "id": "sim-nu-checking",
                "name": "Conta Nubank",
                "canonical_hint_key": "Conta Nubank",
                "type": "BANK",
                "subtype": "CHECKING_ACCOUNT",
                "currencyCode": "BRL",
                "number": "****1042",
                "balance": "6420.35",
                "bankData": {"availableBalance": "6120.35"},
                "balanceUpdatedAt": "2027-01-01T10:30:00Z",
            },
            {
                "id": "sim-nu-card",
                "name": "Cartão Nubank",
                "canonical_hint_key": "Cartão Nubank",
                "type": "CREDIT",
                "subtype": "CREDIT_CARD",
                "currencyCode": "BRL",
                "number": "****8821",
                "balance": "1842.90",
                "creditData": {
                    "creditLimit": "12000.00",
                    "availableCreditLimit": "10157.10",
                },
                "balanceUpdatedAt": "2027-01-01T10:30:00Z",
            },
            {
                "id": "sim-nu-savings",
                "name": "Caixinha Reserva",
                "canonical_hint_key": "Caixinha Reserva",
                "type": "BANK",
                "subtype": "SAVINGS_ACCOUNT",
                "currencyCode": "BRL",
                "number": "****2099",
                # Explicitly NULL to prove absence of balance is NEVER coerced to 0.00!
                "balance": None,
                "balanceUpdatedAt": "2027-01-01T10:30:00Z",
            },
        ]

    def fetch_transactions_page(
        self, external_item_id: str, external_account_id: str, *, page: int
    ) -> PluggyTransactionsPage:
        _ = external_item_id
        if self._fail_on_account_page == (external_account_id, page):
            if not self._fail_once or not self._failed_once_already:
                self._failed_once_already = True
                raise PluggyTransientTransportError(
                    "PLUGGY_SIMULATED_TRANSIENT_ERROR",
                    f"Falha temporária simulada ao consultar página {page} de {external_account_id}.",
                )

        pages_by_acct: dict[str, list[tuple[dict[str, Any], ...]]] = {
            "sim-nu-checking": [
                (
                    {
                        "id": "sim-tx-chk-001",
                        "accountId": "sim-nu-checking",
                        "providerId": None,
                        "date": "2026-12-05",
                        "updatedAt": "2026-12-05T14:00:00Z",
                        "amount": "8500.00",
                        "currencyCode": "BRL",
                        "type": "CREDIT",
                        "status": "POSTED",
                        "description": "SALARIO EMPRESA EXEMPLO",
                        "categoryId": "01010000",
                        "category": "Income",
                    },
                    {
                        "id": "sim-tx-chk-002",
                        "accountId": "sim-nu-checking",
                        "providerId": None,
                        "date": "2026-12-18",
                        "updatedAt": "2026-12-18T19:20:00Z",
                        "amount": "-248.60",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "POSTED",
                        "description": "MERCADO VERDE CENTRAL",
                        "merchant": {"name": "Mercado Verde Central"},
                        "categoryId": "05010000",
                        "category": "Supermarkets",
                    },
                    {
                        "id": "sim-tx-chk-003",
                        "accountId": "sim-nu-checking",
                        "providerId": None,
                        "date": "2026-12-22",
                        "updatedAt": "2026-12-22T15:10:00Z",
                        "amount": "-89.90",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "POSTED",
                        "description": "ATELIE SERVICOS LOCAIS",
                        "merchant": {"name": "Atelie Servicos Locais"},
                        "categoryId": "99000000",
                        "category": "Other",
                    },
                    {
                        "id": "sim-tx-chk-004",
                        "accountId": "sim-nu-checking",
                        "providerId": None,
                        "date": "2026-12-15",
                        "updatedAt": "2026-12-15T11:00:00Z",
                        "amount": "-1350.00",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "POSTED",
                        "description": "Pagamento fatura cartao Nubank",
                        "categoryId": "03000000",
                        "category": "Transfers",
                    },
                    {
                        "id": "sim-tx-chk-005",
                        "accountId": "sim-nu-checking",
                        "providerId": None,
                        "date": "2026-12-27",
                        "updatedAt": "2026-12-27T09:45:00Z",
                        "amount": "74.50",
                        "currencyCode": "BRL",
                        "type": "CREDIT",
                        "status": "POSTED",
                        "description": "Estorno Mercado Verde Central",
                        "merchant": {"name": "Mercado Verde Central"},
                        "categoryId": "05010000",
                        "category": "Supermarkets",
                    },
                )
            ],
            "sim-nu-card": [
                # Page 1: historical PENDING + card payment + recent PENDING
                (
                    {
                        "id": "sim-tx-crd-001",
                        "accountId": "sim-nu-card",
                        "providerId": None,
                        "date": "2026-11-22",
                        "updatedAt": "2026-11-22T20:00:00Z",
                        "amount": "-159.90",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "PENDING",
                        "description": "FARMACIA VIDA PLENA",
                        "merchant": {"name": "Farmacia Vida Plena"},
                        "categoryId": "07010000",
                        "category": "Pharmacy",
                        "billId": None,
                        "creditCardMetadata": {
                            "purchaseDate": "2026-11-22",
                            "installmentNumber": 1,
                            "totalInstallments": 4,
                        },
                    },
                    {
                        "id": "sim-tx-crd-002",
                        "accountId": "sim-nu-card",
                        "providerId": None,
                        "date": "2026-12-15",
                        "updatedAt": "2026-12-15T11:05:00Z",
                        "amount": "1350.00",
                        "currencyCode": "BRL",
                        "type": "CREDIT",
                        "status": "POSTED",
                        "description": "Pagamento recebido fatura",
                        "categoryId": "03000000",
                        "category": "Transfers",
                    },
                    {
                        "id": "sim-tx-crd-003",
                        "accountId": "sim-nu-card",
                        "providerId": None,
                        "date": "2026-12-30",
                        "updatedAt": "2026-12-30T18:30:00Z",
                        "amount": "-54.00",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "PENDING",
                        "description": "CAFE DA PRACA",
                        "merchant": {"name": "Cafe da Praca"},
                        "categoryId": "05030000",
                        "category": "Eating out",
                        "billId": None,
                        "creditCardMetadata": {"purchaseDate": "2026-12-30"},
                    },
                ),
                # Page 2: observed future installments (occurred_on > 2027-01-01, no billId, purchaseDate preserved!)
                (
                    {
                        "id": "sim-tx-crd-fut-001",
                        "accountId": "sim-nu-card",
                        "providerId": None,
                        "date": "2027-02-15",
                        "updatedAt": "2027-01-01T10:30:00Z",
                        "amount": "-189.90",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "PENDING",
                        "description": "ELETRO CASA ONLINE 2/6",
                        "merchant": {"name": "Eletro Casa Online"},
                        "categoryId": "04010000",
                        "category": "Online shopping",
                        "billId": None,
                        "creditCardMetadata": {
                            "purchaseDate": "2026-12-10",
                            "installmentNumber": 2,
                            "totalInstallments": 6,
                        },
                    },
                    {
                        "id": "sim-tx-crd-fut-002",
                        "accountId": "sim-nu-card",
                        "providerId": None,
                        "date": "2027-03-15",
                        "updatedAt": "2027-01-01T10:30:00Z",
                        "amount": "-189.90",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "PENDING",
                        "description": "ELETRO CASA ONLINE 3/6",
                        "merchant": {"name": "Eletro Casa Online"},
                        "categoryId": "04010000",
                        "category": "Online shopping",
                        "billId": None,
                        "creditCardMetadata": {
                            "purchaseDate": "2026-12-10",
                            "installmentNumber": 3,
                            "totalInstallments": 6,
                        },
                    },
                    {
                        "id": "sim-tx-crd-fut-003",
                        "accountId": "sim-nu-card",
                        "providerId": None,
                        "date": "2027-02-10",
                        "updatedAt": "2027-01-01T10:30:00Z",
                        "amount": "-120.00",
                        "currencyCode": "BRL",
                        "type": "DEBIT",
                        "status": "PENDING",
                        "description": "PLANO CLOUD ANUAL 2/3",
                        "merchant": {"name": "Plano Cloud Anual"},
                        "categoryId": "09010000",
                        "category": "Digital services",
                        "billId": None,
                        "creditCardMetadata": {
                            "purchaseDate": "2026-12-18",
                            "installmentNumber": 2,
                            "totalInstallments": 3,
                        },
                    },
                ),
            ],
            "sim-nu-savings": [()],  # Explicitly queried empty -> EMPTY_CONFIRMED!
        }

        pages = pages_by_acct.get(external_account_id, [()])
        if page < 1 or page > len(pages):
            return PluggyTransactionsPage(page=page, total_pages=len(pages), transactions=(), next_cursor=None)
        has_next = page < len(pages)
        return PluggyTransactionsPage(
            page=page,
            total_pages=len(pages),
            transactions=pages[page - 1],
            next_cursor=f"page:{page + 1}" if has_next else None,
        )

    def fetch_bills(self, external_item_id: str, external_account_id: str) -> list[dict[str, Any]]:
        _ = (external_item_id, external_account_id)
        # Nubank Open Finance pilot returns no closed bills
        return []

    def fetch_investments(self, external_item_id: str) -> list[dict[str, Any]]:
        _ = external_item_id
        return [
            {
                "id": "sim-nu-inv-001",
                "accountId": "sim-nu-checking",
                "code": "RDB-NU-SIM",
                "name": "RDB Resgate Planejado (Simulado)",
                "type": "FIXED_INCOME",
                "quantity": "1",
                "value": "4320.80",
                "balance": "4320.80",
                "amountOriginal": "4100.00",
                "averagePrice": None,
                "currencyCode": "BRL",
                "date": "2027-01-01",
            }
        ]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


_SYNC_REQUIRED_RESOURCES = {"ACCOUNTS", "BALANCES", "TRANSACTIONS"}
_SYNC_OPTIONAL_RESOURCES = {"BILLS", "INVESTMENTS"}
_DEFAULT_LIVE_RESOURCES = ("ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS")


def _read_scope(value: Any) -> set[str]:
    if not isinstance(value, (list, tuple)) or any(not isinstance(entry, str) for entry in value):
        raise V4ConsentError("V4_CONSENT_SCOPE_INVALID", status_code=403)
    return set(value)


def _verify_transport_item(item: dict[str, Any], item_id: str, expected_mode: str = "SIMULATED") -> None:
    if item.get("id") != item_id or item.get("transport_mode", expected_mode) != expected_mode:
        raise V4ConsentError("V4_CONSENT_ITEM_MISMATCH", status_code=403)


def _build_default_live_transport(
    *,
    external_item_id: str,
    authorized_resources: Sequence[str],
    as_of_date: date | None = None,
    credential_store: Any | None = None,
) -> Any:
    from backend.domains.v4_ledger.pluggy_http_transport import (
        PluggyHttpReadTransport,
        PluggyTransportPolicy,
        is_pluggy_live_read_enabled,
    )

    if not is_pluggy_live_read_enabled():
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
    if credential_store is None:
        raise V4ConsentError("PLUGGY_OWNER_VAULT_REQUIRED", status_code=403)
    return PluggyHttpReadTransport(
        credential_store=credential_store,
        authorized_item_id=external_item_id,
        policy=PluggyTransportPolicy(authorized_resources=tuple(sorted(set(authorized_resources)))),
        as_of_date=as_of_date,
    )


def register_pluggy_connection(
    db: Session,
    *,
    owner_id: str,
    external_item_id: str,
    transport_mode: str = "SIMULATED",
    transport: PluggyTransportProtocol | None = None,
    authorized_resources: Sequence[str] | None = None,
    credential_store: Any | None = None,
) -> dict[str, Any]:
    """Unified registration for SIMULATED and LIVE_READ Pluggy connections (strictly separate capabilities)."""
    ensure_v4_schema_ready(db)
    if transport_mode == "LIVE_READ":
        from backend.domains.v4_ledger.pluggy_http_transport import is_pluggy_live_read_enabled

        if not is_pluggy_live_read_enabled():
            raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
        req_cap = "sync_live_read"
        scope_req = tuple(authorized_resources) if authorized_resources is not None else _DEFAULT_LIVE_RESOURCES
        tx_transport = transport or _build_default_live_transport(
            external_item_id=external_item_id,
            authorized_resources=scope_req,
            credential_store=credential_store,
        )
    elif transport_mode == "SIMULATED":
        req_cap = "sync_simulated"
        tx_transport = transport or SimulatedPluggyNubankTransport()
    else:
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")

    require_v4_owner_authorization(db, owner_id=owner_id, capability=req_cap)
    require_v4_ledger_mode(db, owner_id=owner_id, live=transport_mode == "LIVE_READ")
    if getattr(tx_transport, "transport_mode", "") != transport_mode:
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")

    registered = db.scalar(
        select(V4ConnectionModel).where(
            V4ConnectionModel.owner_id == owner_id,
            V4ConnectionModel.provider == "PLUGGY",
            V4ConnectionModel.external_item_id == external_item_id,
        )
    )
    if registered is not None:
        if registered.transport_mode != transport_mode:
            raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
        validate_connection_consent(
            owner_id=owner_id, provider="PLUGGY", external_item_id=external_item_id,
            connector_kind=registered.connector_kind, consent_state=registered.consent_state,
            consent_expires_at=registered.consent_expires_at,
            authorized_resources=_read_scope(json.loads(registered.authorized_resources_json or "[]")),
            requested_resources=["ACCOUNTS"], existing_connection=registered,
        )
    item = tx_transport.fetch_item(external_item_id)
    _verify_transport_item(item, external_item_id, expected_mode=transport_mode)
    if registered is not None and item.get("consent_state") == "REVOKED":
        revoke_owner_connection(db, owner_id=owner_id, connection_id=registered.id)
    # In LIVE_READ mode, also verify accounts (and MeuPluggy proxy COMPE 260) BEFORE registering!
    if transport_mode == "LIVE_READ" and item.get("consent_state") == "ACTIVE":
        tx_transport.fetch_accounts(external_item_id)
    auth_resources = sorted(_read_scope(item.get("authorized_resources")))
    if authorized_resources is not None:
        auth_resources = sorted(set(auth_resources) & {str(r).strip().upper() for r in authorized_resources})
    now = _now_iso()
    _acquire_sqlite_write_lock(db)
    try:
        conn = db.execute(
            select(V4ConnectionModel).where(
                V4ConnectionModel.owner_id == owner_id,
                V4ConnectionModel.provider == "PLUGGY",
                V4ConnectionModel.external_item_id == external_item_id,
            )
        ).scalar_one_or_none()

        require_v4_owner_authorization(db, owner_id=owner_id, capability=req_cap)
        require_v4_ledger_mode(db, owner_id=owner_id, live=transport_mode == "LIVE_READ")
        validate_connection_consent(
            owner_id=owner_id,
            provider="PLUGGY",
            external_item_id=external_item_id,
            connector_kind=str(item.get("connector_kind") or "OPEN_FINANCE"),
            consent_state=item.get("consent_state"),
            consent_expires_at=item.get("consent_expires_at"),
            authorized_resources=auth_resources,
            requested_resources=["ACCOUNTS"],
            existing_connection=conn,
        )
        created = conn is None
        if created:
            conn = V4ConnectionModel(
                id=str(uuid.uuid4()),
                owner_id=owner_id,
                provider="PLUGGY",
                external_item_id=external_item_id,
                institution_name=str(
                    item.get("institution_name")
                    or ("Nubank" if transport_mode == "LIVE_READ" else "Nubank (Simulado)")
                ),
                institution_code=item.get("institution_code"),
                connector_kind=str(item.get("connector_kind") or "OPEN_FINANCE"),
                transport_mode=transport_mode,
                authorized_resources_json=json.dumps(auth_resources),
                consent_state="ACTIVE",
                consent_granted_at=item.get("consent_granted_at") or now,
                consent_expires_at=item.get("consent_expires_at"),
                consent_revoked_at=None,
                last_synced_at=None,
                created_at=now,
                updated_at=now,
            )
            db.add(conn)
            db.flush()
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "contract": "FINANALYTICS_V4_CONNECTION.v1",
        "created": created,
        "connection": {
            "id": conn.id,
            "provider": conn.provider,
            "external_item_id": conn.external_item_id,
            "institution_name": conn.institution_name,
            "connector_kind": conn.connector_kind,
            "transport_mode": conn.transport_mode,
            "consent_state": conn.consent_state,
            "authorized_resources": json.loads(conn.authorized_resources_json or "[]"),
            "last_synced_at": conn.last_synced_at,
        },
    }


def register_simulated_nubank_connection(
    db: Session,
    *,
    owner_id: str,
    transport: PluggyTransportProtocol | None = None,
    external_item_id: str = SIMULATED_NUBANK_ITEM_ID,
) -> dict[str, Any]:
    """Register (or return active) simulated Pluggy Nubank connection without ever reactivating revoked ones."""
    return register_pluggy_connection(
        db,
        owner_id=owner_id,
        external_item_id=external_item_id,
        transport_mode="SIMULATED",
        transport=transport,
    )


def register_live_pluggy_connection(
    db: Session,
    *,
    owner_id: str,
    external_item_id: str,
    transport: PluggyTransportProtocol | None = None,
    authorized_resources: Sequence[str] | None = None,
    credential_store: Any | None = None,
) -> dict[str, Any]:
    """Register a LIVE_READ Pluggy connection (requires PLUGGY_LIVE_READ_ENABLED=true & sync_live_read)."""
    return register_pluggy_connection(
        db,
        owner_id=owner_id,
        external_item_id=external_item_id,
        transport_mode="LIVE_READ",
        transport=transport,
        authorized_resources=authorized_resources,
        credential_store=credential_store,
    )


def _upsert_cursor_in_tx(
    db: Session,
    *,
    owner_id: str,
    connection_id: str,
    resource_kind: str,
    external_account_id: str,
    cursor_token: str | None,
    window_from_date: str | None,
    last_page_completed: int,
    sync_run_id: str,
    now: str,
) -> V4SyncCursorModel:
    row = db.execute(
        select(V4SyncCursorModel).where(
            V4SyncCursorModel.owner_id == owner_id,
            V4SyncCursorModel.connection_id == connection_id,
            V4SyncCursorModel.resource_kind == resource_kind,
            V4SyncCursorModel.external_account_id == external_account_id,
        )
    ).scalar_one_or_none()
    if row is None:
        row = V4SyncCursorModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            connection_id=connection_id,
            resource_kind=resource_kind,
            external_account_id=external_account_id,
            cursor_token=cursor_token,
            window_from_date=window_from_date,
            last_page_completed=last_page_completed,
            sync_run_id=sync_run_id,
            updated_at=now,
        )
        db.add(row)
    else:
        row.cursor_token = cursor_token
        row.window_from_date = window_from_date
        row.last_page_completed = last_page_completed
        row.sync_run_id = sync_run_id
        row.updated_at = now
    db.flush()
    return row


def _save_probe_snapshot(
    db: Session,
    *,
    owner_id: str,
    connection_id: str,
    transport_mode: str,
    probe: dict[str, Any],
    verify_consent: Callable[[], Any],
) -> V4InvestmentProbeModel:
    now = _now_iso()
    row = V4InvestmentProbeModel(
        id=str(uuid.uuid4()),
        owner_id=owner_id,
        connection_id=connection_id,
        transport_mode=transport_mode,
        coverage_verdict=str(probe.get("coverage_verdict") or "COVERAGE_UNKNOWN"),
        resources_endpoint_state=str((probe.get("resources_diagnostics") or {}).get("endpoint_state") or "UNKNOWN"),
        summary_json=json.dumps(probe, sort_keys=True, ensure_ascii=False),
        http_calls_used=int(probe.get("http_calls_used") or 0),
        probed_at=now,
    )
    _acquire_sqlite_write_lock(db)
    try:
        verify_consent()
        db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return row


def sync_pluggy_connection(
    db: Session,
    *,
    owner_id: str,
    connection_id: str,
    transport: PluggyTransportProtocol | None = None,
    as_of_date: date | None = None,
    include_investment_probe: bool = False,
    credential_store: Any | None = None,
    on_before_page_persist: Callable[[str, int], None] | None = None,
) -> dict[str, Any]:
    """Unified consent-gated, paginated, atomically-cursored Pluggy sync for SIMULATED and LIVE_READ."""
    ensure_v4_schema_ready(db)
    initial_conn = db.scalar(
        select(V4ConnectionModel)
        .where(V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == owner_id)
        .execution_options(populate_existing=True)
    )
    if initial_conn is None:
        # Still check at least read/sync authorization before returning 404 to prevent unauthorized enumeration
        require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
        raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)

    mode = initial_conn.transport_mode
    if mode == "LIVE_READ":
        from backend.domains.v4_ledger.pluggy_http_transport import is_pluggy_live_read_enabled

        if not is_pluggy_live_read_enabled():
            raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
        req_cap = "sync_live_read"
        effective_as_of = as_of_date or datetime.now(timezone.utc).date()
        local_init_scope = sorted(_read_scope(json.loads(initial_conn.authorized_resources_json or "[]")))
        tx_transport = transport or _build_default_live_transport(
            external_item_id=initial_conn.external_item_id,
            authorized_resources=local_init_scope,
            as_of_date=effective_as_of,
            credential_store=credential_store,
        )
    elif mode == "SIMULATED":
        req_cap = "sync_simulated"
        effective_as_of = as_of_date or SIMULATED_AS_OF_DATE
        tx_transport = transport or SimulatedPluggyNubankTransport()
    else:
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")

    require_v4_owner_authorization(db, owner_id=owner_id, capability=req_cap)
    if getattr(tx_transport, "transport_mode", "") != mode:
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")

    item_id = initial_conn.external_item_id

    active_run_id: str | None = None

    def connection() -> V4ConnectionModel:
        ensure_v4_schema_ready(db)
        require_v4_owner_authorization(db, owner_id=owner_id, capability=req_cap)
        conn = db.scalar(
            select(V4ConnectionModel)
            .where(V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == owner_id)
            .execution_options(populate_existing=True)
        )
        if conn is None:
            raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)
        if conn.provider != "PLUGGY" or conn.transport_mode != mode:
            raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
        if conn.external_item_id != item_id:
            raise V4ConsentError("V4_CONSENT_ITEM_MISMATCH", status_code=403)
        if active_run_id is not None and not db.scalar(select(V4SyncRunModel.id).where(
            V4SyncRunModel.id == active_run_id, V4SyncRunModel.status == "RUNNING",
        )):
            raise V4ConsentError("V4_SYNC_RUN_SUPERSEDED", status_code=409)
        return conn

    def require_scope(resources: set[str], item: dict[str, Any] | None = None) -> set[str]:
        conn = connection()
        local_scope = _read_scope(json.loads(conn.authorized_resources_json or "[]"))
        provider_scope = local_scope if item is None else _read_scope(item.get("authorized_resources"))
        validate_connection_consent(
            owner_id=owner_id,
            provider="PLUGGY",
            external_item_id=conn.external_item_id,
            connector_kind=conn.connector_kind,
            consent_state=conn.consent_state if item is None else item.get("consent_state"),
            consent_expires_at=conn.consent_expires_at if item is None else item.get("consent_expires_at"),
            authorized_resources=provider_scope,
            requested_resources=resources,
            existing_connection=conn,
        )
        return local_scope & provider_scope

    def verify_live_request() -> None:
        require_scope(_SYNC_REQUIRED_RESOURCES)

    if mode == "LIVE_READ" and hasattr(tx_transport, "before_request"):
        tx_transport.before_request = verify_live_request

    require_scope(_SYNC_REQUIRED_RESOURCES)
    require_v4_ledger_mode(db, owner_id=owner_id, live=mode == "LIVE_READ")
    run_id = str(uuid.uuid4())
    _acquire_sqlite_write_lock(db)
    try:
        local_scope = require_scope(_SYNC_REQUIRED_RESOURCES)
        previous = db.scalar(
            select(V4SyncRunModel).where(
                V4SyncRunModel.owner_id == owner_id, V4SyncRunModel.connection_id == connection_id,
            ).order_by(V4SyncRunModel.started_at.desc(), V4SyncRunModel.id.desc()).limit(1)
        )
        if previous is not None and previous.status == "RUNNING":
            started = datetime.fromisoformat(previous.started_at)
            if datetime.now(timezone.utc) - started <= timedelta(seconds=120):
                raise V4ConsentError("V4_SYNC_ALREADY_RUNNING", status_code=409)
            previous.status = "PARTIAL"
            previous.completed_at = _now_iso()
            previous.error_code = "V4_SYNC_STALE_RUN"
        run = V4SyncRunModel(
            id=run_id,
            owner_id=owner_id,
            connection_id=connection_id,
            provider="PLUGGY",
            transport_mode=mode,
            status="RUNNING",
            requested_resources_json=json.dumps(sorted(local_scope & _SYNC_REQUIRED_RESOURCES)),
            pages_completed=0,
            records_ingested=0,
            records_updated=0,
            records_replayed=0,
            started_at=_now_iso(),
        )
        db.add(run)
        db.flush()
        if previous is not None and previous.status in {"PARTIAL", "FAILED"}:
            db.execute(update(V4SyncCursorModel).where(
                V4SyncCursorModel.owner_id == owner_id,
                V4SyncCursorModel.connection_id == connection_id,
                V4SyncCursorModel.sync_run_id == previous.id,
            ).values(sync_run_id=run_id))
        db.commit()
    except Exception:
        db.rollback()
        raise

    active_run_id = run_id
    pages_completed = total_tx_inserted = total_tx_updated = total_tx_replayed = 0
    base_res = {"balances_inserted": 0, "investments_inserted": 0}
    failure_code = failure_msg = None
    final_status = "FAILED"
    failed_account = None
    probe_result: dict[str, Any] | None = None

    try:
        if hasattr(tx_transport, "reset_budget"):
            tx_transport.reset_budget()
        require_scope(_SYNC_REQUIRED_RESOURCES)
        item = tx_transport.fetch_item(item_id)
        _verify_transport_item(item, item_id, expected_mode=mode)
        if item.get("consent_state") == "REVOKED":
            revoke_owner_connection(db, owner_id=owner_id, connection_id=connection_id)
        scope = require_scope(_SYNC_REQUIRED_RESOURCES, item)
        resources = _SYNC_REQUIRED_RESOURCES | (scope & _SYNC_OPTIONAL_RESOURCES)
        provider_item = item
        if mode == "LIVE_READ":
            resources = resources - {"INVESTMENTS"}
        item = {**item, "authorized_resources": sorted(resources)}
        retrieved_at = str(item.get("last_updated_at") or _now_iso())

        accounts = tx_transport.fetch_accounts(item_id)
        account_ids = {a.get("id") for a in accounts}
        if None in account_ids or len(account_ids) != len(accounts) or any(
            a.get("itemId", item_id) != item_id for a in accounts
        ):
            raise V4ConsentError("V4_CONSENT_ACCOUNT_MISMATCH", status_code=403)

        # In LIVE_READ mode, Pluggy V2 investments are scoped by itemId (may omit accountId), so
        # banking ingestion NEVER fails on investment structure; investments are audited via the
        # dedicated read-only probe instead (and full wealth reconciliation lives in V4-04).
        investments = []
        if mode == "SIMULATED" and "INVESTMENTS" in resources:
            require_scope({"INVESTMENTS"}, item)
            investments = tx_transport.fetch_investments(item_id)
            if any(i.get("itemId", item_id) != item_id or i.get("accountId") not in account_ids
                   for i in investments):
                raise V4ConsentError("V4_CONSENT_INVESTMENT_MISMATCH", status_code=403)

        bills_by_account: dict[str, list[dict[str, Any]]] = {}
        unqueried_bills = {}
        for account in accounts:
            if str(account.get("type", "")).upper() != "CREDIT":
                continue
            account_id = account["id"]
            if "BILLS" not in resources:
                unqueried_bills[f"{account_id}:BILLS"] = {
                    "state": "NOT_QUERIED", "reason_code": "RESOURCE_OUTSIDE_CONSENT",
                }
                continue
            require_scope({"BILLS"}, item)
            try:
                bills = tx_transport.fetch_bills(item_id, account_id)
            except PluggyTransientTransportError as bill_err:
                if mode == "LIVE_READ" and bill_err.code in {"PLUGGY_BILLS_HTTP_403", "PLUGGY_BILLS_HTTP_404"}:
                    bills_by_account[account_id] = []
                    continue
                raise
            if any(b.get("accountId") != account_id or b.get("itemId", item_id) != item_id for b in bills):
                raise V4ConsentError("V4_CONSENT_BILL_MISMATCH", status_code=403)
            bills_by_account[account_id] = bills

        base_batch = normalize_pluggy_payload(
            {
                "retrieved_at": retrieved_at,
                "item": item,
                "accounts": accounts,
                "bills": [bill for group in bills_by_account.values() for bill in group],
                "investments": investments,
                "coverage_overrides": unqueried_bills,
            },
            as_of_date=effective_as_of,
        )
        _acquire_sqlite_write_lock(db)
        require_scope(resources, item)
        base_res = _ingest_batch_in_tx(
            db, owner_id=owner_id, batch=base_batch, required_capability=req_cap
        )
        run = db.get(V4SyncRunModel, run_id)
        run.requested_resources_json = json.dumps(sorted(resources))
        run.records_ingested += base_res["balances_inserted"] + base_res["investments_inserted"]
        run.records_replayed += base_res["balances_replayed_idempotently"] + base_res["investments_replayed_idempotently"]
        db.commit()

        cursors = {
            cur.external_account_id: cur for cur in db.scalars(select(V4SyncCursorModel).where(
                V4SyncCursorModel.owner_id == owner_id,
                V4SyncCursorModel.connection_id == connection_id,
                V4SyncCursorModel.resource_kind == "TRANSACTIONS",
                V4SyncCursorModel.sync_run_id == run_id,
            ))
        }
        tx_sig = inspect.signature(tx_transport.fetch_transactions_page)
        accepts_cursor = "cursor_token" in tx_sig.parameters
        accepts_window = "window_from_date" in tx_sig.parameters
        policy_window_days = getattr(getattr(tx_transport, "policy", None), "tx_window_days", 90)
        default_window_from = (effective_as_of - timedelta(days=policy_window_days)).isoformat()

        for account in accounts:
            account_id = account["id"]
            cursor = cursors.get(account_id)
            if cursor is not None and cursor.cursor_token is None:
                continue
            page_num = cursor.last_page_completed + 1 if cursor is not None else 1
            active_cursor_token = cursor.cursor_token if cursor is not None else None
            frozen_window_from = (cursor.window_from_date if cursor is not None else None) or default_window_from
            while True:
                failed_account = account_id
                require_scope({"ACCOUNTS", "TRANSACTIONS"}, item)
                if accepts_cursor and accepts_window:
                    page = tx_transport.fetch_transactions_page(
                        item_id,
                        account_id,
                        page=page_num,
                        cursor_token=active_cursor_token,
                        window_from_date=frozen_window_from,
                    )
                elif accepts_cursor:
                    page = tx_transport.fetch_transactions_page(
                        item_id, account_id, page=page_num, cursor_token=active_cursor_token
                    )
                else:
                    page = tx_transport.fetch_transactions_page(item_id, account_id, page=page_num)
                if page.page != page_num or (page.next_cursor and page_num >= page.total_pages):
                    raise PluggyTransientTransportError("V4_SYNC_INVALID_PAGE", "Página fora da sequência.")
                if any(tx.get("accountId") != account_id or tx.get("itemId", item_id) != item_id
                       for tx in page.transactions):
                    raise V4ConsentError("V4_CONSENT_TRANSACTION_MISMATCH", status_code=403)
                if on_before_page_persist is not None:
                    on_before_page_persist(account_id, page_num)
                batch = normalize_pluggy_payload(
                    {
                        "retrieved_at": retrieved_at,
                        "item": item,
                        "accounts": [account],
                        "bills": bills_by_account.get(account_id, []),
                        "transactions": list(page.transactions),
                        "transactions_queried_empty": page_num == 1 and not page.transactions and page.next_cursor is None,
                        "coverage_overrides": unqueried_bills,
                    },
                    as_of_date=effective_as_of,
                )
                _acquire_sqlite_write_lock(db)
                require_scope(resources, item)
                result = _ingest_batch_in_tx(
                    db, owner_id=owner_id, batch=batch, required_capability=req_cap
                )
                _upsert_cursor_in_tx(
                    db, owner_id=owner_id, connection_id=connection_id, resource_kind="TRANSACTIONS",
                    external_account_id=account_id, cursor_token=page.next_cursor,
                    window_from_date=frozen_window_from,
                    last_page_completed=page_num, sync_run_id=run_id, now=_now_iso(),
                )
                run = db.get(V4SyncRunModel, run_id)
                run.pages_completed += 1
                run.records_ingested += result["transactions_inserted"]
                run.records_updated += result["transactions_updated"]
                run.records_replayed += result["transactions_replayed_idempotently"]
                db.commit()
                pages_completed += 1
                total_tx_inserted += result["transactions_inserted"]
                total_tx_updated += result["transactions_updated"]
                total_tx_replayed += result["transactions_replayed_idempotently"]
                if page.next_cursor is None:
                    break
                active_cursor_token = page.next_cursor
                page_num += 1
        final_status = "COMPLETED"

        # Optional non-blocking read-only investment coverage probe (shares the SAME budget & token!)
        if include_investment_probe and mode == "LIVE_READ" and "INVESTMENTS" in scope:
            from backend.domains.v4_ledger.pluggy_http_transport import (
                PluggyHttpReadTransport,
                run_investment_coverage_probe,
            )

            if isinstance(tx_transport, PluggyHttpReadTransport):
                def verify_probe() -> None:
                    require_scope({"INVESTMENTS"}, provider_item)

                tx_transport.before_request = verify_probe
                try:
                    verify_probe()
                    probe_result = run_investment_coverage_probe(tx_transport, external_item_id=item_id)
                    _save_probe_snapshot(
                        db, owner_id=owner_id, connection_id=connection_id,
                        transport_mode=mode, probe=probe_result, verify_consent=verify_probe,
                    )
                except (PluggyTransientTransportError, V4ConsentError) as err:
                    if err.code == "PLUGGY_INVESTMENT_CONSENT_REVOKED":
                        revoke_owner_connection(db, owner_id=owner_id, connection_id=connection_id)
                    # Product-specific coverage gaps do not undo banking writes.
                    probe_result = None
                finally:
                    tx_transport.before_request = None
    except PluggyTransientTransportError as err:
        db.rollback()
        failure_code, failure_msg = err.code, "Falha temporária no transporte Pluggy."
        final_status = "PARTIAL" if pages_completed else "FAILED"
    except V4AuthorizationError as err:
        db.rollback()
        failure_code = err.code
        final_status = "INTERRUPTED" if pages_completed else "FAILED"
        raise
    except Exception:
        db.rollback()
        failure_code = "V4_SYNC_FAILED"
        final_status = "PARTIAL" if pages_completed else "FAILED"
        raise
    finally:
        _acquire_sqlite_write_lock(db)
        try:
            now = _now_iso()
            run = db.get(V4SyncRunModel, run_id, populate_existing=True)
            if run.status != "RUNNING":
                raise V4ConsentError("V4_SYNC_RUN_SUPERSEDED", status_code=409)
            active_run_id = None
            run.status = final_status
            run.completed_at = now
            run.error_code = failure_code
            run.error_message = failure_msg
            if final_status == "COMPLETED":
                try:
                    require_scope(resources, item)
                except V4AuthorizationError as err:
                    run.status = "INTERRUPTED"
                    run.error_code = err.code
                    db.commit()
                    raise
                connection().last_synced_at = now
            elif failed_account is not None and failure_msg is not None:
                account_link = db.scalar(select(V4AccountExternalLinkModel).where(
                    V4AccountExternalLinkModel.owner_id == owner_id,
                    V4AccountExternalLinkModel.connection_id == connection_id,
                    V4AccountExternalLinkModel.external_account_id == failed_account,
                    V4AccountExternalLinkModel.link_state == "ACTIVE",
                ))
                if account_link is not None:
                    cov = db.scalar(select(V4ResourceCoverageModel).where(
                        V4ResourceCoverageModel.owner_id == owner_id,
                        V4ResourceCoverageModel.connection_id == connection_id,
                        V4ResourceCoverageModel.account_id == account_link.account_id,
                        V4ResourceCoverageModel.resource_kind == "TRANSACTIONS",
                    ))
                    if cov is not None and cov.coverage_state != "CONSENT_REVOKED":
                        cov.coverage_state = "PARTIAL"
                        cov.reason_code = failure_code
                        cov.evaluated_at = now
            db.commit()
        except Exception:
            db.rollback()
            raise

    cursors_out = [
        {"external_account_id": row.external_account_id, "resource_kind": row.resource_kind,
         "cursor_token": row.cursor_token, "window_from_date": row.window_from_date,
         "last_page_completed": row.last_page_completed}
        for row in db.scalars(select(V4SyncCursorModel).where(
            V4SyncCursorModel.owner_id == owner_id,
            V4SyncCursorModel.connection_id == connection_id,
            V4SyncCursorModel.sync_run_id == run_id,
        ))
    ]
    return {
        "contract": "FINANALYTICS_V4_SYNC_RUN.v1",
        "sync_run_id": run_id,
        "connection_id": connection_id,
        "transport_mode": mode,
        "status": final_status,
        "pages_completed": pages_completed,
        "balances_inserted": base_res["balances_inserted"],
        "transactions_inserted": total_tx_inserted,
        "transactions_updated": total_tx_updated,
        "transactions_replayed": total_tx_replayed,
        "investments_inserted": base_res["investments_inserted"],
        "http_calls_used": getattr(tx_transport, "calls_made", 0),
        "investment_probe": probe_result,
        "error_code": failure_code,
        "error_message": failure_msg,
        "cursors": cursors_out,
    }


def probe_pluggy_connection_investments(
    db: Session,
    *,
    owner_id: str,
    connection_id: str,
    transport: Any | None = None,
    credential_store: Any | None = None,
) -> dict[str, Any]:
    """Run standalone sanitized read-only investment coverage probe for a LIVE_READ connection."""
    from backend.domains.v4_ledger.pluggy_http_transport import (
        PluggyHttpReadTransport,
        is_pluggy_live_read_enabled,
        run_investment_coverage_probe,
    )

    ensure_v4_schema_ready(db)
    if not is_pluggy_live_read_enabled():
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
    require_v4_owner_authorization(db, owner_id=owner_id, capability="sync_live_read")

    conn = db.scalar(
        select(V4ConnectionModel).where(
            V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == owner_id
        )
    )
    if conn is None:
        raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)
    if conn.transport_mode != "LIVE_READ":
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")

    item_id = conn.external_item_id
    local_scope = sorted(_read_scope(json.loads(conn.authorized_resources_json or "[]")))

    def verify_probe() -> None:
        ensure_v4_schema_ready(db)
        require_v4_owner_authorization(db, owner_id=owner_id, capability="sync_live_read")
        current = db.scalar(select(V4ConnectionModel).where(
            V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == owner_id,
        ).execution_options(populate_existing=True))
        if current is None or current.transport_mode != "LIVE_READ" or current.external_item_id != item_id:
            raise V4ConsentError("V4_CONSENT_ITEM_MISMATCH", status_code=403)
        validate_connection_consent(
            owner_id=owner_id, provider="PLUGGY", external_item_id=item_id,
            connector_kind=current.connector_kind, consent_state=current.consent_state,
            consent_expires_at=current.consent_expires_at, authorized_resources=local_scope,
            requested_resources=["INVESTMENTS"], existing_connection=current,
        )

    verify_probe()
    tx_transport = transport or _build_default_live_transport(
        external_item_id=conn.external_item_id,
        authorized_resources=local_scope,
        credential_store=credential_store,
    )
    if not isinstance(tx_transport, PluggyHttpReadTransport) or tx_transport.transport_mode != "LIVE_READ":
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")

    tx_transport.before_request = verify_probe
    try:
        probe = run_investment_coverage_probe(tx_transport, external_item_id=item_id)
        saved = _save_probe_snapshot(
            db, owner_id=owner_id, connection_id=connection_id, transport_mode="LIVE_READ",
            probe=probe, verify_consent=verify_probe,
        )
    except V4ConsentError as err:
        if err.code == "PLUGGY_INVESTMENT_CONSENT_REVOKED":
            revoke_owner_connection(db, owner_id=owner_id, connection_id=connection_id)
        raise
    finally:
        tx_transport.before_request = None
    return {**probe, "probe_id": saved.id, "connection_id": connection_id, "probed_at": saved.probed_at}


def list_owner_v4_connections(db: Session, *, owner_id: str) -> dict[str, Any]:
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
    conns = (
        db.execute(
            select(V4ConnectionModel)
            .where(V4ConnectionModel.owner_id == owner_id)
            .order_by(V4ConnectionModel.created_at.desc())
        )
        .scalars()
        .all()
    )
    runs = (
        db.execute(
            select(V4SyncRunModel)
            .where(V4SyncRunModel.owner_id == owner_id)
            .order_by(V4SyncRunModel.started_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    cursors = (
        db.execute(
            select(V4SyncCursorModel).where(V4SyncCursorModel.owner_id == owner_id)
        )
        .scalars()
        .all()
    )
    balances = _latest_owner_balances(db, owner_id=owner_id)
    return {
        "contract": "FINANALYTICS_V4_CONNECTIONS.v1",
        "simulated_transport_only": True,
        "connections": [
            {
                "id": c.id,
                "provider": c.provider,
                "external_item_id": c.external_item_id,
                "institution_name": c.institution_name,
                "connector_kind": c.connector_kind,
                "transport_mode": c.transport_mode,
                "consent_state": c.consent_state,
                "authorized_resources": json.loads(c.authorized_resources_json or "[]"),
                "consent_expires_at": c.consent_expires_at,
                "consent_revoked_at": c.consent_revoked_at,
                "last_synced_at": c.last_synced_at,
            }
            for c in conns
        ],
        "recent_runs": [
            {
                "id": r.id,
                "connection_id": r.connection_id,
                "transport_mode": r.transport_mode,
                "status": r.status,
                "pages_completed": r.pages_completed,
                "records_ingested": r.records_ingested,
                "records_updated": r.records_updated,
                "records_replayed": r.records_replayed,
                "error_code": r.error_code,
                "started_at": r.started_at,
                "completed_at": r.completed_at,
            }
            for r in runs
        ],
        "cursors": [
            {
                "connection_id": cur.connection_id,
                "resource_kind": cur.resource_kind,
                "external_account_id": cur.external_account_id,
                "cursor_token": cur.cursor_token,
                "last_page_completed": cur.last_page_completed,
            }
            for cur in cursors
        ],
        "balances": balances,
    }


def revoke_owner_connection(db: Session, *, owner_id: str, connection_id: str) -> dict[str, Any]:
    ensure_v4_schema_ready(db)
    existing = db.scalar(
        select(V4ConnectionModel).where(
            V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == owner_id
        )
    )
    if existing is None:
        require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
        raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)
    req_cap = "sync_live_read" if existing.transport_mode == "LIVE_READ" else "sync_simulated"
    require_v4_owner_authorization(db, owner_id=owner_id, capability=req_cap)
    _acquire_sqlite_write_lock(db)
    try:
        conn = revoke_v4_connection_consent(db, owner_id=owner_id, connection_id=connection_id)
        now = _now_iso()
        covs = (
            db.execute(
                select(V4ResourceCoverageModel).where(
                    V4ResourceCoverageModel.owner_id == owner_id,
                    V4ResourceCoverageModel.connection_id == conn.id,
                )
            )
            .scalars()
            .all()
        )
        for cov in covs:
            cov.coverage_state = "CONSENT_REVOKED"
            cov.reason_code = "CONNECTION_CONSENT_REVOKED"
            cov.evaluated_at = now
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {
        "contract": "FINANALYTICS_V4_CONNECTION_REVOKED.v1",
        "connection_id": conn.id,
        "consent_state": conn.consent_state,
        "consent_revoked_at": conn.consent_revoked_at,
    }
