"""Small operational queue over owned import runs; never returns staging or RAW."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import quote

from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncStatus


_MYPROFIT = {ProviderType.MYPROFIT_ATIVOS, ProviderType.MYPROFIT_EVOLUCAO,
             ProviderType.MYPROFIT_PROVENTOS}


def read_governance_pending(logs: list, *, page: int, page_size: int) -> dict:
    items = []
    seen = set()
    for log in logs:
        if log.provider not in _MYPROFIT:
            continue
        metadata = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
        source = log.provider.value
        source_hash = metadata.get("source_sha256")
        safe_run_id = quote(log.id, safe="")
        # RUNNING alone may mean an in-flight import. A review is actionable
        # only when the existing staging preview has actually been stored.
        if not metadata.get("cancellation") and (log.status in {SyncStatus.FAILED, SyncStatus.PARTIAL} or (
            log.status == SyncStatus.RUNNING and isinstance(metadata.get("staging_rows"), list)
        )):
            pending = log.status == SyncStatus.RUNNING
            partial = log.status == SyncStatus.PARTIAL
            key = f"import:{log.id}:{'review' if pending else 'partial' if partial else 'failure'}"
            if key not in seen:
                seen.add(key)
                items.append({"id": key, "nature": "FINANCIAL_REVIEW" if pending or partial else "TECHNICAL_FAILURE",
                              "severity": "NOT_CLASSIFIED", "state": "PENDING_REVIEW" if pending else "PARTIAL" if partial else "FAILED",
                              "source": source, "competence": None, "run_id": log.id,
                              "reason": "IMPORT_AWAITING_EXPLICIT_CONFIRMATION" if pending else "PARTIAL_CONFIRMATION_ERRORS" if partial else "IMPORT_FAILED",
                              "evidence": {"source_hash_present": isinstance(source_hash, str) and len(source_hash) == 64,
                                           "rows_reported": (metadata.get("parse_report")
                                                             if isinstance(metadata.get("parse_report"), dict)
                                                             else {}).get("total_rows")},
                              "actions": [{"code": "OPEN_IMPORT_REVIEW" if pending else "OPEN_IMPORT_DETAIL",
                                           "href": (f"/governance/imports/review?run={safe_run_id}" if pending
                                                    else f"/governance/imports/{safe_run_id}")}],
                              "detail_api": f"/api/v1/governance/imports/{safe_run_id}",
                              "reference_time": log.start_time.isoformat() if log.start_time else None})
        saved = metadata.get("conflict_resolution")
        if not isinstance(saved, dict):
            saved = {}
        decisions = saved.get("decisions")
        for decision in decisions if isinstance(decisions, list) else []:
            if not isinstance(decision, dict):
                continue
            line = decision.get("source_line_no")
            fingerprint = decision.get("decision_fingerprint")
            if (type(line) is not int or line < 1 or not isinstance(fingerprint, str)
                    or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None):
                continue
            key = f"divergence:{log.id}:{line}:{fingerprint}"
            if key in seen:
                continue
            seen.add(key)
            items.append({"id": key, "nature": "FINANCIAL_DIVERGENCE",
                          "severity": "NOT_CLASSIFIED", "state": "EXCLUDED_FROM_CONFIRMATION",
                          "source": source, "competence": None, "run_id": log.id,
                          "source_line_no": line,
                          "reason": decision.get("conflict_reason") or "DOCUMENTARY_CONFLICT",
                          "evidence": {"source_hash_present": isinstance(source_hash, str) and len(source_hash) == 64,
                                       "decision_recorded": True, "financial_correction": "NOT_PERFORMED"},
                          "actions": [{"code": "VIEW_DIVERGENCE",
                                       "href": f"/governance/imports/review?run={safe_run_id}"}],
                          "detail_api": f"/api/v1/governance/imports/{safe_run_id}/divergences",
                          "reference_time": saved.get("decided_at")})
    def sort_time(item):
        raw = item["reference_time"]
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else datetime.min
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)

    items.sort(key=lambda item: (sort_time(item), item["id"]), reverse=True)
    start = (page - 1) * page_size
    return {"contract": "GOVERNANCE_PENDING.v1", "items": items[start:start + page_size],
            "page": page, "page_size": page_size, "total": len(items),
            "has_next": start + page_size < len(items), "scope": "CERTIFIED_OWNER_MYPROFIT_RUNS",
            "summary": {"financial_review": sum(item["nature"] == "FINANCIAL_REVIEW" for item in items),
                        "technical_failure": sum(item["nature"] == "TECHNICAL_FAILURE" for item in items),
                        "documentary_divergence": sum(item["nature"] == "FINANCIAL_DIVERGENCE" for item in items)}}
