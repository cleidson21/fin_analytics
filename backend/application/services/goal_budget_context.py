"""Purpose-limited GOAL reference. Health remains the financial authority."""
from calendar import monthrange
from datetime import date
from decimal import Decimal
import re
from typing import Callable
from uuid import UUID
from sqlalchemy.orm import Session

from backend.application.services.smart_context_consumer_foundation import SmartContextConsumerFoundation
from backend.application.dtos.planning_dto import GoalBudgetContextResponseDTO
from backend.domains.smart_context import (
    SmartContextFeature, SmartValueKey, SmartValueOwner, SmartValueSource,
    SmartSemanticType, SmartValueType, SmartDefaultState, SmartFreshness, SmartOverridePolicy,
)


class GoalBudgetContextService:
    def __init__(self, foundation: SmartContextConsumerFoundation | None = None, clock: Callable[[], date] = date.today):
        self.foundation = foundation or SmartContextConsumerFoundation()
        self.clock = clock

    def read(self, db: Session, user_id: UUID, as_of_date: date) -> GoalBudgetContextResponseDTO:
        today = self.clock()
        if as_of_date > today:
            raise ValueError("Future reference date")
        period = as_of_date.strftime("%Y-%m")
        read_date = as_of_date
        if period < today.strftime("%Y-%m"):
            read_date = date(as_of_date.year, as_of_date.month,
                             monthrange(as_of_date.year, as_of_date.month)[1])
        # The existing composer resolves ownership before any source access.
        context = self.foundation.get_goal_context(db, user_id, as_of_date=read_date)
        if context.feature is not SmartContextFeature.GOAL or context.as_of_date != read_date:
            raise ValueError("Inconsistent purpose context")
        references = [value for value in context.values if value.key is SmartValueKey.HEALTH_SAVINGS_AMOUNT]
        if len(references) > 1:
            raise ValueError("Ambiguous reference")
        reference = references[0] if references else None
        reason = "REFERENCE_ABSENT" if reference is None else "SOURCE_UNAVAILABLE"
        amount = None
        freshness = None
        state = "INCOMPLETE_OR_UNAVAILABLE"
        if reference is not None:
            provenance_valid = (
                reference.owner is SmartValueOwner.FINANCIAL_HEALTH
                and reference.source is SmartValueSource.FINANCIAL_HEALTH
                and reference.semantic_type is SmartSemanticType.DERIVED
                and reference.value_type is SmartValueType.MONEY
                and reference.override_policy is SmartOverridePolicy.USE_AS_REFERENCE
            )
            if not provenance_valid:
                reason = "INVALID_PROVENANCE"
            elif reference.reference_period != period:
                reason = "PERIOD_MISMATCH"
            elif reference.value is None:
                reason = reference.unavailable_reason.value if reference.unavailable_reason else "SOURCE_UNAVAILABLE"
            else:
                value = reference.value
                if (type(value) is not Decimal or not value.is_finite() or value < 0
                        or re.fullmatch(r"\d+(?:\.\d{1,2})?", format(value, "f")) is None):
                    reason = "INVALID_AMOUNT"
                elif reference.scope is None or reference.scope.kind != "CONSOLIDATED_HEALTH":
                    reason = "INVALID_PROVENANCE"
                else:
                    amount = format(value, ".2f")
                    state = reference.state.value
                    freshness = reference.freshness.value if reference.freshness else None
                    if reference.state is not SmartDefaultState.SUGGESTED_REFERENCE:
                        reason = "REFERENCE_INELIGIBLE"
                    elif reference.freshness is SmartFreshness.STALE_EVIDENCE:
                        reason = "STALE_EVIDENCE"
                    elif reference.freshness is not SmartFreshness.CLOSED_PERIOD or period >= today.strftime("%Y-%m"):
                        reason = "PERIOD_OPEN"
                    else:
                        reason = None
        return GoalBudgetContextResponseDTO(
            reference_type="HEALTH_SAVINGS_AMOUNT", value=amount, currency="BRL",
            reference_period=period, as_of_date=as_of_date, source_as_of_date=read_date,
            source="FINANCIAL_HEALTH", semantic_type="DERIVED", scope="CONSOLIDATED_HEALTH",
            availability=state, freshness=freshness, eligible=reason is None,
            ineligibility_reason=reason,
        )
