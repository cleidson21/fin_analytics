"""Single offline preflight of the explicit LIVE-lab profile over a mock wire."""
from dataclasses import replace

import httpx
import pytest

from backend.application.ai_runtime.contracts import ExecutionMode
from backend.application.ai_runtime.errors import AIContractError
from backend.application.services.ai_execution_guard import AIExecutionGuard
from backend.application.services.explain_certified_planning_scenario import ExplainCertifiedPlanningScenario
from backend.integrations.ai.gemini_provider import (
    GeminiAIProvider, GeminiFreeTierLabPermit, GeminiPlanningLiveTransport,
)
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from test_planning_gemini_preservation import (
    boundary as boundary, p4 as p4, parts as parts, planning as planning, gemini as gemini, MODEL,
)


@pytest.mark.asyncio
async def test_live_planning_local_preflight(gemini, monkeypatch):
    async def offline_base(transport, request):
        return await gemini.transport.handle_async_request(request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, 'handle_async_request', offline_base)
    transport = GeminiPlanningLiveTransport()
    permit = GeminiFreeTierLabPermit.for_planning_live_laboratory(context=gemini.context,
        consent=gemini.consent, principal=gemini.principal, transport=transport, journal=gemini.journal,
        effective_key='synthetic-not-a-credential',
        owner_confirmation_reference='R4-G/PLANNING-A/LIVE/OFFLINE-PREFLIGHT',
        owner_confirmed_key_match=True, owner_confirmed_free_tier=True, owner_confirmed_model_eligible=True)
    provider = GeminiAIProvider.for_planning_live_laboratory(api_key='synthetic-not-a-credential',
                                                           transport=transport, permit=permit)
    try:
        gemini.server.calls.clear()
        await provider.discover_models()
        guard = AIExecutionGuard(gemini.runtime.guard.service,
            policy=replace(gemini.runtime.guard.policy, remote_request_validator=provider.validate_dispatch_request),
            clock=gemini.runtime.guard.clock)
        runtime = IsolatedAIRuntime(guard=guard, audit_sink=gemini.runtime.sink,
                                   event_factory=gemini.runtime.factory, providers=(provider,))
        service = ExplainCertifiedPlanningScenario(source=gemini.source, runtime=runtime, provider=provider, model_id=MODEL)
        result = await service.explain(gemini.receipt, principal=gemini.principal,
            execution_mode=ExecutionMode.REMOTE_ONLY, remote_consent=gemini.consent)
        assert result.status == 'APPROVED' and result.validation.factual.value == 'VALIDATED'
        assert transport.catalog_gets == 1 and transport.generation_posts == 1
        assert transport.input_wire_bytes + 256 <= 8192
        assert [r.metadata['stage'] for r in runtime.sink.inspect().records] == ['INTENT', 'RESULT']
        assert gemini.journal.consumed()
        post = next(r for r in gemini.server.calls if r.method == 'POST')
        with pytest.raises(AIContractError):
            await transport.handle_async_request(post)
        get = httpx.Request('GET', 'https://generativelanguage.googleapis.com/v1beta/models')
        await transport.handle_async_request(get)
        with pytest.raises(AIContractError):
            await transport.handle_async_request(get)
        with pytest.raises(AIContractError):
            await transport.handle_async_request(httpx.Request('GET', 'https://untrusted.example/v1beta/models'))
        assert transport.generation_posts == 1 and transport.catalog_gets == 2
        print('OFFLINE_LIVE_PROFILE_PREFLIGHT_APPROVED wire_bytes=' + str(transport.input_wire_bytes))
    finally:
        await provider.aclose()
