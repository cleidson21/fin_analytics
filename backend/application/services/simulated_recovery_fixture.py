"""R4-G.6: a supplied synthetic fact, reprocessed by the unchanged R6.5 service.

Copies service outputs; does not calculate financial truth or certify a new Engine.
"""
from dataclasses import replace
from decimal import Decimal
from functools import lru_cache
import json

RECOVERY_FIXTURE_ID = 'r4g6.r6_5.availability-recovery.v1'
RECOVERY_SCENARIOS = ('VALID', 'PREMATURE_RECOVERY', 'RECOVERED_VALUE_MISMATCH',
    'STALE_IMPEDIMENT', 'INVENTED_REMAINING_TIME', 'UNSUPPORTED_CLAIM', 'MISSING_FIELD', 'INVALID_TYPE')


@lru_cache(maxsize=1)
def recovery_fixture():
    from backend.application.services.simulated_planning_comparison import FixtureUnavailable
    from backend.application.services.simulated_unavailable_fixture import unavailable_goal_fixture, unavailable_goal_inputs
    from backend.application.services.simulated_redistribution_fixture import copy_available_goal_effect
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine

    before = unavailable_goal_fixture()
    goals, common, request = unavailable_goal_inputs()
    # Explicit new synthetic source fact. Not a default for null, not a real update.
    goals = (goals[0], replace(goals[1], current_amount=Decimal('10.00')))
    selections = tuple(GoalBatchContributionSelection(g,
        PlanningGoalReadQuery.current_amount_as_initial_wealth(g)) for g in goals)
    result = GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(selections, common, request)
    if (result.request != request or result.assumptions != common or len(result.items) != 2 or
        any(i.comparison is None or i.availability.value != 'AVAILABLE' or i.impediment is not None for i in result.items) or
        tuple(i.selection.goal for i in result.items) != goals):
        raise FixtureUnavailable()
    effects = []
    for index, item in enumerate(result.items):
        effect = copy_available_goal_effect(item, RECOVERY_FIXTURE_ID)
        effect.update(availability=item.availability.value, impediment_code=None,
            allocations={s.scenario_id:format(s.allocations[index].scenario_monthly_contribution,'.2f')
                for s in result.request.summaries})
        effects.append(effect)
    # Budget is supplied by the same service and must remain exactly unchanged.
    for summary in result.request.summaries:
        for key in ('allocated_total','unallocated_amount','exceeded_amount'):
            if format(getattr(summary,key),'.2f') != dict(before.facts)[summary.scenario_id.lower()+'_'+key]:
                raise FixtureUnavailable()
    original_effects = json.loads(before.goal_effects_json)
    unchanged = dict(effects[0], source_reference=before.reference)
    if unchanged != original_effects[0]:
        raise FixtureUnavailable()
    inputs = json.loads(before.inputs_json)
    inputs['goals'][1]['current_amount'] = format(goals[1].current_amount,'.2f')
    recovery = {'before_fixture':before.reference, 'after_fixture':RECOVERY_FIXTURE_ID,
        'supplied_fact':{'goal_id':str(goals[1].goal_id), 'field':'current_amount',
            'previous':None, 'value':format(goals[1].current_amount,'.2f'), 'origin':'SYNTHETIC_DECLARED'},
        'before':original_effects, 'after':effects}
    text = 'Um valor atual sintético foi fornecido explicitamente. O serviço R6.5 reavaliou a disponibilidade da mesma meta. Orçamento e aportes não mudaram. Na outra meta, os prazos continuam indisponíveis. Completar informação não representa ganho patrimonial.'
    return replace(before, reference=RECOVERY_FIXTURE_ID, scenario='synthetic-r65-availability-recovery',
        evidence=before.evidence+'; tests/unit/test_simulated_recovery_comparison.py::test_recovery_reuses_service_with_only_one_supplied_fact',
        explanations=(text,text+' Não há recomendação entre A e B.'), scenarios=RECOVERY_SCENARIOS,
        inputs_json=json.dumps(inputs,sort_keys=True), goal_effects_json=json.dumps(effects,sort_keys=True),
        recovery_json=json.dumps(recovery,sort_keys=True),
        invariants=('Mesmo identificador de meta; somente current_amount sintético acrescentado',
            'Orçamento, alocações, totais e premissas nominais preservados pelo serviço R6.5',
            'CURRENT_AMOUNT_MISSING resolvido; nulos temporais da outra meta permanecem nulos',
            'Sem delta entre null e número, atualização patrimonial ou nova certificação formal'))
