"""F1 composition checks over private synthetic configuration and disposable SQLite."""

import asyncio
import base64
import hashlib
import json
import os
import socket
import sqlite3
from dataclasses import replace
from unittest.mock import Mock

import pytest

from backend.application.ai_runtime.audit import AuditStage
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.read_only_ai_tools import ReadOnlyToolExecutor
from backend.integrations.ai.audit_configuration import load_private_audit_configuration
from backend.integrations.ai.audit_demo import (
    NOW, synthetic_financial_scenario, write_synthetic_private_configuration,
)
from backend.integrations.ai.fake_provider import FakeProviderMode
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime


@pytest.fixture(autouse=True)
def prohibit_network_and_tools(monkeypatch):
    network = Mock(side_effect=AssertionError("No remote calls"))
    tools = Mock(side_effect=AssertionError("No tools"))
    socketpair, connect = socket.socketpair, socket.socket.connect
    def internal_socketpair(*args, **kwargs):
        # Windows asyncio uses loopback TCP to implement its internal wakeup pipe.
        # Permit only that synchronous stdlib primitive, not provider connections.
        with monkeypatch.context() as internal:
            internal.setattr(socket.socket, "connect", connect)
            return socketpair(*args, **kwargs)
    monkeypatch.setattr(socket, "socketpair", internal_socketpair)
    monkeypatch.setattr(socket.socket, "connect", network)
    monkeypatch.setattr(ReadOnlyToolExecutor, "execute", tools)
    yield
    network.assert_not_called()
    tools.assert_not_called()


@pytest.fixture
def components(tmp_path):
    if os.name == 'nt':
        from test_windows_audit_custody import fixture_dacl
        fixture_dacl(tmp_path)
    configuration = tmp_path / "private-audit.json"
    write_synthetic_private_configuration(configuration, retention_days=7)
    return synthetic_financial_scenario(), configuration, tmp_path / "isolated-audit.sqlite"


def compose(parts, *, create=False):
    scenario, configuration, path = parts
    return IsolatedAIRuntime.from_private_configuration(
        guard=scenario.guard(), configuration_path=configuration, audit_path=path,
        providers=(scenario.provider,), create=create,
    )


@pytest.mark.skipif(os.name != 'nt', reason='Native Windows ACL')
def test_windows_custody_failure_precedes_key_decode_and_dispatch(components, monkeypatch):
    from test_windows_audit_custody import fixture_dacl
    from backend.integrations.ai import audit_configuration
    scenario, configuration, _ = components
    runtime = compose(components, create=True)
    user = fixture_dacl(configuration.parent)
    fixture_dacl(configuration, f'(A;;FA;;;{user})(A;;GR;;;WD)')
    decoded = Mock(side_effect=AssertionError('Keys must not be decoded'))
    monkeypatch.setattr(audit_configuration, '_key_ring', decoded)
    with pytest.raises(RequiredAuditError):
        compose(components)
    with pytest.raises(RequiredAuditError):
        execute(components, runtime)
    decoded.assert_not_called()
    assert scenario.provider.generate_calls == 0


def execute(parts, runtime, *, request=None, provider_id=None):
    scenario = parts[0]
    return asyncio.run(runtime.execute(
        request or scenario.request, principal=scenario.principal,
        provider_id=provider_id or scenario.provider.identity.provider_id,
        model_id="synthetic-model", cost_bound=scenario.cost_bound,
    ))


