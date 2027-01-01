"""FinAnalytics V4-02B.1 FastAPI router — Unified Provider-Agnostic Financial Core (SIMULATED + LIVE_READ).

Security & Governance invariants:
- Strictly authenticated (`get_current_user`) AND verified against `v4_owner_authorizations`
  (`require_v4_owner_authorization`) on EVERY protected route.
- `sync_live_read` is strictly separate from `sync_simulated` / `ingest_synthetic`.
- `LIVE_READ` endpoints remain fail-closed (`403 V4_PLUGGY_LIVE_TRANSPORT_DISABLED`) unless
  `PLUGGY_LIVE_READ_ENABLED=true`.
- Credential setup (`POST /pluggy/credentials`) writes directly to Windows DPAPI custody and
  NEVER echoes, logs, or persists secrets in DB, frontend, or Git.
- Observations do NOT feed legacy V3 certified balances, budget, Health, or Planning.
- Fails closed with HTTP 503 if pointed at a V3, mixed, partial, tampered, or uninitialized database.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
from uuid import UUID
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.core.config import settings
from backend.domains.v4_ledger.authorization import (
    V4AuthorizationError,
    V4ConsentError,
    require_v4_owner_authorization,
)
from backend.domains.v4_ledger.classifier import ClassificationError, apply_holder_classification
from backend.domains.v4_ledger.fixtures import (
    build_synthetic_pierre_historical_batch,
    build_synthetic_pluggy_nubank_batch,
    build_synthetic_pluggy_reconnection_batch,
    build_synthetic_smart_import_csv_batch,
    build_synthetic_smart_import_ofx_batch,
)
from backend.domains.v4_ledger.models import V4ConnectionModel
from backend.domains.v4_ledger.pluggy_adapter import (
    PluggyTransientTransportError,
    V4PluggyLiveDisabledError,
    list_owner_v4_connections,
    probe_pluggy_connection_investments,
    register_live_pluggy_connection,
    register_simulated_nubank_connection,
    revoke_owner_connection,
    sync_pluggy_connection,
)
from backend.domains.v4_ledger.pluggy_credentials import (
    PluggyCredentialError,
    PluggyCredentials,
    PluggyCredentialStoreProtocol,
    WindowsDpapiCredentialStore,
)
from backend.domains.v4_ledger.pluggy_http_transport import (
    PluggyTransportPolicy,
    is_pluggy_live_read_enabled,
)
from backend.domains.v4_ledger.schema import V4SchemaGuardError, ensure_v4_schema_ready
from backend.domains.v4_ledger.service import (
    get_owner_v4_overview,
    ingest_normalized_batches_atomic,
    list_owner_v4_categories,
    list_owner_v4_investments,
    list_owner_v4_transactions,
    owner_hex,
)
from backend.domains.v4_ledger.session import get_v4_sync_session
from backend.domains.v4_ledger.wealth_complement import MYPROFIT_COMPLEMENTARY_DOMAINS

router = APIRouter(prefix="/v4/ledger", tags=["FinAnalytics V4 Core"])


def get_v4_db():
    """Yield an isolated V4 sync session; tests may override with disposable V4 SQLite."""
    yield from get_v4_sync_session()


def get_v4_credential_store(
    current_user: UserResponseDTO = Depends(get_current_user),
) -> PluggyCredentialStoreProtocol:
    """Select the authenticated holder's DPAPI vault without opening it."""
    return WindowsDpapiCredentialStore(owner_id=owner_hex(current_user.id))


def get_v4_live_transport_factory() -> Callable[..., Any] | None:
    """Optional DI hook for offline LIVE_READ tests; None uses real PluggyHttpReadTransport."""
    return None


class UpdateClassificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    economic_nature: str = Field(
        pattern=r"^(INCOME|EXPENSE|TRANSFER|CARD_PAYMENT|INVESTMENT|REFUND|IGNORE)$"
    )
    category_id: str | None = Field(default=None, max_length=64)
    expected_revision: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=240)
    create_rule: bool = False


class SavePluggyCredentialsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str = Field(min_length=36, max_length=36)
    client_secret: SecretStr = Field(min_length=8, max_length=512)
    expires_at: str | None = Field(default=None, max_length=40)


class RegisterLiveConnectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    external_item_id: str = Field(min_length=36, max_length=36)
    authorized_resources: list[str] | None = None


