"""Reproducible synthetic demonstration: python -m backend.integrations.ai.audit_demo."""

import asyncio
import base64
import json
import os
import secrets
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID
from unittest.mock import patch

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.contracts import (
    AICapability, AIContextEntry, AIRequest, AITask, CanonicalOutputSchema,
    CapabilityEvidence, CertifiedSourceReference, CostBudget, CostUsage, EvidenceOrigin, ModelCapabilities,
    LifecycleStatus, OutputProperty, OutputSchemaNode, OutputValueType,
    PolicyVersion, PrivacyClassification, ProviderCapabilities, ProviderIdentity,
    ProviderLocality, RemoteProcessingConsent, TokenBudget, TokenUsage, ToolBudget,
)
from backend.application.ai_runtime.registry import ModelCapabilityRegistry, ProviderCapabilityRegistry
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.ai_execution_guard import AIExecutionGuard, IsolatedExecutionPolicy
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.database.disposable import create_disposable_root, require_disposable_sqlite_path
from backend.domain.enums.user_role import UserRole
from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime


NOW = datetime(2030, 1, 1, 12, tzinfo=timezone.utc)


@dataclass
class SyntheticScenario:
    request: AIRequest
    principal: UserResponseDTO
    provider: DeterministicFakeAIProvider
    providers: ProviderCapabilityRegistry
    models: ModelCapabilityRegistry
    policy: IsolatedExecutionPolicy
    factory: AIAuditEventFactory
    cost_bound: CostUsage

    def guard(self, *, clock=lambda: NOW):
        service = ProviderNeutralAIService(self.providers, self.models, clock=clock)
        return AIExecutionGuard(service, policy=self.policy, clock=clock)

    def runtime(self, sink, *, clock=lambda: NOW):
        return IsolatedAIRuntime(guard=self.guard(clock=clock), audit_sink=sink, event_factory=self.factory)

    async def execute(self, runtime, *, request=None, principal=None, model_id="synthetic-model"):
        return await runtime.execute(request or self.request, principal=principal or self.principal,
                                     provider=self.provider, model_id=model_id, cost_bound=self.cost_bound)


def synthetic_scenario() -> SyntheticScenario:
    principal = UserResponseDTO(UUID("11111111-1111-4111-8111-111111111111"),
                                "synthetic@example.test", "Synthetic", UserRole.ADMIN,
                                True, True, NOW, None)
    identity = ProviderIdentity("synthetic.local", "Fake only", ProviderLocality.LOCAL)
    evidence = CapabilityEvidence(EvidenceOrigin.SYNTHETIC_TEST, NOW, "synthetic-fixture")
    capabilities = frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT})
    model = ModelCapabilities(identity.provider_id, "synthetic-model", "1", "synthetic-digest",
                              ProviderLocality.LOCAL, capabilities, 4096, 512,
                              LifecycleStatus.AVAILABLE, evidence)
    provider_contract = ProviderCapabilities(identity, capabilities,
                                             frozenset({PrivacyClassification.INTERNAL}),
                                             LifecycleStatus.AVAILABLE, evidence)
    policy_versions = (PolicyVersion("synthetic-policy", "1"),)
    request = AIRequest(
        request_id="synthetic-request", task=AITask("SYNTHETIC_PROOF", "1"),
        user_scope=TrustedServerUserScopeResolver(clock=lambda: NOW).resolve(principal),
        privacy_classification=PrivacyClassification.INTERNAL,
        remote_processing_consent=RemoteProcessingConsent(False, "1", "synthetic-consent", NOW),
        required_capabilities=capabilities,
        context=(AIContextEntry("synthetic_fact", "synthetic-input-marker", ()),),
        source_references=(),
        output_schema=CanonicalOutputSchema("synthetic-answer", "1", OutputSchemaNode(
            OutputValueType.OBJECT, properties=(OutputProperty("summary", OutputSchemaNode(OutputValueType.STRING)),),
        ), False),
        tool_budget=ToolBudget(), token_budget=TokenBudget(256, 128, 384),
        cost_budget=CostBudget(Decimal("0.000000"), "BRL"), deadline_at=NOW + timedelta(seconds=10),
        policy_versions=policy_versions,
    )
    cost = CostUsage(Decimal("0.000000"), "BRL", False)
    provider = DeterministicFakeAIProvider(identity=identity, models=(model,),
                                          output={"summary": "synthetic-output-marker"},
                                          token_usage=TokenUsage(10, 5, 15), cost=cost, completed_at=NOW)
    return SyntheticScenario(
        request, principal, provider, ProviderCapabilityRegistry((provider_contract,)),
        ModelCapabilityRegistry((model,)), IsolatedExecutionPolicy(
            frozenset({"SYNTHETIC_PROOF"}), policy_versions, TokenBudget(512, 256, 768),
            Decimal("0.000000"), "BRL", timedelta(seconds=30),
        ), AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="demo-scope-v1"), cost,
    )


