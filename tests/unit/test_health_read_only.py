"""No operational files. Exercise the actual SQLite driver and HTTP auth path."""
import asyncio
from hashlib import sha256
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from test_goal_budget_certified_scope import certified_context, OWNER, PATH
from backend.core.config import settings
from backend.database.health_read_only import health_read_only_session
from backend.application.services.local_ledger_scope import HEALTH_GOAL_BUDGET_READ
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.security.password_hasher import PasswordHasher

LOGIN = '/api/v1/planning/goals/budget-context/session'
PASSWORD = 'SyntheticReadOnly-2026!'


def files(path):
    return {item.name: sha256(item.read_bytes()).hexdigest() for item in path.parent.iterdir() if item.is_file()}


@pytest.mark.parametrize('statement', [
    "INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','extra','test','BANK')",
    "UPDATE users SET name='changed'",
    "DELETE FROM accounts",
    "CREATE TABLE forbidden(id INTEGER)",
    "ALTER TABLE users ADD COLUMN forbidden TEXT",
    "DROP TABLE accounts",
    "CREATE TEMP TABLE forbidden(id INTEGER)",
    "ATTACH DATABASE ':memory:' AS forbidden",
    "PRAGMA query_only=OFF",
])
def test_select_works_but_writes_and_escape_routes_are_refused(certified_context, statement):
    fixture = certified_context
    before = files(fixture.path)
    async def attempt():
        async with health_read_only_session(f'sqlite:///{fixture.path.as_posix()}') as db:
            assert (await db.execute(text('SELECT count(*) FROM users'))).scalar_one() == 1
            assert (await db.execute(text('PRAGMA query_only'))).scalar_one() == 1
            with pytest.raises(DatabaseError):
                await db.execute(text(statement))
    asyncio.run(attempt())
    assert files(fixture.path) == before


def test_native_mode_ro_blocks_writes_even_without_query_only_and_authorizer(certified_context):
    fixture = certified_context
    before = files(fixture.path)
    async def attempt():
        async with health_read_only_session(f'sqlite:///{fixture.path.as_posix()}') as db:
            raw = (await db.connection()).sync_connection.connection.driver_connection
            await raw.set_authorizer(None)
            await raw.execute('PRAGMA query_only=OFF')
            with pytest.raises(DatabaseError, match='readonly'):
                await db.execute(text("UPDATE users SET name='forbidden'"))
    asyncio.run(attempt())
    assert files(fixture.path) == before


def test_nonexistent_database_is_never_created(tmp_path):
    missing = tmp_path / 'missing.sqlite'
    async def attempt():
        with pytest.raises(FileNotFoundError):
            async with health_read_only_session(f'sqlite:///{missing.as_posix()}'):
                pytest.fail('Missing database opened')
    asyncio.run(attempt())
    assert not missing.exists()


def test_unapproved_path_is_refused_before_file_inspection(monkeypatch):
    from backend.database import health_read_only
    monkeypatch.setattr(health_read_only, '_rollback_file_identity',
        lambda path: pytest.fail('Unapproved file inspection'))
    async def attempt():
        with pytest.raises(RuntimeError):
            async with health_read_only_session('sqlite:///database/never-open-test.sqlite'):
                pytest.fail('Unapproved database opened')
    asyncio.run(attempt())


@pytest.mark.parametrize('open_writer', [True, False])
def test_wal_is_refused_without_modifying_or_creating_sidecars(certified_context, open_writer):
    fixture = certified_context
    writer = sqlite3.connect(fixture.path)
    assert writer.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
    writer.execute("UPDATE users SET name='Synthetic WAL setup'")
    writer.commit()
    if not open_writer:
        writer.close()
    before = files(fixture.path)
    async def attempt():
        with pytest.raises(RuntimeError, match='journal'):
            async with health_read_only_session(f'sqlite:///{fixture.path.as_posix()}'):
                pytest.fail('WAL opened')
    try:
        asyncio.run(attempt())
        assert fixture.client.get(PATH, headers=fixture.headers).status_code == 503
        assert fixture.calls == []
        assert files(fixture.path) == before
    finally:
        if open_writer:
            writer.close()


def prepare_password(fixture):
    with fixture.sessions() as db:
        user = db.get(UserModel, OWNER)
        user.hashed_password = PasswordHasher().hash_password(PASSWORD)
        user.last_login_at = datetime(2026, 1, 1)
        db.commit()


