"""Offline operator: python -m scripts.certify_local_ledger --help.

Never calls Pierre or changes SQLite. Stop the application before issuing or
revoking certificates. Review files contain local account identifiers/names;
keep them private. No password, API key or token is an argument or output.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hmac
import json
import os
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.application.services.local_ledger_scope import (
    CAPABILITIES, HEALTH_GOAL_BUDGET_READ, LedgerCertificate, LedgerScopeDenied, ReviewedAccount, ReviewedAccountCollision,
    collision_ids, validate_collision_reviews,
    connection_fingerprint, database_identity, fingerprint, inventory, read_certificate,
)
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.core.config import settings
from backend.database.url import sync_database_url
from backend.database.ledger_review_read_only import ledger_review_session
from backend.infrastructure.persistence.models.user import UserModel


def write_new(path: Path, value: object) -> None:
    # Exclusive create: never clobber an existing review/manifest/installation.
    with path.open("x", encoding="utf-8") as target:
        target.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
        target.flush()
        os.fsync(target.fileno())
    try:
        path.chmod(0o600)
    except OSError:
        pass  # Windows uses inherited directory ACLs; operator must restrict them.


def installation_path() -> Path:
    if not settings.LOCAL_LEDGER_INSTALLATION_FILE:
        raise ValueError("Configure LOCAL_LEDGER_INSTALLATION_FILE with a private absolute path")
    path = Path(settings.LOCAL_LEDGER_INSTALLATION_FILE)
    if not path.is_absolute():
        raise ValueError("Installation path must be absolute")
    return path


def reviewed_inventory(db: Session) -> dict:
    users = tuple(db.execute(select(UserModel.id)).scalars())
    if len(users) != 1:
        raise ValueError("Certification requires exactly one stored application user")
    owner = SingleTenantUserScopeGuard().resolve(db, UUID(str(users[0])))
    marker = json.loads(installation_path().read_text(encoding="utf-8"))
    return {
        "version": 1, "user_id": str(owner.user_id),
        "installation_id": str(UUID(marker["installation_id"])),
        "generation": str(UUID(marker["generation"])),
        "database_identity": database_identity(db),
        "connection_fingerprint": connection_fingerprint(),
        "inventory": inventory(db),
    }


class ReviewPreparation(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    version: Literal[1]
    prepared_at: datetime
    inventory_digest: str = Field(pattern=r'^[0-9a-f]{64}$')
    proof: str = Field(pattern=r'^[0-9a-f]{64}$')


def reviewed_facts(review: dict) -> dict:
    return {key: value for key, value in review.items() if key not in {
        'account_confirmations', 'connection_evidence', 'account_collision_confirmations', 'preparation'
    }}


def prepare_review(db: Session) -> dict:
    prepared_at = datetime.now(timezone.utc).isoformat()
    current = reviewed_inventory(db)
    review = dict(current)
    review['connection_evidence'] = 'PENDING OWNER REVIEW'
    review['account_confirmations'] = [
        {**account, 'evidence': 'PENDING OWNER REVIEW'} for account in current['inventory']['accounts']
    ]
    review['account_collision_confirmations'] = [
        {'external_id': key, 'relationship': 'PENDING OWNER REVIEW',
         'evidence': 'PENDING OWNER REVIEW', 'import_provider': None}
        for key in sorted(collision_ids({(a['provider'], a['external_id'])
                                        for a in current['inventory']['accounts']}))
    ]
    review['preparation'] = {
        'version': 1, 'prepared_at': prepared_at,
        'inventory_digest': fingerprint('local-ledger-review-v1', current),
        'proof': fingerprint('local-ledger-review-preparation-v1',
                             {'inventory': current, 'prepared_at': prepared_at}),
    }
    return review


def verify_prepared_review(review: dict) -> ReviewPreparation:
    """Verify draft provenance/facts independently of human declarations.

    This proof records preparation, never approval or permission to issue.
    Human evidence is checked separately against a freshly read inventory.
    """
    if not isinstance(review, dict):
        raise ValueError('A V1 review object is required')
    preparation = ReviewPreparation.model_validate(review.get('preparation'))
    current = reviewed_facts(review)
    if (set(current) != {'version', 'user_id', 'installation_id', 'generation',
                         'database_identity', 'connection_fingerprint', 'inventory'}
            or current['version'] != 1 or preparation.prepared_at.tzinfo is None
            or preparation.prepared_at > datetime.now(timezone.utc) + timedelta(seconds=60)
            or not hmac.compare_digest(preparation.inventory_digest, fingerprint('local-ledger-review-v1', current))
            or not hmac.compare_digest(preparation.proof, fingerprint('local-ledger-review-preparation-v1',
                {'inventory': current, 'prepared_at': review['preparation']['prepared_at']}))):
        raise ValueError('Review preparation integrity/provenance invalid')
    return preparation


def operational_health_anchor(db: Session, capabilities: set[str]) -> LedgerCertificate:
    if (not settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED or not settings.LOCAL_LEDGER_ENABLED
            or settings.ENVIRONMENT != 'development'
            or sqlite3.sqlite_version != '3.54.1' or capabilities != {HEALTH_GOAL_BUDGET_READ}):
        raise ValueError('Operational Health issuance is disabled or outside its explicit scope')
    target = settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE
    if not target or not Path(target).is_absolute() or Path(target).exists():
        raise ValueError('A new private Health certificate destination is required')
    if settings.LOCAL_LEDGER_CERTIFICATE_FILE and Path(target).resolve() == Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).resolve():
        raise ValueError('Pierre certificate must be preserved')
    anchor = read_certificate()
    if 'read' not in anchor.capabilities or anchor.database_identity != database_identity(db):
        raise LedgerScopeDenied('Existing certified binding is required')
    owner = SingleTenantUserScopeGuard().resolve(db, anchor.user_id)
    if not db.execute(select(UserModel.is_active).where(UserModel.id == owner.user_id)).scalar_one():
        raise LedgerScopeDenied('Active certified owner required')
    if (db.execute(text('PRAGMA query_only')).scalar_one() != 1
            or not db.connection().connection.driver_connection.in_transaction):
        raise ValueError('Operational Health issuance requires the consistent read-only operator session')
    return anchor


def issue_certificate(db: Session, review: dict, *, days: int, capabilities: set[str],
                      authorize_operational_health: bool = False) -> LedgerCertificate:
    anchor = None
    if HEALTH_GOAL_BUDGET_READ in capabilities:
        from backend.database.disposable import require_disposable_sqlite_url
        if settings.ENVIRONMENT != "development":
            raise ValueError("Health GOAL certification requires disposable development data")
        if capabilities != {HEALTH_GOAL_BUDGET_READ}:
            raise ValueError('Health certificates require their exclusive capability')
        if authorize_operational_health:
            anchor = operational_health_anchor(db, capabilities)
            verify_prepared_review(review)
        else:
            require_disposable_sqlite_url(db.get_bind().url, allow_memory=False)
    elif authorize_operational_health:
        raise ValueError('Operational Health authorization cannot grant Pierre capabilities')
    current = reviewed_inventory(db)
    reviewed = reviewed_facts(review)
    if 'preparation' in review:
        verify_prepared_review(review)
    if current != reviewed or not 1 <= days <= 30 or not capabilities or not capabilities <= CAPABILITIES:
        raise ValueError("Review is stale/inconsistent, lifetime invalid, or capabilities invalid")
    if anchor is not None and (
            current['user_id'] != str(anchor.user_id)
            or current['installation_id'] != str(anchor.installation_id)
            or current['generation'] != str(anchor.generation)
            or current['database_identity'] != anchor.database_identity
            or current['connection_fingerprint'] != anchor.connection_fingerprint
            or {(a['provider'], a['external_id']) for a in current['inventory']['accounts']}
                != {(a.provider, a.external_id) for a in anchor.accounts}):
        raise ValueError('Operational Health scope differs from its existing certified binding')
    confirmations = review.get("account_confirmations", [])
    connection_evidence = review.get("connection_evidence", "")
    if not isinstance(connection_evidence, str) or not connection_evidence.strip() or connection_evidence == "PENDING OWNER REVIEW":
        raise ValueError("Explicit connection review evidence is required")
    accounts = tuple(ReviewedAccount.model_validate(account) for account in confirmations)
    expected = current["inventory"]["accounts"]
    if ([{"provider": a.provider, "external_id": a.external_id, "name": a.name} for a in accounts] != expected
            or any(not a.evidence.strip() or a.evidence == "PENDING OWNER REVIEW" for a in accounts)):
        raise ValueError("Explicit evidence is required for every reviewed account")
    collisions = tuple(ReviewedAccountCollision.model_validate(c)
                       for c in review.get("account_collision_confirmations", []))
    validate_collision_reviews(accounts, collisions)
    if "import" in capabilities and any(c.import_provider is None for c in collisions):
        raise ValueError("Explicit connection import namespace is required for every collision")
    now = datetime.now(timezone.utc)
    return LedgerCertificate(
        version=1, certificate_id=uuid4(), installation_id=UUID(current["installation_id"]),
        generation=UUID(current["generation"]), user_id=UUID(current["user_id"]),
        database_identity=current["database_identity"], connection_id=uuid4(),
        connection_fingerprint=current["connection_fingerprint"], accounts=accounts,
        account_collision_confirmations=collisions,
        connection_evidence=connection_evidence,
        capabilities=frozenset(capabilities),
        reviewed_inventory_digest=fingerprint("local-ledger-review-v1", current),
        issued_at=now, expires_at=now + timedelta(days=days),
    )


def envelope(cert: LedgerCertificate) -> dict:
    payload = cert.model_dump(mode="json")
    return {"payload": payload, "signature": fingerprint("local-ledger-certificate-v1", payload)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "prepare", "verify-review", "certify", "revoke"))
    parser.add_argument("--review", type=Path)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--capability", action="append", choices=sorted(CAPABILITIES))
    parser.add_argument("--confirm-reviewed-accounts", action="store_true")
    parser.add_argument("--confirm-reviewed-connection", action="store_true")
    parser.add_argument('--authorize-operational-health-issuance', action='store_true',
                        help='Explicit operator confirmation after separately authorized operational Health issuance')
    args = parser.parse_args(argv)
    try:
        if args.authorize_operational_health_issuance and (
                args.action != 'certify' or set(args.capability or []) != {HEALTH_GOAL_BUDGET_READ}):
            raise ValueError('Explicit operational authorization is exclusive to Health certification')
        if settings.ENVIRONMENT != "development":
            raise ValueError("Personal-local certification is restricted to development")
        marker_path = installation_path()
        if args.action == "init":
            marker_path.parent.mkdir(parents=True, exist_ok=True)
            write_new(marker_path, {"installation_id": str(uuid4()), "generation": str(uuid4())})
        elif args.action == "revoke":
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            if set(marker) != {"installation_id", "generation"}:
                raise ValueError("Invalid installation marker")
            UUID(marker["installation_id"])
            UUID(marker["generation"])
            marker["generation"] = str(uuid4())
            replacement = marker_path.with_name(marker_path.name + "." + uuid4().hex + ".tmp")
            write_new(replacement, marker)
            os.replace(replacement, marker_path)
        elif args.action == 'verify-review':
            if args.review is None or not args.review.is_absolute():
                raise ValueError('--review requires a private absolute path')
            verify_prepared_review(json.loads(args.review.read_text(encoding='utf-8')))
        else:
            if args.review is None or not args.review.is_absolute():
                raise ValueError("--review requires a private absolute path")
            url = sync_database_url(settings.DATABASE_URL)
            if url.get_backend_name() != "sqlite" or not url.database:
                raise ValueError("An existing local SQLite database is required")
            from backend.database.disposable import require_disposable_sqlite_url
            anchor = None
            if args.action == 'prepare':
                try:
                    require_disposable_sqlite_url(url, allow_memory=False)
                except RuntimeError:
                    if sqlite3.sqlite_version != '3.54.1':
                        raise ValueError('Corrected operational review runtime required')
                    if HEALTH_GOAL_BUDGET_READ in (args.capability or []):
                        if (set(args.capability) != {HEALTH_GOAL_BUDGET_READ}
                                or not settings.LOCAL_LEDGER_ENABLED or settings.PLANNING_HEALTH_READ_ONLY_ENABLED):
                            raise ValueError('Operational Health review prerequisites not satisfied')
                        anchor = read_certificate()
            elif args.authorize_operational_health_issuance:
                if not settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED:
                    raise ValueError('Operational Health issuance is disabled')
                anchor = read_certificate()
            elif HEALTH_GOAL_BUDGET_READ in (args.capability or []):
                require_disposable_sqlite_url(url, allow_memory=False)
            with ledger_review_session(url, certificate=anchor) as db:
                if args.action == "prepare":
                    review = prepare_review(db)
                    if anchor is not None and (
                            review['user_id'] != str(anchor.user_id)
                            or review['installation_id'] != str(anchor.installation_id)
                            or review['generation'] != str(anchor.generation)
                            or review['connection_fingerprint'] != anchor.connection_fingerprint
                            or {(a['provider'], a['external_id']) for a in review['inventory']['accounts']}
                                != {(a.provider, a.external_id) for a in anchor.accounts}):
                        raise ValueError('Review differs from the current certified scope')
                    target = args.review
                    payload = review
                else:
                    if not args.confirm_reviewed_accounts or not args.confirm_reviewed_connection or not args.capability:
                        raise ValueError("Explicit account confirmation and capabilities are required")
                    cert = issue_certificate(db, json.loads(args.review.read_text(encoding="utf-8")),
                                             days=args.days, capabilities=set(args.capability),
                                             authorize_operational_health=args.authorize_operational_health_issuance)
                    selected = (settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE
                                if cert.capabilities == {HEALTH_GOAL_BUDGET_READ}
                                else settings.LOCAL_LEDGER_CERTIFICATE_FILE)
                    if not selected:
                        raise ValueError("Configure the certificate destination for this purpose")
                    target = Path(selected)
                    if not target.is_absolute():
                        raise ValueError("Certificate path must be absolute")
                    payload = envelope(cert)
            # Publish only after the read context has verified its final identity
            # and snapshot invariants and closed the source connection.
            write_new(target, payload)
            if args.action == 'prepare':
                persisted = json.loads(args.review.read_text(encoding='utf-8'))
                verify_prepared_review(persisted)
                if persisted != review:
                    raise ValueError('Persisted review differs from its snapshot')
        if args.action == 'prepare':
            print('REVIEW GENERATED AND VERIFIED / PENDING HUMAN CONFIRMATION. No certificate issued.')
        elif args.action == 'verify-review':
            print('Review preparation integrity verified. Human confirmation and current inventory remain separate checks.')
        else:
            print("Local certification procedure completed. No financial records were modified.")
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, LedgerScopeDenied, SQLAlchemyError):
        print("Certification refused. Check local configuration, inventory and explicit account evidence; no secrets are required.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
