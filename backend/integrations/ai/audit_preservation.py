"""P5 authenticated continuity, with an explicitly independent reference port.

The disposable authority is a synthetic reference implementation. Its owner
must keep its monotonic anchor outside the database writer's authority.
"""
import base64
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import re
import threading
from typing import Protocol
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from backend.application.ai_runtime.contracts import require_identifier

from backend.integrations.ai.audit_configuration import _unique_object
from backend.integrations.ai.audit_evidence import DisposableEvidenceDirectory, EvidenceUnavailable
from backend.integrations.ai.sqlite_audit import _json


class PreservationState(str, Enum):
    VERIFIED = 'VERIFIED'
    ROLLBACK_DETECTED = 'ROLLBACK_DETECTED'
    DIVERGED = 'DIVERGED'
    CHECKPOINT_INVALID = 'CHECKPOINT_INVALID'
    REFERENCE_UNAVAILABLE = 'REFERENCE_UNAVAILABLE'
    INCOMPLETE = 'INCOMPLETE'
    RECOVERY_REQUIRED = 'RECOVERY_REQUIRED'


@dataclass(frozen=True)
class PreservationDiagnostic:
    state: PreservationState
    position: int | None = None
    trusted_position: int | None = None
    unresolved_count: int | None = None


@dataclass(frozen=True)
class ReferenceAnchor:
    """Owner-held out-of-band high-water mark, including prepared transitions."""
    public_key: bytes
    ledger_digest: str
    files: tuple[tuple[str, str], ...]
    checkpoint: bytes
    pending: bytes | None


def digest(content):
    return hashlib.sha256(content).hexdigest()


def _validate_point(point):
    if (type(point) is not dict or set(point) != {'store_id', 'chain_id', 'sequence', 'chain_mac', 'key_id'}
            or not re.fullmatch(r'[a-f0-9]{32}', point['store_id'])
            or any(not re.fullmatch(r'[a-f0-9]{64}', point[key]) for key in ('chain_id', 'chain_mac'))
            or type(point['sequence']) is not int or point['sequence'] < 0):
        raise EvidenceUnavailable()
    require_identifier(point['key_id'], 'key_id')


def verify_document(content, public_key, kind):
    try:
        if type(content) is not bytes or len(content) > 131072:
            raise ValueError
        envelope = json.loads(content, object_pairs_hook=_unique_object)
        if set(envelope) != {'body', 'signature'}:
            raise ValueError
        body = envelope['body']
        if body['format'] != 1 or type(body['format']) is not int or body['kind'] != kind:
            raise ValueError
        if body['verification_key'] != digest(public_key):
            raise ValueError
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            base64.b64decode(envelope['signature'], validate=True),
            b'finanalytics.p5.v1\x00' + _json(body).encode('ascii'))
        return body
    except Exception:
        raise EvidenceUnavailable() from None


class ReferencePort(Protocol):
    def current(self) -> tuple[bytes, bytes | None]: ...
    def prepare(self, expected_digest: str, target: dict) -> bytes: ...
    def complete(self, prepared: bytes) -> bytes: ...
    def lookup(self, checkpoint_digest: str) -> bytes: ...
    def seal_backup(self, body: dict) -> bytes: ...