def _handle_v4_error(err: Exception) -> HTTPException:
    if isinstance(err, V4SchemaGuardError):
        return HTTPException(503, detail={"code": "V4_SCHEMA_NOT_READY"})
    if isinstance(err, V4PluggyLiveDisabledError):
        return HTTPException(403, detail={"code": "V4_PLUGGY_LIVE_TRANSPORT_DISABLED"})
    if isinstance(err, PluggyTransientTransportError):
        return HTTPException(503, detail={"code": err.code})
    if isinstance(err, PluggyCredentialError):
        return HTTPException(422, detail={"code": err.code})
    if isinstance(err, (V4ConsentError, V4AuthorizationError)):
        return HTTPException(err.status_code, detail={"code": err.code})
    if isinstance(err, ClassificationError):
        return HTTPException(err.status_code, detail={"code": err.code})
    return HTTPException(500, detail={"code": "V4_INTERNAL_ERROR"})


def _authorize(db, current_user: UserResponseDTO, capability: str) -> str:
    ensure_v4_schema_ready(db)
    oid = owner_hex(current_user.id)
    require_v4_owner_authorization(db, owner_id=oid, capability=capability)
    return oid


def _require_live_owner(db, owner_id: str, *, item_id: str | None = None) -> None:
    if not is_pluggy_live_read_enabled():
        raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
    require_v4_owner_authorization(db, owner_id=owner_id, capability="sync_live_read")
    try:
        bound_owner = UUID(os.environ.get("V4_PLUGGY_OWNER_ID", "")).hex
        bound_item = str(UUID(os.environ.get("V4_PLUGGY_ITEM_ID", "")))
    except ValueError:
        raise V4ConsentError("V4_PLUGGY_PILOT_BINDING_REQUIRED", status_code=403) from None
    if owner_id != bound_owner or (item_id is not None and item_id.lower() != bound_item):
        raise V4ConsentError("V4_PLUGGY_PILOT_BINDING_MISMATCH", status_code=403)


@router.get("/overview")
def v4_ledger_overview(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "read")
        return get_owner_v4_overview(db, owner_id=oid)
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.get("/transactions")
def v4_ledger_transactions(
    status: str | None = None,
    review_state: str | None = None,
    account_id: str | None = None,
    source_namespace: str | None = None,
    account_type: str | None = None,
    installments_only: bool = False,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "read")
        return list_owner_v4_transactions(
            db,
            owner_id=oid,
            status=status,
            review_state=review_state,
            account_id=account_id,
            source_namespace=source_namespace,
            account_type=account_type,
            installments_only=installments_only,
        )
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.get("/categories")
def v4_ledger_categories(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "read")
        items = list_owner_v4_categories(db, owner_id=oid)
        return {"contract": "FINANALYTICS_V4_CATEGORIES.v1", "items": items, "total": len(items)}
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.get("/investments")
def v4_ledger_investments(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "read")
        return list_owner_v4_investments(db, owner_id=oid)
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.get("/connections")
def v4_ledger_connections(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "read")
        return list_owner_v4_connections(db, owner_id=oid)
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.get("/pluggy/readiness")
def v4_pluggy_readiness(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
    cred_store: PluggyCredentialStoreProtocol = Depends(get_v4_credential_store),
) -> dict[str, Any]:
    """Read-only non-secret readiness status for Pluggy LIVE_READ transport, custody & MyProfit boundary."""
    try:
        oid = _authorize(db, current_user, "read")
        policy = PluggyTransportPolicy()
        custody = {"custody_kind": "WINDOWS_DPAPI", "configured": None}
        try:
            _require_live_owner(db, oid)
        except (V4PluggyLiveDisabledError, V4AuthorizationError):
            live_enabled = False
        else:
            live_enabled = True
            custody = cred_store.describe_metadata()
        return {
            "contract": "FINANALYTICS_V4_PLUGGY_READINESS.v1",
            "live_read_enabled": live_enabled,
            "simulated_transport_available": settings.ENVIRONMENT == "development",
            "live_sync_available": live_enabled,
            "credential_custody": custody,
            "pilot_policy": {
                "timeout_seconds": policy.timeout_seconds,
                "max_calls_per_sync": policy.max_calls,
                "max_wall_seconds": policy.max_wall_seconds,
                "max_retries": policy.max_retries,
                "max_pages_per_account": policy.max_pages_per_account,
                "tx_window_days": policy.tx_window_days,
                "authorized_resources": list(policy.authorized_resources),
            },
            "investment_coverage_probe_ready": live_enabled,
            "myprofit_complementary_domains": list(MYPROFIT_COMPLEMENTARY_DOMAINS),
        }
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/pluggy/credentials", status_code=201)
def v4_save_pluggy_credentials(
    body: SavePluggyCredentialsRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
    cred_store: PluggyCredentialStoreProtocol = Depends(get_v4_credential_store),
) -> dict[str, Any]:
    """Privately persist Pluggy credentials in native Windows DPAPI vault (never echoes secrets)."""
    if not is_pluggy_live_read_enabled():
        raise HTTPException(403, detail={"code": "V4_PLUGGY_LIVE_TRANSPORT_DISABLED"})
    try:
        oid = _authorize(db, current_user, "sync_live_read")
        _require_live_owner(db, oid)
        creds = PluggyCredentials(
            client_id=body.client_id,
            client_secret=body.client_secret.get_secret_value(),
            created_at=datetime.now(timezone.utc).isoformat(),
            expires_at=body.expires_at,
        )
        meta = cred_store.save(creds)
        return {"contract": "FINANALYTICS_V4_PLUGGY_CUSTODY.v1", "credential_custody": meta}
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, PluggyCredentialError, PluggyTransientTransportError, V4AuthorizationError) as err:
        raise _handle_v4_error(err) from None


