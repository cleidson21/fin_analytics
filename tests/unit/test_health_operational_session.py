"""Operational code paths are exercised exclusively on synthetic disposable SQLite."""
import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
from jose import jwt
import pytest

from test_goal_budget_certified_scope import certified_context, PATH
from test_health_read_only import prepare_password, PASSWORD, LOGIN, files
from backend.api.health_read_only import create_health_session_app
from backend.application.services.health_operational_session import HealthOperationalSession
from backend.application.services.local_ledger_scope import HEALTH_GOAL_BUDGET_READ, LedgerScopeDenied, read_certificate
from backend.core.config import settings


@pytest.fixture
def operational_context(certified_context, monkeypatch):
    fixture = certified_context
    prepare_password(fixture)
    monkeypatch.setattr(settings, 'DATABASE_URL', f'sqlite+aiosqlite:///{fixture.path.as_posix()}')
    monkeypatch.setattr(settings, 'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED', False)
    app = create_health_session_app(operator_authorized=True)
    with TestClient(app, client=('127.0.0.1', 55000)) as client:
        yield fixture, app, client


def login(client):
    result = client.post(LOGIN, json={'email': 'synthetic@example.test', 'password': PASSWORD})
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload['refresh_token'] == '' and 0 < payload['expires_in'] <= 900
    return {'Authorization': 'Bearer ' + payload['access_token']}


def test_explicit_operational_path_is_read_only_and_finite(operational_context, monkeypatch):
    fixture, app, client = operational_context
    before = files(fixture.path)
    from backend.database import disposable, health_read_only
    monkeypatch.setattr(health_read_only, 'require_disposable_sqlite_url',
                        lambda *a, **kw: pytest.fail('Operational reader fell back to disposable selection'))
    monkeypatch.setattr(disposable, 'require_disposable_sqlite_url',
                        lambda *a, **kw: pytest.fail('Operational scope fell back to disposable selection'))
    headers = login(client)
    claims = jwt.decode(headers['Authorization'][7:], settings.JWT_SECRET, algorithms=['HS256'])
    assert claims['session_id'] == app.state.health_operational_session.session_id
    response = client.get(PATH, headers=headers)
    assert response.status_code == 200 and response.json()['value'] == '150.00'
    assert response.headers['Cache-Control'] == 'no-store'
    assert fixture.calls == ['GOAL', 'goals', 'health']
    assert files(fixture.path) == before
    assert client.get('/api/v1/accounts', headers=headers).status_code == 404
    assert client.post('/api/v1/auth/login', json={}).status_code == 404
    assert client.get('/openapi.json').status_code == 404


@pytest.mark.parametrize('shutdown', ['close', 'flag', 'expiration', 'monotonic'])
def test_shutdown_denies_an_unexpired_token_before_sources(operational_context, monkeypatch, shutdown):
    fixture, app, client = operational_context
    headers = login(client)
    permit = app.state.health_operational_session
    if shutdown == 'close':
        permit.close()
    elif shutdown == 'flag':
        monkeypatch.setattr(settings, 'PLANNING_HEALTH_READ_ONLY_ENABLED', False)
    elif shutdown == 'expiration':
        permit.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    else:
        permit.monotonic_deadline = time.monotonic() - 1
    assert client.get(PATH, headers=headers).status_code == 503
    assert client.post(LOGIN, json={'email': 'synthetic@example.test', 'password': PASSWORD}).status_code == 503
    assert fixture.calls == []


def test_new_session_rejects_previous_scoped_token(operational_context):
    fixture, previous, client = operational_context
    old_headers = login(client)
    previous.state.health_operational_session.close()
    new_app = create_health_session_app(operator_authorized=True)
    with TestClient(new_app, client=('127.0.0.1', 55001)) as new_client:
        assert new_client.get(PATH, headers=old_headers).status_code == 403
        assert fixture.calls == []
        assert new_client.get(PATH, headers=login(new_client)).status_code == 200
    assert new_app.state.health_operational_session.closed


@pytest.mark.parametrize('case', ['missing', 'relative', 'directory', 'inaccessible', 'signature', 'expired',
    'revoked', 'capability', 'installation', 'generation', 'user', 'database', 'connection', 'universe'])
