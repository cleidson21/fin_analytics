"""R4-G.5 test input: real service nulls, known allocations and legitimate zero.

No new formal certification or financial calculations are performed here.
"""
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
import json
from uuid import UUID

UNAVAILABLE_FIXTURE_ID = 'r4g5.r6_5.unavailable-goal.v1'
UNAVAILABLE_SCENARIOS = ('VALID','NULL_TO_ZERO','INVENTED_TIME','INVENTED_MONEY',
    'INVENTED_COMPARISON','MISSING_FIELD','INVALID_TYPE','UNSUPPORTED_CLAIM')


@lru_cache(maxsize=1)
def unavailable_goal_fixture():
    from backend.application.services.simulated_planning_comparison import CertifiedComparisonFixture, FixtureUnavailable
    from backend.application.services.simulated_redistribution_fixture import copy_available_goal_effect
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine

    goals,common,request=unavailable_goal_inputs()
    selections=tuple(GoalBatchContributionSelection(g,None if g.current_amount is None else
        PlanningGoalReadQuery.current_amount_as_initial_wealth(g)) for g in goals)
    preview=GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(selections,common,request)
    if (preview.request!=request or preview.assumptions!=common or len(preview.items)!=2 or
        tuple(item.selection.goal for item in preview.items)!=goals):raise FixtureUnavailable()
    available,missing=preview.items
    if (available.availability.value!='AVAILABLE' or available.impediment is not None or available.comparison is None or
        missing.availability.value!='UNAVAILABLE' or missing.impediment is None or missing.impediment.value!='CURRENT_AMOUNT_MISSING' or missing.comparison is not None):
        raise FixtureUnavailable()
    for entry in available.comparison.entries:
        if (entry.final_wealth,entry.total_contributions,entry.total_projected_growth,entry.final_wealth_delta,
            entry.target_achievement_result.status.value,entry.target_achievement_result.months_required,
            entry.target_achievement_result.achievement_date,entry.months_saved_or_lost)!=(
            Decimal('0'),Decimal('0'),Decimal('0'),Decimal('0'),'UNREACHABLE',None,None,None):raise FixtureUnavailable()
    facts=[('monthly_budget',format(preview.request.monthly_budget,'.2f'))]
    for summary in preview.request.summaries:
        if (summary.allocated_total,summary.unallocated_amount,summary.exceeded_amount)!=(Decimal('50'),Decimal('950'),Decimal('0')):
            raise FixtureUnavailable()
        for key in ('allocated_total','unallocated_amount','exceeded_amount'):
            facts.append((summary.scenario_id.lower()+'_'+key,format(getattr(summary,key),'.2f')))
    facts.extend((('horizon_months',str(common.resolved_horizon_months)),('as_of_date',common.as_of_date.isoformat()),
        ('expected_annual_return',str(common.expected_return_rate)),('return_type',common.return_type.value),
        ('output_mode',common.output_mode.value),('target_value_basis','NOMINAL'),('reference_scenario_id','A'),('budget_origin','ASSUMPTION')))
    effects=[]
    for index,item in enumerate(preview.items):
        goal=item.selection.goal
        allocations={s.scenario_id:format(s.allocations[index].scenario_monthly_contribution,'.2f') for s in preview.request.summaries}
        if item.comparison is not None:
            effect=copy_available_goal_effect(item,UNAVAILABLE_FIXTURE_ID)
        else:
            effect={'goal_id':str(goal.goal_id),'name':goal.name,'target_amount':format(goal.target_amount,'.2f'),
                'initial_amount':None if goal.current_amount is None else format(goal.current_amount,'.2f'),
                'source_reference':UNAVAILABLE_FIXTURE_ID,'comparison':None,'distributions':None,'difference':None}
        effect.update(availability=item.availability.value,impediment_code=None if item.impediment is None else item.impediment.value,allocations=allocations)
        effects.append(effect)
    inputs={'monthly_budget':format(request.monthly_budget,'.2f'),
        'goals':[{'reference':str(g.goal_id),'target_amount':format(g.target_amount,'.2f'),
            'current_amount':None if g.current_amount is None else format(g.current_amount,'.2f')} for g in goals],
        'allocations':{s.scenario_id:[{'goal_reference':str(a.goal_id),'contribution':format(a.scenario_monthly_contribution,'.2f')}
            for a in s.allocations] for s in request.scenarios},
        'assumptions':{'as_of_date':common.as_of_date.isoformat(),'horizon_months':common.resolved_horizon_months,
            'expected_return_rate':str(common.expected_return_rate),'return_type':'NOMINAL','output_mode':'NOMINAL','target_value_basis':'NOMINAL'}}
    text='A meta com valor atual ausente tem comparação indisponível. Suas alocações permanecem no orçamento. Na outra meta, o resultado calculado é zero e o prazo está indisponível. Nenhuma ausência foi preenchida.'
    return CertifiedComparisonFixture(UNAVAILABLE_FIXTURE_ID,'1','synthetic-r65-unavailable-and-zero',tuple(facts),
        contract='R6.5',source_contract='GOAL_BUDGET_PREVIEW_CONTRACT.md',
        evidence='tests/unit/test_goal_budget.py::test_unavailable_precedence_preserves_allocations_and_skips_engine (target=100,current=None); test_solver_states_keep_full_horizon_and_nullable_time_delta (contribution=0,target=1200,current=0)',
        money_fields=tuple(k for k,_ in facts[:7]),equal_fields=(('a_allocated_total','b_allocated_total'),('a_unallocated_amount','b_unallocated_amount'),('a_exceeded_amount','b_exceeded_amount')),
        positive_claim=('',''),explanations=(text,text+' A indisponibilidade de dados não equivale a resultado financeiro negativo.'),
        scenarios=UNAVAILABLE_SCENARIOS,inputs_json=json.dumps(inputs,sort_keys=True),goal_effects_json=json.dumps(effects,sort_keys=True),
        invariants=('A/B dentro do orçamento, incluindo as alocações da meta indisponível',
            'CURRENT_AMOUNT_MISSING implica comparison=null; nenhum Engine é chamado para essa meta',
            'Zero calculado é diferente de null; indisponibilidade legítima não rejeita o adaptador',
            'Sem nova certificação formal, dados operacionais ou preenchimento de lacunas'))


