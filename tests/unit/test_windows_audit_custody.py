"""Native custody tests. ACL writes are confined to owned disposable fixtures."""
import ctypes as c
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path

import pytest

from backend.database.disposable import require_disposable_sqlite_path
from backend.integrations.ai.windows_audit_custody import Native, CustodyError, read_private_windows_file

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='Native NTFS custody')


def fixture_dacl(path: Path, entries: str | None = None):
    """Only tests provision ACLs; runtime validator has no setter API."""
    require_disposable_sqlite_path(path / 'acl-fixture-guard' if path.is_dir() else path, allow_memory=False)
    native = Native()
    with ExitStack() as stack:
        manager = c.c_void_p()
        native.require(native.authz.AuthzInitializeResourceManager(1, None, None, None, 'test', c.byref(manager)))
        stack.callback(native.authz.AuthzFreeResourceManager, manager)
        user, _ = native.process_context(stack, manager)
        if entries is None:
            entries = f'(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)'
        convert = native.security.ConvertStringSecurityDescriptorToSecurityDescriptorW
        convert.argtypes = [c.c_wchar_p, c.c_uint32, c.POINTER(c.c_void_p), c.c_void_p]
        convert.restype = c.c_int
        setter = native.security.SetFileSecurityW
        setter.argtypes = [c.c_wchar_p, c.c_uint32, c.c_void_p]
        setter.restype = c.c_int
        descriptor = c.c_void_p()
        native.require(convert('D:P' + entries, 1, c.byref(descriptor), None))
        stack.callback(native.kernel.LocalFree, descriptor)
        native.require(setter(str(path), 0x80000004, descriptor))
        return user


@pytest.fixture
def private_file(tmp_path):
    fixture_dacl(tmp_path)
    path = tmp_path / 'keys.json'
    path.write_bytes(b'synthetic-private-configuration')
    return path


def test_native_private_read_is_read_only(private_file):
    before = (hashlib.sha256(private_file.read_bytes()).digest(), private_file.stat().st_mtime_ns)
    native = Native()
    with ExitStack() as stack:
        handle, _ = native.open_path(private_file, stack, file=True)
        security_before = native.snapshot(handle)
    assert read_private_windows_file(private_file, 1024) == b'synthetic-private-configuration'
    assert before == (hashlib.sha256(private_file.read_bytes()).digest(), private_file.stat().st_mtime_ns)
    with ExitStack() as stack:
        handle, _ = native.open_path(private_file, stack, file=True)
        assert native.snapshot(handle) == security_before


@pytest.mark.parametrize('trustee,rights', [('WD', 'GR'), ('AU', 'GW'), ('BU', 'FA')])
def test_effective_outsider_access_refused(private_file, trustee, rights):
    user = fixture_dacl(private_file.parent)
    fixture_dacl(private_file, f'(A;;FA;;;{user})(A;;{rights};;;{trustee})')
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)


def test_native_deny_is_evaluated_not_merely_ace_allow_text(private_file):
    user = fixture_dacl(private_file.parent)
    # Deny anonymous the same read right an allow ACE would otherwise grant.
    fixture_dacl(private_file, f'(D;;GR;;;AN)(A;;FA;;;{user})(A;;GR;;;AN)')
    assert read_private_windows_file(private_file, 1024)


def test_parent_inherited_exposure_refused(private_file):
    user = fixture_dacl(private_file.parent)
    fixture_dacl(private_file.parent, f'(A;OICI;FA;;;{user})(A;OICI;GR;;;WD)')
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)


def test_parent_delete_child_refused(private_file):
    # Place the private boundary below an attacker-writable directory.
    outer = private_file.parent
    user = fixture_dacl(outer)
    inner = outer / 'private'
    inner.mkdir()
    fixture_dacl(inner)
    path = inner / 'keys.json'
    path.write_bytes(b'fake')
    fixture_dacl(outer, f'(A;OICI;FA;;;{user})(A;;0x40;;;WD)')
    with pytest.raises(CustodyError):
        read_private_windows_file(path, 1024)


