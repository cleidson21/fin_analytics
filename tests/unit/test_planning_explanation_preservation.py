"""One certified Planning explanation over the existing Fake/P3/P4/P5 composition."""
import asyncio
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
import json
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.application.ai_runtime.contracts import ExecutionMode, FactualValidationStatus, ProviderLocality
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.ai_runtime.registry import ModelCapabilityRegistry
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.explain_certified_planning_scenario import (
    BUDGET, POLICY, TASK, ExplainCertifiedPlanningScenario, approved_representation,
)
from backend.application.services.planning_scenario_certification import PlanningScenarioCertification
from backend.domains.planning.assumptions import OutputMode, ProjectionAssumptions, ReturnType
from backend.domains.planning.facts import (
    InitialWealthFact, InitialWealthScope, InitialWealthSource, PlanningFactAsOf, PlanningFactProvenance,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.audit_demo import NOW
from backend.integrations.ai.audit_evidence import EvidenceUnavailable
from backend.integrations.ai.audit_preservation import PreservationState, verify_document
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from test_ai_audit_storage import boundary as boundary
from test_ai_audit_capacity import p4 as p4
from test_ai_audit_preservation import parts as parts, replace_active


@pytest.fixture
def planning(parts):
    # Same certified scenario as the existing explanation demo. The existing P5
    # fixture supplies the durable sink, separate authority and pinned public key.
    scenario = parts.scenario
    source = PlanningScenarioCertification(clock=lambda: NOW)
    wealth = InitialWealthFact(
        InitialWealthSource.USER_PROVIDED_SCENARIO, Decimal('50000.00'),
        PlanningFactAsOf(observed_at=NOW), InitialWealthScope.USER_PROVIDED_SCENARIO,
        PlanningFactProvenance(source_table='synthetic-fixture', source_type='SYNTHETIC'),
    )
    assumptions = ProjectionAssumptions(date(2026, 11, 2), Decimal('1000.00'), Decimal('0.00'),
                                       ReturnType.NOMINAL, OutputMode.NOMINAL, horizon_months=12)
    receipt = source.project_synthetic(principal=scenario.principal, scenario_id='synthetic-planning-A',
                                      initial_wealth=wealth, assumptions=assumptions, currency='BRL')
    context = source.resolve(receipt, principal=scenario.principal)
    model = replace(next(iter(scenario.models)), context_window_tokens=8192, max_output_tokens=2048)
    scenario.models = ModelCapabilityRegistry((model,))
    scenario.provider._models = (model,)
    scenario.provider._output = approved_representation(context)
    scenario.provider._source_reference_ids = tuple(item.reference_id for item in context.sources)
    scenario.policy = replace(scenario.policy, allowed_task_kinds=frozenset({TASK}),
                              policy_versions=POLICY, token_ceiling=BUDGET)
    runtime = IsolatedAIRuntime(guard=scenario.guard(), audit_sink=parts.runtime.sink,
                               event_factory=parts.runtime.factory, providers=(scenario.provider,))
    service = ExplainCertifiedPlanningScenario(source=source, runtime=runtime,
                                               provider=scenario.provider, model_id=model.model_id)
    return SimpleNamespace(parts=parts, scenario=scenario, source=source, receipt=receipt,
                           context=context, runtime=runtime, service=service,
                           wealth=wealth, assumptions=assumptions)


async def explain(case):
    return await case.service.explain(case.receipt, principal=case.scenario.principal)


def test_certified_explanation_has_confirmed_audit_and_independent_checkpoints(planning, monkeypatch):
    import sqlite3
    case = planning
    sink = case.runtime.sink
    original_generate = case.scenario.provider.generate
    original_connect = sqlite3.connect
    statements = []

    def only_audit(path, *args, **kwargs):
        assert sink._path.as_posix() in str(path).replace('\\', '/')
        connection = original_connect(path, *args, **kwargs)
        connection.set_trace_callback(statements.append)
        return connection

    async def guarded_generate(request, **kwargs):
        assert request.execution_mode is ExecutionMode.LOCAL_ONLY
        assert request.task.kind == TASK and not request.remote_processing_consent.granted
        assert request.tool_budget.max_calls == 0
        assert [row.metadata['stage'] for row in sink.inspect().records] == ['INTENT']
        point = sink.chain_snapshot()
        assert case.parts.controller.diagnose(point).state is PreservationState.VERIFIED
        checkpoint, pending = case.parts.owner.port.current()
        assert pending is None
        assert verify_document(checkpoint, case.parts.controller.public_key, 'CHECKPOINT')['sequence'] == 1
        return await original_generate(request, **kwargs)

    monkeypatch.setattr(sqlite3, 'connect', only_audit)
    monkeypatch.setattr(case.scenario.provider, 'generate', guarded_generate)
    monkeypatch.setattr(ForwardProjectionEngine, 'project', Mock(side_effect=AssertionError('No recalculation')))
    before = case.context.snapshot
    result = asyncio.run(explain(case))
    assert result.status == 'APPROVED' and result.validation.factual is FactualValidationStatus.VALIDATED
    assert result.content == approved_representation(case.context)
    assert result.content['scenario']['values']['final_wealth'] == '62000.00'
    assert result.content['scenario']['currency'] == 'BRL'
    assert result.content['scenario']['assumptions']['output_mode'] == 'NOMINAL'
    assert result.sources == case.context.sources
    assert {item.reference_id for item in result.sources} == {'synthetic.planning.inputs', 'planning.forward-projection'}
    assert case.source.resolve(case.receipt, principal=case.scenario.principal).snapshot == before
    assert case.scenario.provider.generate_calls == 1
    inspection = sink.inspect()
    assert [row.metadata['stage'] for row in inspection.records] == ['INTENT', 'RESULT']
    assert inspection.records[-1].metadata['outcome'] == 'SUCCEEDED'
    assert not inspection.unresolved_request_ids
    assert case.parts.controller.diagnose(sink.chain_snapshot()).state is PreservationState.VERIFIED
    anchor = case.parts.owner.anchor()
    assert anchor.pending is None
    assert verify_document(anchor.checkpoint, case.parts.controller.public_key, 'CHECKPOINT')['sequence'] == 2
    reopened = SQLiteDemoAuditSink(sink._path, storage=sink._storage,
        configuration=case.parts.configuration, preservation=case.parts.controller)
    assert reopened.inspect() == inspection
    writes = [sql for sql in statements if sql.startswith(('INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER'))]
    assert writes and all(sql.startswith(('INSERT INTO events', 'UPDATE header')) for sql in writes)
    raw = sink._path.read_bytes()
    for forbidden in (b'50000.00', b'62000.00', b'1000.00', b'No cen', b'synthetic@example.test'):
        assert forbidden not in raw
    print('\nPLANNING_P5_SYNTHETIC_DEMO=' + json.dumps({
        'scenario': before['scenario_id'], 'calculation_version': before['calculation_version'],
        'as_of_date': before['as_of_date'], 'horizon_months': before['horizon_months'],
        'provider': result.provider_id, 'purpose': TASK, 'status': result.status,
        'summary': result.content['summary'], 'meaning': result.content['financial_meaning'],
        'assumptions': list(result.content['important_assumptions']),
        'limitations': list(result.content['limitations']),
        'sources': [item.reference_id for item in result.sources],
        'audit': ['INTENT_CONFIRMED', 'RESULT_CONFIRMED'], 'p5': 'VERIFIED',
    }, ensure_ascii=False))


@pytest.mark.parametrize('failure', ['identity', 'receipt', 'purpose', 'privacy', 'provider'])
def test_unauthorized_composition_never_dispatches(planning, failure):
    case = planning
    if failure == 'identity':
        case.scenario.principal = replace(case.scenario.principal, id=uuid4())
    elif failure == 'receipt':
        case.receipt = {'certified': True}
    elif failure == 'purpose':
        case.runtime.guard.policy = replace(case.scenario.policy, allowed_task_kinds=frozenset({'OTHER'}))
    elif failure == 'privacy':
        case.runtime.guard.policy = replace(case.scenario.policy, allowed_privacy=frozenset())
    else:
        case.scenario.provider._identity = replace(case.scenario.provider.identity, locality=ProviderLocality.REMOTE)
    with pytest.raises(AIContractError):
        asyncio.run(explain(case))
    assert case.scenario.provider.generate_calls == 0 and not case.runtime.sink.inspect().records


def test_unauthorized_source_cannot_issue_a_planning_receipt(planning):
    case = planning
    with pytest.raises(AIContractError):
        case.source.project_synthetic(principal=case.scenario.principal, scenario_id='invalid-source',
            initial_wealth=replace(case.wealth, provenance=PlanningFactProvenance('fixture', 'FINANCIAL_HEALTH')),
            assumptions=case.assumptions, currency='BRL')
    assert case.scenario.provider.generate_calls == 0


@pytest.mark.parametrize('failure', ['intent', 'result', 'unavailable', 'capacity'])
def test_mandatory_audit_failure_withholds_explanation_and_never_replays(planning, monkeypatch, failure):
    case = planning
    sink = case.runtime.sink
    commit = sink._commit
    calls = []

    def fail_commit(connection):
        calls.append(True)
        if failure == 'intent' or len(calls) == 2:
            raise OSError('synthetic failure')
        commit(connection)

    if failure == 'unavailable':
        monkeypatch.setattr(sink, '_connect', Mock(side_effect=OSError('synthetic unavailable')))
    elif failure == 'capacity':
        sink._policy = replace(sink._policy, capacity_bytes=1)
    else:
        monkeypatch.setattr(sink, '_commit', fail_commit)
    with pytest.raises(RequiredAuditError):
        asyncio.run(explain(case))
    assert case.scenario.provider.generate_calls == (1 if failure == 'result' else 0)
    if failure == 'result':
        assert len(sink.inspect().unresolved_request_ids) == 1
        with pytest.raises(RequiredAuditError):
            asyncio.run(explain(case))
        assert case.scenario.provider.generate_calls == 1


@pytest.mark.parametrize('failure', ['absent', 'tampered', 'wrong-key'])
def test_invalid_reference_blocks_planning_before_dispatch(planning, monkeypatch, failure):
    case = planning
    if failure == 'absent':
        monkeypatch.setattr(case.parts.owner.port, 'current', Mock(side_effect=EvidenceUnavailable()))
    elif failure == 'tampered':
        checkpoint, _ = case.parts.owner.port.current()
        monkeypatch.setattr(case.parts.owner.port, 'current', lambda: (checkpoint[:-1] + b'!', None))
    else:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        case.parts.controller.public_key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    with pytest.raises(RequiredAuditError):
        asyncio.run(explain(case))
    assert case.scenario.provider.generate_calls == 0


@pytest.mark.parametrize('replace_cache', [False, True])
def test_old_valid_planning_audit_is_rejected_by_preserved_reference(planning, replace_cache):
    case = planning
    initial = case.runtime.sink._path.read_bytes()
    cached = {name: case.parts.controller.checkpoints.read(name) for name in case.parts.controller.checkpoints.names()}
    asyncio.run(explain(case))
    raw = replace_active(case.parts, initial)
    if replace_cache:
        for path in case.parts.controller.checkpoints.root.iterdir():
            path.unlink()
        for name, data in cached.items():
            case.parts.controller.checkpoints.put(name, data)
    assert case.parts.controller.diagnose(raw.chain_snapshot()).state is PreservationState.ROLLBACK_DETECTED
    with pytest.raises(RequiredAuditError):
        SQLiteDemoAuditSink(raw._path, storage=raw._storage, configuration=case.parts.configuration,
                            preservation=case.parts.controller)
    assert case.scenario.provider.generate_calls == 1


def test_valid_old_checkpoint_does_not_authorize_current_planning_history(planning, monkeypatch):
    case = planning
    old_checkpoint, _ = case.parts.owner.port.current()
    asyncio.run(explain(case))
    snapshot = case.runtime.sink.chain_snapshot()
    assert snapshot.sequence == 2
    # The old signature is still valid. The live owner retains its latest anchor.
    old = verify_document(old_checkpoint, case.parts.controller.public_key, 'CHECKPOINT')
    assert old['sequence'] == 0
    anchor = case.parts.owner.anchor()
    assert verify_document(anchor.checkpoint, case.parts.controller.public_key, 'CHECKPOINT')['sequence'] == 2
    monkeypatch.setattr(case.parts.owner.port, 'current', lambda: (old_checkpoint, None))
    assert case.parts.controller.diagnose(snapshot).state is PreservationState.INCOMPLETE
    with pytest.raises(RequiredAuditError):
        asyncio.run(explain(case))
    assert case.scenario.provider.generate_calls == 1
    assert len(case.runtime.sink.inspect().records) == 2


@pytest.mark.parametrize('after_dispatch', [False, True])
def test_cancellation_never_publishes_or_replays_explanation(planning, monkeypatch, after_dispatch):
    case = planning
    original = case.scenario.provider.generate

    async def cancelled(request, **kwargs):
        await original(request, **kwargs)
        raise asyncio.CancelledError

    async def run():
        if not after_dispatch:
            asyncio.current_task().cancel()
        return await explain(case)

    if after_dispatch:
        monkeypatch.setattr(case.scenario.provider, 'generate', cancelled)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(run())
    assert case.scenario.provider.generate_calls == int(after_dispatch)
    rows = case.runtime.sink.inspect().records
    assert len(rows) == (2 if after_dispatch else 0)
    if rows:
        assert rows[-1].metadata['outcome'] == 'CANCELLED'


def test_expired_deadline_blocks_before_intent(planning):
    case = planning
    times = iter([NOW])
    case.runtime.guard.clock = lambda: next(times, NOW + timedelta(seconds=31))
    with pytest.raises(AIContractError) as error:
        asyncio.run(explain(case))
    assert error.value.code is AIErrorCode.TIMEOUT
    assert case.scenario.provider.generate_calls == 0 and not case.runtime.sink.inspect().records


@pytest.mark.parametrize('failure', ['value', 'source', 'schema'])
def test_invalid_fake_response_is_audited_and_withheld(planning, failure):
    case = planning
    output = dict(case.scenario.provider._output)
    if failure == 'value':
        output['summary'] = output['summary'].replace('62000.00', '63000.00')
    elif failure == 'source':
        case.scenario.provider._source_reference_ids = ('invented.source',)
    else:
        output['unexpected'] = 'not-authorized'
    case.scenario.provider._output = output
    with pytest.raises(AIContractError):
        asyncio.run(explain(case))
    rows = case.runtime.sink.inspect().records
    assert len(rows) == 2 and rows[-1].metadata['outcome'] == 'FAILED'
    assert not case.runtime.sink.inspect().unresolved_request_ids
    assert case.scenario.provider.generate_calls == 1
