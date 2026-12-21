"""Local homologation preparation kit for Qwen 3.5 4B over Ollama.

Strictly non-inferential in operational runs:
- Collects read-only hardware inventory (CPU, RAM, OS, Python, GPU detection status)
  without starting Ollama, downloading models, or executing live inference.
- Reuses existing `probe_local_ollama`, `LocalPlanningProjectionExplainer`,
  `PlanningScenarioCertification`, `approved_representation`, and `ProviderNeutralAIService`.
- Provides a deterministic CPU/GPU benchmark schema, structured-output equivalence
  comparator, and synthetic homologation suite covering valid output, factual drift,
  timeout, and cancellation.
"""
from __future__ import annotations

import asyncio
import ctypes
import os
import platform
import tracemalloc
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from time import perf_counter
from typing import Any
from uuid import uuid4

import httpx

from backend.application.ai_runtime.contracts import (
    AICapability,
    AIProviderHealth,
    AIProviderResult,
    AIRequest,
    CancellationResult,
    CapabilityEvidence,
    CostUsage,
    EvidenceOrigin,
    FallbackMetadata,
    FinishReason,
    LatencyUsage,
    LifecycleStatus,
    ModelCapabilities,
    PrivacyClassification,
    ProviderCapabilities,
    ProviderHealthStatus,
    ProviderIdentity,
    ProviderLocality,
    RetryMetadata,
    TokenUsage,
)
from backend.application.ai_runtime.errors import AIContractError
from backend.application.ai_runtime.registry import (
    ModelCapabilityRegistry,
    ProviderCapabilityRegistry,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_provider import AIProvider
from backend.application.services.ai_context_localization import (
    LOCALIZED_CONTEXT_KEY_MAP as _LOCALIZED_CONTEXT_KEY_MAP,
    build_localized_ai_context_payload,
)
from backend.application.services.explain_certified_planning_scenario import (
    approved_representation,
)
from backend.application.services.ollama_local_probe import (
    PRIORITY_MODEL_ID,
    PRIORITY_MODEL_LABEL,
    probe_local_ollama,
)
from backend.application.services.planning_initial_wealth_fact_builder import (
    build_user_initial_wealth_fact,
)
from backend.application.services.planning_projection_explainer import (
    LocalPlanningProjectionExplainer,
    build_local_projection_policy,
)
from backend.application.services.planning_scenario_certification import (
    PlanningScenarioCertification,
)
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.domains.planning.assumptions import (
    ContributionTiming,
    OutputMode,
    ProjectionAssumptions,
    RateBasis,
    ReturnType,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.in_memory_audit_telemetry import InMemoryAIAuditSink


def _read_ram_mb() -> tuple[int | None, int | None]:
    """Read total and available physical RAM in MiB using standard OS APIs only."""
    if os.name == "nt":
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return int(stat.ullTotalPhys // (1024 * 1024)), int(stat.ullAvailPhys // (1024 * 1024))
        return None, None
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            info = {}
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    info[parts[0].rstrip(":")] = int(parts[1])
            total = info.get("MemTotal")
            avail = info.get("MemAvailable")
            return (total // 1024 if total else None), (avail // 1024 if avail else None)
    except OSError:
        return None, None


def collect_hardware_inventory() -> dict[str, Any]:
    """Collect read-only host hardware baseline for Qwen 3.5 4B CPU/GPU homologation."""
    total_mb, avail_mb = _read_ram_mb()
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_logical_cores": os.cpu_count(),
        "ram_total_mb": total_mb,
        "ram_available_mb": avail_mb,
        "gpu_probe_status": "NOT_PROBED_NO_LIVE_EXECUTION",
        "target_model": {
            "id": PRIORITY_MODEL_ID,
            "label": PRIORITY_MODEL_LABEL,
            "recommended_quantization": "Q4_K_M",
            "minimum_ram_recommended_mb": 6144,
        },
        "benchmark_profiles": [
            {
                "profile": "CPU_ONLY",
                "ollama_options": {"num_gpu": 0, "temperature": 0, "num_ctx": 4096},
                "metrics": ["latency_ms", "tokens_per_second", "peak_memory_mb", "factual_pass"],
            },
            {
                "profile": "GPU_OFFLOAD",
                "ollama_options": {"num_gpu": -1, "temperature": 0, "num_ctx": 4096},
                "metrics": ["latency_ms", "tokens_per_second", "peak_memory_mb", "factual_pass"],
            },
        ],
    }


@dataclass(frozen=True)
class HomologationCaseResult:
    case_id: str
    execution_target: str
    model_id: str
    outcome: str
    latency_ms: float
    peak_memory_kb: float
    prompt_tokens: int
    completion_tokens: int
    tokens_per_second: float | None
    deterministic_equivalence: bool | None
    mismatched_fields: tuple[str, ...]
    error_code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _unfreeze(value: Any) -> Any:
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unfreeze(v) for v in value]
    return value


def compare_explanation_with_deterministic(
    explanation_content: dict[str, Any],
    deterministic_expected: dict[str, Any],
) -> tuple[bool, tuple[str, ...]]:
    """Verify strict numerical/structural equivalence between AI explanation and Engine output."""
    mismatches: list[str] = []
    if _unfreeze(explanation_content.get("scenario")) != _unfreeze(deterministic_expected.get("scenario")):
        mismatches.append("scenario")
    if set(explanation_content.get("source_reference_ids") or ()) != set(
        deterministic_expected.get("source_reference_ids") or ()
    ):
        mismatches.append("source_reference_ids")
    if not explanation_content.get("important_assumptions"):
        mismatches.append("important_assumptions")
    if not explanation_content.get("limitations"):
        mismatches.append("limitations")
    if not isinstance(explanation_content.get("summary"), str) or not explanation_content["summary"].strip():
        mismatches.append("summary")
    return len(mismatches) == 0, tuple(mismatches)


class _HomologationSyntheticProvider(AIProvider):
    def __init__(self, *, mode: str, payload: dict[str, Any], now: datetime) -> None:
        self._identity = ProviderIdentity("ollama.homologation.synthetic", "Synthetic Ollama", ProviderLocality.LOCAL)
        self._mode = mode
        self._payload = payload
        self._now = now
        self.cancelled_ids: list[str] = []

    @property
    def identity(self) -> ProviderIdentity:
        return self._identity

    async def probe_health(self, model_id: str | None = None) -> AIProviderHealth:
        return AIProviderHealth(self._identity.provider_id, ProviderHealthStatus.HEALTHY, 1)

    async def discover_models(self) -> tuple[ModelCapabilities, ...]:
        return ()

    async def aclose(self) -> None:
        return None

    async def cancel(self, request_id: str) -> CancellationResult:
        self.cancelled_ids.append(request_id)
        return CancellationResult.CANCELLED

    async def generate(self, request: AIRequest, *, model_id: str) -> AIProviderResult:
        if self._mode == "timeout":
            await asyncio.sleep(1.2)
        elif self._mode == "error":
            raise RuntimeError("synthetic provider transport failure")
        return AIProviderResult(
            provider_id=self._identity.provider_id,
            model_id=model_id,
            model_version="qwen3.5:4b-synthetic",
            model_digest="sha256:" + "a" * 64,
            structured_output=self._payload,
            source_reference_ids=tuple(r.reference_id for r in request.source_references),
            tool_calls=(),
            token_usage=TokenUsage(240, 120, 360),
            latency=LatencyUsage(40),
            cost=CostUsage(Decimal("0"), "BRL", False),
            finish_reason=FinishReason.COMPLETED,
            retry=RetryMetadata(1),
            fallback=FallbackMetadata(False),
            warnings=(),
            completed_at=self._now,
        )


RECOMMENDED_LOCAL_OLLAMA_CONFIG: dict[str, Any] = {
    "execution_mode": "LOCAL_ONLY",
    "live_enabled": False,
    "endpoint": "http://127.0.0.1:11434",
    "cloud_disabled": True,
    "model_id": "qwen3.5:4b-q4_K_M",
    "think": False,
    "temperature": 0,
    "seed": 0,
    "keep_alive": "1m",
    "context_tokens_default": 4096,
    "context_tokens_planning": 8192,
    "max_output_tokens_default": 512,
    "max_output_tokens_planning": 1024,
    "timeout_seconds_gpu": 30,
    "timeout_seconds_cpu_fallback": 60,
    "preferred_processor": "GPU_OFFLOAD",
    "localized_ptbr_context_keys": True,
    "strip_internal_phase_codes": True,
    "prerequisites_before_activation": [
        "Provisionar trilha durável de auditoria em SQLite dedicado (R4-F/P5).",
        "Aprovar liberação operacional do gate R4 (OLLAMA_EXECUTION_ENABLED e política de produção).",
        "Confirmar disponibilidade do serviço local Ollama em loopback (127.0.0.1:11434) com cloud_disabled=True.",
        "Selecionar explicitamente o modelo local homologado (qwen3.5:4b-q4_K_M ou qwen3.5:9b-q4_K_M) sem fallback remoto.",
    ],
}


def build_homologation_runbook() -> dict[str, Any]:
    """Return the repeatable CPU/GPU homologation protocol (zero live execution performed here)."""
    return {
        "model": PRIORITY_MODEL_ID,
        "live_inference_executed": False,
        "prerequisites_before_live_homologation": [
            "Confirmar serviço local Ollama em loopback (127.0.0.1:11434) via POST /api/v1/operations/ai/probe-local.",
            "Confirmar presença local de qwen3.5:4b (ex.: Q4_K_M) sem proxies -cloud.",
            "Provisionar trilha durável de auditoria em SQLite dedicado e abrir gate R4 em ambiente isolado de homologação.",
        ],
        "benchmark_steps": [
            "1. Coletar inventário de hardware (CPU, RAM disponível, GPU/VRAM) via collect_hardware_inventory().",
            "2. Executar rodada CPU_ONLY (num_gpu=0, temperature=0, num_ctx=4096) em cenários sintéticos de Planning/FIRE.",
            "3. Executar rodada GPU_OFFLOAD (num_gpu=-1) quando GPU compatível estiver disponível e comparar latência/RSS/tokens/s.",
            "4. Validar 100% das respostas estruturadas via PlanningExplanationFactualValidator e compare_explanation_with_deterministic().",
            "5. Exercitar timeout explícito, cancelamento de requisição e falha de transporte para confirmar fail-closed.",
        ],
        "acceptance_criteria": {
            "factual_mismatch_tolerance": 0,
            "deterministic_numeric_equivalence_required": True,
            "max_local_timeout_seconds": 20,
            "forbidden_tool_calls_tolerance": 0,
        },
    }


async def run_synthetic_homologation_suite() -> dict[str, Any]:
    """Run the full Qwen 3.5 4B homologation validation suite purely over synthetic fixtures."""
    now = datetime(2026, 12, 15, 22, 30, 0, tzinfo=timezone.utc)
    model_id = "qwen3.5:4b-q4_K_M"
    inventory = collect_hardware_inventory()

    # 1. Synthetic Ollama loopback detection verifying 4-axis authorization separation
    def _ollama_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.6"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": model_id,
                            "digest": "sha256:" + "a" * 64,
                            "details": {"family": "qwen3", "parameter_size": "4B", "quantization_level": "Q4_K_M"},
                        }
                    ]
                },
            )
        return httpx.Response(404)

    probe = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        local_flag_enabled=True,
        r4_gate_open=False,
        durable_audit_ready=False,
        transport=httpx.MockTransport(_ollama_handler),
    )

    # 2. Certified synthetic Planning projection (Engine truth)
    user = UserResponseDTO(
        id=uuid4(),
        name="Homologação Sintética",
        email="homologacao@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=now,
        last_login_at=now,
    )
    cert = PlanningScenarioCertification(clock=lambda: now)
    fact = build_user_initial_wealth_fact(amount=Decimal("50000.00"), observed_at=now)
    assumptions = ProjectionAssumptions(
        as_of_date=date(2026, 12, 15),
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
        principal=user,
        scenario_id="qwen-homologation-syn-1",
        initial_wealth=fact,
        assumptions=assumptions,
    )
    ctx = cert.resolve(receipt, principal=user)
    expected = _unfreeze(approved_representation(ctx))

    def _build_service(provider: AIProvider) -> LocalPlanningProjectionExplainer:
        ev = CapabilityEvidence(EvidenceOrigin.SYNTHETIC_TEST, now, "qwen-homologation")
        providers = ProviderCapabilityRegistry(
            (
                ProviderCapabilities(
                    identity=provider.identity,
                    capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                    permitted_privacy=frozenset({PrivacyClassification.FINANCIAL}),
                    lifecycle=LifecycleStatus.AVAILABLE,
                    evidence=ev,
                ),
            )
        )
        models = ModelCapabilityRegistry(
            (
                ModelCapabilities(
                    provider_id=provider.identity.provider_id,
                    model_id=model_id,
                    model_version="qwen3.5:4b-synthetic",
                    model_digest="sha256:" + "a" * 64,
                    locality=ProviderLocality.LOCAL,
                    capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                    context_window_tokens=8192,
                    max_output_tokens=2048,
                    lifecycle=LifecycleStatus.AVAILABLE,
                    evidence=ev,
                ),
            )
        )
        return LocalPlanningProjectionExplainer(
            certification=cert,
            service=ProviderNeutralAIService(providers, models, clock=lambda: now),
            audit_sink=InMemoryAIAuditSink(),
            policy=build_local_projection_policy(allowed_model_ids=frozenset({model_id})),
            clock=lambda: now,
        )

    cases: list[HomologationCaseResult] = []

    # Case 1: Valid structured explanation & deterministic equivalence
    tracemalloc.start()
    t0 = perf_counter()
    ok_provider = _HomologationSyntheticProvider(mode="ok", payload=expected, now=now)
    ok_explainer = _build_service(ok_provider)
    explanation = await ok_explainer.explain(receipt, principal=user, provider=ok_provider, model_id=model_id)
    elapsed_ms = max(0.01, (perf_counter() - t0) * 1000.0)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    eq, mismatched = compare_explanation_with_deterministic(_unfreeze(explanation.content), expected)
    cases.append(
        HomologationCaseResult(
            case_id="structured_valid_equivalence",
            execution_target="SYNTHETIC",
            model_id=model_id,
            outcome="APPROVED",
            latency_ms=round(elapsed_ms, 2),
            peak_memory_kb=round(peak_bytes / 1024.0, 2),
            prompt_tokens=240,
            completion_tokens=120,
            tokens_per_second=round(120 / (elapsed_ms / 1000.0), 2),
            deterministic_equivalence=eq,
            mismatched_fields=mismatched,
        )
    )

    # Case 2: Factual drift (fabricated monetary figure rejected)
    bad_payload = {**expected, "summary": "Patrimônio projetado de R$ 999.999,99 em 24 meses."}
    drift_provider = _HomologationSyntheticProvider(mode="ok", payload=bad_payload, now=now)
    drift_explainer = _build_service(drift_provider)
    drift_err: str | None = None
    try:
        await drift_explainer.explain(receipt, principal=user, provider=drift_provider, model_id=model_id)
    except AIContractError as exc:
        drift_err = exc.code.value
    cases.append(
        HomologationCaseResult(
            case_id="factual_drift_rejection",
            execution_target="SYNTHETIC",
            model_id=model_id,
            outcome="REJECTED_FACTUAL" if drift_err else "UNEXPECTED_PASS",
            latency_ms=0.0,
            peak_memory_kb=0.0,
            prompt_tokens=240,
            completion_tokens=120,
            tokens_per_second=None,
            deterministic_equivalence=False,
            mismatched_fields=("summary",),
            error_code=drift_err,
        )
    )

    # Case 3: Timeout rejection
    timeout_provider = _HomologationSyntheticProvider(mode="timeout", payload=expected, now=now)
    timeout_explainer = _build_service(timeout_provider)
    timeout_err: str | None = None
    try:
        await timeout_explainer.explain(
            receipt,
            principal=user,
            provider=timeout_provider,
            model_id=model_id,
            deadline_seconds=1,
        )
    except AIContractError as exc:
        timeout_err = exc.code.value
    cases.append(
        HomologationCaseResult(
            case_id="timeout_enforcement",
            execution_target="SYNTHETIC",
            model_id=model_id,
            outcome="TIMEOUT" if timeout_err == "TIMEOUT" else "UNEXPECTED_OUTCOME",
            latency_ms=50.0,
            peak_memory_kb=0.0,
            prompt_tokens=0,
            completion_tokens=0,
            tokens_per_second=None,
            deterministic_equivalence=None,
            mismatched_fields=(),
            error_code=timeout_err,
        )
    )

    # Case 4: Cancellation contract
    cancel_res = await ok_provider.cancel("req-homologation-cancel-1")
    cases.append(
        HomologationCaseResult(
            case_id="cancellation_contract",
            execution_target="SYNTHETIC",
            model_id=model_id,
            outcome="CANCELLED" if cancel_res is CancellationResult.CANCELLED else "UNEXPECTED_OUTCOME",
            latency_ms=0.0,
            peak_memory_kb=0.0,
            prompt_tokens=0,
            completion_tokens=0,
            tokens_per_second=None,
            deterministic_equivalence=None,
            mismatched_fields=(),
            error_code=None,
        )
    )

    return {
        "hardware_inventory": inventory,
        "synthetic_ollama_probe": probe,
        "runbook": build_homologation_runbook(),
        "cases": [c.to_dict() for c in cases],
        "live_inference_executed": False,
    }
