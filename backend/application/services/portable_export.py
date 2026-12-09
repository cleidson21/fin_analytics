"""Versioned, allowlisted serialization of already authorized read-model rows.

This pure boundary does not query a database or expose an HTTP export route.
Only synthetic fixtures use it until an owner-scoped export contract is activated.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from uuid import UUID

from backend.domains.wealth.desired_allocation import ASSET_CLASSES


VERSION = "FINANALYTICS_PORTABLE_V1"
_MONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_DECIMAL = re.compile(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
_FIELDS = {
    "desired_allocation": ("asset_class", "percent", "revision", "updated_at"),
    "monthly_budget": ("month", "category_provider", "category_name", "limit_brl", "revision"),
}


def _amount(value: object, *, maximum: Decimal | None = None) -> str:
    if not isinstance(value, str) or not _DECIMAL.fullmatch(value):
        raise ValueError("EXPORT_DECIMAL_STRING_REQUIRED")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError("EXPORT_DECIMAL_STRING_REQUIRED") from None
    if maximum is not None and amount > maximum:
        raise ValueError("EXPORT_PERCENT_INVALID")
    return value


def render_portable_export(*, owner_id: str, scope: str, rows: list[dict],
                           format: str, generated_at: str,
                           month: str | None = None) -> str:
    """Reject foreign rows and unexpected fields before producing JSON or CSV."""
    if scope not in _FIELDS or format not in {"json", "csv"}:
        raise ValueError("EXPORT_SELECTION_INVALID")
    try:
        owner = str(UUID(owner_id))
        timestamp = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise ValueError("EXPORT_METADATA_INVALID") from None
    if timestamp.tzinfo is None:
        raise ValueError("EXPORT_METADATA_INVALID")
    if (scope == "monthly_budget" and (not month or not _MONTH.fullmatch(month))) or (
        scope == "desired_allocation" and month is not None
    ):
        raise ValueError("EXPORT_PERIOD_INVALID")
    fields = _FIELDS[scope]
    sanitized: list[dict] = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(fields) | {"owner_id"}:
            raise ValueError("EXPORT_FIELDS_INVALID")
        try:
            row_owner = str(UUID(str(row["owner_id"])))
        except ValueError:
            raise ValueError("EXPORT_OWNER_INVALID") from None
        if row_owner != owner:
            raise ValueError("EXPORT_OWNER_MISMATCH")
        if not isinstance(row["revision"], int) or isinstance(row["revision"], bool) or row["revision"] < 1:
            raise ValueError("EXPORT_REVISION_INVALID")
        if scope == "monthly_budget":
            if row["month"] != month or any(not isinstance(row[field], str) or not row[field]
                                            for field in ("category_provider", "category_name")):
                raise ValueError("EXPORT_PERIOD_OR_IDENTITY_INVALID")
            _amount(row["limit_brl"])
        else:
            if not isinstance(row["asset_class"], str) or row["asset_class"] not in ASSET_CLASSES:
                raise ValueError("EXPORT_IDENTITY_INVALID")
            _amount(row["percent"], maximum=Decimal("100"))
            try:
                changed = datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("EXPORT_DATE_INVALID") from None
            if changed.tzinfo is None:
                raise ValueError("EXPORT_DATE_INVALID")
        sanitized.append({field: row[field] for field in fields})
    if scope == "desired_allocation" and sanitized:
        if len({row["asset_class"] for row in sanitized}) != len(sanitized) or sum(
            (Decimal(row["percent"]) for row in sanitized), Decimal(0)
        ) != Decimal("100"):
            raise ValueError("EXPORT_ALLOCATION_INVALID")
    source = "USER_DECLARED_ALLOCATION" if scope == "desired_allocation" else "USER_DECLARED_MONTHLY_BUDGET"
    envelope = {"version": VERSION, "scope": scope, "source": source, "owner_id": owner,
                "period": month, "generated_at": timestamp.isoformat(),
                "coverage": "SELECTED_READ_MODEL_ROWS_ONLY", "row_count": len(sanitized),
                "rows": sanitized}
    if format == "json":
        return json.dumps(envelope, ensure_ascii=False, separators=(",", ":"))
    if any(isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
           for row in sanitized for value in row.values()):
        raise ValueError("EXPORT_CSV_UNSAFE_VALUE_USE_JSON")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("version", "scope", "source", "owner_id", "period", "generated_at", *fields))
    for row in sanitized:
        writer.writerow((VERSION, scope, source, owner, month or "", timestamp.isoformat(),
                         *(row[field] for field in fields)))
    return stream.getvalue()
