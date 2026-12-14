"""Read-only comparison of a staged MyProfit run with its selected destination.

The preview is informational. Confirmation must reassess inside its write
transaction, because a destination can change between preview and confirmation.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
from hashlib import sha256
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.application.use_cases.confirm_myprofit_ativos import normalize_myprofit_position
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel


EVOLUTION_FIELDS = (
    "patrimonio", "pct_mensal", "pct_acumulada", "compras", "vendas",
    "op_finalizadas", "proventos", "ibov_mensal", "ibov_acumulado",
    "cdi_mensal", "cdi_acumulado", "ipca_mensal", "ipca_acumulado",
    "ifix_mensal", "ifix_acumulado", "sp_mensal", "sp_acumulado",
    "idiv_mensal", "idiv_acumulado",
)


def _decimal(value):
    if value is None:
        return None
    try:
        number = Decimal(str(value))
    except (TypeError, ValueError, InvalidOperation):
        return None
    return number if number.is_finite() else None


def _equal_decimal(left, right) -> bool:
    return _decimal(left) == _decimal(right)


def _stored_match(stored, source, scale: int) -> str:
    left, right = _decimal(stored), _decimal(source)
    if left == right:
        return "EXACT"
    if left is None or right is None:
        return "MISSING_SIDE"
    quantum = Decimal(1).scaleb(-scale)
    if right.quantize(quantum, rounding=ROUND_HALF_EVEN) == left:
        return "STORAGE_PRECISION"
    return "DIFFERENT"


async def assess_myprofit_run(session: AsyncSession, log, account_id: str,
                              reference_date: str | None = None) -> dict:
    """Classify source rows without changing the ledger or source run."""
    kind = (log.provider_metadata or {}).get("source_type", log.provider.value)
    rows = (log.provider_metadata or {}).get("staging_rows", [])
    if not account_id or (kind == "MYPROFIT_ATIVOS" and not reference_date):
        raise ValueError("Conta e, para Ativos, data de referência são necessárias à prévia.")
    assets = defaultdict(list)
    for asset in (await session.execute(select(AssetModel))).scalars():
        assets[asset.ticker].append(asset)
    existing = defaultdict(list)
    if kind == "MYPROFIT_ATIVOS":
        records = (await session.execute(select(PositionSnapshotModel).where(
            PositionSnapshotModel.account_id == account_id,
            PositionSnapshotModel.reference_date == reference_date))).scalars()
        for record in records:
            existing[record.asset_id].append(record)
    elif kind == "MYPROFIT_EVOLUCAO":
        records = (await session.execute(select(PortfolioSnapshotModel).where(
            PortfolioSnapshotModel.account_id == account_id))).scalars()
        for record in records:
            existing[record.reference_month].append(record)
    elif kind == "MYPROFIT_PROVENTOS":
        same_event_base = defaultdict(list)
        records = (await session.execute(select(IncomeEventModel).where(
            IncomeEventModel.account_id == account_id))).scalars().all()
        for record in records:
            base = (record.asset_id, record.event_type, record.payment_date.isoformat(),
                    record.ex_date.isoformat() if record.ex_date else None)
            same_event_base[base].append(record)
            existing[(record.asset_id, record.event_type, record.payment_date.isoformat(),
                      record.ex_date.isoformat() if record.ex_date else None,
                      _decimal(record.gross_amount))].append(record)
    else:
        raise ValueError("Tipo MyProfit sem avaliação de destino.")

    # The revision covers the entire staged file and the account destination,
    # including rows that are not conflicts. Any changed row invalidates a
    # previous partial-confirmation decision.
    destination_rows = []
    if kind == "MYPROFIT_PROVENTOS":
        for record in records:
            destination_rows.append((record.id, record.asset_id, record.event_type,
                record.payment_date, record.ex_date, record.gross_amount,
                record.quantity, record.value_per_unit, record.yoc, record.dy,
                record.run_id, record.updated_at))
    items = []
    source_keys: set[tuple] = set()
    for row in rows:
        label = row.get("ticker") if kind == "MYPROFIT_ATIVOS" else (
            row.get("reference_month") if kind == "MYPROFIT_EVOLUCAO" else row.get("ativo"))
        result = {"source_line_no": row.get("source_line_no"), "label": label,
                  "status": "NEW", "reason": None, "record_id": None,
                  "previous_run_id": None}
        source_key = (
            (kind, label) if kind in {"MYPROFIT_ATIVOS", "MYPROFIT_EVOLUCAO"}
            else (kind, label, row.get("tipo"), row.get("data_pgto"),
                  row.get("data_com"), _decimal(row.get("recebido")))
        )
        if source_key in source_keys:
            result.update(status="CONFLICT", reason="DUPLICATE_SOURCE_IDENTITY")
            items.append(result)
            continue
        source_keys.add(source_key)
        matches = []
        if kind == "MYPROFIT_ATIVOS":
            normalized = normalize_myprofit_position(row)
            if not normalized["is_valid"]:
                result.update(status="CONFLICT", reason="INVALID_POSITION")
            elif len(assets[label]) > 1:
                result.update(status="CONFLICT", reason="AMBIGUOUS_ASSET_IDENTITY")
            elif assets[label]:
                matches = existing[assets[label][0].id]
                if len(matches) == 1:
                    record = matches[0]
                    if record.is_manual or not all((
                        _equal_decimal(record.quantity, normalized["quantity"]),
                        _equal_decimal(record.avg_price, normalized["avg_price"]),
                        _equal_decimal(record.current_value, normalized["current_value"]),
                    )):
                        result.update(status="CONFLICT", reason="POSITION_DIFFERS_OR_MANUAL")
        elif kind == "MYPROFIT_EVOLUCAO":
            matches = existing[row.get("reference_month")]
            if len(matches) == 1:
                record = matches[0]
                comparisons = [_stored_match(getattr(record, field), row.get(field),
                                             2 if field in {"patrimonio", "compras", "vendas", "op_finalizadas", "proventos"} else 4)
                               for field in EVOLUTION_FIELDS]
                differing = {field: {"existing": str(getattr(record, field)) if getattr(record, field) is not None else None,
                                     "source": str(row.get(field)) if row.get(field) is not None else None,
                                     "match": match}
                             for field, match in zip(EVOLUTION_FIELDS, comparisons) if match != "EXACT"}
                if "DIFFERENT" in comparisons:
                    result.update(status="CONFLICT", reason="MONTHLY_VALUES_DIFFER",
                                  comparison={"reference_month": row.get("reference_month"),
                                              "fields": differing, "existing_run_id": record.run_id,
                                              "source_run_id": log.id})
                elif any(value != "EXACT" for value in comparisons):
                    result.update(status="EXISTING_LIMITED_EVIDENCE", reason="SOURCE_ABSENCE_OR_LEGACY_STORAGE_SCALE",
                                  comparison={"reference_month": row.get("reference_month"),
                                              "fields": differing, "existing_run_id": record.run_id,
                                              "source_run_id": log.id})
        else:
            candidates = assets[label]
            if len(candidates) > 1:
                result.update(status="CONFLICT", reason="AMBIGUOUS_ASSET_IDENTITY")
            elif candidates:
                key = (candidates[0].id, row.get("tipo"), row.get("data_pgto"),
                       row.get("data_com"), _decimal(row.get("recebido")))
                matches = existing[key]
                if not matches and same_event_base[key[:4]]:
                    prior = same_event_base[key[:4]]
                    if len(prior) != 1:
                        result.update(status="CONFLICT", reason="AMBIGUOUS_DESTINATION",
                                      candidate_count=len(prior))
                    else:
                        record = prior[0]
                        old_amount = _decimal(record.gross_amount)
                        new_amount = _decimal(row.get("recebido"))
                        result.update(status="CONFLICT", reason="PAYMENT_AMOUNT_DIFFERS",
                                      record_id=record.id, previous_run_id=record.run_id,
                                      comparison={
                                          "account_id": account_id, "asset": label,
                                          "event_type": row.get("tipo"),
                                          "payment_date": row.get("data_pgto"),
                                          "ex_date": row.get("data_com"),
                                          "existing_amount": str(old_amount) if old_amount is not None else None,
                                          "source_amount": str(new_amount) if new_amount is not None else None,
                                          "difference": str(new_amount - old_amount) if old_amount is not None and new_amount is not None else None,
                                          "existing_currency": None,
                                          "source_presentation_currency": row.get("presentation_currency_source") or row.get("moeda_recebido_fonte"),
                                          "payment_currency": None,
                                          "existing_quantity": str(record.quantity) if record.quantity is not None else None,
                                          "source_quantity": str(row.get("cotas")) if row.get("cotas") is not None else None,
                                          "existing_value_per_unit": str(record.value_per_unit) if record.value_per_unit is not None else None,
                                          "source_value_per_unit": str(row.get("valor_por_cota")) if row.get("valor_por_cota") is not None else None,
                                      })
                elif len(matches) == 1:
                    comparisons = [
                        _stored_match(matches[0].quantity, row.get("cotas"), 8),
                        _stored_match(matches[0].value_per_unit, row.get("valor_por_cota"), 8),
                        _stored_match(matches[0].yoc, row.get("yoc"), 4),
                        _stored_match(matches[0].dy, row.get("dy"), 4),
                    ]
                    if "DIFFERENT" in comparisons or "MISSING_SIDE" in comparisons[:2]:
                        result.update(status="CONFLICT", reason="EVENT_VALUES_DIFFER")
                    elif any(value != "EXACT" for value in comparisons):
                        result.update(status="EXISTING_LIMITED_EVIDENCE", reason="AUXILIARY_FIELDS_OR_LEGACY_STORAGE_SCALE")
        if len(matches) > 1:
            result.update(status="CONFLICT", reason="AMBIGUOUS_DESTINATION")
        elif len(matches) == 1 and result["status"] in {"NEW", "EXISTING_LIMITED_EVIDENCE"}:
            record = matches[0]
            result.update(status="EXISTING_NEW_EVIDENCE" if result["status"] == "NEW" else result["status"],
                          record_id=getattr(record, "id", None), previous_run_id=record.run_id)
            if kind == "MYPROFIT_EVOLUCAO":
                result["record_id"] = f"{account_id}:{record.reference_month}"
        items.append(result)
    assessment = _result(items)
    source_hash = (log.provider_metadata or {}).get("source_sha256")
    assessment["source_sha256"] = source_hash
    if kind == "MYPROFIT_PROVENTOS":
        revision_source = {"contract": "CONF-01", "run_id": log.id,
            "source_sha256": source_hash, "account_id": account_id,
            "staging_rows": rows, "destination": sorted(destination_rows, key=lambda record: str(record[0]))}
        assessment["revision"] = sha256(json.dumps(
            revision_source, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()
        for item in items:
            if item["status"] == "CONFLICT" and item["reason"] == "PAYMENT_AMOUNT_DIFFERS" and item.get("record_id"):
                item["decision_fingerprint"] = sha256(json.dumps({
                    "revision": assessment["revision"], "line": item["source_line_no"],
                    "record_id": item["record_id"], "comparison": item["comparison"],
                }, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()
    declarations = (log.provider_metadata or {}).get("declarations") or {}
    warnings = []
    if kind in {"MYPROFIT_PROVENTOS", "MYPROFIT_EVOLUCAO"} and declarations.get("effective_date"):
        warnings.append("A data efetiva global legada não substitui a data de cada linha.")
    if declarations.get("native_currency"):
        warnings.append("A moeda nativa global legada não certifica instrumento nem moeda de pagamento.")
    assessment["declaration_warnings"] = warnings
    return assessment


def _result(items: list[dict]) -> dict:
    counts = Counter(item["status"] for item in items)
    return {"state": "BLOCKED" if counts["CONFLICT"] else "READY",
            "new": counts["NEW"], "existing_new_evidence": counts["EXISTING_NEW_EVIDENCE"],
            "existing_limited_evidence": counts["EXISTING_LIMITED_EVIDENCE"],
            "conflicts": counts["CONFLICT"], "items": items}


def resolve_proventos_exclusions(assessment: dict, decisions: list[dict], *,
                                 expected_revision: str | None,
                                 acknowledge_partial: bool) -> dict:
    """Evaluate explicit exclusions without changing the assessment or ledger."""
    result = dict(assessment)
    result["excluded_conflicts"] = 0
    result["unresolved_conflicts"] = assessment["conflicts"]
    if not decisions:
        return result
    source_hash = assessment.get("source_sha256")
    if not isinstance(source_hash, str) or len(source_hash) != 64 or any(ch not in "0123456789abcdef" for ch in source_hash):
        raise ValueError("CONFLICT_SOURCE_HASH_UNAVAILABLE")
    if not acknowledge_partial or not expected_revision or expected_revision != assessment.get("revision"):
        raise ValueError("CONFLICT_DECISION_STALE_OR_UNACKNOWLEDGED")
    conflicts = {item["source_line_no"]: item for item in assessment["items"] if item["status"] == "CONFLICT"}
    seen = set()
    approved = []
    for decision in decisions:
        line = decision["source_line_no"]
        reason = decision["reason"].strip()
        item = conflicts.get(line)
        if (line in seen or not reason or len(reason) > 500 or item is None
                or item.get("reason") != "PAYMENT_AMOUNT_DIFFERS"
                or not item.get("record_id")
                or decision["decision_fingerprint"] != item.get("decision_fingerprint")):
            raise ValueError("CONFLICT_DECISION_INELIGIBLE_OR_STALE")
        seen.add(line)
        approved.append({"source_line_no": line, "decision_fingerprint": item["decision_fingerprint"],
                         "record_id": item["record_id"], "reason": reason,
                         "conflict_reason": item["reason"], "comparison": item["comparison"]})
    result["excluded_conflicts"] = len(approved)
    result["unresolved_conflicts"] = assessment["conflicts"] - len(approved)
    result["state"] = "READY" if result["unresolved_conflicts"] == 0 else "BLOCKED"
    result["partial_confirmation"] = bool(approved)
    result["decision_preview"] = approved
    result["decision_digest"] = sha256(json.dumps({"revision": assessment["revision"],
        "decisions": approved}, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()
    return result
