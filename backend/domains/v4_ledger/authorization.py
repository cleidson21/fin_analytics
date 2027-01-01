"""Strict owner-scoped authorization AND independent connection consent enforcement for FinAnalytics V4.

Invariants (V4-01.2 P0 & P2):
1. App Owner Authorization (`v4_owner_authorizations`):
   - Every protected V4 operation MUST verify an active, non-revoked, non-expired record
     containing the exact required capability (`read`, `classify`, `ingest_synthetic`, `sync_simulated`).
   - Synthetic fixture loaders and sync pipelines NEVER create, renew, or reactivate authorizations.
2. Provider Connection Consent (`v4_connections`):
   - Strictly separate from FinAnalytics owner authorization: an `ACTIVE` app authorization NEVER
     substitutes for a valid banking/provider consent.
   - Refuses ingestion whenever consent is `REVOKED`, `EXPIRED`, `LOGIN_ERROR`, `UNVERIFIED`,
     unknown, expired by timestamp, mismatched on owner/item/provider, or missing required
     resource scopes.
   - Re-validated inside the write lock immediately before persistence to protect against
     concurrent revocation between capture and write.
   - Revoking a connection NEVER deletes or alters historical observations/transactions and
     NEVER allows automatic reactivation by an incoming payload.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Iterable
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domains.v4_ledger.models import V4ConnectionModel, V4OwnerAuthorizationModel

V4_CORE_SCOPE = "LEDGER_CORE"
VALID_V4_CAPABILITIES = frozenset({"read", "classify", "ingest_synthetic", "sync_simulated", "sync_live_read"})
STATIC_FILE_PROVIDERS = frozenset({"OFX", "CSV", "PIERRE_HISTORICAL"})
STATIC_FILE_CONNECTOR_KINDS = frozenset({"FILE", "HISTORICAL"})
VALID_CONSENT_RESOURCES = frozenset(
    {"ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS", "INVESTMENT_EVENTS"}
)


class V4AuthorizationError(PermissionError):
    def __init__(self, code: str, status_code: int = 403) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class V4ConsentError(V4AuthorizationError):
    """Raised when a financial connection lacks valid, active, scoped banking/provider consent."""


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def require_v4_owner_authorization(
    db: Session,
    *,
    owner_id: str,
    capability: str,
    scope_kind: str = V4_CORE_SCOPE,
) -> V4OwnerAuthorizationModel:
    """Fail closed unless `owner_id` has an active, non-revoked, unexpired authorization with `capability`."""
    if capability not in VALID_V4_CAPABILITIES:
        raise V4AuthorizationError("V4_CAPABILITY_UNKNOWN", status_code=403)

    rows = (
        db.execute(
            select(V4OwnerAuthorizationModel).where(
                V4OwnerAuthorizationModel.owner_id == owner_id,
                V4OwnerAuthorizationModel.scope_kind == scope_kind,
            )
            .execution_options(populate_existing=True)
        )
        .scalars()
        .all()
    )
    if not rows:
        raise V4AuthorizationError("V4_OWNER_AUTHORIZATION_REQUIRED", status_code=403)

    now = _now_utc()
    active_rows = [r for r in rows if r.state == "ACTIVE" and r.revoked_at is None]
    if not active_rows:
        raise V4AuthorizationError("V4_OWNER_AUTHORIZATION_REVOKED_OR_INACTIVE", status_code=403)

    for auth in active_rows:
        valid_until = _parse_iso(auth.valid_until)
        if auth.valid_until is not None and (valid_until is None or valid_until <= now):
            continue
        try:
            caps = set(json.loads(auth.capabilities_json or "[]"))
        except json.JSONDecodeError:
            continue
        # Dev synthetic sync is also permitted when owner already holds ingest_synthetic
        if capability in caps or (capability == "sync_simulated" and "ingest_synthetic" in caps):
            return auth

    raise V4AuthorizationError("V4_OWNER_CAPABILITY_DENIED", status_code=403)


def grant_v4_owner_authorization(
    db: Session,
    *,
    owner_id: str,
    capabilities: Iterable[str],
    scope_kind: str = V4_CORE_SCOPE,
    valid_until: str | None = None,
) -> V4OwnerAuthorizationModel:
    """Explicitly grant an owner-scoped V4 authorization (admin/bootstrap only, never called by fixtures)."""
    clean_caps = sorted(set(capabilities))
    if not clean_caps or any(c not in VALID_V4_CAPABILITIES for c in clean_caps):
        raise V4AuthorizationError("V4_CAPABILITY_INVALID", status_code=422)

    auth = V4OwnerAuthorizationModel(
        id=str(uuid.uuid4()),
        owner_id=owner_id,
        scope_kind=scope_kind,
        capabilities_json=json.dumps(clean_caps),
        state="ACTIVE",
        valid_until=valid_until,
        revoked_at=None,
        created_at=_now_utc().isoformat(),
    )
    db.add(auth)
    db.flush()
    return auth


def revoke_v4_owner_authorization(
    db: Session,
    *,
    owner_id: str,
    authorization_id: str,
) -> V4OwnerAuthorizationModel:
    """Revoke an owner's V4 authorization; subsequent protected requests immediately fail with 403."""
    auth = db.execute(
        select(V4OwnerAuthorizationModel).where(
            V4OwnerAuthorizationModel.id == authorization_id,
            V4OwnerAuthorizationModel.owner_id == owner_id,
        )
    ).scalar_one_or_none()
    if auth is None:
        raise V4AuthorizationError("V4_AUTHORIZATION_NOT_FOUND", status_code=404)
    auth.state = "REVOKED"
    auth.revoked_at = _now_utc().isoformat()
    db.flush()
    return auth