def test_file_locked_against_write_and_replace_before_read(private_file, monkeypatch):
    original = Native.validate
    attempted = []
    def validate(self, *args, **kwargs):
        original(self, *args, **kwargs)
        if not kwargs.get('directory') and not kwargs.get('ancestor'):
            with pytest.raises(OSError):
                private_file.write_bytes(b'replacement')
            with pytest.raises(OSError):
                private_file.rename(private_file.with_suffix('.old'))
            with pytest.raises(OSError):
                private_file.parent.rename(private_file.parent.with_name(private_file.parent.name + '-moved'))
            attempted.append(True)
    monkeypatch.setattr(Native, 'validate', validate)
    assert read_private_windows_file(private_file, 1024)
    assert attempted == [True]


def test_oversized_hardlinked_and_missing_files_refused(private_file):
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1)
    alias = private_file.with_suffix('.alias')
    os.link(private_file, alias)
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file.with_suffix('.missing'), 1024)


def test_native_group_deny_prevents_key_read(private_file):
    user = fixture_dacl(private_file.parent)
    fixture_dacl(private_file, f'(D;;GR;;;BU)(A;;FA;;;{user})')
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)


def test_security_api_failure_stops_before_read(private_file, monkeypatch):
    def unavailable(*args):
        raise CustodyError()
    monkeypatch.setattr(Native, 'snapshot', unavailable)
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)


def test_changed_dacl_is_refused_after_check(private_file, monkeypatch):
    original = Native.validate
    user = fixture_dacl(private_file.parent)
    def change_after_validation(self, *args, **kwargs):
        original(self, *args, **kwargs)
        if not kwargs.get('directory') and not kwargs.get('ancestor'):
            fixture_dacl(private_file, f'(A;;FA;;;{user})(A;;GR;;;WD)')
    monkeypatch.setattr(Native, 'validate', change_after_validation)
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)


def test_inheritance_boundary_required(private_file):
    native = Native()
    setter = native.security.SetNamedSecurityInfoW
    setter.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]
    setter.restype = c.c_uint32
    with ExitStack() as stack:
        handle, _ = native.open_path(private_file.parent, stack)
        _, raw = native.snapshot(handle)
    descriptor = c.create_string_buffer(raw)
    present, defaulted, acl = c.c_int(), c.c_int(), c.c_void_p()
    native.require(native.security.GetSecurityDescriptorDacl(descriptor, c.byref(present), c.byref(acl), c.byref(defaulted)))
    assert setter(str(private_file.parent), 1, 0x20000004, None, None, acl, None) == 0
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)


def test_authenticated_deny_cannot_hide_non_authenticated_group_grant(private_file, monkeypatch):
    user = fixture_dacl(private_file.parent)
    # Preserve this deliberately noncanonical order: the trusted user's earlier
    # grant permits opening; the outsider must still be evaluated without AU.
    fixture_dacl(private_file, f'(A;;FA;;;{user})(D;;GR;;;AU)(A;;GR;;;BU)')
    original = Native.validate
    checked = []
    def record(self, *args, **kwargs):
        checked.append(True)
        return original(self, *args, **kwargs)
    monkeypatch.setattr(Native, 'validate', record)
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)
    assert len(checked) == 3


@pytest.mark.parametrize('failure', ['owner', 'null-dacl', 'unsupported-ace'])
def test_inconclusive_descriptor_fails_closed(private_file, monkeypatch, failure):
    native_snapshot = Native.snapshot
    def synthetic_descriptor(self, handle):
        owner, raw = native_snapshot(self, handle)
        if failure == 'owner':
            return 'S-1-5-21-1-2-3-9999', raw
        modified = bytearray(raw)
        if failure == 'null-dacl':
            modified[16:20] = b'\x00' * 4  # Self-relative DACL offset.
        else:
            offset = int.from_bytes(modified[16:20], 'little')
            modified[offset + 8] = 9  # Callback ACE type, rejected before evaluation.
        return owner, bytes(modified)
    monkeypatch.setattr(Native, 'snapshot', synthetic_descriptor)
    with pytest.raises(CustodyError):
        read_private_windows_file(private_file, 1024)
