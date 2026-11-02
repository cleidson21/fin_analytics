"""Disposable-only R4-C/F proofs; no operational database or model inference."""

import asyncio
import json
import socket
import sqlite3
import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest

from backend.application.ai_runtime.audit import AuditStage
from backend.application.ai_runtime.contracts import (
    AIContextEntry, CostBudget, CostUsage, ExecutionMode,
    PrivacyClassification, ProviderLocality, TokenBudget, ToolBudget,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.ai_runtime.registry import ModelCapabilityRegistry, ProviderCapabilityRegistry
from backend.application.ports.ai_audit_telemetry import AIAuditSink, AuditGuarantee
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.read_only_ai_tools import ReadOnlyToolExecutor
from backend.integrations.ai.audit_demo import NOW, synthetic_scenario
from backend.integrations.ai.fake_provider import FakeProviderMode
from backend.integrations.ai.in_memory_audit_telemetry import InMemoryAIAuditSink
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink


KEYS = {"test-v1": b"chain-key-independent-synthetic-01"}


@pytest.fixture(autouse=True)
def no_network_or_tools(monkeypatch):
    tools = Mock(side_effect=AssertionError("Tools must never execute in this prototype"))
    monkeypatch.setattr(ReadOnlyToolExecutor, "execute", tools)
    monkeypatch.setattr(socket, "create_connection", Mock(side_effect=AssertionError("No network")))
    yield tools
    tools.assert_not_called()


@pytest.fixture
def scenario():
    return synthetic_scenario()


@pytest.fixture
def sink(tmp_path):
    return SQLiteDemoAuditSink(tmp_path / "dedicated-ai.sqlite", keys=KEYS,
                               active_key_id="test-v1", create=True)


def intent(scenario, *, event_id="intent-1"):
    return scenario.factory.intent(request=scenario.request, event_id=event_id,
                                    correlation_id="correlation-1", started_at=NOW,
                                    provider_id=scenario.provider.identity.provider_id,
                                    model_id="synthetic-model")


def records(sink):
    connection = sqlite3.connect(sink._path)
    try:
        return [json.loads(row[0]) for row in connection.execute("SELECT payload FROM events ORDER BY seq")]
    finally:
        connection.close()


def mutate(sink, sql):
    connection = sqlite3.connect(sink._path)
    try:
        connection.execute(sql)
        connection.commit()
    finally:
        connection.close()


def run(scenario, sink, **kwargs):
    return asyncio.run(scenario.execute(scenario.runtime(sink), **kwargs))


def assert_blocked(scenario, sink, **kwargs):
    with pytest.raises((AIContractError, RequiredAuditError)):
        run(scenario, sink, **kwargs)
    assert scenario.provider.generate_calls == 0


def test_authorized_flow_is_confirmed_before_dispatch_and_reopens(scenario, sink, monkeypatch):
    generate = scenario.provider.generate

    async def checked(request, *, model_id):
        assert sink.verify() == (request.request_id,)
        assert [r["stage"] for r in records(sink)] == ["INTENT"]
        return await generate(request, model_id=model_id)

    monkeypatch.setattr(scenario.provider, "generate", checked)
    response = run(scenario, sink)
    assert response.structured_output["summary"] == "synthetic-output-marker"
    assert scenario.provider.generate_calls == 1
    reopened = SQLiteDemoAuditSink(sink._path, keys=KEYS, active_key_id="test-v1")
    assert reopened.verify() == ()
    assert [r["stage"] for r in records(sink)] == ["INTENT", "RESULT"]
    assert records(sink)[1]["outcome"] == "SUCCEEDED"
    assert records(sink)[1]["cost"]["amount"] == "0.000000"


@pytest.mark.parametrize("failure", ["inactive", "scope", "task", "policy", "tool", "tool-count", "model",
                                    "privacy", "tokens", "total-tokens", "deadline", "long-deadline",
                                    "cost", "mode", "future-scope"])
def test_policy_failures_have_zero_dispatch_and_zero_tools(failure, scenario, sink):
    request = scenario.request
    kwargs = {}
    if failure == "inactive":
        kwargs["principal"] = replace(scenario.principal, is_active=False)
    elif failure == "scope":
        request = replace(request, user_scope=replace(request.user_scope, subject_id="other-user"))
    elif failure == "future-scope":
        request = replace(request, user_scope=replace(request.user_scope, resolved_at=NOW + timedelta(seconds=1)))
    elif failure == "task":
        request = replace(request, task=replace(request.task, kind="UNAUTHORIZED"))
    elif failure == "policy":
        request = replace(request, policy_versions=(replace(request.policy_versions[0], version="other"),))
    elif failure == "tool":
        request = replace(request, tool_budget=ToolBudget(frozenset({"read_owned_goal"}), 1))
    elif failure == "tool-count":
        request = replace(request, tool_budget=ToolBudget(max_calls=1))
    elif failure == "model":
        kwargs["model_id"] = "unknown-model"
    elif failure == "privacy":
        request = replace(request, privacy_classification=PrivacyClassification.FINANCIAL)
    elif failure == "tokens":
        request = replace(request, token_budget=TokenBudget(1024, 128, 1152))
    elif failure == "total-tokens":
        request = replace(request, token_budget=TokenBudget(256, 128, 256))
    elif failure == "deadline":
        request = replace(request, deadline_at=NOW)
    elif failure == "long-deadline":
        request = replace(request, deadline_at=NOW + timedelta(minutes=1))
    elif failure == "cost":
        request = replace(request, cost_budget=CostBudget(Decimal("1"), "BRL"))
    elif failure == "mode":
        request = replace(request, execution_mode=ExecutionMode.HYBRID)
    assert_blocked(scenario, sink, request=request, **kwargs)
    assert records(sink) == []


@pytest.mark.parametrize("failure", ["capability", "disabled", "context", "output", "unknown-context", "privacy", "remote"])
def test_registry_failures_and_local_only_remote_fallback_are_blocked(failure, scenario, sink):
    model = next(iter(scenario.models))
    provider = next(iter(scenario.providers))
    if failure == "capability":
        model = replace(model, capabilities=frozenset())
    elif failure == "disabled":
        from backend.application.ai_runtime.contracts import LifecycleStatus
        model = replace(model, lifecycle=LifecycleStatus.DISABLED)
    elif failure == "context":
        model = replace(model, context_window_tokens=128)
    elif failure == "output":
        model = replace(model, max_output_tokens=64)
    elif failure == "unknown-context":
        model = replace(model, context_window_tokens=None)
    elif failure == "privacy":
        provider = replace(provider, permitted_privacy=frozenset())
    elif failure == "remote":
        remote = replace(provider.identity, locality=ProviderLocality.REMOTE)
        scenario.provider._identity = remote
        provider = replace(provider, identity=remote)
        model = replace(model, locality=ProviderLocality.REMOTE)
    scenario.models = ModelCapabilityRegistry((model,))
    scenario.providers = ProviderCapabilityRegistry((provider,))
    assert_blocked(scenario, sink)


@pytest.mark.parametrize("failure", ["absent", "volatile", "label-only", "write", "commit", "confirm", "lost-receipt", "bad-receipt"])
def test_audit_failures_before_dispatch_block_provider_and_tools(failure, scenario, sink, monkeypatch):
    if failure == "absent":
        sink = None
    elif failure == "volatile":
        sink = InMemoryAIAuditSink()
    elif failure == "label-only":
        class Liar(AIAuditSink):
            guarantee = AuditGuarantee.DURABLE
            def emit(self, event):
                pass
        sink = Liar()
    elif failure == "write":
        monkeypatch.setattr(sink, "_connect", Mock(side_effect=OSError("sensitive-disk-error")))
    elif failure == "commit":
        monkeypatch.setattr(sink, "_commit", Mock(side_effect=OSError("sensitive-error")))
    elif failure == "confirm":
        monkeypatch.setattr(sink, "_confirm", Mock(side_effect=OSError("sensitive-error")))
    elif failure == "lost-receipt":
        original = sink.record_confirmed
        def lost(event):
            original(event)
            raise OSError("sensitive-error")
        monkeypatch.setattr(sink, "record_confirmed", lost)
    elif failure == "bad-receipt":
        monkeypatch.setattr(sink, "record_confirmed", lambda event: None)
    assert_blocked(scenario, sink)
    if failure in {"confirm", "lost-receipt"}:
        assert sink.verify() == (scenario.request.request_id,)
    elif failure == "commit":
        assert records(sink) == []
        assert sink.verify() == ()


@pytest.mark.parametrize("keys", [None, {}, {"test-v1": b"short"}, {"other": b"x" * 32}])
def test_missing_or_incompatible_key_blocks_before_any_execution(keys, scenario, tmp_path):
    with pytest.raises(RequiredAuditError):
        sink = SQLiteDemoAuditSink(tmp_path / "bad-key.sqlite", keys=keys, active_key_id="test-v1", create=True)
        run(scenario, sink)
    assert scenario.provider.generate_calls == 0


def test_wrong_key_after_restart_is_rejected_and_never_dispatches(scenario, sink):
    sink.emit(intent(scenario))
    with pytest.raises(RequiredAuditError):
        reopened = SQLiteDemoAuditSink(sink._path, keys={"test-v1": b"wrong" * 8}, active_key_id="test-v1")
        run(scenario, reopened)
    assert scenario.provider.generate_calls == 0


@pytest.mark.parametrize("sql", [
    "UPDATE events SET payload=replace(payload,'UNKNOWN','SUCCEEDED') WHERE seq=1",
    "UPDATE events SET previous='invalid' WHERE seq=1",
    "UPDATE events SET seq=3 WHERE seq=1",
    "UPDATE events SET key_id='missing' WHERE seq=1",
    "DELETE FROM events WHERE seq=1",
    "UPDATE header SET head_seq=0",
    "UPDATE header SET seal='invalid'",
])
def test_tampering_chain_and_tail_corruption_fail_closed(sql, scenario, sink):
    sink.emit(intent(scenario))
    mutate(sink, sql)
    with pytest.raises(RequiredAuditError):
        sink.verify()
    assert_blocked(scenario, sink)
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(sink._path, keys=KEYS, active_key_id="test-v1")


def test_duplicate_identifiers_are_rejected_atomically(scenario, sink):
    event = intent(scenario)
    sink.emit(event)
    for duplicate in (event, replace(event, event_id="different-event"),
                      replace(event, request_id="other-request")):
        with pytest.raises(RequiredAuditError):
            sink.emit(duplicate)
    assert len(records(sink)) == 1
    assert_blocked(scenario, sink)


@pytest.mark.parametrize("commit_then_fail", [False, True])
def test_final_audit_failure_never_returns_complete_success(commit_then_fail, scenario, sink, monkeypatch):
    original = sink.record_confirmed
    def fail_final(event):
        if event.stage is AuditStage.RESULT:
            if commit_then_fail:
                original(event)
            raise OSError("raw-provider-secret")
        return original(event)
    monkeypatch.setattr(sink, "record_confirmed", fail_final)
    with pytest.raises(RequiredAuditError) as error:
        run(scenario, sink)
    assert "raw-provider-secret" not in str(error.value)
    assert scenario.provider.generate_calls == 1
    assert sink.verify() == (() if commit_then_fail else (scenario.request.request_id,))


@pytest.mark.parametrize("mode", [FakeProviderMode.INVALID_SCHEMA, FakeProviderMode.TIMEOUT,
                                 FakeProviderMode.CANCELLED, FakeProviderMode.UNAVAILABLE])
def test_execution_failures_have_safe_final_records(mode, scenario, sink):
    scenario.provider._mode = mode
    with pytest.raises(AIContractError):
        run(scenario, sink)
    assert scenario.provider.generate_calls == 1
    assert sink.verify() == ()
    assert records(sink)[1]["outcome"] == ("CANCELLED" if mode is FakeProviderMode.CANCELLED else "FAILED")


def test_restart_with_intent_is_unresolved_and_never_replayed(scenario, sink):
    sink.emit(intent(scenario))
    reopened = SQLiteDemoAuditSink(sink._path, keys=KEYS, active_key_id="test-v1")
    assert reopened.verify() == (scenario.request.request_id,)
    assert_blocked(scenario, reopened)


def test_hard_process_exit_preserves_intent_for_recovery(scenario, sink):
    script = """
import os, sys
from pathlib import Path
from backend.integrations.ai.audit_demo import synthetic_scenario, NOW
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
s = synthetic_scenario()
sink = SQLiteDemoAuditSink(Path(sys.argv[1]), keys={'test-v1': b'chain-key-independent-synthetic-01'}, active_key_id='test-v1')
sink.emit(s.factory.intent(request=s.request,event_id='child-intent',correlation_id='child-correlation',started_at=NOW,provider_id=s.provider.identity.provider_id,model_id='synthetic-model'))
os._exit(23)
"""
    result = subprocess.run([sys.executable, "-c", script, str(sink._path)], capture_output=True, timeout=20)
    assert result.returncode == 23, result.stderr.decode(errors="replace")
    assert sink.verify() == (scenario.request.request_id,)
    assert scenario.provider.generate_calls == 0


def test_cancellation_during_dispatch_is_audited_and_propagated(scenario, sink, monkeypatch):
    async def exercise():
        entered = asyncio.Event()
        async def blocking(*args, **kwargs):
            scenario.provider.generate_calls += 1
            entered.set()
            await asyncio.Event().wait()
        monkeypatch.setattr(scenario.provider, "generate", blocking)
        task = asyncio.create_task(scenario.execute(scenario.runtime(sink)))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(exercise())
    assert records(sink)[1]["outcome"] == "CANCELLED"
    assert sink.verify() == ()


def test_cancellation_before_dispatch_has_zero_calls(scenario, sink):
    async def exercise():
        asyncio.current_task().cancel()
        try:
            with pytest.raises(asyncio.CancelledError):
                await scenario.execute(scenario.runtime(sink))
        finally:
            asyncio.current_task().uncancel()
            # Consume the pending injection before asyncio.run observes it.
            try:
                await asyncio.sleep(0)
            except asyncio.CancelledError:
                pass
    asyncio.run(exercise())
    assert scenario.provider.generate_calls == 0
    assert records(sink) == []


def test_deadline_expiring_during_intent_confirmation_has_zero_dispatch(scenario, sink, monkeypatch):
    clock_value = NOW
    original = sink.record_confirmed
    def slow_confirm(event):
        nonlocal clock_value
        receipt = original(event)
        clock_value = NOW + timedelta(seconds=11)
        return receipt
    monkeypatch.setattr(sink, "record_confirmed", slow_confirm)
    with pytest.raises(AIContractError) as error:
        asyncio.run(scenario.execute(scenario.runtime(sink, clock=lambda: clock_value)))
    assert error.value.code is AIErrorCode.TIMEOUT
    assert scenario.provider.generate_calls == 0
    assert records(sink)[1]["error"]["code"] == "TIMEOUT"


def test_deadline_cancels_a_slow_fake(scenario, sink, monkeypatch):
    async def slow(*args, **kwargs):
        scenario.provider.generate_calls += 1
        await asyncio.Event().wait()
    monkeypatch.setattr(scenario.provider, "generate", slow)
    request = replace(scenario.request, deadline_at=NOW + timedelta(milliseconds=20))
    with pytest.raises(AIContractError) as error:
        run(scenario, sink, request=request)
    assert error.value.code is AIErrorCode.TIMEOUT
    assert scenario.provider.generate_calls == 1
    assert records(sink)[1]["error"]["code"] == "TIMEOUT"


def test_rotation_requires_historical_keys(scenario, sink):
    sink.emit(intent(scenario))
    ring = {**KEYS, "test-v2": b"another-independent-key" * 2}
    rotated = SQLiteDemoAuditSink(sink._path, keys=ring, active_key_id="test-v2")
    second = replace(intent(scenario), request_id="second-request", event_id="second-intent")
    rotated.emit(second)
    assert rotated.verify() == (scenario.request.request_id, "second-request")
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(sink._path, keys={"test-v2": ring["test-v2"]}, active_key_id="test-v2")


def test_no_sensitive_content_is_persisted(scenario, sink):
    secrets = ["CPF-12345678900", "bank-account-987654", "JWT-secret-canary", "API-key-canary", "RAW-financial-description"]
    scenario.request = replace(scenario.request, context=(AIContextEntry("synthetic_fact", " ".join(secrets), ()),))
    scenario.provider._output = {"summary": " ".join(secrets)}
    run(scenario, sink)
    raw = sink._path.read_bytes()
    for forbidden in [*secrets, "synthetic-input-marker", "synthetic-output-marker",
                      str(scenario.principal.id), scenario.principal.email, "authenticated-user:"]:
        assert forbidden.encode() not in raw
    assert b"scope.hmac-sha256." in raw


def test_store_is_exclusive_and_missing_store_is_not_recreated(scenario, sink):
    before = sink._path.read_bytes()
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(sink._path, keys=KEYS, active_key_id="test-v1", create=True)
    assert sink._path.read_bytes() == before
    sink._path.unlink()
    assert_blocked(scenario, sink)
    assert not sink._path.exists()


def test_operational_path_is_rejected_before_open(scenario, monkeypatch):
    from pathlib import Path
    connect = Mock(side_effect=AssertionError("Must not open operational SQLite"))
    monkeypatch.setattr(sqlite3, "connect", connect)
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(Path.cwd() / "database" / "forbidden-demo.sqlite",
                            keys=KEYS, active_key_id="test-v1", create=True)
    connect.assert_not_called()
    assert scenario.provider.generate_calls == 0


def test_nested_dataclass_extensions_cannot_smuggle_sensitive_payload(scenario, sink):
    from backend.application.ai_runtime.audit import PseudonymousScopeIdentity

    @dataclass(frozen=True)
    class ExtendedScope(PseudonymousScopeIdentity):
        forbidden: str = "sensitive-extension-canary"

    event = intent(scenario)
    unsafe = replace(event, scope=ExtendedScope(event.scope.scope_id, event.scope.key_id))
    with pytest.raises(RequiredAuditError):
        sink.emit(unsafe)
    assert records(sink) == []
    assert b"sensitive-extension-canary" not in sink._path.read_bytes()
    assert scenario.provider.generate_calls == 0


def test_result_without_intent_and_mismatched_result_are_rejected(scenario, sink):
    event = intent(scenario)
    result = replace(event, stage=AuditStage.RESULT)
    with pytest.raises(RequiredAuditError):
        sink.emit(result)
    sink.emit(event)
    with pytest.raises(RequiredAuditError):
        sink.emit(replace(result, event_id="result-1", task_version="mismatched"))
    assert sink.verify() == (scenario.request.request_id,)
    assert len(records(sink)) == 1


def test_empty_store_authenticates_keys_and_rejects_corrupt_file(sink):
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(sink._path, keys={"test-v1": b"wrong" * 8}, active_key_id="test-v1")
    sink._path.write_bytes(b"invalid-sqlite-content")
    with pytest.raises(RequiredAuditError):
        sink.verify()


def test_concurrent_writers_preserve_one_verifiable_order(scenario, sink):
    from concurrent.futures import ThreadPoolExecutor
    event = intent(scenario)
    def append(index):
        return sink.record_confirmed(replace(event, event_id=f"event-{index}", request_id=f"request-{index}"))
    with ThreadPoolExecutor(max_workers=4) as workers:
        receipts = list(workers.map(append, range(8)))
    assert sorted(receipt.sequence for receipt in receipts) == list(range(1, 9))
    assert len(sink.verify()) == 8
    assert scenario.provider.generate_calls == 0


def test_failure_record_excludes_untyped_provider_exception(scenario, sink, monkeypatch):
    async def failed(*args, **kwargs):
        scenario.provider.generate_calls += 1
        raise RuntimeError("bank-account-secret-canary")
    monkeypatch.setattr(scenario.provider, "generate", failed)
    with pytest.raises(AIContractError) as error:
        run(scenario, sink)
    assert error.value.code is AIErrorCode.INTERNAL_FAILURE
    assert "bank-account-secret-canary" not in str(error.value)
    assert b"bank-account-secret-canary" not in sink._path.read_bytes()
    assert records(sink)[1]["error"]["code"] == "INTERNAL_FAILURE"


def test_cancellation_with_failed_final_audit_leaves_unresolved_intent(scenario, sink, monkeypatch):
    scenario.provider._mode = FakeProviderMode.CANCELLED
    original = sink.record_confirmed
    def fail_final(event):
        if event.stage is AuditStage.RESULT:
            raise OSError("synthetic disk failure")
        return original(event)
    monkeypatch.setattr(sink, "record_confirmed", fail_final)
    with pytest.raises(RequiredAuditError):
        run(scenario, sink)
    assert sink.verify() == (scenario.request.request_id,)
    assert scenario.provider.generate_calls == 1


@pytest.mark.parametrize("bound", [CostUsage(), CostUsage(Decimal("0"), "BRL", True),
                                    CostUsage(Decimal("1"), "BRL", False),
                                    CostUsage(Decimal("0"), "USD", False)])
def test_unknown_estimated_or_excessive_cost_is_denied_before_dispatch(bound, scenario, sink):
    scenario.cost_bound = bound
    assert_blocked(scenario, sink)
    assert records(sink) == []


def test_receipt_must_bind_exact_intention_before_dispatch(scenario, sink, monkeypatch):
    original = sink.record_confirmed
    def mismatched(event):
        return replace(original(event), request_id="other-request")
    monkeypatch.setattr(sink, "record_confirmed", mismatched)
    assert_blocked(scenario, sink)
    assert sink.verify() == (scenario.request.request_id,)


def test_non_fake_provider_cannot_enter_the_isolated_runtime(scenario, sink):
    from backend.application.ports.ai_provider import AIProvider
    provider = Mock(spec=AIProvider)
    with pytest.raises(AIContractError):
        asyncio.run(scenario.runtime(sink).execute(
            scenario.request, principal=scenario.principal, provider=provider,
            model_id="synthetic-model", cost_bound=scenario.cost_bound,
        ))
    provider.generate.assert_not_called()
    assert scenario.provider.generate_calls == 0
    assert records(sink) == []
