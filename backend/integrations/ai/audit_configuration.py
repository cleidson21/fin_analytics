"""Private file configuration for the isolated audit composition; no env fallback."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.integrations.ai.audit_capacity import AuditStoragePolicy, GIB
from backend.application.ai_runtime.contracts import require_identifier
from backend.application.services.ai_audit_telemetry import (
    AuditEmissionErrorCode, RequiredAuditError,
)


_WORKSPACE = Path(__file__).resolve().parents[3]
_MAX_CONFIGURATION_BYTES = 65536


def _denied() -> RequiredAuditError:
    return RequiredAuditError(AuditEmissionErrorCode.REQUIRED_AUDIT_EMISSION_FAILED)


def _private_bytes(path: Path) -> bytes:
    absolute = Path(os.path.abspath(path))
    if absolute.is_relative_to(_WORKSPACE) or absolute.resolve(strict=True) != absolute:
        raise ValueError
    info = absolute.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & 0x400
            or info.st_size > _MAX_CONFIGURATION_BYTES):
        raise ValueError
    if os.name != "nt" and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077):
        raise ValueError
    if os.name == 'nt':
        from backend.integrations.ai.windows_audit_custody import read_private_windows_file
        return read_private_windows_file(absolute, _MAX_CONFIGURATION_BYTES)
    with absolute.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino, opened.st_size) != (info.st_dev, info.st_ino, info.st_size):
            raise ValueError
        content = stream.read(_MAX_CONFIGURATION_BYTES + 1)
    if len(content) > _MAX_CONFIGURATION_BYTES:
        raise ValueError
    return content


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _key_ring(raw, active_id):
    require_identifier(active_id, "active_key_id")
    if type(raw) is not dict or not raw:
        raise ValueError
    usable = {}
    active_ids = []
    for key_id, entry in raw.items():
        require_identifier(key_id, "key_id")
        if type(entry) is not dict or set(entry) != {"status", "secret_b64"}:
            raise ValueError
        status = entry["status"]
        if status not in {"ACTIVE", "VERIFY_ONLY", "REVOKED"}:
            raise ValueError
        if status == "REVOKED":
            if entry["secret_b64"] is not None:
                raise ValueError
            continue
        if type(entry["secret_b64"]) is not str:
            raise ValueError
        secret = base64.b64decode(entry["secret_b64"], validate=True)
        if len(secret) < 32:
            raise ValueError
        usable[key_id] = secret
        if status == "ACTIVE":
            active_ids.append(key_id)
    if active_ids != [active_id]:
        raise ValueError
    return MappingProxyType(usable)


@dataclass(frozen=True, repr=False)
class PrivateAuditConfiguration:
    """Immutable private snapshot. Any file change requires explicit reopening.

    Revocation/configuration changes block existing instances at their next I/O;
    no silent key reload or policy change occurs during an execution.
    """

    path: Path = field(repr=False)
    fingerprint: bytes = field(repr=False)
    chain_keys: Mapping[str, bytes] = field(repr=False)
    active_chain_key_id: str
    scope_keys: Mapping[str, bytes] = field(repr=False)
    active_scope_key_id: str
    retention_days: int | None
    storage_policy: AuditStoragePolicy | None = None

    def assert_current(self) -> None:
        try:
            if not hmac.compare_digest(hashlib.sha256(_private_bytes(self.path)).digest(), self.fingerprint):
                raise ValueError
        except Exception:
            raise _denied() from None

    def event_factory(self) -> AIAuditEventFactory:
        self.assert_current()
        return AIAuditEventFactory(pseudonymization_key=self.scope_keys[self.active_scope_key_id],
                                   key_id=self.active_scope_key_id)


def load_private_audit_configuration(path: Path) -> PrivateAuditConfiguration:
    """Read only the explicit dedicated file; never JWT, .env or financial config."""
    try:
        content = _private_bytes(Path(path))
        data = json.loads(content, object_pairs_hook=_unique_object)
        common = {
            "version", "chain_keys", "active_chain_key_id", "scope_keys",
            "active_scope_key_id",
        }
        if type(data) is not dict or type(data.get('version')) is not int:
            raise ValueError
        days, policy = None, None
        if data['version'] == 1 and set(data) == common | {'retention_days'}:
            days = data['retention_days']
            if days is not None and (type(days) is not int or days <= 0):
                raise ValueError
        elif data['version'] == 2 and set(data) == common | {'retention_months', 'capacity_bytes', 'warning_percent'}:
            policy = AuditStoragePolicy(data['retention_months'], data['capacity_bytes'], data['warning_percent'])
            if policy.capacity_bytes != GIB:
                raise ValueError
        else:
            raise ValueError
        chain = _key_ring(data["chain_keys"], data["active_chain_key_id"])
        scope = _key_ring(data["scope_keys"], data["active_scope_key_id"])
        # Distinct key IDs/material across purposes and generations.
        secrets = [*chain.values(), *scope.values()]
        if set(chain) & set(scope) or len(set(secrets)) != len(secrets):
            raise ValueError
        return PrivateAuditConfiguration(
            Path(os.path.abspath(path)), hashlib.sha256(content).digest(), chain,
            data["active_chain_key_id"], scope, data["active_scope_key_id"], days, policy,
        )
    except Exception:
        raise _denied() from None
