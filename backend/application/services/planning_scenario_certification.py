"""Server-only projection receipt issuer; no JSON certification or financial I/O."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Mapping
from weakref import WeakKeyDictionary

from backend.application.ai_runtime.contracts import (
    CanonicalValue, CertifiedSourceReference, ServerUserScope, freeze_canonical_value,
    require_identifier,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.domains.planning.assumptions import ProjectionAssumptions
from backend.domains.planning.facts import InitialWealthFact, InitialWealthSource
from backend.domains.planning.projection import ForwardProjectionEngine


CALCULATION_VERSION = "forward-projection-explanation-v1"
RULE_VERSION = "ADR-020"


class CertifiedPlanningScenario:
    """Opaque in-process receipt. Constructing/copying one grants no authority."""

    __slots__ = ("__weakref__",)


@dataclass(frozen=True)
class CertifiedPlanningContext:
    scope: ServerUserScope
    snapshot: Mapping[str, CanonicalValue]
    sources: tuple[CertifiedSourceReference, ...]


def decimal_text(value: Decimal) -> str:
    """Canonical plain representation with exact scale and no rounding/arithmetic."""
    if type(value) is not Decimal or not value.is_finite():
        raise AIContractError(AIErrorCode.INVALID_REQUEST)
    return format(value, "f")


class PlanningScenarioCertification:
    """Owns calculation-to-receipt handoff, distinct from caller-declared JSON.

    The standalone increment admits synthetic backend inputs; the explicitly
    gated development HTTP composition also admits manual scenario assumptions.
    An owned real-data read-model integration needs a separately authorized adapter;
    a source label or active principal alone cannot certify real-data ownership.
    Receipts live only as long as their owner holds them and cannot be replayed
    after process restart. There is no public `certify(result)` escape hatch.
    """

    def __init__(self, *, clock=None):
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self._issued = WeakKeyDictionary()

    def project_synthetic(self, *, principal: UserResponseDTO, scenario_id: str,
                          initial_wealth: InitialWealthFact,
                          assumptions: ProjectionAssumptions, currency: str) -> CertifiedPlanningScenario:
        scope = TrustedServerUserScopeResolver(self.clock).resolve(principal)
        require_identifier(scenario_id, "scenario_id")
        if (type(initial_wealth) is not InitialWealthFact
                or initial_wealth.source is not InitialWealthSource.USER_PROVIDED_SCENARIO
                or initial_wealth.provenance.source_type != "SYNTHETIC"
                or any((initial_wealth.provenance.goal_id, initial_wealth.provenance.account_id,
                        initial_wealth.provenance.run_id)) or currency != "BRL"):
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        # Invoke the existing authority once. Explanation/validation never call it.
        result = ForwardProjectionEngine().project(initial_wealth, assumptions)
        return self._capture_projection(scope, scenario_id, result, currency=currency, synthetic=True)

    def project_manual_demo(self, *, engine, principal, scenario_id, initial_wealth, assumptions):
        """Backend-only handoff: calculate once, then retain this exact result.

        Only the gated HTTP development composition calls this method. Manual
        premises are ASSUMPTION, never certified observed wealth or synthetic by
        assertion. No public method accepts a client-provided calculated result.
        """
        scope = TrustedServerUserScopeResolver(self.clock).resolve(principal)
        require_identifier(scenario_id, "scenario_id")
        if (type(initial_wealth) is not InitialWealthFact
                or initial_wealth.source is not InitialWealthSource.USER_PROVIDED_SCENARIO
                or initial_wealth.provenance.source_type != InitialWealthSource.USER_PROVIDED_SCENARIO.value
                or any((initial_wealth.provenance.goal_id, initial_wealth.provenance.account_id,
                        initial_wealth.provenance.run_id))):
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        result = engine.project(initial_wealth, assumptions)
        receipt = self._capture_projection(scope, scenario_id, result, currency="BRL", synthetic=False)
        return result, receipt

    def _capture_projection(self, scope, scenario_id, result, *, currency, synthetic):
        assumptions = result.assumptions
        snapshot = {
            "scenario_id": scenario_id, "calculation_type": "FORWARD_PROJECTION",
            "calculation_version": CALCULATION_VERSION, "rule_version": RULE_VERSION,
            "as_of_date": result.as_of_date.isoformat(), "horizon_months": result.horizon_months,
            "period_end": result.periods[-1].period_end.isoformat(),
            "currency": currency, "completeness": "COMPLETE",
            "nature": "SYNTHETIC_CONDITIONAL_SCENARIO" if synthetic else "MANUAL_CONDITIONAL_SCENARIO",
            "input_provenance": {"source": result.initial_wealth_fact.source.value,
                "observed_at": (result.initial_wealth_fact.as_of.observed_at.isoformat()
                                if result.initial_wealth_fact.as_of.observed_at else None)},
            "values": {name: decimal_text(getattr(result, name)) for name in (
                "initial_wealth", "final_wealth", "total_contributions", "total_projected_growth")},
            "assumptions": {
                "scenario_monthly_contribution": decimal_text(assumptions.scenario_monthly_contribution),
                "expected_return_rate": decimal_text(assumptions.expected_return_rate),
                "inflation_rate": (decimal_text(assumptions.inflation_rate)
                                   if assumptions.inflation_rate is not None else None),
                "return_type": assumptions.return_type.value, "output_mode": assumptions.output_mode.value,
                "rate_basis": assumptions.rate_basis.value, "contribution_timing": assumptions.contribution_timing.value,
                "target_date": assumptions.target_date.isoformat() if assumptions.target_date else None,
            },
        }
        # No source_table, label, description, account ID, user ID or period series
        # crosses this boundary. Synthetic premises stay assumptions, not facts.
        return self._issue(scope, snapshot, (
            "synthetic.planning.inputs" if synthetic else "planning.manual.inputs", "planning.forward-projection"))

    def unavailable_synthetic(self, *, principal: UserResponseDTO,
                              scenario_id: str, as_of_date: date) -> CertifiedPlanningScenario:
        scope = TrustedServerUserScopeResolver(self.clock).resolve(principal)
        require_identifier(scenario_id, "scenario_id")
        if type(as_of_date) is not date:
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        return self._issue(scope, {
            "scenario_id": scenario_id, "calculation_type": "FORWARD_PROJECTION",
            "calculation_version": CALCULATION_VERSION, "rule_version": RULE_VERSION,
            "as_of_date": as_of_date.isoformat(), "completeness": "INCOMPLETE",
            "nature": "SYNTHETIC_UNAVAILABLE_RESULT", "values": {}, "assumptions": {},
        }, ("synthetic.planning.availability",))

    def _issue(self, scope, snapshot, source_ids):
        receipt = CertifiedPlanningScenario()
        sources = tuple(CertifiedSourceReference(
            source_id, ("SYNTHETIC_ASSUMPTION" if source_id.startswith("synthetic.") else
                        "ASSUMPTION" if source_id == "planning.manual.inputs" else "DERIVED"),
            "planning", RULE_VERSION, self.clock(),
        ) for source_id in source_ids)
        self._issued[receipt] = CertifiedPlanningContext(
            scope, freeze_canonical_value(snapshot, "planning_context"), sources)
        return receipt

    def resolve(self, receipt: CertifiedPlanningScenario, *, principal: UserResponseDTO) -> CertifiedPlanningContext:
        if type(receipt) is not CertifiedPlanningScenario or receipt not in self._issued:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        context = self._issued[receipt]
        TrustedServerUserScopeResolver(self.clock).require_matches(
            context.scope, principal, request_id="planning-explanation-authorization")
        return context
