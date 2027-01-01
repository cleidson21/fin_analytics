"""Private native Windows DPAPI credential custody for Pluggy read-only access (V4-02B P0).

Security invariants:
- Secrets (`client_secret`, ephemeral `apiKey`) are NEVER stored in Git, `.env`, frontend storage,
  application logs, exception messages, or reports.
- Encrypts credentials at rest using Windows native DPAPI (`CryptProtectData` / `CryptUnprotectData`,
  user-profile scope, `CRYPTPROTECT_UI_FORBIDDEN`) with explicit application entropy.
- Applies and checks a protected current-user DACL for the vault directory and blob under `%LOCALAPPDATA%\\FinAnalytics\\v4\\credentials`.
- Tests MUST inject a disposable `store_path` under `tmp_path` so operational/user directories
  are never touched during automated validation.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import base64
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile
from typing import Any, Protocol
from uuid import UUID

_DPAPI_ENTROPY = b"FinAnalytics.V4.PluggyCredentialVault.v1"
_CRYPTPROTECT_UI_FORBIDDEN = 0x01
_DEFAULT_RELATIVE_PATH = Path("FinAnalytics") / "v4" / "credentials" / "pluggy_credentials.dpapi.json"


class PluggyCredentialError(RuntimeError):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class PluggyCredentials:
    client_id: str
    client_secret: str
    created_at: str
    expires_at: str | None = None
    label: str = "passport-personal"

    def __repr__(self) -> str:
        return (
            f"PluggyCredentials(client_id_len={len(self.client_id)}, "
            f"client_secret='***REDACTED***', label=redacted, expires_at={_parse_iso_utc(self.expires_at)!r})"
        )


class PluggyCredentialStoreProtocol(Protocol):
    custody_kind: str

    def load(self) -> PluggyCredentials: ...

    def save(self, credentials: PluggyCredentials) -> dict[str, Any]: ...

    def delete(self) -> bool: ...

    def describe_metadata(self) -> dict[str, Any]: ...


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_protect(plaintext: bytes) -> bytes:
    if sys.platform != "win32":
        raise PluggyCredentialError("DPAPI_UNSUPPORTED_PLATFORM", "Windows DPAPI requires win32.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptProtectData.argtypes = (
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    )
    crypt32.CryptProtectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = (wintypes.HLOCAL,)
    kernel32.LocalFree.restype = wintypes.HLOCAL

    in_buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    ent_buf = ctypes.create_string_buffer(_DPAPI_ENTROPY, len(_DPAPI_ENTROPY))
    blob_in = _DataBlob(len(plaintext), in_buf)
    blob_ent = _DataBlob(len(_DPAPI_ENTROPY), ent_buf)
    blob_out = _DataBlob()

    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        "FinAnalytics V4 Pluggy Credentials",
        ctypes.byref(blob_ent),
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise PluggyCredentialError("DPAPI_PROTECT_FAILED", "CryptProtectData failed.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    if sys.platform != "win32":
        raise PluggyCredentialError("DPAPI_UNSUPPORTED_PLATFORM", "Windows DPAPI requires win32.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptUnprotectData.argtypes = (
        ctypes.POINTER(_DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    )
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = (wintypes.HLOCAL,)
    kernel32.LocalFree.restype = wintypes.HLOCAL

    in_buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    ent_buf = ctypes.create_string_buffer(_DPAPI_ENTROPY, len(_DPAPI_ENTROPY))
    blob_in = _DataBlob(len(ciphertext), in_buf)
    blob_ent = _DataBlob(len(_DPAPI_ENTROPY), ent_buf)
    blob_out = _DataBlob()

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        ctypes.byref(blob_ent),
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise PluggyCredentialError("DPAPI_UNPROTECT_FAILED", "CryptUnprotectData failed.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _require_unredirected_path(target: Path) -> None:
    for path in (target, target.parent):
        try:
            attributes = getattr(path.lstat(), "st_file_attributes", 0)
        except FileNotFoundError:
            continue
        if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise PluggyCredentialError("PLUGGY_CREDENTIAL_PATH_REDIRECTED")


def _require_private_windows_acl(target: Path, *, configure_directory: bool = False) -> None:
    if sys.platform != "win32":
        raise PluggyCredentialError("DPAPI_UNSUPPORTED_PLATFORM")
    script = """
