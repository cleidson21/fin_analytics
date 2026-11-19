"""Development composition of existing Planning/R4; no financial DB or real SDK."""

from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import secrets
from threading import RLock

from backend.application.ai_runtime.contracts import (
    AICapability, CapabilityEvidence, CostUsage, EvidenceOrigin, LifecycleStatus,
    ModelCapabilities, PrivacyClassification, ProviderCapabilities, ProviderIdentity,
    ProviderLocality, TokenUsage,
)
from backend.application.ai_runtime.registry import ModelCapabilityRegistry, ProviderCapabilityRegistry
from backend.application.dtos.planning_dto import PlanningExplanationReferenceDTO, PlanningExplanationResponseDTO
from backend.application.services.ai_execution_guard import AIExecutionGuard, IsolatedExecutionPolicy
from backend.application.services.explain_certified_planning_scenario import (
    BUDGET, POLICY, TASK, ExplainCertifiedPlanningScenario, approved_representation,
)
from backend.application.services.planning_scenario_certification import PlanningScenarioCertification
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.database.disposable import create_disposable_root
from backend.integrations.ai.audit_demo import write_synthetic_private_configuration
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink


class ExplanationReferenceError(Exception):
    def __init__(self, code, status):
        self.code, self.status = code, status


def plain(value):
    from collections.abc import Mapping
    if isinstance(value, Mapping):
        return {k: plain(v) for k, v in value.items()}
    if type(value) is tuple:
        return [plain(v) for v in value]
    return value


@dataclass(frozen=True)
class _Entry:
    receipt: object
    owner: str
    issued_at: datetime
    expires_at: datetime
    digest: str


class PlanningExplanationHTTPDemo:
    """Bounded, process-local reference store; loss/expiry/eviction fail closed.

    References are 256-bit random capabilities AND require authenticated ownership.
    No signing key/JWT reuse, financial persistence, automatic replay or remote
    fallback. The existing issuer retains immutable calculation provenance.
    """

    def __init__(self, *, clock=None, ttl=timedelta(minutes=5), capacity=128):
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.ttl, self.capacity = ttl, capacity
        self.source = PlanningScenarioCertification(clock=self.clock)
        self._entries = OrderedDict()
        self._lock = RLock()
        root = create_disposable_root()
        private = root.path / "planning-demo-audit-private.json"
        write_synthetic_private_configuration(private)
        configuration = load_private_audit_configuration(private)
        self.sink = SQLiteDemoAuditSink(root.path / "planning-demo-audit.sqlite", configuration=configuration, create=True)
        self.factory = configuration.event_factory()

    def project(self, *, engine, principal, initial_wealth, assumptions):
        from uuid import uuid4
        result, receipt = self.source.project_manual_demo(engine=engine, principal=principal,
            scenario_id=uuid4().hex, initial_wealth=initial_wealth, assumptions=assumptions)
        context = self.source.resolve(receipt, principal=principal)
        digest = self._digest(context)
        now = self.clock()
        reference = secrets.token_urlsafe(32)
        with self._lock:
            for token, entry in list(self._entries.items()):
                if entry.expires_at <= now:
                    del self._entries[token]
            while len(self._entries) >= self.capacity:
                self._entries.popitem(last=False)
            self._entries[sha256(reference.encode()).digest()] = _Entry(
                receipt, str(principal.id), now, now + self.ttl, digest)
        return result, PlanningExplanationReferenceDTO(reference=reference, issued_at=now, expires_at=now + self.ttl)

    @staticmethod
    def _digest(context):
        data = {"snapshot": plain(context.snapshot), "sources": [
            {"id": s.reference_id, "type": s.source_type, "owner": s.owner,
             "version": s.version, "as_of": s.as_of_timestamp.isoformat()} for s in context.sources]}
        return sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

    def resolve(self, reference, principal):
        with self._lock:
            key = sha256(reference.encode()).digest()
            entry = self._entries.get(key)
            if entry is None:
                raise ExplanationReferenceError("REFERENCE_NOT_FOUND", 404)
            if entry.owner != str(principal.id):
                raise ExplanationReferenceError("REFERENCE_OWNER_MISMATCH", 403)
            if self.clock() >= entry.expires_at:
                del self._entries[key]
                raise ExplanationReferenceError("REFERENCE_EXPIRED", 410)
            context = self.source.resolve(entry.receipt, principal=principal)
            if not secrets.compare_digest(entry.digest, self._digest(context)):
                raise ExplanationReferenceError("REFERENCE_INVALID", 409)
            return entry.receipt, context

    def _provider(self, context, model):
        return DeterministicFakeAIProvider(identity=model[0], models=(model[1],),
            output=approved_representation(context), source_reference_ids=tuple(s.reference_id for s in context.sources),
            token_usage=TokenUsage(10, 10, 20), cost=CostUsage(Decimal("0"), "BRL", False), clock=self.clock)

    async def explain(self, reference, principal):
        receipt, context = self.resolve(reference, principal)
        identity = ProviderIdentity("planning.fake", "Planning demonstration fake", ProviderLocality.LOCAL)
        evidence = CapabilityEvidence(EvidenceOrigin.SYNTHETIC_TEST, self.clock(), "fake-only-development-demo")
        caps = frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT})
        model = ModelCapabilities(identity.provider_id, "planning-explanation-fake-v1", "1", None,
            ProviderLocality.LOCAL, caps, 8192, 2048, LifecycleStatus.AVAILABLE, evidence)
        provider = self._provider(context, (identity, model))
        registry = ProviderCapabilityRegistry((ProviderCapabilities(identity, caps,
            frozenset({PrivacyClassification.FINANCIAL}), LifecycleStatus.AVAILABLE, evidence),))
        service = ProviderNeutralAIService(registry, ModelCapabilityRegistry((model,)), clock=self.clock)
        guard = AIExecutionGuard(service, clock=self.clock, policy=IsolatedExecutionPolicy(
            frozenset({TASK}), POLICY, BUDGET, Decimal("0"), "BRL", timedelta(seconds=30),
            allowed_privacy=frozenset({PrivacyClassification.FINANCIAL})))
        runtime = IsolatedAIRuntime(guard=guard, audit_sink=self.sink, event_factory=self.factory, providers=(provider,))
        use_case = ExplainCertifiedPlanningScenario(source=self.source, runtime=runtime, provider=provider, model_id=model.model_id)
        try:
            result = await use_case.explain(receipt, principal=principal)
            return PlanningExplanationResponseDTO(status=result.status, demonstration=True,
                provider_id=result.provider_id, model_id=result.model_id, content=plain(result.content),
                presentation=plain(result.presentation),
                validation={"structure": result.validation.structure.value, "factual": result.validation.factual.value})
        finally:
            await provider.aclose()
