"""Read model for official distribution announcements, separate from paid Income.

The admitted CVM IPE index contains document metadata, not distribution terms.
It can direct a human to evidence, but cannot certify an announced payment.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse


def structure_reviewed_distribution_terms(*, document_url: str, announced_on: str,
                                          com_date: str | None, ex_date: str | None,
                                          planned_payment_dates: tuple[str, ...],
                                          amount_per_unit: str | None, currency: str | None,
                                          instrument_classes: tuple[str, ...],
                                          limitations: tuple[str, ...]) -> dict:
    """Structure human-reviewed terms without admitting a payable Income event.

    This pure model has no database, provider call, or operational registration.
    The caller must supply each term from documentary evidence.
    """
    parsed = urlparse(document_url)
    if parsed.scheme != "https" or parsed.hostname != "www.rad.cvm.gov.br":
        raise ValueError("OFFICIAL_DOCUMENT_URL_REQUIRED")
    try:
        for value in (announced_on, com_date, ex_date, *planned_payment_dates):
            if value is not None:
                date.fromisoformat(value)
        amount = Decimal(amount_per_unit) if amount_per_unit is not None else None
    except (TypeError, ValueError, InvalidOperation):
        raise ValueError("DOCUMENT_TERM_INVALID") from None
    if amount is not None and (not amount.is_finite() or amount < 0 or currency is None):
        raise ValueError("DOCUMENT_AMOUNT_OR_CURRENCY_INVALID")
    if currency is not None and currency not in {"BRL", "USD", "EUR"}:
        raise ValueError("DOCUMENT_CURRENCY_INVALID")
    return {
        "state": "DOCUMENT_REVIEW", "payment_state": "NOT_OBSERVED",
        "document_source": "CVM_OFFICIAL_NOTICE",
        "instrument_mapping": "UNVERIFIED", "distribution_form": None,
        "document_url": document_url, "announced_on": announced_on,
        "com_date": com_date, "ex_date": ex_date,
        "planned_payment_dates": list(planned_payment_dates),
        "amount_per_unit": format(amount, "f") if amount is not None else None,
        "currency": currency, "instrument_classes": list(instrument_classes),
        "limitations": list(limitations),
    }


def read_announced_income_agenda(index: dict) -> dict:
    if index.get("state") != "AVAILABLE":
        return {"state": "SOURCE_UNAVAILABLE", "announced_events": [], "review_documents": [],
                "reason": "CVM_OFFICIAL_INDEX_UNAVAILABLE"}

    latest = {}
    for item in index.get("events", []):
        if item.get("category") != "Aviso aos Acionistas" or item.get("source") != "CVM_IPE":
            continue
        identity = (item.get("issuer_cnpj"), item.get("id"))
        if not all(identity) or not str(item.get("version", "")).isdigit() or not item.get("url"):
            continue
        previous = latest.get(identity)
        if previous is not None and int(previous["version"]) >= int(item["version"]):
            continue
        latest[identity] = {
            "issuer_cnpj": item["issuer_cnpj"], "issuer_cvm_code": item.get("issuer_cvm_code"),
            "document_id": item["id"], "version": item["version"],
            "title": item.get("title"), "document_url": item["url"],
            "delivery_date": item.get("delivery_date"),
            "publication_date": item.get("publication_date"),
            "source": "CVM_IPE", "instrument_mapping": "UNVERIFIED",
            "terms_state": "NOT_EXTRACTED", "payment_state": "NOT_OBSERVED",
        }
    documents = sorted(latest.values(), key=lambda item: (item["delivery_date"] or "", item["document_id"]),
                       reverse=True)
    return {
        "state": "EVIDENCE_REQUIRED", "reason": "DOCUMENT_TERMS_NOT_ADMITTED",
        "announced_events": [], "review_documents": documents,
        "source": "CVM_IPE", "source_url": index.get("source_url"),
        "archive_sha256": index.get("archive_sha256"),
        "acquired_at": index.get("acquired_at"), "coverage": index.get("coverage"),
        "limitations": ["IPE metadata does not prove amount, currency, ex date, COM date or payment date",
                        "Issuer identity does not establish instrument identity",
                        "No announced event is treated as a realized Income payment"],
    }
