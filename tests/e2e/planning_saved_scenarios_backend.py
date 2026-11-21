"""Run the real app for the saved scenarios browser test, with disposable SQLite."""
import os
import secrets
import socket
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from pydantic_settings import BaseSettings


def main():
    from backend.database.disposable import create_disposable_root, require_disposable_sqlite_path

    evidence = Path(os.environ["SAVED_SCENARIOS_E2E_ROOT"])
    root = create_disposable_root()
    original = BaseSettings.__init__

    def isolated(self, *args, **kwargs):
        original(self, *args, **{**kwargs, "_env_file": None})

    BaseSettings.__init__ = isolated
    for key in tuple(os.environ):
        if key.startswith(("GOOGLE_", "GEMINI_", "OPENAI_")):
            os.environ.pop(key)
    os.environ.update(
        DATABASE_URL="sqlite+aiosqlite:///" + (root.path / "synthetic-planning.sqlite").as_posix(),
        JWT_SECRET=secrets.token_hex(32), ENVIRONMENT="development", YFINANCE_ENABLED="false",
        LOCAL_LEDGER_ENABLED="false", PLANNING_HEALTH_READ_ONLY_ENABLED="false",
        PLANNING_EXPLANATION_DEMO_ENABLED="false", PLANNING_GEMINI_LAB_ENABLED="false",
        PLANNING_COMPARISON_DEMO_ENABLED="false",
    )
    wakeup = threading.local()
    original_pair = socket.socketpair

    def local_pair(*args, **kwargs):
        wakeup.active = True
        try:
            return original_pair(*args, **kwargs)
        finally:
            wakeup.active = False

    socket.socketpair = local_pair

    def guard(event, args):
        if event == "sqlite3.connect":
            require_disposable_sqlite_path(args[0])
        if event == "socket.connect" and getattr(wakeup, "active", False) and args[1][0] == "127.0.0.1":
            return
        if event in {"socket.connect", "socket.getaddrinfo"}:
            raise RuntimeError("External transport prohibited during the saved scenarios demo.")

    sys.addaudithook(guard)
    import json
    import uvicorn
    from alembic import command
    from alembic.config import Config
    from backend.database.engine import engine
    from backend.database.session import SessionLocal
    from backend.domain.enums.user_role import UserRole
    from backend.infrastructure.persistence.models.goal import GoalModel
    from backend.infrastructure.persistence.models.user import UserModel
    from backend.infrastructure.security.password_hasher import PasswordHasher
    from backend.main import app

    UserModel.__table__.create(engine)
    GoalModel.__table__.create(engine)
    config = Config("alembic.ini")
    command.stamp(config, "b7e2d1a4c9f3")
    command.upgrade(config, "6fd2e1b4a9c7")

    email = "saved-scenarios@example.test"
    password = secrets.token_urlsafe(24)
    with SessionLocal() as session:
        session.add(UserModel(id=uuid4(), email=email, name="Identidade sintética",
            hashed_password=PasswordHasher().hash_password(password), role=UserRole.VIEWER,
            is_active=True, is_verified=True, created_at=datetime.now(timezone.utc)))
        session.commit()
    with (evidence / "saved-scenarios-auth.json").open("x", encoding="utf-8") as stream:
        json.dump({"email": email, "password": password}, stream)
    uvicorn.run(app, host="127.0.0.1", port=8097, access_log=False)


if __name__ == "__main__":
    main()
