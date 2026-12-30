"""Dedicated authorization boundary for Data Hub 01 universal file imports.

Explicit security invariants (P2):
- NEVER reuses Pierre (CertifiedLedgerScope) or Wealth D3 (CertifiedWealthScope) certificates
  to admit new universal file sources.
- Enforces single-tenant authenticated owner isolation on every read.
- Distinguishes external account identity declared in the document from canonical FinAnalytics
  account identity; a document identifier alone NEVER proves account ownership.
- Explicitly blocks operational confirmation in Data Hub 01 (`confirmation_enabled=False`)
  until a dedicated confirmation contract and authorization policy are approved.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Any, Mapping
from uuid import UUID

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.domains.data_hub.contracts import DataHubError, DataHubErrorCode
from backend.domains.data_hub.ledger_identity import (
    LedgerAccount,
    list_ledger_accounts,
    load_ledger_account,
    parse_account_key,
)


@dataclass(frozen=True)
class CanonicalAccountSummary:
    """Pierre composite account addressed by an opaque exact key (see `ledger_identity`)."""

    account_id: str
    name: str
    provider: str
    account_type: str
    currency_code: str
    is_active: bool
    observed_currencies: tuple[str, ...] = ()


def summarize_ledger_account(account: LedgerAccount) -> CanonicalAccountSummary:
    return CanonicalAccountSummary(
        account_id=account.ref.key,
        name=account.name,
        provider=account.ref.provider,
        account_type=account.account_type,
        currency_code=account.currency_code,
        is_active=True,
        observed_currencies=account.observed_currencies,
    )


@dataclass(frozen=True)
class DataHubAuthorizationContext:
    owner_id: UUID
    scope_boundary: str = "DATA_HUB_FILE_PREVIEW_V1"
    reuses_pierre_certificate: bool = False
    reuses_wealth_d3_certificate: bool = False
    ownership_declaration_acknowledged: bool = False
    document_proves_ownership: bool = False
    confirmation_enabled: bool = False
    linked_account: CanonicalAccountSummary | None = None
    link_state: str = "UNLINKED"

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "scope_boundary": self.scope_boundary,
            "reuses_pierre_certificate": self.reuses_pierre_certificate,
            "reuses_wealth_d3_certificate": self.reuses_wealth_d3_certificate,
            "ownership_declaration_acknowledged": self.ownership_declaration_acknowledged,
            "document_proves_ownership": self.document_proves_ownership,
            "confirmation_enabled": self.confirmation_enabled,
            "link_state": self.link_state,
            "linked_canonical_account": (
                {
                    "account_id": self.linked_account.account_id,
                    "name": self.linked_account.name,
                    "provider": self.linked_account.provider,
                    "account_type": self.linked_account.account_type,
                    "currency_code": self.linked_account.currency_code,
                }
                if self.linked_account is not None
                else None
            ),
            "limits_notice": (
                "A identidade declarada no arquivo não comprova titularidade isoladamente. "
                "Esta fronteira de autorização é independente dos certificados Pierre e Wealth D3. "
                "A confirmação operacional de fatos financeiros permanece bloqueada no Data Hub 01."
            ),
        }


def _owner_spellings(owner_id: UUID) -> tuple[str, str]:
    uid = str(owner_id).lower()
    return (uid, uid.replace("-", ""))


def _require_compatible_account_schema(db: Session) -> None:
    """Fail closed unless the live ledger is the composite-identity Pierre ledger."""
    inspector = sa_inspect(db.get_bind())
    if not inspector.has_table("accounts") or not inspector.has_table("transactions"):
        raise DataHubError(DataHubErrorCode.SCHEMA_PENDING, status_code=503)
    accounts = {column["name"] for column in inspector.get_columns("accounts")}
    transactions = {column["name"] for column in inspector.get_columns("transactions")}
    if (
        not {"provider", "external_id", "name", "type"} <= accounts
        or not {"provider", "external_id", "account_provider", "account_external_id",
                "amount", "currency", "date", "type", "description"} <= transactions
        or "id" in accounts
    ):
        raise DataHubError(DataHubErrorCode.SCHEMA_PENDING, status_code=503)


def resolve_data_hub_owner(db: Session, principal: UserResponseDTO) -> UUID:
    """Verify authenticated single-tenant owner isolation without invoking Pierre/Wealth certs."""
    try:
        owner_scope = SingleTenantUserScopeGuard().resolve(db, principal.id)
        return owner_scope.user_id
    except Exception as exc:
        raise DataHubError(DataHubErrorCode.OWNER_SCOPE_DENIED, status_code=403) from exc


def list_owner_canonical_accounts(db: Session, owner_id: UUID) -> list[CanonicalAccountSummary]:
    """Read-only list of the canonical Pierre accounts of the single authenticated owner.

    The Pierre ledger carries no per-row owner column: ownership is the single-tenant guard
    already enforced by `resolve_data_hub_owner`. Each account is only a *candidate* target;
    nothing is trusted until a revocable Data Hub link with evidence exists.
    """
    del owner_id  # single-tenant ledger; owner already resolved by the caller
    _require_compatible_account_schema(db)
    return [summarize_ledger_account(account) for account in list_ledger_accounts(db)]


def authorize_data_hub_preview(
    db: Session,
    *,
    principal: UserResponseDTO,
    ownership_declaration_acknowledged: bool,
    canonical_account_id: str | None = None,
) -> DataHubAuthorizationContext:
    """Authorize a read-only Data Hub 01 preview strictly within owner boundaries."""
    owner_id = resolve_data_hub_owner(db, principal)
    _require_compatible_account_schema(db)
    if not ownership_declaration_acknowledged:
        raise DataHubError(DataHubErrorCode.OWNERSHIP_DECLARATION_REQUIRED, status_code=422)

    linked: CanonicalAccountSummary | None = None
    link_state = "UNLINKED"
    if canonical_account_id is not None and canonical_account_id.strip():
        linked = summarize_ledger_account(
            load_ledger_account(db, parse_account_key(canonical_account_id))
        )
        link_state = "USER_DECLARED_LINK_UNVERIFIED"

    return DataHubAuthorizationContext(
        owner_id=owner_id,
        ownership_declaration_acknowledged=True,
        document_proves_ownership=False,
        confirmation_enabled=False,
        linked_account=linked,
        link_state=link_state,
    )


def is_data_hub_confirmation_runtime_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Operational confirmation gate: ALWAYS False by default until explicit OPS authorization."""
    cfg = os.environ if env is None else env
    return str(cfg.get("DATA_HUB_CONFIRMATION_ENABLED", "false")).strip().lower() == "true"


def require_confirmation_authorized(*, enabled: bool | None = None) -> None:
    """Fail-closed guard: operational confirmation is disabled unless explicitly authorized."""
    effective = is_data_hub_confirmation_runtime_enabled() if enabled is None else bool(enabled)
    if not effective:
        raise DataHubError(DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED, status_code=403)
