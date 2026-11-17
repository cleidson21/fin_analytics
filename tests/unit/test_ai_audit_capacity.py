"""P4 synthetic policy, native measurement and guarded append integration."""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
import json
import hmac
import secrets
import sqlite3
import subprocess
import sys
from unittest.mock import Mock
from types import SimpleNamespace

import pytest

from backend.application.ai_runtime.audit import AuditStage
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.database.disposable import disposable_roots
from backend.integrations.ai import sqlite_audit, audit_capacity, windows_audit_capacity
from backend.integrations.ai.audit_capacity import (
    AuditStoragePolicy, CapacityState, GIB, MAX_EVENT_BYTES, calendar_anniversary, classify,
)
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.audit_demo import NOW, synthetic_financial_scenario
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from test_ai_audit_storage import boundary as boundary


def test_approved_units_and_calendar_anniversary():
    policy = AuditStoragePolicy()
    assert (policy.retention_months, policy.capacity_bytes, policy.warning_percent) == (24, 1_073_741_824, 80)
    leap = datetime(2024, 2, 29, 12, tzinfo=timezone.utc)
    assert calendar_anniversary(leap) == datetime(2026, 2, 28, 12, tzinfo=timezone.utc)
    anchor = datetime(2023, 3, 1, tzinfo=timezone.utc)
    assert calendar_anniversary(anchor) - anchor == timedelta(days=731)


@pytest.mark.parametrize('changes', [{'retention_months': 730}, {'retention_months': True},
    {'warning_percent': 81}, {'capacity_bytes': -1}, {'capacity_bytes': GIB + 1}, {'capacity_bytes': 1.0}])
def test_invalid_policy_refused(changes):
    with pytest.raises(ValueError):
        AuditStoragePolicy(**changes)


@pytest.mark.parametrize('occupied,state', [(799, CapacityState.NORMAL), (800, CapacityState.WARNING),
    (900, CapacityState.WARNING), (1001, CapacityState.BLOCKED)])
def test_integer_warning_boundary(occupied, state):
    assert classify(AuditStoragePolicy(capacity_bytes=1000), occupied=occupied, available=10_000) is state


def test_unverifiable_measurement_and_required_volume_headroom():
    policy = AuditStoragePolicy(capacity_bytes=1000)
    for invalid in (-1, True, 1.1, 2**64):
        with pytest.raises(ValueError):
            classify(policy, occupied=invalid, available=100)
    assert classify(policy, occupied=100, available=1, required=2) is CapacityState.BLOCKED
    assert classify(policy, occupied=1000, available=10_000) is CapacityState.BLOCKED
    assert classify(policy, occupied=100, available=0) is CapacityState.BLOCKED


@pytest.fixture
def p4(boundary):
    storage, path = boundary
    data = json.loads(path.read_text())
    data.pop('retention_days')
    data.update(version=2, retention_months=24, capacity_bytes=GIB, warning_percent=80)
    path.write_text(json.dumps(data))
    return storage, path


def compose(p4, *, create=True, capacity=None):
    storage, path = p4
    configuration = load_private_audit_configuration(path)
    if capacity is not None:
        # Override remains inside this fixture and the registered P3 root.
        configuration = replace(configuration, storage_policy=replace(configuration.storage_policy, capacity_bytes=capacity))
    scenario = synthetic_financial_scenario()
    sink = SQLiteDemoAuditSink(storage.path, configuration=configuration, storage=storage, create=create)
    runtime = IsolatedAIRuntime(guard=scenario.guard(), audit_sink=sink,
        event_factory=configuration.event_factory(), providers=(scenario.provider,))
    return scenario, runtime


