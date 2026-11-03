"""Run the real HTTP app on disposable auth/audit stores, loopback only.

python -m backend.integrations.ai.planning_explanation_ui_demo [--audit-failure]
No existing database, .env, ledger certificate or provider configuration is edited.
"""

import argparse
import os
import secrets
import sys
from datetime import datetime, timezone
from uuid import UUID


def main():
    parser = argparse.ArgumentParser(description="Isolated Planning UI backend on 127.0.0.1:8082; fake only.")
    parser.add_argument("--audit-failure", action="store_true", help="Deliberately reject audit writes before fake dispatch.")
    args = parser.parse_args()
    if "backend.core.config" in sys.modules:
        raise RuntimeError("Start this demonstration in a fresh Python process")
    from backend.database.disposable import create_disposable_root, require_disposable_sqlite_path
    root = create_disposable_root()
    os.environ.update(DATABASE_URL="sqlite+aiosqlite:///" + (root.path / "demo-auth.sqlite").as_posix(),
        ENVIRONMENT="development", PLANNING_EXPLANATION_DEMO_ENABLED="true",
        LOCAL_LEDGER_ENABLED="false", YFINANCE_ENABLED="false", GEMINI_API_KEY="", OPENAI_API_KEY="",
        JWT_SECRET=secrets.token_hex(32))

    def protect_database(event, arguments):
        if event == "sqlite3.connect":
            require_disposable_sqlite_path(arguments[0])
    sys.addaudithook(protect_database)
    from backend.main import app
    from backend.database.engine import engine
    from backend.database.session import SessionLocal
    from backend.infrastructure.persistence.models.user import UserModel
    from backend.infrastructure.persistence.models.goal import GoalModel
    from backend.infrastructure.security.password_hasher import PasswordHasher
    from backend.domain.enums.user_role import UserRole
    # Fresh disposable auth user and an empty Goal list, not a migration/import.
    UserModel.__table__.create(engine)
    GoalModel.__table__.create(engine)
    with SessionLocal() as session:
        session.add(UserModel(id=UUID("11111111-1111-4111-8111-111111111111"),
            email="planning-demo@example.test", name="Planning Demo", role=UserRole.VIEWER,
            hashed_password=PasswordHasher().hash_password("PlanningDemoOnly-2026!"),
            is_active=True, is_verified=True, created_at=datetime.now(timezone.utc)))
        session.commit()
    from backend.api.dependencies.planning_explanation import get_planning_explanation_demo
    demo = get_planning_explanation_demo()
    if args.audit_failure:
        def refuse_write(connection):
            raise OSError("Deliberate disposable audit failure")
        demo.sink._commit = refuse_write
    print("DISPOSABLE PLANNING UI BACKEND; FAKE ONLY; OPERATIONAL DATABASE GUARDED", flush=True)
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8082, log_level="warning")


if __name__ == "__main__":
    main()
