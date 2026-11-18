"""Bounded Gemini catalog discovery and offline SDK laboratory composition."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from backend.application.ai_runtime.contracts import (
    AICapability, CapabilityEvidence, CostBudget, CostUsage, EvidenceOrigin, ExecutionMode,
    LifecycleStatus, PolicyVersion, PrivacyClassification, ProviderCapabilities,
    RemoteProcessingConsent, TokenBudget,
)
from backend.application.ai_runtime.errors import AIContractError
from backend.application.ai_runtime.registry import ModelCapabilityRegistry, ProviderCapabilityRegistry
from backend.application.services.ai_execution_guard import AIExecutionGuard, IsolatedExecutionPolicy
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.integrations.ai.audit_demo import synthetic_scenario
from backend.integrations.ai.gemini_provider import GeminiAIProvider, validate_synthetic_request
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.ollama_synthetic_demo import synthetic_request


# Exact official model cards verify text output and structured outputs. This
# grants no account availability, quota, generation-quality or free-tier status.
DOCUMENTED_STRUCTURED_MODELS = frozenset({
    "models/gemini-2.5-flash", "models/gemini-2.5-flash-lite",
    "models/gemini-3.5-flash-lite", "models/gemini-3.8-flash",
})


def laboratory_request(principal, *, request_id="synthetic.gemini.lab"):
    now = datetime.now(timezone.utc)
    request = synthetic_request(compact=True, request_id=request_id)
    return replace(request, user_scope=TrustedServerUserScopeResolver().resolve(principal),
        privacy_classification=PrivacyClassification.INTERNAL, execution_mode=ExecutionMode.REMOTE_ONLY,
        remote_processing_consent=RemoteProcessingConsent(True, "synthetic-lab-v1", "synthetic-lab-authorization", now),
        token_budget=TokenBudget(4096, 512, 4608), cost_budget=CostBudget(Decimal("0"), "USD"),
        deadline_at=now + timedelta(seconds=30), policy_versions=(PolicyVersion("synthetic-gemini-lab", "1"),))


async def laboratory_runtime(provider, *, model_id, private_configuration, audit_path, models=None):
    models = await provider.discover_models() if models is None else models
    principal = synthetic_scenario().principal
    request = laboratory_request(principal)
    capabilities = frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT})
    providers = ProviderCapabilityRegistry((ProviderCapabilities(provider.identity, capabilities,
        frozenset({PrivacyClassification.INTERNAL}), LifecycleStatus.AVAILABLE,
        CapabilityEvidence(EvidenceOrigin.PROVIDER_DISCOVERY, datetime.now(timezone.utc), "Gemini catalog only")),))
    service = ProviderNeutralAIService(providers, ModelCapabilityRegistry(models))
    policy = IsolatedExecutionPolicy(frozenset({request.task.kind}), request.policy_versions,
        request.token_budget, Decimal("0"), "USD", timedelta(seconds=30),
        allowed_privacy=frozenset({PrivacyClassification.INTERNAL}), execution_mode=ExecutionMode.REMOTE_ONLY,
        allowed_model_ids=frozenset({model_id}), remote_request_validator=validate_synthetic_request)
    guard = AIExecutionGuard(service, policy=policy, clock=lambda: datetime.now(timezone.utc))
    runtime = IsolatedAIRuntime.from_private_configuration(guard=guard, configuration_path=private_configuration,
        audit_path=audit_path, providers=(provider,), create=True)
    return runtime, request, principal


async def catalog_report(*, dotenv_path=None):
    # Credential loading is explicit and restricted to this authorized CLI;
    # no application configuration, financial reader or operational DB import.
    from backend.integrations.ai.gemini_lab_credentials import load_root_gemini_lab_credential, _ROOT_DOTENV
    report = {"key_present": False, "sdk": "google-genai==2.34.0", "live_generations": 0,
              "project_tier": "NOT_VERIFIED", "remaining_quota": "NOT_VERIFIED",
              "live_status": "BLOCKED_NO_ACCOUNT_SCOPED_NO_CHARGE_EVIDENCE"}
    try:
        if dotenv_path is not None and Path(dotenv_path).resolve() != _ROOT_DOTENV:
            raise ValueError
        credential = load_root_gemini_lab_credential()
        credential.require_current_source()
    except (AIContractError, OSError, ValueError):
        return {**report, "catalog_status": "BLOCKED_CREDENTIAL_ABSENT", "models": []}
    key = credential.api_key
    report['key_present'] = True
    provider = GeminiAIProvider(api_key=key, structured_model_ids=DOCUMENTED_STRUCTURED_MODELS)
    try:
        await provider.discover_models()
        return {**report, "catalog_status": "COMPLETED",
                "observed_at_utc": datetime.now(timezone.utc).isoformat(), "models": list(provider.catalog_metadata)}
    except AIContractError as error:
        return {**report, "catalog_status": "BLOCKED", "safe_error": error.code.value, "models": []}
    finally:
        await provider.aclose()


def main():
    parser = argparse.ArgumentParser(description="Catalog only. Live generation is disabled pending billing/quota proof.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = asyncio.run(catalog_report())
    if args.output:
        # Explicit caller path; contains technical metadata only, never key values.
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "models"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
