"""P3 native fixtures and fake-only integration. No operational provisioning."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import ctypes as c
from dataclasses import replace
import errno
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import Mock

import pytest

from backend.database.disposable import disposable_roots
from backend.integrations.ai import audit_storage
from backend.integrations.ai.audit_storage import (
    AuditStorageError, DATABASE_NAME, DisposableAuditStorage, StorageFailure, candidate_audit_root,
)
from backend.integrations.ai.audit_demo import (
    NOW, synthetic_financial_scenario, write_synthetic_private_configuration,
)
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from backend.integrations.ai.windows_audit_custody import Native
from backend.application.services.ai_audit_telemetry import RequiredAuditError


@pytest.mark.parametrize('base', ['relative', r'\\server\share', r'C:\bad\..\alias', r'C:\bad.', r'C:\bad:stream'])
def test_candidate_rejects_ambiguous_locations(base):
    with pytest.raises(AuditStorageError, match='STORAGE_LOCATION_REJECTED'):
        candidate_audit_root(base)


def test_candidate_is_only_a_path_model():
    assert str(candidate_audit_root(r'C:\Synthetic\Local')) == r'C:\Synthetic\Local\FinAnalytics\security\ai-audit'


@pytest.fixture
def boundary(tmp_path):
    if os.name != 'nt':
        pytest.skip('P3 Windows NTFS profile')
    from test_windows_audit_custody import fixture_dacl
    fixture_dacl(tmp_path)
    keys, root = tmp_path / 'keys', tmp_path / 'audit'
    keys.mkdir()
    root.mkdir()
    fixture_dacl(keys)
    fixture_dacl(root)
    configuration = keys / 'private.json'
    write_synthetic_private_configuration(configuration, retention_days=None)
    storage = DisposableAuditStorage(root, key_directory=keys)
    return storage, configuration


def compose(boundary, *, create=True):
    storage, configuration = boundary
    scenario = synthetic_financial_scenario()
    runtime = IsolatedAIRuntime.from_private_configuration(
        guard=scenario.guard(), configuration_path=configuration, audit_path=storage.path,
        providers=(scenario.provider,), create=create, storage=storage)
    return scenario, runtime


def execute(scenario, runtime, request=None):
    return asyncio.run(runtime.execute(
        request or scenario.request, principal=scenario.principal,
        provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model',
        cost_bound=scenario.cost_bound))


def test_read_only_validation_changes_neither_contents_nor_acl(boundary):
    storage, _ = boundary
    native = Native()
    def snapshot():
        with ExitStack() as stack:
            handle, _ = native.open_path(storage.root, stack)
            return native.snapshot(handle), storage.root.stat().st_mtime_ns, tuple(storage.root.iterdir())
    before = snapshot()
    storage.validate()
    assert snapshot() == before


@pytest.mark.parametrize('kind', ['relative', 'network', 'checkout', 'keys', 'key-parent', 'missing'])
def test_ineligible_location_refused(boundary, kind):
    storage, _ = boundary
    roots = {
        'relative': Path('audit'), 'network': Path(r'\\invalid\share\audit'),
        'checkout': Path.cwd() / 'private-audit-forbidden', 'keys': storage.key_directory,
        'key-parent': storage.key_directory.parent, 'missing': storage.root.parent / 'missing',
    }
    with pytest.raises(AuditStorageError):
        DisposableAuditStorage(roots[kind], key_directory=storage.key_directory)
    assert not (Path.cwd() / 'private-audit-forbidden').exists()


@pytest.mark.parametrize('kind', ['root-read', 'parent-delete', 'inherited-only', 'no-create'])
def test_effective_directory_and_inherited_file_permissions(boundary, kind):
    from test_windows_audit_custody import fixture_dacl
    storage, _ = boundary
    user = fixture_dacl(storage.root)
    target = storage.root.parent if kind == 'parent-delete' else storage.root
    entries = f'(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)'
    extra = {'root-read': '(A;;GR;;;WD)', 'parent-delete': '(A;;0x40;;;WD)',
             'inherited-only': '(A;OIIO;GR;;;WD)', 'no-create': ''}[kind]
    if kind == 'no-create':
        entries = f'(D;;0x2;;;{user})' + entries
    fixture_dacl(target, entries + extra)
    with pytest.raises(AuditStorageError):
        storage.validate()


def test_directory_without_protected_dacl_is_refused(boundary):
    storage, _ = boundary
    native = Native()
    setter = native.security.SetNamedSecurityInfoW
    setter.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]
    setter.restype = c.c_uint32
    assert setter(str(storage.root), 1, 0x20000004, None, None, None, None) == 0
    with pytest.raises(AuditStorageError):
        storage.validate()


@pytest.mark.parametrize('profile', ['creator-owner', 'effective-deny'])
def test_native_inheritance_preserves_owner_and_effective_denies(boundary, profile):
    from test_windows_audit_custody import fixture_dacl
    storage, _ = boundary
    user = fixture_dacl(storage.root)
    entries = f'(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)'
    if profile == 'creator-owner':
        entries += '(A;OIIO;FA;;;CO)'
    else:
        entries = '(D;OIIO;GR;;;AN)' + entries + '(A;OIIO;GR;;;AN)'
    fixture_dacl(storage.root, entries)
    storage.validate()
    compose(boundary)


@pytest.mark.parametrize('name', ['unexpected.json', DATABASE_NAME + '-wal', DATABASE_NAME + '-shm'])
def test_only_delete_mode_artifacts_admitted(boundary, name):
    storage, _ = boundary
    (storage.root / name).write_bytes(b'synthetic')
    with pytest.raises(AuditStorageError) as error:
        storage.validate()
    assert error.value.code is StorageFailure.CONTENTS


@pytest.mark.parametrize('kind', ['hardlink', 'directory', 'unsafe-acl'])
def test_unsafe_database_and_journal_objects_refused(boundary, kind):
    from test_windows_audit_custody import fixture_dacl
    storage, _ = boundary
    path = storage.root / (DATABASE_NAME + '-journal')
    if kind == 'directory':
        path.mkdir()
    else:
        path.write_bytes(b'not-real-data')
        if kind == 'hardlink':
            os.link(path, storage.root.parent / 'linked-journal')
        else:
            user = fixture_dacl(path)
            fixture_dacl(path, f'(A;;FA;;;{user})(A;;GR;;;WD)')
    with pytest.raises(AuditStorageError):
        storage.validate()


@pytest.mark.parametrize('kind', ['owner', 'identity-api', 'remote-volume', 'non-ntfs'])
def test_inconclusive_native_state_fails_closed(boundary, monkeypatch, kind):
    storage, _ = boundary
    if kind == 'owner':
        original = Native.snapshot
        monkeypatch.setattr(Native, 'snapshot', lambda self, handle: ('S-1-5-7', original(self, handle)[1]))
    elif kind == 'identity-api':
        monkeypatch.setattr(Native, 'open_path', Mock(side_effect=OSError('synthetic identity failure')))
    else:
        original = audit_storage.Native
        def native():
            api = original()
            if kind == 'remote-volume':
                api.kernel.GetDriveTypeW = lambda anchor: 4
            else:
                def filesystem(anchor, a, b, d, e, f, buffer, count):
                    buffer.value = 'FAT32'
                    return 1
                api.kernel.GetVolumeInformationW = filesystem
            return api
        monkeypatch.setattr(audit_storage, 'Native', native)
    with pytest.raises(AuditStorageError):
        storage.validate()


def test_native_junction_refused_and_removed_by_exact_path(boundary):
    storage, _ = boundary
    link = storage.root.parent / 'junction'
    result = subprocess.run([
        'powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
        'New-Item -ItemType Junction -Path $env:P3_TEST_LINK -Target $env:P3_TEST_TARGET -ErrorAction Stop | Out-Null',
    ], env={**os.environ, 'P3_TEST_LINK': str(link), 'P3_TEST_TARGET': str(storage.root)},
        capture_output=True, check=False, timeout=30)
    assert result.returncode == 0, 'Synthetic junction creation failed'
    try:
        with pytest.raises(AuditStorageError):
            DisposableAuditStorage(link, key_directory=storage.key_directory)
    finally:
        link.rmdir()  # Removes this junction itself, never traverses the target.


def test_native_handles_prevent_directory_and_database_rename(boundary):
    storage, _ = boundary
    compose(boundary)
    with storage.hold():
        with pytest.raises(OSError):
            storage.path.rename(storage.path.with_suffix('.old'))
        with pytest.raises(OSError):
            storage.root.rename(storage.root.with_name('moved'))


def test_new_hardlink_during_lease_is_detected(boundary):
    storage, _ = boundary
    compose(boundary)
    with pytest.raises(AuditStorageError, match='STORAGE_IDENTITY_CHANGED'):
        with storage.hold() as lease:
            os.link(storage.path, storage.root.parent / 'unexpected-link')
            lease.check()


@pytest.mark.parametrize('target', ['root', 'database'])
def test_replacement_between_operations_is_refused(boundary, target):
    storage, _ = boundary
    compose(boundary)
    if target == 'database':
        replacement = storage.root.parent / 'replacement'
        replacement.write_bytes(storage.path.read_bytes())
        os.replace(replacement, storage.path)
    else:
        storage.root.rename(storage.root.with_name('old-audit'))
        storage.root.mkdir()
        from test_windows_audit_custody import fixture_dacl
        fixture_dacl(storage.root)
    with pytest.raises(AuditStorageError) as error:
        storage.validate()
    assert error.value.code is StorageFailure.CHANGED


def test_sink_intent_result_journal_and_reopen(boundary, monkeypatch):
    storage, _ = boundary
    seen = []
    commit = SQLiteDemoAuditSink._commit
    def observed_commit(self, connection):
        assert connection.execute('PRAGMA journal_mode').fetchone()[0] == 'delete'
        assert connection.execute('PRAGMA synchronous').fetchone()[0] == 2
        assert connection.execute('PRAGMA temp_store').fetchone()[0] == 2
        assert (storage.root / (DATABASE_NAME + '-journal')).exists()
        connection.storage_lease.check()  # Native ACL/identity check of real journal.
        seen.append(True)
        return commit(self, connection)
    monkeypatch.setattr(SQLiteDemoAuditSink, '_commit', observed_commit)
    scenario, runtime = compose(boundary)
    execute(scenario, runtime)
    assert scenario.provider.generate_calls == 1
    assert len(seen) == 3  # schema, INTENT, RESULT
    _, reopened = compose(boundary, create=False)
    records = reopened.sink.inspect().records
    assert [record.metadata['stage'] for record in records] == ['INTENT', 'RESULT']
    assert tuple(storage.root.iterdir()) == (storage.path,)
    assert runtime.sink.retention_days is None
    raw = storage.path.read_bytes()
    assert b'synthetic-input-marker' not in raw
    assert b'secret_b64' not in raw


def test_exclusive_creation_and_key_separation(boundary):
    storage, config = boundary
    compose(boundary)
    before = storage.path.read_bytes()
    with pytest.raises(RequiredAuditError):
        compose(boundary)
    assert storage.path.read_bytes() == before
    # A key directory above the sink would share its custody boundary.
    with pytest.raises(AuditStorageError):
        DisposableAuditStorage(storage.root, key_directory=config.parent.parent)


@pytest.mark.parametrize('kind', ['unsafe-custody', 'unexpected-file', 'io', 'full', 'commit'])
def test_failure_blocks_fake_dispatch_without_fallback(boundary, monkeypatch, kind):
    storage, _ = boundary
    scenario, runtime = compose(boundary)
    if kind == 'unsafe-custody':
        from test_windows_audit_custody import fixture_dacl
        user = fixture_dacl(storage.root)
        fixture_dacl(storage.root, f'(A;OICI;FA;;;{user})(A;;GR;;;WD)')
    elif kind == 'unexpected-file':
        (storage.root / 'unapproved').write_bytes(b'fixture')
    elif kind == 'commit':
        monkeypatch.setattr(runtime.sink, '_commit', Mock(side_effect=sqlite3.OperationalError('synthetic commit failure')))
    else:
        error = OSError(errno.ENOSPC if kind == 'full' else errno.EIO, 'synthetic storage failure')
        monkeypatch.setattr(sqlite3, 'connect', Mock(side_effect=error))
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0


def test_creation_failure_does_not_initialize_a_fallback(boundary, monkeypatch):
    storage, _ = boundary
    original = Path.open
    def deny(path, *args, **kwargs):
        if path == storage.path and args == ('xb',):
            raise PermissionError('synthetic create denied')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', deny)
    with pytest.raises(RequiredAuditError):
        compose(boundary)
    assert tuple(storage.root.iterdir()) == ()


def test_corruption_is_refused_without_repair(boundary):
    storage, _ = boundary
    compose(boundary)
    storage.path.write_bytes(b'corrupt-synthetic-database')
    before = storage.path.read_bytes()
    with pytest.raises(RequiredAuditError):
        compose(boundary, create=False)
    assert storage.path.read_bytes() == before


def test_acl_change_before_commit_prevents_dispatch(boundary, monkeypatch):
    from test_windows_audit_custody import fixture_dacl
    storage, _ = boundary
    scenario, runtime = compose(boundary)
    commit = runtime.sink._commit
    def changed(connection):
        user = fixture_dacl(storage.root)
        fixture_dacl(storage.root, f'(A;OICI;FA;;;{user})(A;;GR;;;WD)')
        commit(connection)
    monkeypatch.setattr(runtime.sink, '_commit', changed)
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0


def test_parallel_process_lock_fails_closed_and_releases_handles(boundary):
    storage, _ = boundary
    scenario, runtime = compose(boundary)
    descriptor = next(root.export() for root in disposable_roots() if storage.root.is_relative_to(root.path))
    program = '''
import sys, sqlite3
from backend.database.disposable import adopt_disposable_root
adopt_disposable_root(sys.argv[1])
connection = sqlite3.connect(sys.argv[2], isolation_level=None)
connection.execute('BEGIN IMMEDIATE')
print('SYNTHETIC_LOCK_READY', flush=True)
sys.stdin.readline()
connection.close()
'''
    with subprocess.Popen([sys.executable, '-c', program, descriptor, str(storage.path)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            assert child.stdout.readline().strip() == 'SYNTHETIC_LOCK_READY'
            with pytest.raises(RequiredAuditError):
                execute(scenario, runtime)
            assert scenario.provider.generate_calls == 0
        finally:
            child.communicate('\n', timeout=15)
    assert child.returncode == 0
    assert runtime.sink.inspect().records == ()


def test_native_mutex_coordinates_separate_p3_processes(boundary, monkeypatch):
    storage, _ = boundary
    descriptor = next(root.export() for root in disposable_roots() if storage.root.is_relative_to(root.path))
    program = '''
import sys
from pathlib import Path
from backend.database.disposable import adopt_disposable_root
adopt_disposable_root(sys.argv[1])
from backend.integrations.ai.audit_storage import DisposableAuditStorage
storage = DisposableAuditStorage(Path(sys.argv[2]), key_directory=Path(sys.argv[3]))
with storage.hold():
    print('SYNTHETIC_MUTEX_READY', flush=True)
    sys.stdin.readline()
'''
    sqlite_open = Mock(side_effect=AssertionError('Mutex timeout must precede SQLite'))
    monkeypatch.setattr(sqlite3, 'connect', sqlite_open)
    with subprocess.Popen([sys.executable, '-c', program, descriptor, str(storage.root), str(storage.key_directory)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            assert child.stdout.readline().strip() == 'SYNTHETIC_MUTEX_READY'
            with pytest.raises(AuditStorageError):
                storage.validate()
            sqlite_open.assert_not_called()
        finally:
            child.communicate('\n', timeout=15)
    assert child.returncode == 0
    storage.validate()


def test_concurrent_writers_keep_verified_order(boundary):
    storage, _ = boundary
    scenario, runtime = compose(boundary)
    def append(index):
        request = replace(scenario.request, request_id=f'parallel-{index}')
        event = runtime.factory.intent(request=request, event_id=f'event-{index}',
            correlation_id=f'correlation-{index}', started_at=NOW,
            provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model')
        return runtime.sink.record_confirmed(event)
    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = list(pool.map(append, range(2)))
    assert {receipt.sequence for receipt in receipts} == {1, 2}
    assert len(runtime.sink.verify()) == 2
    assert scenario.provider.generate_calls == 0


def test_abrupt_exit_leaves_verified_intent_without_replay(boundary):
    storage, configuration = boundary
    scenario, runtime = compose(boundary)
    descriptor = next(root.export() for root in disposable_roots() if storage.root.is_relative_to(root.path))
    program = '''
import os, sys
from pathlib import Path
import gemini_mock_isolation as offline
offline.pytest_load_initial_conftests(None, None, None)
from backend.database.disposable import adopt_disposable_root
adopt_disposable_root(sys.argv[1])
from backend.integrations.ai.audit_demo import synthetic_financial_scenario, NOW
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
storage = DisposableAuditStorage(Path(sys.argv[2]), key_directory=Path(sys.argv[3]))
scenario = synthetic_financial_scenario()
runtime = IsolatedAIRuntime.from_private_configuration(guard=scenario.guard(), configuration_path=Path(sys.argv[4]), audit_path=storage.path, providers=(scenario.provider,), storage=storage)
intent = runtime.factory.intent(request=scenario.request, event_id='interrupted', correlation_id='interrupted', started_at=NOW, provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model')
runtime.sink.record_confirmed(intent)
os._exit(23)
'''
    child = subprocess.run([sys.executable, '-c', program, descriptor, str(storage.root),
                            str(storage.key_directory), str(configuration)], capture_output=True, timeout=30)
    assert child.returncode == 23, 'Synthetic child did not reach confirmed INTENT'
    assert runtime.sink.verify() == (scenario.request.request_id,)
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0


def test_interruption_during_initialization_leaves_evidence_without_repair(boundary):
    storage, configuration = boundary
    descriptor = next(root.export() for root in disposable_roots() if storage.root.is_relative_to(root.path))
    program = '''
import os, sys
from pathlib import Path
import gemini_mock_isolation as offline
offline.pytest_load_initial_conftests(None, None, None)
from backend.database.disposable import adopt_disposable_root
adopt_disposable_root(sys.argv[1])
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
storage = DisposableAuditStorage(Path(sys.argv[2]), key_directory=Path(sys.argv[3]))
SQLiteDemoAuditSink._commit = lambda self, connection: os._exit(24)
SQLiteDemoAuditSink(storage.path, storage=storage, configuration=load_private_audit_configuration(Path(sys.argv[4])), create=True)
'''
    child = subprocess.run([sys.executable, '-c', program, descriptor, str(storage.root),
                            str(storage.key_directory), str(configuration)], capture_output=True, timeout=30)
    assert child.returncode == 24
    before = {path.name: path.read_bytes() for path in storage.root.iterdir()}
    assert DATABASE_NAME + '-journal' in before
    with pytest.raises(RequiredAuditError):
        compose(boundary, create=False)
    assert {path.name: path.read_bytes() for path in storage.root.iterdir()} == before