def unavailable_goal_inputs():
    """Fresh synthetic domain inputs shared with the recovery variant."""
    from backend.domain.enums.goal_status import GoalStatus
    from backend.domain.enums.goal_type import GoalType
    from backend.domains.planning.assumptions import ProjectionAssumptions, OutputMode, ReturnType
    from backend.domains.planning.facts import GoalPlanningFact
    from backend.domains.planning.goal_budget import GoalBudgetAllocation, GoalBudgetRequest, GoalBudgetScenario

    # Existing domain cases: contribution=0/target=1200/current=0 => UNREACHABLE;
    # target=100/current=None => CURRENT_AMOUNT_MISSING, comparison=None.
    goals=tuple(GoalPlanningFact(goal_id=UUID(int=i),user_id=UUID(int=901),
        name=name,description=None,goal_type=GoalType.WEALTH_TARGET,status=GoalStatus.ACTIVE,
        target_amount=Decimal(target),current_amount=current,target_date=date(2030,1,1),
        goal_planned_monthly_contribution=None,priority=i,linked_account_id=None,
        created_at=datetime(2026,1,1),updated_at=datetime(2026,10,28))
        for i,name,target,current in ((1,'Meta fictícia com zero calculado','1200.00',Decimal('0.00')),
            (2,'Meta fictícia com valor atual ausente','100.00',None)))
    common=ProjectionAssumptions(as_of_date=date(2026,10,28),scenario_monthly_contribution=Decimal('0'),
        expected_return_rate=Decimal('0'),return_type=ReturnType.NOMINAL,output_mode=OutputMode.NOMINAL,horizon_months=12)
    request=GoalBudgetRequest(tuple(g.goal_id for g in goals),Decimal('1000.00'),tuple(
        GoalBudgetScenario(s,tuple(GoalBudgetAllocation(g.goal_id,Decimal(amount))
            for g,amount in zip(goals,('0.00','50.00')))) for s in ('A','B')))
    return goals, common, request
