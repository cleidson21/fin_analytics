"""Portable P4 evaluation using storage observations with no filesystem authority."""
from dataclasses import asdict, replace
from datetime import datetime, timezone
import subprocess
import sys

import pytest

from backend.integrations.ai.audit_capacity import (
    AuditStoragePolicy, CapacityState, GIB, StorageObservation, admission, assess,
)


def observation(**changes):
    values = dict(checked_at=datetime(2026, 11, 17, tzinfo=timezone.utc),
                  logical_database_bytes=100, database_file_bytes=100,
                  journal_file_bytes=0, allocated_bytes=100,
                  volume_available_bytes=GIB, allocation_unit_bytes=4096)
    return StorageObservation(**(values | changes))


@pytest.mark.parametrize('occupied,state', [(799, CapacityState.NORMAL), (800, CapacityState.WARNING),
                                          (1000, CapacityState.BLOCKED)])
def test_synthetic_observation_obeys_integer_capacity_thresholds(occupied, state):
    facts = observation(allocated_bytes=occupied)
    result = assess(facts, AuditStoragePolicy(capacity_bytes=1000))
    assert result.state is state
    assert result.occupied_bytes == occupied
    assert result.checked_at == facts.checked_at


@pytest.mark.parametrize('changes,occupied', [
    ({'database_file_bytes': 200, 'journal_file_bytes': 50}, 250),
    ({'allocated_bytes': 400, 'journal_file_bytes': 50}, 400),
    ({'logical_database_bytes': 500, 'journal_file_bytes': 50}, 550),
])
def test_logical_physical_allocation_and_journal_keep_the_same_conservative_rule(changes, occupied):
    result = assess(observation(**changes), AuditStoragePolicy())
    assert result.occupied_bytes == occupied
    assert result.required_bytes is None


@pytest.mark.parametrize('changes', [
    {'allocated_bytes': -1}, {'journal_file_bytes': None}, {'database_file_bytes': True},
    {'logical_database_bytes': 1.5}, {'volume_available_bytes': 2**64},
    {'allocation_unit_bytes': 0}, {'checked_at': datetime(2026, 11, 17)},
])
def test_inconclusive_or_invalid_observations_are_refused(changes):
    with pytest.raises(ValueError):
        observation(**changes)


def test_result_reserve_is_identical_for_synthetic_observations():
    snapshot = assess(observation(), AuditStoragePolicy())
    without_result = admission(snapshot, AuditStoragePolicy(), page_size=4096, pending_results=0)
    with_result = admission(snapshot, AuditStoragePolicy(), page_size=4096, pending_results=1)
    assert with_result.required_bytes > without_result.required_bytes
    constrained = AuditStoragePolicy(capacity_bytes=60 * 1024 * 1024)
    assert admission(snapshot, constrained, page_size=4096, pending_results=0).state is CapacityState.NORMAL
    blocked = admission(snapshot, constrained, page_size=4096, pending_results=1)
    assert blocked.state is CapacityState.BLOCKED
    assert blocked.reserved_results == 1


def test_unavailable_observation_or_volume_never_grants_admission():
    with pytest.raises(ValueError):
        assess(None, AuditStoragePolicy())
    snapshot = assess(observation(volume_available_bytes=0), AuditStoragePolicy())
    assert snapshot.state is CapacityState.BLOCKED
    unavailable = replace(snapshot, state=CapacityState.UNAVAILABLE)
    with pytest.raises(ValueError):
        admission(unavailable, AuditStoragePolicy(), page_size=4096, pending_results=0)
    with pytest.raises(ValueError):
        admission(snapshot, AuditStoragePolicy(), page_size=4096, pending_results=0, current_writes=-1)
    with pytest.raises(ValueError):
        admission(snapshot, AuditStoragePolicy(), page_size=True, pending_results=0)
    assert set(asdict(snapshot)) == {
        'checked_at', 'capacity_bytes', 'state', 'code', 'logical_database_bytes', 'database_file_bytes',
        'journal_file_bytes', 'allocated_bytes', 'occupied_bytes', 'volume_available_bytes',
        'allocation_unit_bytes', 'required_bytes', 'reserved_results',
    }


def test_policy_import_and_admission_work_with_native_modules_and_io_prohibited():
    script = '''
import sys
class RejectNative:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'ctypes' or 'windows_audit' in fullname:
            raise AssertionError('Native dependency reached portable policy')
sys.meta_path.insert(0, RejectNative())
from backend.integrations.ai.audit_capacity import AuditStoragePolicy, StorageObservation, assess, admission
from datetime import datetime, timezone
def no_io(event, arguments):
    if event in {'open', 'sqlite3.connect', 'socket.connect', 'socket.getaddrinfo', 'os.listdir', 'os.scandir'}:
        raise AssertionError('IO reached portable evaluation')
sys.addaudithook(no_io)
facts = StorageObservation(datetime(2026, 11, 17, tzinfo=timezone.utc), 0, 0, 0, 0, 2**30, 4096)
policy = AuditStoragePolicy()
result = admission(assess(facts, policy), policy, page_size=4096, pending_results=1)
assert result.state.value == 'NORMAL' and result.reserved_results == 1
print('PORTABLE_POLICY_PASS')
'''
    result = subprocess.run([sys.executable, '-B', '-c', script], text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'PORTABLE_POLICY_PASS'
