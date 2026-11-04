"""Fixed R4-G.4 test input; copies effects from the unchanged R6.5 service.

No financial formulas, storage, provider, permits or formal certification.
"""
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
import json
from uuid import UUID

REDISTRIBUTION_FIXTURE_ID = 'r4g4.r6_5.redistribution-effects.v1'
EFFECT_SCENARIOS = ('DISTRIBUTION_SWAP', 'DELTA_MISMATCH', 'INVENTED_TIME')


@lru_cache(maxsize=1)
def redistribution_fixture():
    from backend.application.services.simulated_planning_comparison import CertifiedComparisonFixture, FixtureUnavailable, SCENARIOS
    from backend.domain.enums.goal_status import GoalStatus
    from backend.domain.enums.goal_type import GoalType
    from backend.domains.planning.assumptions import ProjectionAssumptions, OutputMode, ReturnType
    from backend.domains.planning.facts import GoalPlanningFact
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.goal_budget import GoalBudgetAllocation, GoalBudgetRequest, GoalBudgetScenario, GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine

    # Exact inputs of test_redistribution_calls_certified_engine_once_per_goal_with_same_fact.
    goals = tuple(GoalPlanningFact(
        goal_id=UUID(int=i), user_id=UUID(int=901), name=f'Meta fictícia {i}',
        description=None, goal_type=GoalType.WEALTH_TARGET, status=GoalStatus.ACTIVE,
        target_amount=Decimal(target), current_amount=Decimal('0.00'), target_date=date(2030,1,1),
        goal_planned_monthly_contribution=Decimal('999'), priority=i, linked_account_id=None,
        created_at=datetime(2026,1,1), updated_at=datetime(2026,10,28),
    ) for i,target in ((2,'600.00'),(1,'1200.00')))
    common = ProjectionAssumptions(as_of_date=date(2026,10,28), scenario_monthly_contribution=Decimal('0'),
        expected_return_rate=Decimal('0'), return_type=ReturnType.NOMINAL, output_mode=OutputMode.NOMINAL, horizon_months=12)
    request = GoalBudgetRequest(tuple(g.goal_id for g in goals), Decimal('1000.00'), tuple(
        GoalBudgetScenario(s,tuple(GoalBudgetAllocation(g.goal_id,Decimal(amount)) for g,amount in zip(goals,amounts)))
        for s,amounts in (('A',('50.00','100.00')),('B',('100.00','50.00')))
    ))
    preview = GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(tuple(
        GoalBatchContributionSelection(g,PlanningGoalReadQuery.current_amount_as_initial_wealth(g)) for g in goals
    ), common, request)
    if (preview.request != request or preview.assumptions != common or len(preview.items)!=2 or
        any(item.comparison is None for item in preview.items) or
        tuple(item.selection.goal for item in preview.items)!=goals):
        raise FixtureUnavailable()
    first,second = (item.comparison.entries for item in preview.items)
    # Existing independent assertions, not a new projection/delta formula.
    if (first[1].final_wealth_delta,first[1].total_contributions_delta,first[1].total_projected_growth_delta,
        first[1].months_saved_or_lost,second[1].final_wealth_delta,second[1].months_saved_or_lost) != (
        Decimal('600.00'),Decimal('600.00'),Decimal('0.00'),6,Decimal('-600.00'),None):
        raise FixtureUnavailable()
    facts=[('monthly_budget',format(preview.request.monthly_budget,'.2f'))]
    for summary in preview.request.summaries:
        if (summary.allocated_total,summary.unallocated_amount,summary.exceeded_amount)!=(Decimal('150'),Decimal('850'),Decimal('0')):
            raise FixtureUnavailable()
        for field in ('allocated_total','unallocated_amount','exceeded_amount'):
            facts.append((summary.scenario_id.lower()+'_'+field,format(getattr(summary,field),'.2f')))
    facts.extend((('horizon_months',str(common.resolved_horizon_months)),('as_of_date',common.as_of_date.isoformat()),
        ('expected_annual_return',str(common.expected_return_rate)),('return_type',common.return_type.value),
        ('output_mode',common.output_mode.value),('target_value_basis','NOMINAL'),('reference_scenario_id','A'),('budget_origin','ASSUMPTION')))
    effects=[copy_available_goal_effect(item, REDISTRIBUTION_FIXTURE_ID) for item in preview.items]
    inputs={'monthly_budget':format(request.monthly_budget,'.2f'),
        'goals':[{'reference':str(g.goal_id),'target_amount':format(g.target_amount,'.2f'),'current_amount':format(g.current_amount,'.2f')} for g in goals],
        'allocations':{s.scenario_id:[{'goal_reference':str(a.goal_id),'contribution':format(a.scenario_monthly_contribution,'.2f')} for a in s.allocations] for s in request.scenarios},
        'assumptions':{'as_of_date':common.as_of_date.isoformat(),'horizon_months':common.resolved_horizon_months,'expected_return_rate':str(common.expected_return_rate),
            'return_type':'NOMINAL','output_mode':'NOMINAL','target_value_basis':'NOMINAL'}}
    claim='goal_effects[0].difference.final_wealth_delta'
    text='As distribuições fictícias A e B realocam os mesmos aportes totais entre duas metas. Os efeitos por meta e as diferenças são fornecidos pelo serviço R6.5. A é referência de comparação, sem recomendação de escolha.'
    return CertifiedComparisonFixture(REDISTRIBUTION_FIXTURE_ID,'1','synthetic-r65-redistribution-two-goals',tuple(facts),
        contract='R6.5',source_contract='GOAL_BUDGET_PREVIEW_CONTRACT.md',
        evidence='tests/unit/test_goal_budget.py::test_redistribution_calls_certified_engine_once_per_goal_with_same_fact',
        money_fields=tuple(k for k,_ in facts[:7]),
        equal_fields=(('a_allocated_total','b_allocated_total'),('a_unallocated_amount','b_unallocated_amount'),('a_exceeded_amount','b_exceeded_amount')),
        positive_claim=(claim,'NO_DIFFERENCE'), contradiction=('goal_effects[0].distributions.B.final_wealth','1300.00'),
        explanations=(text,text+' As premissas são nominais e hipotéticas, sem rendimento garantido.'),
        scenarios=SCENARIOS+('UNEQUAL_TOTALS',)+EFFECT_SCENARIOS,inputs_json=json.dumps(inputs,sort_keys=True),
        invariants=('D1: mesmo total alocado em A e B; distribuições diferentes por meta',
            'D2: modalidade nominal e premissas compartilhadas','D3: orçamento é hipótese, sem certificação de capacidade de pagamento',
            'Deltas B menos A e prazos copiados do Engine; ausência de prazo permanece nula; sem soma de patrimônio entre metas'),
        goal_effects_json=json.dumps(effects,sort_keys=True))


