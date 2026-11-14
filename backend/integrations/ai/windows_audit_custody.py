"""Read-only NTFS custody checks for the existing private audit configuration.

Only ordinary allow/deny DACLs are admitted. Authz evaluates effective masks;
unknown ACE semantics fail closed. No account lookup, ACL mutation or network I/O.
"""
from __future__ import annotations

from contextlib import ExitStack
import ctypes as c
import os
from pathlib import Path

D = c.c_uint32
P = c.c_void_p
B = c.c_int
H = P
FILE_ALL = 0x1F01FF
PRIVATE_RIGHTS = FILE_ALL & ~(0x20000 | 0x100000 | 0x80)
ANCESTOR_RIGHTS = 0x10000 | 0x40000 | 0x80000 | 0x40


class CustodyError(ValueError):
    def __init__(self):
        super().__init__('Windows audit custody unavailable')


class Luid(c.Structure):
    _fields_ = [('low', D), ('high', c.c_int32)]


class SidAttributes(c.Structure):
    _fields_ = [('sid', P), ('attributes', D)]


class AccessRequest(c.Structure):
    _fields_ = [('desired', D), ('self_sid', P), ('object_types', P), ('count', D), ('optional', P)]


class AccessReply(c.Structure):
    _fields_ = [('count', D), ('granted', c.POINTER(D)), ('sacl', c.POINTER(D)), ('error', c.POINTER(D))]


class Mapping(c.Structure):
    _fields_ = [('read', D), ('write', D), ('execute', D), ('all', D)]


class FileInfo(c.Structure):
    _fields_ = [('attributes', D), ('times', D * 6), ('volume', D),
                ('size_high', D), ('size_low', D), ('links', D), ('index_high', D), ('index_low', D)]

    def stable_identity(self):
        # NTFS may update last-access time on a legitimate read.
        return (self.attributes, tuple(self.times[:2]), tuple(self.times[4:]),
                self.volume, self.size_high, self.size_low, self.links, self.index_high, self.index_low)


