"""Explicit isolated execution; absent from application wiring."""

import asyncio
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable
from types import MappingProxyType
from uuid import uuid4

from backend.application.ai_runtime.audit import (
    AIAuditEvent, AIAuditEventFactory, AuditError, AuditOutcome, AuditStage,
    DegradationState, PseudonymousScopeIdentity,
)
from backend.application.ai_runtime.contracts import (
    AIRequest, AIResponse, AIWarningCode, CostUsage, ExecutionMode,
    FactualValidationStatus, FinishReason, LatencyUsage, PolicyVersion,
    require_identifier,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_audit_telemetry import AIAuditSink, DurableAuditReceipt
from backend.application.ports.ai_provider import AIProvider
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.services.ai_execution_guard import AIExecutionGuard
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.audit_storage import DisposableAuditStorage
from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
from backend.integrations.ai.gemini_provider import GeminiAIProvider
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.sqlite_audit import AuditInspection, SQLiteDemoAuditSink


class IsolatedAIRuntime:
    """One guarded dispatch, local fake or explicit remote lab; no fallback or replay."""

    def __init__(self, *, guard: AIExecutionGuard, audit_sink: AIAuditSink,
                 event_factory: AIAuditEventFactory,
                 providers: tuple[AIProvider, ...] = ()) -> None:
        self.guard = guard
        self.sink = audit_sink
        self.factory = event_factory
        snapshot = {}
        for provider in providers:
            if not isinstance(provider, (DeterministicFakeAIProvider, GeminiAIProvider, OllamaAIProvider)):
                raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
            if isinstance(provider, OllamaAIProvider) and (
                not provider.is_authorized_local_loopback
                or guard.policy.execution_mode is not ExecutionMode.LOCAL_ONLY
            ):
                raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
            if getattr(audit_sink, 'preservation', None) is not None and not isinstance(
                provider, (DeterministicFakeAIProvider, OllamaAIProvider)
            ):
                if type(provider) is not GeminiAIProvider:
                    raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
                provider.require_planning_laboratory()
            if provider.identity.provider_id in snapshot:
                raise AIContractError(AIErrorCode.INVALID_REQUEST)
            snapshot[provider.identity.provider_id] = provider
        self._providers = MappingProxyType(snapshot)

    @classmethod
    def from_private_configuration(cls, *, guard: AIExecutionGuard,
                                   configuration_path: Path, audit_path: Path,
                                   providers: tuple[AIProvider, ...],
                                   create: bool = False,
                                   storage: DisposableAuditStorage | None = None, preservation=None) -> "IsolatedAIRuntime":
        """F1 composition: dedicated private configuration, existing sink and runtime."""
        if not providers:
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        configuration = load_private_audit_configuration(configuration_path)
        sink = SQLiteDemoAuditSink(audit_path, configuration=configuration, create=create, storage=storage,
                                  preservation=preservation)
        return cls(guard=guard, audit_sink=sink, event_factory=configuration.event_factory(),
                   providers=providers)

    def _select_provider(self, provider: AIProvider | None, provider_id: str | None) -> AIProvider:
        if provider_id is not None:
            try:
                require_identifier(provider_id, "provider_id")
            except (TypeError, ValueError):
                raise AIContractError(AIErrorCode.INVALID_REQUEST) from None
            selected = self._providers.get(provider_id)
            if selected is None:
                raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
            if provider is not None and provider is not selected:
                raise AIContractError(AIErrorCode.INVALID_REQUEST)
            provider = selected
        if not isinstance(provider, (DeterministicFakeAIProvider, GeminiAIProvider, OllamaAIProvider)):
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        if isinstance(provider, OllamaAIProvider) and (
            not provider.is_authorized_local_loopback
            or self.guard.policy.execution_mode is not ExecutionMode.LOCAL_ONLY
        ):
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        if getattr(self.sink, 'preservation', None) is not None and not isinstance(
            provider, (DeterministicFakeAIProvider, OllamaAIProvider)
        ):
            if type(provider) is not GeminiAIProvider:
                raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
            provider.require_planning_laboratory()
        if self._providers and self._providers.get(provider.identity.provider_id) is not provider:
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        return provider

    async def execute(self, request: AIRequest, *, principal: UserResponseDTO,
                      model_id: str, cost_bound: CostUsage, provider: AIProvider | None = None,
                      provider_id: str | None = None,
                      factual_validator: Callable[[AIResponse], None] | None = None) -> AIResponse:
        self.guard.authorize(request, principal=principal)
        provider = self._select_provider(provider, provider_id)  # Exact selection, never fallback.
        self.guard.validate(
            request, principal=principal, provider=provider, model_id=model_id,
            cost_bound=cost_bound,
        )
        task = asyncio.current_task()
        if task is not None and task.cancelling():
            raise asyncio.CancelledError
        started = self.guard.clock()
        correlation_id = uuid4().hex
        intent = self.factory.intent(
            request=request, event_id=uuid4().hex, correlation_id=correlation_id,
            started_at=started, provider_id=provider.identity.provider_id, model_id=model_id,
        )
        receipt = self.guard.confirm(self.sink, intent)
        # Everything after confirmed intent must either record a result or leave
        # a recoverable unresolved intention. Nothing may bypass this block.
        try:
            seconds = self.guard.remaining_seconds(request)
            if getattr(self.sink, 'preservation', None) is not None:
                self.sink.verify()
            if task is not None and task.cancelling():
                raise asyncio.CancelledError
            if isinstance(provider, GeminiAIProvider):
                provider.prepare_guarded_dispatch(request, model_id=model_id, sink=self.sink, receipt=receipt)
            async with asyncio.timeout(seconds):
                response = await self.guard.service.generate(request, provider=provider, model_id=model_id)
            self.guard.remaining_seconds(request)
            if response.fallback.used or response.retry.total_attempts != 1:
                raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
            if not response.cost.is_known or not response.token_usage.is_known:
                raise AIContractError(AIErrorCode.INVALID_REQUEST)
            if response.finish_reason is not FinishReason.COMPLETED or response.tool_calls:
                code = AIErrorCode.CANCELLED if response.finish_reason is FinishReason.CANCELLED else AIErrorCode.OUTPUT_SCHEMA_INVALID
                raise AIContractError(code)
            if response.completed_at < started or response.completed_at >= request.deadline_at:
                raise AIContractError(AIErrorCode.TIMEOUT)
            if isinstance(provider, GeminiAIProvider):
                # Mandatory adapter-bound evidence gate, independent of the
                # caller's optional application callback.
                provider.validate_dispatch_response(request, response)
            if factual_validator is not None:
                # Additive application evidence gate: canonical validation and
                # all runtime checks above remain mandatory. Failure is audited
                # inside this block, before any success event or response.
                if factual_validator(response) is not None:
                    raise AIContractError(AIErrorCode.INVALID_REQUEST)
                response = replace(response,
                    validation=replace(response.validation, factual=FactualValidationStatus.VALIDATED),
                    warnings=tuple(w for w in response.warnings
                                   if w is not AIWarningCode.FACTUAL_VALIDATION_NOT_PERFORMED))
                self.guard.remaining_seconds(request)
        except asyncio.CancelledError:
            self._record_error(request, AIErrorCode.CANCELLED, intent, started)
            raise
        except Exception as error:
            code = (error.code if isinstance(error, AIContractError) else
                    AIErrorCode.TIMEOUT if isinstance(error, TimeoutError) else AIErrorCode.INTERNAL_FAILURE)
            self._record_error(request, code, intent, started)
            if isinstance(error, AIContractError):
                raise
            raise AIContractError(code) from None
        event = self.factory.from_response(
            request=request, response=response, event_id=uuid4().hex,
            correlation_id=correlation_id, started_at=started,
        )
        self.guard.confirm(self.sink, event)  # Failure must not return response.
        self.guard.remaining_seconds(request)
        return response

    def _record_error(self, request, code, intent, started):
        event = self.factory.from_error(
            request=request, error=AIContractError(code, metadata=AIErrorMetadata(
                request_id=request.request_id, provider_id=intent.provider_id, model_id=intent.model_id,
            )), event_id=uuid4().hex, correlation_id=intent.correlation_id,
            started_at=started, completed_at=max(started, self.guard.clock()),
        )
        self.guard.confirm(self.sink, event)

    def _owner_scope_identity(self, principal: UserResponseDTO) -> PseudonymousScopeIdentity:
        scope = TrustedServerUserScopeResolver(clock=self.guard.clock).resolve(principal)
        return self.factory.pseudonymize_scope(scope)

    def inspect_owned_audit(self, *, principal: UserResponseDTO) -> AuditInspection:
        """Return verified audit metadata strictly scoped to the authenticated principal."""
        if not isinstance(self.sink, SQLiteDemoAuditSink):
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        owner_scope = self._owner_scope_identity(principal)
        full = self.sink.inspect()
        owned_records = tuple(
            record for record in full.records
            if record.metadata["scope"]["scope_id"] == owner_scope.scope_id
        )
        owned_request_ids = {record.metadata["request_id"] for record in owned_records}
        owned_unresolved = tuple(
            req_id for req_id in full.unresolved_request_ids if req_id in owned_request_ids
        )
        return AuditInspection(owned_records, owned_unresolved)

    def recover_interrupted_execution(
        self,
        request_id: str,
        *,
        principal: UserResponseDTO,
        outcome: AuditOutcome = AuditOutcome.FAILED,
    ) -> DurableAuditReceipt:
        """Explicitly close an unresolved interrupted INTENT without replaying inference.

        Enforces strict owner isolation, chain verification, immutable INTENT preservation,
        and fail-closed durable RESULT confirmation.
        """
        require_identifier(request_id, "request_id")
        if outcome not in (AuditOutcome.FAILED, AuditOutcome.CANCELLED):
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        if not isinstance(self.sink, SQLiteDemoAuditSink):
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        owner_scope = self._owner_scope_identity(principal)
        full = self.sink.inspect()
        if request_id not in full.unresolved_request_ids:
            raise AIContractError(AIErrorCode.INVALID_REQUEST, metadata=AIErrorMetadata(request_id=request_id))
        intent_record = next(
            (
                rec for rec in full.records
                if rec.metadata["request_id"] == request_id
                and rec.metadata["stage"] == AuditStage.INTENT.value
            ),
            None,
        )
        if intent_record is None:
            raise AIContractError(AIErrorCode.INVALID_REQUEST, metadata=AIErrorMetadata(request_id=request_id))
        meta = intent_record.metadata
        if meta["scope"]["scope_id"] != owner_scope.scope_id:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED, metadata=AIErrorMetadata(request_id=request_id))
        started_at = datetime.fromisoformat(str(meta["started_at"]))
        completed_at = max(started_at, self.guard.clock())
        error_code = AIErrorCode.CANCELLED if outcome is AuditOutcome.CANCELLED else AIErrorCode.INTERNAL_FAILURE
        recovery_event = AIAuditEvent(
            event_id=uuid4().hex,
            request_id=request_id,
            correlation_id=str(meta["correlation_id"]),
            scope=PseudonymousScopeIdentity(
                scope_id=str(meta["scope"]["scope_id"]),
                key_id=str(meta["scope"]["key_id"]),
                scheme=str(meta["scope"]["scheme"]),
            ),
            task_kind=str(meta["task_kind"]),
            task_version=str(meta["task_version"]),
            execution_mode=ExecutionMode(str(meta["execution_mode"])),
            policy_versions=tuple(
                PolicyVersion(str(pv["name"]), str(pv["version"]))
                for pv in meta["policy_versions"]
            ),
            output_schema_id=str(meta["output_schema_id"]),
            output_schema_version=str(meta["output_schema_version"]),
            authorized_tool_ids=tuple(str(t) for t in meta["authorized_tool_ids"]),
            tool_executions=(),
            technical_reference_ids=tuple(str(r) for r in meta["technical_reference_ids"]),
            started_at=started_at,
            completed_at=completed_at,
            latency=LatencyUsage(),
            total_attempts=0,
            outcome=outcome,
            degradation=DegradationState.UNKNOWN,
            provider_id=str(meta["provider_id"]),
            model_id=str(meta["model_id"]),
            error=AuditError(code=error_code, transient=True),
            stage=AuditStage.RESULT,
        )
        return self.guard.confirm(self.sink, recovery_event)
