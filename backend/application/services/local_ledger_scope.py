"""Revocable personal-local certification; not general multi-user ownership.

No import-time I/O, schema creation, provider calls or automatic certification.
The offline operator signs a reviewed inventory. JWT remains the auth owner.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.core.config import settings
from backend.domains.pierre.models import Account, Category, GovernanceAuditLog, Transaction

HEALTH_GOAL_BUDGET_READ = "health.goal_budget.read"
CAPABILITIES = frozenset({"read", "import", "governance.write", "history", HEALTH_GOAL_BUDGET_READ})
PIERRE_NAMESPACES = frozenset({"pierre", "PIERRE"})
DENIED = "Legacy financial scope unavailable: ownership is not certified"


class LedgerScopeDenied(Exception):
    """Safe denial without credentials, SQL or financial payloads."""


class ReviewedAccountMonetaryAuthority(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    source: Literal["OWNER_REVIEWED_STATEMENT"]
    account_amount_semantics: Literal["TRANSACTION_PRINCIPAL_EXCLUDING_SEPARATE_TAX"]
    evidence: str = Field(min_length=1, max_length=500)

    @field_validator("evidence")
    @classmethod
    def require_review(cls, value: str) -> str:
        if value == "PENDING OWNER REVIEW":
            raise ValueError("Explicit monetary evidence is required")
        return value


class ReviewedAccount(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    provider: Literal["pierre", "PIERRE"]
    external_id: str = Field(min_length=1)
    name: str
    evidence: str = Field(min_length=1, max_length=500)
    monetary_authority: ReviewedAccountMonetaryAuthority | None = None


class ReviewedAccountCollision(BaseModel):
    """Owner decision for both exact namespaces sharing this external ID.

    Equivalence never merges keys. Import routing is a separate, explicit
    binding of this connection's unqualified account_id to one stored key.
    """
    model_config = ConfigDict(extra="forbid", frozen=True)
    external_id: str = Field(min_length=1)
    relationship: Literal["SAME_FINANCIAL_ACCOUNT", "DISTINCT_FINANCIAL_ACCOUNTS"]
    evidence: str = Field(min_length=1, max_length=500)
    import_provider: Literal["pierre", "PIERRE"] | None = None


def collision_ids(keys: set[tuple[str, str]]) -> set[str]:
    return {i for _, i in keys if sum(other == i for _, other in keys) > 1}


def validate_collision_reviews(accounts, collisions) -> None:
    keys = {(a.provider, a.external_id) for a in accounts}
    if (len({c.external_id for c in collisions}) != len(collisions)
            or {c.external_id for c in collisions} != collision_ids(keys)
            or any(not c.evidence.strip() or c.evidence.strip() == "PENDING OWNER REVIEW"
                   or (c.import_provider is not None and (c.import_provider, c.external_id) not in keys)
                   for c in collisions)):
        raise ValueError("Explicit relationship evidence is required for every account collision")


class LedgerCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal[1]
    certificate_id: UUID
    installation_id: UUID
    generation: UUID
    user_id: UUID
    database_identity: str
    connection_id: UUID
    connection_fingerprint: str
    connection_evidence: str = Field(min_length=1, max_length=500)
    accounts: tuple[ReviewedAccount, ...]
    # Additive V1 field: existing certificates without collisions stay valid.
    account_collision_confirmations: tuple[ReviewedAccountCollision, ...] = ()
    capabilities: frozenset[str]
    reviewed_inventory_digest: str
    issued_at: datetime
    expires_at: datetime
    revoked: bool = False


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def fingerprint(purpose: str, value: object) -> str:
    return hmac.new(settings.JWT_SECRET.encode(), purpose.encode() + b"\0" + canonical(value), "sha256").hexdigest()


def connection_fingerprint() -> str:
    if not settings.PIERRE_API_KEY:
        raise LedgerScopeDenied(DENIED)
    return fingerprint("local-ledger-connection-v1", settings.PIERRE_API_KEY)


def configured_path(value: str | None) -> Path:
    if not value or not Path(value).is_absolute():
        raise LedgerScopeDenied(DENIED)
    return Path(value).resolve(strict=True)


def database_identity(db: Session) -> str:
    url = db.get_bind().url
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise LedgerScopeDenied(DENIED)
    path = Path(url.database).resolve(strict=True)
    stat = path.stat()
    if not stat.st_ino:
        raise LedgerScopeDenied(DENIED)
    return fingerprint("local-ledger-database-v1", [str(path), stat.st_dev, stat.st_ino])


def inventory(db: Session) -> dict:
    """Certify the complete Pierre-only universe, never hide unknown rows.

    No amounts or transaction descriptions leave the database in this inventory.
    """
    accounts = db.execute(select(Account.provider, Account.external_id, Account.name)).all()
    keys = {(p, i) for p, i, _ in accounts}
    if not keys or len(keys) != len(accounts) or any(p not in PIERRE_NAMESPACES or not i for p, i in keys):
        raise LedgerScopeDenied(DENIED)
    transactions = db.execute(select(Transaction.provider, Transaction.external_id,
                                     Transaction.account_provider, Transaction.account_external_id)).all()
    tx_keys = {(p, i) for p, i, _, _ in transactions}
    if (any(p not in PIERRE_NAMESPACES or not i or (ap, ai) not in keys for p, i, ap, ai in transactions)
            or len({i for _, i in tx_keys}) != len(tx_keys)):
        raise LedgerScopeDenied(DENIED)
    categories = db.execute(select(Category.provider, Category.name)).all()
    own_keys = {name for provider, name in categories if provider == "finanalytics"}
    if own_keys:
        if db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owned_categories'")).first() is None:
            raise LedgerScopeDenied(DENIED)
        registered = set(db.execute(text("SELECT category_name FROM owned_categories "
                                         "WHERE category_provider='finanalytics'")).scalars())
        if own_keys != registered:
            raise LedgerScopeDenied(DENIED)
    if any(p not in PIERRE_NAMESPACES and p != "finanalytics" for p, _ in categories):
        raise LedgerScopeDenied(DENIED)
    audits = db.execute(select(GovernanceAuditLog.id, GovernanceAuditLog.provider,
                              GovernanceAuditLog.external_id)).all()
    if any((p, i) not in tx_keys for _, p, i in audits):
        raise LedgerScopeDenied(DENIED)
    return {
        "accounts": [{"provider": p, "external_id": i, "name": n} for p, i, n in sorted(accounts)],
        "transaction_count": len(transactions), "audit_count": len(audits),
        "legacy_identity_digest": sha256(canonical({
            "transactions": sorted(tuple(r) for r in transactions),
            "categories": sorted(tuple(r) for r in categories if r[0] in PIERRE_NAMESPACES),
            "audits": sorted(tuple(r) for r in audits),
        })).hexdigest(),
    }


def verify_runtime_scope(db: Session, cert: LedgerCertificate) -> None:
    """Recheck the certified universe in SQL without constructing the offline digest.

    This runs in the caller's read transaction (or under BEGIN IMMEDIATE for a
    mutation). Certificate expiry, revocation, signature and database identity
    remain checked by ``read_certificate`` and ``resolve_scope`` on every call.
    """
    # ADR-031 certifies the composite account identity. Provider-supplied RAW
    # display metadata may change during an otherwise authorized import.
    stored = db.execute(select(Account.provider, Account.external_id)).all()
    accounts = set(stored)
    if (not accounts or len(accounts) != len(stored)
            or accounts != {(account.provider, account.external_id)
                            for account in cert.accounts}):
        raise LedgerScopeDenied(DENIED)
    own_table = db.execute(text(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='owned_categories'"
    )).first() is not None
    invalid = db.execute(text("""
        SELECT 1 WHERE
        EXISTS (SELECT 1 FROM transactions t WHERE
          t.provider NOT IN ('pierre','PIERRE') OR t.external_id IS NULL OR t.external_id = ''
          OR NOT EXISTS (SELECT 1 FROM accounts a WHERE a.provider=t.account_provider
                         AND a.external_id=t.account_external_id))
        OR EXISTS (SELECT 1 FROM transactions t GROUP BY t.external_id
                   HAVING COUNT(DISTINCT t.provider) > 1)
        OR EXISTS (SELECT 1 FROM categories c WHERE c.provider NOT IN
                   ('pierre','PIERRE','finanalytics'))
        OR EXISTS (SELECT 1 FROM governance_audit_log g WHERE NOT EXISTS
                   (SELECT 1 FROM transactions t WHERE t.provider=g.provider
                    AND t.external_id=g.external_id))
    """)).first()
    if invalid is not None:
        raise LedgerScopeDenied(DENIED)
    if not own_table:
        if db.execute(text("SELECT 1 FROM categories WHERE provider='finanalytics' LIMIT 1")).first():
            raise LedgerScopeDenied(DENIED)
        return
    own_mismatch = db.execute(text("""
        SELECT 1 WHERE
        EXISTS (SELECT 1 FROM categories c WHERE c.provider='finanalytics'
                AND NOT EXISTS (SELECT 1 FROM owned_categories o WHERE
                                o.category_provider='finanalytics' AND o.category_name=c.name))
        OR EXISTS (SELECT 1 FROM owned_categories o WHERE o.category_provider='finanalytics'
                AND NOT EXISTS (SELECT 1 FROM categories c WHERE
                                c.provider='finanalytics' AND c.name=o.category_name))
    """)).first()
    if own_mismatch is not None:
        raise LedgerScopeDenied(DENIED)


def read_certificate(capability: str | None = None) -> LedgerCertificate:
    try:
        if capability is not None and capability not in CAPABILITIES:
            raise LedgerScopeDenied(DENIED)
        selected = (settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE
                    if capability == HEALTH_GOAL_BUDGET_READ else settings.LOCAL_LEDGER_CERTIFICATE_FILE)
        if (capability == HEALTH_GOAL_BUDGET_READ and settings.LOCAL_LEDGER_CERTIFICATE_FILE
                and (Path(selected).resolve() == Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).resolve()
                     or (Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).exists()
                         and Path(selected).samefile(settings.LOCAL_LEDGER_CERTIFICATE_FILE)))):
            raise LedgerScopeDenied(DENIED)
        envelope = json.loads(configured_path(selected).read_text(encoding="utf-8"))
        if set(envelope) != {"payload", "signature"} or not hmac.compare_digest(
            envelope["signature"], fingerprint("local-ledger-certificate-v1", envelope["payload"])
        ):
            raise LedgerScopeDenied(DENIED)
        cert = LedgerCertificate.model_validate(envelope["payload"])
        if capability is not None and capability not in cert.capabilities:
            raise LedgerScopeDenied(DENIED)
        if capability == HEALTH_GOAL_BUDGET_READ and cert.capabilities != {HEALTH_GOAL_BUDGET_READ}:
            raise LedgerScopeDenied(DENIED)
        validate_collision_reviews(cert.accounts, cert.account_collision_confirmations)
        if "import" in cert.capabilities and any(c.import_provider is None for c in cert.account_collision_confirmations):
            raise LedgerScopeDenied(DENIED)
        installation = json.loads(configured_path(settings.LOCAL_LEDGER_INSTALLATION_FILE).read_text(encoding="utf-8"))
        now = datetime.now(timezone.utc)
        if (cert.revoked or cert.issued_at.tzinfo is None or cert.expires_at.tzinfo is None
                or not cert.issued_at <= now < cert.expires_at
                or str(cert.installation_id) != installation["installation_id"]
                or str(cert.generation) != installation["generation"]
                or not cert.capabilities <= CAPABILITIES or not cert.accounts
                or any(not a.evidence.strip() or a.evidence == "PENDING OWNER REVIEW" for a in cert.accounts)
                or not cert.connection_evidence.strip() or cert.connection_evidence == "PENDING OWNER REVIEW"
                or len({(a.provider, a.external_id) for a in cert.accounts}) != len(cert.accounts)
                or not hmac.compare_digest(cert.connection_fingerprint, connection_fingerprint())):
            raise LedgerScopeDenied(DENIED)
        return cert
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise LedgerScopeDenied(DENIED) from error


def resolve_scope(db: Session, user_id: UUID, capability: str) -> LedgerCertificate:
    authorization = None
    if (not settings.LOCAL_LEDGER_ENABLED or settings.ENVIRONMENT != "development"
            or capability not in CAPABILITIES):
        raise LedgerScopeDenied(DENIED)
    if capability == HEALTH_GOAL_BUDGET_READ:
        # A flag alone cannot widen the disposable boundary.
        from backend.database.disposable import require_disposable_sqlite_url
        try:
            authorization = getattr(db, 'info', {}).get('health_operational_session')
            if authorization is None:
                require_disposable_sqlite_url(db.get_bind().url, allow_memory=False)
            else:
                from backend.application.services.health_operational_session import HealthOperationalSession
                if not isinstance(authorization, HealthOperationalSession):
                    raise RuntimeError('Invalid Health authorization')
                authorization.validate(db.get_bind().url)
        except RuntimeError:
            raise LedgerScopeDenied(DENIED) from None
    cert = read_certificate(capability)
    if authorization is not None and cert != authorization.certificate:
        raise LedgerScopeDenied(DENIED)
    try:
        owner = SingleTenantUserScopeGuard().resolve(db, user_id)
    except Exception as error:
        # The existing guard owns UUID/count checks; do not invent another one.
        raise LedgerScopeDenied(DENIED) from error
    if owner.user_id != cert.user_id or capability not in cert.capabilities:
        raise LedgerScopeDenied(DENIED)
    if cert.database_identity != database_identity(db):
        raise LedgerScopeDenied(DENIED)
    verify_runtime_scope(db, cert)
    return cert


def resolve_ledger_money(db: Session, user_id: UUID):
    """Opt in only for an authenticated, currently certified local ledger."""
    from backend.domains.pierre.monetary import LedgerMoneyResolver

    try:
        certificate = resolve_scope(db, user_id, "read")
    except LedgerScopeDenied:
        return LedgerMoneyResolver()
    return LedgerMoneyResolver(certificate.accounts)


@dataclass(frozen=True)
class CertifiedLedgerScope:
    db: Session
    certificate: LedgerCertificate

    def revalidate(self, capability: str) -> LedgerCertificate:
        cert = resolve_scope(self.db, self.certificate.user_id, capability)
        if cert != self.certificate:
            raise LedgerScopeDenied(DENIED)
        return cert

    def begin_write(self, capability: str) -> None:
        # Recheck under SQLite's writer lock. Provider I/O happens before this.
        self.db.rollback()
        self.db.execute(text("BEGIN IMMEDIATE"))
        self.revalidate(capability)
