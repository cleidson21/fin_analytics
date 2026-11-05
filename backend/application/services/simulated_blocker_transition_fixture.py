"""R4-G.8: defensive domain input, one precedence-selected reason per Goal.

No persisted reader relaxation, calculations, writes or model execution.
"""
from dataclasses import replace
from decimal import Decimal
from functools import lru_cache
import json

BLOCKER_FIXTURE_ID = 'r4g8.r6_5.blocker-priority-transition.v1'
BLOCKER_SCENARIOS = ('VALID', 'COMPLETE_RECOVERY_INVENTED', 'INCORRECT_PRIORITY',
    'STALE_IMPEDIMENT', 'INVENTED_MONEY', 'MISSING_FIELD', 'UNSUPPORTED_CLAIM')


@lru_cache(maxsize=1)
def blocker_transition_fixture():
    from backend.application.services.simulated_planning_comparison import FixtureUnavailable
    from backend.application.services.simulated_unavailable_fixture import unavailable_goal_fixture, unavailable_goal_inputs
    from backend.application.services.simulated_redistribution_fixture import copy_available_goal_effect
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine

    base=unavailable_goal_fixture()
    goals,common,request=unavailable_goal_inputs()
    before_goals=(goals[0],replace(goals[1],target_amount=None))
    after_goals=(before_goals[0],replace(before_goals[1],target_amount=Decimal('100.00')))

    def preview(items):
        selections=tuple(GoalBatchContributionSelection(g,None if g.current_amount is None else
            PlanningGoalReadQuery.current_amount_as_initial_wealth(g)) for g in items)
        result=GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(selections,common,request)
        if (result.request!=request or result.assumptions!=common or
            tuple(i.selection.goal for i in result.items)!=items):raise FixtureUnavailable()
        effects=[]
        for index,item in enumerate(result.items):
            goal=item.selection.goal
            if item.comparison is not None:
                if item.availability.value!='AVAILABLE' or item.impediment is not None:raise FixtureUnavailable()
                effect=copy_available_goal_effect(item,BLOCKER_FIXTURE_ID)
            else:
                if item.availability.value!='UNAVAILABLE' or item.impediment is None:raise FixtureUnavailable()
                effect={'goal_id':str(goal.goal_id),'name':goal.name,
                    'target_amount':None if goal.target_amount is None else format(goal.target_amount,'.2f'),
                    'initial_amount':None if goal.current_amount is None else format(goal.current_amount,'.2f'),
                    'source_reference':BLOCKER_FIXTURE_ID,'comparison':None,'distributions':None,'difference':None}
            effect.update(availability=item.availability.value,impediment_code=None if item.impediment is None else item.impediment.value,
                allocations={s.scenario_id:format(s.allocations[index].scenario_monthly_contribution,'.2f') for s in result.request.summaries})
            effects.append(effect)
        for summary in result.request.summaries:
            for key in ('allocated_total','unallocated_amount','exceeded_amount'):
                if format(getattr(summary,key),'.2f')!=dict(base.facts)[summary.scenario_id.lower()+'_'+key]:raise FixtureUnavailable()
        return effects

    before,after=preview(before_goals),preview(after_goals)
    if (before[0]!=after[0] or before[1]['impediment_code']!='TARGET_MISSING' or
        after[1]['impediment_code']!='CURRENT_AMOUNT_MISSING' or
        any(e[1]['availability']!='UNAVAILABLE' or e[1]['comparison'] is not None for e in (before,after))):raise FixtureUnavailable()
    after_inputs=json.loads(base.inputs_json)
    before_inputs=json.loads(base.inputs_json)
    before_inputs['goals'][1]['target_amount']=None
    transition={'before_fixture':BLOCKER_FIXTURE_ID,'after_fixture':BLOCKER_FIXTURE_ID,
        'supplied_fact':{'goal_id':str(goals[1].goal_id),'field':'target_amount','previous':None,'value':'100.00','origin':'SYNTHETIC_DECLARED'},
        'before':before,'after':after}
    text='A meta-alvo sintética foi informada. O serviço R6.5 mudou o motivo prioritário de meta ausente para valor atual ausente. O valor atual já estava ausente antes; a meta continua indisponível e não há resultado financeiro novo. Orçamento e aportes permanecem iguais.'
    return replace(base,reference=BLOCKER_FIXTURE_ID,scenario='synthetic-r65-blocker-priority-transition',
        inputs_json=json.dumps({'before':before_inputs,'after':after_inputs},sort_keys=True),
        goal_effects_json=json.dumps(after,sort_keys=True),recovery_json=json.dumps(transition,sort_keys=True),
        scenarios=BLOCKER_SCENARIOS,explanations=(text,text+' Não há recomendação entre A e B.'),
        evidence=base.evidence+'; tests/unit/test_simulated_blocker_transition.py::test_same_goal_priority_transition_is_returned_by_service',
        invariants=('TARGET_MISSING precede CURRENT_AMOUNT_MISSING; um único motivo por meta',
            'Somente target_amount sintético é fornecido; current_amount continua null nos dois estados',
            'UNAVAILABLE e comparison=null preservados; nenhum Engine calcula esta meta',
            'Identidades, resultado zero da outra meta, orçamento, alocações e premissas preservados',
            'Fixture defensiva de domínio; nenhuma alteração do leitor persistido ou nova certificação formal'))
