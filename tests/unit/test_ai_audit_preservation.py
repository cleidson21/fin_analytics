from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import json
import multiprocessing as mp
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
from types import MappingProxyType
from threading import Event
from unittest.mock import Mock
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.database.disposable import disposable_roots
from backend.integrations.ai.audit_evidence import DisposableEvidenceDirectory, EvidenceUnavailable
from backend.integrations.ai.audit_preservation import (
    AuditPreservation, DisposableReferenceAuthority, PreservationState, digest, verify_document,
)
from backend.integrations.ai.audit_backup import create_backup, verify_backup, diagnose_storage, simulate_restore
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from test_ai_audit_storage import boundary as boundary
from test_ai_audit_capacity import p4 as p4, compose, execute, intent
from test_windows_audit_custody import fixture_dacl
from p5_reference_fixture import ReferenceProcess, WriterReferencePort, abrupt_writer


@dataclass
class Parts:
    scenario: object
    runtime: object
    owner: object
    controller: object
    base: Path
    configuration: object


def directory(base, name):
    path = base / name
    path.mkdir()
    fixture_dacl(path)
    return path


def new_storage(parts, prefix):
    return DisposableAuditStorage(directory(parts.base, prefix + '-' + uuid4().hex),
                                  key_directory=parts.runtime.sink._storage.key_directory)


@pytest.fixture
def parts(p4):
    scenario, initial = compose(p4)
    storage, _ = p4
    base = storage.root.parent
    evidence = DisposableEvidenceDirectory(directory(base, 'checkpoints'))
    reference = directory(base, 'reference')
    descriptor = next(root.export() for root in disposable_roots() if base.is_relative_to(root.path))
    owner = ReferenceProcess(reference, descriptor, initial.sink.chain_snapshot().point())
    try:
        controller = AuditPreservation(owner.port, owner.port.public_key, evidence, active_storage=storage)
        controller.cache(owner.initial_checkpoint)
        runtime = IsolatedAIRuntime.from_private_configuration(guard=scenario.guard(),
            configuration_path=p4[1], audit_path=storage.path, storage=storage, preservation=controller,
            providers=(scenario.provider,))
        yield Parts(scenario, runtime, owner, controller, base, runtime.sink._configuration)
    finally:
        owner.close()


def run(parts, request_id=None):
    request = replace(parts.scenario.request, request_id=request_id) if request_id else None
    return execute(parts.scenario, parts.runtime, request)


def backup(parts):
    destination = new_storage(parts, 'backup')
    manifests = DisposableEvidenceDirectory(directory(parts.base, 'manifests-' + uuid4().hex))
    return create_backup(parts.runtime.sink, destination, manifests)


def replace_active(parts, data):
    path = parts.runtime.sink._path
    replacement = parts.base / ('replacement-' + uuid4().hex)
    replacement.write_bytes(data)
    os.replace(replacement, path)
    storage = DisposableAuditStorage(path.parent, key_directory=parts.runtime.sink._storage.key_directory)
    return SQLiteDemoAuditSink(path, storage=storage, configuration=parts.configuration)


def test_empty_store_and_separate_authority_are_verified(parts):
    assert parts.owner.process.pid != os.getpid()
    snapshot = parts.runtime.sink.chain_snapshot()
    assert snapshot.sequence == 0 and snapshot.prefix_macs == (snapshot.chain_id,)
    assert parts.controller.diagnose(snapshot).state is PreservationState.VERIFIED
    assert not hasattr(parts.owner.port, 'bootstrap') and not hasattr(parts.owner.port, '_key')
    checkpoint, pending = parts.owner.port.current()
    assert pending is None
    body = verify_document(checkpoint, parts.owner.port.public_key, 'CHECKPOINT')
    assert body['store_id'] == snapshot.store_id
    assert not {'keys', 'prompt', 'response', 'token', 'context'} & set(body)


