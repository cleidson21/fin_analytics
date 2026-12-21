"""Tests for the Qwen 3.5 4B local homologation preparation kit (strictly synthetic, zero live inference)."""
from __future__ import annotations

import pytest

from backend.application.services.qwen_homologation import (
    RECOMMENDED_LOCAL_OLLAMA_CONFIG,
    build_homologation_runbook,
    build_localized_ai_context_payload,
    collect_hardware_inventory,
    run_synthetic_homologation_suite,
)


def test_recommended_config_and_ptbr_context_normalizer_preserve_gates_and_values():
    assert RECOMMENDED_LOCAL_OLLAMA_CONFIG["execution_mode"] == "LOCAL_ONLY"
    assert RECOMMENDED_LOCAL_OLLAMA_CONFIG["live_enabled"] is False
    assert RECOMMENDED_LOCAL_OLLAMA_CONFIG["cloud_disabled"] is True
    assert RECOMMENDED_LOCAL_OLLAMA_CONFIG["think"] is False
    assert RECOMMENDED_LOCAL_OLLAMA_CONFIG["model_id"] == "qwen3.5:4b-q4_K_M"
    assert RECOMMENDED_LOCAL_OLLAMA_CONFIG["context_tokens_planning"] >= 6144
    assert len(RECOMMENDED_LOCAL_OLLAMA_CONFIG["prerequisites_before_activation"]) >= 4

    normalized = build_localized_ai_context_payload(
        {
            "certified_10_5_b": False,
            "fire_target_brl": "1800000.00",
            "observed_subtotal_brl": "67176.40",
            "nested": [{"monthly_retirement_spending_brl": "6000.00"}],
        }
    )
    assert "certified_10_5_b" not in normalized
    assert "fire_target_brl" not in normalized
    assert normalized["patrimonio_consolidado_certificado"] is False
    assert normalized["meta_independencia_financeira_brl"] == "1800000.00"
    assert normalized["subtotal_observado_brl"] == "67176.40"
    assert normalized["nested"][0]["renda_mensal_desejada_brl"] == "6000.00"


def test_hardware_inventory_and_runbook_are_read_only_and_non_inferential():
    inv = collect_hardware_inventory()
    assert inv["os"]
    assert inv["python_version"]
    assert inv["cpu_logical_cores"] is not None and inv["cpu_logical_cores"] >= 1
    assert inv["gpu_probe_status"] == "NOT_PROBED_NO_LIVE_EXECUTION"
    assert inv["target_model"]["id"] == "qwen3.5:4b"
    assert {p["profile"] for p in inv["benchmark_profiles"]} == {"CPU_ONLY", "GPU_OFFLOAD"}

    runbook = build_homologation_runbook()
    assert runbook["live_inference_executed"] is False
    assert runbook["acceptance_criteria"]["factual_mismatch_tolerance"] == 0
    assert runbook["acceptance_criteria"]["deterministic_numeric_equivalence_required"] is True
    assert len(runbook["benchmark_steps"]) >= 5


@pytest.mark.asyncio
async def test_synthetic_homologation_suite_verifies_equivalence_drift_timeout_and_cancel():
    report = await run_synthetic_homologation_suite()
    assert report["live_inference_executed"] is False

    probe = report["synthetic_ollama_probe"]
    assert probe["service_available"] is True
    assert probe["model_installed"] is True
    assert probe["configured_policy_state"] == "LOCAL_FLAG_ENABLED"
    assert probe["execution_policy_state"] == "POLICY_ENABLED_GATES_CLOSED"
    assert probe["inference_authorization"]["authorized"] is False

    by_id = {case["case_id"]: case for case in report["cases"]}
    assert by_id["structured_valid_equivalence"]["outcome"] == "APPROVED"
    assert by_id["structured_valid_equivalence"]["deterministic_equivalence"] is True
    assert by_id["structured_valid_equivalence"]["mismatched_fields"] == ()
    assert by_id["structured_valid_equivalence"]["tokens_per_second"] > 0

    assert by_id["factual_drift_rejection"]["outcome"] == "REJECTED_FACTUAL"
    assert by_id["timeout_enforcement"]["outcome"] == "TIMEOUT"
    assert by_id["timeout_enforcement"]["error_code"] == "TIMEOUT"
    assert by_id["cancellation_contract"]["outcome"] == "CANCELLED"
