"""Disposable P5 evidence directories using the existing P1/P2/P3 primitives."""
from contextlib import ExitStack, contextmanager
import ctypes as c
import hashlib
import os
from pathlib import Path
import re

from backend.database.disposable import require_disposable_sqlite_path
from backend.integrations.ai.audit_storage import (
    _identity, _inherited_file_descriptor, _pinned_path, _serialize_storage,
)
from backend.integrations.ai.windows_audit_custody import H, Native, FileInfo, read_private_windows_file


class EvidenceUnavailable(ValueError):
    def __init__(self):
        super().__init__('P5 evidence unavailable')


def require_space(native, root, required):
    available, total, free = c.c_uint64(), c.c_uint64(), c.c_uint64()
    function = native.kernel.GetDiskFreeSpaceExW
    function.argtypes = [c.c_wchar_p, c.POINTER(c.c_uint64), c.POINTER(c.c_uint64), c.POINTER(c.c_uint64)]
    function.restype = c.c_int
    native.require(function(str(root), c.byref(available), c.byref(total), c.byref(free)))
    if type(required) is not int or required < 0 or available.value < required:
        raise EvidenceUnavailable()


class DisposableEvidenceDirectory:
    """Existing protected directory, exclusive files, no operational provisioner."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self._identity = None
        with self.hold():
            pass

    @contextmanager
    def hold(self):
        try:
            if not self.root.is_absolute() or os.name != 'nt':
                raise EvidenceUnavailable()
            require_disposable_sqlite_path(self.root / 'p5-boundary-probe', allow_memory=False)
            native = Native()
            with ExitStack() as stack:
                _serialize_storage(native, self.root, stack)
                if native.kernel.GetDriveTypeW(self.root.anchor) != 3:
                    raise EvidenceUnavailable()
                filesystem = c.create_unicode_buffer(32)
                native.require(native.kernel.GetVolumeInformationW(self.root.anchor, None, 0, None, None, None,
                                                                    filesystem, len(filesystem)))
                if filesystem.value != 'NTFS':
                    raise EvidenceUnavailable()
                manager = H()
                native.require(native.authz.AuthzInitializeResourceManager(1, None, None, None, 'P5 evidence', c.byref(manager)))
                stack.callback(native.authz.AuthzFreeResourceManager, manager)
                user, context = native.process_context(stack, manager)
                trusted = {user, 'S-1-5-18', 'S-1-5-32-544'}
                handles = {}
                for path in (*reversed(self.root.parents), self.root):
                    handles[path] = _pinned_path(native, path, stack)[0]
                snapshots = {}
                identities = []
                for path in (self.root.parent, self.root):
                    handle = handles[path]
                    info = FileInfo()
                    native.require(native.kernel.GetFileInformationByHandle(handle, c.byref(info)))
                    identities.append(_identity(info))
                    snapshot = native.snapshot(handle)
                    native.validate(*snapshot, trusted, context, manager,
                                    directory=path == self.root, ancestor=path == self.root.parent)
                    snapshots[path] = snapshot
                native.validate(*_inherited_file_descriptor(native, snapshots[self.root][1], stack),
                                trusted, context, manager)
                if self._identity is None:
                    self._identity = tuple(identities)
                if self._identity != tuple(identities):
                    raise EvidenceUnavailable()
                yield native
                for path, snapshot in snapshots.items():
                    if native.snapshot(handles[path]) != snapshot:
                        raise EvidenceUnavailable()
        except Exception:
            raise EvidenceUnavailable() from None

    def _path(self, name):
        if type(name) is not str or not re.fullmatch(r'[a-z0-9-]{1,120}\.json', name):
            raise EvidenceUnavailable()
        return self.root / name

    def names(self):
        with self.hold():
            names = tuple(sorted(path.name for path in self.root.iterdir()))
            for name in names:
                self._path(name)
            return names

    def read(self, name):
        with self.hold():
            return read_private_windows_file(self._path(name), 131072)

    def put(self, name, content):
        if type(content) is not bytes or len(content) > 131072:
            raise EvidenceUnavailable()
        with self.hold() as native:
            require_space(native, self.root, len(content) + 2**22)
            with self._path(name).open('xb') as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if self.read(name) != content:
                raise EvidenceUnavailable()


def hash_database(storage):
    """Stream through the pinned READ_DATA handle, without allocating a DB-sized buffer."""
    with storage.hold() as lease:
        handle, native = lease.database_handle, lease.native
        seek = native.kernel.SetFilePointerEx
        seek.argtypes, seek.restype = [H, c.c_int64, c.c_void_p, c.c_uint32], c.c_int
        native.require(seek(handle, 0, None, 0))
        before, after = FileInfo(), FileInfo()
        native.require(native.kernel.GetFileInformationByHandle(handle, c.byref(before)))
        digest, size = hashlib.sha256(), 0
        buffer, count = c.create_string_buffer(65536), c.c_uint32()
        while True:
            native.require(native.kernel.ReadFile(handle, buffer, len(buffer), c.byref(count), None))
            if not count.value:
                break
            digest.update(buffer.raw[:count.value])
            size += count.value
        native.require(native.kernel.GetFileInformationByHandle(handle, c.byref(after)))
        if before.stable_identity() != after.stable_identity():
            raise EvidenceUnavailable()
        return digest.hexdigest(), size
