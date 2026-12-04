"""Comparable annual CVM accounting facts; never derives instrument valuation."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation


def compare_annual_company_facts(previous: dict, current: dict) -> dict:
    """FUND-19..30: consolidated annual facts, same issuer and adjacent years."""
    unavailable = {"state": "UNAVAILABLE", "reason": "ANNUAL_PERIODS_OR_BASES_INCOMPATIBLE",
                   "issuer_cnpj": current.get("cnpj"), "metrics": {}}
    try:
        before = date.fromisoformat(previous["reference_date"])
        after = date.fromisoformat(current["reference_date"])
        if (before.month, before.day, after.month, after.day) != (12, 31, 12, 31):
            return unavailable
        if after.year != before.year + 1 or previous["cnpj"] != current["cnpj"] or \
                previous.get("entity_kind") != current.get("entity_kind") or current.get("entity_kind") != "COMPANY":
            return unavailable
        indexed = []
        for document in (previous, current):
            by_code = {}
            for fact in document["facts"]:
                code = fact["account_code"]
                if code in by_code or fact.get("basis") != "CONSOLIDATED" or fact.get("currency") != "BRL" or \
                        fact.get("period_kind") != "ANNUAL" or fact.get("reference_date") != document["reference_date"] or \
                        fact.get("version") != document["version"]:
                    return unavailable
                if code in {"3.01", "3.11"} and (fact.get("period_start") != f"{before.year if document is previous else after.year}-01-01"
                                       or fact.get("period_end") != document["reference_date"]):
                    return unavailable
                value = Decimal(fact["normalized_value"])
                if not value.is_finite():
                    return unavailable
                by_code[code] = value
            indexed.append(by_code)
        prior, recent = indexed
        metrics: dict[str, dict] = {}
        for label, code in (("REVENUE_GROWTH", "3.01"), ("PROFIT_GROWTH", "3.11")):
            old, new = prior.get(code), recent.get(code)
            if old is None or new is None:
                metrics[label] = {"state": "UNAVAILABLE", "reason": "MISSING_FACT"}
            else:
                metrics[label] = {"state": "AVAILABLE" if old > 0 else "UNAVAILABLE",
                                  "reason": None if old > 0 else "NONPOSITIVE_PRIOR_BASE",
                                  "previous": str(old), "current": str(new), "absolute_change": str(new-old),
                                  "percent": str((new-old)/old*100) if old > 0 else None}
        profit = recent.get("3.11")
        for label, code in (("ROE", "2.03"), ("ROA", "1")):
            old, new = prior.get(code), recent.get(code)
            if profit is None or old is None or new is None:
                metrics[label] = {"state": "UNAVAILABLE", "reason": "MISSING_FACT"}
            elif old <= 0 or new <= 0:
                metrics[label] = {"state": "UNAVAILABLE", "reason": "NONPOSITIVE_BALANCE_SHEET_BASE",
                                  "initial": str(old), "final": str(new), "annual_profit": str(profit)}
            else:
                average = (old+new)/Decimal(2)
                metrics[label] = {"state": "AVAILABLE", "reason": None,
                                  "initial": str(old), "final": str(new), "average": str(average),
                                  "annual_profit": str(profit), "percent": str(profit/average*100)}
        return {"state": "PARTIAL" if any(x["state"] != "AVAILABLE" for x in metrics.values()) else "AVAILABLE",
                "reason": None, "issuer_cnpj": current["cnpj"], "instrument_mapping": "UNVERIFIED",
                "period_start": before.isoformat(), "period_end": after.isoformat(),
                "basis": "CONSOLIDATED", "currency": "BRL",
                "methodology": "FUND-V2-ANNUAL-ADJACENT-DECIMAL-1", "metrics": metrics,
                "sources": [{"dataset": item["dataset"], "version": item["version"],
                             "archive_sha256": item["archive_sha256"], "publication_date": item["publication_date"],
                             "source_url": item.get("source_url"), "license": item.get("license"),
                             "acquired_at": item.get("acquired_at")}
                            for item in (previous, current)]}
    except (KeyError, TypeError, ValueError, InvalidOperation, ZeroDivisionError):
        return unavailable
