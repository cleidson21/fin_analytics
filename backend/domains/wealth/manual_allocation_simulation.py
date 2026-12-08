"""Transient arithmetic for an explicitly declared allocation scenario.

This never reads or values actual holdings and never chooses a contribution
strategy. Each contribution amount is supplied by the caller.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
import re

from backend.domains.wealth.desired_allocation import ASSET_CLASSES, validate_desired_allocation


_MONEY = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,2})?\Z")
_PERCENT_QUANTUM = Decimal("0.0001")


def _money(raw: str) -> Decimal:
    if not isinstance(raw, str) or not _MONEY.fullmatch(raw):
        raise ValueError("DECLARED_AMOUNT_INVALID")
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        raise ValueError("DECLARED_AMOUNT_INVALID") from None
    return amount


def simulate_declared_allocation(*, portfolio_total: str, contribution_total: str,
                                 current: list[dict], desired: list[dict],
                                 contributions: list[dict]) -> dict:
    principal, aporte = _money(portfolio_total), _money(contribution_total)
    if principal <= 0:
        raise ValueError("DECLARED_PORTFOLIO_MUST_BE_POSITIVE")
    current_map = {item["asset_class"]: Decimal(item["percent"])
                   for item in validate_desired_allocation(current)}
    desired_map = {item["asset_class"]: Decimal(item["percent"])
                   for item in validate_desired_allocation(desired)}
    allocation = {}
    for item in contributions:
        asset_class = item.get("asset_class")
        if asset_class not in ASSET_CLASSES or asset_class in allocation:
            raise ValueError("CONTRIBUTION_CLASS_DUPLICATE_OR_UNKNOWN")
        allocation[asset_class] = _money(item.get("amount"))
    if sum(allocation.values(), Decimal(0)) != aporte:
        raise ValueError("DECLARED_CONTRIBUTIONS_MUST_EQUAL_TOTAL")

    total_after = principal + aporte
    classes = []
    for asset_class in sorted(set(current_map) | set(desired_map) | set(allocation)):
        before = principal * current_map.get(asset_class, Decimal(0)) / 100
        added = allocation.get(asset_class, Decimal(0))
        after = before + added
        current_percent = current_map.get(asset_class, Decimal(0))
        desired_percent = desired_map.get(asset_class, Decimal(0))
        after_percent = after / total_after * 100
        classes.append({
            "asset_class": asset_class,
            "declared_current_percent": str(current_percent),
            "declared_desired_percent": str(desired_percent),
            "declared_current_amount": str(before),
            "declared_contribution_amount": str(added),
            "hypothetical_after_amount": str(after),
            "hypothetical_after_percent": str(after_percent.quantize(_PERCENT_QUANTUM, rounding=ROUND_HALF_EVEN)),
            "hypothetical_deviation_pp": str((after_percent - desired_percent).quantize(
                _PERCENT_QUANTUM, rounding=ROUND_HALF_EVEN)),
        })
    return {"state": "AVAILABLE", "scenario_only": True, "source": "USER_DECLARED",
            "methodology": "DECLARED_CLASS_WEIGHTS_AND_EXPLICIT_CONTRIBUTIONS.v1",
            "portfolio_total": str(principal), "contribution_total": str(aporte),
            "hypothetical_total_after": str(total_after), "classes": classes,
            "limitations": ["Not a valuation of actual holdings", "Not a trading recommendation",
                            "No real portfolio, goal or saved scenario was changed"]}