def test_read_only_login_and_context_preserve_every_file_and_last_login(certified_context):
    fixture = certified_context
    prepare_password(fixture)
    before = files(fixture.path)
    response = fixture.client.post(LOGIN, json={'email':'synthetic@example.test', 'password':PASSWORD})
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store'
    payload = response.json()
    assert payload['refresh_token'] == ''
    claims = jwt.decode(payload['access_token'], settings.JWT_SECRET, algorithms=['HS256'])
    assert claims['scope'] == HEALTH_GOAL_BUDGET_READ
    assert 0 < claims['exp'] - claims['iat'] <= 900
    headers = {'Authorization':'Bearer ' + payload['access_token']}
    assert fixture.client.get(PATH, headers=headers).status_code == 200
    assert fixture.client.get('/api/v1/planning/ai-lab/comparison', headers=headers).status_code == 403
    assert files(fixture.path) == before
    with fixture.sessions() as db:
        assert db.get(UserModel, OWNER).last_login_at == datetime(2026, 1, 1)


@pytest.mark.parametrize('case', ['password', 'unknown-user', 'certificate', 'disabled', 'production'])
def test_read_only_login_denials_do_not_write_or_read_financial_sources(certified_context, monkeypatch, case):
    fixture = certified_context
    prepare_password(fixture)
    credentials = {'email':'synthetic@example.test', 'password':PASSWORD}
    status = 401
    if case == 'password':
        credentials['password'] = 'Wrong synthetic password'
    elif case == 'unknown-user':
        credentials['email'] = 'unknown@example.test'
    elif case == 'certificate':
        fixture.save(fixture.cert.model_copy(update={'capabilities':frozenset({'read'})}))
        status = 403
    elif case == 'disabled':
        monkeypatch.setattr(settings, 'PLANNING_HEALTH_READ_ONLY_ENABLED', False)
        status = 503
    elif case == 'production':
        monkeypatch.setattr(settings, 'ENVIRONMENT', 'production')
        status = 503
    before = files(fixture.path)
    assert fixture.client.post(LOGIN, json=credentials).status_code == status
    assert fixture.calls == []
    assert files(fixture.path) == before


def test_expired_scoped_token_and_shutdown_are_refused_before_sources(certified_context, monkeypatch):
    fixture = certified_context
    claims = {'sub':str(OWNER), 'type':'access', 'scope':HEALTH_GOAL_BUDGET_READ,
              'exp':datetime.now(timezone.utc) - timedelta(seconds=5)}
    token = jwt.encode(claims, settings.JWT_SECRET, algorithm='HS256')
    assert fixture.client.get(PATH, headers={'Authorization':'Bearer ' + token}).status_code == 401
    monkeypatch.setattr(settings, 'PLANNING_HEALTH_READ_ONLY_ENABLED', False)
    assert fixture.client.get(PATH, headers=fixture.headers).status_code == 503
    assert fixture.calls == []


@pytest.mark.parametrize('scope', [None, 'unknown-purpose', 17])
def test_malformed_or_foreign_scope_is_not_a_general_session(certified_context, scope):
    claims = {'sub':str(OWNER), 'type':'access', 'scope':scope,
              'exp':datetime.now(timezone.utc) + timedelta(minutes=1)}
    token = jwt.encode(claims, settings.JWT_SECRET, algorithm='HS256')
    headers = {'Authorization':'Bearer ' + token}
    assert certified_context.client.get(PATH, headers=headers).status_code == 403
    assert certified_context.client.get('/api/v1/planning/ai-lab/comparison', headers=headers).status_code == 403
    assert certified_context.calls == []


def test_conventional_login_keeps_last_login_update(certified_context):
    fixture = certified_context
    prepare_password(fixture)
    response = fixture.client.post('/api/v1/auth/login', json={'email':'synthetic@example.test','password':PASSWORD})
    assert response.status_code == 200
    payload = response.json()
    assert payload['refresh_token']
    claims = jwt.decode(payload['access_token'], settings.JWT_SECRET, algorithms=['HS256'])
    assert 'scope' not in claims
    with fixture.sessions() as db:
        assert db.get(UserModel, OWNER).last_login_at > datetime(2026, 1, 1)


def test_read_only_connection_lifecycle_does_not_change_the_normal_engine(certified_context):
    fixture = certified_context
    async def read():
        async with health_read_only_session(f'sqlite:///{fixture.path.as_posix()}') as db:
            await db.execute(text('SELECT count(*) FROM users'))
    asyncio.run(read())
    with fixture.sessions() as db:
        db.get(UserModel, OWNER).name = 'Synthetic normal writer still works'
        db.commit()


def test_non_loopback_request_is_refused_before_auth_or_sources(certified_context):
    with TestClient(certified_context.app, client=('203.0.113.10',50000)) as remote:
        assert remote.get(PATH, headers=certified_context.headers).status_code == 403
        assert remote.post(LOGIN, json={'email':'synthetic@example.test','password':PASSWORD}).status_code == 403
    assert certified_context.calls == []
