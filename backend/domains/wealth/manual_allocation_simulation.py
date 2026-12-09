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


def simulate_declared_allocation(*, portfolio_total: str | None, contribution_total: str,
                                 current: list[dict], desired: list[dict],
                                 contributions: list[dict],
                                 current_amounts: list[dict] | None = None,
                                 excluded_classes: list[str] | None = None) -> dict:
    aporte = _money(contribution_total)
    amount_mode = current_amounts is not None and len(current_amounts) > 0
    if amount_mode:
        if current:
            raise ValueError("DECLARED_CURRENT_MODES_CONFLICT")
        amounts: dict[str, Decimal] = {}
        for item in current_amounts:
            asset_class = item.get("asset_class")
            if asset_class not in ASSET_CLASSES or asset_class in amounts:
                raise ValueError("DECLARED_CURRENT_CLASS_DUPLICATE_OR_UNKNOWN")
            amounts[asset_class] = _money(item.get("amount"))
        principal = sum(amounts.values(), Decimal(0))
        if portfolio_total is not None and _money(portfolio_total) != principal:
            raise ValueError("DECLARED_PORTFOLIO_TOTAL_DIFFERS")
        if principal <= 0:
            raise ValueError("DECLARED_PORTFOLIO_MUST_BE_POSITIVE")
        current_map = {key: value / principal * 100 for key, value in amounts.items()}
    else:
        if portfolio_total is None:
            raise ValueError("DECLARED_PORTFOLIO_TOTAL_REQUIRED")
        principal = _money(portfolio_total)
        if principal <= 0:
            raise ValueError("DECLARED_PORTFOLIO_MUST_BE_POSITIVE")
        current_map = {item["asset_class"]: Decimal(item["percent"])
                       for item in validate_desired_allocation(current)}
        amounts = {key: principal * value / 100 for key, value in current_map.items()}
    desired_map = {item["asset_class"]: Decimal(item["percent"])
                   for item in validate_desired_allocation(desired)}
    allocation = {}
    for item in contributions:
        asset_class = item.get("asset_class")
        if asset_class not in ASSET_CLASSES or asset_class in allocation:
            raise ValueError("CONTRIBUTION_CLASS_DUPLICATE_OR_UNKNOWN")
        allocation[asset_class] = _money(item.get("amount"))
    excluded = excluded_classes or []
    if len(set(excluded)) != len(excluded) or any(item not in ASSET_CLASSES for item in excluded):
        raise ValueError("DECLARED_RESTRICTION_CLASS_INVALID")
    if any(allocation.get(item, Decimal(0)) > 0 for item in excluded):
        raise ValueError("DECLARED_RESTRICTION_VIOLATED")
    if sum(allocation.values(), Decimal(0)) != aporte:
        raise ValueError("DECLARED_CONTRIBUTIONS_MUST_EQUAL_TOTAL")

    total_after = principal + aporte
    classes = []
    for asset_class in sorted(set(current_map) | set(desired_map) | set(allocation)):
        before = amounts.get(asset_class, Decimal(0))
        added = allocation.get(asset_class, Decimal(0))
        after = before + added
        current_percent = current_map.get(asset_class, Decimal(0))
        desired_percent = desired_map.get(asset_class, Decimal(0))
        after_percent = after / total_after * 100
        classes.append({
            "asset_class": asset_class,
            "declared_current_percent": str(current_percent.quantize(_PERCENT_QUANTUM, rounding=ROUND_HALF_EVEN)),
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
            "declared_input_mode": "AMOUNTS" if amount_mode else "PERCENTAGES",
            "excluded_classes": sorted(excluded),
            "hypothetical_total_after": str(total_after), "classes": classes,
            "limitations": ["Not a valuation of actual holdings", "Not a trading recommendation",
                            "No real portfolio, goal or saved scenario was changed"]}