class Native:
    """Explicit ctypes signatures keep x64 handles and native buffers intact."""
    def __init__(self):
        if os.name != 'nt':
            raise CustodyError()
        self.kernel = c.WinDLL('kernel32', use_last_error=True)
        self.security = c.WinDLL('advapi32', use_last_error=True)
        self.authz = c.WinDLL('authz', use_last_error=True)
        declarations = [
            (self.kernel, 'CreateFileW', [c.c_wchar_p, D, D, P, D, D, H], H),
            (self.kernel, 'CloseHandle', [H], B),
            (self.kernel, 'LocalFree', [P], P),
            (self.kernel, 'GetCurrentProcess', [], H),
            (self.kernel, 'GetCurrentThread', [], H),
            (self.kernel, 'GetFileInformationByHandle', [H, c.POINTER(FileInfo)], B),
            (self.kernel, 'GetFinalPathNameByHandleW', [H, c.c_wchar_p, D, D], D),
            (self.kernel, 'ReadFile', [H, P, D, c.POINTER(D), P], B),
            (self.kernel, 'GetDriveTypeW', [c.c_wchar_p], D),
            (self.kernel, 'GetVolumeInformationW', [c.c_wchar_p, P, D, P, P, P, c.c_wchar_p, D], B),
            (self.security, 'OpenProcessToken', [H, D, c.POINTER(H)], B),
            (self.security, 'OpenThreadToken', [H, D, B, c.POINTER(H)], B),
            (self.security, 'GetTokenInformation', [H, D, P, D, c.POINTER(D)], B),
            (self.security, 'GetSecurityInfo', [H, D, D, c.POINTER(P), P, c.POINTER(P), P, c.POINTER(P)], D),
            (self.security, 'GetSecurityDescriptorLength', [P], D),
            (self.security, 'GetSecurityDescriptorDacl', [P, c.POINTER(B), c.POINTER(P), c.POINTER(B)], B),
            (self.security, 'GetSecurityDescriptorControl', [P, c.POINTER(c.c_uint16), c.POINTER(D)], B),
            (self.security, 'GetAce', [P, D, c.POINTER(P)], B),
            (self.security, 'IsValidSid', [P], B),
            (self.security, 'ConvertSidToStringSidW', [P, c.POINTER(P)], B),
            (self.security, 'ConvertStringSidToSidW', [c.c_wchar_p, c.POINTER(P)], B),
            (self.security, 'MapGenericMask', [c.POINTER(D), c.POINTER(Mapping)], None),
            (self.authz, 'AuthzInitializeResourceManager', [D, P, P, P, c.c_wchar_p, c.POINTER(H)], B),
            (self.authz, 'AuthzFreeResourceManager', [H], B),
            (self.authz, 'AuthzInitializeContextFromToken', [D, H, H, P, Luid, P, c.POINTER(H)], B),
            (self.authz, 'AuthzInitializeContextFromSid', [D, P, H, P, Luid, P, c.POINTER(H)], B),
            (self.authz, 'AuthzAddSidsToContext', [H, P, D, P, D, c.POINTER(H)], B),
            (self.authz, 'AuthzFreeContext', [H], B),
            (self.authz, 'AuthzAccessCheck', [D, H, c.POINTER(AccessRequest), H, P, P, D, c.POINTER(AccessReply), P], B),
        ]
        for library, name, arguments, result in declarations:
            function = getattr(library, name)
            function.argtypes, function.restype = arguments, result

    @staticmethod
    def require(result):
        if not result:
            raise CustodyError()

    def sid_string(self, sid):
        if not self.security.IsValidSid(sid):
            raise CustodyError()
        value = P()
        self.require(self.security.ConvertSidToStringSidW(sid, c.byref(value)))
        try:
            return c.wstring_at(value)
        finally:
            self.kernel.LocalFree(value)

    def sid(self, text, stack):
        value = P()
        self.require(self.security.ConvertStringSidToSidW(text, c.byref(value)))
        stack.callback(self.kernel.LocalFree, value)
        return value

    def process_context(self, stack, manager):
        thread = H()
        if self.security.OpenThreadToken(self.kernel.GetCurrentThread(), 8, True, c.byref(thread)):
            self.kernel.CloseHandle(thread)
            raise CustodyError()  # Impersonated threads need their own explicit policy.
        if c.get_last_error() != 1008:  # ERROR_NO_TOKEN
            raise CustodyError()
        token = H()
        self.require(self.security.OpenProcessToken(self.kernel.GetCurrentProcess(), 8, c.byref(token)))
        stack.callback(self.kernel.CloseHandle, token)
        size = D()
        self.security.GetTokenInformation(token, 1, None, 0, c.byref(size))
        data = c.create_string_buffer(size.value)
        self.require(self.security.GetTokenInformation(token, 1, data, size, c.byref(size)))
        user = self.sid_string(c.cast(data, c.POINTER(SidAttributes)).contents.sid)
        context = H()
        self.require(self.authz.AuthzInitializeContextFromToken(0, token, manager, None, Luid(), None, c.byref(context)))
        stack.callback(self.authz.AuthzFreeContext, context)
        return user, context

    def probe_context(self, principal, manager, stack, *, authenticated):
        # Symbolic outsider contexts deliberately omit trusted groups. Additional
        # deny memberships can only restrict the simple allow/deny profile.
        sid = self.sid(principal, stack)
        context = H()
        self.require(self.authz.AuthzInitializeContextFromSid(2, sid, manager, None, Luid(), None, c.byref(context)))
        stack.callback(self.authz.AuthzFreeContext, context)
        memberships = ['S-1-1-0']
        if authenticated:
            memberships.append('S-1-5-11')
        groups = (SidAttributes * len(memberships))(*[
            SidAttributes(self.sid(group, stack), 4) for group in memberships])
        combined = H()
        self.require(self.authz.AuthzAddSidsToContext(context, groups, len(groups), None, 0, c.byref(combined)))
        stack.callback(self.authz.AuthzFreeContext, combined)
        return combined

    def snapshot(self, handle):
        owner, dacl, descriptor = P(), P(), P()
        if self.security.GetSecurityInfo(handle, 1, 5, c.byref(owner), None, c.byref(dacl), None, c.byref(descriptor)):
            raise CustodyError()
        try:
            if not owner or not dacl:
                raise CustodyError()
            raw = c.string_at(descriptor, self.security.GetSecurityDescriptorLength(descriptor))
            return self.sid_string(owner), raw
        finally:
            self.kernel.LocalFree(descriptor)

    def effective(self, descriptor, context):
        granted, error = D(), D()
        reply = AccessReply(1, c.pointer(granted), None, c.pointer(error))
        request = AccessRequest(0x02000000, None, None, 0, None)  # MAXIMUM_ALLOWED
        self.require(self.authz.AuthzAccessCheck(0, context, c.byref(request), None,
                                               descriptor, None, 0, c.byref(reply), None))
        if error.value not in (0, 5):
            raise CustodyError()
        return granted.value

    def validate(self, owner, raw, trusted, context, manager, *, directory=False, ancestor=False):
        if owner not in trusted:
            raise CustodyError()
        descriptor = c.create_string_buffer(raw)
        present, defaulted, acl = B(), B(), P()
        self.require(self.security.GetSecurityDescriptorDacl(descriptor, c.byref(present), c.byref(acl), c.byref(defaulted)))
        if not present or not acl:
            raise CustodyError()
        control, revision = c.c_uint16(), D()
        self.require(self.security.GetSecurityDescriptorControl(descriptor, c.byref(control), c.byref(revision)))
        if directory and not control.value & 0x1000:  # Protected custody boundary.
            raise CustodyError()
        count = c.c_uint16.from_address(acl.value + 4).value
        mapping = Mapping(0x120089, 0x120116, 0x1200A0, FILE_ALL)
        outsiders = {'S-1-1-0', 'S-1-5-11', 'S-1-5-7'}
        for index in range(count):
            ace = P()
            self.require(self.security.GetAce(acl, index, c.byref(ace)))
            kind, flags = c.string_at(ace, 2)
            if kind not in (0, 1):  # Object/callback/conditional ACEs are unsupported.
                raise CustodyError()
            trustee = self.sid_string(ace.value + 8)
            if flags & 8:  # INHERIT_ONLY does not apply to this object.
                continue
            self.security.MapGenericMask(c.cast(ace.value + 4, c.POINTER(D)), c.byref(mapping))
            # OWNER RIGHTS is an object-relative SID, not a possible outsider
            # principal. Ownership itself was restricted to trusted SIDs above.
            if trustee not in trusted and trustee != 'S-1-3-4':
                outsiders.add(trustee)
        dangerous = ANCESTOR_RIGHTS if ancestor else PRIVATE_RIGHTS
        for trustee in outsiders:
            for authenticated in (False, True):
                with ExitStack() as probes:
                    probe = self.probe_context(trustee, manager, probes, authenticated=authenticated)
                    if self.effective(descriptor, probe) & dangerous:
                        raise CustodyError()
        needed = 0x80 if ancestor or directory else 1
        if self.effective(descriptor, context) & needed != needed:
            raise CustodyError()

    def open_path(self, path, stack, *, file=False):
        access = 0x20000 | 0x80 | (1 if file else 0)
        sharing = 1 if file else 3  # Deny deletion/rename, and file data writes.
        handle = self.kernel.CreateFileW(str(path), access, sharing, None, 3, 0x02200000, None)
        if handle == H(-1).value:
            raise CustodyError()
        stack.callback(self.kernel.CloseHandle, handle)
        info = FileInfo()
        self.require(self.kernel.GetFileInformationByHandle(handle, c.byref(info)))
        if info.attributes & 0x400 or (file and (info.links != 1 or info.attributes & 0x10)):
            raise CustodyError()
        final = c.create_unicode_buffer(32768)
        length = self.kernel.GetFinalPathNameByHandleW(handle, final, len(final), 0)
        if not length or length >= len(final) or Path(final.value.removeprefix('\\\\?\\')) != path:
            raise CustodyError()
        return handle, bytes(info)


