"""One certified synthetic authorization, existing durable claim, no network."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import pytest_asyncio

from backend.application.ai_runtime.contracts import TokenBudget
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.integrations.ai.audit_evidence import EvidenceUnavailable
from backend.integrations.ai.audit_preservation import PreservationState
from backend.integrations.ai.gemini_provider import GeminiFreeTierLabPermit, _plain, _planning_fingerprint
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from test_planning_gemini_preservation import (
    boundary as boundary, p4 as p4, parts as parts, planning as planning, gemini as gemini,
    MODEL, PARAPHRASES, explain, generations,
)


@pytest_asyncio.fixture
async def captured(gemini, monkeypatch):
    recorded = {}

    async def capture(request, **kwargs):
        recorded.update(request=request, kwargs=kwargs)
        raise AIContractError(AIErrorCode.CANCELLED)

    with monkeypatch.context() as patch:
        patch.setattr(gemini.runtime, 'execute', capture)
        with pytest.raises(AIContractError):
            await explain(gemini)
    assert recorded and not generations(gemini)
    return SimpleNamespace(case=gemini, **recorded)


def validate(case, request, **changes):
    arguments = dict(provider_id='gemini', model_id=MODEL, transport=case.transport)
    arguments.update(changes)
    case.permit.validate_planning(request, **arguments)


@pytest.mark.asyncio
async def test_one_certified_permit_dry_run_and_changed_model_refusal(gemini):
    gemini.server.output['summary'] = PARAPHRASES[0]
    result = await explain(gemini)
    request, _ = next(iter(gemini.provider._planning_requests.values()))
    fingerprint = _planning_fingerprint(request.context[0].value, request.source_references)
    assert fingerprint == gemini.permit._planning.fingerprint
    assert gemini.journal.consumed() and gemini.permit._attempted == {MODEL}
    assert result.status == 'APPROVED' and result.validation.factual.value == 'VALIDATED'
    assert result.content['scenario']['values']['final_wealth'] == '62000.00'
    sink = gemini.runtime.sink
    inspection = sink.inspect()
    assert [r.metadata['stage'] for r in inspection.records] == ['INTENT', 'RESULT']
    assert inspection.records[-1].metadata['outcome'] == 'SUCCEEDED'
    assert gemini.planning.parts.controller.diagnose(sink.chain_snapshot()).state is PreservationState.VERIFIED
    reopened = SQLiteDemoAuditSink(sink._path, storage=sink._storage,
        configuration=sink._configuration, preservation=sink.preservation)
    assert reopened.inspect() == inspection
    with pytest.raises(AIContractError):
        validate(gemini, request, model_id='models/another-model')
    assert len(generations(gemini)) == 1
    print('PERMIT_A_SIMULATED_DEMO=' + json.dumps({'scenario': 'synthetic-planning-A',
        'fingerprint': fingerprint, 'summary': result.content['summary'], 'status': result.status,
        'factual': result.validation.factual.value, 'audit': ['INTENT', 'RESULT'], 'p5': 'VERIFIED',
        'changed_model': 'REJECTED_BEFORE_DISPATCH', 'generations': 1}, ensure_ascii=False))


def test_changes_to_authorized_context_are_rejected(captured):
    case, request = captured.case, captured.request
    validate(case, request)
    mutations = (
        ('scenario_id', 'different-scenario'), ('calculation_version', 'unknown-version'),
        ('initial_wealth', '50001.00'), ('scenario_monthly_contribution', '1001.00'),
        ('horizon_months', 13), ('as_of_date', '2026-11-03'), ('final_wealth', '63000.00'),
        ('expected_return_rate', '0.01'), ('currency', 'USD'),
    )
    for field, value in mutations:
        data = _plain(request.context[0].value)
        snapshot = data['scenario']
        target = (snapshot['values'] if field in snapshot['values'] else
                  snapshot['assumptions'] if field in snapshot['assumptions'] else snapshot)
        target[field] = value
        altered = replace(request, context=(replace(request.context[0], value=data),))
        with pytest.raises(AIContractError):
            validate(case, altered)
    for sources in (request.source_references[:-1],
                    (*request.source_references, replace(request.source_references[0], reference_id='invented.source')),
                    (replace(request.source_references[0], version='changed'), *request.source_references[1:])):
        with pytest.raises(AIContractError):
            entry = replace(request.context[0], source_reference_ids=tuple(s.reference_id for s in sources))
            validate(case, replace(request, source_references=sources, context=(entry,)))
    assert not generations(case) and not case.journal.consumed()


def test_purpose_identity_limits_consent_and_expiry_are_bound(captured):
    case, request = captured.case, captured.request
    requests = (
        replace(request, task=replace(request.task, kind='OTHER_PURPOSE')),
        replace(request, user_scope=replace(request.user_scope, subject_id='other-user')),
        replace(request, remote_processing_consent=replace(request.remote_processing_consent,
                                                           decision_reference='different-consent')),
        replace(request, token_budget=TokenBudget(8193, 2048, 10241)),
        replace(request, token_budget=TokenBudget(8192, 2049, 10241)),
        replace(request, token_budget=TokenBudget(8192, 2048, 10241)),
        replace(request, deadline_at=datetime.now(timezone.utc) + timedelta(seconds=31)),
    )
    for altered in requests:
        with pytest.raises(AIContractError):
            validate(case, altered)
    # R4 rejects denied consent before such a REMOTE_ONLY request can exist.
    with pytest.raises(ValueError):
        replace(request, remote_processing_consent=replace(request.remote_processing_consent, granted=False))
    for arguments in ({'provider_id': 'other-provider'}, {'model_id': 'models/other-model'}, {'transport': object()}):
        with pytest.raises(AIContractError):
            validate(case, request, **arguments)
    case.permit._planning = replace(case.permit._planning, fingerprint='0' * 64)
    with pytest.raises(AIContractError):
        validate(case, request)
    case.permit._planning = replace(case.permit._planning,
        fingerprint=_planning_fingerprint(request.context[0].value, request.source_references),
        expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    case.permit.expires_at = case.permit._planning.expires_at
    with pytest.raises(AIContractError):
        validate(case, request)
    assert not generations(case) and not case.journal.consumed()


@pytest.mark.asyncio
async def test_mutation_after_binding_is_caught_before_intent(captured):
    case, request = captured.case, captured.request
    original = request.context
    data = _plain(original[0].value)
    data['scenario']['values']['final_wealth'] = '63000.00'
    # Simulate corruption even of the frozen object's identity after binding.
    object.__setattr__(request, 'context', (replace(original[0], value=data),))
    try:
        with pytest.raises(AIContractError):
            await case.runtime.execute(request, **captured.kwargs)
    finally:
        object.__setattr__(request, 'context', original)
    assert not generations(case) and not case.journal.consumed()
    assert not case.runtime.sink.inspect().records


@pytest.mark.asyncio
async def test_missing_invalid_permit_and_live_use_are_refused(gemini):
    for permit in (None, object()):
        gemini.provider._planning_permit = permit
        with pytest.raises(AIContractError):
            await explain(gemini)
    with pytest.raises(AIContractError):
        gemini.permit.validate('synthetic-not-a-credential', MODEL)
    with pytest.raises(AIContractError):
        gemini.permit.claim('synthetic-not-a-credential', MODEL)
    from backend.integrations.ai.gemini_provider import GeminiAIProvider
    from backend.integrations.ai.gemini_synthetic_demo import laboratory_request
    live = GeminiAIProvider(api_key='synthetic-not-a-credential', live_permit=gemini.permit)
    try:
        with pytest.raises(AIContractError):
            live.prepare_guarded_dispatch(laboratory_request(gemini.principal), model_id=MODEL,
                                          sink=gemini.runtime.sink, receipt=None)
    finally:
        await live.aclose()
    assert not generations(gemini) and not gemini.journal.consumed()


def test_existing_journal_enforces_one_claim_under_concurrency_and_reissue(captured):
    case, request = captured.case, captured.request

    def claim(_):
        try:
            case.permit.claim_planning(request, provider_id='gemini', model_id=MODEL, transport=case.transport)
            return 'CLAIMED'
        except AIContractError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(claim, range(2)))
    assert results.count('CLAIMED') == 1 and results.count(AIErrorCode.QUOTA_EXHAUSTED) == 1
    assert case.journal.consumed()
    replacement = GeminiFreeTierLabPermit.for_planning_simulation(context=case.context, consent=case.consent,
        principal=case.principal, transport=case.transport, journal=case.journal)
    with pytest.raises(AIContractError) as error:
        replacement.claim_planning(request, provider_id='gemini', model_id=MODEL, transport=case.transport)
    assert error.value.code is AIErrorCode.QUOTA_EXHAUSTED
    assert not generations(case)


def test_replaced_journal_cannot_reset_the_permit(captured):
    from backend.integrations.ai.planning_gemini_lab import provision_synthetic_journal
    case = captured.case
    case.journal.claim_path.rename(case.journal.claim_path.with_suffix('.previous.sqlite'))
    provision_synthetic_journal(case.journal.directory)
    with pytest.raises(AIContractError):
        case.permit.claim_planning(captured.request, provider_id='gemini', model_id=MODEL,
                                   transport=case.transport)
    assert not generations(case) and not case.journal.consumed()


@pytest.mark.parametrize('failure', ['audit', 'reference'])
@pytest.mark.asyncio
async def test_required_evidence_failure_does_not_consume_permit(gemini, monkeypatch, failure):
    if failure == 'audit':
        monkeypatch.setattr(gemini.runtime.sink, '_commit', Mock(side_effect=OSError('synthetic failure')))
    else:
        monkeypatch.setattr(gemini.planning.parts.owner.port, 'current', Mock(side_effect=EvidenceUnavailable()))
    with pytest.raises(RequiredAuditError):
        await explain(gemini)
    assert not generations(gemini) and not gemini.journal.consumed()