def test_uncertain_reference_reply_invalidates_the_fixture_channel():
    connection = Mock()
    connection.poll.return_value = False
    port = WriterReferencePort(connection, Ed25519PrivateKey.generate().public_key().public_bytes_raw())
    with pytest.raises(EvidenceUnavailable):
        port.current()
    connection.poll.return_value = True
    connection.recv.return_value = (True, (b'stale-reference', None))
    with pytest.raises(EvidenceUnavailable):
        port.current()
    assert connection.send.call_count == 1


def test_complete_fake_cycle_checkpoints_each_confirmed_event(parts):
    run(parts)
    snapshot = parts.runtime.sink.chain_snapshot()
    assert snapshot.sequence == 2 and snapshot.unresolved_count == 0
    assert parts.scenario.provider.generate_calls == 1
    assert parts.controller.diagnose(snapshot).state is PreservationState.VERIFIED
    assert len(parts.controller.checkpoints.names()) == 3
    assert parts.owner.anchor().pending is None


@pytest.mark.parametrize('failure', ['missing-reference', 'tampered-checkpoint', 'unknown-format', 'wrong-key'])
def test_invalid_reference_blocks_fake_dispatch(parts, monkeypatch, failure):
    checkpoint, _ = parts.owner.port.current()
    if failure == 'missing-reference':
        monkeypatch.setattr(parts.owner.port, 'current', Mock(side_effect=EvidenceUnavailable()))
        expected = PreservationState.REFERENCE_UNAVAILABLE
    elif failure == 'wrong-key':
        parts.controller.public_key = None
        assert diagnose_storage(parts.runtime.sink).state is PreservationState.CHECKPOINT_INVALID
        parts.controller.public_key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
        expected = PreservationState.CHECKPOINT_INVALID
    else:
        value = json.loads(checkpoint)
        if failure == 'unknown-format':
            value['body']['format'] = 99
        else:
            value['body']['chain_mac'] = '0' * 64
        monkeypatch.setattr(parts.owner.port, 'current', lambda: (json.dumps(value).encode(), None))
        expected = PreservationState.CHECKPOINT_INVALID
    assert diagnose_storage(parts.runtime.sink).state is expected
    with pytest.raises(RequiredAuditError):
        run(parts)
    assert parts.scenario.provider.generate_calls == 0


@pytest.mark.parametrize('replace_cache', [False, True])
def test_whole_valid_database_rollback_detected_against_independent_head(parts, replace_cache):
    old = backup(parts).storage.path.read_bytes()
    old_checkpoint = parts.owner.initial_checkpoint
    run(parts)
    raw = replace_active(parts, old)
    if replace_cache:
        for path in parts.controller.checkpoints.root.iterdir():
            path.unlink()  # Own synthetic cache only; independent actor remains alive.
        parts.controller.cache(old_checkpoint)
    snapshot = raw.chain_snapshot()
    assert snapshot.sequence == 0
    assert parts.controller.diagnose(snapshot).state is PreservationState.ROLLBACK_DETECTED
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(raw._path, storage=raw._storage, configuration=parts.configuration,
                            preservation=parts.controller)
    assert verify_document(parts.owner.port.current()[0], parts.controller.public_key, 'CHECKPOINT')['sequence'] == 2


def test_valid_fork_is_diverged_and_foreign_target_cannot_advance(parts):
    old = backup(parts).storage.path.read_bytes()
    run(parts)
    raw = replace_active(parts, old)
    runtime = IsolatedAIRuntime(guard=parts.scenario.guard(), audit_sink=raw,
        event_factory=parts.configuration.event_factory(), providers=(parts.scenario.provider,))
    execute(parts.scenario, runtime, replace(parts.scenario.request, request_id='fork'))
    snapshot = raw.chain_snapshot()
    assert snapshot.sequence == 2
    assert parts.controller.diagnose(snapshot).state is PreservationState.DIVERGED
    checkpoint, _ = parts.owner.port.current()
    wrong = dict(snapshot.point(), store_id=uuid4().hex, sequence=3)
    with pytest.raises(EvidenceUnavailable):
        parts.owner.port.prepare(digest(checkpoint), wrong)


