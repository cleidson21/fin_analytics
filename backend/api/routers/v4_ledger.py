"""FinAnalytics V4-01.2 + V4-02A FastAPI router — Provider-Agnostic Financial Core & Simulated Pluggy Sync.

Security & Governance invariants:
- Strictly authenticated (`get_current_user`) AND verified against `v4_owner_authorizations`
  (`require_v4_owner_authorization`) on EVERY protected route.
- Connection consent is validated independently of app owner authorization (`V4ConsentError` -> 403).
- Simulated Pluggy endpoints operate ONLY in `development` with `transport_mode='SIMULATED'`
  (ZERO live Pluggy API calls).
- Observations here do NOT feed legacy V3 certified balances, budget, Health, or Planning.
- Fails closed with HTTP 503 if pointed at a V3, mixed, partial, tampered, or uninitialized database.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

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
from backend.domains.v4_ledger.pluggy_adapter import (
    V4PluggyLiveDisabledError,
    list_owner_v4_connections,
    register_simulated_nubank_connection,
    revoke_owner_connection,
    sync_pluggy_connection,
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

router = APIRouter(prefix="/v4/ledger", tags=["FinAnalytics V4 Core"])


def get_v4_db():
    """Yield an isolated V4 sync session; tests may override with disposable V4 SQLite."""
    yield from get_v4_sync_session()


class UpdateClassificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    economic_nature: str = Field(
        pattern=r"^(INCOME|EXPENSE|TRANSFER|CARD_PAYMENT|INVESTMENT|REFUND|IGNORE)$"
    )
    category_id: str | None = Field(default=None, max_length=64)
    expected_revision: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=240)
    create_rule: bool = False


def _handle_v4_error(err: Exception) -> HTTPException:
    if isinstance(err, V4SchemaGuardError):
        return HTTPException(503, detail={"code": "V4_SCHEMA_NOT_READY"})
    if isinstance(err, V4PluggyLiveDisabledError):
        return HTTPException(403, detail={"code": "V4_PLUGGY_LIVE_TRANSPORT_DISABLED"})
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


@router.post("/connections/{connection_id}/sync")
def v4_sync_connection(
    connection_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    if settings.ENVIRONMENT != "development":
        raise HTTPException(403, detail={"code": "SIMULATED_CONNECTOR_DEV_ONLY"})
    try:
        oid = _authorize(db, current_user, "sync_simulated")
        return sync_pluggy_connection(db, owner_id=oid, connection_id=connection_id)
    except (V4SchemaGuardError, V4PluggyLiveDisabledError, V4AuthorizationError, ClassificationError) as err:
        raise _handle_v4_error(err) from None


@router.post("/connections/{connection_id}/revoke")
def v4_revoke_connection(
    connection_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_v4_db),
) -> dict[str, Any]:
    try:
        oid = _authorize(db, current_user, "sync_simulated")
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