@router.delete("/pluggy/credentials")
def v4_delete_pluggy_credentials(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
    cred_store: PluggyCredentialStoreProtocol = Depends(get_v4_credential_store),
) -> dict[str, Any]:
    if not is_pluggy_live_read_enabled():
        raise HTTPException(403, detail={"code": "V4_PLUGGY_LIVE_TRANSPORT_DISABLED"})
    try:
        oid = _authorize(db, current_user, "sync_live_read")
        _require_live_owner(db, oid)
        removed = cred_store.delete()
        return {"contract": "FINANALYTICS_V4_PLUGGY_CUSTODY.v1", "removed": removed}
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, PluggyCredentialError, PluggyTransientTransportError, V4AuthorizationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/connections/simulated-nubank", status_code=201)
def v4_register_simulated_nubank(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    if settings.ENVIRONMENT != "development":
        raise HTTPException(403, detail={"code": "SIMULATED_CONNECTOR_DEV_ONLY"})
    try:
        oid = _authorize(db, current_user, "sync_simulated")
        return register_simulated_nubank_connection(db, owner_id=oid)
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/connections/pluggy-live", status_code=201)
def v4_register_live_pluggy(
    body: RegisterLiveConnectionRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
    cred_store: PluggyCredentialStoreProtocol = Depends(get_v4_credential_store),
    transport_factory: Callable[..., Any] | None = Depends(get_v4_live_transport_factory),
) -> dict[str, Any]:
    """Register an explicit Nubank LIVE_READ Pluggy connection (fail-closed unless PLUGGY_LIVE_READ_ENABLED=true)."""
    if not is_pluggy_live_read_enabled():
        raise HTTPException(403, detail={"code": "V4_PLUGGY_LIVE_TRANSPORT_DISABLED"})
    try:
        oid = _authorize(db, current_user, "sync_live_read")
        _require_live_owner(db, oid, item_id=body.external_item_id)
        transport = (
            transport_factory(
                external_item_id=body.external_item_id.lower(),
                authorized_resources=body.authorized_resources,
                credential_store=cred_store,
            )
            if transport_factory is not None
            else None
        )
        return register_live_pluggy_connection(
            db,
            owner_id=oid,
            external_item_id=body.external_item_id.lower(),
            transport=transport,
            authorized_resources=body.authorized_resources,
            credential_store=cred_store,
        )
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, PluggyCredentialError, PluggyTransientTransportError, V4AuthorizationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/connections/{connection_id}/sync")
def v4_sync_connection(
    connection_id: str,
    include_investment_probe: bool = False,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
    cred_store: PluggyCredentialStoreProtocol = Depends(get_v4_credential_store),
    transport_factory: Callable[..., Any] | None = Depends(get_v4_live_transport_factory),
) -> dict[str, Any]:
    """Unified sync route for SIMULATED (dev only) and LIVE_READ (fail-closed gate + sync_live_read)."""
    try:
        ensure_v4_schema_ready(db)
        oid = owner_hex(current_user.id)
        conn = db.scalar(
            select(V4ConnectionModel).where(
                V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == oid
            )
        )
        if conn is None:
            require_v4_owner_authorization(db, owner_id=oid, capability="read")
            raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)

        if conn.transport_mode == "LIVE_READ":
            if not is_pluggy_live_read_enabled():
                raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
            _require_live_owner(db, oid, item_id=conn.external_item_id)
            transport = (
                transport_factory(
                    external_item_id=conn.external_item_id,
                    authorized_resources=None,
                    credential_store=cred_store,
                )
                if transport_factory is not None
                else None
            )
            return sync_pluggy_connection(
                db,
                owner_id=oid,
                connection_id=connection_id,
                transport=transport,
                include_investment_probe=include_investment_probe,
                credential_store=cred_store,
            )

        if settings.ENVIRONMENT != "development":
            raise HTTPException(403, detail={"code": "SIMULATED_CONNECTOR_DEV_ONLY"})
        require_v4_owner_authorization(db, owner_id=oid, capability="sync_simulated")
        return sync_pluggy_connection(db, owner_id=oid, connection_id=connection_id)
    except HTTPException:
        raise
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, PluggyCredentialError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/connections/{connection_id}/probe-investments")
def v4_probe_connection_investments(
    connection_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
    cred_store: PluggyCredentialStoreProtocol = Depends(get_v4_credential_store),
    transport_factory: Callable[..., Any] | None = Depends(get_v4_live_transport_factory),
) -> dict[str, Any]:
    """Read-only sanitized investment coverage diagnostic probe for a LIVE_READ connection."""
    if not is_pluggy_live_read_enabled():
        raise HTTPException(403, detail={"code": "V4_PLUGGY_LIVE_TRANSPORT_DISABLED"})
    try:
        oid = _authorize(db, current_user, "sync_live_read")
        conn = db.scalar(
            select(V4ConnectionModel).where(
                V4ConnectionModel.id == connection_id, V4ConnectionModel.owner_id == oid
            )
        )
        if conn is None:
            raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)
        _require_live_owner(db, oid, item_id=conn.external_item_id)
        transport = (
            transport_factory(
                external_item_id=conn.external_item_id,
                authorized_resources=None,
                credential_store=cred_store,
            )
            if transport_factory is not None
            else None
        )
        return probe_pluggy_connection_investments(
            db,
            owner_id=oid,
            connection_id=connection_id,
            transport=transport,
            credential_store=cred_store,
        )
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, PluggyCredentialError, PluggyTransientTransportError, V4AuthorizationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/connections/{connection_id}/revoke")
def v4_revoke_connection(
    connection_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        ensure_v4_schema_ready(db)
        oid = owner_hex(current_user.id)
        return revoke_owner_connection(db, owner_id=oid, connection_id=connection_id)
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.patch("/transactions/{transaction_id}/classification")
def v4_update_transaction_classification(
    transaction_id: str,
    body: UpdateClassificationRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "classify")
        return apply_holder_classification(
            db,
            owner_id=oid,
            transaction_id=transaction_id,
            economic_nature=body.economic_nature,
            category_id=body.category_id,
            expected_revision=body.expected_revision,
            reason=body.reason,
            create_rule=body.create_rule,
        )
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/synthetic/load", status_code=201)
def v4_load_synthetic_fixtures(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    """Atomically & idempotently load V4 synthetic fixtures (dev only; requires pre-existing active authorization)."""
    if settings.ENVIRONMENT != "development":
        raise HTTPException(403, detail={"code": "SYNTHETIC_LOADER_DEV_ONLY"})
    try:
        oid = _authorize(db, current_user, "ingest_synthetic")
        batches = (
            build_synthetic_pluggy_nubank_batch(),
            build_synthetic_pluggy_reconnection_batch(),
            build_synthetic_smart_import_ofx_batch(),
            build_synthetic_smart_import_csv_batch(),
            build_synthetic_pierre_historical_batch(),
        )
        results = ingest_normalized_batches_atomic(db, owner_id=oid, batches=batches)
        return {
            "contract": "FINANALYTICS_V4_SYNTHETIC_LOAD.v1",
            "batches": results,
            "total_transactions_inserted": sum(r["transactions_inserted"] for r in results),
            "total_transactions_updated": sum(r["transactions_updated"] for r in results),
            "total_transactions_replayed": sum(r["transactions_replayed_idempotently"] for r in results),
            "total_investments_inserted": sum(r["investments_inserted"] for r in results),
        }
    except (V4SchemaGuardError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None
