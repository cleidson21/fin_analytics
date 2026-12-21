"""Independent, revocable personal Wealth authorization; no Pierre credential."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hmac
import json
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import distinct, func, select, text
from sqlalchemy.orm import Session

from backend.application.services.local_ledger_scope import database_identity, fingerprint
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.core.config import settings
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.domain.enums.provider_type import ProviderType


CAPABILITIES = frozenset({"wealth.read", "wealth.import", "wealth.write"})
DENIED = "Wealth scope unavailable: ownership is not certified"


class WealthScopeDenied(Exception):
    pass


class WealthCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    version: int = Field(ge=1, le=1)
    certificate_id: UUID
    installation_id: UUID
    generation: UUID
    owner_id: UUID
    database_identity: str
    account_id: str = Field(min_length=1, max_length=160)
    account_evidence: str = Field(min_length=1, max_length=500)
    capabilities: frozenset[str]
    issued_at: datetime
    expires_at: datetime
    revoked: bool = False


def _private_json(path_value: str | None) -> dict:
    if not path_value or not Path(path_value).is_absolute():
        raise WealthScopeDenied(DENIED)
    path = Path(path_value).resolve(strict=True)
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise WealthScopeDenied(DENIED)
    return value


def read_wealth_certificate(capability: str) -> WealthCertificate:
    try:
        if capability not in CAPABILITIES:
            raise WealthScopeDenied(DENIED)
        envelope = _private_json(settings.WEALTH_SCOPE_CERTIFICATE_FILE)
        if set(envelope) != {"payload", "signature"}:
            raise WealthScopeDenied(DENIED)
        expected = fingerprint("wealth-scope-certificate-v1", envelope["payload"])
        if not isinstance(envelope["signature"], str) or not hmac.compare_digest(expected, envelope["signature"]):
            raise WealthScopeDenied(DENIED)
        cert = WealthCertificate.model_validate(envelope["payload"])
        installation = _private_json(settings.WEALTH_SCOPE_INSTALLATION_FILE)
        now = datetime.now(timezone.utc)
        if (cert.revoked or cert.issued_at.tzinfo is None or cert.expires_at.tzinfo is None
                or not cert.issued_at <= now < cert.expires_at
                or cert.capabilities - CAPABILITIES or capability not in cert.capabilities
                or not cert.account_evidence.strip() or cert.account_evidence == "PENDING OWNER REVIEW"
                or str(cert.installation_id) != installation.get("installation_id")
                or str(cert.generation) != installation.get("generation")):
            raise WealthScopeDenied(DENIED)
        return cert
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise WealthScopeDenied(DENIED) from error


def verify_wealth_universe(db: Session, owner_id: UUID, account_id: str) -> None:
    """The entire legacy Wealth fact and run universe must belong to one account."""
    try:
        for model in (PortfolioSnapshotModel, PositionSnapshotModel, IncomeEventModel):
            accounts = set(db.execute(select(distinct(model.account_id))).scalars())
            if accounts - {account_id}:
                raise WealthScopeDenied(DENIED)
        wealth_runs = db.execute(select(SyncLogModel.user_id, SyncLogModel.status,
                                        func.json_extract(SyncLogModel.provider_metadata,
                                                          "$.confirmed_account_id")).where(
            SyncLogModel.provider.in_((ProviderType.MYPROFIT_ATIVOS,
                                       ProviderType.MYPROFIT_EVOLUCAO,
                                       ProviderType.MYPROFIT_PROVENTOS)),
        )).all()
        for run_owner, status, confirmed_account in wealth_runs:
            if UUID(str(run_owner)) != owner_id:
                raise WealthScopeDenied(DENIED)
            if (status in (SyncStatus.SUCCESS, SyncStatus.PARTIAL)
                    and confirmed_account and confirmed_account != account_id):
                raise WealthScopeDenied(DENIED)
        if db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' "
                           "AND name='portfolio_evolution_revisions'")).first():
            foreign = db.execute(text("SELECT 1 FROM portfolio_evolution_revisions "
                "WHERE owner_id != :owner OR account_id != :account LIMIT 1"),
                {"owner": owner_id.hex, "account": account_id}).first()
            if foreign:
                raise WealthScopeDenied(DENIED)
        for table in ("myprofit_evolution_evidence_bindings", "portfolio_evolution_baseline_rows"):
            if db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:table"),
                          {"table": table}).first():
                foreign = db.execute(text(f"SELECT 1 FROM {table} "
                    "WHERE owner_id != :owner OR account_id != :account LIMIT 1"),
                    {"owner": owner_id.hex, "account": account_id}).first()
                if foreign:
                    raise WealthScopeDenied(DENIED)
    except WealthScopeDenied:
        raise
    except Exception as error:
        raise WealthScopeDenied(DENIED) from error


def resolve_wealth_scope(db: Session, owner_id: UUID, capability: str) -> WealthCertificate:
    cert = read_wealth_certificate(capability)
    try:
        owner = SingleTenantUserScopeGuard().resolve(db, owner_id)
        if owner.user_id != cert.owner_id or not hmac.compare_digest(
                cert.database_identity, database_identity(db)):
            raise WealthScopeDenied(DENIED)
        verify_wealth_universe(db, cert.owner_id, cert.account_id)
        return cert
    except WealthScopeDenied:
        raise
    except Exception as error:
        raise WealthScopeDenied(DENIED) from error


@dataclass(frozen=True)
class CertifiedWealthScope:
    db: Session
    certificate: WealthCertificate

    def revalidate(self, capability: str) -> WealthCertificate:
        current = resolve_wealth_scope(self.db, self.certificate.owner_id, capability)
        if current != self.certificate:
            raise WealthScopeDenied(DENIED)
        return current

    def begin_write(self, capability: str = "wealth.write") -> None:
        self.db.rollback()
        self.db.execute(text("BEGIN IMMEDIATE"))
        self.revalidate(capability)
