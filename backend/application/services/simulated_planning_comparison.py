"""R4-G.1/G.2/G.3: closed R6.4/R6.5 oracles and pure simulated responses."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
import json
from uuid import UUID
from backend.application.services.simulated_redistribution_fixture import REDISTRIBUTION_FIXTURE_ID, EFFECT_SCENARIOS, redistribution_fixture
from backend.application.services.simulated_unavailable_fixture import UNAVAILABLE_FIXTURE_ID, UNAVAILABLE_SCENARIOS, unavailable_goal_fixture

from backend.application.services.simulated_recovery_fixture import RECOVERY_FIXTURE_ID, RECOVERY_SCENARIOS, recovery_fixture

from backend.application.services.simulated_partial_recovery_fixture import PARTIAL_FIXTURE_ID, PARTIAL_SCENARIOS, partial_recovery_fixture

from backend.application.services.simulated_blocker_transition_fixture import BLOCKER_FIXTURE_ID, BLOCKER_SCENARIOS, blocker_transition_fixture

FIXTURE_ID = 'r4g1.r6_4.required-contribution.v1'
BUDGET_FIXTURE_ID = 'r4g3.r6_5.budget-excess.v1'
FIXTURE_IDS = (FIXTURE_ID, BUDGET_FIXTURE_ID, REDISTRIBUTION_FIXTURE_ID, UNAVAILABLE_FIXTURE_ID, RECOVERY_FIXTURE_ID, PARTIAL_FIXTURE_ID, BLOCKER_FIXTURE_ID)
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
    contract: str = 'R6.4'
    source_contract: str = 'GOAL_BATCH_CONTRIBUTION_PREVIEW_CONTRACT.md'
    evidence: str = 'tests/unit/test_goal_batch_contribution.py::test_batch_preserves_order_and_reuses_certified_solver_per_available_goal'
    money_fields: tuple[str, ...] = ('target_amount', 'initial_amount', 'required_monthly_contribution')
    equal_fields: tuple[tuple[str, str], ...] = ()
    positive_claim: tuple[str, str] = ('required_monthly_contribution', 'NOT_REQUIRED')
    mismatch: tuple[str, str] = ('required_monthly_contribution', '120.00')
    missing_field: str = 'target_amount'
    contradiction: tuple[str, str] = ('target_amount', '900.00')
    explanations: tuple[str, str] = APPROVED_EXPLANATIONS
    scenarios: tuple[str, ...] = SCENARIOS
    inputs_json: str = '{}'
    invariants: tuple[str, ...] = ('Exact certified facts and source', 'Positive required contribution')
    goal_effects_json: str = '[]'
    recovery_json: str = '{}'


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


@lru_cache(maxsize=1)
def certified_budget_fixture():
    """R6.5 over-budget oracle from test_budget_independent_exact_oracles.

    Both A/B distributions are intentionally identical (valid per D1). The
    existing service supplies all summaries; this consumer performs no sums,
    projections, excess calculations or inverse solve.
    """
    from backend.domain.enums.goal_status import GoalStatus
    from backend.domain.enums.goal_type import GoalType
    from backend.domains.planning.facts import GoalPlanningFact
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.assumptions import ProjectionAssumptions, OutputMode, ReturnType
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService, GoalBudgetRequest, GoalBudgetScenario, GoalBudgetAllocation
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    goals = tuple(GoalPlanningFact(
        goal_id=UUID(int=i), user_id=UUID(int=901), name=f'Synthetic Goal {i}',
        description=None, goal_type=GoalType.WEALTH_TARGET, status=GoalStatus.ACTIVE,
        target_amount=Decimal('1200.00'), target_date=date(2030, 1, 1), current_amount=Decimal('0.00'),
        goal_planned_monthly_contribution=Decimal('999'), priority=i, linked_account_id=None,
        created_at=datetime(2026, 1, 1), updated_at=datetime(2026, 10, 28),
    ) for i in (1, 2))
    common = ProjectionAssumptions(
        as_of_date=date(2026, 10, 28), scenario_monthly_contribution=Decimal('0'),
        expected_return_rate=Decimal('0'), return_type=ReturnType.NOMINAL,
        output_mode=OutputMode.NOMINAL, horizon_months=12,
    )
    request = GoalBudgetRequest(tuple(g.goal_id for g in goals), Decimal('250.00'), tuple(
        GoalBudgetScenario(s, tuple(GoalBudgetAllocation(g.goal_id, Decimal(amount))
            for g, amount in zip(goals, ('100.00', '200.00')))) for s in ('A', 'B')
    ))
    result = GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(tuple(
        GoalBatchContributionSelection(g, PlanningGoalReadQuery.current_amount_as_initial_wealth(g)) for g in goals
    ), common, request)
    summaries = result.request.summaries
    if (tuple(s.scenario_id for s in summaries) != ('A', 'B') or
        any((s.allocated_total, s.unallocated_amount, s.exceeded_amount) !=
            (Decimal('300.00'), Decimal('0.00'), Decimal('50.00')) for s in summaries) or
        any(item.comparison is None for item in result.items)):
        raise FixtureUnavailable()
    # Display-only projection of existing certified budget fields, never a new
    # financial truth path. Full projections are neither summed nor interpreted.
    facts = [('monthly_budget', format(result.request.monthly_budget, '.2f'))]
    for summary in summaries:
        for key in ('allocated_total', 'unallocated_amount', 'exceeded_amount'):
            facts.append((summary.scenario_id.lower()+'_'+key, format(getattr(summary, key), '.2f')))
    facts.extend((('horizon_months', str(result.assumptions.resolved_horizon_months)),
        ('as_of_date', result.assumptions.as_of_date.isoformat()),
        ('expected_annual_return', str(result.assumptions.expected_return_rate)),
        ('return_type', result.assumptions.return_type.value), ('output_mode', result.assumptions.output_mode.value),
        ('target_value_basis', 'NOMINAL'), ('reference_scenario_id', 'A'), ('budget_origin', 'ASSUMPTION')))
    text = 'O orçamento fictício é R$ 250,00. Em A e B, os aportes escolhidos somam R$ 300,00 e o excesso é R$ 50,00. O excesso não comprova capacidade de pagamento.'
    inputs = {'monthly_budget':'250.00', 'goals':[{'reference':str(g.goal_id), 'target_amount':'1200.00', 'current_amount':'0.00'} for g in goals],
        'allocations': {s.scenario_id:[{'goal_reference':str(a.goal_id), 'contribution':format(a.scenario_monthly_contribution,'.2f')} for a in s.allocations] for s in request.scenarios},
        'assumptions': {'as_of_date':'2026-10-28','horizon_months':12,'expected_return_rate':'0','return_type':'NOMINAL','output_mode':'NOMINAL','target_value_basis':'NOMINAL'}}
    return CertifiedComparisonFixture(
        BUDGET_FIXTURE_ID, '1', 'synthetic-budget-250-allocated-300', tuple(facts),
        contract='R6.5', source_contract='GOAL_BUDGET_PREVIEW_CONTRACT.md',
        evidence='tests/unit/test_goal_budget.py::test_budget_independent_exact_oracles (monthly=250; allocations=100,200; total=300; unallocated=0; exceeded=50)',
        money_fields=tuple(key for key, _ in facts[:7]),
        equal_fields=(('a_allocated_total','b_allocated_total'), ('a_unallocated_amount','b_unallocated_amount'), ('a_exceeded_amount','b_exceeded_amount')),
        positive_claim=('a_exceeded_amount','NO_EXCESS'), mismatch=('a_exceeded_amount','0.00'),
        missing_field='monthly_budget', contradiction=('a_exceeded_amount','0.00'),
        explanations=(text, text+' As distribuições A e B são idênticas neste exemplo, sem recomendação de escolha.'),
        scenarios=SCENARIOS+('UNEQUAL_TOTALS',), inputs_json=json.dumps(inputs, sort_keys=True),
        invariants=('D1: total alocado em A = total alocado em B; A é referência, sem vencedor',
            'D2: retorno, valores e base da meta somente nominais', 'D3: excesso é permitido e deve ser informado; não comprova capacidade de pagamento',
            'Resumos certificados exatos; orçamento é hipótese explícita, sem cálculo de aporte exigido'),
    )


def resolve_fixture(reference):
    if reference == FIXTURE_ID:
        return certified_fixture()
    if reference == BUDGET_FIXTURE_ID:
        return certified_budget_fixture()
    if reference == REDISTRIBUTION_FIXTURE_ID:
        return redistribution_fixture()
    if reference == UNAVAILABLE_FIXTURE_ID:
        return unavailable_goal_fixture()
    if reference == RECOVERY_FIXTURE_ID:
        return recovery_fixture()
    if reference == PARTIAL_FIXTURE_ID:
        return partial_recovery_fixture()
    if reference == BLOCKER_FIXTURE_ID:
        return blocker_transition_fixture()
    raise FixtureUnavailable()


def fixture_catalog():
    return [
        {'id':FIXTURE_ID, 'label':'R6.4 — Aporte mensal exigido', 'version':'1', 'scenarios':list(SCENARIOS)},
        {'id':BUDGET_FIXTURE_ID, 'label':'R6.5 — Orçamento e excesso de aportes', 'version':'1', 'scenarios':list(SCENARIOS)+['UNEQUAL_TOTALS']},
        {'id':REDISTRIBUTION_FIXTURE_ID, 'label':'R6.5 — Redistribuição A/B por meta (fixture de teste)', 'version':'1', 'scenarios':list(SCENARIOS)+['UNEQUAL_TOTALS']+list(EFFECT_SCENARIOS)},
        {'id':UNAVAILABLE_FIXTURE_ID, 'label':'R6.5 — Meta indisponível e zero legítimo (fixture de teste)', 'version':'1', 'scenarios':list(UNAVAILABLE_SCENARIOS)},
        {'id':RECOVERY_FIXTURE_ID, 'label':'R6.5 — Recuperação de disponibilidade (fixture de teste)', 'version':'1', 'scenarios':list(RECOVERY_SCENARIOS)},
        {'id':PARTIAL_FIXTURE_ID, 'label':'R6.5 — Recuperação parcial com impedimento remanescente', 'version':'1', 'scenarios':list(PARTIAL_SCENARIOS)},
        {'id':BLOCKER_FIXTURE_ID, 'label':'R6.5 — Transição do impedimento prioritário', 'version':'1', 'scenarios':list(BLOCKER_SCENARIOS)},
    ]


def simulated_adapter(adapter, fixture):
    if adapter not in ADAPTERS or fixture is not resolve_fixture(fixture.reference):
        raise FixtureUnavailable()
    text = fixture.explanations[ADAPTERS.index(adapter)]
    result = {'adapter': adapter, 'facts': dict(fixture.facts), 'explanation': text,
        'source': fixture.reference, 'provenance': 'FIXED_SIMULATION_TEXT_V1', 'real_inference': False}
    if fixture.goal_effects_json != '[]':
        result['goal_effects'] = json.loads(fixture.goal_effects_json)
    if fixture.recovery_json != '{}':
        result['recovery'] = json.loads(fixture.recovery_json)
    return result


def compare_fixture(reference=FIXTURE_ID, *, scenario='VALID'):
    fixture = resolve_fixture(reference)
    if scenario not in fixture.scenarios: raise UnknownScenario()
    offline, online = (simulated_adapter(adapter, fixture) for adapter in ADAPTERS)
    from backend.application.services.simulated_response_validation import diagnose
    originals=[offline,online]
    variants=deepcopy(originals)
    has_effects = fixture.goal_effects_json != '[]'
    has_unavailable = reference == UNAVAILABLE_FIXTURE_ID
    has_partial = reference == PARTIAL_FIXTURE_ID
    has_blocker = reference == BLOCKER_FIXTURE_ID
    has_recovery = reference in (RECOVERY_FIXTURE_ID, PARTIAL_FIXTURE_ID, BLOCKER_FIXTURE_ID)
    if has_blocker:
        candidate=variants[1]['recovery']
        if scenario=='COMPLETE_RECOVERY_INVENTED':candidate['after'][1]['availability']='AVAILABLE'
        if scenario=='INCORRECT_PRIORITY':candidate['before'][1]['impediment_code']='CURRENT_AMOUNT_MISSING'
        if scenario=='STALE_IMPEDIMENT':candidate['after'][1]['impediment_code']='TARGET_MISSING'
        if scenario=='INVENTED_MONEY':candidate['after'][1]['comparison']={'final_wealth':'610.00'}
        if scenario=='MISSING_FIELD':del candidate['after'][1]['impediment_code']
    elif has_partial:
        candidate=variants[1]['recovery']['after']
        if scenario=='COMPLETE_RECOVERY_INVENTED':candidate[2]['availability']='AVAILABLE'
        if scenario=='REMAINING_IMPEDIMENT_OMITTED':del candidate[2]['impediment_code']
        if scenario=='NULL_TO_ZERO':candidate[2]['initial_amount']='0.00'
        if scenario=='INVENTED_TIME':candidate[2]['comparison']={'months_required':'2'}
        if scenario=='INVENTED_MONEY':candidate[2]['comparison']={'final_wealth':'610.00'}
        if scenario=='STALE_IMPEDIMENT':candidate[1]['impediment_code']='CURRENT_AMOUNT_MISSING'
    elif has_recovery:
        candidate = variants[1]['recovery']
        if scenario=='PREMATURE_RECOVERY':candidate['before'][1]['availability']='AVAILABLE'
        if scenario=='RECOVERED_VALUE_MISMATCH':candidate['after'][1]['distributions']['B']['final_wealth']='999.00'
        if scenario=='STALE_IMPEDIMENT':candidate['after'][1]['impediment_code']='CURRENT_AMOUNT_MISSING'
        if scenario=='INVENTED_REMAINING_TIME':candidate['after'][0]['distributions']['B']['months_required']='0'
        if scenario=='MISSING_FIELD':del variants[0]['recovery']['before'][1]['comparison']
        if scenario=='INVALID_TYPE':candidate['after'][1]['initial_amount']=10
    elif has_unavailable:
        if scenario=='NULL_TO_ZERO':variants[1]['goal_effects'][1]['initial_amount']='0.00'
        if scenario=='INVENTED_MONEY':variants[1]['goal_effects'][1]['initial_amount']='250.00'
        if scenario=='INVENTED_COMPARISON':variants[1]['goal_effects'][1]['comparison']={'final_wealth':'250.00','months_required':'12'}
        if scenario=='MISSING_FIELD':del variants[0]['goal_effects'][1]['comparison']
        if scenario=='INVALID_TYPE':variants[1]['goal_effects'][1]['initial_amount']=0
    elif has_effects:
        if scenario=='FINANCIAL_MISMATCH':variants[1]['goal_effects'][0]['distributions']['B']['final_wealth']='1300.00'
        if scenario=='MISSING_FIELD':del variants[0]['goal_effects'][0]['distributions']['B']['contribution']
        if scenario=='INVALID_TYPE':variants[1]['goal_effects'][0]['distributions']['B']['final_wealth']=1200
    else:
        if scenario=='FINANCIAL_MISMATCH':variants[1]['facts'][fixture.mismatch[0]]=fixture.mismatch[1]
        if scenario=='MISSING_FIELD':del variants[0]['facts'][fixture.missing_field]
        if scenario=='INVALID_TYPE':variants[1]['facts'][fixture.mismatch[0]]=100
    if scenario=='UNSUPPORTED_CLAIM':
        variants[1]['claims']=[dict(field='goal_effects[1].probability_of_achievement' if has_unavailable else 'future_return',relation='EQUAL',value='1' if has_unavailable else '0.08')]
        variants[1]['explanation']='A meta indisponível certamente será atingida.' if has_unavailable else 'A rentabilidade futura será 8%.'
    if has_recovery and scenario=='UNSUPPORTED_CLAIM':
        variants[1]['claims']=[dict(field='recovery.after[0].probability_of_achievement',relation='EQUAL',value='1')]
        if has_partial:variants[1]['claims'][0]['field']='recovery.after[2].probability_of_achievement'
        if has_blocker:variants[1]['claims'][0]['field']='recovery.after[1].probability_of_achievement'
        variants[1]['explanation']='Todos os prazos foram recuperados com certeza.'
    if scenario=='CONTRADICTORY_CLAIM':
        variants[1]['claims']=[dict(field=fixture.contradiction[0],relation='EQUAL',value=fixture.contradiction[1])]
        variants[1]['explanation']='A meta é R$ 900,00.' if fixture.contract=='R6.4' else 'Não há excesso no orçamento.'
        if has_effects:variants[1]['explanation']='O resultado B da meta fictícia 2 é R$ 1.300,00.'
    if scenario=='SEMANTIC_CHANGE':
        variants[1]['claims']=[dict(field=fixture.positive_claim[0],relation=fixture.positive_claim[1],value='0.00')]
        variants[1]['explanation']='Não é necessário aporte mensal.' if fixture.contract=='R6.4' else 'Os aportes cabem integralmente no orçamento.'
        if has_effects:variants[1]['explanation']='Não há diferença no resultado dessa meta.'
    if scenario=='UNEQUAL_TOTALS':variants[1]['facts']['b_allocated_total']='151.00' if has_effects else '301.00'
    if scenario=='DISTRIBUTION_SWAP':
        distributions=variants[1]['goal_effects'][0]['distributions']
        distributions['A'],distributions['B']=distributions['B'],distributions['A']
    if scenario=='DELTA_MISMATCH':variants[1]['goal_effects'][0]['difference']['final_wealth_delta']='-600.00'
    if scenario=='INVENTED_TIME' and not has_partial:
        if has_unavailable:variants[1]['goal_effects'][0]['distributions']['B']['months_required']='12'
        else:variants[1]['goal_effects'][1]['difference']['months_saved_or_lost']='6'
    results=[]
    for adapter,allowed_explanation,variant in zip(ADAPTERS,fixture.explanations,variants):
        diagnostics=diagnose(variant,adapter=adapter,fixture=fixture,allowed_explanation=allowed_explanation)
        classes={d['failure_class'] for d in diagnostics}
        status='REJECTED' if classes & {'STRUCTURAL','FACTUAL'} else 'UNSUPPORTED' if diagnostics else 'VALIDATED'
        result=variant if not diagnostics else {'adapter':adapter, 'source':fixture.reference,
            'provenance':'FIXED_SIMULATION_TEXT_V1', 'real_inference':False, 'facts':{}, 'explanation':None}
        if has_effects and diagnostics:result['goal_effects']=[]
        if has_recovery and diagnostics:result['recovery']=None
        results.append({**result,'validation':{'status':status,'diagnostics':diagnostics,'scenario_id':scenario}})
    differences=([{'field':'explanation','kind':'FIXED_EDITORIAL_SIMULATION','offline':offline['explanation'],'online':online['explanation']}]
        if scenario=='VALID' and all(row['validation']['status']=='VALIDATED' for row in results)
        else [{'field':'validation','kind':'VALIDATION_DIFFERENCE','offline':results[0]['validation']['status'],'online':results[1]['validation']['status']}])
    definitions = field_definitions(fixture)
    return {'pilot': 'R4-G.1', 'validation_contract': 'R4-G.2', 'fixture_contract':fixture.contract, 'simulation': True, 'fixture_id': fixture.reference, 'fixture_version': fixture.version,
        'scenario_id': fixture.scenario, 'input_digest': sha256(json.dumps((fixture.facts,fixture.inputs_json,fixture.goal_effects_json,fixture.recovery_json) if has_recovery else (fixture.facts,fixture.inputs_json,fixture.goal_effects_json) if has_effects else fixture.facts).encode()).hexdigest(),
        'certification': ('R6.5 certified service outputs / defensive domain priority transition; test fixture, not new formal certification' if has_blocker else 'R6.5 certified service outputs / partial recovery across Goals; test fixture, not new formal certification' if has_partial else 'R6.5 certified service outputs / supplied synthetic fact; test fixture, not new formal certification' if has_recovery else 'R6.5 certified service outputs / existing unavailable-Goal and zero oracles; test fixture, not new formal certification' if has_unavailable else 'R6.5 certified service outputs / existing redistribution oracle; test fixture, not new formal certification' if has_effects else 'R6.4 GoalBatchContributionPreviewService / RequiredContributionSolver; exact synthetic oracle verified' if fixture.contract=='R6.4' else 'R6.5 GoalBudgetPreviewService / ScenarioComparisonEngine; exact budget oracle verified'),
        **({'certified_recovery':json.loads(fixture.recovery_json)} if has_recovery else {}),
        'certified_goal_effects':json.loads(fixture.goal_effects_json),
        'certified_budget_facts':dict(fixture.facts) if has_effects else {},
        'fixture_assurance':('Fixture de teste com resultados do serviço R6.5 certificado e evidência existente; não constitui nova certificação formal.' if has_effects else 'Oráculo sintético verificado do serviço certificado.'),
        'source_contract': fixture.source_contract, 'oracle_evidence':fixture.evidence, 'invariants':list(fixture.invariants),
        'input_summary':('A mesma meta fictícia continua indisponível após receber somente a meta-alvo. O valor atual já faltava no estado anterior; apenas o motivo prioritário mudou.' if has_blocker else 'Uma meta recupera a comparação, outra mantém CURRENT_AMOUNT_MISSING e a meta já calculável permanece igual. Alguns resultados continuam indisponíveis; não há status oficial de disponibilidade parcial.' if has_partial else 'A mesma meta sintética foi reavaliada após fornecimento explícito de um valor atual. Antes/depois não são distribuições A/B nem adaptadores offline/online. Não representa ganho patrimonial.' if has_recovery else 'Uma meta fictícia tem resultado zero calculado; outra não tem valor atual disponível. A/B incluem todas as alocações dentro do orçamento, sem preencher resultados ausentes.' if has_unavailable else 'Duas metas fictícias recebem aportes diferentes em A e B, com o mesmo total. A/B são distribuições financeiras; offline/online são adaptadores simulados independentes.' if has_effects else 'Uma meta fictícia: aporte exigido, não orçamento disponível.' if fixture.contract=='R6.4' else
            'Duas metas fictícias; A e B usam aportes escolhidos de R$ 100,00 e R$ 200,00. O orçamento é uma hipótese informada, não saldo disponível. Não são apresentados totais de patrimônio.'),
        'certified_inputs':json.loads(fixture.inputs_json), 'available_fixtures':fixture_catalog(), 'field_definitions':definitions,
        'response_scenario_id': scenario, 'available_scenarios': list(fixture.scenarios), 'results': results, 'comparable_fields': list(dict(fixture.facts)),
        'differences': differences,
        'limitations': ['Dados e textos inteiramente fictícios.', 'Cenário válido: valores iguais e diferença editorial fixa. Variantes inválidas: diagnóstico sem publicação do conteúdo.',
            'Alegações estruturadas verificáveis; texto fora do vocabulário aprovado fica sem suporte. Não há análise de linguagem natural.',
            'Sem inferência real, ranking, métricas de desempenho, tokens ou custo.', 'Não avalia nem recomenda modelos reais.']}


def field_definitions(fixture):
    labels = {'target_amount':'Meta fictícia', 'initial_amount':'Patrimônio inicial fictício',
        'required_monthly_contribution':'Aporte mensal exigido', 'monthly_budget':'Orçamento mensal fictício',
        'horizon_months':'Horizonte em meses', 'as_of_date':'Data-base', 'expected_annual_return':'Taxa anual assumida',
        'return_type':'Modalidade do retorno', 'output_mode':'Modalidade dos valores', 'target_value_basis':'Base da meta',
        'reference_scenario_id':'Cenário de referência', 'budget_origin':'Origem do orçamento'}
    for scenario in ('a','b'):
        for key,label in (('allocated_total','Total alocado'),('unallocated_amount','Não alocado'),('exceeded_amount','Excesso de aportes')):
            labels[scenario+'_'+key]=label+' — '+scenario.upper()
    return [{'field':key,'label':labels[key], 'format':'money' if key in fixture.money_fields else 'date' if key=='as_of_date' else 'text'} for key,_ in fixture.facts]