$ErrorActionPreference = 'Stop'
$path = $env:FINANALYTICS_V4_ACL_TARGET
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$directory = [IO.Directory]::Exists($path)
if ($directory) { $acl = [IO.Directory]::GetAccessControl($path) }
else { $acl = [IO.File]::GetAccessControl($path) }
if ($env:FINANALYTICS_V4_ACL_CONFIGURE -eq '1') {
    $acl.SetSecurityDescriptorSddlForm("D:P(A;OICI;FA;;;$sid)", 'Access')
    $acl.SetOwner($sid)
    if (-not $directory) { exit 1 }
    [IO.Directory]::SetAccessControl($path, $acl)
    $acl = [IO.Directory]::GetAccessControl($path)
}
if ($acl.GetOwner([Security.Principal.SecurityIdentifier]) -ne $sid) { exit 1 }
if ($directory -and -not $acl.AreAccessRulesProtected) { exit 1 }
$rules = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]))
if ($rules.Count -ne 1) { exit 1 }
$rule = $rules[0]
if ($rule.IdentityReference -ne $sid -or $rule.AccessControlType -ne 'Allow' -or $rule.FileSystemRights -ne 'FullControl') { exit 1 }
"""
    ps = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        result = subprocess.run(
            [str(ps), "-NoProfile", "-NonInteractive", "-Command", script],
            env={
                **os.environ,
                "FINANALYTICS_V4_ACL_TARGET": str(target),
                "FINANALYTICS_V4_ACL_CONFIGURE": "1" if configure_directory else "0",
            },
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise PluggyCredentialError("PLUGGY_CREDENTIAL_ACL_UNVERIFIED") from None
    if result.returncode:
        raise PluggyCredentialError("PLUGGY_CREDENTIAL_ACL_UNVERIFIED")


def default_pluggy_credential_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise PluggyCredentialError("LOCALAPPDATA_UNSET", "LOCALAPPDATA environment variable is required.")
    return Path(local_app_data) / _DEFAULT_RELATIVE_PATH


def _validate_uuid(value: str, code: str) -> str:
    try:
        clean = str(value).strip()
        canonical = str(UUID(clean))
        if clean.lower() != canonical:
            raise ValueError
        return canonical
    except (ValueError, TypeError, AttributeError):
        raise PluggyCredentialError(code, f"Invalid UUID format for {code}.") from None


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


class WindowsDpapiCredentialStore:
    """Windows native DPAPI-encrypted credential store with restrictive user ACLs."""

    custody_kind = "WINDOWS_DPAPI"

    def __init__(
        self, store_path: Path | None = None, *, enforce_acl: bool = True, owner_id: str | None = None,
    ) -> None:
        self._store_path = store_path
        self._enforce_acl = enforce_acl
        self._owner_id = UUID(owner_id).hex if owner_id is not None else None

    @property
    def path(self) -> Path:
        if self._store_path is not None:
            return self._store_path
        path = default_pluggy_credential_path()
        if self._owner_id is not None:
            return path.parent / f"pluggy_{self._owner_id}.dpapi.json"
        return path

    def save(self, credentials: PluggyCredentials) -> dict[str, Any]:
        client_id = _validate_uuid(credentials.client_id, "PLUGGY_INVALID_CLIENT_ID")
        secret = (credentials.client_secret or "").strip()
        if not secret or len(secret) < 8:
            raise PluggyCredentialError("PLUGGY_INVALID_CLIENT_SECRET", "Client secret is empty or too short.")

        created = _parse_iso_utc(credentials.created_at)
        expiry = _parse_iso_utc(credentials.expires_at)
        if created is None or (credentials.expires_at is not None and expiry is None):
            raise PluggyCredentialError("PLUGGY_CREDENTIAL_INVALID_TIMESTAMP")
        created_at = created.isoformat()
        expires_at = expiry.isoformat() if expiry else None

        payload = json.dumps(
            {
                "client_id": client_id,
                "client_secret": secret,
                "created_at": created_at,
                "expires_at": expires_at,
                "label": "passport-personal",
            },
            sort_keys=True,
        ).encode("utf-8")
        encrypted = _dpapi_protect(payload)

        target = self.path
        _require_unredirected_path(target)
        if self._enforce_acl and self._store_path is None:
            for directory in (target.parent.parent, target.parent.parent.parent):
                _require_unredirected_path(directory)
        target.parent.mkdir(parents=True, exist_ok=True)
        if self._enforce_acl:
            _require_private_windows_acl(target.parent, configure_directory=True)

        envelope = {
            "version": 1,
            "custody_kind": self.custody_kind,
            "label": "passport-personal",
            "created_at": created_at,
            "expires_at": expires_at,
            "dpapi_blob_b64": base64.b64encode(encrypted).decode("ascii"),
        }
        tmp_path = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=target.parent, suffix=".tmp", delete=False
            ) as stream:
                tmp_path = Path(stream.name)
                json.dump(envelope, stream)
            if self._enforce_acl:
                _require_private_windows_acl(tmp_path)
            os.replace(tmp_path, target)
        except OSError:
            raise PluggyCredentialError("PLUGGY_CREDENTIAL_WRITE_FAILED") from None
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

        return {
            "configured": True,
            "custody_kind": self.custody_kind,
            "acl_restricted": self._enforce_acl,
            "label": "passport-personal",
            "created_at": created_at,
            "expires_at": expires_at,
        }

    def load(self) -> PluggyCredentials:
        target = self.path
        _require_unredirected_path(target)
        if self._enforce_acl and self._store_path is None:
            for directory in (target.parent.parent, target.parent.parent.parent):
                _require_unredirected_path(directory)
        if not target.exists():
            raise PluggyCredentialError("PLUGGY_CREDENTIALS_NOT_CONFIGURED", "Credential vault not found.")
        if self._enforce_acl:
            _require_private_windows_acl(target.parent)
            _require_private_windows_acl(target)
        try:
            envelope = json.loads(target.read_text(encoding="utf-8"))
            blob = base64.b64decode(envelope["dpapi_blob_b64"], validate=True)
        except (OSError, ValueError, KeyError, TypeError):
            raise PluggyCredentialError("PLUGGY_CREDENTIAL_ENVELOPE_CORRUPT") from None

        plaintext = _dpapi_unprotect(blob)
        try:
            data = json.loads(plaintext.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            raise PluggyCredentialError("PLUGGY_CREDENTIAL_PAYLOAD_CORRUPT") from None

        creds = PluggyCredentials(
            client_id=_validate_uuid(data.get("client_id", ""), "PLUGGY_INVALID_CLIENT_ID"),
            client_secret=str(data.get("client_secret") or ""),
            created_at=str(data.get("created_at") or ""),
            expires_at=data.get("expires_at"),
            label=str(data.get("label") or "passport-personal"),
        )
        if not creds.client_secret:
            raise PluggyCredentialError("PLUGGY_INVALID_CLIENT_SECRET")

        exp = _parse_iso_utc(creds.expires_at)
        if creds.expires_at is not None and exp is None:
            raise PluggyCredentialError("PLUGGY_CREDENTIAL_INVALID_TIMESTAMP")
        if exp is not None and exp <= datetime.now(timezone.utc):
            raise PluggyCredentialError("PLUGGY_CREDENTIALS_EXPIRED", "Stored Pluggy secret has expired.")
        return creds

    def delete(self) -> bool:
        target = self.path
        _require_unredirected_path(target)
        if not target.exists():
            return False
        if self._enforce_acl:
            _require_private_windows_acl(target.parent)
            _require_private_windows_acl(target)
        target.unlink()
        return True

    def describe_metadata(self) -> dict[str, Any]:
        """Return safe non-secret custody status (never loads or decrypts secrets)."""
        try:
            target = self.path
        except PluggyCredentialError:
            return {"configured": False, "custody_kind": self.custody_kind, "expires_at": None}
        result = {"configured": False, "custody_kind": self.custody_kind, "expires_at": None}
        try:
            _require_unredirected_path(target)
            if not target.exists():
                return result
            if self._enforce_acl:
                _require_private_windows_acl(target.parent)
                _require_private_windows_acl(target)
            envelope = json.loads(target.read_text(encoding="utf-8"))
            if not isinstance(envelope, dict) or "dpapi_blob_b64" not in envelope:
                raise ValueError
        except PluggyCredentialError:
            return {**result, "status": "PRIVATE_VAULT_UNVERIFIED"}
        except (OSError, ValueError):
            return {**result, "status": "CORRUPT"}
        raw_expiry = envelope.get("expires_at")
        exp = _parse_iso_utc(raw_expiry)
        if raw_expiry is not None and exp is None:
            return {**result, "status": "CORRUPT"}
        expired = bool(exp is not None and exp <= datetime.now(timezone.utc))
        return {
            **result,
            "configured": not expired,
            "expires_at": exp.isoformat() if exp else None,
            "expired": expired,
        }



class InMemoryPluggyCredentialStore:
    """Ephemeral in-memory store strictly for automated unit tests."""

    custody_kind = "MEMORY_TEST_ONLY"

    def __init__(self, credentials: PluggyCredentials | None = None) -> None:
        self._credentials = credentials

    def save(self, credentials: PluggyCredentials) -> dict[str, Any]:
        self._credentials = credentials
        return self.describe_metadata()

    def load(self) -> PluggyCredentials:
        if self._credentials is None:
            raise PluggyCredentialError("PLUGGY_CREDENTIALS_NOT_CONFIGURED")
        exp = _parse_iso_utc(self._credentials.expires_at)
        if exp is not None and exp <= datetime.now(timezone.utc):
            raise PluggyCredentialError("PLUGGY_CREDENTIALS_EXPIRED")
        return self._credentials

    def delete(self) -> bool:
        existed = self._credentials is not None
        self._credentials = None
        return existed

    def describe_metadata(self) -> dict[str, Any]:
        if self._credentials is None:
            return {"configured": False, "custody_kind": self.custody_kind, "expires_at": None}
        return {
            "configured": True,
            "custody_kind": self.custody_kind,
            "label": self._credentials.label,
            "created_at": self._credentials.created_at,
            "expires_at": self._credentials.expires_at,
            "expired": False,
        }


def _main_stdin_cli() -> int:
    """Private stdin writer used by `scripts/v4_setup_pluggy_credentials.ps1` (zero secrets in argv/stdout)."""
    if "--stdin" not in sys.argv:
        print("Use --stdin com JSON {client_id, client_secret, expires_at?} via pipe privado.", file=sys.stderr)
        return 2
    try:
        raw = sys.stdin.read()
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("Payload JSON inválido.")
        creds = PluggyCredentials(
            client_id=str(data.get("client_id") or ""),
            client_secret=str(data.get("client_secret") or ""),
            created_at=datetime.now(timezone.utc).isoformat(),
            expires_at=data.get("expires_at") or None,
        )
        owner = os.environ.get("V4_PLUGGY_OWNER_ID")
        if not owner:
            raise PluggyCredentialError("PLUGGY_OWNER_VAULT_REQUIRED")
        meta = WindowsDpapiCredentialStore(owner_id=owner).save(creds)
        print(json.dumps({"ok": True, **meta}, ensure_ascii=False))
        return 0
    except PluggyCredentialError as err:
        print(json.dumps({"ok": False, "code": err.code}, ensure_ascii=False), file=sys.stderr)
        return 1
    except Exception:
        print(json.dumps({"ok": False, "code": "PLUGGY_CREDENTIAL_SAVE_FAILED"}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_main_stdin_cli())
