"""R4-G.7: partial recovery across Goals, one actual impediment per Goal."""
from dataclasses import replace
from decimal import Decimal
from functools import lru_cache
import json
from uuid import UUID

PARTIAL_FIXTURE_ID = 'r4g7.r6_5.partial-recovery.v1'
PARTIAL_SCENARIOS = ('VALID', 'COMPLETE_RECOVERY_INVENTED', 'REMAINING_IMPEDIMENT_OMITTED',
    'NULL_TO_ZERO', 'INVENTED_TIME', 'INVENTED_MONEY', 'STALE_IMPEDIMENT', 'UNSUPPORTED_CLAIM')


@lru_cache(maxsize=1)
def partial_recovery_fixture():
    from backend.application.services.simulated_planning_comparison import FixtureUnavailable
    from backend.application.services.simulated_unavailable_fixture import unavailable_goal_fixture, unavailable_goal_inputs
    from backend.application.services.simulated_redistribution_fixture import copy_available_goal_effect
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService, GoalBudgetAllocation
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine

    base = unavailable_goal_fixture()
    original_goals, common, original_request = unavailable_goal_inputs()
    remaining = replace(original_goals[1], goal_id=UUID(int=3), priority=3,
        name='Meta fictícia ainda sem valor atual')
    goals = original_goals + (remaining,)
    request = replace(original_request, goal_ids=tuple(g.goal_id for g in goals), scenarios=tuple(
        replace(s, allocations=s.allocations + (GoalBudgetAllocation(remaining.goal_id, Decimal('0.00')),))
        for s in original_request.scenarios))

    def preview(items):
        selections=tuple(GoalBatchContributionSelection(g, None if g.current_amount is None else
            PlanningGoalReadQuery.current_amount_as_initial_wealth(g)) for g in items)
        result=GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(selections, common, request)
        if (result.request!=request or result.assumptions!=common or
            tuple(i.selection.goal for i in result.items)!=items):raise FixtureUnavailable()
        effects=[]
        for index,item in enumerate(result.items):
            goal=item.selection.goal
            if item.comparison is not None:
                if item.availability.value!='AVAILABLE' or item.impediment is not None:raise FixtureUnavailable()
                effect=copy_available_goal_effect(item, PARTIAL_FIXTURE_ID)
            else:
                if item.availability.value!='UNAVAILABLE' or item.impediment is None:raise FixtureUnavailable()
                effect={'goal_id':str(goal.goal_id),'name':goal.name,'target_amount':format(goal.target_amount,'.2f'),
                    'initial_amount':None if goal.current_amount is None else format(goal.current_amount,'.2f'),
                    'source_reference':PARTIAL_FIXTURE_ID,'comparison':None,'distributions':None,'difference':None}
            effect.update(availability=item.availability.value,impediment_code=None if item.impediment is None else item.impediment.value,
                allocations={s.scenario_id:format(s.allocations[index].scenario_monthly_contribution,'.2f') for s in result.request.summaries})
            effects.append(effect)
        for summary in result.request.summaries:
            for key in ('allocated_total','unallocated_amount','exceeded_amount'):
                if format(getattr(summary,key),'.2f')!=dict(base.facts)[summary.scenario_id.lower()+'_'+key]:raise FixtureUnavailable()
        return effects

    before=preview(goals)
    after_goals=(goals[0],replace(goals[1],current_amount=Decimal('10.00')),goals[2])
    after=preview(after_goals)
    if (before[1]['impediment_code']!='CURRENT_AMOUNT_MISSING' or after[1]['availability']!='AVAILABLE' or
        after[1]['impediment_code'] is not None or before[0]!=after[0] or before[2]!=after[2] or
        after[2]['impediment_code']!='CURRENT_AMOUNT_MISSING' or after[2]['comparison'] is not None):raise FixtureUnavailable()
    inputs=json.loads(base.inputs_json)
    inputs['goals'].append({'reference':str(remaining.goal_id),'target_amount':'100.00','current_amount':None})
    for s in request.scenarios:
        inputs['allocations'][s.scenario_id].append({'goal_reference':str(remaining.goal_id),'contribution':'0.00'})
    recovery={'before_fixture':PARTIAL_FIXTURE_ID,'after_fixture':PARTIAL_FIXTURE_ID,
        'supplied_fact':{'goal_id':str(goals[1].goal_id),'field':'current_amount','previous':None,'value':'10.00','origin':'SYNTHETIC_DECLARED'},
        'before':before,'after':after}
    text='Uma meta recebeu um valor atual sintético e foi reavaliada pelo serviço R6.5. Outra meta continua sem valor atual, com comparação indisponível. A meta anteriormente calculável e o orçamento foram preservados. Alguns resultados continuam indisponíveis; completar informação não representa ganho patrimonial.'
    return replace(base,reference=PARTIAL_FIXTURE_ID,scenario='synthetic-r65-partial-recovery',
        inputs_json=json.dumps({'before':inputs,'after':dict(inputs,goals=[dict(g,current_amount='10.00') if g['reference']==str(goals[1].goal_id) else g for g in inputs['goals']])},sort_keys=True),
        goal_effects_json=json.dumps(after,sort_keys=True),recovery_json=json.dumps(recovery,sort_keys=True),
        scenarios=PARTIAL_SCENARIOS,explanations=(text,text+' A/B são distribuições, sem recomendação de escolha.'),
        evidence=base.evidence+'; tests/unit/test_simulated_partial_recovery.py::test_partial_recovery_uses_real_service_and_preserves_remaining_goal',
        invariants=('Um impedimento por meta, com precedência contratual; nenhuma lista de motivos simultâneos',
            'Somente current_amount de uma meta é fornecido; outra mantém CURRENT_AMOUNT_MISSING e comparison=null',
            'Identidades, meta já calculável, orçamento, aportes e premissas nominais preservados',
            'Antes/depois são avaliações transitórias do serviço, sem delta entre null e número ou atualização real'))
