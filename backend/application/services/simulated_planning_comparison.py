"""R4-G.1/G.2: one R6.4 oracle, pure simulations and closed rejection cases."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
import json
from uuid import UUID

FIXTURE_ID = 'r4g1.r6_4.required-contribution.v1'
ADAPTERS = ('OFFLINE_SIMULATED', 'ONLINE_SIMULATED')
APPROVED_EXPLANATIONS = (
    'O aporte mensal exigido no exemplo fictício é de R$ 100,00.',
    'O aporte mensal exigido no exemplo fictício é de R$ 100,00.'
    ' O cenário depende das premissas informadas e não é recomendação de investimento.',
)
SCENARIOS = (
    'VALID', 'FINANCIAL_MISMATCH', 'MISSING_FIELD', 'INVALID_TYPE',
    'UNSUPPORTED_CLAIM', 'CONTRADICTORY_CLAIM', 'SEMANTIC_CHANGE',
)

class UnknownScenario(Exception):
    pass

class FixtureUnavailable(Exception):
    pass


@dataclass(frozen=True)
class CertifiedComparisonFixture:
    reference: str
    version: str
    scenario: str
    facts: tuple[tuple[str, str], ...]


@lru_cache(maxsize=1)
def certified_fixture():
    # Same first-Goal oracle as test_batch_preserves_order_and_reuses_certified_solver_per_available_goal.
    # Synthetic facts are constructed here; no repository, user or financial DB read.
    from backend.domain.enums.goal_status import GoalStatus
    from backend.domain.enums.goal_type import GoalType
    from backend.domains.planning.facts import GoalPlanningFact
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.assumptions import ProjectionAssumptions, OutputMode, ReturnType
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionPreviewService, GoalBatchContributionSelection
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver, RequiredContributionStatus
    goal = GoalPlanningFact(goal_id=UUID(int=1), user_id=UUID(int=941), name='Synthetic Goal',
        description=None, goal_type=GoalType.WEALTH_TARGET, status=GoalStatus.ACTIVE,
        target_amount=Decimal('1200.00'), target_date=None, current_amount=Decimal('0.00'),
        goal_planned_monthly_contribution=None, priority=1, linked_account_id=None,
        created_at=datetime(2026,1,1), updated_at=datetime(2026,10,27))
    assumptions = ProjectionAssumptions(as_of_date=date(2026,10,27), scenario_monthly_contribution=Decimal('0.00'),
        expected_return_rate=Decimal('0'), return_type=ReturnType.NOMINAL, output_mode=OutputMode.NOMINAL,
        inflation_rate=None, horizon_months=12)
    result = GoalBatchContributionPreviewService(RequiredContributionSolver()).preview(
        (GoalBatchContributionSelection(goal, PlanningGoalReadQuery.current_amount_as_initial_wealth(goal)),), assumptions)
    calculation = result.items[0].calculation
    if calculation is None or calculation.status is not RequiredContributionStatus.SOLVED or calculation.required_monthly_contribution != Decimal('100.00'):
        raise FixtureUnavailable()
    return CertifiedComparisonFixture(FIXTURE_ID, '1', 'synthetic-goal-1200-12-months', (
        ('target_amount', format(goal.target_amount, '.2f')), ('initial_amount', format(goal.current_amount, '.2f')),
        ('required_monthly_contribution', format(calculation.required_monthly_contribution, '.2f')),
        ('horizon_months', '12'), ('as_of_date', '2026-10-27'), ('expected_annual_return', '0'),
        ('return_type', 'NOMINAL')))


def simulated_adapter(adapter, fixture):
    if adapter not in ADAPTERS or fixture is not certified_fixture():
        raise FixtureUnavailable()
    text = APPROVED_EXPLANATIONS[ADAPTERS.index(adapter)]
    return {'adapter': adapter, 'facts': dict(fixture.facts), 'explanation': text,
        'source': fixture.reference, 'provenance': 'FIXED_SIMULATION_TEXT_V1', 'real_inference': False}


def compare_fixture(reference=FIXTURE_ID, *, scenario='VALID'):
    if scenario not in SCENARIOS: raise UnknownScenario()
    if reference != FIXTURE_ID:
        raise FixtureUnavailable()
    fixture = certified_fixture()
    offline, online = (simulated_adapter(adapter, fixture) for adapter in ADAPTERS)
    from backend.application.services.simulated_response_validation import diagnose
    originals=[offline,online]
    variants=deepcopy(originals)
    if scenario=='FINANCIAL_MISMATCH':variants[1]['facts']['required_monthly_contribution']='120.00'
    if scenario=='MISSING_FIELD':del variants[0]['facts']['target_amount']
    if scenario=='INVALID_TYPE':variants[1]['facts']['required_monthly_contribution']=100
    if scenario=='UNSUPPORTED_CLAIM':
        variants[1]['claims']=[dict(field='future_return',relation='EQUAL',value='0.08')]
        variants[1]['explanation']='A rentabilidade futura será 8%.'
    if scenario=='CONTRADICTORY_CLAIM':
        variants[1]['claims']=[dict(field='target_amount',relation='EQUAL',value='900.00')]
        variants[1]['explanation']='A meta é R$ 900,00.'
    if scenario=='SEMANTIC_CHANGE':
        variants[1]['claims']=[dict(field='required_monthly_contribution',relation='NOT_REQUIRED',value='0.00')]
        variants[1]['explanation']='Não é necessário aporte mensal.'
    results=[]
    for adapter,allowed_explanation,variant in zip(ADAPTERS,APPROVED_EXPLANATIONS,variants):
        diagnostics=diagnose(variant,adapter=adapter,fixture=fixture,allowed_explanation=allowed_explanation)
        classes={d['failure_class'] for d in diagnostics}
        status='REJECTED' if classes & {'STRUCTURAL','FACTUAL'} else 'UNSUPPORTED' if diagnostics else 'VALIDATED'
        result=variant if not diagnostics else {'adapter':adapter, 'source':fixture.reference,
            'provenance':'FIXED_SIMULATION_TEXT_V1', 'real_inference':False, 'facts':{}, 'explanation':None}
        results.append({**result,'validation':{'status':status,'diagnostics':diagnostics,'scenario_id':scenario}})
    differences=([{'field':'explanation','kind':'FIXED_EDITORIAL_SIMULATION','offline':offline['explanation'],'online':online['explanation']}]
        if scenario=='VALID' and all(row['validation']['status']=='VALIDATED' for row in results)
        else [{'field':'validation','kind':'VALIDATION_DIFFERENCE','offline':results[0]['validation']['status'],'online':results[1]['validation']['status']}])
    return {'pilot': 'R4-G.1', 'validation_contract': 'R4-G.2', 'simulation': True, 'fixture_id': fixture.reference, 'fixture_version': fixture.version,
        'scenario_id': fixture.scenario, 'input_digest': sha256(json.dumps(fixture.facts).encode()).hexdigest(),
        'certification': 'R6.4 GoalBatchContributionPreviewService / RequiredContributionSolver; exact synthetic oracle verified',
        'source_contract': 'GOAL_BATCH_CONTRIBUTION_PREVIEW_CONTRACT.md',
        'response_scenario_id': scenario, 'available_scenarios': list(SCENARIOS), 'results': results, 'comparable_fields': list(dict(fixture.facts)),
        'differences': differences,
        'limitations': ['Dados e textos inteiramente fictícios.', 'Cenário válido: valores iguais e diferença editorial fixa. Variantes inválidas: diagnóstico sem publicação do conteúdo.',
            'Alegações estruturadas verificáveis; texto fora do vocabulário aprovado fica sem suporte. Não há análise de linguagem natural.',
            'Sem inferência real, ranking, métricas de desempenho, tokens ou custo.', 'Não avalia nem recomenda modelos reais.']}
