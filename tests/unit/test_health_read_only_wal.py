"""Real WAL/SHM, independent connections and synthetic certified HTTP only."""
import asyncio
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from test_goal_budget_certified_scope import certified_context, OWNER, PATH
from test_health_read_only import LOGIN, PASSWORD, prepare_password
from backend.application.services import local_ledger_scope as scope
from backend.core.config import settings
from backend.database.health_read_only import health_read_only_session


@pytest.fixture
def wal_context(certified_context):
    fixture = certified_context
    prepare_password(fixture)
    writer = sqlite3.connect(fixture.path, check_same_thread=False)
    assert writer.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
    writer.execute('PRAGMA wal_autocheckpoint=0')
    writer.execute("UPDATE users SET name='Committed in WAL'")
    writer.commit()
    fixture.writer = writer
    fixture.url = f'sqlite:///{fixture.path.as_posix()}'
    try:
        yield fixture
    finally:
        writer.close()


def hashes(path):
    return {suffix: sha256(p.read_bytes()).hexdigest() if p.exists() else None
            for suffix in ('', '-wal', '-shm') for p in (Path(str(path) + suffix),)}


def test_wal_commits_are_read_without_changing_main_or_wal(wal_context, record_property):
    f = wal_context
    before = hashes(f.path)
    async def read():
        async with health_read_only_session(f.url) as db:
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Committed in WAL'
    asyncio.run(read())
    after = hashes(f.path)
    assert before[''] == after[''] and before['-wal'] == after['-wal']
    # The reader can update WAL-index read marks even though SQL data is read-only.
    record_property('shm_changed_on_read', before['-shm'] != after['-shm'])
    print('WAL_READ_EFFECTS', json.dumps({'main_changed':before[''] != after[''],
        'wal_changed':before['-wal'] != after['-wal'], 'shm_changed':before['-shm'] != after['-shm']}))
    assert f.writer.execute('PRAGMA integrity_check').fetchone() == ('ok',)


@pytest.mark.parametrize('statement', [
    "INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','extra','test','BANK')",
    "UPDATE users SET name='forbidden'", 'DELETE FROM accounts',
    'CREATE TABLE forbidden(id INTEGER)', 'DROP TABLE accounts',
    'CREATE TEMP TABLE forbidden(id INTEGER)', "ATTACH DATABASE ':memory:' AS forbidden",
    'PRAGMA query_only=OFF', 'PRAGMA read_uncommitted=ON',
    'PRAGMA wal_checkpoint(TRUNCATE)', 'PRAGMA journal_mode=DELETE',
    "SELECT load_extension('forbidden')",
])
def test_wal_sql_writes_and_escape_routes_are_denied(wal_context, statement):
    f = wal_context
    before = hashes(f.path)
    async def read():
        async with health_read_only_session(f.url) as db:
            assert (await db.execute(text('PRAGMA query_only'))).scalar_one() == 1
            with pytest.raises(DatabaseError):
                await db.execute(text(statement))
    asyncio.run(read())
    after = hashes(f.path)
    assert before[''] == after[''] and before['-wal'] == after['-wal']


def test_wal_mode_ro_alone_refuses_writes(wal_context):
    async def read():
        async with health_read_only_session(wal_context.url) as db:
            raw = (await db.connection()).sync_connection.connection.driver_connection
            await raw.set_authorizer(None)
            await raw.execute('PRAGMA query_only=OFF')
            with pytest.raises(DatabaseError, match='readonly'):
                await db.execute(text("UPDATE users SET name='forbidden'"))
    asyncio.run(read())


def test_snapshot_writer_checkpoint_and_new_request(wal_context):
    f = wal_context
    async def read():
        async with health_read_only_session(f.url) as db:
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Committed in WAL'
            f.writer.execute("UPDATE users SET name='After snapshot'")
            f.writer.commit()
            # Only the synthetic writer invokes checkpoint. The active reader pins
            # its older snapshot; passive checkpoint cannot discard needed frames.
            busy, frames, copied = f.writer.execute('PRAGMA wal_checkpoint(PASSIVE)').fetchone()
            assert busy == 0 and frames >= copied >= 0
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Committed in WAL'
        async with health_read_only_session(f.url) as db:
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'After snapshot'
    asyncio.run(read())
    assert f.writer.execute('PRAGMA integrity_check').fetchone() == ('ok',)


