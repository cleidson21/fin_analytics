"""Full official startup in a fresh process, synthetic V1/WAL and real socket."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx
from jose import jwt
import pytest

from test_goal_budget_certified_scope import certified_context, PATH
from test_health_read_only import prepare_password, PASSWORD, LOGIN
from backend.core.config import settings

REPOSITORY = Path(__file__).resolve().parents[2]
OBSERVER = REPOSITORY / 'scripts/observe_health_read_only.py'
NATIVE_CONNECT = socket.create_connection


def wait_for(predicate, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(0.1)
    raise AssertionError('Synthetic startup condition timed out')


@pytest.mark.parametrize('authenticated', [True, False])
def test_fresh_child_real_socket_single_get_and_automatic_shutdown(certified_context, tmp_path, monkeypatch, authenticated):
    fixture = certified_context
    prepare_password(fixture)
    import sqlite3
    writer = sqlite3.connect(fixture.path)
    assert writer.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
    writer.execute("UPDATE users SET name='Synthetic observer WAL setup'")
    writer.commit()
    with socket.socket() as free:
        free.bind(('127.0.0.1', 0))
        port = free.getsockname()[1]
    def loopback_only(address, *args, **kwargs):
        assert address == ('127.0.0.1', port), 'Only the disposable test socket is authorized'
        return NATIVE_CONNECT(address, *args, **kwargs)
    monkeypatch.setattr(socket, 'create_connection', loopback_only)
    environment = os.environ.copy()
    environment.update(DATABASE_URL=f'sqlite+aiosqlite:///{fixture.path.as_posix()}',
        JWT_SECRET=settings.JWT_SECRET, PIERRE_API_KEY=settings.PIERRE_API_KEY,
        ENVIRONMENT='development', LOCAL_LEDGER_ENABLED='true',
        LOCAL_LEDGER_INSTALLATION_FILE=settings.LOCAL_LEDGER_INSTALLATION_FILE,
        LOCAL_LEDGER_CERTIFICATE_FILE=settings.LOCAL_LEDGER_CERTIFICATE_FILE,
        LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE=str(fixture.certificate),
        PLANNING_HEALTH_READ_ONLY_ENABLED='false', LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED='false')
    receipts = tmp_path / 'observed-run'
    state_path = receipts / 'session.json'
    def state():
        return json.loads(state_path.read_text()) if state_path.exists() else {}
    command = [sys.executable, str(OBSERVER), '--authorize-operational-health-session',
        '--minutes', '1', '--port', str(port), '--receipt-dir', str(receipts)]
    started = time.monotonic()
    process = subprocess.Popen(command, cwd=REPOSITORY, env=environment,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_for(lambda: state().get('socket_ready'))
        assert state()['environment_health_enabled'] is True
        assert state()['effective_health_enabled'] is True
        assert state()['effective_issuance_enabled'] is False
        assert state()['methods'].get('GET', 0) == 0
        assert state()['sqlite_connections'] == 0
        token = None
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False) as client:
            head = client.head('/api/v1/planning/goals/budget-context')
            assert head.status_code == 204 and head.content == b''
            assert state()['methods'].get('GET', 0) == 0
            assert state()['sqlite_connections'] == 0
            if not authenticated:
                denied = client.get(PATH.replace('2026-10-28', '2026-11-12'))
                assert denied.status_code == 401
                assert state()['methods']['GET'] == 1
                assert state()['sqlite_connections'] == 0
                process.wait(timeout=8)
                assert state()['phase'] == 'closed'
                result = json.loads((receipts / 'process.json').read_text())
                assert result['process_ended'] and not result['socket_connected_after_exit']
                assert not result['forced_shutdown'] and result['returncode'] == 1
                return
            authenticated = client.post(LOGIN, json={'email': 'synthetic@example.test', 'password': PASSWORD})
            assert authenticated.status_code == 200
            token = authenticated.json()['access_token']
            claims = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'])
            assert claims['scope'] == 'health.goal_budget.read'
            assert claims['session_id'] == head.headers['X-Health-Session']
            assert authenticated.json()['refresh_token'] == ''
            assert state()['methods'].get('GET', 0) == 0
            after_post = state()['sqlite_connections']
            response = client.get(PATH.replace('2026-10-28', '2026-11-12'),
                headers={'Authorization': 'Bearer ' + token})
            assert response.status_code == 200
            assert response.json()['reference_type'] == 'HEALTH_SAVINGS_AMOUNT'
            assert state()['methods']['GET'] == 1
            after_get = state()['sqlite_connections']
            assert after_get > after_post
            assert client.head('/api/v1/planning/goals/budget-context').status_code == 204
            assert state()['sqlite_connections'] == after_get
            assert state()['methods']['GET'] == 1
        # No stop request or further interaction: the external deadline must end it.
        process.wait(timeout=65)
        assert time.monotonic() - started < 65
        result = json.loads((receipts / 'process.json').read_text())
        assert result['process_ended'] and not result['socket_connected_after_exit']
        assert not result['forced_shutdown'] and result['returncode'] == 0
        assert state()['authorization_closed'] and state()['methods']['GET'] == 1
        assert state()['stop_reason'] in {'stop_request', 'window_deadline'}
        with pytest.raises(OSError):
            socket.create_connection(('127.0.0.1', port), timeout=0.5)
        public = state_path.read_text()
        assert token not in public and PASSWORD not in public and 'synthetic@example.test' not in public
        assert environment['PLANNING_HEALTH_READ_ONLY_ENABLED'] == 'false'
    finally:
        if process.poll() is None:
            if receipts.exists():
                (receipts / 'stop').touch()
            process.wait(timeout=8)
        writer.close()


def test_observer_requires_explicit_confirmation_and_no_configuration_import():
    from scripts import observe_health_read_only
    source = OBSERVER.read_text()
    assert 'from backend.core.config import settings' not in source.split('def child')[0]
    with pytest.raises(ValueError, match='Explicit'):
        observe_health_read_only.supervise(type('Args', (), {'authorize_operational_health_session': False})())
