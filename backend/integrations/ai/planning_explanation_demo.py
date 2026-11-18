"""Synthetic, SDK-free demo: python -m backend.integrations.ai.planning_explanation_demo."""

import asyncio
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from backend.application.ai_runtime.contracts import PrivacyClassification
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.services.explain_certified_planning_scenario import (
    BUDGET, POLICY, TASK, ExplainCertifiedPlanningScenario, approved_representation,
)
from backend.application.services.planning_scenario_certification import PlanningScenarioCertification
from backend.database.disposable import create_disposable_root
from backend.domains.planning.assumptions import OutputMode, ProjectionAssumptions, ReturnType
from backend.domains.planning.facts import (
    InitialWealthFact, InitialWealthScope, InitialWealthSource, PlanningFactAsOf, PlanningFactProvenance,
)
from backend.integrations.ai.audit_demo import NOW, SyntheticScenario, synthetic_scenario, write_synthetic_private_configuration
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime


@dataclass
class SyntheticPlanningExplanationCase:
    source: PlanningScenarioCertification
    receipt: object
    scenario: SyntheticScenario
    runtime: IsolatedAIRuntime
    service: ExplainCertifiedPlanningScenario


def build_synthetic_case(directory: Path, *, scenario_id="synthetic-planning-A", incomplete=False,
                         source_table="synthetic-fixture") -> SyntheticPlanningExplanationCase:
    """Only synthetic typed inputs; no financial session or provider discovery."""
    directory.mkdir(exist_ok=True)
    source = PlanningScenarioCertification(clock=lambda: NOW)
    scenario = synthetic_scenario()
    if incomplete:
        receipt = source.unavailable_synthetic(principal=scenario.principal, scenario_id=scenario_id,
                                               as_of_date=date(2026, 11, 2))
    else:
        wealth = InitialWealthFact(
            InitialWealthSource.USER_PROVIDED_SCENARIO, Decimal("50000.00"),
            PlanningFactAsOf(observed_at=NOW), InitialWealthScope.USER_PROVIDED_SCENARIO,
            PlanningFactProvenance(source_table=source_table, source_type="SYNTHETIC"),
        )
        assumptions = ProjectionAssumptions(
            as_of_date=date(2026, 11, 2), scenario_monthly_contribution=Decimal("1000.00"),
            expected_return_rate=Decimal("0.00"), return_type=ReturnType.NOMINAL,
            output_mode=OutputMode.NOMINAL, horizon_months=12,
        )
        receipt = source.project_synthetic(principal=scenario.principal, scenario_id=scenario_id,
            initial_wealth=wealth, assumptions=assumptions, currency="BRL")
    context = source.resolve(receipt, principal=scenario.principal)
    scenario.provider._output = approved_representation(context)
    scenario.provider._source_reference_ids = tuple(s.reference_id for s in context.sources)
    model = replace(next(iter(scenario.models)), context_window_tokens=8192, max_output_tokens=2048)
    from backend.application.ai_runtime.registry import ModelCapabilityRegistry, ProviderCapabilityRegistry
    scenario.models = ModelCapabilityRegistry((model,))
    scenario.provider._models = (model,)
    scenario.providers = ProviderCapabilityRegistry((replace(
        next(iter(scenario.providers)), permitted_privacy=frozenset({PrivacyClassification.FINANCIAL})),))
    scenario.policy = replace(scenario.policy, allowed_task_kinds=frozenset({TASK}), policy_versions=POLICY,
        token_ceiling=BUDGET, maximum_duration=timedelta(seconds=30),
        allowed_privacy=frozenset({PrivacyClassification.FINANCIAL}))
    private = directory / "audit-private.json"
    write_synthetic_private_configuration(private)
    runtime = IsolatedAIRuntime.from_private_configuration(
        guard=scenario.guard(), configuration_path=private, audit_path=directory / "audit.sqlite",
        providers=(scenario.provider,), create=True)
    service = ExplainCertifiedPlanningScenario(source=source, runtime=runtime,
        provider=scenario.provider, model_id=model.model_id)
    return SyntheticPlanningExplanationCase(source, receipt, scenario, runtime, service)


async def main():
    root = create_disposable_root()
    for scenario_id in ("A", "B"):
        case = build_synthetic_case(root.path / scenario_id, scenario_id=f"synthetic-planning-{scenario_id}")
        try:
            if scenario_id == "B":
                # Alter a number in prose only; the exact structured fact stays
                # correct. This also proves that a correct fact echo is insufficient.
                case.scenario.provider._output = {
                    **case.scenario.provider._output,
                    "summary": case.scenario.provider._output["summary"].replace("62000.00", "63000.00"),
                }
            try:
                explanation = await case.service.explain(case.receipt, principal=case.scenario.principal)
                if scenario_id != "A":
                    raise AssertionError("Tampered output was accepted")
                print("A: PLANNING RESULT -> CERTIFIED CONTEXT -> AUTHORIZATION -> AUDIT GUARD -> FAKE PROVIDER -> OUTPUT VALIDATION -> FINAL AUDIT -> EXPLANATION")
                print(explanation.content["summary"])
                print(explanation.content["financial_meaning"])
                for line in (*explanation.content["important_assumptions"], *explanation.content["limitations"]):
                    print(line)
                print("APRESENTAÇÃO LOCAL DERIVADA DOS FATOS CERTIFICADOS")
                presentation = explanation.presentation
                for field in ('summary', 'financial_meaning'):
                    print(presentation[field])
                for line in (*presentation['important_assumptions'], *presentation['limitations']):
                    print(line)
                print("FONTES:", ", ".join(s.reference_id for s in explanation.sources))
                print("STATUS:", explanation.status, explanation.validation.factual.value)
            except AIContractError as error:
                if scenario_id != "B" or error.code is not AIErrorCode.OUTPUT_SOURCE_INVALID:
                    raise
                print("B: REJECTED — valor adulterado; nenhuma explicação publicada; erro:", error.code.value)
            inspection = case.runtime.sink.inspect()
            assert len(inspection.records) == 2 and not inspection.unresolved_request_ids
            print("AUDITORIA:", ", ".join(r.metadata["stage"] + ":" + r.metadata["outcome"] for r in inspection.records))
        finally:
            await case.scenario.provider.aclose()
    print("REMOTE GENERATIONS=0; FINANCIAL DATABASE ACCESS=0; OPERATIONAL AI=DISABLED")


if __name__ == "__main__":
    asyncio.run(main())