def test_operational_certificate_denials_precede_sources(operational_context, monkeypatch, case):
    fixture, app, client = operational_context
    headers = login(client)
    if case == 'missing':
        fixture.certificate.unlink()
    elif case == 'relative':
        monkeypatch.setattr(settings, 'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE', 'relative.json')
    elif case == 'directory':
        monkeypatch.setattr(settings, 'LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE', str(fixture.path.parent))
    elif case == 'inaccessible':
        original = Path.read_text
        def deny(path, *args, **kwargs):
            if path == fixture.certificate:
                raise PermissionError('Synthetic certificate is inaccessible')
            return original(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'read_text', deny)
    elif case == 'signature':
        data = json.loads(fixture.certificate.read_text())
        data['signature'] = 'invalid'
        fixture.certificate.write_text(json.dumps(data))
    else:
        from uuid import uuid4
        changes = {
            'expired': {'expires_at': datetime.now(timezone.utc) - timedelta(seconds=1)},
            'revoked': {'revoked': True}, 'capability': {'capabilities': frozenset({'read'})},
            'installation': {'installation_id': uuid4()}, 'generation': {'generation': uuid4()},
            'user': {'user_id': uuid4()}, 'database': {'database_identity': 'other'},
            'connection': {'connection_fingerprint': 'other'}, 'universe': {'accounts': ()},
        }
        fixture.save(fixture.cert.model_copy(update=changes[case]))
    assert client.get(PATH, headers=headers).status_code in {403, 503}
    assert fixture.calls == []


@pytest.mark.parametrize('authorized,minutes', [(False,15), (True,0), (True,16), (True,True)])
def test_explicit_confirmation_and_finite_duration_required(certified_context, authorized, minutes):
    with pytest.raises(RuntimeError):
        HealthOperationalSession.authorize(f'sqlite:///{certified_context.path}',
                                           operator_authorized=authorized, minutes=minutes)


def test_health_shared_with_pierre_is_rejected(certified_context, monkeypatch):
    monkeypatch.setattr(settings, 'LOCAL_LEDGER_CERTIFICATE_FILE', str(certified_context.certificate))
    with pytest.raises(LedgerScopeDenied):
        read_certificate(HEALTH_GOAL_BUDGET_READ)


def test_remote_client_and_wrong_password_are_denied(operational_context):
    fixture, app, client = operational_context
    assert client.post(LOGIN, json={'email': 'synthetic@example.test', 'password': 'wrong'}).status_code == 401
    with TestClient(app, client=('203.0.113.9',55001)) as remote:
        assert remote.get(PATH, headers=fixture.headers).status_code == 403
    assert fixture.calls == []


def test_finite_session_does_not_authorize_another_database(operational_context):
    fixture, app, client = operational_context
    with pytest.raises(RuntimeError):
        app.state.health_operational_session.validate(f'sqlite:///{fixture.path.parent / "other.sqlite"}')


def test_expiration_task_and_lifespan_close(operational_context, monkeypatch):
    fixture, app, client = operational_context
    permit = app.state.health_operational_session
    permit.monotonic_deadline = time.monotonic() + 0.02
    monkeypatch.setattr(HealthOperationalSession, 'authorize', classmethod(lambda cls, *a, **kw: permit))
    short_app = create_health_session_app(operator_authorized=True)
    with TestClient(short_app, client=('127.0.0.1',55002)) as short_client:
        short_client.portal.call(asyncio.sleep, 0.1)
        assert permit.closed
        assert short_client.get(PATH, headers=fixture.headers).status_code == 503


@pytest.mark.parametrize('case', ['runtime', 'ledger', 'production', 'issuance'])
def test_operational_prerequisites_are_checked_on_every_request(operational_context, monkeypatch, case):
    fixture, app, client = operational_context
    headers = login(client)
    if case == 'runtime':
        import sqlite3
        monkeypatch.setattr(sqlite3, 'sqlite_version', '3.50.4')
    else:
        key, value = {'ledger': ('LOCAL_LEDGER_ENABLED',False),
                      'production': ('ENVIRONMENT','production'),
                      'issuance': ('LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED',True)}[case]
        monkeypatch.setattr(settings, key, value)
    assert client.get(PATH, headers=headers).status_code == 503
    assert fixture.calls == []


@pytest.mark.parametrize('case', ['expired', 'other-consumer', 'other-session'])
def test_restricted_token_claims_are_enforced(operational_context, case):
    fixture, app, client = operational_context
    headers = login(client)
    claims = jwt.decode(headers['Authorization'][7:], settings.JWT_SECRET, algorithms=['HS256'])
    claims.update({'expired': {'exp': 1}, 'other-consumer': {'scope': 'other.consumer'},
                   'other-session': {'session_id': 'other-session'}}[case])
    token = jwt.encode(claims, settings.JWT_SECRET, algorithm='HS256')
    assert client.get(PATH, headers={'Authorization':'Bearer '+token}).status_code == (401 if case == 'expired' else 403)
    assert fixture.calls == []