def validate_connection_consent(
    *,
    owner_id: str,
    provider: str,
    external_item_id: str,
    connector_kind: str,
    consent_state: str | None,
    consent_expires_at: str | None,
    authorized_resources: Iterable[str],
    requested_resources: Iterable[str],
    existing_connection: V4ConnectionModel | None = None,
) -> None:
    """Validate banking/provider connection consent strictly and independently of app authorization."""
    now = _now_utc()
    clean_provider = (provider or "").strip().upper()
    clean_kind = (connector_kind or "").strip().upper()
    clean_state = (consent_state or "").strip().upper()

    # 1. Existing persisted connection takes precedence for revocation/ownership/item/provider identity
    if existing_connection is not None:
        if existing_connection.owner_id != owner_id:
            raise V4ConsentError("V4_CONSENT_OWNER_MISMATCH", status_code=403)
        if existing_connection.provider != clean_provider or existing_connection.external_item_id != external_item_id:
            raise V4ConsentError("V4_CONSENT_ITEM_MISMATCH", status_code=403)
        if existing_connection.consent_revoked_at is not None or existing_connection.consent_state in {
            "REVOKED",
            "EXPIRED",
            "LOGIN_ERROR",
            "UNVERIFIED",
        }:
            raise V4ConsentError(f"V4_CONSENT_PERSISTED_{existing_connection.consent_state}", status_code=403)
        existing_exp = _parse_iso(existing_connection.consent_expires_at)
        if existing_exp is not None and existing_exp <= now:
            raise V4ConsentError("V4_CONSENT_EXPIRED", status_code=403)
        try:
            persisted_scope = set(json.loads(existing_connection.authorized_resources_json or "[]"))
        except json.JSONDecodeError:
            persisted_scope = set()
    else:
        persisted_scope = None

    # 2. Validate incoming consent state (STATIC_FILE ONLY allowed for static file/historical providers)
    is_static = clean_provider in STATIC_FILE_PROVIDERS and clean_kind in STATIC_FILE_CONNECTOR_KINDS
    if is_static:
        if clean_state != "STATIC_FILE":
            raise V4ConsentError("V4_STATIC_CONSENT_INVALID", status_code=403)
    else:
        if clean_state != "ACTIVE":
            raise V4ConsentError(f"V4_CONSENT_NOT_ACTIVE:{clean_state or 'UNKNOWN'}", status_code=403)

    # 3. Validate expiry timestamp when present
    if consent_expires_at is not None:
        parsed_exp = _parse_iso(consent_expires_at)
        if parsed_exp is None or parsed_exp <= now:
            raise V4ConsentError("V4_CONSENT_EXPIRED_OR_INVALID", status_code=403)

    # 4. Validate requested resources are explicitly authorized by connection scope
    req_set = {str(r).strip().upper() for r in requested_resources if str(r).strip()}
    if not req_set.issubset(VALID_CONSENT_RESOURCES):
        raise V4ConsentError("V4_CONSENT_RESOURCE_UNKNOWN", status_code=403)

    incoming_scope = {str(r).strip().upper() for r in authorized_resources if str(r).strip()}
    effective_scope = incoming_scope if persisted_scope is None else persisted_scope & incoming_scope
    if not effective_scope:
        raise V4ConsentError("V4_CONSENT_SCOPE_EMPTY", status_code=403)
    if not req_set.issubset(effective_scope):
        raise V4ConsentError("V4_CONSENT_RESOURCE_SCOPE_DENIED", status_code=403)


def revoke_v4_connection_consent(
    db: Session,
    *,
    owner_id: str,
    connection_id: str,
) -> V4ConnectionModel:
    """Revoke a provider connection's consent without deleting or mutating historical observations."""
    conn = db.execute(
        select(V4ConnectionModel).where(
            V4ConnectionModel.id == connection_id,
            V4ConnectionModel.owner_id == owner_id,
        )
    ).scalar_one_or_none()
    if conn is None:
        raise V4ConsentError("V4_CONNECTION_NOT_FOUND", status_code=404)
    now = _now_utc().isoformat()
    conn.consent_state = "REVOKED"
    conn.consent_revoked_at = now
    conn.updated_at = now
    db.flush()
    return conn
