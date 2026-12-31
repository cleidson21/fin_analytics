"""Governed effects preview engine for Data Hub 01 / 01.1.1 (OFX XML, OFX SGML, versioned CSV).

Guarantees (P0/P1/P2):
- Purely read-only: NEVER writes to transactions, accounts, sync_logs, or financial tables.
- Distinguishes all 10 governed classifications:
  NEW_ENTRY, EXACT_DUPLICATE, PROBABLE_DUPLICATE, IDENTITY_DIVERGENCE,
  AMOUNT_DIVERGENCE, DATE_DIVERGENCE, UNLINKED_ACCOUNT, INCOMPATIBLE_CURRENCY,
  INVALID_ROW, and INCOMPLETE_COVERAGE.
- Namespaced composite identity: (source_namespace, institution_code, external_account_id, fitid).
  Separates OFX, CSV, PIERRE, PLUGGY, and future providers; NEVER uses `None` as a wildcard.
- Equal FITIDs across distinct accounts or institutions are distinct identities, NOT collisions.
  Cross-account conflict is flagged ONLY when the exact composite identity already exists on
  another canonical account.
- Cross-provider coincidences (e.g., Pierre vs OFX) are NEVER classified as EXACT_DUPLICATE;
  they are surfaced as PROBABLE_DUPLICATE for explicit human review.
- NEVER auto-deduplicates rows or infers grouped installment purchases from individual entries.
- Deterministic preview_digest (SHA-256) binds document, scope, authorization, every item's
  prior_comparison (including prior values, provider, identity, and record_version), AND a
  canonical digest of the linked account's consulted ledger baseline so any relevant post-preview
  change invalidates the digest.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Sequence
from uuid import UUID

from sqlalchemy import inspect as sa_inspect, select
from sqlalchemy.orm import Session

from backend.domains.data_hub.authorization import DataHubAuthorizationContext
from backend.domains.data_hub.contracts import (
    ParseResult,
    PreviewEffectKind,
    StagedUniversalEntry,
)
from backend.domains.data_hub.ledger_identity import (
    LedgerAccountRef,
    decimal_or_none,
    make_account_key,
    owner_key,
    parse_account_key,
    signed_ledger_amount,
)
from backend.domains.data_hub.models import DataHubObservedEntryModel
from backend.domains.pierre.models import Transaction as PierreTransaction


@dataclass(frozen=True)
class ExistingBaselineRecord:
    """Normalized read-only projection of an owner's existing transaction for preview comparison."""

    record_id: str
    canonical_account_id: str
    provider: str
    external_id: str | None
    institution_code: str | None
    external_account_id: str | None
    effective_date: date
    amount: Decimal
    currency: str
    description: str
    record_version: str | None = None


def normalize_provider_namespace(provider: str | None) -> str:
    """Map provider/source identifiers to explicit non-overlapping namespaces."""
    raw = (provider or "").strip().upper()
    if raw in ("OFX", "OFX_XML", "OFX_SGML", "DATA_HUB_OFX"):
        return "OFX"
    if raw in ("CSV", "CSV_VERSIONED", "DATA_HUB_CSV"):
        return "CSV"
    if raw.startswith("DATA_HUB_"):
        return raw.removeprefix("DATA_HUB_") or "UNKNOWN"
    return raw or "UNKNOWN"