def copy_available_goal_effect(item, reference):
    """Copy an available R6.5 item; no financial arithmetic or default values."""
    from backend.application.services.simulated_planning_comparison import FixtureUnavailable
    comparison=item.comparison
    if tuple(e.scenario_id for e in comparison.entries)!=('A','B') or comparison.reference_scenario_id!='A':
        raise FixtureUnavailable()
    distributions={}
    for entry in comparison.entries:
        achievement=entry.target_achievement_result
        if achievement is None:
            raise FixtureUnavailable()
        distributions[entry.scenario_id]={
            'contribution':format(entry.assumptions.scenario_monthly_contribution,'.2f'),
            'final_wealth':format(entry.final_wealth,'.2f'), 'total_contributions':format(entry.total_contributions,'.2f'),
            'total_projected_growth':format(entry.total_projected_growth,'.2f'),
            'target_status':achievement.status.value,
            'months_required':None if achievement.months_required is None else str(achievement.months_required),
            'achievement_date':None if achievement.achievement_date is None else achievement.achievement_date.isoformat(),
        }
    b=comparison.entries[1]
    return {'goal_id':str(item.selection.goal.goal_id),'name':item.selection.goal.name,
        'target_amount':format(item.selection.goal.target_amount,'.2f'), 'initial_amount':format(item.selection.goal.current_amount,'.2f'),
        'source_reference':reference,'distributions':distributions,
        'difference':{'final_wealth_delta':format(b.final_wealth_delta,'.2f'),
            'total_contributions_delta':format(b.total_contributions_delta,'.2f'),
            'total_projected_growth_delta':format(b.total_projected_growth_delta,'.2f'),
            'months_saved_or_lost':None if b.months_saved_or_lost is None else str(b.months_saved_or_lost)}}
