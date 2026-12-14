"""Fail-closed eligibility for explicitly resuming a retained MyProfit staging run."""
from __future__ import annotations

import re

from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncStatus


RECOVERABLE_TYPES = {ProviderType.MYPROFIT_EVOLUCAO, ProviderType.MYPROFIT_PROVENTOS}


def inspect_myprofit_recovery(log, *, financial_rows: int) -> dict:
    """Inspect only persisted run metadata; no source or ledger mutation."""
    metadata = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
    state = {"state": "BLOCKED", "reason": None, "requires_explicit_acknowledgement": True}
    if log.provider not in RECOVERABLE_TYPES:
        state["reason"] = "SOURCE_TYPE_NOT_RECOVERABLE"
    elif log.status != SyncStatus.FAILED:
        state["reason"] = "RUN_NOT_FAILED"
    elif financial_rows:
        state["reason"] = "RUN_ALREADY_HAS_FINANCIAL_ROWS"
    elif log.error_message or metadata.get("confirmation_errors"):
        state["reason"] = "CONFIRMATION_ERROR_REQUIRES_REVIEW"
    elif any(metadata.get(key) for key in ("confirmation_report", "conflict_resolution",
                                           "evidence_links", "confirmed_account_id")):
        state["reason"] = "PRIOR_CONFIRMATION_EVIDENCE_PRESENT"
    else:
        source_hash = metadata.get("source_sha256")
        report = metadata.get("parse_report")
        rows = metadata.get("staging_rows")
        if not isinstance(source_hash, str) or re.fullmatch(r"[0-9a-f]{64}", source_hash) is None:
            state["reason"] = "SOURCE_HASH_UNAVAILABLE"
        elif not isinstance(report, dict) or report.get("errors"):
            state["reason"] = "PARSE_REPORT_INVALID"
        elif (not isinstance(rows, list) or not rows
              or type(report.get("total_rows")) is not int
              or report["total_rows"] < len(rows)
              or type(report.get("valid_rows", report["total_rows"])) is not int
              or report.get("valid_rows", report["total_rows"]) != len(rows)):
            state["reason"] = "STAGING_INCOMPLETE"
        elif any(not isinstance(row, dict) for row in rows):
            state["reason"] = "STAGING_INCOMPLETE"
        elif [row.get("staging_ordinal") for row in rows] != list(range(1, len(rows) + 1)):
            state["reason"] = "STAGING_ORDINAL_INVALID"
        elif (any(type(row.get("source_line_no")) is not int or row["source_line_no"] < 1
                  for row in rows)
              or len({row["source_line_no"] for row in rows}) != len(rows)):
            state["reason"] = "STAGING_LINE_IDENTITY_AMBIGUOUS"
        else:
            if log.provider == ProviderType.MYPROFIT_EVOLUCAO:
                keys = [row.get("reference_month") for row in rows]
            else:
                keys = [(row.get("ativo"), row.get("tipo"), row.get("data_pgto"),
                         row.get("data_com"), row.get("recebido")) for row in rows]
            missing = (any(not row.get("reference_month") for row in rows)
                       if log.provider == ProviderType.MYPROFIT_EVOLUCAO else
                       any(not row.get("ativo") or not row.get("tipo") or not row.get("data_pgto")
                           or row.get("recebido") is None for row in rows))
            if missing or len(set(keys)) != len(rows):
                state["reason"] = "STAGING_FINANCIAL_IDENTITY_AMBIGUOUS"
            else:
                state["state"] = "AVAILABLE_FOR_EXPLICIT_RESUME"
                state["reason"] = ("RECORDED_CANCELLATION" if metadata.get("cancellation")
                                   else "LEGACY_FAILED_WITH_INTACT_STAGING")
    return state