def test_operational_universe_is_revalidated_before_sources(operational_context):
    fixture, app, client = operational_context
    headers = login(client)
    from backend.domains.pierre.models import Account
    with fixture.sessions() as db:
        db.add(Account(provider='pierre', external_id='new-synthetic-account', name='New synthetic', type='BANK'))
        db.commit()
    assert client.get(PATH, headers=headers).status_code == 403
    assert fixture.calls == []


def test_cli_has_no_implicit_authorization():
    from scripts.start_health_read_only import main
    with pytest.raises(SystemExit):
        main(['--certificate-file', 'relative.json'])


def test_cli_runs_only_the_finite_loopback_application(operational_context, monkeypatch):
    fixture, app, client = operational_context
    from scripts.start_health_read_only import main
    import uvicorn
    for key in ('LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE', 'PLANNING_HEALTH_READ_ONLY_ENABLED',
                'LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED'):
        monkeypatch.setenv(key, 'synthetic-initial-value')
    captured = {}
    def run(application, **kwargs):
        captured.update(kwargs)
        with TestClient(application, client=('127.0.0.1',55002)) as temporary:
            assert temporary.get(PATH, headers=login(temporary)).status_code == 200
        assert application.state.health_operational_session.closed
    monkeypatch.setattr(uvicorn, 'run', run)
    assert main(['--authorize-operational-health-session', '--certificate-file',
                 str(fixture.certificate), '--minutes', '2']) == 0
    assert captured == {'host':'127.0.0.1', 'port':8084, 'workers':1,
                        'access_log':False, 'log_level':'warning'}


def test_flag_alone_cannot_widen_the_main_application(certified_context, monkeypatch):
    from backend.database import disposable
    def refuse(*args, **kwargs):
        raise RuntimeError('Simulated operational path outside disposable boundary')
    monkeypatch.setattr(disposable, 'require_disposable_sqlite_url', refuse)
    assert certified_context.client.get(PATH, headers=certified_context.headers).status_code == 503
    assert certified_context.calls == []


def test_pierre_selection_and_capabilities_remain_independent(operational_context):
    fixture, app, client = operational_context
    from scripts.certify_local_ledger import issue_certificate, envelope
    pierre_path = Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE)
    capabilities = {'read', 'import', 'governance.write', 'history'}
    with fixture.sessions() as db:
        pierre = issue_certificate(db, fixture.review, days=1, capabilities=capabilities)
    pierre_path.write_text(json.dumps(envelope(pierre)))
    before = pierre_path.read_bytes()
    headers = login(client)
    fixture.certificate.unlink()
    assert client.get(PATH, headers=headers).status_code == 403
    assert read_certificate('read') == pierre
    assert pierre_path.read_bytes() == before
    pierre_path.write_text(json.dumps(envelope(fixture.cert)))
    with pytest.raises(LedgerScopeDenied):
        read_certificate('read')


def test_operational_reader_preserves_wal_snapshot_and_write_rejection(operational_context):
    fixture, app, client = operational_context
    import sqlite3
    from sqlalchemy import text
    from sqlalchemy.exc import DatabaseError
    from backend.database.health_read_only import health_read_only_session
    from backend.application.services.local_ledger_scope import resolve_scope
    writer = sqlite3.connect(fixture.path)
    assert writer.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
    writer.execute("UPDATE users SET name='Synthetic WAL snapshot'")
    writer.commit()
    permit = app.state.health_operational_session
    async def compare():
        async with health_read_only_session(settings.DATABASE_URL, authorization=permit) as db:
            assert (await db.execute(text('PRAGMA query_only'))).scalar_one() == 1
            initial = (await db.execute(text('SELECT name FROM users'))).scalar_one()
            writer.execute("UPDATE users SET name='Synthetic next snapshot'")
            writer.commit()
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == initial
            await db.run_sync(lambda sync: resolve_scope(sync, fixture.cert.user_id, HEALTH_GOAL_BUDGET_READ))
            with pytest.raises(DatabaseError):
                await db.execute(text("UPDATE users SET name='Forbidden reader write'"))
        async with health_read_only_session(settings.DATABASE_URL, authorization=permit) as db:
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Synthetic next snapshot'
    try:
        asyncio.run(compare())
    finally:
        writer.close()
