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
    parser.add_argument("--gemini-lab-mock", choices=("approved", "rejected", "audit"), help="Existing Gemini SDK over MockTransport; zero network.")
    args = parser.parse_args()
    if "backend.core.config" in sys.modules:
        raise RuntimeError("Start this demonstration in a fresh Python process")
    demo_password = os.environ.get("FIN_SYNTHETIC_DEMO_PASSWORD")
    if not demo_password or not 16 <= len(demo_password.encode("utf-8")) <= 72:
        raise RuntimeError("Set a 16-72 byte FIN_SYNTHETIC_DEMO_PASSWORD for this disposable demo")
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
            hashed_password=PasswordHasher().hash_password(demo_password),
            is_active=True, is_verified=True, created_at=datetime.now(timezone.utc)))
        session.commit()
    from backend.api.dependencies.planning_explanation import get_planning_explanation_demo
    demo = get_planning_explanation_demo()
    if args.gemini_lab_mock:
        import json
        import httpx
        from datetime import timedelta
        from backend.core.config import settings
        from backend.api.dependencies import planning_gemini_lab as lab_dependencies
        from backend.integrations.ai.planning_gemini_lab import GeminiPlanningLab, MODEL, provision_synthetic_journal
        from backend.integrations.ai.gemini_provider import GeminiAIProvider
        from backend.integrations.ai.ollama_synthetic_demo import FACTS, COMPACT_SENTENCES, SOURCE_ID
        from backend.integrations.ai.audit_demo import write_synthetic_private_configuration
        private = root.path / "audit-private.json"
        write_synthetic_private_configuration(private)
        provision_synthetic_journal(root.path)
        async def wire(request):
            if request.method == "GET":
                return httpx.Response(200, json={"models": [{"name": MODEL, "version": "1", "inputTokenLimit": 10000, "outputTokenLimit": 1024, "supportedGenerationMethods": ["generateContent"]}]})
            output = {**FACTS, "explanation": list(COMPACT_SENTENCES)}
            if args.gemini_lab_mock == "rejected": output["initial_wealth"] = "99999.00"
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps({"output": output, "source_reference_ids": [SOURCE_ID]})}]}, "finishReason": "STOP"}], "modelVersion": "gemini-3.5-flash-lite-mock", "usageMetadata": {"promptTokenCount": 80, "candidatesTokenCount": 120, "totalTokenCount": 200}})
        lab = GeminiPlanningLab(provider_factory=lambda: GeminiAIProvider(api_key="synthetic-test-only",
            transport=httpx.MockTransport(wire), structured_model_ids=frozenset({MODEL})),
            audit_configuration=private, directory=root.path, allowed_users=["11111111-1111-4111-8111-111111111111"],
            expires_at=datetime.now(timezone.utc)+timedelta(minutes=30))
        settings.PLANNING_GEMINI_LAB_ENABLED = True
        settings.PLANNING_GEMINI_LAB_PRIVATE_FILE = "mock-only-private-configuration"
        lab_dependencies._instance = lambda path: lab
        if args.gemini_lab_mock == "audit":
            from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
            def reject_commit(self, connection): raise OSError("Synthetic audit failure")
            SQLiteDemoAuditSink._commit = reject_commit
    if args.audit_failure:
        def refuse_write(connection):
            raise OSError("Deliberate disposable audit failure")
        demo.sink._commit = refuse_write
    print("DISPOSABLE PLANNING UI BACKEND; FAKE ONLY; OPERATIONAL DATABASE GUARDED", flush=True)
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8082, log_level="warning")


if __name__ == "__main__":
    main()
