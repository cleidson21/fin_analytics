from datetime import date, timedelta
from decimal import Decimal

from backend.domains.recurring_expenses import ExpenseObservation, detect_expenses


def observation(day, *, amount="10.00", description="Serviço digital", merchant="",
                account="account-a", category="Serviços", covered=True, source="one"):
    return ExpenseObservation(
        source_key=source, provider="pierre", account_scope=account,
        merchant=merchant, description=description, category_provider="pierre",
        category_name=category, occurred_on=day, original_amount=Decimal(amount),
        original_currency="BRL" if covered else "USD",
        amount_brl=Decimal(amount) if covered else None,
        money_source="ORIGINAL_BRL" if covered else None, provisional=False,
    )


def test_monthly_variable_amounts_are_candidate_not_confirmed_or_future_estimate():
    observations = tuple(observation(date(2026, month, 5), amount=amount,
                                     description="  SERVIÇO   DIGITAL ", source=str(month))
                         for month, amount in ((8, "10.00"), (9, "12.00"), (10, "11.00")))
    result = detect_expenses(observations, as_of=date(2026, 11, 27))
    assert len(result) == 1
    candidate = result[0]
    assert candidate["periodicity"] == "MONTHLY"
    assert candidate["observed_total_brl"] == "33.00"
    assert candidate["last_amount_brl"] == "11.00"
    assert candidate["estimated_monthly_brl"] is None
    assert candidate["annual_equivalent_brl"] is None
    assert candidate["current_month_partial"] is True
    assert candidate["source"] == "GOVERNED_PIERRE_EXPENSES"


def test_isolated_occurrences_and_distinct_economic_identity_do_not_merge():
    one = observation(date(2026, 9, 5), source="one")
    similar = observation(date(2026, 10, 5), description="Serviço digital premium", source="two")
    other_account = observation(date(2026, 11, 5), account="account-b", source="three")
    assert detect_expenses((one, similar, other_account), as_of=date(2026, 11, 27)) == []


def test_weekly_and_quarterly_periods_require_repeated_dates():
    weekly = tuple(observation(date(2026, 10, 9) + timedelta(days=7 * i),
                               description="Semanal", source=f"w{i}") for i in range(4))
    quarterly = tuple(observation(date(2026, month, 5), description="Trimestral",
                                  source=f"q{month}") for month in (2, 5, 8, 11))
    result = detect_expenses(weekly + quarterly, as_of=date(2026, 11, 27))
    assert {item["periodicity"] for item in result} == {"WEEKLY", "QUARTERLY"}


def test_missing_currency_coverage_and_duplicate_like_stay_visible():
    observations = (
        observation(date(2026, 8, 5), covered=False, source="a"),
        observation(date(2026, 9, 5), covered=False, source="b"),
        observation(date(2026, 10, 5), covered=False, source="c"),
        observation(date(2026, 10, 5), covered=False, source="d"),
    )
    result = detect_expenses(observations, as_of=date(2026, 11, 27))[0]
    assert result["money_coverage"] == "DUPLICATE_LIKE"
    assert result["observed_total_brl"] is None
    assert result["duplicate_like"] is True
    assert result["occurrence_count"] == 4