def synthetic_financial_scenario() -> SyntheticScenario:
    """Fictitious certified Decimal fact and citation; no financial reader is used."""
    scenario = synthetic_scenario()
    source = CertifiedSourceReference("synthetic.planning.monthly-v1", "SYNTHETIC_FACT",
                                       "synthetic.planning", "1", NOW)
    scenario.request = replace(
        scenario.request, request_id="synthetic-financial-request",
        privacy_classification=PrivacyClassification.FINANCIAL,
        context=(AIContextEntry("fictional_monthly_contribution",
                               {"amount": "1250.00", "currency": "BRL"}, (source.reference_id,)),),
        source_references=(source,), output_schema=CanonicalOutputSchema(
            "synthetic-financial-answer", "1", OutputSchemaNode(OutputValueType.OBJECT, properties=(
                OutputProperty("summary", OutputSchemaNode(OutputValueType.STRING)),
                OutputProperty("certified_amount", OutputSchemaNode(OutputValueType.DECIMAL_STRING)),
            )), True,
        ),
    )
    scenario.policy = replace(scenario.policy, allowed_privacy=frozenset({PrivacyClassification.FINANCIAL}))
    scenario.providers = ProviderCapabilityRegistry((replace(
        next(iter(scenario.providers)), permitted_privacy=frozenset({PrivacyClassification.FINANCIAL}),
    ),))
    scenario.provider._source_reference_ids = (source.reference_id,)
    scenario.provider._output = {"summary": "Fictitious certified monthly contribution.", "certified_amount": "1250.00"}
    return scenario


def write_synthetic_private_configuration(path, *, retention_days=None):
    """Create independent ephemeral keys only in a verified disposable location."""
    require_disposable_sqlite_path(path, allow_memory=False)
    def entry():
        return {"status": "ACTIVE", "secret_b64": base64.b64encode(secrets.token_bytes(32)).decode("ascii")}
    data = {
        "version": 1, "active_chain_key_id": "demo-chain-v1", "chain_keys": {"demo-chain-v1": entry()},
        "active_scope_key_id": "demo-scope-v1", "scope_keys": {"demo-scope-v1": entry()},
        "retention_days": retention_days,
    }
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(data, stream)


async def main():
    root = create_disposable_root()
    path = root.path / "ai-audit-demo.sqlite"
    private_path = root.path / "ai-audit-private.json"
    try:
        write_synthetic_private_configuration(private_path)
        scenario = synthetic_financial_scenario()
        runtime = IsolatedAIRuntime.from_private_configuration(
            guard=scenario.guard(), configuration_path=private_path, audit_path=path,
            providers=(scenario.provider,), create=True,
        )
        response = await runtime.execute(
            scenario.request, principal=scenario.principal, provider_id=scenario.provider.identity.provider_id,
            model_id="synthetic-model", cost_bound=scenario.cost_bound,
        )
        assert response.structured_output["certified_amount"] == "1250.00"
        print("REQUEST -> GUARD -> DURABLE AUDIT -> FAKE PROVIDER -> VALIDATION -> FINAL AUDIT -> RESULT: PASS")
        reopened = IsolatedAIRuntime.from_private_configuration(
            guard=scenario.guard(), configuration_path=private_path, audit_path=path, providers=(scenario.provider,),
        )
        inspection = reopened.sink.inspect()
        assert inspection.unresolved_request_ids == () and scenario.provider.generate_calls == 1
        print("READ-ONLY AUDIT:", json.dumps([
            {"sequence": row.sequence, "key_id": row.key_id, "stage": row.metadata["stage"],
             "outcome": row.metadata["outcome"], "source_ids": row.metadata["technical_reference_ids"]}
            for row in inspection.records
        ]))
        calls_before = scenario.provider.generate_calls
        with patch.object(runtime.sink, "_commit", side_effect=OSError("synthetic write failure")):
            try:
                await runtime.execute(
                    replace(scenario.request, request_id="synthetic-failed-request"), principal=scenario.principal,
                    provider_id=scenario.provider.identity.provider_id, model_id="synthetic-model",
                    cost_bound=scenario.cost_bound,
                )
            except RequiredAuditError:
                assert scenario.provider.generate_calls == calls_before
                print("FAILURE CASE: audit write refused; fake dispatches=0; tools=0; no fallback")
            else:
                raise AssertionError("Audit failure was not enforced")
        assert len(runtime.sink.inspect().records) == 2
    finally:
        # Only the exact synthetic file created above; no recursive cleanup.
        root.verify()
        path.unlink(missing_ok=True)
        private_path.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