def execute(scenario, runtime, request=None):
    return asyncio.run(runtime.execute(request or scenario.request, principal=scenario.principal,
        provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model', cost_bound=scenario.cost_bound))


def intent(scenario, runtime, request=None):
    return runtime.factory.intent(request=request or scenario.request, event_id='intent-' + (request or scenario.request).request_id,
        correlation_id='test-correlation', started_at=NOW, provider_id=scenario.provider.identity.provider_id,
        model_id='synthetic-model')


@pytest.mark.parametrize('change', [{'retention_months': 730}, {'capacity_bytes': 1000000000},
    {'warning_percent': 79}, {'retention_days': 730}])
def test_v2_loader_refuses_unapproved_or_ambiguous_configuration(p4, change):
    _, path = p4
    data = json.loads(path.read_text())
    data.update(change)
    path.write_text(json.dumps(data))
    with pytest.raises(RequiredAuditError):
        load_private_audit_configuration(path)


def test_v1_remains_days_and_v2_requires_p3(boundary):
    storage, path = boundary
    legacy = json.loads(path.read_text())
    legacy['retention_days'] = 7
    path.write_text(json.dumps(legacy))
    configuration = load_private_audit_configuration(path)
    assert configuration.storage_policy is None and configuration.retention_days == 7
    data = json.loads(path.read_text())
    data.pop('retention_days')
    data.update(version=2, retention_months=24, capacity_bytes=GIB, warning_percent=80)
    path.write_text(json.dumps(data))
    configuration = load_private_audit_configuration(path)
    assert configuration.retention_days is None
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(storage.path, configuration=configuration, create=True)


def test_real_measurement_journal_and_explicit_cycle(p4, monkeypatch):
    scenario, runtime = compose(p4)
    sink = runtime.sink
    before = sink.capacity_diagnostic()
    assert before.state is CapacityState.NORMAL
    assert before.database_file_bytes == sink._path.stat().st_size
    assert before.allocated_bytes >= 0 and before.allocation_unit_bytes > 0
    seen = []
    commit = sink._commit
    def check(connection):
        snapshot = audit_capacity.measure(connection, sink._policy)
        assert snapshot.journal_file_bytes > 0
        seen.append(snapshot)
        commit(connection)
    monkeypatch.setattr(sink, '_commit', check)
    execute(scenario, runtime)
    assert len(seen) == 2 and scenario.provider.generate_calls == 1
    after = sink.capacity_diagnostic()
    assert after.journal_file_bytes == 0 and after.logical_database_bytes >= before.logical_database_bytes
    assert [row.metadata['stage'] for row in sink.inspect().records] == ['INTENT', 'RESULT']
    assert not sink.verify()
    assert compose(p4, create=False)[1].sink.inspect() == sink.inspect()


def test_calendar_review_preserves_old_events_and_historical_keys(p4):
    scenario, runtime = compose(p4)
    execute(scenario, runtime)
    before = runtime.sink._path.read_bytes()
    keys = dict(runtime.sink._keys)
    diagnostic = runtime.sink.retention_diagnostic(as_of=datetime(2032, 1, 2, tzinfo=timezone.utc))
    assert diagnostic.review_required_records == 2 and diagnostic.retention_months == 24
    assert runtime.sink._path.read_bytes() == before and runtime.sink._keys == keys
    assert len(runtime.sink.inspect().records) == 2


def test_retention_review_starts_after_calendar_anniversary_and_requires_utc(p4):
    scenario, runtime = compose(p4)
    runtime.sink.record_confirmed(intent(scenario, runtime))
    anniversary = calendar_anniversary(NOW)
    assert runtime.sink.retention_diagnostic(as_of=anniversary).review_required_records == 0
    assert runtime.sink.retention_diagnostic(as_of=anniversary + timedelta(microseconds=1)).review_required_records == 1
    for invalid in (None, '2032-01-01', anniversary.replace(tzinfo=None),
                    anniversary.astimezone(timezone(timedelta(hours=-3)))):
        with pytest.raises(RequiredAuditError):
            runtime.sink.retention_diagnostic(as_of=invalid)
    assert runtime.sink.verify() == (scenario.request.request_id,)
    assert scenario.provider.generate_calls == 0
    future = replace(intent(scenario, runtime, replace(scenario.request, request_id='future')),
        started_at=datetime(9999, 1, 1, tzinfo=timezone.utc), completed_at=datetime(9999, 1, 1, tzinfo=timezone.utc))
    runtime.sink.record_confirmed(future)
    assert runtime.sink.retention_diagnostic(as_of=datetime(9999, 1, 2, tzinfo=timezone.utc)).review_required_records == 1
def test_calendar_review_retains_verify_only_chain_keys_after_rotation(p4):
    scenario, runtime = compose(p4)
    execute(scenario, runtime)
    path = p4[1]
    data = json.loads(path.read_text())
    old_id = data['active_chain_key_id']
    old_material = data['chain_keys'][old_id]['secret_b64']
    data['chain_keys'][old_id]['status'] = 'VERIFY_ONLY'
    data['active_chain_key_id'] = 'p4-synthetic-chain-v2'
    data['chain_keys']['p4-synthetic-chain-v2'] = {
        'status': 'ACTIVE', 'secret_b64': base64.b64encode(secrets.token_bytes(32)).decode()}
    path.write_text(json.dumps(data))
    scenario, rotated = compose(p4, create=False)
    execute(scenario, rotated, replace(scenario.request, request_id='after-rotation'))
    assert rotated.sink.retention_diagnostic(as_of=datetime(2032, 1, 2, tzinfo=timezone.utc)).required_chain_keys == 2
    assert hmac.compare_digest(json.loads(path.read_text())['chain_keys'][old_id]['secret_b64'], old_material)
    assert rotated.sink.inspect().records[0].key_id == old_id


def test_sqlite_page_envelope_refuses_real_growth_and_rolls_back(p4):
    _, runtime = compose(p4)
    connection = runtime.sink._connect()
    try:
        connection.execute('BEGIN IMMEDIATE')
        runtime.sink._admit_write(connection, pending_results=1)
        maximum = connection.execute('PRAGMA max_page_count').fetchone()[0]
        page_size = connection.execute('PRAGMA page_size').fetchone()[0]
        connection.execute('CREATE TABLE allocation_probe (value BLOB)')
        with pytest.raises(sqlite3.OperationalError, match='full'):
            connection.execute('INSERT INTO allocation_probe VALUES (zeroblob(?))', ((maximum + 1) * page_size,))
    finally:
        connection.close()
    assert runtime.sink.inspect().records == ()
    assert not runtime.sink.verify()


def test_p4_corruption_is_preserved_and_blocks_dispatch(p4):
    scenario, runtime = compose(p4)
    with sqlite3.connect(runtime.sink._path) as connection:
        connection.execute("UPDATE header SET head_mac='tampered'")
    before = runtime.sink._path.read_bytes()
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0
    assert runtime.sink._path.read_bytes() == before


def test_insufficient_cycle_capacity_blocks_before_dispatch(p4):
    with pytest.raises(RequiredAuditError):
        compose(p4, capacity=1)
    assert p4[0].path.exists()  # Exclusive creation evidence is preserved.
    assert p4[0].path.stat().st_size == 0


def test_runtime_refuses_intent_when_only_current_write_would_fit(p4):
    compose(p4)
    scenario, runtime = compose(p4, create=False, capacity=60 * 1024 * 1024)
    snapshot = runtime.sink.capacity_diagnostic()
    without_result = audit_capacity.admission(snapshot, runtime.sink._policy,
        page_size=4096, pending_results=0)
    assert without_result.state is CapacityState.NORMAL
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0
    assert runtime.sink.last_capacity_diagnostic.state is CapacityState.BLOCKED
    assert runtime.sink.last_capacity_diagnostic.reserved_results == 1
    assert runtime.sink.inspect().records == ()


def test_extra_schema_tree_is_refused_before_dispatch(p4):
    scenario, runtime = compose(p4)
    with sqlite3.connect(runtime.sink._path) as connection:
        connection.execute('CREATE INDEX unexpected ON events(request_id)')
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0


@pytest.mark.parametrize('failure', ['sizes', 'volume'])
def test_measurement_failures_are_sanitized_and_never_dispatch(p4, monkeypatch, failure):
    scenario, runtime = compose(p4)
    if failure == 'sizes':
        monkeypatch.setattr(windows_audit_capacity, '_file_sizes', Mock(side_effect=OSError('synthetic-private-error')))
    else:
        original = sqlite_audit.measure
        def unavailable_volume(connection, policy):
            connection.storage_lease.native.kernel.GetDiskFreeSpaceExW = Mock(return_value=0)
            return original(connection, policy)
        monkeypatch.setattr(sqlite_audit, 'measure', unavailable_volume)
    with pytest.raises(RequiredAuditError) as error:
        execute(scenario, runtime)
    assert 'synthetic-private-error' not in str(error.value)
    assert runtime.sink.capacity_diagnostic().state is CapacityState.UNAVAILABLE
    assert scenario.provider.generate_calls == 0


@pytest.mark.parametrize('failure', ['missing', 'unsupported'])
def test_no_valid_observer_blocks_fake_dispatch(p4, monkeypatch, failure):
    scenario, runtime = compose(p4)
    if failure == 'missing':
        monkeypatch.setattr(windows_audit_capacity, 'observe', None)
    else:
        monkeypatch.setattr(windows_audit_capacity, 'os', SimpleNamespace(name='posix'))
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert runtime.sink.capacity_diagnostic().state is CapacityState.UNAVAILABLE
    assert scenario.provider.generate_calls == 0


def test_native_occupancy_warning_has_exact_integer_threshold(p4):
    _, runtime = compose(p4)
    occupied = runtime.sink.capacity_diagnostic().occupied_bytes
    threshold = occupied * 5 // 4
    for limit, state in [(threshold + 1, CapacityState.NORMAL), (threshold, CapacityState.WARNING),
                         (threshold - 1, CapacityState.WARNING)]:
        _, reopened = compose(p4, create=False, capacity=limit)
        assert reopened.sink.capacity_diagnostic().state is state


@pytest.mark.parametrize('failure', ['io', 'full', 'sync'])
def test_persistence_failure_blocks_dispatch_and_rolls_back(p4, monkeypatch, failure):
    scenario, runtime = compose(p4)
    message = 'database or disk is full' if failure == 'full' else 'synthetic sync or IO error'
    def fail_commit(connection):
        if failure == 'io':
            # A concurrent monitor can update the informational last snapshot.
            runtime.sink.last_capacity_diagnostic = None
        raise sqlite3.OperationalError(message)
    monkeypatch.setattr(runtime.sink, '_commit', fail_commit)
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0
    assert runtime.sink.inspect().records == ()


def test_unexpected_artifact_blocks_and_diagnostics_do_not_expose_events(p4):
    storage, _ = p4
    scenario, runtime = compose(p4)
    (storage.root / 'unapproved').write_bytes(b'fixture')
    assert runtime.sink.capacity_diagnostic().state is CapacityState.UNAVAILABLE
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0
    assert not {'prompt', 'response', 'keys', 'request_id'} & set(asdict(runtime.sink.last_capacity_diagnostic))


def test_pending_result_reservation_survives_reopen_and_concurrency(p4):
    scenario, runtime = compose(p4, capacity=120 * 1024 * 1024)
    requests = [replace(scenario.request, request_id=f'parallel-{index}') for index in range(2)]
    def append(request):
        try:
            runtime.sink.record_confirmed(intent(scenario, runtime, request))
            return True
        except RequiredAuditError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(append, requests))
    assert sorted(outcomes) == [False, True]
    assert len(runtime.sink.verify()) == 1 and scenario.provider.generate_calls == 0
    _, reopened = compose(p4, create=False, capacity=120 * 1024 * 1024)
    with pytest.raises(RequiredAuditError):
        reopened.sink.record_confirmed(intent(scenario, reopened, replace(scenario.request, request_id='third')))
    assert len(reopened.sink.verify()) == 1


def test_result_can_spend_reserved_capacity_and_preserves_intent_on_failure(p4, monkeypatch):
    scenario, runtime = compose(p4, capacity=120 * 1024 * 1024)
    original = scenario.provider.generate
    with monkeypatch.context() as patch:
        async def fail_after_intent(*args, **kwargs):
            response = await original(*args, **kwargs)
            patch.setattr(sqlite_audit, 'measure', Mock(side_effect=OSError('synthetic disk loss')))
            return response
        patch.setattr(scenario.provider, 'generate', fail_after_intent)
        with pytest.raises(RequiredAuditError):
            execute(scenario, runtime)
        assert scenario.provider.generate_calls == 1
    assert runtime.sink.verify() == (scenario.request.request_id,)
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 1


def test_complete_cycle_fits_small_fixture_budget_and_releases_reservation(p4):
    scenario, runtime = compose(p4, capacity=120 * 1024 * 1024)
    execute(scenario, runtime)
    assert scenario.provider.generate_calls == 1
    assert runtime.sink.capacity_diagnostic().reserved_results == 0
    assert len(runtime.sink.inspect().records) == 2


def test_two_native_processes_compete_for_one_cycle_budget(p4):
    storage, path = p4
    _, runtime = compose(p4, capacity=120 * 1024 * 1024)
    descriptor = next(root.export() for root in disposable_roots() if storage.root.is_relative_to(root.path))
    program = '''
import sys
from pathlib import Path
from dataclasses import replace
import gemini_mock_isolation as offline
offline.pytest_load_initial_conftests(None, None, None)
from backend.database.disposable import adopt_disposable_root
adopt_disposable_root(sys.argv[1])
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.audit_demo import synthetic_financial_scenario, NOW
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from backend.application.services.ai_audit_telemetry import RequiredAuditError
storage = DisposableAuditStorage(Path(sys.argv[2]), key_directory=Path(sys.argv[3]))
configuration = load_private_audit_configuration(Path(sys.argv[4]))
configuration = replace(configuration, storage_policy=replace(configuration.storage_policy, capacity_bytes=120*1024*1024))
sink = SQLiteDemoAuditSink(storage.path, storage=storage, configuration=configuration)
scenario = synthetic_financial_scenario()
request = replace(scenario.request, request_id=sys.argv[5])
event = configuration.event_factory().intent(request=request, event_id=sys.argv[5], correlation_id='parallel', started_at=NOW, provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model')
try:
    sink.record_confirmed(event)
except RequiredAuditError:
    sys.exit(17)
'''
    children = [subprocess.Popen([sys.executable, '-c', program, descriptor, str(storage.root),
        str(storage.key_directory), str(path), f'native-{index}'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for index in range(2)]
    try:
        for child in children:
            child.communicate(timeout=30)
        assert sorted(child.returncode for child in children) == [0, 17]
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.communicate()
    assert len(runtime.sink.verify()) == 1


def test_oversized_intent_is_refused_before_provider(p4):
    scenario, runtime = compose(p4)
    request = replace(scenario.request, policy_versions=tuple(
        replace(scenario.request.policy_versions[0], name=f'policy-{index}', version='x' * 64)
        for index in range(MAX_EVENT_BYTES // 32)))
    with pytest.raises(RequiredAuditError):
        runtime.sink.record_confirmed(intent(scenario, runtime, request))
    assert not runtime.sink.inspect().records and scenario.provider.generate_calls == 0


def test_abrupt_exit_preserves_reserved_intent_without_replay(p4):
    storage, path = p4
    scenario, runtime = compose(p4)
    descriptor = next(root.export() for root in disposable_roots() if storage.root.is_relative_to(root.path))
    program = '''
import os, sys
from pathlib import Path
import gemini_mock_isolation as offline
offline.pytest_load_initial_conftests(None, None, None)
from backend.database.disposable import adopt_disposable_root
adopt_disposable_root(sys.argv[1])
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.audit_demo import synthetic_financial_scenario, NOW
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
storage = DisposableAuditStorage(Path(sys.argv[2]), key_directory=Path(sys.argv[3]))
scenario = synthetic_financial_scenario()
runtime = IsolatedAIRuntime.from_private_configuration(guard=scenario.guard(), configuration_path=Path(sys.argv[4]), audit_path=storage.path, storage=storage, providers=(scenario.provider,))
event = runtime.factory.intent(request=scenario.request, event_id='abrupt', correlation_id='abrupt', started_at=NOW, provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model')
runtime.sink.record_confirmed(event)
os._exit(29)
'''
    child = subprocess.run([sys.executable, '-c', program, descriptor, str(storage.root),
        str(storage.key_directory), str(path)], capture_output=True, timeout=30)
    assert child.returncode == 29
    assert runtime.sink.verify() == (scenario.request.request_id,)
    assert runtime.sink.capacity_diagnostic().reserved_results == 1
    with pytest.raises(RequiredAuditError):
        execute(scenario, runtime)
    assert scenario.provider.generate_calls == 0