@pytest.mark.parametrize('stage', ['before-commit', 'after-commit', 'lost-prepare-reply', 'lost-complete-reply', 'cache'])
def test_transition_failures_are_contained_without_retry_or_dispatch(parts, monkeypatch, stage):
    sink = parts.runtime.sink
    if stage == 'before-commit':
        monkeypatch.setattr(sink, '_commit', Mock(side_effect=OSError('synthetic failure')))
    elif stage == 'after-commit':
        monkeypatch.setattr(sink, '_confirm', Mock(side_effect=OSError('synthetic failure')))
    elif stage == 'cache':
        monkeypatch.setattr(parts.controller.checkpoints, 'put', Mock(side_effect=OSError('synthetic failure')))
    else:
        method = 'prepare' if stage == 'lost-prepare-reply' else 'complete'
        original = getattr(parts.owner.port, method)
        def lost(*args):
            original(*args)
            raise EvidenceUnavailable()
        monkeypatch.setattr(parts.owner.port, method, lost)
    with pytest.raises(RequiredAuditError):
        run(parts)
    assert parts.scenario.provider.generate_calls == 0
    assert diagnose_storage(sink).state is PreservationState.INCOMPLETE
    count = len(parts.controller.checkpoints.names())
    assert diagnose_storage(sink).state is PreservationState.INCOMPLETE
    assert len(parts.controller.checkpoints.names()) == count
    with pytest.raises(RequiredAuditError):
        run(parts, 'retry-denied')
    assert parts.scenario.provider.generate_calls == 0


@pytest.mark.parametrize('phase', ['before-commit', 'after-commit'])
def test_abrupt_p5_writer_exit_keeps_prepared_reference_and_intent(parts, phase):
    sink = parts.runtime.sink
    descriptor = next(root.export() for root in disposable_roots() if parts.base.is_relative_to(root.path))
    process = mp.get_context('spawn').Process(target=abrupt_writer, args=(parts.owner.writer,
        parts.controller.public_key, str(sink._storage.root), str(sink._storage.key_directory),
        str(parts.controller.checkpoints.root), descriptor, str(parts.configuration.path), phase))
    process.start()
    process.join(20)
    if process.is_alive():
        process.kill()
        process.join()
    assert process.exitcode == (38 if phase == 'before-commit' else 37)
    if phase == 'before-commit':
        journal = sink._path.with_name(sink._path.name + '-journal')
        before = journal.read_bytes()
        assert diagnose_storage(sink).state is PreservationState.RECOVERY_REQUIRED
        assert journal.read_bytes() == before
    else:
        assert sink.chain_snapshot().sequence == 1
        assert diagnose_storage(sink).state is PreservationState.INCOMPLETE
    assert parts.owner.port.current()[1] is not None
    with pytest.raises(RequiredAuditError):
        run(parts)
    assert parts.scenario.provider.generate_calls == 0


def test_final_failure_preserves_external_uncertainty(parts, monkeypatch):
    sink = parts.runtime.sink
    original = sink._commit
    calls = []
    def commit(connection):
        calls.append(True)
        if len(calls) == 2:
            raise OSError('synthetic result failure')
        original(connection)
    monkeypatch.setattr(sink, '_commit', commit)
    with pytest.raises(RequiredAuditError):
        run(parts)
    assert parts.scenario.provider.generate_calls == 1
    assert sink.chain_snapshot().unresolved_count == 1
    assert diagnose_storage(sink).state is PreservationState.INCOMPLETE
    with pytest.raises(RequiredAuditError):
        run(parts, 'no-replay')
    assert parts.scenario.provider.generate_calls == 1


def test_consistent_backup_manifest_and_copy_recovery(parts):
    run(parts)
    artifact = backup(parts)
    source_before = parts.runtime.sink._path.read_bytes()
    diagnosis = verify_backup(artifact, parts.configuration, parts.controller)
    assert diagnosis.state is PreservationState.VERIFIED and diagnosis.candidate_verified
    destination = new_storage(parts, 'restore')
    result = simulate_restore(artifact, parts.configuration, parts.controller, destination)
    assert result.state is PreservationState.RECOVERY_REQUIRED and result.candidate_verified
    assert parts.runtime.sink._path.read_bytes() == source_before
    restored = SQLiteDemoAuditSink(destination.path, storage=destination, configuration=parts.configuration)
    assert restored.chain_snapshot() == parts.runtime.sink.chain_snapshot()
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(destination.path, storage=destination, configuration=parts.configuration,
                            preservation=parts.controller)
    assert parts.scenario.provider.generate_calls == 1


