"""Explicit fake-only R4-C/F orchestration; absent from application wiring."""

import asyncio
from uuid import uuid4

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.contracts import (
    AIRequest, AIResponse, CostUsage, FinishReason,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_audit_telemetry import AIAuditSink
from backend.application.ports.ai_provider import AIProvider
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.ai_runtime.validation import CanonicalOutputValidator
from backend.application.services.ai_execution_guard import AIExecutionGuard
from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider


class IsolatedAIRuntime:
    """One simulated dispatch; no tools, retries, fallback, real providers or replay."""

    def __init__(self, *, guard: AIExecutionGuard, audit_sink: AIAuditSink,
                 event_factory: AIAuditEventFactory) -> None:
        self.guard = guard
        self.sink = audit_sink
        self.factory = event_factory

    async def execute(self, request: AIRequest, *, principal: UserResponseDTO,
                      provider: AIProvider, model_id: str, cost_bound: CostUsage) -> AIResponse:
        # A real adapter cannot enter even if misconfigured as a synthetic model.
        if not isinstance(provider, DeterministicFakeAIProvider):
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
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
        self.guard.confirm(self.sink, intent)
        # Everything after confirmed intent must either record a result or leave
        # a recoverable unresolved intention. Nothing may bypass this block.
        try:
            seconds = self.guard.remaining_seconds(request)
            if task is not None and task.cancelling():
                raise asyncio.CancelledError
            async with asyncio.timeout(seconds):
                result = await provider.generate(request, model_id=model_id)
            self.guard.remaining_seconds(request)
            response = CanonicalOutputValidator().validate(
                request, result, expected_provider_id=provider.identity.provider_id,
                expected_model_id=model_id,
            )
            if response.fallback.used or response.retry.total_attempts != 1:
                raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
            if not response.cost.is_known or not response.token_usage.is_known:
                raise AIContractError(AIErrorCode.INVALID_REQUEST)
            if response.finish_reason is not FinishReason.COMPLETED or response.tool_calls:
                code = AIErrorCode.CANCELLED if response.finish_reason is FinishReason.CANCELLED else AIErrorCode.OUTPUT_SCHEMA_INVALID
                raise AIContractError(code)
            if response.completed_at < started or response.completed_at >= request.deadline_at:
                raise AIContractError(AIErrorCode.TIMEOUT)
        except asyncio.CancelledError:
            self._record_error(request, AIErrorCode.CANCELLED, intent, started)
            raise
        except Exception as error:
            code = (error.code if isinstance(error, AIContractError) else
                    AIErrorCode.TIMEOUT if isinstance(error, TimeoutError) else AIErrorCode.INTERNAL_FAILURE)
            self._record_error(request, code, intent, started)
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
