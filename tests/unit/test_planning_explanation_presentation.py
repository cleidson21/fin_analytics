"""Local application prose from validated Planning facts, without a live model."""
from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext
import json
from pathlib import Path

import pytest

from backend.application.ai_runtime.contracts import FactualValidationStatus, ValidationSummary
from backend.application.ai_runtime.errors import AIContractError
from backend.application.services.explain_certified_planning_scenario import (
    _display_money, _display_percent, approved_representation,
)
from backend.domains.planning.assumptions import OutputMode, ProjectionAssumptions, ReturnType
from backend.domains.planning.facts import (
    InitialWealthFact, InitialWealthScope, InitialWealthSource, PlanningFactAsOf, PlanningFactProvenance,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.audit_demo import NOW
from test_certified_planning_explanation import case as case, synthetic_case as synthetic_case


@pytest.mark.asyncio
async def test_historical_prose_stays_valid_and_local_presentation_is_distinct(case, monkeypatch):
    path = Path(__file__).resolve().parents[2] / 'project/wealth-intelligence/CURRENT_STATE.md'
    record = path.read_text(encoding='utf-8').split(
        '## 2026-11-18 — R4-G, segunda rodada Gemini LIVE aprovada', 1)[1]
    historical = json.loads(record.split('```json\n', 1)[1].split('\n```', 1)[0])
    case.scenario.provider._output = {**case.scenario.provider._output, **historical}
    monkeypatch.setattr(ForwardProjectionEngine, 'project', lambda *args: pytest.fail('No recalculation'))
    response = await case.service.explain(case.receipt, principal=case.scenario.principal)
    original = response.content
    presentation = response.presentation
    assert response.validation.factual is FactualValidationStatus.VALIDATED
    assert response.content == original and original['summary'] == historical['summary']
    assert 'R$ 62.000,00' in presentation['summary']
    assert '12 meses completos' in presentation['summary']
    assert 'R$ 50.000,00' in presentation['financial_meaning']
    assert 'R$ 12.000,00' in presentation['financial_meaning']
    assert 'rentabilidade não acrescenta valor' in presentation['financial_meaning']
    assert 'Aporte mensal previsto de R$ 1.000,00.' in presentation['important_assumptions']
    assert 'Rentabilidade nominal considerada de 0% ao ano.' in presentation['important_assumptions']
    assert any('02/11/2026' in line and 'mês completo seguinte' in line and '11/2027' in line
               for line in presentation['important_assumptions'])
    assert presentation['scenario'] == original['scenario']
    assert presentation['scenario']['period_end'] == '2027-11-30'
    assert presentation['source_reference_ids'] == original['source_reference_ids']
    assert 'O resultado futuro pode ser diferente.' in presentation['limitations'][0]
    assert presentation == response.presentation
    assert case.scenario.provider.generate_calls == 1
    assert [row.metadata['stage'] for row in case.runtime.sink.inspect().records] == ['INTENT', 'RESULT']
    with pytest.raises(TypeError):
        presentation['scenario']['values']['final_wealth'] = '63000.00'
    print('LOCAL_PRESENTATION_DEMO=' + json.dumps({
        'before_origin': 'RECORDED_GEMINI_ROUND2_TEXT_REPLAYED_BY_FAKE',
        'before': historical, 'after_origin': 'APPLICATION_DETERMINISTIC_PRESENTATION',
        'after': {key: list(value) if type(value) is tuple else value
                  for key, value in presentation.items() if key != 'scenario'},
        'facts': dict(original['scenario']['values']), 'live_generations': 0,
        'factual': response.validation.factual.value,
    }, ensure_ascii=True))


def test_display_units_preserve_precision_without_float_or_context_rounding():
    with localcontext() as context:
        context.prec = 2
        assert _display_money('12345678901234567890.1234', 'BRL') == 'R$ 12.345.678.901.234.567.890,1234'
        assert _display_money('-1234.50', 'BRL') == '-R$ 1.234,50'
        assert _display_money('0', 'BRL') == 'R$ 0,00'
        assert _display_percent('0.08123456789') == '8,123456789%'
        assert _display_percent('-0.05') == '-5%'


@pytest.mark.parametrize('return_type,rate,output_mode,inflation', [
    (ReturnType.NOMINAL, '-0.05', OutputMode.NOMINAL, None),
    (ReturnType.REAL, '0.085', OutputMode.REAL, None),
    (ReturnType.NOMINAL, '0.085', OutputMode.REAL, '0.03'),
])
@pytest.mark.asyncio
async def test_presentation_preserves_rate_nature_and_real_output(case, return_type, rate, output_mode, inflation):
    fact = InitialWealthFact(InitialWealthSource.USER_PROVIDED_SCENARIO, Decimal('50000.00'),
        PlanningFactAsOf(observed_at=NOW), InitialWealthScope.USER_PROVIDED_SCENARIO,
        PlanningFactProvenance('synthetic-fixture', 'SYNTHETIC'))
    assumptions = ProjectionAssumptions(date(2026, 11, 2), Decimal('1000.00'), Decimal(rate),
        return_type, output_mode, inflation_rate=Decimal(inflation) if inflation else None, horizon_months=1)
    receipt = case.source.project_synthetic(principal=case.scenario.principal,
        scenario_id='synthetic-presentation-rate', initial_wealth=fact, assumptions=assumptions, currency='BRL')
    context = case.source.resolve(receipt, principal=case.scenario.principal)
    case.scenario.provider._output = approved_representation(context)
    response = await case.service.explain(receipt, principal=case.scenario.principal)
    presentation = response.presentation
    assert '1 mês completo' in presentation['summary']
    assert 'Rentabilidade ' + return_type.value.lower() + ' considerada de ' + _display_percent(rate) + ' ao ano.' in presentation['important_assumptions']
    assert presentation['scenario'] == context.snapshot
    if output_mode is OutputMode.REAL:
        assert 'Os valores estão em poder de compra da data-base.' in presentation['important_assumptions']
    else:
        assert 'Os valores são nominais, sem descontar a inflação.' in presentation['important_assumptions']
        assert '-R$' in presentation['financial_meaning']
    if inflation:
        assert 'Inflação informada de 3% ao ano.' in presentation['important_assumptions']


@pytest.mark.asyncio
async def test_incomplete_presentation_keeps_absence_of_financial_values(tmp_path, synthetic_case):
    case = synthetic_case(tmp_path / 'incomplete', incomplete=True)
    response = await case.service.explain(case.receipt, principal=case.scenario.principal)
    assert response.presentation == response.content
    assert response.presentation['scenario']['values'] == {}
    assert not response.presentation['important_assumptions']


@pytest.mark.asyncio
async def test_presentation_requires_validated_approved_response(case):
    response = await case.service.explain(case.receipt, principal=case.scenario.principal)
    for invalid in (replace(response, status='REJECTED'),
                    replace(response, validation=ValidationSummary())):
        with pytest.raises(AIContractError):
            invalid.presentation
