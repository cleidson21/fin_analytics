"""P4 Windows observations collected under the existing P3 custody lease/mutex."""
from contextlib import ExitStack
import ctypes as c
from datetime import datetime, timezone
import os

from backend.integrations.ai.windows_audit_custody import B, D, H
from backend.integrations.ai.audit_capacity import MAX_SECTOR_BYTES, StorageObservation, _nonnegative


class _StandardInfo(c.Structure):
    _fields_ = [('allocation', c.c_int64), ('end', c.c_int64), ('links', D),
                ('deleting', c.c_ubyte), ('directory', c.c_ubyte)]


def _file_sizes(lease, handle):
    native = lease.native
    function = native.kernel.GetFileInformationByHandleEx
    function.argtypes, function.restype = [H, c.c_int, c.c_void_p, D], B
    info = _StandardInfo()
    native.require(function(handle, 1, c.byref(info), c.sizeof(info)))
    if info.directory or info.deleting or info.links != 1:
        raise ValueError('Unverifiable audit artifact')
    return _nonnegative(info.end), _nonnegative(info.allocation)


def observe(connection) -> StorageObservation:
    """Called while P3 handles/mutex remain held. No event contents are returned."""
    if os.name != 'nt':
        raise ValueError('No supported storage observer')
    lease = connection.storage_lease
    lease.check()
    database, allocated = _file_sizes(lease, lease.database_handle)
    journal = lease.storage.path.with_name(lease.storage.path.name + '-journal')
    journal_size = 0
    if journal.exists():
        with ExitStack() as stack:
            handle, _, _ = lease._file(journal, stack)
            journal_size, journal_allocated = _file_sizes(lease, handle)
            allocated += journal_allocated
    available, total, free = c.c_uint64(), c.c_uint64(), c.c_uint64()
    function = lease.native.kernel.GetDiskFreeSpaceExW
    function.argtypes = [c.c_wchar_p, c.POINTER(c.c_uint64), c.POINTER(c.c_uint64), c.POINTER(c.c_uint64)]
    function.restype = B
    lease.native.require(function(str(lease.storage.root), c.byref(available), c.byref(total), c.byref(free)))
    sectors, sector_bytes, free_clusters, clusters = D(), D(), D(), D()
    geometry = lease.native.kernel.GetDiskFreeSpaceW
    geometry.argtypes, geometry.restype = [c.c_wchar_p, c.POINTER(D), c.POINTER(D), c.POINTER(D), c.POINTER(D)], B
    lease.native.require(geometry(lease.storage.root.anchor, c.byref(sectors), c.byref(sector_bytes),
                                  c.byref(free_clusters), c.byref(clusters)))
    allocation_unit = sectors.value * sector_bytes.value
    if not 0 < sector_bytes.value <= MAX_SECTOR_BYTES or not 0 < allocation_unit <= 2**21:
        raise ValueError('Unsupported volume geometry')
    page_size = connection.execute('PRAGMA page_size').fetchone()[0]
    pages = connection.execute('PRAGMA page_count').fetchone()[0]
    if type(page_size) is not int or page_size not in {512 << n for n in range(8)}:
        raise ValueError('Unsupported SQLite page size')
    logical = _nonnegative(pages * page_size)
    return StorageObservation(datetime.now(timezone.utc), logical, database, journal_size,
                              allocated, available.value, allocation_unit)
