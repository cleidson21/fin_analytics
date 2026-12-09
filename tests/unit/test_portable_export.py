"""Synthetic serialization tests; no real financial export is activated."""
import csv
import io
import json

import pytest

from backend.application.services.portable_export import render_portable_export


OWNER = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
TIME = "2026-12-08T12:00:00+00:00"


def allocation_rows():
    return [
        {"owner_id": OWNER, "asset_class": "STOCK", "percent": "60.0000",
         "revision": 3, "updated_at": TIME},
        {"owner_id": OWNER, "asset_class": "FIXED_INCOME", "percent": "40.0000",
         "revision": 3, "updated_at": TIME},
    ]


def test_versioned_json_preserves_decimal_strings_and_owner():
    raw = render_portable_export(owner_id=OWNER, scope="desired_allocation", rows=allocation_rows(),
                                 format="json", generated_at=TIME)
    result = json.loads(raw)
    assert result["version"] == "FINANALYTICS_PORTABLE_V1"
    assert result["owner_id"] == OWNER
    assert result["period"] is None
    assert result["rows"][0]["percent"] == "60.0000"
    assert result["coverage"] == "SELECTED_READ_MODEL_ROWS_ONLY"


def test_month_selected_csv_is_exact_and_versioned():
    rows = [{"owner_id": OWNER, "month": "2026-11", "category_provider": "synthetic",
             "category_name": "Habitação", "limit_brl": "123.45", "revision": 2}]
    raw = render_portable_export(owner_id=OWNER, scope="monthly_budget", rows=rows,
                                 month="2026-11", format="csv", generated_at=TIME)
    csv_rows = list(csv.DictReader(io.StringIO(raw)))
    assert csv_rows[0]["limit_brl"] == "123.45"
    assert csv_rows[0]["period"] == "2026-11"
    assert csv_rows[0]["version"] == "FINANALYTICS_PORTABLE_V1"


@pytest.mark.parametrize("change", [
    {"owner_id": OTHER}, {"percent": 60.0}, {"secret": "should not leak"},
    {"percent": "NaN"}, {"percent": "101"},
])
def test_foreign_or_unexpected_allocation_data_is_rejected(change):
    rows = allocation_rows()
    rows[0].update(change)
    with pytest.raises(ValueError):
        render_portable_export(owner_id=OWNER, scope="desired_allocation", rows=rows,
                               format="json", generated_at=TIME)


def test_csv_formula_is_rejected_without_changing_identity():
    rows = [{"owner_id": OWNER, "month": "2026-11", "category_provider": "synthetic",
             "category_name": "=HYPERLINK(\"https://example.invalid\")",
             "limit_brl": "0.00", "revision": 1}]
    with pytest.raises(ValueError, match="EXPORT_CSV_UNSAFE_VALUE_USE_JSON"):
        render_portable_export(owner_id=OWNER, scope="monthly_budget", rows=rows,
                               month="2026-11", format="csv", generated_at=TIME)


def test_period_mismatch_and_ambiguous_money_rejected():
    rows = [{"owner_id": OWNER, "month": "2026-10", "category_provider": "synthetic",
             "category_name": "A", "limit_brl": "1,00", "revision": 1}]
    with pytest.raises(ValueError):
        render_portable_export(owner_id=OWNER, scope="monthly_budget", rows=rows,
                               month="2026-11", format="json", generated_at=TIME)
    rows[0]["month"] = "2026-11"
    with pytest.raises(ValueError):
        render_portable_export(owner_id=OWNER, scope="monthly_budget", rows=rows,
                               month="2026-11", format="json", generated_at=TIME)
