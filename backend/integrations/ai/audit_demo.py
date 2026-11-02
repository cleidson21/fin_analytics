"""Reproducible synthetic demonstration: python -m backend.integrations.ai.audit_demo."""

import asyncio
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.contracts import (
    AICapability, AIContextEntry, AIRequest, AITask, CanonicalOutputSchema,
    CapabilityEvidence, CostBudget, CostUsage, EvidenceOrigin, ModelCapabilities,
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
from backend.database.disposable import create_disposable_root
from backend.domain.enums.user_role import UserRole
from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
from backend.integrations.ai.in_memory_audit_telemetry import InMemoryAIAuditSink
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink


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

    def runtime(self, sink, *, clock=lambda: NOW):
        service = ProviderNeutralAIService(self.providers, self.models, clock=clock)
        guard = AIExecutionGuard(service, policy=self.policy, clock=clock)
        return IsolatedAIRuntime(guard=guard, audit_sink=sink, event_factory=self.factory)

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


async def main():
    root = create_disposable_root()
    path = root.path / "ai-audit-demo.sqlite"
    keys = {"demo-chain-v1": secrets.token_bytes(32)}
    try:
        sink = SQLiteDemoAuditSink(path, keys=keys, active_key_id="demo-chain-v1", create=True)
        scenario = synthetic_scenario()
        await scenario.execute(scenario.runtime(sink))
        reopened = SQLiteDemoAuditSink(path, keys=keys, active_key_id="demo-chain-v1")
        assert reopened.verify() == () and scenario.provider.generate_calls == 1
        print("PASS: INTENT + RESULT committed and verified after reopen; fake dispatches=1")
        denied = synthetic_scenario()
        try:
            await denied.execute(denied.runtime(InMemoryAIAuditSink()))
        except RequiredAuditError:
            assert denied.provider.generate_calls == 0
            print("PASS: audit failure blocks dispatch; fake dispatches=0; tools=0")
        else:
            raise AssertionError("Audit failure was not enforced")
    finally:
        # Only the exact synthetic file created above; no recursive cleanup.
        root.verify()
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
