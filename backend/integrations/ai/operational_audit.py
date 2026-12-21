"""Operational composition for dedicated AI audit SQLite storage (R4-F/P5).

Strictly separates operational storage (`OperationalAuditStorage` + `OperationalSQLiteAuditSink`)
from experimental/disposable storage (`DisposableAuditStorage` + `SQLiteDemoAuditSink`).
Reuses 100% of existing Windows ACL custody, HMAC chaining, PrivateAuditConfiguration,
AuditStoragePolicy (v2), backup, and recovery contracts.

Operational runtime NEVER silently creates an unprovisioned store (`create=False`),
NEVER relaxes disposable boundaries, and ALWAYS fails closed on missing/broken custody.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from backend.application.services.ai_audit_telemetry import (
    AuditEmissionErrorCode,
    RequiredAuditError,
)
from backend.application.services.local_ai_operational_runtime import (
    ControlledLocalAIRuntime,
    LocalAIOperationalProfile,
)
from backend.integrations.ai.audit_configuration import (
    PrivateAuditConfiguration,
    load_private_audit_configuration,
)
from backend.integrations.ai.audit_storage import (
    AuditStorageTier,
    OperationalAuditStorage,
)
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink


def _resolve_financial_db_paths(database_url: str | None) -> tuple[Path, ...]:
    """Extract filesystem path of SQLite financial DB (if any) for strict isolation checks."""
    if not database_url:
        return ()
    lower = database_url.lower()
    for prefix in ("sqlite+aiosqlite:///", "sqlite:///"):
        if lower.startswith(prefix):
            raw = unquote(database_url[len(prefix):]).split("?", 1)[0]
            if raw and raw != ":memory:":
                return (Path(raw).resolve(),)
    return ()


class OperationalSQLiteAuditSink(SQLiteDemoAuditSink):
    """Dedicated operational SQLite audit sink reusing HMAC/transactional core.

    - Strictly requires `OperationalAuditStorage` (rejects `DisposableAuditStorage`).
    - Strictly requires `PrivateAuditConfiguration` version 2 (`storage_policy` mandatory).
    - Preserves `SQLiteDemoAuditSink`'s disposable path guard untouched for experimental callers.
    """

    _admitted_storage_type = OperationalAuditStorage
    storage_tier = AuditStorageTier.OPERATIONAL

    def __init__(
        self,
        path: Path,
        *,
        configuration: PrivateAuditConfiguration,
        storage: OperationalAuditStorage,
        create: bool = False,
        preservation=None,
    ) -> None:
        if (
            type(storage) is not OperationalAuditStorage
            or type(configuration) is not PrivateAuditConfiguration
            or configuration.storage_policy is None
        ):
            raise RequiredAuditError(AuditEmissionErrorCode.REQUIRED_AUDIT_EMISSION_FAILED)
        super().__init__(
            path,
            configuration=configuration,
            storage=storage,
            create=create,
            preservation=preservation,
        )

    def _validate_path(self) -> None:
        if type(self._storage) is not OperationalAuditStorage:
            raise ValueError("Operational audit sink requires OperationalAuditStorage.")
        self._storage._location()
        if self._path != self._storage.path:
            raise ValueError("Operational audit path must match OperationalAuditStorage.path.")


@dataclass(frozen=True)
class OperationalAuditReadiness:
    state: str  # "DURABLE_AUDIT_NOT_PROVISIONED" | "ACTIVE" | "UNAVAILABLE_FAIL_CLOSED"
    ready: bool
    storage_tier: str = AuditStorageTier.OPERATIONAL.value
    unresolved_count: int | None = None
    paths_disclosed: bool = False


def open_operational_audit_sink(
    *,
    audit_dir: str | Path,
    config_file: str | Path,
    database_url: str | None = None,
    authorized_root: Path | None = None,
    create: bool = False,
    preservation=None,
) -> tuple[OperationalSQLiteAuditSink, PrivateAuditConfiguration, OperationalAuditStorage]:
    """Validate Windows ACL custody, private config, and open/provision operational AI audit SQLite."""
    root = Path(audit_dir)
    cfg_path = Path(config_file)
    storage = OperationalAuditStorage(
        root,
        key_directory=cfg_path.parent,
        authorized_root=authorized_root,
        financial_db_paths=_resolve_financial_db_paths(database_url),
    )
    configuration = load_private_audit_configuration(cfg_path)
    sink = OperationalSQLiteAuditSink(
        storage.path,
        configuration=configuration,
        storage=storage,
        create=create,
        preservation=preservation,
    )
    return sink, configuration, storage


def provision_operational_audit_store(
    *,
    audit_dir: str | Path,
    config_file: str | Path,
    database_url: str | None = None,
    authorized_root: Path | None = None,
) -> OperationalAuditReadiness:
    """Explicit OPS-only provisioning step (exclusive create=True); never called by HTTP runtime."""
    sink, _, _ = open_operational_audit_sink(
        audit_dir=audit_dir,
        config_file=config_file,
        database_url=database_url,
        authorized_root=authorized_root,
        create=True,
    )
    unresolved = sink.verify()
    return OperationalAuditReadiness(
        state="ACTIVE",
        ready=True,
        unresolved_count=len(unresolved),
    )


def inspect_operational_audit_readiness(
    *,
    audit_dir: str | None,
    config_file: str | None,
    database_url: str | None = None,
    authorized_root: Path | None = None,
) -> OperationalAuditReadiness:
    """Read-only verification of operational AI audit store without disclosing paths or keys."""
    if not audit_dir and not config_file:
        return OperationalAuditReadiness(state="DURABLE_AUDIT_NOT_PROVISIONED", ready=False)
    if not audit_dir or not config_file:
        return OperationalAuditReadiness(state="UNAVAILABLE_FAIL_CLOSED", ready=False)
    try:
        sink, _, _ = open_operational_audit_sink(
            audit_dir=audit_dir,
            config_file=config_file,
            database_url=database_url,
            authorized_root=authorized_root,
            create=False,
        )
        unresolved = sink.verify()
        return OperationalAuditReadiness(
            state="ACTIVE",
            ready=True,
            unresolved_count=len(unresolved),
        )
    except Exception:
        return OperationalAuditReadiness(state="UNAVAILABLE_FAIL_CLOSED", ready=False)


def compose_operational_local_ai_runtime(
    *,
    audit_dir: str | None,
    config_file: str | None,
    endpoint: str,
    r4_gate_open: bool,
    ollama_execution_enabled: bool,
    database_url: str | None = None,
    authorized_root: Path | None = None,
    provider_override: OllamaAIProvider | None = None,
    timeout_seconds: int | None = None,
) -> ControlledLocalAIRuntime:
    """Compose ControlledLocalAIRuntime wired to dedicated operational SQLite audit when provisioned.

    Always opens operational audit with `create=False` (never silently provisions).
    If audit is missing or fails custody/ACL/HMAC verification, returns a fail-closed
    runtime (`audit_sink=None, event_factory=None`) that blocks dispatch with RequiredAuditError.
    """
    profile = LocalAIOperationalProfile(
        endpoint=endpoint,
        r4_gate_open=bool(r4_gate_open),
        ollama_execution_enabled=bool(ollama_execution_enabled),
        require_durable_audit=True,
        **({"timeout_seconds": timeout_seconds} if timeout_seconds is not None else {}),
    )
    if not audit_dir or not config_file:
        return ControlledLocalAIRuntime(
            profile=profile,
            provider=None,
            audit_sink=None,
            event_factory=None,
        )
    try:
        sink, configuration, _ = open_operational_audit_sink(
            audit_dir=audit_dir,
            config_file=config_file,
            database_url=database_url,
            authorized_root=authorized_root,
            create=False,
        )
        event_factory = configuration.event_factory()
        provider = provider_override or OllamaAIProvider(
            cloud_disabled=True,
            endpoint=endpoint,
            timeout_seconds=float(profile.timeout_seconds),
            context_tokens=profile.context_tokens,
            max_output_tokens=profile.max_output_tokens,
        )
        return ControlledLocalAIRuntime(
            profile=profile,
            provider=provider,
            audit_sink=sink,
            event_factory=event_factory,
        )
    except Exception:
        # Fail closed: never degrade to volatile or unaudited execution.
        return ControlledLocalAIRuntime(
            profile=profile,
            provider=None,
            audit_sink=None,
            event_factory=None,
        )