class DisposableReferenceAuthority:
    """Owner service, never passed to the DB writer as a signing-key container.

    Use a restricted port in a separate trust domain. Restart requires an owner
    anchor, not a discovery of whichever valid old files survived on disk.
    """
    def __init__(self, directory: DisposableEvidenceDirectory, signing_key, *, anchor: ReferenceAnchor | None = None):
        self.directory, self._key = directory, signing_key
        self.public_key = signing_key.public_key().public_bytes_raw()
        self._lock = threading.RLock()
        self._files = {}
        self._checkpoint = None
        self._pending = None
        self._tainted = False
        if anchor is None:
            if directory.names():
                raise EvidenceUnavailable()
        else:
            if anchor.public_key != self.public_key:
                raise EvidenceUnavailable()
            self._files = dict(anchor.files)
            self._checkpoint, self._pending = anchor.checkpoint, anchor.pending
            if self._ledger_digest() != anchor.ledger_digest:
                raise EvidenceUnavailable()
            self._check()

    def _ledger_digest(self):
        body = {'files': sorted(self._files.items()), 'verification_key': digest(self.public_key),
                'checkpoint': digest(self._checkpoint) if self._checkpoint is not None else None,
                'pending': digest(self._pending) if self._pending is not None else None}
        return digest(b'finanalytics.p5.reference-anchor.v1\x00' + _json(body).encode('ascii'))

    def _check(self):
        if self._tainted or set(self.directory.names()) != set(self._files):
            raise EvidenceUnavailable()
        for name, expected in self._files.items():
            if digest(self.directory.read(name)) != expected:
                raise EvidenceUnavailable()

    def _signed(self, kind, body):
        body = dict(body, format=1, kind=kind, verification_key=digest(self.public_key))
        signature = self._key.sign(b'finanalytics.p5.v1\x00' + _json(body).encode('ascii'))
        return _json({'body': body, 'signature': base64.b64encode(signature).decode('ascii')}).encode('ascii')

    def _persist(self, kind, body):
        content = self._signed(kind, body)
        name = 'reference-' + uuid4().hex + '.json'
        try:
            self.directory.put(name, content)
            self._files[name] = digest(content)
        except Exception:
            self._tainted = True
            raise EvidenceUnavailable() from None
        return content

    def bootstrap(self, point):
        """Explicit owner-only initialization, excluded from ReferencePort."""
        with self._lock:
            self._check()
            _validate_point(point)
            if self._checkpoint is not None or point['sequence'] != 0:
                raise EvidenceUnavailable()
            self._checkpoint = self._persist('CHECKPOINT', dict(point,
                epoch=uuid4().hex, previous=None, issued_at=datetime.now(timezone.utc).isoformat()))
            return self._checkpoint

    def anchor(self):
        with self._lock:
            self._check()
            return ReferenceAnchor(self.public_key, self._ledger_digest(), tuple(sorted(self._files.items())),
                                   self._checkpoint, self._pending)

    def current(self):
        with self._lock:
            self._check()
            if self._checkpoint is None:
                raise EvidenceUnavailable()
            return self._checkpoint, self._pending

    def prepare(self, expected_digest, target):
        with self._lock:
            _validate_point(target)
            current, pending = self.current()
            old = verify_document(current, self.public_key, 'CHECKPOINT')
            if pending is not None or digest(current) != expected_digest:
                raise EvidenceUnavailable()
            if (set(target) != {'store_id', 'chain_id', 'sequence', 'chain_mac', 'key_id'}
                    or target['store_id'] != old['store_id'] or target['chain_id'] != old['chain_id']
                    or type(target['sequence']) is not int or target['sequence'] != old['sequence'] + 1
                    or not re.fullmatch(r'[a-f0-9]{64}', target['chain_mac'])):
                raise EvidenceUnavailable()
            self._pending = self._persist('PREPARED', {'previous': expected_digest, 'target': target,
                'epoch': old['epoch'], 'transition': uuid4().hex, 'issued_at': datetime.now(timezone.utc).isoformat()})
            return self._pending

    def complete(self, prepared):
        with self._lock:
            current, pending = self.current()
            if pending is None or prepared != pending:
                raise EvidenceUnavailable()
            proposal = verify_document(prepared, self.public_key, 'PREPARED')
            if proposal['previous'] != digest(current):
                raise EvidenceUnavailable()
            self._checkpoint = self._persist('CHECKPOINT', dict(proposal['target'], epoch=proposal['epoch'],
                previous=digest(current), issued_at=datetime.now(timezone.utc).isoformat()))
            self._pending = None
            return self._checkpoint

    def lookup(self, checkpoint_digest):
        with self._lock:
            self._check()
            for name, value in self._files.items():
                if value == checkpoint_digest:
                    content = self.directory.read(name)
                    verify_document(content, self.public_key, 'CHECKPOINT')
                    return content
            raise EvidenceUnavailable()

    def seal_backup(self, body):
        with self._lock:
            if set(body) != {'backup_id', 'point', 'checkpoint', 'chain_keys', 'scope_keys',
                             'file_sha256', 'file_bytes', 'created_at', 'validation'}:
                raise EvidenceUnavailable()
            _validate_point(body['point'])
            if (not re.fullmatch(r'[a-f0-9]{32}', body['backup_id'])
                    or not re.fullmatch(r'[a-f0-9]{64}', body['file_sha256'])
                    or type(body['file_bytes']) is not int or body['file_bytes'] < 1
                    or body['validation'] != 'VERIFIED'):
                raise EvidenceUnavailable()
            emitted = datetime.fromisoformat(body['created_at'])
            if emitted.utcoffset() != timezone.utc.utcoffset(emitted):
                raise EvidenceUnavailable()
            for key in ('chain_keys', 'scope_keys'):
                values = body[key]
                if type(values) is not list or len(values) > 1024 or values != sorted(set(values)):
                    raise EvidenceUnavailable()
                for value in values:
                    require_identifier(value, key)
            _, pending = self.current()
            if pending is not None:
                raise EvidenceUnavailable()
            checkpoint = verify_document(self.lookup(body['checkpoint']), self.public_key, 'CHECKPOINT')
            if (any(body['point'][key] != checkpoint[key] for key in body['point'])
                    or checkpoint['key_id'] not in body['chain_keys']):
                raise EvidenceUnavailable()
            return self._signed('BACKUP', body)


