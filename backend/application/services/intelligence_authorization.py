"""Domain-exact hybrid authorization for Deterministic Intelligence and persisted briefings.

Enforces strict separation between Banking (Pierre ledger certificate) and Wealth
(independent Wealth certificate when WEALTH_SCOPE_ENABLED=True; legacy scope otherwise):
- Banking-only queries require Pierre authorization and never require Wealth.
- Wealth-only queries require wealth.read/wealth.write when WEALTH_SCOPE_ENABLED=True
  and never require Pierre.
- Hybrid queries require BOTH domains.
- Persisted briefing reads re-validate live domain certificates against the run's
  kind and stored sources so revocation or expiry can never be bypassed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
from uuid import UUID

from fastapi import Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import (
    CertifiedLedgerScope,
    LedgerScopeDenied,
    resolve_scope,
)
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.application.services.wealth_scope import (
    CertifiedWealthScope,
    WealthScopeDenied,
    resolve_wealth_scope,
)
from backend.core.config import settings
from backend.database.session import SessionLocal
from backend.domains.pierre.owned_categories import owned_labels

DOMAIN_BANKING = "BANKING"
DOMAIN_WEALTH = "WEALTH"
ALL_DOMAINS = frozenset({DOMAIN_BANKING, DOMAIN_WEALTH})

BANKING_SOURCES = frozenset(
    {
        "MONTHLY_BUDGET",
        "GOVERNED_CASHFLOW",
        "RECURRING_EXPENSES",
        "PIERRE_COMPLETENESS",
        "WEALTH_HOME_HEALTH",
        "MONITOR",
    }
)

WEALTH_SOURCES = frozenset(
    {
        "INCOME_MYPROFIT",
        "WEALTH_HOME_INVESTMENTS",
        "OBSERVED_COMPOSITION",
        "IMPORT_RUN",
        "OWNED_GOALS",
    }
)

_INTENT_DOMAINS: dict[str, frozenset[str]] = {
    "BUDGET": frozenset({DOMAIN_BANKING}),
    "COVERAGE": frozenset({DOMAIN_BANKING}),
    "INCOME": frozenset({DOMAIN_WEALTH}),
    "PORTFOLIO": frozenset({DOMAIN_WEALTH}),
    "GOALS": frozenset({DOMAIN_WEALTH}),
    "MARKET": frozenset({DOMAIN_WEALTH}),
    "MONITOR": ALL_DOMAINS,
}

_BRIEFING_KIND_DOMAINS: dict[str, frozenset[str]] = {
    "BUDGET": frozenset({DOMAIN_BANKING}),
    "PORTFOLIO": frozenset({DOMAIN_WEALTH}),
    "GOALS": frozenset({DOMAIN_WEALTH}),
    "MARKET": frozenset({DOMAIN_WEALTH}),
    "DAILY": ALL_DOMAINS,
    "WEEKLY": ALL_DOMAINS,
    "MONTHLY": ALL_DOMAINS,
}


def domains_for_intent(intent: str) -> frozenset[str]:
    return _INTENT_DOMAINS.get(intent, ALL_DOMAINS)


def domains_for_briefing_kind(kind: str) -> frozenset[str]:
    return _BRIEFING_KIND_DOMAINS.get(kind, ALL_DOMAINS)


def domains_for_sources(sources: Iterable[str]) -> frozenset[str]:
    required: set[str] = set()
    for src in sources:
        if src in BANKING_SOURCES:
            required.add(DOMAIN_BANKING)
        elif src in WEALTH_SOURCES:
            required.add(DOMAIN_WEALTH)
    return frozenset(required)


def domains_for_persisted_run(run: dict) -> frozenset[str]:
    """Compute all domains touched by a persisted briefing (kind union stored sources)."""
    by_kind = domains_for_briefing_kind(str(run.get("kind") or ""))
    by_sources = domains_for_sources(run.get("sources") or ())
    return by_kind | by_sources


def _try_resolve_banking(db: Session, owner_id: UUID, capability: str) -> CertifiedLedgerScope | None:
    if not settings.LOCAL_LEDGER_ENABLED or settings.ENVIRONMENT != "development":
        return None
    try:
        cert = resolve_scope(db, owner_id, capability)
        db.info["owned_category_labels"] = owned_labels(db, owner_id)
        db.info["certified_account_names"] = tuple(
            (account.provider, account.external_id, account.name) for account in cert.accounts
        )
        return CertifiedLedgerScope(db, cert)
    except (LedgerScopeDenied, OSError):
        return None


def _try_resolve_wealth(db: Session, owner_id: UUID, capability: str) -> tuple[CertifiedWealthScope | None, CertifiedLedgerScope | None]:
    """Resolve Wealth authorization: independent Wealth cert when enabled, else legacy scope."""
    if settings.WEALTH_SCOPE_ENABLED:
        try:
            cert = resolve_wealth_scope(db, owner_id, capability)
            return CertifiedWealthScope(db, cert), None
        except WealthScopeDenied:
            return None, None
    legacy_cap = "governance.write" if capability == "wealth.write" else "read"
    return None, _try_resolve_banking(db, owner_id, legacy_cap)


@dataclass(frozen=True)
class IntelligenceSessionContext:
    """Owner-verified DB session that evaluates domain certificates live per operation."""

    db: Session
    owner_id: UUID

    def authorize(
        self,
        required_domains: frozenset[str],
        *,
        write: bool = False,
    ) -> "AuthorizedIntelligenceScope":
        banking_scope: CertifiedLedgerScope | None = None
        wealth_scope: CertifiedWealthScope | None = None
        granted: set[str] = set()

        if DOMAIN_BANKING in required_domains:
            banking_cap = "governance.write" if write else "read"
            banking_scope = _try_resolve_banking(self.db, self.owner_id, banking_cap)
            if banking_scope is None:
                raise HTTPException(
                    403,
                    detail={"code": "INTELLIGENCE_BANKING_SCOPE_DENIED"},
                )
            granted.add(DOMAIN_BANKING)

        if DOMAIN_WEALTH in required_domains:
            wealth_cap = "wealth.write" if write else "wealth.read"
            wealth_scope, legacy_fallback = _try_resolve_wealth(self.db, self.owner_id, wealth_cap)
            if settings.WEALTH_SCOPE_ENABLED:
                if wealth_scope is None:
                    raise HTTPException(
                        403,
                        detail={"code": "WEALTH_SCOPE_UNAVAILABLE"},
                    )
            else:
                if legacy_fallback is None:
                    raise HTTPException(
                        403,
                        detail={"code": "INTELLIGENCE_WEALTH_SCOPE_DENIED"},
                    )
                if banking_scope is None:
                    banking_scope = legacy_fallback
            granted.add(DOMAIN_WEALTH)

        return AuthorizedIntelligenceScope(
            db=self.db,
            owner_id=self.owner_id,
            allowed_domains=frozenset(granted),
            ledger_scope=banking_scope,
            wealth_scope=wealth_scope,
        )

    def probe_live_read_domains(self) -> frozenset[str]:
        """Determine which domains the authenticated owner currently holds live read authorization for."""
        granted: set[str] = set()
        if _try_resolve_banking(self.db, self.owner_id, "read") is not None:
            granted.add(DOMAIN_BANKING)
        wealth_cert, legacy_fallback = _try_resolve_wealth(self.db, self.owner_id, "wealth.read")
        if wealth_cert is not None or (not settings.WEALTH_SCOPE_ENABLED and legacy_fallback is not None):
            granted.add(DOMAIN_WEALTH)
        return frozenset(granted)


@dataclass(frozen=True)
class AuthorizedIntelligenceScope:
    db: Session
    owner_id: UUID
    allowed_domains: frozenset[str]
    ledger_scope: CertifiedLedgerScope | None
    wealth_scope: CertifiedWealthScope | None

    def begin_write(self, required_domains: frozenset[str]) -> None:
        """Acquire SQLite write lock and re-validate every required domain live."""
        self.db.rollback()
        self.db.execute(text("BEGIN IMMEDIATE"))
        if DOMAIN_BANKING in required_domains:
            if _try_resolve_banking(self.db, self.owner_id, "governance.write") is None:
                self.db.rollback()
                raise HTTPException(403, detail={"code": "INTELLIGENCE_BANKING_SCOPE_DENIED"})
        if DOMAIN_WEALTH in required_domains:
            wealth_cert, legacy_fallback = _try_resolve_wealth(self.db, self.owner_id, "wealth.write")
            if settings.WEALTH_SCOPE_ENABLED:
                if wealth_cert is None:
                    self.db.rollback()
                    raise HTTPException(403, detail={"code": "WEALTH_SCOPE_UNAVAILABLE"})
            elif legacy_fallback is None:
                self.db.rollback()
                raise HTTPException(403, detail={"code": "INTELLIGENCE_WEALTH_SCOPE_DENIED"})


def require_intelligence_session(
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Verify authenticated single-tenant owner and yield a DB session for domain-exact checks.

    Only owner-scope initialization errors before ``yield`` are translated into
    403/503 responses. Any exception raised by the route handler after ``yield``
    rolls back the session and propagates unmodified (never masked as 403).
    """
    with SessionLocal() as db:
        try:
            db.execute(text("BEGIN"))
            SingleTenantUserScopeGuard().resolve(db, current_user.id)
        except HTTPException:
            db.rollback()
            raise
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(
                503,
                detail={"code": "INTELLIGENCE_STORAGE_UNAVAILABLE"},
            ) from None
        except Exception:
            db.rollback()
            raise HTTPException(
                403,
                detail={"code": "INTELLIGENCE_OWNER_REQUIRED"},
            ) from None

        try:
            yield IntelligenceSessionContext(db=db, owner_id=current_user.id)
        except Exception:
            db.rollback()
            raise
