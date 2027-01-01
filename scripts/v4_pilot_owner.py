"""Local bootstrap used by the authorized V4 Nubank pilot launcher."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from backend.domains.v4_ledger.pluggy_credentials import (
        _require_private_windows_acl,
        _require_unredirected_path,
        default_pluggy_credential_path,
    )

    private_dir = default_pluggy_credential_path().parent.parent / "pilot"
    action = sys.argv[1]
    for path in (private_dir, private_dir / "nubank.sqlite"):
        _require_unredirected_path(path)
    if private_dir.resolve().is_relative_to(ROOT):
        raise ValueError("The V4 private directory must be outside the worktree.")

    if action == "prepare":
        private_dir.mkdir(parents=True, exist_ok=True)
        _require_private_windows_acl(private_dir, configure_directory=True)
    else:
        _require_private_windows_acl(private_dir)
    os.chdir(private_dir)
    # V4 session is explicit. The legacy global configuration is inert and uses the same isolated file.
    path = private_dir / "nubank.sqlite"
    os.environ["V4_DATABASE_URL"] = f"sqlite:///{path.as_posix()}"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{path.as_posix()}"

    if action == "serve":
        import uvicorn

        uvicorn.run("backend.v4_main:app", host="127.0.0.1", port=8101, access_log=False)
        return 0

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from backend.domain.enums.user_role import UserRole
    from backend.domains.v4_ledger.authorization import grant_v4_owner_authorization
    from backend.domains.v4_ledger.models import V4OwnerAuthorizationModel
    from backend.domains.v4_ledger.schema import init_v4_database
    from backend.domains.v4_ledger.service import require_v4_ledger_mode
    from backend.domains.v4_ledger.session import create_v4_sync_engine, verify_configured_v4_database
    from backend.infrastructure.persistence.models.user import UserModel
    from backend.infrastructure.security.password_hasher import PasswordHasher

    if action == "prepare":
        init_v4_database(path)
        _require_private_windows_acl(path)
    else:
        verify_configured_v4_database()
    engine = create_v4_sync_engine()
    try:
        with Session(engine) as db:
            if action == "close":
                grant = db.get(V4OwnerAuthorizationModel, sys.argv[2])
                if grant is not None:
                    grant.state = "REVOKED"
                    grant.revoked_at = datetime.now(timezone.utc).isoformat()
                    db.commit()
                return 0

            data = json.load(sys.stdin)
            email = data["email"].strip().lower()
            password = data["password"]
            if len(email) > 254 or "@" not in email or not 12 <= len(password.encode("utf-8")) <= 72:
                raise ValueError("Invalid local user input.")
            if db.connection().dialect.name == "sqlite":
                db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            user = db.scalar(select(UserModel).where(UserModel.email == email))
            if user is None:
                if db.scalar(select(UserModel.id).limit(1)) is not None:
                    raise ValueError("Choose the existing local pilot holder.")
                user = UserModel(
                    id=uuid4(), email=email, name="Titular V4", role=UserRole.VIEWER,
                    hashed_password=PasswordHasher().hash_password(password),
                    is_active=True, is_verified=True,
                    created_at=datetime.now(timezone.utc),
                )
                db.add(user)
                db.flush()
            elif not user.is_active or not PasswordHasher().verify_password(password, user.hashed_password):
                raise ValueError("Local holder verification failed.")
            require_v4_ledger_mode(db, owner_id=user.id.hex, live=True)
            grant = grant_v4_owner_authorization(
                db, owner_id=user.id.hex, capabilities=("read", "classify", "sync_live_read"),
                valid_until=(datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            )
            result = {"owner_id": user.id.hex, "authorization_id": grant.id}
            db.commit()
            print(json.dumps(result))
            return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, Exception):
        print("V4_PILOT_LOCAL_STEP_FAILED", file=sys.stderr)
        raise SystemExit(1)
