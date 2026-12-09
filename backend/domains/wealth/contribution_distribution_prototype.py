"""Synthetic-only, unapproved contribution distribution convention.

Allocate to eligible target deficits proportionally, without sales. Remaining
cash is reported, never silently routed to an overweight or restricted class.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_DOWN

from backend.domains.wealth.desired_allocation import ASSET_CLASSES, validate_desired_allocation
from backend.domains.wealth.manual_allocation_simulation import _money, simulate_declared_allocation


def distribute_declared_contribution(*, current_amounts: list[dict], desired: list[dict],
                                     contribution_total: str, excluded_classes: list[str] | None = None) -> dict:
    if not current_amounts:
        raise ValueError("DECLARED_AMOUNTS_REQUIRED")
    current: dict[str, Decimal] = {}
    for item in current_amounts:
        key = item.get("asset_class")
        if key not in ASSET_CLASSES or key in current:
            raise ValueError("DECLARED_CURRENT_CLASS_DUPLICATE_OR_UNKNOWN")
        current[key] = _money(item.get("amount"))
    principal = sum(current.values(), Decimal(0))
    if principal <= 0:
        raise ValueError("DECLARED_PORTFOLIO_MUST_BE_POSITIVE")
    target = {item["asset_class"]: Decimal(item["percent"]) / 100
              for item in validate_desired_allocation(desired)}
    excluded = excluded_classes or []
    if len(excluded) != len(set(excluded)) or any(key not in ASSET_CLASSES for key in excluded):
        raise ValueError("DECLARED_RESTRICTION_CLASS_INVALID")
    requested = _money(contribution_total)
    final_total = principal + requested
    deficits = {key: max(Decimal(0), final_total * weight - current.get(key, Decimal(0)))
                for key, weight in target.items() if key not in excluded}
    total_deficit = sum(deficits.values(), Decimal(0))
    allocated = min(requested, total_deficit.quantize(Decimal("0.01"), rounding=ROUND_DOWN))
    cents = int(allocated * 100)
    contributions = {key: 0 for key in deficits}
    if cents and total_deficit:
        quotas = {key: Decimal(cents) * deficit / total_deficit for key, deficit in deficits.items()}
        contributions = {key: int(quota.to_integral_value(rounding=ROUND_DOWN)) for key, quota in quotas.items()}
        remaining_cents = cents - sum(contributions.values())
        ranking = sorted(quotas, key=lambda key: (-(quotas[key] - contributions[key]), key))
        for key in ranking[:remaining_cents]:
            contributions[key] += 1
    allocated_exact = Decimal(sum(contributions.values())) / 100
    unallocated = requested - allocated_exact
    scenario = simulate_declared_allocation(
        portfolio_total=None, contribution_total=str(allocated_exact), current=[],
        current_amounts=[{"asset_class": key, "amount": str(value)} for key, value in current.items()],
        desired=desired,
        contributions=[{"asset_class": key, "amount": str(Decimal(cents_for_key) / 100)}
                       for key, cents_for_key in contributions.items()],
        excluded_classes=excluded,
    )
    target_reached = unallocated == 0 and all(
        Decimal(item["hypothetical_after_amount"]) ==
        (principal + requested) * target.get(item["asset_class"], Decimal(0))
        for item in scenario["classes"])
    return {"state": "PROTOTYPE_ONLY", "methodology": "PROPORTIONAL_ELIGIBLE_DEFICITS.v1",
            "requested_contribution": str(requested), "allocated_contribution": str(allocated_exact),
            "unallocated_contribution": str(unallocated), "target_reached_exactly": target_reached,
            "scenario": scenario,
            "limitations": ["Declared hypothetical inputs only", "No sales or asset recommendations",
                            "Methodology requires approval before operational use"]}
