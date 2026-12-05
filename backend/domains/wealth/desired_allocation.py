"""Desired class percentages are declared targets, never observed holdings."""
from decimal import Decimal, InvalidOperation
import re

ASSET_CLASSES = frozenset({"FIXED_INCOME", "STOCK", "FII", "ETF_GLOBAL", "BDR", "CRYPTO", "OTHER"})
_PERCENT = re.compile(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,4})?\Z")


def validate_desired_allocation(items: list[dict]) -> list[dict[str, str]]:
    if not items or len(items) > len(ASSET_CLASSES):
        raise ValueError("ALLOCATION_CLASSES_INVALID")
    result = []
    seen = set()
    total = Decimal(0)
    for item in items:
        asset_class = item.get("asset_class")
        raw = item.get("percent")
        if asset_class not in ASSET_CLASSES or asset_class in seen:
            raise ValueError("ALLOCATION_CLASS_DUPLICATE_OR_UNKNOWN")
        if not isinstance(raw, str) or not _PERCENT.fullmatch(raw):
            raise ValueError("ALLOCATION_PERCENT_INVALID")
        try:
            value = Decimal(raw)
        except InvalidOperation:
            raise ValueError("ALLOCATION_PERCENT_INVALID") from None
        if value > 100:
            raise ValueError("ALLOCATION_PERCENT_INVALID")
        total += value
        seen.add(asset_class)
        result.append({"asset_class": asset_class, "percent": str(value)})
    if total != Decimal(100):
        raise ValueError("ALLOCATION_TOTAL_MUST_EQUAL_100")
    return sorted(result, key=lambda item: item["asset_class"])
