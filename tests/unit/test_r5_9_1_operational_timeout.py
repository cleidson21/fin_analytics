"""R5.9.1 timeout authority and one absolute local execution deadline."""
from __future__ import annotations

import asyncio
import secrets
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from backend.api.routers import ai_assistant
from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services import local_ai_operational_runtime as local_runtime
from backend.domain.enums.user_role import UserRole
from backend.integrations.ai import operational_audit
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink


def _owner() -> UserResponseDTO:
    return UserResponseDTO(
        id=uuid4(), name="Synthetic owner", email="r591@example.test",
        role=UserRole.ADMIN, is_active=True, is_verified=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc), last_login_at=None,
    )


def _advisor() -> dict:
    return {
        "month": "2026-12", "as_of_date": "2026-12-20", "state": "AVAILABLE",
        "authorized_domains": ["BANKING"], "available_facts": [],
        "attention_points": [], "next_steps": [], "limitations": [],
        "source_reference_ids": [], "r4b_context": None,
    }


def _audit(tmp_path):
    sink = SQLiteDemoAuditSink(
        tmp_path / "r591.sqlite", keys={"r591": secrets.token_bytes(32)},
        active_key_id="r591", create=True,
    )
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r591-scope")
    return sink, factory


@pytest.mark.asyncio
async def test_router_composition_inherits_operational_profile_and_provider_timeout(tmp_path, monkeypatch):
    sink, factory = _audit(tmp_path)
    monkeypatch.setattr(
        operational_audit, "open_operational_audit_sink",
        lambda **_kwargs: (sink, SimpleNamespace(event_factory=lambda: factory), None),
    )
    monkeypatch.setattr(ai_assistant, "settings", SimpleNamespace(
        AI_OPERATIONAL_AUDIT_DIR="synthetic-store",
        AI_OPERATIONAL_AUDIT_CONFIG_FILE="synthetic-config",
        OLLAMA_LOCAL_ENDPOINT="http://127.0.0.1:11434",
        AI_R4_GATE_OPEN=True, OLLAMA_EXECUTION_ENABLED=True,
        DATABASE_URL="sqlite:///:memory:",
    ))
    runtime = ai_assistant.get_controlled_local_ai_runtime()
    assert runtime.profile.timeout_seconds == 60
    assert runtime.profile.context_tokens == 8192
    assert runtime.profile.max_output_tokens == 2048
    assert runtime.profile.max_concurrency == 1
    assert runtime.profile.cloud_disabled is True
    assert runtime._provider._timeout == 60
    assert runtime._provider._client.timeout.read == 60
    assert runtime.durable_audit_ready is True
    await runtime._provider.aclose()

    # Explicit shorter synthetic profiles retain their own authorized bound.
    synthetic = operational_audit.compose_operational_local_ai_runtime(
        audit_dir="synthetic-store", config_file="synthetic-config",
        endpoint="http://127.0.0.1:11434", r4_gate_open=True,
        ollama_execution_enabled=True, timeout_seconds=7,
    )
    assert synthetic.profile.timeout_seconds == 7
    assert synthetic._provider._timeout == 7
    await synthetic._provider.aclose()
    assert sink.verify() == ()


@pytest.mark.asyncio
async def test_compaction_and_concurrency_wait_consume_same_total_deadline(tmp_path):
    sink, factory = _audit(tmp_path)
    base = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    ticks = iter((base, base + timedelta(seconds=59), base + timedelta(seconds=61)))
    runtime = local_runtime.ControlledLocalAIRuntime(
        profile=local_runtime.LocalAIOperationalProfile(
            r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=60,
        ),
        audit_sink=sink, event_factory=factory,
        clock=lambda: next(ticks, base + timedelta(seconds=61)),
    )
    await runtime._semaphore.acquire()
    task = asyncio.create_task(runtime.narrate_advisor_with_fallback(_advisor(), principal=_owner()))
    await asyncio.sleep(0)
    runtime._semaphore.release()
    outcome = await task
    assert outcome["llm_used"] is False
    assert outcome["fallback_reason"] == AIErrorCode.TIMEOUT.value
    assert sink.verify() == ()
    assert sink.inspect().records == ()  # No dispatch or orphan INTENT after budget expires.


@pytest.mark.asyncio
async def test_planning_passes_absolute_deadline_after_preparation(tmp_path, monkeypatch):
    sink, factory = _audit(tmp_path)
    base = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    ticks = iter((base, base + timedelta(seconds=10), base + timedelta(seconds=20),
                  base + timedelta(seconds=30)))
    runtime = local_runtime.ControlledLocalAIRuntime(
        profile=local_runtime.LocalAIOperationalProfile(
            r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=60,
        ),
        provider=object(), audit_sink=sink, event_factory=factory,
        clock=lambda: next(ticks, base + timedelta(seconds=30)),
    )
    context = SimpleNamespace(sources=())
    certification = SimpleNamespace(resolve=lambda _scenario, *, principal: context)
    monkeypatch.setattr(local_runtime, "approved_representation", lambda _context: {})

    async def discovered(_model_id):
        return object(), object()

    monkeypatch.setattr(runtime, "_discover_authorized_service", discovered)
    observed = []

    class FakeExplainer:
        def __init__(self, **_kwargs):
            pass

        async def explain(self, _scenario, **kwargs):
            observed.append(kwargs["deadline_at"])
            raise AIContractError(AIErrorCode.TIMEOUT)

    monkeypatch.setattr(local_runtime, "LocalPlanningProjectionExplainer", FakeExplainer)
    outcome = await runtime.explain_planning_with_fallback(
        object(), principal=_owner(), certification=certification,
    )
    assert observed == [base + timedelta(seconds=60)]
    assert outcome["fallback_reason"] == AIErrorCode.TIMEOUT.value
    assert sink.verify() == ()