@pytest.mark.parametrize('damage', ['manifest', 'truncated', 'changed-file', 'missing-history-key', 'journal'])
def test_bad_backup_candidates_refused(parts, damage):
    run(parts)
    artifact = backup(parts)
    configuration = parts.configuration
    if damage == 'manifest':
        path = artifact.manifests.root / artifact.manifest_name
        value = json.loads(path.read_bytes())
        value['body']['file_sha256'] = '0' * 64
        path.write_text(json.dumps(value))
    elif damage == 'missing-history-key':
        configuration = replace(configuration, chain_keys=MappingProxyType({'synthetic-missing': secrets.token_bytes(32)}),
                                active_chain_key_id='synthetic-missing')
    elif damage == 'changed-file':
        foreign = new_storage(parts, 'foreign-store')
        other = SQLiteDemoAuditSink(foreign.path, storage=foreign, configuration=configuration, create=True)
        assert other.chain_snapshot().store_id != parts.runtime.sink.chain_snapshot().store_id
        artifact.storage.path.write_bytes(foreign.path.read_bytes())
    elif damage == 'journal':
        artifact.storage.path.with_name(artifact.storage.path.name + '-journal').write_bytes(b'synthetic incomplete journal')
    else:
        data = artifact.storage.path.read_bytes()
        artifact.storage.path.write_bytes(data[:100])
    diagnosis = verify_backup(artifact, configuration, parts.controller)
    assert not diagnosis.candidate_verified
    with pytest.raises(EvidenceUnavailable):
        simulate_restore(artifact, configuration, parts.controller, new_storage(parts, 'refused'))


def test_old_valid_backup_cannot_lower_trusted_position(parts):
    artifact = backup(parts)
    run(parts)
    diagnosis = verify_backup(artifact, parts.configuration, parts.controller)
    assert diagnosis.candidate_verified and diagnosis.state is PreservationState.RECOVERY_REQUIRED
    assert diagnosis.position == 0 and diagnosis.trusted_position == 2
    with pytest.raises(EvidenceUnavailable):
        simulate_restore(artifact, parts.configuration, parts.controller, new_storage(parts, 'old-refused'))


def test_corrupt_source_can_be_assessed_using_preserved_current_backup(parts):
    run(parts)
    artifact = backup(parts)
    parts.runtime.sink._path.write_bytes(b'synthetic corruption')
    assert diagnose_storage(parts.runtime.sink).state is PreservationState.RECOVERY_REQUIRED
    result = simulate_restore(artifact, parts.configuration, parts.controller, new_storage(parts, 'salvage-copy'))
    assert result.candidate_verified
    assert parts.runtime.sink._path.read_bytes() == b'synthetic corruption'


def test_incomplete_intent_backup_and_restore_do_not_resolve_dispatch(parts):
    sink = parts.runtime.sink
    sink.record_confirmed(intent(parts.scenario, parts.runtime))
    assert diagnose_storage(sink).state is PreservationState.INCOMPLETE
    artifact = backup(parts)
    assert verify_backup(artifact, parts.configuration, parts.controller).state is PreservationState.INCOMPLETE
    destination = new_storage(parts, 'incomplete-copy')
    result = simulate_restore(artifact, parts.configuration, parts.controller, destination)
    assert result.state is PreservationState.RECOVERY_REQUIRED and result.unresolved_count == 1
    assert parts.scenario.provider.generate_calls == 0


