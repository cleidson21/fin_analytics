"""Execute with python -m backend.integrations.ai.ollama_synthetic_demo.

Disposable synthetic-only proof; imports no application bootstrap, DB, reader,
financial tool or dispatcher. Factual verification is deliberately fixture-local.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from backend.application.ai_runtime.contracts import (
    AICapability, AIContextEntry, AIRequest, AIResponse, AITask, CanonicalOutputSchema,
    CertifiedSourceReference, CostBudget, OutputProperty, OutputSchemaNode,
    OutputValueType, PolicyVersion, PrivacyClassification, RemoteProcessingConsent,
    ServerUserScope, TokenBudget, ToolBudget,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.ai_runtime.validation import CanonicalOutputValidator
from backend.integrations.ai.ollama_provider import OllamaAIProvider, _plain


MODEL = "qwen3.5:4b-q4_K_M"
EXPECTED_DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
SOURCE_ID = "synthetic.planning.fixture-v1"
# Pre-certified fixture only: no claim of operational Planning certification.
# Exact arithmetic consistency is checked in tests, never delegated to the LLM.
FACTS = {"initial_wealth": "50000.00", "monthly_contribution": "1000.00",
         "horizon_months": 120, "hypothetical_final_wealth": "170000.00"}
SENTENCES = (
    "Este exemplo é inteiramente fictício e não representa dados financeiros reais.",
    "O patrimônio inicial informado é de R$ 50.000,00.",
    "O aporte mensal informado é de R$ 1.000,00 durante 120 meses.",
    "O resultado final hipotético fornecido pela fixture sintética é de R$ 170.000,00.",
    "Esse resultado considera somente os aportes e o patrimônio inicial, sem rendimentos.",
    "Não há evidências fornecidas sobre taxas, inflação, impostos ou rentabilidade futura.",
    "Os valores foram fornecidos pela fixture; o modelo não recalculou o planejamento.",
)


def synthetic_request(*, timeout_seconds: float = 60, request_id: str = "synthetic.ollama.demo") -> AIRequest:
    now = datetime.now(timezone.utc)
    source = CertifiedSourceReference(SOURCE_ID, "SYNTHETIC_TEST", "synthetic.fixture",
                                      "1", datetime(2026, 11, 1, tzinfo=timezone.utc))
    properties = tuple(OutputProperty(key, OutputSchemaNode(
        OutputValueType.INTEGER if type(value) is int else OutputValueType.DECIMAL_STRING))
        for key, value in FACTS.items()) + (OutputProperty("explanation", OutputSchemaNode(
            OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING))),)
    return AIRequest(
        request_id=request_id, task=AITask("explain.synthetic.planning", "1"),
        user_scope=ServerUserScope("synthetic.user", "synthetic.scope", now),
        privacy_classification=PrivacyClassification.FINANCIAL,
        remote_processing_consent=RemoteProcessingConsent(False, "local-only-v1", "synthetic.no-consent", now),
        required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
        context=(AIContextEntry("synthetic_planning", FACTS, (SOURCE_ID,)),
                 AIContextEntry("frases_permitidas", SENTENCES, (SOURCE_ID,))),
        source_references=(source,),
        output_schema=CanonicalOutputSchema("synthetic.planning.explanation", "1",
            OutputSchemaNode(OutputValueType.OBJECT, properties=properties), True),
        tool_budget=ToolBudget(), token_budget=TokenBudget(3000, 900, 3900),
        cost_budget=CostBudget(Decimal("0"), "BRL"), deadline_at=now + timedelta(seconds=timeout_seconds),
        policy_versions=(PolicyVersion("synthetic-local-only", "1"),))


def validate_fixture(response: AIResponse) -> None:
    """Finite-language grounding gate, not a universal factual verifier.

    Exact field binding prevents swapping permitted amounts between meanings.
    Every explanation sentence must be fixture-approved and all must occur once;
    no numeric-only regex or untrusted LLM self-evaluation can confer a PASS.
    Canonical factual status remains NOT_PERFORMED, per the unchanged R4 contract.
    """
    output = response.structured_output
    if {ref.reference_id for ref in response.source_references} != {SOURCE_ID}:
        raise AIContractError(AIErrorCode.OUTPUT_SOURCE_INVALID)
    if any(output.get(key) != value for key, value in FACTS.items()):
        raise AIContractError(AIErrorCode.OUTPUT_SOURCE_INVALID,
                              metadata=AIErrorMetadata(field="synthetic_values"))
    sentences = output.get("explanation")
    if (not isinstance(sentences, tuple) or len(sentences) != len(SENTENCES)
            or any(type(s) is not str for s in sentences) or set(sentences) != set(SENTENCES)):
        raise AIContractError(AIErrorCode.OUTPUT_SOURCE_INVALID,
                              metadata=AIErrorMetadata(field="synthetic_grounding"))


def cloud_policy_confirmed() -> bool:
    """Read only cloud settings, never credentials or operational configuration.

    Operator must also verify server restart/logs; client env alone cannot prove
    what an independently running server inherited. No server is started here.
    """
    try:
        settings = json.loads((Path.home() / ".ollama" / "server.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    return os.environ.get("OLLAMA_NO_CLOUD") == "1" and settings.get("disable_ollama_cloud") is True


async def _resources() -> dict[str, Any]:
    result: dict[str, Any] = {}
    try:
        import psutil  # Optional, already-installed diagnostics; never a dependency install.
        processes = []
        for process in psutil.process_iter(["name", "memory_info", "cpu_times"], ad_value=None):
            if (any(name in (process.info["name"] or "").lower() for name in ("ollama", "llama-server"))
                    and process.info["memory_info"] is not None and process.info["cpu_times"] is not None):
                processes.append(process.info)
        result["runtime_process_working_set_bytes"] = sum(p["memory_info"].rss for p in processes)
        result["runtime_process_cpu_seconds"] = sum(p["cpu_times"].user + p["cpu_times"].system for p in processes)
    except (ImportError, OSError):
        result["ram_cpu"] = "UNAVAILABLE"
    try:
        process = await asyncio.create_subprocess_exec("nvidia-smi",
            "--query-gpu=memory.used,utilization.gpu,utilization.memory", "--format=csv,noheader,nounits",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        stdout, _ = await asyncio.wait_for(process.communicate(), 3)
        if process.returncode == 0:
            result["gpu_device_snapshot_mib_gpu_percent_memory_percent"] = stdout.decode().strip()
    except (OSError, asyncio.TimeoutError):
        result["gpu"] = "UNAVAILABLE"
    return result


async def run_demo(*, model_id: str, runs: int, server_cloud_disabled: bool) -> int:
    if not server_cloud_disabled or not cloud_policy_confirmed():
        print(json.dumps({"error": AIErrorCode.PRIVACY_POLICY_DENIED.value,
                          "reason": "Verify server cloud-disabled startup logs and local settings first."}))
        return 1
    provider = OllamaAIProvider(cloud_disabled=True)
    try:
        models = await provider.discover_models()
        model = next((m for m in models if m.model_id == model_id), None)
        if model is None or model.model_digest != EXPECTED_DIGEST:
            raise AIContractError(AIErrorCode.MODEL_UNAVAILABLE)
        print(json.dumps({"model": model.model_id, "digest": model.model_digest,
                          "execution_mode": "LOCAL_ONLY", "context": 4096,
                          "concurrency": 1, "thinking": False, "synthetic_input": FACTS}, ensure_ascii=False), flush=True)
        for index in range(runs):
            before = await _resources()
            request = synthetic_request(request_id=f"synthetic.ollama.demo-{index + 1}")
            report: dict[str, Any] = {"generation": index + 1, "resources_before": before}
            try:
                result = await provider.generate(request, model_id=model_id)
                response = CanonicalOutputValidator().validate(request, result,
                    expected_provider_id=provider.identity.provider_id, expected_model_id=model_id)
                report["json_schema_sources"] = "VALID"
                report["canonical_factual_status"] = response.validation.factual.value
                validate_fixture(response)
                report.update(fixture_factual_validation="PASS", output=_plain(response.structured_output),
                              source_reference_ids=[s.reference_id for s in response.source_references])
            except AIContractError as error:
                report.update(error=error.code.value, field=error.metadata.field,
                              fixture_factual_validation="FAIL_OR_NOT_PERFORMED")
            report.update(metrics=provider.last_metrics, resources_after=await _resources())
            print(json.dumps(report, ensure_ascii=False), flush=True)
            if "error" in report:
                return 1  # No retry, limit escalation or further calls after failure.
        return 0
    except AIContractError as error:
        print(json.dumps({"error": error.code.value}), flush=True)
        return 1
    finally:
        await provider.aclose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--runs", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--server-cloud-disabled", action="store_true",
                        help="Operator verified server startup logs: Ollama cloud disabled: true")
    args = parser.parse_args()
    return asyncio.run(run_demo(model_id=args.model, runs=args.runs,
                               server_cloud_disabled=args.server_cloud_disabled))


if __name__ == "__main__":
    raise SystemExit(main())