@pytest.mark.parametrize('exit_mode', ['exception', 'cancel'])
def test_exception_and_cancellation_release_connection_and_snapshot(wal_context, exit_mode):
    f = wal_context
    closed = []
    async def read():
        async def interrupted():
            async with health_read_only_session(f.url) as db:
                raw = (await db.connection()).sync_connection.connection.driver_connection
                closed.append(raw)
                await db.execute(text('SELECT name FROM users'))
                if exit_mode == 'cancel':
                    asyncio.current_task().cancel()
                    await asyncio.sleep(0)
                raise ValueError('Synthetic reader failure')
        with pytest.raises(asyncio.CancelledError if exit_mode == 'cancel' else ValueError):
            await asyncio.create_task(interrupted())
        with pytest.raises(ValueError, match='no active connection'):
            await closed[0].execute('SELECT 1')
        f.writer.execute("UPDATE users SET name='Fresh snapshot'")
        f.writer.commit()
        async with health_read_only_session(f.url) as db:
            assert (await db.execute(text('SELECT name FROM users'))).scalar_one() == 'Fresh snapshot'
    asyncio.run(read())


@pytest.mark.parametrize('case', ['missing-wal', 'missing-shm', 'truncated-wal', 'bad-wal', 'truncated-shm'])
def test_missing_or_invalid_sidecars_fail_before_sqlite_open(wal_context, monkeypatch, case):
    f = wal_context
    # Close the writer before manipulating only these disposable sidecars.
    f.writer.close()
    wal, shm = Path(str(f.path)+'-wal'), Path(str(f.path)+'-shm')
    wal.write_bytes(b'7\x7f\x06\x82' + bytes(28))
    shm.write_bytes(bytes(32768))
    if case.startswith('missing-'):
        (wal if case.endswith('wal') else shm).unlink()
    elif case == 'bad-wal': wal.write_bytes(b'invalid' + bytes(32))
    elif case == 'truncated-wal': wal.write_bytes(b'7\x7f\x06\x82')
    else: shm.write_bytes(b'invalid')
    before = hashes(f.path)
    from backend.database import health_read_only
    monkeypatch.setattr(health_read_only.aiosqlite, 'connect', lambda *a, **kw: pytest.fail('SQLite must not open'))
    async def read():
        with pytest.raises((OSError, RuntimeError)):
            async with health_read_only_session(f.url):
                pytest.fail('Invalid sidecars accepted')
    asyncio.run(read())
    assert hashes(f.path) == before
    assert f.client.get(PATH, headers=f.headers).status_code == 503
    assert f.calls == []


def test_inaccessible_sidecar_is_refused_by_real_os_lock(wal_context):
    import os
    if os.name != 'nt':
        pytest.skip('Windows no-sharing file handle; POSIX permission case is separate')
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,
                                  wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    # A separate disposable file in place of SHM avoids interfering with a live
    # writer's mapping. The real OS denies all subsequent opens, including Python.
    f = wal_context
    f.writer.close()
    Path(str(f.path)+'-wal').write_bytes(b'7\x7f\x06\x82'+bytes(28))
    shm = Path(str(f.path)+'-shm')
    shm.write_bytes(bytes(32768))
    handle = kernel.CreateFileW(str(shm),0x80000000,0,None,3,0,None)
    assert handle != wintypes.HANDLE(-1).value
    try:
        assert f.client.get(PATH, headers=f.headers).status_code == 503
        assert f.calls == []
    finally:
        kernel.CloseHandle(handle)