@pytest.mark.parametrize('failure', ['space', 'create'])
def test_backup_space_failure_preserves_source_and_creates_no_manifest(parts, monkeypatch, failure):
    from backend.integrations.ai import audit_backup
    destination = new_storage(parts, 'space-failed')
    manifests = DisposableEvidenceDirectory(directory(parts.base, 'space-manifests'))
    before = parts.runtime.sink._path.read_bytes()
    if failure == 'space':
        monkeypatch.setattr(audit_backup, 'require_space', Mock(side_effect=EvidenceUnavailable()))
    else:
        user = fixture_dacl(destination.root)
        fixture_dacl(destination.root, f'(D;;0x2;;;{user})(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)')
    with pytest.raises(EvidenceUnavailable):
        create_backup(parts.runtime.sink, destination, manifests)
    assert not destination.path.exists() and not manifests.names()
    assert parts.runtime.sink._path.read_bytes() == before


def test_native_evidence_permissions_and_links_fail_closed(parts):
    name = 'checkpoint-' + digest(parts.owner.initial_checkpoint) + '.json'
    path = parts.controller.checkpoints.root / name
    os.link(path, parts.base / 'linked-checkpoint')
    with pytest.raises(RequiredAuditError):
        run(parts)
    assert parts.scenario.provider.generate_calls == 0


def test_native_junction_cannot_redirect_evidence_directory(parts):
    link = parts.base / 'junction-evidence'
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
        'New-Item -ItemType Junction -Path $env:P5_LINK -Target $env:P5_TARGET -ErrorAction Stop | Out-Null'],
        env={**os.environ, 'P5_LINK': str(link), 'P5_TARGET': str(parts.controller.checkpoints.root)},
        capture_output=True, timeout=20)
    assert result.returncode == 0, 'Synthetic junction creation failed'
    try:
        with pytest.raises(EvidenceUnavailable):
            DisposableEvidenceDirectory(link)
    finally:
        link.rmdir()  # Remove this fixture junction itself, without traversing its target.


def test_native_reference_create_denial_taints_authority_without_dispatch(parts):
    reference = parts.base / 'reference'
    user = fixture_dacl(reference)
    fixture_dacl(reference, f'(D;;0x2;;;{user})(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)')
    with pytest.raises(RequiredAuditError):
        run(parts)
    assert parts.scenario.provider.generate_calls == 0
    assert diagnose_storage(parts.runtime.sink).state is PreservationState.REFERENCE_UNAVAILABLE


def test_authority_restart_requires_exact_owner_anchor_and_refuses_lower_history(parts):
    directory_ = DisposableEvidenceDirectory(directory(parts.base, 'local-authority'))
    key = Ed25519PrivateKey.generate()
    service = DisposableReferenceAuthority(directory_, key)
    point = parts.runtime.sink.chain_snapshot().point()
    service.bootstrap(point)
    old_anchor = service.anchor()
    checkpoint = service.current()[0]
    prepared = service.prepare(digest(checkpoint), dict(point, sequence=1, chain_mac='1' * 64))
    pending_anchor = service.anchor()
    reopened = DisposableReferenceAuthority(directory_, key, anchor=pending_anchor)
    assert reopened.current()[1] == prepared
    with pytest.raises(EvidenceUnavailable):
        DisposableReferenceAuthority(directory_, key, anchor=old_anchor)
    with pytest.raises(EvidenceUnavailable):
        DisposableReferenceAuthority(directory_, key, anchor=replace(pending_anchor, pending=None))
    with pytest.raises(EvidenceUnavailable):
        service.prepare(digest(checkpoint), point)
    with pytest.raises(EvidenceUnavailable):
        DisposableReferenceAuthority(directory_, key)


def test_reference_file_rollback_cannot_reset_live_independent_anchor(parts):
    reference = parts.base / 'reference'
    old = {path.name: path.read_bytes() for path in reference.iterdir()}
    run(parts)
    for path in reference.iterdir():
        path.unlink()  # Synthetic authority files only; live anchor is a different domain.
    for name, content in old.items():
        (reference / name).write_bytes(content)
    assert diagnose_storage(parts.runtime.sink).state is PreservationState.REFERENCE_UNAVAILABLE
    with pytest.raises(RequiredAuditError):
        run(parts, 'rollback-blocked')
    assert parts.scenario.provider.generate_calls == 1


