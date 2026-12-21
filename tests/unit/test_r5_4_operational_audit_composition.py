"""R5.4 proofs: operational dedicated AI audit SQLite composition & incomplete Gemini refusal.

Validates:
- Explicit separation of DISPOSABLE vs OPERATIONAL storage tiers.
- Isolation from workspace, financial DB (`DATABASE_URL`), and registered disposable roots.
- Windows NTFS + Authz DACL custody, disjoint private key directory, version-2 storage policy.
- Exclusive OPS provisioning (`create=True`) vs runtime non-creating open (`create=False`).
- Full execution through `compose_operational_local_ai_runtime` -> `ControlledLocalAIRuntime`
  with HMAC chain continuity, concurrency, backup snapshot verification, interrupted recovery,
  and fail-closed on tampered ACL or missing store.
- Incomplete `GeminiAIProvider` raises contracted `AIContractError(PROVIDER_UNAVAILABLE)`.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import secrets
import shutil
from contextlib import ExitStack
import ctypes as c
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from backend.application.ai_runtime.audit import AuditOutcome
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.explain_certified_planning_scenario import (
    approved_representation,
)
from backend.application.services.local_ai_operational_runtime import (
    RECOMMENDED_DEFAULT_MODEL_ID,
)
from backend.application.services.planning_initial_wealth_fact_builder import (
    build_user_initial_wealth_fact,
)
from backend.application.services.planning_scenario_certification import (
    PlanningScenarioCertification,
)
from backend.database.disposable import create_disposable_root
from backend.domains.planning.assumptions import (
    ContributionTiming,
    OutputMode,
    ProjectionAssumptions,
    RateBasis,
    ReturnType,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.audit_backup import _snapshot_copy, create_backup, verify_backup, simulate_restore
from backend.integrations.ai.audit_capacity import GIB
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.audit_evidence import DisposableEvidenceDirectory, EvidenceUnavailable
from backend.integrations.ai.audit_preservation import AuditPreservation, DisposableReferenceAuthority, PreservationState
from backend.integrations.ai.audit_storage import (
    AuditStorageError,
    AuditStorageTier,
    DisposableAuditStorage,
    OperationalAuditStorage,
    StorageFailure,
)
from backend.integrations.ai.gemini_provider import GeminiAIProvider
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.operational_audit import (
    OperationalSQLiteAuditSink,
    compose_operational_local_ai_runtime,
    inspect_operational_audit_readiness,
    open_operational_audit_sink,
    provision_operational_audit_store,
)
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

MODEL = RECOMMENDED_DEFAULT_MODEL_ID
DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"


@pytest.mark.skipif(os.name != "nt", reason="Native Windows NTFS/ACL operational custody")
def test_operational_backup_verify_restore_and_tamper(tmp_path: Path):
    from test_windows_audit_custody import fixture_dacl

    base = tmp_path / "operational-backup"
    authorized = base / "authorized"
    store = authorized / "store"
    backup = authorized / "backups"
    recovered = authorized / "recovery"
    refused = authorized / "refused"
    keys = authorized / "keys"
    checkpoints = base / "checkpoints"
    reference = base / "reference"
    manifests = base / "manifests"
    for path in (base, authorized, store, backup, recovered, refused, keys,
                 checkpoints, reference, manifests):
        path.mkdir(parents=True)
        fixture_dacl(path)
    config_path = keys / "private-audit.json"
    _write_v2_private_config(config_path)
    fixture_dacl(config_path)
    config = load_private_audit_configuration(config_path)
    source_storage = OperationalAuditStorage(store, key_directory=keys, authorized_root=authorized)
    source = OperationalSQLiteAuditSink(source_storage.path, storage=source_storage,
                                        configuration=config, create=True)
    owner = DisposableReferenceAuthority(DisposableEvidenceDirectory(reference), Ed25519PrivateKey.generate())
    checkpoint = owner.bootstrap(source.chain_snapshot().point())
    controller = AuditPreservation(owner, owner.public_key, DisposableEvidenceDirectory(checkpoints),
                                   active_storage=source_storage)
    controller.cache(checkpoint)
    source = OperationalSQLiteAuditSink(source_storage.path, storage=source_storage,
                                        configuration=config, preservation=controller)
    before = source_storage.path.read_bytes()
    backup_storage = OperationalAuditStorage(backup, key_directory=keys, authorized_root=authorized)
    artifact = create_backup(source, backup_storage, DisposableEvidenceDirectory(manifests))
    diagnosis = verify_backup(artifact, config, controller)
    assert diagnosis.state is PreservationState.VERIFIED and diagnosis.candidate_verified
    recovery_storage = OperationalAuditStorage(recovered, key_directory=keys, authorized_root=authorized)
    rehearsal = simulate_restore(artifact, config, controller, recovery_storage)
    assert rehearsal.candidate_verified and rehearsal.state is PreservationState.RECOVERY_REQUIRED
    restored = OperationalSQLiteAuditSink(recovery_storage.path, storage=recovery_storage, configuration=config)
    assert restored.chain_snapshot() == source.chain_snapshot()
    assert source_storage.path.read_bytes() == before

    backup_storage.path.write_bytes(b"synthetic-tampering")
    assert not verify_backup(artifact, config, controller).candidate_verified
    refused_storage = OperationalAuditStorage(refused, key_directory=keys, authorized_root=authorized)
    with pytest.raises(EvidenceUnavailable):
        simulate_restore(artifact, config, controller, refused_storage)
    assert not refused_storage.path.exists()
    assert source_storage.path.read_bytes() == before


def _write_v2_private_config(path: Path) -> None:
    def _entry() -> dict[str, str]:
        return {
            "status": "ACTIVE",
            "secret_b64": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        }

    payload = {
        "version": 2,
        "active_chain_key_id": "ops-chain-v1",
        "chain_keys": {"ops-chain-v1": _entry()},
        "active_scope_key_id": "ops-scope-v1",
        "scope_keys": {"ops-scope-v1": _entry()},
        "retention_months": 24,
        "capacity_bytes": GIB,
        "warning_percent": 80,
    }
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(payload, stream)


def _make_user() -> UserResponseDTO:
    now = datetime.now(timezone.utc)
    return UserResponseDTO(
        id=uuid4(),
        name="Titular R5.4",
        email="r54-ops@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=now,
        last_login_at=now,
    )


def _unfreeze(value):
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_unfreeze(v) for v in value]
    return value


def _mock_ollama_ok(expected_payload: dict, source_ids: list[str], calls: list[int]):
    wire = {"output": expected_payload, "source_reference_ids": source_ids}

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.22"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": MODEL,
                            "digest": DIGEST,
                            "capabilities": ["completion", "thinking"],
                            "details": {
                                "context_length": 262144,
                                "parameter_size": "4.2B",
                                "quantization_level": "Q4_K_M",
                            },
                        }
                    ]
                },
            )
        if request.url.path == "/api/show":
            return httpx.Response(
                200,
                json={"capabilities": ["completion", "thinking"], "thinking": {"values": [False, True]}},
            )
        if request.url.path == "/api/chat":
            calls.append(1)
            ndjson = (
                json.dumps(
                    {
                        "model": MODEL,
                        "message": {"role": "assistant", "content": json.dumps(wire, ensure_ascii=False)},
                        "done": True,
                        "done_reason": "stop",
                        "prompt_eval_count": 510,
                        "eval_count": 290,
                        "eval_duration": 3_500_000_000,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            return httpx.Response(200, content=ndjson.encode("utf-8"))
        return httpx.Response(404)

    return handler


def test_achado2_incomplete_gemini_provider_raises_provider_unavailable_not_attribute_error():
    incomplete = object.__new__(GeminiAIProvider)
    with pytest.raises(AIContractError) as exc_lab:
        incomplete.require_planning_laboratory()
    assert exc_lab.value.code is AIErrorCode.PROVIDER_UNAVAILABLE

    with pytest.raises(AIContractError) as exc_sim:
        incomplete.require_planning_simulation()
    assert exc_sim.value.code is AIErrorCode.PROVIDER_UNAVAILABLE


@pytest.mark.skipif(os.name != "nt", reason="Native Windows NTFS/ACL operational custody")
def test_achado1_operational_storage_enforces_tier_separation_and_isolation():
    from test_windows_audit_custody import fixture_dacl

    # 1. Workspace path MUST be rejected
    repo_root = Path(__file__).resolve().parents[2]
    with pytest.raises(AuditStorageError) as exc_ws:
        OperationalAuditStorage(
            repo_root / "database" / "ai-audit-store",
            key_directory=repo_root / "database" / "ai-audit-keys",
            authorized_root=repo_root / "database",
        )
    assert exc_ws.value.code is StorageFailure.LOCATION

    # 2. Registered disposable root MUST be rejected by default operational mode (authorized_root=None)
    disp = create_disposable_root()
    try:
        store_d = disp.path / "store"
        keys_d = disp.path / "keys"
        store_d.mkdir()
        keys_d.mkdir()
        fixture_dacl(disp.path)
        fixture_dacl(store_d)
        fixture_dacl(keys_d)
        with pytest.raises(AuditStorageError) as exc_disp:
            OperationalAuditStorage(store_d, key_directory=keys_d)
        assert exc_disp.value.code is StorageFailure.LOCATION
    finally:
        shutil.rmtree(disp.path, ignore_errors=True)


def _apply_isolated_test_dacl(path: Path, *, base_guard: Path, entries: str | None = None) -> str:
    """Apply test-only Windows DACL strictly inside an isolated Temp test directory."""
    from backend.integrations.ai.windows_audit_custody import Native

    norm = Path(os.path.abspath(path))
    guard = Path(os.path.abspath(base_guard))
    if not norm.is_relative_to(guard) or "finanalytics-r54-ops-test-" not in str(guard):
        raise RuntimeError("Refusing ACL write outside isolated R5.4 test directory.")
    native = Native()
    with ExitStack() as stack:
        manager = c.c_void_p()
        native.require(native.authz.AuthzInitializeResourceManager(1, None, None, None, "r54-test", c.byref(manager)))
        stack.callback(native.authz.AuthzFreeResourceManager, manager)
        user, _ = native.process_context(stack, manager)
        if entries is None:
            entries = f"(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)"
        convert = native.security.ConvertStringSecurityDescriptorToSecurityDescriptorW
        convert.argtypes = [c.c_wchar_p, c.c_uint32, c.POINTER(c.c_void_p), c.c_void_p]
        convert.restype = c.c_int
        setter = native.security.SetFileSecurityW
        setter.argtypes = [c.c_wchar_p, c.c_uint32, c.c_void_p]
        setter.restype = c.c_int
        descriptor = c.c_void_p()
        native.require(convert("D:P" + entries, 1, c.byref(descriptor), None))
        stack.callback(native.kernel.LocalFree, descriptor)
        native.require(setter(str(norm), 4, descriptor))
        return user


@pytest.mark.skipif(os.name != "nt", reason="Native Windows NTFS/ACL operational custody")
@pytest.mark.asyncio
async def test_achado1_operational_composition_windows_acl_hmac_backup_concurrency_and_fail_closed(tmp_path: Path):
    from test_windows_audit_custody import fixture_dacl

    # Isolated pytest root (respects conftest sqlite3 audit hook; never touches real %LOCALAPPDATA%\FinAnalytics)
    base = tmp_path / "ops-sim"
    auth_root = base / "authorized-ops"
    store_dir = auth_root / "store"
    backup_dir = auth_root / "backup-store"
    keys_dir = auth_root / "keys"
    fin_db_dir = base / "financial-db"
    fin_db_file = fin_db_dir / "fin_analytics.db"
    cfg_file = keys_dir / "private-audit.json"

    for d in (base, auth_root, store_dir, backup_dir, keys_dir, fin_db_dir):
        d.mkdir(parents=True, exist_ok=True)
        fixture_dacl(d)
    _write_v2_private_config(cfg_file)
    user_sid = fixture_dacl(cfg_file)

    fin_url = f"sqlite+aiosqlite:///{fin_db_file.as_posix()}"

    # 1. Operational path overlapping financial DB is rejected
    with pytest.raises(AuditStorageError):
        OperationalAuditStorage(
            fin_db_dir,
            key_directory=keys_dir,
            authorized_root=base,
            financial_db_paths=(fin_db_file,),
        )

    # 2. Before provisioning: readiness is UNAVAILABLE_FAIL_CLOSED and runtime NEVER creates store silently
    before = inspect_operational_audit_readiness(
        audit_dir=str(store_dir),
        config_file=str(cfg_file),
        database_url=fin_url,
        authorized_root=auth_root,
    )
    assert before.state == "UNAVAILABLE_FAIL_CLOSED"
    assert before.ready is False
    assert not (store_dir / "audit.sqlite3").exists()

    # 3. Explicit OPS provisioning creates exclusive store and passes verify()
    prov = provision_operational_audit_store(
        audit_dir=str(store_dir),
        config_file=str(cfg_file),
        database_url=fin_url,
        authorized_root=auth_root,
    )
    assert prov.state == "ACTIVE"
    assert prov.ready is True
    assert prov.unresolved_count == 0
    assert (store_dir / "audit.sqlite3").is_file()

    # Duplicate provisioning must fail closed (never overwrite existing chain)
    with pytest.raises(RequiredAuditError):
        provision_operational_audit_store(
            audit_dir=str(store_dir),
            config_file=str(cfg_file),
            database_url=fin_url,
            authorized_root=auth_root,
        )

    # Cross-tier guard: disposable SQLiteDemoAuditSink CANNOT accept OperationalAuditStorage
    ops_storage = OperationalAuditStorage(
        store_dir, key_directory=keys_dir, authorized_root=auth_root, financial_db_paths=(fin_db_file,)
    )
    assert ops_storage.storage_tier is AuditStorageTier.OPERATIONAL
    cfg_obj = load_private_audit_configuration(cfg_file)
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(ops_storage.path, configuration=cfg_obj, storage=ops_storage)

    # 4. Compose runtime wired to operational SQLite & execute 2 concurrent synthetic Planning runs
    owner = _make_user()
    now = datetime.now(timezone.utc)
    cert = PlanningScenarioCertification(clock=lambda: now)
    fact = build_user_initial_wealth_fact(amount=Decimal("50000.00"), observed_at=now)
    assumptions = ProjectionAssumptions(
        as_of_date=date(2026, 12, 19),
        scenario_monthly_contribution=Decimal("1500.00"),
        expected_return_rate=Decimal("0.10"),
        return_type=ReturnType.NOMINAL,
        output_mode=OutputMode.NOMINAL,
        inflation_rate=None,
        horizon_months=24,
        target_date=None,
        rate_basis=RateBasis.EFFECTIVE_ANNUAL,
        contribution_timing=ContributionTiming.END_OF_MONTH,
    )
    _, receipt = cert.project_manual_demo(
        engine=ForwardProjectionEngine(),
        principal=owner,
        scenario_id="r54-ops-syn-1",
        initial_wealth=fact,
        assumptions=assumptions,
    )
    ctx = cert.resolve(receipt, principal=owner)
    expected = _unfreeze(approved_representation(ctx))
    source_ids = [s.reference_id for s in ctx.sources]
    calls: list[int] = []

    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_ok(expected, source_ids, calls)),
    )
    try:
        runtime = compose_operational_local_ai_runtime(
            audit_dir=str(store_dir),
            config_file=str(cfg_file),
            endpoint="http://127.0.0.1:11434",
            r4_gate_open=True,
            ollama_execution_enabled=True,
            database_url=fin_url,
            authorized_root=auth_root,
            provider_override=provider,
        )
        assert runtime.durable_audit_ready is True
        r1, r2 = await asyncio.gather(
            runtime.explain_planning_with_fallback(receipt, principal=owner, certification=cert),
            runtime.explain_planning_with_fallback(receipt, principal=owner, certification=cert),
        )
        assert r1["state"] == "APPROVED" and r2["state"] == "APPROVED"
        assert len(calls) == 2

        # Verify HMAC chain, 4 events, zero sensitive leaks, and consistent operational backup
        sink, _, _ = open_operational_audit_sink(
            audit_dir=str(store_dir),
            config_file=str(cfg_file),
            database_url=fin_url,
            authorized_root=auth_root,
            create=False,
        )
        assert sink.verify() == ()
        assert len(sink.inspect().records) == 4
        raw = (store_dir / "audit.sqlite3").read_bytes()
        assert b"r54-ops@example.test" not in raw
        assert b"50000.00" not in raw

        backup_storage = OperationalAuditStorage(
            backup_dir, key_directory=keys_dir, authorized_root=auth_root, financial_db_paths=(fin_db_file,)
        )
        snap = _snapshot_copy(sink, backup_storage)
        assert snap.sequence == 4

        # 5. Tamper Windows ACL on private config (grant Everyone read) -> MUST fail closed with 0 calls!
        fixture_dacl(cfg_file, f"(A;;FA;;;{user_sid})(A;;GR;;;WD)")
        tampered_status = inspect_operational_audit_readiness(
            audit_dir=str(store_dir),
            config_file=str(cfg_file),
            database_url=fin_url,
            authorized_root=auth_root,
        )
        assert tampered_status.state == "UNAVAILABLE_FAIL_CLOSED"
        assert tampered_status.ready is False

        tampered_rt = compose_operational_local_ai_runtime(
            audit_dir=str(store_dir),
            config_file=str(cfg_file),
            endpoint="http://127.0.0.1:11434",
            r4_gate_open=True,
            ollama_execution_enabled=True,
            database_url=fin_url,
            authorized_root=auth_root,
            provider_override=provider,
        )
        assert tampered_rt.durable_audit_ready is False
        calls_before = len(calls)
        with pytest.raises(RequiredAuditError):
            await tampered_rt.explain_planning_with_fallback(receipt, principal=owner, certification=cert)
        assert len(calls) == calls_before
    finally:
        await provider.aclose()
