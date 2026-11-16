"""Trusted test-only actor. Writer port never exposes reset, keys or owner anchors.

Pipes use trusted fixture processes only. They are not an operational transport.
"""
import multiprocessing as mp
from multiprocessing.connection import wait
import threading


def reference_worker(writer, owner, root, descriptor, initial_point):
    import gemini_mock_isolation as offline
    offline.pytest_load_initial_conftests(None, None, None)
    from pathlib import Path
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from backend.database.disposable import adopt_disposable_root
    from backend.integrations.ai.audit_evidence import DisposableEvidenceDirectory
    from backend.integrations.ai.audit_preservation import DisposableReferenceAuthority
    adopt_disposable_root(descriptor)
    authority = DisposableReferenceAuthority(DisposableEvidenceDirectory(Path(root)), Ed25519PrivateKey.generate())
    checkpoint = authority.bootstrap(initial_point)
    writer.send((authority.public_key, checkpoint))
    allowed = {'current', 'prepare', 'complete', 'lookup', 'seal_backup'}
    while True:
        ready = wait([writer, owner])
        channel = ready[0]
        try:
            method, args = channel.recv()
            if channel == owner and method == 'stop':
                owner.send((True, None))
                break
            if channel == owner and method == 'anchor':
                result = authority.anchor()
            elif channel == writer and method in allowed:
                result = getattr(authority, method)(*args)
            else:
                raise ValueError('Fixture method denied')
            channel.send((True, result))
        except EOFError:
            break
        except Exception:
            channel.send((False, None))
    writer.close()
    owner.close()


class WriterReferencePort:
    def __init__(self, connection, public_key):
        self.connection, self.public_key = connection, public_key
        self._lock = threading.Lock()
        self._failed = False

    def _call(self, method, *args):
        from backend.integrations.ai.audit_evidence import EvidenceUnavailable
        with self._lock:
            if self._failed:
                raise EvidenceUnavailable()
            try:
                self.connection.send((method, args))
                if not self.connection.poll(10):
                    raise EvidenceUnavailable()
                ok, result = self.connection.recv()
            except Exception:
                self._failed = True
                raise EvidenceUnavailable() from None
            if not ok:
                raise EvidenceUnavailable()
            return result

    def current(self):
        return self._call('current')

    def prepare(self, expected_digest, target):
        return self._call('prepare', expected_digest, target)

    def complete(self, prepared):
        return self._call('complete', prepared)

    def lookup(self, checkpoint_digest):
        return self._call('lookup', checkpoint_digest)

    def seal_backup(self, body):
        return self._call('seal_backup', body)


class ReferenceProcess:
    def __init__(self, root, descriptor, initial_point):
        context = mp.get_context('spawn')
        self.writer, child_writer = context.Pipe()
        self.owner, child_owner = context.Pipe()
        self.process = context.Process(target=reference_worker,
            args=(child_writer, child_owner, str(root), descriptor, initial_point))
        self.process.start()
        child_writer.close()
        child_owner.close()
        if not self.writer.poll(20):
            self.close()
            raise RuntimeError('Synthetic authority failed to start')
        key, self.initial_checkpoint = self.writer.recv()
        self.port = WriterReferencePort(self.writer, key)

    def anchor(self):
        self.owner.send(('anchor', ()))
        assert self.owner.poll(10)
        ok, anchor = self.owner.recv()
        assert ok
        return anchor

    def close(self):
        if self.process.is_alive():
            try:
                self.owner.send(('stop', ()))
                if self.owner.poll(5):
                    self.owner.recv()
            except (OSError, EOFError):
                pass
            self.process.join(5)
            if self.process.is_alive():
                self.process.kill()
        self.process.join(5)
        self.writer.close()
        self.owner.close()


def abrupt_writer(connection, public_key, root, keys, checkpoints, descriptor, configuration, phase):
    import os
    from pathlib import Path
    import gemini_mock_isolation as offline
    offline.pytest_load_initial_conftests(None, None, None)
    from backend.database.disposable import adopt_disposable_root
    adopt_disposable_root(descriptor)
    from backend.integrations.ai.audit_storage import DisposableAuditStorage
    from backend.integrations.ai.audit_evidence import DisposableEvidenceDirectory
    from backend.integrations.ai.audit_preservation import AuditPreservation
    from backend.integrations.ai.audit_demo import NOW, synthetic_financial_scenario
    from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
    storage = DisposableAuditStorage(Path(root), key_directory=Path(keys))
    controller = AuditPreservation(WriterReferencePort(connection, public_key), public_key,
        DisposableEvidenceDirectory(Path(checkpoints)), active_storage=storage)
    scenario = synthetic_financial_scenario()
    runtime = IsolatedAIRuntime.from_private_configuration(guard=scenario.guard(), configuration_path=Path(configuration),
        audit_path=storage.path, storage=storage, preservation=controller, providers=(scenario.provider,))
    if phase == 'before-commit':
        runtime.sink._commit = lambda *args: os._exit(38)
    else:
        runtime.sink._confirm = lambda *args: os._exit(37)
    event = runtime.factory.intent(request=scenario.request, event_id='abrupt', correlation_id='abrupt', started_at=NOW,
        provider_id=scenario.provider.identity.provider_id, model_id='synthetic-model')
    runtime.sink.record_confirmed(event)
