"""P3 storage boundary, admitted only inside registered disposable roots.

Validation never provisions a directory or changes security. Windows custody
is delegated to P1/P2. SQLite retains its own DELETE-journal transaction protocol.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import ctypes as c
from enum import Enum
import hashlib
import os
from pathlib import Path, PureWindowsPath

from backend.database.disposable import require_disposable_sqlite_path
from backend.integrations.ai.windows_audit_custody import (
    B, D, H, P, FileInfo, Mapping, Native,
)


DATABASE_NAME = "audit.sqlite3"


class StorageFailure(str, Enum):
    LOCATION = "STORAGE_LOCATION_REJECTED"
    CUSTODY = "STORAGE_CUSTODY_UNVERIFIABLE"
    CONTENTS = "STORAGE_CONTENTS_REJECTED"
    CHANGED = "STORAGE_IDENTITY_CHANGED"


class AuditStorageError(ValueError):
    def __init__(self, code: StorageFailure):
        self.code = code
        super().__init__(code.value)


def candidate_audit_root(local_appdata: str) -> PureWindowsPath:
    """Model the candidate without inspecting or creating operational objects."""
    path = PureWindowsPath(local_appdata)
    if (not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ':'
            or any(part in {'.', '..'} or part.endswith((' ', '.')) or ':' in part
                   for part in path.parts[1:])):
        raise AuditStorageError(StorageFailure.LOCATION)
    return path / 'FinAnalytics' / 'security' / 'ai-audit'


def _identity(info: FileInfo):
    # Size and modification times change during legitimate SQLite transactions.
    return (info.volume, info.index_high, info.index_low, tuple(info.times[:2]))


def _serialize_storage(native, root, stack):
    # Journal inspection briefly pins an existing journal against replacement.
    # Cooperating P3 processes must not inspect it while another deletes it.
    # This mutex provides coordination only; custody remains independently checked.
    create, wait, release = (native.kernel.CreateMutexW, native.kernel.WaitForSingleObject,
                             native.kernel.ReleaseMutex)
    create.argtypes, create.restype = [P, B, c.c_wchar_p], H
    wait.argtypes, wait.restype = [H, D], D
    release.argtypes, release.restype = [H], B
    name = 'Local\\FinAnalytics.P3.' + hashlib.sha256(os.path.normcase(str(root)).encode()).hexdigest()
    mutex = create(None, False, name)
    native.require(mutex)
    stack.callback(native.kernel.CloseHandle, mutex)
    result = wait(mutex, 1000)
    if result in (0, 0x80):
        stack.callback(release, mutex)
    if result != 0:  # Timeout, abandonment and unknown states never authorize I/O.
        raise AuditStorageError(StorageFailure.CUSTODY)


def _pinned_path(native, path, stack):
    # Metadata-only handles do not enforce every Win32 sharing restriction.
    # P3 additionally requests READ_DATA/LIST_DIRECTORY, retaining share-write
    # for SQLite while excluding share-delete. P1/P2's reader stays unchanged.
    _, raw = native.open_path(path, stack)
    handle = native.kernel.CreateFileW(str(path), 0x20081, 3, None, 3, 0x02200000, None)
    if handle == H(-1).value:
        raise AuditStorageError(StorageFailure.CUSTODY)
    stack.callback(native.kernel.CloseHandle, handle)
    info = FileInfo()
    native.require(native.kernel.GetFileInformationByHandle(handle, c.byref(info)))
    if _identity(info) != _identity(FileInfo.from_buffer_copy(raw)):
        raise AuditStorageError(StorageFailure.CHANGED)
    return handle, bytes(info)


def _inherited_file_descriptor(native, parent_raw, stack):
    """Ask Windows to calculate file inheritance, then reuse Authz validation.

    This also checks INHERIT_ONLY/CREATOR_OWNER rights before SQLite can create
    and write its transient journal. No synthetic descriptor touches the disk.
    """
    create = native.security.CreatePrivateObjectSecurityEx
    create.argtypes = [P, P, c.POINTER(P), P, B, D, H, c.POINTER(Mapping)]
    create.restype = B
    destroy = native.security.DestroyPrivateObjectSecurity
    destroy.argtypes, destroy.restype = [c.POINTER(P)], B
    owner_get = native.security.GetSecurityDescriptorOwner
    owner_get.argtypes, owner_get.restype = [P, c.POINTER(P), c.POINTER(B)], B
    token = H()
    native.require(native.security.OpenProcessToken(native.kernel.GetCurrentProcess(), 8, c.byref(token)))
    stack.callback(native.kernel.CloseHandle, token)
    parent = c.create_string_buffer(parent_raw)
    descriptor = P()
    mapping = Mapping(0x120089, 0x120116, 0x1200A0, 0x1F01FF)
    native.require(create(parent, None, c.byref(descriptor), None, False, 1,
                          token, c.byref(mapping)))
    stack.callback(destroy, c.byref(descriptor))
    owner, defaulted = P(), B()
    native.require(owner_get(descriptor, c.byref(owner), c.byref(defaulted)))
    raw = c.string_at(descriptor, native.security.GetSecurityDescriptorLength(descriptor))
    return native.sid_string(owner), raw


class DisposableAuditStorage:
    """Explicit P3 composition for Windows synthetic storage.

    Keys live in a disjoint directory. The old low-level CF disposable prototype
    remains available to its callers and carries no P3 custody claim. This class
    cannot authorize the operational candidate, even when that directory exists.
    """

    def __init__(self, root: Path, *, key_directory: Path):
        self.root = Path(root)
        self.key_directory = Path(key_directory)
        self.path = self.root / DATABASE_NAME
        self._directories = None
        self._database = None
        with self.hold():
            pass

    def _location(self):
        paths = (self.root, self.key_directory)
        if os.name != 'nt' or any(
            not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ':'
            or any(part == '..' or part.endswith((' ', '.')) or ':' in part
                   for part in path.parts[1:]) for path in paths
        ):
            raise AuditStorageError(StorageFailure.LOCATION)
        if (self.root.is_relative_to(self.key_directory)
                or self.key_directory.is_relative_to(self.root)):
            raise AuditStorageError(StorageFailure.LOCATION)
        try:
            require_disposable_sqlite_path(self.path, allow_memory=False)
            require_disposable_sqlite_path(self.key_directory / 'custody-check', allow_memory=False)
        except Exception:
            raise AuditStorageError(StorageFailure.LOCATION) from None

    @contextmanager
    def hold(self):
        """Pin ancestors and database until SQLite closes, with no share-delete.

        Journals must remain deletable by SQLite. Their inheritance is validated
        in advance and existing journal objects are checked at each observation.
        Hostile administrators and processes of the trusted SID are outside P1/P2.
        """
        self._location()
        try:
            with ExitStack() as stack:
                native = Native()
                _serialize_storage(native, self.root, stack)
                if native.kernel.GetDriveTypeW(self.root.anchor) != 3:
                    raise AuditStorageError(StorageFailure.CUSTODY)
                filesystem = c.create_unicode_buffer(32)
                native.require(native.kernel.GetVolumeInformationW(
                    self.root.anchor, None, 0, None, None, None, filesystem, len(filesystem)))
                if filesystem.value != 'NTFS':
                    raise AuditStorageError(StorageFailure.CUSTODY)
                manager = H()
                native.require(native.authz.AuthzInitializeResourceManager(
                    1, None, None, None, 'FinAnalytics P3', c.byref(manager)))
                stack.callback(native.authz.AuthzFreeResourceManager, manager)
                user, context = native.process_context(stack, manager)
                trusted = {user, 'S-1-5-18', 'S-1-5-32-544'}
                handles = {}
                for path in (*reversed(self.root.parents), self.root):
                    handle, raw = _pinned_path(native, path, stack)
                    if not FileInfo.from_buffer_copy(raw).attributes & 0x10:
                        raise AuditStorageError(StorageFailure.CUSTODY)
                    handles[path] = handle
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
                # Require usable file creation/deletion and data access as well
                # as P1/P2 outsider restrictions. Authz uses the real process token.
                directory_sd = c.create_string_buffer(snapshots[self.root][1])
                needed = 1 | 2 | 0x40 | 0x80  # list, add-file, delete-child, attributes
                if native.effective(directory_sd, context) & needed != needed:
                    raise AuditStorageError(StorageFailure.CUSTODY)
                inherited = _inherited_file_descriptor(native, snapshots[self.root][1], stack)
                native.validate(*inherited, trusted, context, manager)
                required_file = 1 | 2 | 0x80
                if native.effective(c.create_string_buffer(inherited[1]), context) & required_file != required_file:
                    raise AuditStorageError(StorageFailure.CUSTODY)
                if self._directories is None:
                    self._directories = tuple(identities)
                if self._directories != tuple(identities):
                    raise AuditStorageError(StorageFailure.CHANGED)
                lease = _StorageLease(self, native, stack, handles, snapshots, trusted, context, manager)
                lease.check()
                yield lease
                lease.check()
        except AuditStorageError:
            raise
        except Exception:
            raise AuditStorageError(StorageFailure.CUSTODY) from None

    def validate(self) -> None:
        """Read-only preflight, returning only typed sanitized failures."""
        with self.hold():
            pass


class _StorageLease:
    def __init__(self, storage, native, stack, handles, snapshots, trusted, context, manager):
        self.storage, self.native, self.stack = storage, native, stack
        self.handles, self.snapshots = handles, snapshots
        self.trusted, self.context, self.manager = trusted, context, manager
        self.database_handle = None
        self.database_snapshot = None

    def _file(self, path, stack):
        handle, raw = _pinned_path(self.native, path, stack)
        info = FileInfo.from_buffer_copy(raw)
        if info.attributes & 0x10 or info.links != 1:
            raise AuditStorageError(StorageFailure.CONTENTS)
        snapshot = self.native.snapshot(handle)
        self.native.validate(*snapshot, self.trusted, self.context, self.manager)
        needed = 1 | 2 | 0x80
        if self.native.effective(c.create_string_buffer(snapshot[1]), self.context) & needed != needed:
            raise AuditStorageError(StorageFailure.CUSTODY)
        return handle, _identity(info), snapshot

    def check(self):
        storage = self.storage
        allowed = {DATABASE_NAME, DATABASE_NAME + '-journal'}
        entries = tuple(storage.root.iterdir())
        if any(path.name not in allowed for path in entries):
            raise AuditStorageError(StorageFailure.CONTENTS)
        for path in entries:
            if path == storage.path:
                if self.database_handle is None:
                    handle, identity, snapshot = self._file(path, self.stack)
                    if storage._database is None:
                        storage._database = identity
                    if storage._database != identity:
                        raise AuditStorageError(StorageFailure.CHANGED)
                    self.database_handle, self.database_snapshot = handle, snapshot
                elif self.native.snapshot(self.database_handle) != self.database_snapshot:
                    raise AuditStorageError(StorageFailure.CHANGED)
            else:
                # Keep the rollback journal deletable; validate current object
                # and inherited security without changing SQLite's VFS protocol.
                with ExitStack() as journal:
                    self._file(path, journal)
        if storage._database is not None and self.database_handle is None:
            raise AuditStorageError(StorageFailure.CHANGED)
        if self.database_handle is not None:
            info = FileInfo()
            self.native.require(self.native.kernel.GetFileInformationByHandle(self.database_handle, c.byref(info)))
            if info.links != 1 or _identity(info) != storage._database:
                raise AuditStorageError(StorageFailure.CHANGED)
        for path, snapshot in self.snapshots.items():
            if self.native.snapshot(self.handles[path]) != snapshot:
                raise AuditStorageError(StorageFailure.CHANGED)
