"""P5 consistent backups and contained recovery assessment for admitted storage tiers."""
from dataclasses import dataclass
from datetime import datetime, timezone
import os
import sqlite3
from uuid import uuid4

from backend.integrations.ai.audit_evidence import (
    DisposableEvidenceDirectory, EvidenceUnavailable, hash_database, require_space,
)
from backend.integrations.ai.audit_preservation import (
    PreservationDiagnostic, PreservationState, digest, verify_document,
)
from backend.integrations.ai.audit_storage import DisposableAuditStorage, OperationalAuditStorage
from backend.integrations.ai.sqlite_audit import AUDIT_SCHEMA_OBJECTS, SQLiteDemoAuditSink


@dataclass(frozen=True)
class BackupArtifact:
    storage: object
    manifests: DisposableEvidenceDirectory
    manifest_name: str


@dataclass(frozen=True)
class RecoveryDiagnostic:
    state: PreservationState
    candidate_verified: bool = False
    position: int | None = None
    trusted_position: int | None = None
    unresolved_count: int | None = None


def _sink_type(storage):
    """Keep backup and restore on the exact tier admitted by the storage boundary."""
    if type(storage) is DisposableAuditStorage:
        return SQLiteDemoAuditSink
    if type(storage) is OperationalAuditStorage:
        from backend.integrations.ai.operational_audit import OperationalSQLiteAuditSink
        return OperationalSQLiteAuditSink
    raise EvidenceUnavailable()


def _disjoint(*paths):
    for index, path in enumerate(paths):
        for other in paths[index + 1:]:
            if path.is_relative_to(other) or other.is_relative_to(path):
                raise EvidenceUnavailable()


def _snapshot_copy(source, destination):
    if source._policy is None or source._storage is None:
        raise EvidenceUnavailable()
    if type(source) is not _sink_type(source._storage) or _sink_type(destination) is not type(source):
        raise EvidenceUnavailable()
    if source._path.with_name(source._path.name + '-journal').exists():
        raise EvidenceUnavailable()
    _disjoint(source._storage.root, destination.root, destination.key_directory)
    source_connection = source._connect(read_only=True)
    try:
        source_connection.execute('BEGIN')
        snapshot = _checked_snapshot(source, source_connection)
        page_size = source_connection.execute('PRAGMA page_size').fetchone()[0]
        pages = source_connection.execute('PRAGMA page_count').fetchone()[0]
        with destination.hold() as lease:
            require_space(lease.native, destination.root, 2 * pages * page_size + 2**22)
            with destination.path.open('xb'):
                pass
            lease.check()
            target = sqlite3.connect(destination.path.as_uri() + '?mode=rw', uri=True, isolation_level=None, timeout=1)
            try:
                target.execute('PRAGMA synchronous=FULL')
                target.execute('PRAGMA temp_store=MEMORY')
                if (target.execute('PRAGMA synchronous').fetchone()[0] != 2
                        or target.execute('PRAGMA journal_mode').fetchone()[0] != 'delete'):
                    raise EvidenceUnavailable()
                target.execute(f'PRAGMA max_page_count={pages}')
                def progress(status, remaining, total):
                    if status not in {sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE} or total != pages:
                        raise EvidenceUnavailable()
                source_connection.backup(target, pages=256, progress=progress, sleep=0)
            finally:
                target.close()
            with destination.path.open('r+b') as stream:
                os.fsync(stream.fileno())
            copy = type(source)(destination.path, storage=destination, configuration=source._configuration)
            if _backup_snapshot(copy) != snapshot:
                raise EvidenceUnavailable()
            return snapshot
    finally:
        source_connection.close()


def _checked_snapshot(source, connection):
    if (set(connection.execute('SELECT type,name FROM sqlite_schema')) != AUDIT_SCHEMA_OBJECTS
            or connection.execute('PRAGMA integrity_check').fetchall() != [('ok',)]):
        raise EvidenceUnavailable()
    return source._snapshot(*source._verified_rows(connection))


def _backup_snapshot(source):
    connection = source._connect(read_only=True)
    try:
        connection.execute('BEGIN')
        return _checked_snapshot(source, connection)
    finally:
        connection.close()


def create_backup(source, destination, manifests):
    try:
        return _create_backup(source, destination, manifests)
    except Exception:
        raise EvidenceUnavailable() from None