def read_private_windows_file(path: Path, maximum: int) -> bytes:
    """Pin the local path, validate custody before ReadFile, and recheck afterward.

    The private parent must have a protected DACL. Its immediate parent's mutation
    rights are checked too. Higher ancestors are pinned against rename, without
    claiming custody of shared OS directories or resistance to administrators.
    """
    native = Native()
    path = Path(os.path.abspath(path))
    if not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ':':
        raise CustodyError()
    if any(':' in part for part in path.parts[1:]) or native.kernel.GetDriveTypeW(path.anchor) != 3:
        raise CustodyError()
    filesystem = c.create_unicode_buffer(32)
    native.require(native.kernel.GetVolumeInformationW(path.anchor, None, 0, None, None, None, filesystem, len(filesystem)))
    if filesystem.value != 'NTFS':
        raise CustodyError()
    with ExitStack() as stack:
        manager = H()
        native.require(native.authz.AuthzInitializeResourceManager(1, None, None, None, 'FinAnalytics custody', c.byref(manager)))
        stack.callback(native.authz.AuthzFreeResourceManager, manager)
        user, context = native.process_context(stack, manager)
        trusted = {user, 'S-1-5-18', 'S-1-5-32-544'}
        handles = {}
        for ancestor in reversed(path.parents):
            handles[ancestor] = native.open_path(ancestor, stack)[0]
        handle, identity = native.open_path(path, stack, file=True)
        snapshots = {}
        for target in (path.parent.parent, path.parent, path):
            current = handle if target == path else handles[target]
            snapshot = native.snapshot(current)
            native.validate(*snapshot, trusted, context, manager,
                            directory=target == path.parent, ancestor=target == path.parent.parent)
            snapshots[target] = snapshot
        info = FileInfo.from_buffer_copy(identity)
        if info.size_high or info.size_low > maximum:
            raise CustodyError()
        content = c.create_string_buffer(maximum + 1)
        size = D()
        native.require(native.kernel.ReadFile(handle, content, maximum + 1, c.byref(size), None))
        after = FileInfo()
        native.require(native.kernel.GetFileInformationByHandle(handle, c.byref(after)))
        if after.stable_identity() != info.stable_identity() or size.value != info.size_low:
            raise CustodyError()
        for target, snapshot in snapshots.items():
            if native.snapshot(handle if target == path else handles[target]) != snapshot:
                raise CustodyError()
        return content.raw[:size.value]