def test_wal_http_authentication_has_no_login_write(wal_context):
    f = wal_context
    before = hashes(f.path)
    response = f.client.post(LOGIN,json={'email':'synthetic@example.test','password':PASSWORD})
    assert response.status_code == 200
    payload = response.json()
    assert payload['refresh_token'] == ''
    headers = {'Authorization':'Bearer '+payload['access_token']}
    assert f.client.get(PATH,headers=headers).json()['value'] == '150.00'
    assert f.client.get('/api/v1/planning/ai-lab/comparison',headers=headers).status_code == 403
    assert f.writer.execute('SELECT last_login_at FROM users').fetchone()[0].startswith('2026-01-01')
    after = hashes(f.path)
    assert before[''] == after[''] and before['-wal'] == after['-wal']


@pytest.mark.parametrize('case', ['missing', 'expired', 'insufficient', 'revoked', 'user', 'database', 'accounts', 'disabled', 'bad-password'])
def test_wal_denials_remain_before_sources(wal_context, monkeypatch, case):
    f = wal_context
    changes = {'expired':{'expires_at':datetime.now(timezone.utc)-timedelta(seconds=1)},
        'insufficient':{'capabilities':frozenset({'read'})},'revoked':{'revoked':True},
        'user':{'user_id':OWNER.__class__(int=123)}, 'database':{'database_identity':'wrong'}}
    status = 403
    if case in changes: f.save(f.cert.model_copy(update=changes[case]))
    elif case == 'missing': f.certificate.unlink()
    elif case == 'accounts':
        f.writer.execute("INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','foreign','Synthetic','BANK')")
        f.writer.commit()
    elif case == 'disabled':
        monkeypatch.setattr(settings,'PLANNING_HEALTH_READ_ONLY_ENABLED',False)
        status = 503
    elif case == 'bad-password': status = 401
    before = hashes(f.path)
    password = 'wrong' if case == 'bad-password' else PASSWORD
    assert f.client.post(LOGIN,json={'email':'synthetic@example.test','password':password}).status_code == status
    if case != 'bad-password': assert f.client.get(PATH,headers=f.headers).status_code == status
    assert f.calls == []
    after = hashes(f.path)
    assert before[''] == after[''] and before['-wal'] == after['-wal']


def test_authorization_and_health_keep_same_snapshot_during_owner_change(wal_context, monkeypatch):
    f = wal_context
    original = scope.resolve_scope
    changed = False
    def authorize(db, user_id, capability):
        nonlocal changed
        cert = original(db,user_id,capability)
        if not changed:
            changed = True
            # A writer changes identity and a financial value AFTER auth/scope.
            # Current request sees neither; a new request must reject the identity.
            f.writer.execute("UPDATE users SET id=?", (OWNER.__class__(int=123).hex,))
            f.writer.execute("UPDATE transactions SET amount=900 WHERE external_id='expense'")
            f.writer.commit()
        return cert
    monkeypatch.setattr(scope,'resolve_scope',authorize)
    response = f.client.get(PATH,headers=f.headers)
    assert response.status_code == 200 and response.json()['value'] == '150.00'
    f.calls.clear()
    assert f.client.get(PATH,headers=f.headers).status_code == 401
    assert f.calls == []


def test_native_read_only_can_create_missing_sidecars_but_consumer_refuses(wal_context, record_property):
    f = wal_context
    f.writer.close()
    assert not Path(str(f.path)+'-wal').exists()
    assert not Path(str(f.path)+'-shm').exists()
    # Characterization only: the application must refuse this state before open.
    assert f.client.get(PATH,headers=f.headers).status_code == 503
    connection = sqlite3.connect(f.path.as_uri()+'?mode=ro',uri=True)
    try:
        assert connection.execute('SELECT count(*) FROM users').fetchone() == (1,)
        created = [suffix for suffix in ('-wal','-shm') if Path(str(f.path)+suffix).exists()]
        record_property('native_mode_ro_created_sidecars',','.join(created))
        print('NATIVE_RO_MISSING_SIDECARS',created)
        assert created == ['-wal','-shm']
    finally:
        connection.close()


def test_writer_truncation_causes_controlled_refusal_without_retry(wal_context):
    f = wal_context
    assert f.writer.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() == (0,0,0)
    before = hashes(f.path)
    assert f.client.get(PATH,headers=f.headers).status_code == 503
    assert f.calls == []
    assert hashes(f.path) == before
