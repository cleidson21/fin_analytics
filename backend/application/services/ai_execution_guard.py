"""Internal fail-closed pre-dispatch policy over existing R4 contracts."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
import re
from typing import Callable

from backend.application.ai_runtime.audit import AIAuditEvent
from backend.application.ai_runtime.contracts import (
    AICapability, AIRequest, CostBudget, CostUsage, EvidenceOrigin, ExecutionMode,
    PolicyVersion, PrivacyClassification, ProviderLocality, TokenBudget, normalize_utc,
    require_identifier, require_non_negative_decimal,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_audit_telemetry import (
    AIAuditSink, AuditGuarantee, DurableAuditReceipt,
)
from backend.application.ports.ai_provider import AIProvider
from backend.application.services.ai_audit_telemetry import (
    RequiredAuditError, AuditEmissionErrorCode,
)
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService


@dataclass(frozen=True)
class IsolatedExecutionPolicy:
    allowed_task_kinds: frozenset[str]
    policy_versions: tuple[PolicyVersion, ...]
    token_ceiling: TokenBudget
    maximum_cost: Decimal
    currency: str
    maximum_duration: timedelta
    allowed_privacy: frozenset[PrivacyClassification] = frozenset({
        PrivacyClassification.PUBLIC, PrivacyClassification.INTERNAL,
    })
    execution_mode: ExecutionMode = ExecutionMode.LOCAL_ONLY
    allowed_model_ids: frozenset[str] = frozenset()
    allow_local_provider_discovery: bool = False
    authorized_local_provider_ids: frozenset[str] = frozenset({"ollama.local"})
    remote_request_validator: Callable[[AIRequest], None] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        require_non_negative_decimal(self.maximum_cost, "maximum_cost")
        CostBudget(self.maximum_cost, self.currency)
        if (type(self.allowed_task_kinds) is not frozenset or not self.allowed_task_kinds
                or type(self.policy_versions) is not tuple or not self.policy_versions
                or not isinstance(self.token_ceiling, TokenBudget)
                or type(self.maximum_duration) is not timedelta
                or self.maximum_duration <= timedelta(0)
                or type(self.allowed_privacy) is not frozenset
                or not self.allowed_privacy.issubset({PrivacyClassification.PUBLIC, PrivacyClassification.INTERNAL,
                                                      PrivacyClassification.FINANCIAL})
                or any(not isinstance(item, PolicyVersion) for item in self.policy_versions)
                or type(self.allow_local_provider_discovery) is not bool
                or type(self.authorized_local_provider_ids) is not frozenset):
            raise ValueError("Invalid isolated execution policy.")
        for task_kind in self.allowed_task_kinds:
            require_identifier(task_kind, "allowed_task_kind")
        for local_provider_id in self.authorized_local_provider_ids:
            require_identifier(local_provider_id, "authorized_local_provider_id")
        if self.execution_mode not in (ExecutionMode.LOCAL_ONLY, ExecutionMode.REMOTE_ONLY):
            raise ValueError("Hybrid laboratory execution is disabled.")
        if self.allow_local_provider_discovery and (
            self.execution_mode is not ExecutionMode.LOCAL_ONLY
            or not self.authorized_local_provider_ids
        ):
            raise ValueError("Local provider discovery is strictly restricted to authorized LOCAL_ONLY policies.")
        if self.execution_mode is ExecutionMode.REMOTE_ONLY and (
            type(self.allowed_model_ids) is not frozenset or not self.allowed_model_ids
            or not callable(self.remote_request_validator)
            or self.maximum_cost != Decimal("0") or self.currency != "USD"
            or self.allowed_privacy != frozenset({PrivacyClassification.INTERNAL})
        ):
            raise ValueError("Remote laboratory requires explicit synthetic validation and zero-cost policy.")


class AIExecutionGuard:
    """No provider/tool I/O; the caller must supply trusted server policy/evidence.

    Tool permissions are the empty set for this isolated increment. R4-B tool
    execution is deliberately not wired. No operational or remote permission is
    inferred from a registry entry or an audit guarantee attribute.
    """

    def __init__(self, service: ProviderNeutralAIService, *, policy: IsolatedExecutionPolicy,
                 clock: Callable[[], datetime]) -> None:
        self.service = service
        self.policy = policy
        self.clock = clock

    def remaining_seconds(self, request: AIRequest) -> float:
        now = normalize_utc(self.clock(), "clock")
        remaining = request.deadline_at - now
        if remaining <= timedelta(0):
            raise AIContractError(AIErrorCode.TIMEOUT)
        return remaining.total_seconds()  # Scheduling only, never financial arithmetic.

    def authorize(self, request: AIRequest, *, principal: UserResponseDTO) -> None:
        """Require trusted identity and purpose before looking up a provider."""
        if type(request) is not AIRequest:
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        TrustedServerUserScopeResolver().require_matches(
            request.user_scope, principal, request_id=request.request_id,
        )
        if (request.task.kind not in self.policy.allowed_task_kinds
                or request.policy_versions != self.policy.policy_versions
                or request.user_scope.resolved_at > self.clock()):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)

    def validate(self, request: AIRequest, *, principal: UserResponseDTO, provider: AIProvider, model_id: str,
                 cost_bound: CostUsage) -> None:
        self.authorize(request, principal=principal)
        if request.execution_mode is not self.policy.execution_mode:
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        remote_lab = self.policy.execution_mode is ExecutionMode.REMOTE_ONLY
        if remote_lab:
            if provider.identity.provider_id != "gemini" or model_id not in self.policy.allowed_model_ids:
                raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
            self.policy.remote_request_validator(request)
        if request.privacy_classification not in self.policy.allowed_privacy:
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        # Reuse R4-A registry/capability/lifecycle/privacy/locality validation.
        provider_capabilities, model = self.service.validate_request(
            request, provider=provider, model_id=model_id,
        )
        uses_discovery = (
            model.evidence.origin is EvidenceOrigin.PROVIDER_DISCOVERY
            or provider_capabilities.evidence.origin is EvidenceOrigin.PROVIDER_DISCOVERY
        )
        if remote_lab:
            origins = {EvidenceOrigin.SYNTHETIC_TEST, EvidenceOrigin.PROVIDER_DISCOVERY}
        elif self.policy.allow_local_provider_discovery and uses_discovery:
            if (provider.identity.locality is not ProviderLocality.LOCAL
                    or model.locality is not ProviderLocality.LOCAL
                    or provider.identity.provider_id not in self.policy.authorized_local_provider_ids
                    or getattr(provider, "is_authorized_local_loopback", False) is not True):
                raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
            if (not self.policy.allowed_model_ids
                    or model_id not in self.policy.allowed_model_ids
                    or not isinstance(model.model_digest, str)
                    or not re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", model.model_digest)):
                raise AIContractError(AIErrorCode.CAPABILITY_UNSUPPORTED)
            origins = {EvidenceOrigin.SYNTHETIC_TEST, EvidenceOrigin.PROVIDER_DISCOVERY}
        else:
            origins = {EvidenceOrigin.SYNTHETIC_TEST}
        if (model.evidence.origin not in origins
                or provider_capabilities.evidence.origin not in origins
                or AICapability.STRUCTURED_OUTPUT not in request.required_capabilities):
            raise AIContractError(AIErrorCode.CAPABILITY_UNSUPPORTED)
        if request.tool_budget.allowed_tool_ids or request.tool_budget.max_calls:
            raise AIContractError(AIErrorCode.TOOL_DENIED)
        budget = request.token_budget
        ceiling = self.policy.token_ceiling
        if (min(budget.max_input_tokens, budget.max_output_tokens) <= 0
                or budget.max_input_tokens > ceiling.max_input_tokens
                or budget.max_output_tokens > ceiling.max_output_tokens
                or budget.max_total_tokens > ceiling.max_total_tokens
                or budget.max_input_tokens + budget.max_output_tokens > budget.max_total_tokens
                or model.context_window_tokens is None or model.max_output_tokens is None
                or budget.max_total_tokens > model.context_window_tokens
                or budget.max_output_tokens > model.max_output_tokens):
            raise AIContractError(AIErrorCode.TOKEN_BUDGET_EXCEEDED)
        if request.deadline_at - self.clock() > self.policy.maximum_duration:
            raise AIContractError(AIErrorCode.TIMEOUT)
        self.remaining_seconds(request)
        if (not cost_bound.is_known or cost_bound.estimated is not False
                or cost_bound.currency != request.cost_budget.currency
                or request.cost_budget.currency != self.policy.currency
                or cost_bound.amount > request.cost_budget.maximum
                or request.cost_budget.maximum > self.policy.maximum_cost):
            raise AIContractError(AIErrorCode.COST_BUDGET_EXCEEDED)

    @staticmethod
    def confirm(sink: AIAuditSink, event: AIAuditEvent) -> DurableAuditReceipt:
        try:
            if not isinstance(sink, AIAuditSink) or sink.guarantee is not AuditGuarantee.DURABLE:
                raise ValueError
            receipt = sink.record_confirmed(event)
            if (type(receipt) is not DurableAuditReceipt
                    or receipt.event_id != event.event_id
                    or receipt.request_id != event.request_id or receipt.stage is not event.stage
                    or type(receipt.sequence) is not int or receipt.sequence < 1
                    or len(receipt.chain_mac) != 64
                    or any(c not in "0123456789abcdef" for c in receipt.chain_mac)):
                raise ValueError
            return receipt
        except Exception:
            raise RequiredAuditError(AuditEmissionErrorCode.REQUIRED_AUDIT_EMISSION_FAILED) from None