def test_backup_holds_snapshot_boundary_against_cooperating_writer(parts, monkeypatch):
    from backend.integrations.ai import audit_backup
    run(parts)
    entered, release = Event(), Event()
    original = audit_backup._snapshot_copy
    def paused(*args):
        entered.set()
        assert release.wait(10)
        return original(*args)
    monkeypatch.setattr(audit_backup, '_snapshot_copy', paused)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(backup, parts)
        try:
            assert entered.wait(10)
            with pytest.raises(RequiredAuditError):
                run(parts, 'writer-during-backup')
        finally:
            release.set()
        artifact = future.result(timeout=20)
    assert verify_backup(artifact, parts.configuration, parts.controller).candidate_verified
    assert parts.runtime.sink.chain_snapshot().sequence == 2
    assert parts.scenario.provider.generate_calls == 1


def test_signing_port_rejects_unknown_metadata_and_lower_positions(parts):
    checkpoint, _ = parts.owner.port.current()
    point = parts.runtime.sink.chain_snapshot().point()
    with pytest.raises(EvidenceUnavailable):
        parts.owner.port.prepare(digest(checkpoint), point)
    with pytest.raises(EvidenceUnavailable):
        parts.owner.port.seal_backup({'checkpoint': digest(checkpoint), 'point': point,
                                     'prompt': 'forbidden-synthetic-marker'})
    assert parts.owner.port.current()[0] == checkpoint


def test_authenticated_reference_with_incompatible_hmac_key_is_diverged(parts):
    evidence = DisposableEvidenceDirectory(directory(parts.base, 'alternate-reference'))
    signer = Ed25519PrivateKey.generate()
    service = DisposableReferenceAuthority(evidence, signer)
    snapshot = parts.runtime.sink.chain_snapshot()
    checkpoint = service.bootstrap(dict(snapshot.point(), key_id='synthetic-incompatible-key'))
    assert verify_document(checkpoint, service.public_key, 'CHECKPOINT')['sequence'] == 0
    cache = DisposableEvidenceDirectory(directory(parts.base, 'alternate-checkpoints'))
    controller = AuditPreservation(service, service.public_key, cache, active_storage=parts.runtime.sink._storage)
    controller.cache(checkpoint)
    assert controller.diagnose(snapshot).state is PreservationState.DIVERGED


def test_backup_rejects_inconsistent_snapshot_and_extra_schema(parts, monkeypatch):
    from backend.integrations.ai import audit_backup
    original = audit_backup._snapshot_copy
    def inconsistent(*args):
        return replace(original(*args), sequence=99)
    with monkeypatch.context() as patch:
        patch.setattr(audit_backup, '_snapshot_copy', inconsistent)
        with pytest.raises(EvidenceUnavailable):
            backup(parts)
    with sqlite3.connect(parts.runtime.sink._path) as connection:
        connection.execute('CREATE TABLE forbidden (value TEXT)')
    with pytest.raises(EvidenceUnavailable):
        backup(parts)


def test_p5_composition_rejects_real_provider_types_without_sdk_dispatch(parts):
    from backend.integrations.ai.gemini_provider import GeminiAIProvider
    from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
    provider = object.__new__(GeminiAIProvider)
    with pytest.raises(AIContractError) as error:
        IsolatedAIRuntime(guard=parts.scenario.guard(), audit_sink=parts.runtime.sink,
            event_factory=parts.runtime.factory, providers=(provider,))
    assert error.value.code is AIErrorCode.PROVIDER_UNAVAILABLE


def test_cooperating_writers_preserve_monotonic_reference(parts):
    def attempt(index):
        try:
            run(parts, f'parallel-{index}')
            return True
        except RequiredAuditError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert any(results)
    snapshot = parts.runtime.sink.chain_snapshot()
    assert snapshot.sequence == 2 * sum(results) and snapshot.unresolved_count == 0
    assert parts.controller.diagnose(snapshot).state is PreservationState.VERIFIED
