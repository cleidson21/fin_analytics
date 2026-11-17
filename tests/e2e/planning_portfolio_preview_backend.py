"""Disposable loopback fixture for the R6 preview UI, using the real resolver."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import threading
from uuid import UUID, uuid4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8092)
    args = parser.parse_args()
    if not args.evidence.is_dir():
        raise RuntimeError("An exclusive task evidence directory is required")
    from pydantic_settings import BaseSettings
    original = BaseSettings.__init__

    def isolated_settings(self, *values, **options):
        options['_env_file'] = None
        original(self, *values, **options)
    BaseSettings.__init__ = isolated_settings
    for name in tuple(os.environ):
        if name.startswith(("GOOGLE_", "GEMINI_", "OPENAI_")):
            os.environ.pop(name)
    from backend.database.disposable import create_disposable_root, require_disposable_sqlite_path
    root = create_disposable_root()
    descriptor = root.export()
    with (args.evidence / ("e2e-root-" + uuid4().hex + ".json")).open('x', encoding='utf-8') as stream:
        json.dump({"descriptor": descriptor, "path": str(root.path),
                   "marker_sha256": hashlib.sha256((root.path / '.finanalytics-disposable-root.json').read_bytes()).hexdigest()}, stream)
    os.environ.update(DATABASE_URL='sqlite+aiosqlite:///' + (root.path / 'preview.sqlite').as_posix(),
        ENVIRONMENT='development', JWT_SECRET=secrets.token_hex(32), LOCAL_LEDGER_ENABLED='false',
        LOCAL_LEDGER_CERTIFICATE_FILE='', LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE='',
        PLANNING_HEALTH_READ_ONLY_ENABLED='false', LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED='false',
        PLANNING_EXPLANATION_DEMO_ENABLED='false', PLANNING_GEMINI_LAB_ENABLED='false', YFINANCE_ENABLED='false')

    wakeup = threading.local()
    original_pair = socket.socketpair

    def local_pair(*values, **options):
        wakeup.active = True
        try:
            return original_pair(*values, **options)
        finally:
            wakeup.active = False
    socket.socketpair = local_pair

    def protect(event, arguments):
        if event == 'sqlite3.connect':
            require_disposable_sqlite_path(arguments[0])
        if event == 'socket.connect' and getattr(wakeup, 'active', False) and arguments[1][0] == '127.0.0.1':
            return
        if event in {'socket.connect', 'socket.getaddrinfo'}:
            raise RuntimeError('External transport prohibited in preview fixture')
    sys.addaudithook(protect)
    from datetime import datetime
    from decimal import Decimal
    from fastapi import HTTPException, Request
    from backend.main import app
    from backend.database.engine import engine
    from backend.database.session import SessionLocal
    from backend.infrastructure.persistence.models.user import UserModel
    from backend.infrastructure.persistence.models.goal import GoalModel
    from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
    from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
    from backend.infrastructure.security.password_hasher import PasswordHasher
    from backend.domain.enums.user_role import UserRole
    from backend.domain.enums.provider_type import ProviderType
    for model in (UserModel, GoalModel, SyncLogModel, PortfolioSnapshotModel):
        model.__table__.create(engine)
    owner = UUID('22222222-2222-4222-8222-222222222222')
    password, control = secrets.token_urlsafe(24), secrets.token_urlsafe(32)
    with SessionLocal() as db:
        db.add(UserModel(id=owner, email='preview@example.test', name='Cenário sintético',
            hashed_password=PasswordHasher().hash_password(password), role=UserRole.VIEWER,
            is_active=True, is_verified=True, created_at=datetime(2026, 11, 1)))
        db.add(SyncLogModel(id='preview-run', user_id=str(owner), provider=ProviderType.MYPROFIT_EVOLUCAO,
            status=SyncStatus.SUCCESS, start_time=datetime(2026, 11, 1), end_time=datetime(2026, 11, 1)))
        db.commit()

    def populate(mode):
        with SessionLocal() as db:
            db.query(PortfolioSnapshotModel).delete()
            if mode != 'empty':
                db.add(PortfolioSnapshotModel(account_id='synthetic-scope', reference_month='2026-10',
                    patrimonio=Decimal('98765.43' if mode == 'changed' else '87654.32'),
                    source_type='MYPROFIT_EVOLUCAO', run_id='preview-run',
                    created_at=datetime(2026, 11, 1), updated_at=datetime(2026, 11, 2 if mode == 'changed' else 1)))
            db.commit()
    populate('available')
    counts = {'preview': 0, 'projection': 0}

    @app.middleware('http')
    async def count(request: Request, call_next):
        if request.method == 'GET' and request.url.path.endswith('/planning/portfolio-source-preview'):
            counts['preview'] += 1
        if request.method == 'POST' and request.url.path.endswith('/planning/projection'):
            counts['projection'] += 1
        return await call_next(request)

    @app.get('/__preview_fixture')
    def state(request: Request):
        if not secrets.compare_digest(request.headers.get('X-Fixture-Key', ''), control):
            raise HTTPException(403)
        return counts

    @app.post('/__preview_fixture/{mode}')
    def update(mode: str, request: Request):
        if not secrets.compare_digest(request.headers.get('X-Fixture-Key', ''), control) or mode not in {'available', 'changed', 'empty'}:
            raise HTTPException(403)
        populate(mode)
        return {'fixture': mode}

    with (args.evidence / 'connection.json').open('x', encoding='utf-8') as stream:
        json.dump({'email': 'preview@example.test', 'password': password, 'control': control}, stream)
    print('SYNTHETIC_PREVIEW_BACKEND_READY', flush=True)
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=args.port, access_log=False, log_level='warning')


if __name__ == '__main__':
    main()