def _create_backup(source, destination, manifests):
    preservation = source.preservation
    if preservation is None or type(source) is not _sink_type(source._storage) or _sink_type(destination) is not type(source):
        raise EvidenceUnavailable()
    _disjoint(source._storage.root, destination.root, manifests.root,
              preservation.checkpoints.root, destination.key_directory)
    with source._storage.hold():
        snapshot = source.chain_snapshot()
        preservation.require_verified(snapshot)
        checkpoint, pending = preservation.reference.current()
        if pending is not None:
            raise EvidenceUnavailable()
        copied = _snapshot_copy(source, destination)
        if copied != snapshot:
            raise EvidenceUnavailable()
        file_hash, size = hash_database(destination)
        body = {'backup_id': uuid4().hex, 'point': snapshot.point(), 'checkpoint': digest(checkpoint),
            'chain_keys': list(snapshot.chain_keys), 'scope_keys': list(snapshot.scope_keys),
            'file_sha256': file_hash, 'file_bytes': size, 'created_at': datetime.now(timezone.utc).isoformat(),
            'validation': 'VERIFIED'}
        manifest = preservation.reference.seal_backup(body)
        if verify_document(manifest, preservation.public_key, 'BACKUP') != dict(body, format=1,
                kind='BACKUP', verification_key=digest(preservation.public_key)):
            raise EvidenceUnavailable()
        name = 'manifest-' + body['backup_id'] + '.json'
        manifests.put(name, manifest)
        artifact = BackupArtifact(destination, manifests, name)
        diagnosis = verify_backup(artifact, source._configuration, preservation)
        if not diagnosis.candidate_verified or diagnosis.state not in {PreservationState.VERIFIED, PreservationState.INCOMPLETE}:
            raise EvidenceUnavailable()
        return artifact


def verify_backup(artifact, configuration, preservation):
    try:
        _disjoint(artifact.storage.root, artifact.manifests.root, artifact.storage.key_directory,
                  preservation.checkpoints.root, preservation._active_root)
        with artifact.storage.hold():
            if artifact.storage.path.with_name(artifact.storage.path.name + '-journal').exists():
                raise EvidenceUnavailable()
            manifest = verify_document(artifact.manifests.read(artifact.manifest_name), preservation.public_key, 'BACKUP')
            expected_fields = {'format', 'kind', 'verification_key', 'backup_id', 'point', 'checkpoint',
                'chain_keys', 'scope_keys', 'file_sha256', 'file_bytes', 'created_at', 'validation'}
            if set(manifest) != expected_fields or manifest['validation'] != 'VERIFIED':
                raise EvidenceUnavailable()
            file_hash, size = hash_database(artifact.storage)
            if manifest['file_sha256'] != file_hash or manifest['file_bytes'] != size:
                raise EvidenceUnavailable()
            copy = _sink_type(artifact.storage)(artifact.storage.path, storage=artifact.storage, configuration=configuration)
            snapshot = _backup_snapshot(copy)
            if (snapshot.point() != manifest['point'] or list(snapshot.chain_keys) != manifest['chain_keys']
                    or list(snapshot.scope_keys) != manifest['scope_keys']):
                raise EvidenceUnavailable()
            checkpoint = preservation.reference.lookup(manifest['checkpoint'])
            body = verify_document(checkpoint, preservation.public_key, 'CHECKPOINT')
            if any(body[key] != value for key, value in snapshot.point().items()):
                raise EvidenceUnavailable()
            continuity = preservation.diagnose(snapshot)
            state = continuity.state
            if state is PreservationState.ROLLBACK_DETECTED:
                state = PreservationState.RECOVERY_REQUIRED
            if state is PreservationState.VERIFIED and snapshot.unresolved_count:
                state = PreservationState.INCOMPLETE
            return RecoveryDiagnostic(state, True, snapshot.sequence, continuity.trusted_position, snapshot.unresolved_count)
    except Exception:
        return RecoveryDiagnostic(PreservationState.RECOVERY_REQUIRED)


def diagnose_storage(source):
    try:
        snapshot = source.chain_snapshot()
        if source.preservation is None:
            return PreservationDiagnostic(PreservationState.REFERENCE_UNAVAILABLE, snapshot.sequence)
        result = source.preservation.diagnose(snapshot)
        if result.state is PreservationState.VERIFIED and snapshot.unresolved_count:
            return PreservationDiagnostic(PreservationState.INCOMPLETE, snapshot.sequence,
                                          result.trusted_position, snapshot.unresolved_count)
        return result
    except Exception:
        return PreservationDiagnostic(PreservationState.RECOVERY_REQUIRED)


def simulate_restore(artifact, configuration, preservation, destination):
    """Create a new copy only. The result never carries active runtime authority."""
    try:
        return _restore_copy(artifact, configuration, preservation, destination)
    except Exception:
        raise EvidenceUnavailable() from None


def _restore_copy(artifact, configuration, preservation, destination):
    if _sink_type(artifact.storage) is not _sink_type(destination):
        raise EvidenceUnavailable()
    _disjoint(artifact.storage.root, destination.root, preservation._active_root,
              artifact.manifests.root, preservation.checkpoints.root, destination.key_directory)
    with artifact.storage.hold():
        diagnosis = verify_backup(artifact, configuration, preservation)
        if not diagnosis.candidate_verified or diagnosis.state not in {PreservationState.VERIFIED, PreservationState.INCOMPLETE}:
            raise EvidenceUnavailable()
        source = _sink_type(artifact.storage)(artifact.storage.path, storage=artifact.storage, configuration=configuration)
        snapshot = _snapshot_copy(source, destination)
        return RecoveryDiagnostic(PreservationState.RECOVERY_REQUIRED, True, snapshot.sequence,
                                  diagnosis.trusted_position, snapshot.unresolved_count)