def _normalize_desc(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _canonical_decimal_str(value: Decimal) -> str:
    normalized = value.normalize()
    text = format(normalized, "f")
    return "0" if text in ("-0", "-0.0", "0.0") else text


def _entry_fingerprint(entry: StagedUniversalEntry) -> str:
    payload = {
        "row": entry.row_number,
        "ns": entry.source_namespace,
        "inst": entry.institution_code,
        "acct": entry.external_account_id,
        "fitid": entry.fitid,
        "date": entry.effective_date.isoformat(),
        "amount": format(entry.amount, "f"),
        "currency": entry.currency,
        "type": entry.entry_type,
        "sha": entry.document_sha256,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def _baseline_prior_dict(rec: ExistingBaselineRecord) -> dict[str, Any]:
    return {
        "origin": "EXISTING_LEDGER",
        "record_id": rec.record_id,
        "provider": normalize_provider_namespace(rec.provider),
        "external_id": rec.external_id,
        "institution_code": rec.institution_code,
        "external_account_id": rec.external_account_id,
        "effective_date": rec.effective_date.isoformat(),
        "amount": format(rec.amount, "f"),
        "currency": rec.currency,
        "description": rec.description,
        "record_version": rec.record_version,
    }


def _baseline_composite_key(rec: ExistingBaselineRecord) -> tuple[str, str, str, str] | None:
    """Exact namespaced composite identity — NEVER treats None as a wildcard."""
    if not rec.external_id or not rec.institution_code or not rec.external_account_id:
        return None
    return (
        normalize_provider_namespace(rec.provider),
        rec.institution_code.strip(),
        rec.external_account_id.strip(),
        rec.external_id.strip(),
    )


def load_owner_baseline_records(
    db: Session,
    *,
    owner_id: UUID,
    linked_account_key: str | None = None,
    min_date: date | None = None,
    max_date: date | None = None,
) -> list[ExistingBaselineRecord]:
    """Read-only baseline: certified Pierre rows of the linked account + all Data Hub observed facts.

    Pierre rows keep their own namespace and carry NO institution/external-account identity, so
    they can never satisfy an exact OFX/CSV composite identity; they only produce probable-duplicate
    review signals. Observed facts keep their full namespaced composite identity. Nothing is
    written, and nothing here changes how the Pierre ledger is certified or consumed.
    """
    records: list[ExistingBaselineRecord] = []

    if linked_account_key:
        ref: LedgerAccountRef = parse_account_key(linked_account_key)
        stmt = select(PierreTransaction).where(
            PierreTransaction.account_provider == ref.provider,
            PierreTransaction.account_external_id == ref.external_id,
        )
        if min_date is not None:
            stmt = stmt.where(PierreTransaction.date >= datetime.combine(min_date, datetime.min.time()))
        if max_date is not None:
            stmt = stmt.where(PierreTransaction.date <= datetime.combine(max_date, datetime.max.time()))
        for row in db.execute(stmt.order_by(PierreTransaction.provider, PierreTransaction.external_id)).scalars():
            amount = signed_ledger_amount(row.type, Decimal(str(row.amount)))
            version = hashlib.sha256(
                json.dumps(
                    [
                        str(row.amount), str(row.currency), row.date.isoformat(), str(row.status),
                        str(row.type), str(row.description), str(row.governance_status),
                        str(row.economic_classification), str(row.custom_description),
                    ],
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()[:24]
            records.append(
                ExistingBaselineRecord(
                    record_id=f"ledger:{row.provider}:{row.external_id}",
                    canonical_account_id=make_account_key(row.account_provider, row.account_external_id),
                    provider=str(row.provider),
                    external_id=str(row.external_id),
                    institution_code=None,
                    external_account_id=None,
                    effective_date=row.date.date() if isinstance(row.date, datetime) else row.date,
                    amount=amount,
                    currency=str(row.currency or "").upper(),
                    description=str(row.description or ""),
                    record_version=version,
                )
            )

    # Preview must keep working on a ledger where the Data Hub migration is not applied yet.
    if not sa_inspect(db.get_bind()).has_table(DataHubObservedEntryModel.__tablename__):
        return records

    observed_stmt = select(DataHubObservedEntryModel).where(
        DataHubObservedEntryModel.owner_id == owner_key(owner_id)
    )
    if min_date is not None:
        observed_stmt = observed_stmt.where(DataHubObservedEntryModel.effective_date >= min_date.isoformat())
    if max_date is not None:
        observed_stmt = observed_stmt.where(DataHubObservedEntryModel.effective_date <= max_date.isoformat())
    for obs in db.execute(observed_stmt.order_by(DataHubObservedEntryModel.id)).scalars():
        amount = decimal_or_none(obs.amount_decimal_text)
        if amount is None:
            continue
        records.append(
            ExistingBaselineRecord(
                record_id=f"observed:{obs.id}",
                canonical_account_id=make_account_key(obs.canonical_provider, obs.canonical_external_id),
                provider=str(obs.source_namespace),
                external_id=obs.fitid,
                institution_code=obs.institution_code,
                external_account_id=obs.external_account_id,
                effective_date=date.fromisoformat(obs.effective_date),
                amount=amount,
                currency=str(obs.currency).upper(),
                description=str(obs.description or ""),
                record_version=obs.admitted_at,
            )
        )
    return records


def _probable_dup_signature(
    eff_date: date, amount: Decimal, currency: str, description: str
) -> tuple[date, str, str, str]:
    return (eff_date, _canonical_decimal_str(amount), currency, _normalize_desc(description))


def _economic_tuple(eff_date: date, amount: Decimal, currency: str) -> tuple[date, str, str]:
    return (eff_date, _canonical_decimal_str(amount), currency)


def _compute_baseline_snapshot_digest(records: Sequence[ExistingBaselineRecord]) -> str:
    """Canonical SHA-256 over all relevant baseline facts consulted on the linked account."""
    canonical_rows = sorted(
        (
            rec.record_id,
            rec.canonical_account_id,
            normalize_provider_namespace(rec.provider),
            rec.external_id or "",
            rec.institution_code or "",
            rec.external_account_id or "",
            rec.effective_date.isoformat(),
            _canonical_decimal_str(rec.amount),
            rec.currency,
            rec.description,
            rec.record_version or "",
        )
        for rec in records
    )
    return hashlib.sha256(
        json.dumps(canonical_rows, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def build_universal_preview(
    parse_result: ParseResult,
    *,
    auth_ctx: DataHubAuthorizationContext,
    baseline_records: Sequence[ExistingBaselineRecord] = (),
    link_snapshot: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Produce a complete, deterministic, non-mutating governed preview of effects."""
    evaluated_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    linked_acct = auth_ctx.linked_account
    declared = parse_result.scope.declared_currency
    if link_snapshot and link_snapshot.get("currency_code"):
        expected_currency = str(link_snapshot["currency_code"])
    elif linked_acct is None or not linked_acct.observed_currencies:
        expected_currency = declared
    elif declared in linked_acct.observed_currencies:
        expected_currency = declared
    else:
        expected_currency = linked_acct.observed_currencies[0]

    # Index baseline strictly with namespace & composite identity separation
    linked_baseline: list[ExistingBaselineRecord] = []
    linked_by_composite: dict[tuple[str, str, str, str], list[ExistingBaselineRecord]] = {}
    linked_same_ns_by_fitid: dict[tuple[str, str], list[ExistingBaselineRecord]] = {}
    linked_by_probable: dict[tuple[date, str, str, str], list[ExistingBaselineRecord]] = {}
    linked_by_economic: dict[tuple[date, str, str], list[ExistingBaselineRecord]] = {}
    other_account_by_composite: dict[tuple[str, str, str, str], list[ExistingBaselineRecord]] = {}

    linked_acct_id_norm = linked_acct.account_id if linked_acct is not None else None

    for rec in baseline_records:
        rec_ns = normalize_provider_namespace(rec.provider)
        comp_key = _baseline_composite_key(rec)
        rec_acct_norm = rec.canonical_account_id
        if linked_acct_id_norm is not None and rec_acct_norm == linked_acct_id_norm:
            linked_baseline.append(rec)
            if comp_key is not None:
                linked_by_composite.setdefault(comp_key, []).append(rec)
            if rec.external_id:
                linked_same_ns_by_fitid.setdefault((rec_ns, rec.external_id.strip()), []).append(rec)
            sig = _probable_dup_signature(
                rec.effective_date, rec.amount, rec.currency, rec.description
            )
            linked_by_probable.setdefault(sig, []).append(rec)
            linked_by_economic.setdefault(
                _economic_tuple(rec.effective_date, rec.amount, rec.currency), []
            ).append(rec)
        else:
            # P1: Only exact composite identity (namespace, institution, external_account, fitid)
            # on a DIFFERENT canonical account indicates an incompatible link conflict.
            # Equal FITID across distinct external accounts/institutions is NOT a collision.
            if comp_key is not None:
                other_account_by_composite.setdefault(comp_key, []).append(rec)

    seen_in_file_by_key: dict[tuple[str, str, str, str], StagedUniversalEntry] = {}
    seen_in_file_probable: dict[tuple[date, str, str, str], StagedUniversalEntry] = {}

    counts: dict[str, int] = {kind.value: 0 for kind in PreviewEffectKind}
    items: list[dict[str, Any]] = []
    coverage_gaps: list[str] = list(parse_result.coverage_notes)

    if linked_acct is None and "UNLINKED_CANONICAL_ACCOUNT" not in coverage_gaps:
        coverage_gaps.append("UNLINKED_CANONICAL_ACCOUNT")
    if parse_result.invalid_rows and "INVALID_ROWS_PRESENT" not in coverage_gaps:
        coverage_gaps.append("INVALID_ROWS_PRESENT")

    cross_account_collisions = 0

    for entry in parse_result.entries:
        secondary_flags: list[str] = []
        reason_code: str | None = None
        matched_reference: str | None = None
        prior_comparison: dict[str, Any] | None = None

        entry_ns = entry.source_namespace
        comp_key = entry.composite_identity_key
        prob_sig = _probable_dup_signature(
            entry.effective_date, entry.amount, entry.currency, entry.description
        )
        econ_key = _economic_tuple(entry.effective_date, entry.amount, entry.currency)

        # Cross-account composite identity conflict check (ONLY exact same 4-tuple on another canonical account)
        cross_acct_matches = other_account_by_composite.get(comp_key, []) if comp_key else []
        if cross_acct_matches:
            secondary_flags.append("CROSS_ACCOUNT_IDENTITY_CONFLICT")
            cross_account_collisions += 1
            if "CROSS_ACCOUNT_IDENTITY_CONFLICT" not in coverage_gaps:
                coverage_gaps.append("CROSS_ACCOUNT_IDENTITY_CONFLICT")

        if entry.formula_injection_flagged:
            secondary_flags.append("CSV_FORMULA_NEUTRALIZED")

        # 1. Currency compatibility check
        if entry.currency != expected_currency or entry.currency != parse_result.scope.declared_currency:
            effect = PreviewEffectKind.INCOMPATIBLE_CURRENCY
            reason_code = "CURRENCY_MISMATCH_WITH_SCOPE_OR_ACCOUNT"
            if linked_acct is None:
                secondary_flags.append("UNLINKED_CANONICAL_ACCOUNT")
        # 2. Namespaced composite identity evaluation
        elif comp_key is not None:
            if comp_key in seen_in_file_by_key:
                first_in_file = seen_in_file_by_key[comp_key]
                effect, reason_code = _classify_pair_divergence(
                    first_in_file.effective_date,
                    first_in_file.amount,
                    first_in_file.currency,
                    entry.effective_date,
                    entry.amount,
                    entry.currency,
                    in_file=True,
                )
                matched_reference = f"file_row:{first_in_file.row_number}"
                prior_comparison = {
                    "origin": "IN_FILE",
                    "row_number": first_in_file.row_number,
                    "provider": first_in_file.source_namespace,
                    "effective_date": first_in_file.effective_date.isoformat(),
                    "amount": format(first_in_file.amount, "f"),
                    "currency": first_in_file.currency,
                }
            else:
                seen_in_file_by_key[comp_key] = entry
                exact_baseline_matches = linked_by_composite.get(comp_key, [])
                same_ns_fitid_matches = linked_same_ns_by_fitid.get((entry_ns, entry.fitid or ""), [])
                # Cross-provider economic coincidence on linked canonical account (NEVER exact duplicate)
                cross_provider_candidates = [
                    rec
                    for rec in linked_by_economic.get(econ_key, [])
                    if normalize_provider_namespace(rec.provider) != entry_ns
                    and (
                        (entry.fitid and rec.external_id == entry.fitid)
                        or _normalize_desc(rec.description) == _normalize_desc(entry.description)
                        or not _normalize_desc(entry.description)
                    )
                ]

                if len(exact_baseline_matches) > 1:
                    effect = PreviewEffectKind.IDENTITY_DIVERGENCE
                    reason_code = "MULTIPLE_BASELINE_MATCHES_FOR_COMPOSITE_IDENTITY"
                    prior = exact_baseline_matches[0]
                    matched_reference = prior.record_id
                    prior_comparison = _baseline_prior_dict(prior)
                elif len(exact_baseline_matches) == 1:
                    prior = exact_baseline_matches[0]
                    effect, reason_code = _classify_pair_divergence(
                        prior.effective_date,
                        prior.amount,
                        prior.currency,
                        entry.effective_date,
                        entry.amount,
                        entry.currency,
                        in_file=False,
                    )
                    matched_reference = prior.record_id
                    prior_comparison = _baseline_prior_dict(prior)
                elif same_ns_fitid_matches:
                    # Same source namespace and FITID on linked account, but institution/external_account
                    # is missing or conflicts (None is NEVER a wildcard for exact identity)
                    prior = same_ns_fitid_matches[0]
                    effect = PreviewEffectKind.IDENTITY_DIVERGENCE
                    reason_code = "FITID_INSTITUTION_OR_EXTERNAL_ACCOUNT_CONFLICT"
                    matched_reference = prior.record_id
                    prior_comparison = _baseline_prior_dict(prior)
                elif prob_sig in linked_by_probable:
                    prior = linked_by_probable[prob_sig][0]
                    prior_ns = normalize_provider_namespace(prior.provider)
                    effect = PreviewEffectKind.PROBABLE_DUPLICATE
                    reason_code = (
                        "CROSS_PROVIDER_PROBABLE_DUPLICATE"
                        if prior_ns != entry_ns
                        else "PROBABLE_DUPLICATE_EXISTING_DISTINCT_FITID"
                    )
                    matched_reference = prior.record_id
                    prior_comparison = _baseline_prior_dict(prior)
                elif cross_provider_candidates:
                    prior = cross_provider_candidates[0]
                    effect = PreviewEffectKind.PROBABLE_DUPLICATE
                    reason_code = "CROSS_PROVIDER_PROBABLE_DUPLICATE"
                    matched_reference = prior.record_id
                    prior_comparison = _baseline_prior_dict(prior)
                elif prob_sig in seen_in_file_probable:
                    first_prob = seen_in_file_probable[prob_sig]
                    effect = PreviewEffectKind.PROBABLE_DUPLICATE
                    reason_code = "PROBABLE_DUPLICATE_IN_FILE_DISTINCT_FITID"
                    matched_reference = f"file_row:{first_prob.row_number}"
                    prior_comparison = {
                        "origin": "IN_FILE",
                        "row_number": first_prob.row_number,
                        "provider": first_prob.source_namespace,
                        "effective_date": first_prob.effective_date.isoformat(),
                        "amount": format(first_prob.amount, "f"),
                        "currency": first_prob.currency,
                    }
                elif linked_acct is None:
                    effect = PreviewEffectKind.UNLINKED_ACCOUNT
                    reason_code = "CANONICAL_ACCOUNT_NOT_LINKED"
                elif cross_acct_matches:
                    prior = cross_acct_matches[0]
                    effect = PreviewEffectKind.IDENTITY_DIVERGENCE
                    reason_code = "CROSS_ACCOUNT_IDENTITY_CONFLICT"
                    matched_reference = prior.record_id
                    prior_comparison = _baseline_prior_dict(prior)
                else:
                    effect = PreviewEffectKind.NEW_ENTRY
                    reason_code = "ELIGIBLE_NEW_ENTRY_PREVIEW"
            seen_in_file_probable.setdefault(prob_sig, entry)
        else:
            # 3. Missing FITID: NEVER auto-deduplicate; surface probable duplicate or identity divergence
            if prob_sig in linked_by_probable:
                prior = linked_by_probable[prob_sig][0]
                prior_ns = normalize_provider_namespace(prior.provider)
                effect = PreviewEffectKind.PROBABLE_DUPLICATE
                reason_code = (
                    "CROSS_PROVIDER_PROBABLE_DUPLICATE"
                    if prior_ns != entry_ns
                    else "NO_FITID_PROBABLE_DUPLICATE_EXISTING"
                )
                matched_reference = prior.record_id
                prior_comparison = _baseline_prior_dict(prior)
            elif prob_sig in seen_in_file_probable:
                first_prob = seen_in_file_probable[prob_sig]
                effect = PreviewEffectKind.PROBABLE_DUPLICATE
                reason_code = "NO_FITID_PROBABLE_DUPLICATE_IN_FILE"
                matched_reference = f"file_row:{first_prob.row_number}"
                prior_comparison = {
                    "origin": "IN_FILE",
                    "row_number": first_prob.row_number,
                    "provider": first_prob.source_namespace,
                    "effective_date": first_prob.effective_date.isoformat(),
                    "amount": format(first_prob.amount, "f"),
                    "currency": first_prob.currency,
                }
            elif linked_acct is None:
                effect = PreviewEffectKind.UNLINKED_ACCOUNT
                reason_code = "CANONICAL_ACCOUNT_NOT_LINKED_AND_NO_FITID"
                secondary_flags.append("MISSING_FITID")
            else:
                effect = PreviewEffectKind.IDENTITY_DIVERGENCE
                reason_code = "MISSING_FITID_REQUIRES_EXPLICIT_REVIEW"
            seen_in_file_probable.setdefault(prob_sig, entry)

        counts[effect.value] += 1
        items.append(
            {
                "row_number": entry.row_number,
                "effect": effect.value,
                "reason_code": reason_code,
                "secondary_flags": secondary_flags,
                "source_namespace": entry_ns,
                "identity_key": list(comp_key) if comp_key else None,
                "institution_code": entry.institution_code,
                "external_account_id": entry.external_account_id,
                "fitid": entry.fitid,
                "effective_date": entry.effective_date.isoformat(),
                "competence_month": entry.competence_month,
                "currency": entry.currency,
                "entry_type": entry.entry_type,
                "amount": format(entry.amount, "f"),
                "description": entry.description,
                "formula_injection_flagged": entry.formula_injection_flagged,
                "matched_reference": matched_reference,
                "prior_comparison": prior_comparison,
                "row_fingerprint": _entry_fingerprint(entry),
            }
        )

    # Append invalid rows explicitly so nothing is silently skipped
    invalid_row_items: list[dict[str, Any]] = []
    for inv in parse_result.invalid_rows:
        counts[PreviewEffectKind.INVALID_ROW.value] += 1
        invalid_row_items.append(
            {
                "row_number": inv.row_number,
                "effect": PreviewEffectKind.INVALID_ROW.value,
                "error_code": inv.error_code,
                "field_name": inv.field_name,
            }
        )

    if coverage_gaps:
        coverage_state = PreviewEffectKind.INCOMPLETE_COVERAGE.value
        counts[PreviewEffectKind.INCOMPLETE_COVERAGE.value] = len(coverage_gaps)
    else:
        coverage_state = "COMPLETE"
        counts[PreviewEffectKind.INCOMPLETE_COVERAGE.value] = 0

    # P0: Bind preview_digest to full consulted ledger baseline, prior values, versions, and authorization
    baseline_snapshot_digest = _compute_baseline_snapshot_digest(linked_baseline)
    cross_account_snapshot_digest = _compute_baseline_snapshot_digest(
        [rec for recs in other_account_by_composite.values() for rec in recs]
    )
    digest_material = {
        "contract": "DATA_HUB_UNIVERSAL_PREVIEW.v1.1",
        "document_sha256": parse_result.document_sha256,
        "file_format": parse_result.file_format.value,
        "parser_id": parse_result.parser_id,
        "parser_version": parse_result.parser_version,
        "layout_id": parse_result.scope.layout_id,
        "encoding_used": parse_result.scope.encoding_used,
        "institution_code": parse_result.scope.institution_code,
        "external_account_id": parse_result.scope.external_account_id,
        "declared_currency": parse_result.scope.declared_currency,
        "authorization": {
            "owner_id": str(auth_ctx.owner_id),
            "scope_boundary": auth_ctx.scope_boundary,
            "link_state": auth_ctx.link_state,
            "linked_account": (
                {
                    "account_id": linked_acct.account_id,
                    "provider": linked_acct.provider,
                    "currency_code": linked_acct.currency_code,
                    "is_active": linked_acct.is_active,
                }
                if linked_acct is not None
                else None
            ),
            "link_snapshot": link_snapshot,
        },
        "baseline_snapshot_digest": baseline_snapshot_digest,
        "cross_account_snapshot_digest": cross_account_snapshot_digest,
        "coverage_gaps": coverage_gaps,
        "counts": counts,
        "items_evidence": [
            {
                "row_number": item["row_number"],
                "effect": item["effect"],
                "reason_code": item["reason_code"],
                "secondary_flags": item["secondary_flags"],
                "row_fingerprint": item["row_fingerprint"],
                "matched_reference": item["matched_reference"],
                "prior_comparison": item["prior_comparison"],
            }
            for item in items
        ],
        "invalid_rows": [
            (inv["row_number"], inv["error_code"], inv["field_name"]) for inv in invalid_row_items
        ],
    }
    preview_digest = hashlib.sha256(
        json.dumps(digest_material, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    idempotency_key = hashlib.sha256(
        f"{auth_ctx.owner_id}:{parse_result.document_sha256}:{parse_result.file_format.value}:{parse_result.scope.layout_id or ''}:{linked_acct.account_id if linked_acct else 'UNLINKED'}".encode("utf-8")
    ).hexdigest()[:32]

    divergences = [
        item
        for item in items
        if item["effect"]
        not in (PreviewEffectKind.NEW_ENTRY.value, PreviewEffectKind.EXACT_DUPLICATE.value)
    ]

    # Exact Decimal summary of the uploaded file alone (never mixed across currencies, never certified ledger)
    inflow_total = Decimal("0.00")
    outflow_total = Decimal("0.00")
    inflow_count = 0
    outflow_count = 0
    observed_currencies: set[str] = set()
    entry_dates: list[date] = []
    for entry in parse_result.entries:
        observed_currencies.add(entry.currency)
        entry_dates.append(entry.effective_date)
        if entry.amount >= 0:
            inflow_total += entry.amount
            inflow_count += 1
        else:
            outflow_total += entry.amount
            outflow_count += 1
    mixed_currencies = len(observed_currencies) > 1
    single_currency = (
        next(iter(observed_currencies))
        if len(observed_currencies) == 1
        else parse_result.scope.declared_currency
    )
    observed_totals = {
        "authority": "OBSERVED_FILE_ONLY",
        "in_certified_ledger": False,
        "used_by_budget_or_balance_engines": False,
        "total_entries": len(parse_result.entries),
        "inflow_count": inflow_count,
        "outflow_count": outflow_count,
        "inflow_total": None if mixed_currencies else format(inflow_total, "f"),
        "outflow_total": None if mixed_currencies else format(outflow_total, "f"),
        "net_total": None if mixed_currencies else format(inflow_total + outflow_total, "f"),
        "currency": None if mixed_currencies else single_currency,
        "mixed_currencies": mixed_currencies,
        "observed_currencies": sorted(observed_currencies),
        "earliest_entry_date": min(entry_dates).isoformat() if entry_dates else None,
        "latest_entry_date": max(entry_dates).isoformat() if entry_dates else None,
    }

    return {
        "contract": "DATA_HUB_UNIVERSAL_PREVIEW.v1",
        "evaluated_at": evaluated_at.isoformat(),
        "idempotency_key": idempotency_key,
        "preview_digest": preview_digest,
        "baseline_snapshot_digest": baseline_snapshot_digest,
        "observed_totals": observed_totals,
        "document": {
            "file_format": parse_result.file_format.value,
            "parser_id": parse_result.parser_id,
            "parser_version": parse_result.parser_version,
            "document_sha256": parse_result.document_sha256,
            "byte_size": parse_result.byte_size,
            "encoding_used": parse_result.scope.encoding_used,
            "layout_id": parse_result.scope.layout_id,
            "total_rows_seen": parse_result.total_rows_seen,
            "valid_rows_parsed": len(parse_result.entries),
            "invalid_rows_count": len(parse_result.invalid_rows),
            "formula_warnings_count": parse_result.formula_warnings_count,
        },
        "source_identity": {
            "institution_code": parse_result.scope.institution_code,
            "external_account_id": parse_result.scope.external_account_id,
            "declared_currency": parse_result.scope.declared_currency,
            "document_institution": parse_result.scope.document_institution,
            "document_account_id": parse_result.scope.document_account_id,
            "document_account_type": parse_result.scope.document_account_type,
            "document_currency": parse_result.scope.document_currency,
            "statement_start_date": (
                parse_result.scope.statement_start_date.isoformat()
                if parse_result.scope.statement_start_date
                else None
            ),
            "statement_end_date": (
                parse_result.scope.statement_end_date.isoformat()
                if parse_result.scope.statement_end_date
                else None
            ),
            "ownership_proven": False,
        },
        "authorization": auth_ctx.to_public_dict(),
        "coverage": {
            "state": coverage_state,
            "gaps": coverage_gaps,
            "baseline_compared": linked_acct is not None,
            "baseline_records_consulted": len(linked_baseline),
            "cross_account_fitid_collisions": cross_account_collisions,
            "installment_grouping_inferred": False,
            "auto_deduplication_applied": False,
            "generative_ai_used": False,
        },
        "summary": counts,
        "items": items,
        "divergences": divergences,
        "invalid_rows": invalid_row_items,
        "confirmation_contract": {
            "enabled": False,
            "status": "BLOCKED_DATA_HUB_01_PREVIEW_ONLY",
            "reason_code": "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED",
            "expected_preview_digest": preview_digest,
            "requires_separate_authorization": True,
            "financial_writes_performed": 0,
        },
    }


def _classify_pair_divergence(
    prior_date: date,
    prior_amount: Decimal,
    prior_currency: str,
    new_date: date,
    new_amount: Decimal,
    new_currency: str,
    *,
    in_file: bool,
) -> tuple[PreviewEffectKind, str]:
    suffix = "IN_FILE" if in_file else "EXISTING"
    same_date = prior_date == new_date
    same_amount = _canonical_decimal_str(prior_amount) == _canonical_decimal_str(new_amount)
    same_currency = prior_currency == new_currency

    if same_date and same_amount and same_currency:
        return PreviewEffectKind.EXACT_DUPLICATE, f"EXACT_DUPLICATE_{suffix}"
    if not same_currency:
        return PreviewEffectKind.INCOMPATIBLE_CURRENCY, f"CURRENCY_DIVERGENCE_{suffix}"
    if not same_amount and same_date:
        return PreviewEffectKind.AMOUNT_DIVERGENCE, f"AMOUNT_DIVERGENCE_{suffix}"
    if not same_date and same_amount:
        return PreviewEffectKind.DATE_DIVERGENCE, f"DATE_DIVERGENCE_{suffix}"
    return PreviewEffectKind.IDENTITY_DIVERGENCE, f"MULTI_FIELD_IDENTITY_DIVERGENCE_{suffix}"