def edit_configuration(parts, edit):
    path = parts[1]
    data = json.loads(path.read_text(encoding="utf-8"))
    edit(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_complete_flow_uses_shared_service_and_validator_after_receipt(components, monkeypatch):
    scenario = components[0]
    runtime = compose(components, create=True)
    generate = runtime.guard.service.generate
    validation = runtime.guard.service._validator.validate
    validation_spy = Mock(wraps=validation)
    monkeypatch.setattr(runtime.guard.service._validator, "validate", validation_spy)
    calls = []

    async def shared_generate(*args, **kwargs):
        inspection = runtime.sink.inspect()
        assert len(inspection.records) == 1
        assert inspection.records[0].metadata["stage"] == "INTENT"
        assert inspection.unresolved_request_ids == (scenario.request.request_id,)
        calls.append("provider-neutral-service")
        return await generate(*args, **kwargs)

    monkeypatch.setattr(runtime.guard.service, "generate", shared_generate)
    response = execute(components, runtime)
    assert calls == ["provider-neutral-service"]
    validation_spy.assert_called_once()
    assert response.structured_output["certified_amount"] == "1250.00"
    assert response.source_references == scenario.request.source_references
    assert scenario.provider.generate_calls == 1
    inspection = compose(components).sink.inspect()
    assert [row.metadata["stage"] for row in inspection.records] == ["INTENT", "RESULT"]
    assert inspection.records[1].metadata["outcome"] == "SUCCEEDED"
    assert inspection.records[1].metadata["technical_reference_ids"] == ("synthetic.planning.monthly-v1",)
    with pytest.raises(TypeError):
        inspection.records[0].metadata["outcome"] = "forged"


@pytest.mark.parametrize("mode,expected", [
    (FakeProviderMode.UNAVAILABLE, AIErrorCode.PROVIDER_UNAVAILABLE),
    (FakeProviderMode.TIMEOUT, AIErrorCode.TIMEOUT),
    (FakeProviderMode.CANCELLED, AIErrorCode.CANCELLED),
    (FakeProviderMode.INVALID_SCHEMA, AIErrorCode.OUTPUT_SCHEMA_INVALID),
])
def test_shared_service_failures_have_typed_audited_result(mode, expected, components):
    scenario = components[0]
    scenario.provider._mode = mode
    runtime = compose(components, create=True)
    with pytest.raises(AIContractError) as error:
        execute(components, runtime)
    assert error.value.code is expected
    inspection = runtime.sink.inspect()
    assert inspection.unresolved_request_ids == ()
    assert inspection.records[1].metadata["error"]["code"] == expected.value
    assert scenario.provider.generate_calls == 1


def test_invented_financial_reference_is_rejected_by_shared_validator(components):
    scenario = components[0]
    scenario.provider._source_reference_ids = ("invented-financial-source",)
    runtime = compose(components, create=True)
    with pytest.raises(AIContractError) as error:
        execute(components, runtime)
    assert error.value.code is AIErrorCode.OUTPUT_SOURCE_INVALID
    assert runtime.sink.inspect().records[1].metadata["error"]["code"] == "OUTPUT_SOURCE_INVALID"


def test_authorization_precedes_selection_and_missing_model_never_falls_back(components, monkeypatch):
    scenario = components[0]
    runtime = compose(components, create=True)
    select = Mock(wraps=runtime._select_provider)
    monkeypatch.setattr(runtime, "_select_provider", select)
    with pytest.raises(AIContractError) as error:
        execute(components, runtime, request=replace(
            scenario.request, user_scope=replace(scenario.request.user_scope, subject_id="unowned"),
        ))
    assert error.value.code is AIErrorCode.AUTHORIZATION_DENIED
    select.assert_not_called()
    with pytest.raises(AIContractError) as error:
        asyncio.run(runtime.execute(scenario.request, principal=scenario.principal,
                                    provider_id=scenario.provider.identity.provider_id,
                                    model_id="unavailable-model", cost_bound=scenario.cost_bound))
    assert error.value.code is AIErrorCode.MODEL_UNAVAILABLE
    with pytest.raises(AIContractError) as error:
        execute(components, runtime, provider_id="unregistered-remote")
    assert error.value.code is AIErrorCode.PROVIDER_UNAVAILABLE
    assert scenario.provider.generate_calls == 0
    assert runtime.sink.inspect().records == ()


@pytest.mark.parametrize("failure", ["write", "unavailable", "final"])
def test_composed_sink_failure_prevents_confirmed_success(failure, components, monkeypatch):
    scenario = components[0]
    runtime = compose(components, create=True)
    original = runtime.sink.record_confirmed
    def fail_final(event):
        if event.stage is AuditStage.RESULT:
            raise OSError("sensitive-canary")
        return original(event)
    if failure == "write":
        monkeypatch.setattr(runtime.sink, "_commit", Mock(side_effect=OSError("sensitive-canary")))
    elif failure == "unavailable":
        monkeypatch.setattr(runtime.sink, "_connect", Mock(side_effect=OSError("sensitive-canary")))
    else:
        monkeypatch.setattr(runtime.sink, "record_confirmed", fail_final)
    with pytest.raises(RequiredAuditError) as error:
        execute(components, runtime)
    assert "sensitive-canary" not in str(error.value)
    assert scenario.provider.generate_calls == (1 if failure == "final" else 0)
    if failure == "final":
        recovered = compose(components)
        assert recovered.sink.verify() == (scenario.request.request_id,)
        with pytest.raises(RequiredAuditError):
            execute(components, recovered)
        assert scenario.provider.generate_calls == 1


@pytest.mark.parametrize("failure", ["missing", "empty", "wrong", "revoked", "duplicate-json", "reuse", "retention"])
def test_private_key_configuration_fails_closed(failure, components, monkeypatch):
    scenario, configuration, _ = components
    compose(components, create=True)
    # Ordinary JWT/provider environment settings cannot supply audit keys.
    monkeypatch.setenv("JWT_SECRET", "forbidden-environment-fallback")
    monkeypatch.setenv("GEMINI_API_KEY", "forbidden-environment-fallback")
    if failure == "missing":
        configuration.unlink()
    elif failure == "empty":
        edit_configuration(components, lambda data: data.update(chain_keys={}))
    elif failure == "wrong":
        edit_configuration(components, lambda data: data["chain_keys"]["demo-chain-v1"].update(
            secret_b64=base64.b64encode(b"incorrect-audit-key" * 2).decode()))
    elif failure == "revoked":
        edit_configuration(components, lambda data: data["chain_keys"]["demo-chain-v1"].update(
            status="REVOKED", secret_b64=None))
    elif failure == "duplicate-json":
        configuration.write_text('{"version":1,"version":1}', encoding="utf-8")
    elif failure == "reuse":
        edit_configuration(components, lambda data: data["scope_keys"]["demo-scope-v1"].update(
            secret_b64=data["chain_keys"]["demo-chain-v1"]["secret_b64"]))
    else:
        edit_configuration(components, lambda data: data.update(retention_days=True))
    with pytest.raises(RequiredAuditError):
        execute(components, compose(components))
    assert scenario.provider.generate_calls == 0


@pytest.mark.parametrize("revoked_kind", ["chain", "scope"])
def test_rotation_verifies_history_and_revocation_invalidates_existing_instances(revoked_kind, components):
    scenario = components[0]
    runtime = compose(components, create=True)
    execute(components, runtime)
    def rotate(data):
        for prefix in ("chain", "scope"):
            old_id = data[f"active_{prefix}_key_id"]
            ring = data[f"{prefix}_keys"]
            ring[old_id]["status"] = "VERIFY_ONLY"
            new_id = f"demo-{prefix}-v2"
            ring[new_id] = {"status": "ACTIVE", "secret_b64": base64.b64encode(
                (b"new-chain-generation-key-material" if prefix == "chain" else b"new-scope-generation-key-material")
            ).decode()}
            data[f"active_{prefix}_key_id"] = new_id
    edit_configuration(components, rotate)
    with pytest.raises(RequiredAuditError):
        execute(components, runtime, request=replace(scenario.request, request_id="stale-config-request"))
    assert scenario.provider.generate_calls == 1
    rotated = compose(components)
    execute(components, rotated, request=replace(scenario.request, request_id="rotated-request"))
    rows = rotated.sink.inspect().records
    assert [row.key_id for row in rows] == ["demo-chain-v1"] * 2 + ["demo-chain-v2"] * 2
    assert rows[2].metadata["scope"]["key_id"] == "demo-scope-v2"
    connection = sqlite3.connect(components[2].as_uri() + "?mode=ro", uri=True)
    try:
        assert json.loads(connection.execute("SELECT seal FROM header").fetchone()[0])["key_id"] == "demo-chain-v2"
    finally:
        connection.close()
    edit_configuration(components, lambda data: data[f"{revoked_kind}_keys"][f"demo-{revoked_kind}-v1"].update(
        status="REVOKED", secret_b64=None))
    with pytest.raises(RequiredAuditError):
        rotated.sink.verify()
    with pytest.raises(RequiredAuditError):
        compose(components)
    assert scenario.provider.generate_calls == 2


def test_inspection_is_read_only_and_retention_never_deletes(components, monkeypatch):
    runtime = compose(components, create=True)
    execute(components, runtime)
    path = components[2]
    before = (hashlib.sha256(path.read_bytes()).digest(), path.stat().st_mtime_ns)
    connect = sqlite3.connect
    modes = []
    def checked(database, *args, **kwargs):
        assert database.endswith("?mode=ro")
        connection = connect(database, *args, **kwargs)
        modes.append(database)
        return connection
    monkeypatch.setattr(sqlite3, "connect", checked)
    assert runtime.sink.retention_days == 7
    assert len(runtime.sink.inspect().records) == 2
    assert runtime.sink.verify() == ()
    connection = runtime.sink._connect(read_only=True)
    try:
        assert connection.execute("PRAGMA query_only").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM events")
    finally:
        connection.close()
    assert len(modes) == 3
    assert before == (hashlib.sha256(path.read_bytes()).digest(), path.stat().st_mtime_ns)


def test_reopen_identifies_interruption_without_dispatch_or_replay(components):
    scenario = components[0]
    runtime = compose(components, create=True)
    event = runtime.factory.intent(request=scenario.request, event_id="interrupted-intent",
                                    correlation_id="interrupted-correlation", started_at=NOW,
                                    provider_id=scenario.provider.identity.provider_id, model_id="synthetic-model")
    runtime.sink.record_confirmed(event)
    recovered = compose(components)
    assert recovered.sink.inspect().unresolved_request_ids == (scenario.request.request_id,)
    with pytest.raises(RequiredAuditError):
        execute(components, recovered)
    assert scenario.provider.generate_calls == 0


def test_read_only_verification_refuses_tampering_without_repair(components):
    runtime = compose(components, create=True)
    execute(components, runtime)
    connection = sqlite3.connect(components[2])
    try:
        connection.execute("UPDATE events SET previous='tampered' WHERE seq=2")
        connection.commit()
    finally:
        connection.close()
    before = hashlib.sha256(components[2].read_bytes()).digest()
    with pytest.raises(RequiredAuditError):
        runtime.sink.inspect()
    assert hashlib.sha256(components[2].read_bytes()).digest() == before


def test_private_keys_and_financial_payload_are_not_in_audit(components):
    runtime = compose(components, create=True)
    execute(components, runtime)
    configuration = load_private_audit_configuration(components[1])
    raw = components[2].read_bytes()
    assert b"1250.00" not in raw
    assert b"Fictitious certified monthly contribution" not in raw
    for secret in [*configuration.chain_keys.values(), *configuration.scope_keys.values()]:
        assert secret not in raw and base64.b64encode(secret) not in raw
        assert base64.b64encode(secret).decode() not in repr(configuration)


def test_cf_legacy_head_can_be_verified_without_schema_migration(components):
    runtime = compose(components, create=True)
    execute(components, runtime)
    connection = sqlite3.connect(components[2])
    try:
        store_id, key_id, sequence, head = connection.execute(
            "SELECT store_id,key_id,head_seq,head_mac FROM header",
        ).fetchone()
        # Reproduce the prior committed CF head encoding using synthetic keys.
        legacy = runtime.sink._mac(key_id, "head", [store_id, sequence, head])
        connection.execute("UPDATE header SET seal=?", (legacy,))
        connection.commit()
    finally:
        connection.close()
    assert compose(components).sink.verify() == ()
    assert components[0].provider.generate_calls == 1