class AuditPreservation:
    def __init__(self, reference: ReferencePort, public_key: bytes, checkpoints: DisposableEvidenceDirectory, *, active_storage):
        Ed25519PublicKey.from_public_bytes(public_key)
        self.reference, self.public_key, self.checkpoints = reference, public_key, checkpoints
        self._active_root, self._active_identity = active_storage.root, active_storage._directories
        self.check_separation(active_storage)

    def check_separation(self, storage):
        if storage.root != self._active_root or storage._directories != self._active_identity:
            raise EvidenceUnavailable()
        for other in (storage.root, storage.key_directory):
            if self.checkpoints.root.is_relative_to(other) or other.is_relative_to(self.checkpoints.root):
                raise EvidenceUnavailable()

    def cache(self, checkpoint):
        verify_document(checkpoint, self.public_key, 'CHECKPOINT')
        self.checkpoints.put('checkpoint-' + digest(checkpoint) + '.json', checkpoint)

    def diagnose(self, snapshot):
        try:
            checkpoint, pending = self.reference.current()
        except Exception:
            return PreservationDiagnostic(PreservationState.REFERENCE_UNAVAILABLE, snapshot.sequence)
        try:
            body = verify_document(checkpoint, self.public_key, 'CHECKPOINT')
            if type(body['sequence']) is not int or body['sequence'] < 0:
                raise ValueError
            if pending is not None:
                proposal = verify_document(pending, self.public_key, 'PREPARED')
                if proposal['previous'] != digest(checkpoint):
                    raise ValueError
        except Exception:
            return PreservationDiagnostic(PreservationState.CHECKPOINT_INVALID, snapshot.sequence)
        state = PreservationState.VERIFIED
        if body['store_id'] != snapshot.store_id or body['chain_id'] != snapshot.chain_id:
            state = PreservationState.DIVERGED
        elif snapshot.sequence < body['sequence']:
            state = PreservationState.ROLLBACK_DETECTED
        elif snapshot.prefix_macs[body['sequence']] != body['chain_mac']:
            state = PreservationState.DIVERGED
        elif snapshot.sequence == body['sequence'] and snapshot.key_id != body['key_id']:
            state = PreservationState.DIVERGED
        elif pending is not None or snapshot.sequence != body['sequence']:
            state = PreservationState.INCOMPLETE
        try:
            local = self.checkpoints.read('checkpoint-' + digest(checkpoint) + '.json')
            if local != checkpoint:
                state = PreservationState.CHECKPOINT_INVALID
        except Exception:
            if state is PreservationState.VERIFIED:
                state = PreservationState.INCOMPLETE
        return PreservationDiagnostic(state, snapshot.sequence, body['sequence'], snapshot.unresolved_count)

    def require_verified(self, snapshot):
        if self.diagnose(snapshot).state is not PreservationState.VERIFIED:
            raise EvidenceUnavailable()

    def prepare(self, snapshot, target):
        self.require_verified(snapshot)
        checkpoint, pending = self.reference.current()
        if pending is not None:
            raise EvidenceUnavailable()
        prepared = self.reference.prepare(digest(checkpoint), target)
        proposal = verify_document(prepared, self.public_key, 'PREPARED')
        if proposal['target'] != target or proposal['previous'] != digest(checkpoint):
            raise EvidenceUnavailable()
        return prepared

    def finish(self, prepared, snapshot):
        proposal = verify_document(prepared, self.public_key, 'PREPARED')
        if proposal['target'] != snapshot.point():
            raise EvidenceUnavailable()
        checkpoint = self.reference.complete(prepared)
        body = verify_document(checkpoint, self.public_key, 'CHECKPOINT')
        if any(body[key] != value for key, value in snapshot.point().items()):
            raise EvidenceUnavailable()
        self.cache(checkpoint)
        self.require_verified(snapshot)
