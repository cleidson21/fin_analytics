"""Reference fixtures for isolated, non-operational performance conventions."""
from datetime import date
from decimal import Decimal

import pytest

from backend.domains.wealth.portfolio_math_prototype import (
    benchmark_difference, cagr, composition, max_drawdown,
    periodic_volatility, simple_return, twr, xirr,
)


def test_composition_requires_complete_positive_universe():
    assert composition([("A", "60"), ("B", "40")], complete=True, top_n=1)["top_n_weight"] == "0.6"
    assert composition([("A", "60")], complete=False, top_n=1)["state"] == "UNAVAILABLE"
    assert composition([("A", "0")], complete=True, top_n=1)["state"] == "UNAVAILABLE"
    with pytest.raises(ValueError, match="DUPLICATE_POSITION"):
        composition([("A", "1"), ("A", "2")], complete=True, top_n=1)


def test_return_cagr_and_flow_boundary_requirements():
    assert simple_return("100", "110", no_external_flows_proven=True) == Decimal("0.1")
    with pytest.raises(ValueError, match="EXTERNAL_FLOWS_UNRESOLVED"):
        simple_return("100", "120", no_external_flows_proven=False)
    assert cagr("100", "121", date(2024, 1, 1), date(2026, 1, 1),
                no_external_flows_proven=True) > Decimal("0.099")
    with pytest.raises(ValueError, match="INVALID_CAGR"):
        cagr("0", "121", date(2024, 1, 1), date(2025, 1, 1), no_external_flows_proven=True)
    with pytest.raises(ValueError, match="EXTERNAL_FLOWS_UNRESOLVED"):
        cagr("100", "121", date(2024, 1, 1), date(2025, 1, 1), no_external_flows_proven=False)
    assert twr([("100", "110"), ("120", "132")]) == Decimal("0.21")
    with pytest.raises(ValueError, match="FLOW_BOUNDARY"):
        twr([])


def test_xirr_unique_none_and_ambiguous_roots():
    result = xirr([(date(2025, 1, 1), "-100"), (date(2026, 1, 1), "110")])
    assert result["state"] == "AVAILABLE"
    assert abs(Decimal(result["rate"]) - Decimal("0.1")) < Decimal("1e-20")
    assert xirr([(date(2025, 1, 1), "-100"), (date(2026, 1, 1), "-10")])["state"] == "UNAVAILABLE"
    assert xirr([(date(2024, 1, 1), "-100"), (date(2025, 1, 1), "230"),
                 (date(2026, 1, 1), "-132")])["reason"] == "MULTIPLE_ROOTS_POSSIBLE"


def test_volatility_drawdown_and_comparable_benchmark():
    assert periodic_volatility(["0.1", "0.2", "0.3"]) == Decimal("0.1")
    assert max_drawdown(["100", "120", "90", "110"]) == Decimal("0.25")
    a, b = date(2025, 1, 1), date(2025, 12, 31)
    assert benchmark_difference([(a, "100"), (b, "120")], [(a, "100"), (b, "110")],
                                same_currency_and_return_basis=True) == Decimal("0.1")
    with pytest.raises(ValueError, match="INCOMPARABLE"):
        benchmark_difference([(a, "100"), (b, "120")], [(a, "100"), (b, "110")],
                             same_currency_and_return_basis=False)
    with pytest.raises(ValueError, match="INCOMPARABLE_PERIOD"):
        benchmark_difference([(a, "100"), (b, "120")], [(a, "100"), (date(2025, 11, 30), "105"), (b, "110")],
                             same_currency_and_return_basis=True)
