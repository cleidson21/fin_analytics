"""Offline Wealth scope provisioning. Never called by the application.

Example: python scripts/certify_wealth_scope.py --database-url sqlite:///... \
  --owner-id UUID --account-id reviewed-id --evidence 'owner reviewed portfolio' \
  --installation-file PRIVATE --certificate-file PRIVATE --days 30
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.application.services.local_ledger_scope import database_identity, fingerprint
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.application.services.wealth_scope import CAPABILITIES, verify_wealth_universe


def main() -> None:
    parser = argparse.ArgumentParser(description="Issue private, revocable Wealth scope evidence")
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--owner-id", type=UUID, required=True)
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--installation-file", type=Path, required=True)
    parser.add_argument("--certificate-file", type=Path, required=True)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--capability", action="append", required=True,
                        choices=sorted(CAPABILITIES))
    args = parser.parse_args()
    if not args.database_url.startswith("sqlite:///") or not 1 <= args.days <= 90:
        parser.error("File-backed SQLite and 1-90 days are required")
    if not args.account_id.strip() or len(args.account_id) > 160 or not args.evidence.strip():
        parser.error("Reviewed owner account and evidence are required")
    repository = Path(__file__).resolve().parents[1]
    for path in (args.installation_file, args.certificate_file):
        if (not path.is_absolute() or path.exists() or not path.parent.is_dir()
                or path.resolve().is_relative_to(repository)):
            parser.error("Private output paths must be absolute, new, and outside the repository")
    engine = create_engine(args.database_url)
    with Session(engine) as db:
        SingleTenantUserScopeGuard().resolve(db, args.owner_id)
        verify_wealth_universe(db, args.owner_id, args.account_id)
        identity = database_identity(db)
    now = datetime.now(timezone.utc)
    installation = {"installation_id": str(uuid4()), "generation": str(uuid4())}
    payload = {"version": 1, "certificate_id": str(uuid4()), **installation,
               "owner_id": str(args.owner_id), "database_identity": identity,
               "account_id": args.account_id, "account_evidence": args.evidence,
               "capabilities": sorted(set(args.capability)), "issued_at": now.isoformat(),
               "expires_at": (now + timedelta(days=args.days)).isoformat(), "revoked": False}
    envelope = {"payload": payload,
                "signature": fingerprint("wealth-scope-certificate-v1", payload)}
    with args.installation_file.open("x", encoding="utf-8") as target:
        json.dump(installation, target, indent=2)
    with args.certificate_file.open("x", encoding="utf-8") as target:
        json.dump(envelope, target, indent=2)
    print("Private Wealth scope issued. Configure WEALTH_SCOPE_INSTALLATION_FILE and "
          "WEALTH_SCOPE_CERTIFICATE_FILE explicitly; protect both files outside Git.")


if __name__ == "__main__":
    main()
