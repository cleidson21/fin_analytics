"""Owner-approved EST-01–12 read model; observed recurrence is not an obligation."""
from decimal import Decimal, ROUND_HALF_EVEN

CENT = Decimal("0.01")
FACTORS = {
    "WEEKLY": (52, 12, 52),
    "MONTHLY": (1, 1, 12),
    "BIMONTHLY": (1, 2, 6),
    "QUARTERLY": (1, 3, 4),
}


def _money(value: Decimal) -> str:
    return str(value.quantize(CENT, rounding=ROUND_HALF_EVEN))


def estimate_candidates(candidates: list[dict]) -> tuple[list[dict], dict]:
    """Compute from the latest occurrence only; quantize final outputs once."""
    output = []
    monthly_values = []
    annual_values = []
    confirmed = 0
    for candidate in candidates:
        item = dict(candidate)
        item.update(estimated_monthly_brl=None, annual_equivalent_brl=None,
                    estimate_reference_brl=None, estimate_reference_on=None,
                    estimate_money_source=None, estimate_status="UNAVAILABLE",
                    estimate_reason=None)
        if item.get("state") != "CONFIRMED":
            item["estimate_reason"] = "HUMAN_CONFIRMATION_OR_CURRENT_EVIDENCE_REQUIRED"
        else:
            confirmed += 1
            occurrences = item.get("occurrences") or []
            latest = occurrences[-1] if occurrences else None
            if latest is None:
                item["estimate_reason"] = "EVIDENCE_UNAVAILABLE"
            elif item.get("duplicate_like"):
                item["estimate_reason"] = "DUPLICATE_EVIDENCE_REVIEW_REQUIRED"
            elif item.get("periodicity") not in FACTORS:
                item["estimate_reason"] = "PERIODICITY_UNDETERMINED"
            elif latest.get("amount_brl") is None:
                item["estimate_reason"] = "LATEST_AMOUNT_UNAVAILABLE"
            else:
                value = Decimal(latest["amount_brl"])
                monthly_numerator, monthly_denominator, annual_factor = FACTORS[item["periodicity"]]
                monthly = value * monthly_numerator / monthly_denominator
                annual = value * annual_factor
                item["estimated_monthly_brl"] = _money(monthly)
                item["annual_equivalent_brl"] = _money(annual)
                item["estimate_reference_brl"] = str(value)
                item["estimate_reference_on"] = latest["occurred_on"]
                item["estimate_money_source"] = latest.get("money_source")
                item["estimate_status"] = "AVAILABLE_WITH_PARTIAL_HISTORY" if item.get("money_coverage") != "COMPLETE" else "AVAILABLE"
                monthly_values.append(monthly)
                annual_values.append(annual)
        item["estimation_status"] = item["estimate_status"]
        output.append(item)
    available = len(monthly_values)
    summary = {
        "confirmed_count": confirmed,
        "estimated_count": available,
        "unavailable_count": confirmed - available,
        "coverage": "NONE" if confirmed == 0 else "COMPLETE" if available == confirmed else "PARTIAL",
        "available_monthly_brl": _money(sum(monthly_values, Decimal(0))) if available else None,
        "available_annual_brl": _money(sum(annual_values, Decimal(0))) if available else None,
        "method": "LATEST_ELIGIBLE_BRL_TIMES_APPROVED_PERIODICITY_FACTOR_V1",
        "not_future_obligation": True,
    }
    return output, summary
