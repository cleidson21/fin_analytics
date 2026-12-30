"""Governed persistence, revocable links, explicit decisions, and atomic confirmation for Data Hub 01.2.1.

Core invariants:
- Dedicated Data Hub authorization (`data_hub_account_links`) strictly independent of Pierre and Wealth D3.
- Immutable staging (`data_hub_staging_runs` + `data_hub_staged_entries`) separated from `transactions`.
- Append-only auditable decision log (`data_hub_decision_events`).
- Operational confirmation fails closed (`403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED`) whenever
  `confirmation_enabled` is False (the operational default).
- Confirmation executes inside a single atomic SQLite `BEGIN IMMEDIATE` transaction:
  revalidates authorization/link/revocation/expiry/capabilities, run revision, fresh ledger baseline
  and `preview_digest`, decisions completeness, exact two-decimal precision, and idempotency;
  commits all admitted `DataHubObservedEntryModel` rows or rolls back completely. The certified
  Pierre `transactions` ledger is never written (ADR-031 admits only the Pierre namespaces).
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Sequence
from uuid import UUID, uuid4

from sqlalchemy import inspect as sa_inspect, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from backend.domains.data_hub.authorization import (
    CanonicalAccountSummary,
    DataHubAuthorizationContext,
    is_data_hub_confirmation_runtime_enabled,
    summarize_ledger_account,
)
from backend.domains.data_hub.contracts import (
    DataHubError,
    DataHubErrorCode,
    DecisionAction,
    DocumentScope,
    InvalidStagedRow,
    ParseResult,
    PreviewEffectKind,
    StagedUniversalEntry,
    UniversalFileFormat,
)
from backend.domains.data_hub.ledger_identity import (
    PIERRE_ACCOUNT_KIND,
    load_ledger_account,
    make_account_key,
    owner_key,
    parse_account_key,
)
from backend.domains.data_hub.models import (
    DataHubAccountLinkModel,
    DataHubDecisionEventModel,
    DataHubObservedEntryModel,
    DataHubStagedEntryModel,
    DataHubStagingRunModel,
)
from backend.domains.data_hub.preview_engine import (
    _entry_fingerprint,
    build_universal_preview,
    load_owner_baseline_records,
    normalize_provider_namespace,
)

_REQUIRED_TABLES = (
    "data_hub_account_links",
    "data_hub_staging_runs",
    "data_hub_staged_entries",
    "data_hub_decision_events",
    "data_hub_observed_entries",
)
_NUMERIC_12_2_MAX = Decimal("9999999999.99")
_ALLOWED_NAMESPACES = frozenset({"OFX", "CSV"})
_BLOCKING_EFFECTS = frozenset({
    PreviewEffectKind.UNLINKED_ACCOUNT.value,
    PreviewEffectKind.INCOMPATIBLE_CURRENCY.value,
    PreviewEffectKind.INVALID_ROW.value,
})
_DIVERGENCE_EFFECTS = frozenset({
    PreviewEffectKind.AMOUNT_DIVERGENCE.value,
    PreviewEffectKind.DATE_DIVERGENCE.value,
    PreviewEffectKind.IDENTITY_DIVERGENCE.value,
})


def _utc_now(clock: Callable[[], datetime] | None = None) -> datetime:
    now = clock() if clock is not None else datetime.now(timezone.utc)
    return now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)


def _owner_spellings(owner_id: UUID) -> tuple[str, str]:
    s = owner_key(owner_id).lower()
    return (s, s.replace("-", ""))


def ensure_data_hub_schema(db: Session) -> None:
    """Fail cleanly with 503 DATA_HUB_SCHEMA_PENDING if Data Hub 01.2.1 migration is not applied."""
    bind = db.get_bind()
    inspector = sa_inspect(bind)
    for table in _REQUIRED_TABLES:
        if not inspector.has_table(table):
            raise DataHubError(DataHubErrorCode.SCHEMA_PENDING, status_code=503)


def _load_canonical_account(db: Session, canonical_account_key: str) -> CanonicalAccountSummary:
    """Resolve an exact Pierre composite account key; ownership is the single-tenant guard."""
    return summarize_ledger_account(
        load_ledger_account(db, parse_account_key(canonical_account_key))
    )


def _link_account_key(link: DataHubAccountLinkModel) -> str:
    return make_account_key(link.canonical_provider, link.canonical_external_id)


def _run_account_key(run: DataHubStagingRunModel) -> str | None:
    if run.canonical_provider and run.canonical_external_id:
        return make_account_key(run.canonical_provider, run.canonical_external_id)
    return None


def _serialize_link(link: DataHubAccountLinkModel, *, now: datetime) -> dict[str, Any]:
    caps = json.loads(link.capabilities_json)
    valid_until_dt = datetime.fromisoformat(link.valid_until)
    if valid_until_dt.tzinfo is None:
        valid_until_dt = valid_until_dt.replace(tzinfo=timezone.utc)
    is_expired = valid_until_dt <= now
    effective_state = (
        "REVOKED"
        if link.state == "REVOKED" or link.revoked_at is not None
        else ("EXPIRED" if is_expired else "ACTIVE")
    )
    return {
        "link_id": link.id,
        "installation_id": link.installation_id,
        "canonical_account_id": _link_account_key(link),
        "canonical_ref_kind": link.canonical_ref_kind,
        "source_namespace": link.source_namespace,
        "institution_code": link.institution_code,
        "external_account_id": link.external_account_id,
        "currency_code": link.currency_code,
        "capabilities": caps,
        "can_confirm": effective_state == "ACTIVE" and "data_hub.confirm" in caps,
        "ownership_evidence_kind": link.ownership_evidence_kind,
        "ownership_evidence_note": link.ownership_evidence_note,
        "revision": link.revision,
        "valid_until": link.valid_until,
        "state": effective_state,
        "revoked_at": link.revoked_at,
        "revocation_reason": link.revocation_reason,
        "created_at": link.created_at,
        "updated_at": link.updated_at,
        "reuses_pierre_certificate": False,
        "reuses_wealth_d3_certificate": False,
    }


def _link_snapshot_for_digest(link: DataHubAccountLinkModel | None) -> dict[str, Any] | None:
    if link is None:
        return None
    return {
        "link_id": link.id,
        "revision": link.revision,
        "state": link.state,
        "revoked_at": link.revoked_at,
        "valid_until": link.valid_until,
        "capabilities": sorted(json.loads(link.capabilities_json)),
        "canonical_account_id": _link_account_key(link),
        "canonical_ref_kind": link.canonical_ref_kind,
        "source_namespace": link.source_namespace,
        "institution_code": link.institution_code,
        "external_account_id": link.external_account_id,
        "currency_code": link.currency_code,
    }


# ---------------------------------------------------------------------------
# 1. Dedicated Revocable Account Links (Independent of Pierre & Wealth D3)
# ---------------------------------------------------------------------------


def list_account_links(
    db: Session, *, owner_id: UUID, clock: Callable[[], datetime] | None = None
) -> list[dict[str, Any]]:
    ensure_data_hub_schema(db)
    now = _utc_now(clock)
    rows = (
        db.execute(
            select(DataHubAccountLinkModel)
            .where(DataHubAccountLinkModel.owner_id == owner_key(owner_id))
            .order_by(DataHubAccountLinkModel.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [_serialize_link(row, now=now) for row in rows]


def create_account_link(
    db: Session,
    *,
    owner_id: UUID,
    canonical_account_id: str,
    source_namespace: str,
    institution_code: str,
    external_account_id: str,
    currency_code: str,
    grant_confirm_capability: bool = False,
    valid_days: int = 30,
    installation_id: str = "finanalytics-local",
    ownership_evidence_note: str | None = None,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    ensure_data_hub_schema(db)
    now = _utc_now(clock)

    ns = normalize_provider_namespace(source_namespace)
    if ns not in _ALLOWED_NAMESPACES:
        raise DataHubError(DataHubErrorCode.SOURCE_SCOPE_REQUIRED, status_code=422)
    inst = institution_code.strip()
    ext_acct = external_account_id.strip()
    curr = currency_code.strip().upper()
    if not inst or not ext_acct or len(curr) != 3 or not curr.isalpha():
        raise DataHubError(DataHubErrorCode.SOURCE_SCOPE_REQUIRED, status_code=422)
    if not 1 <= valid_days <= 365:
        raise DataHubError(DataHubErrorCode.SOURCE_SCOPE_REQUIRED, status_code=422)

    canonical_ref = parse_account_key(canonical_account_id)
    canonical = load_ledger_account(db, canonical_ref)
    # Pierre accounts declare no currency: the holder declares it, and it must not contradict
    # the currencies the ledger has actually observed on that account.
    if canonical.observed_currencies and curr not in canonical.observed_currencies:
        raise DataHubError(DataHubErrorCode.CURRENCY_SCOPE_MISMATCH, status_code=422)

    capabilities = ["data_hub.preview"]
    if grant_confirm_capability:
        capabilities.append("data_hub.confirm")

    link = DataHubAccountLinkModel(
        id=str(uuid4()),
        owner_id=owner_key(owner_id),
        installation_id=installation_id.strip()[:64] or "finanalytics-local",
        canonical_ref_kind=PIERRE_ACCOUNT_KIND,
        canonical_provider=canonical_ref.provider,
        canonical_external_id=canonical_ref.external_id,
        source_namespace=ns,
        institution_code=inst[:96],
        external_account_id=ext_acct[:96],
        currency_code=curr,
        capabilities_json=json.dumps(capabilities),
        ownership_evidence_kind="HOLDER_EXPLICIT_LINK_ATTESTATION",
        ownership_evidence_note=(ownership_evidence_note or "").strip()[:240] or None,
        revision=1,
        valid_until=(now + timedelta(days=valid_days)).isoformat(),
        state="ACTIVE",
        revoked_at=None,
        revocation_reason=None,
        created_at=now.isoformat(),
        updated_at=now.isoformat(),
    )
    try:
        db.add(link)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DataHubError(DataHubErrorCode.LINK_CONFLICT, status_code=409) from None
    return _serialize_link(link, now=now)


def revoke_account_link(
    db: Session,
    *,
    owner_id: UUID,
    link_id: str,
    reason: str,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    ensure_data_hub_schema(db)
    now = _utc_now(clock)
    clean_reason = reason.strip()[:240]
    if len(clean_reason) < 3:
        raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)

    link = (
        db.execute(select(DataHubAccountLinkModel).where(DataHubAccountLinkModel.id == link_id))
        .scalar_one_or_none()
    )
    if link is None:
        raise DataHubError(DataHubErrorCode.LINK_NOT_FOUND, status_code=404)
    if link.owner_id != owner_key(owner_id):
        raise DataHubError(DataHubErrorCode.OWNER_SCOPE_DENIED, status_code=403)

    if link.state != "REVOKED":
        link.state = "REVOKED"
        link.revoked_at = now.isoformat()
        link.revocation_reason = clean_reason
        link.revision = int(link.revision) + 1
        link.updated_at = now.isoformat()
        db.commit()
    return _serialize_link(link, now=now)


# ---------------------------------------------------------------------------
# 2. Immutable Staging Runs & Governed Preview over Persisted Staging
# ---------------------------------------------------------------------------


def _reconstruct_parse_result(
    run: DataHubStagingRunModel, entry_rows: Sequence[DataHubStagedEntryModel]
) -> ParseResult:
    scope_data = json.loads(run.scope_json)
    scope = DocumentScope(
        institution_code=scope_data["institution_code"],
        external_account_id=scope_data["external_account_id"],
        declared_currency=scope_data["declared_currency"],
        document_institution=scope_data.get("document_institution"),
        document_account_id=scope_data.get("document_account_id"),
        document_account_type=scope_data.get("document_account_type"),
        document_currency=scope_data.get("document_currency"),
        statement_start_date=(
            date.fromisoformat(scope_data["statement_start_date"])
            if scope_data.get("statement_start_date")
            else None
        ),
        statement_end_date=(
            date.fromisoformat(scope_data["statement_end_date"])
            if scope_data.get("statement_end_date")
            else None
        ),
        encoding_used=scope_data.get("encoding_used", run.encoding_used),
        layout_id=scope_data.get("layout_id", run.layout_id),
        ownership_proven=False,
    )
    entries = tuple(
        StagedUniversalEntry(
            row_number=e.row_number,
            parser_id=run.parser_id,
            parser_version=run.parser_version,
            file_format=UniversalFileFormat(run.file_format),
            document_sha256=run.document_sha256,
            institution_code=e.institution_code,
            external_account_id=e.external_account_id,
            external_account_type=e.external_account_type,
            fitid=e.fitid,
            effective_date=date.fromisoformat(e.effective_date),
            competence_month=e.competence_month,
            currency=e.currency,
            entry_type=e.entry_type,
            amount=Decimal(e.amount_decimal_text),
            description=e.description,
            formula_injection_flagged=bool(e.formula_injection_flagged),
            provenance=json.loads(e.provenance_json),
        )
        for e in sorted(entry_rows, key=lambda x: x.row_number)
    )
    invalid_raw = json.loads(run.invalid_rows_json)
    invalid_rows = tuple(
        InvalidStagedRow(
            row_number=int(inv["row_number"]),
            error_code=str(inv["error_code"]),
            field_name=inv.get("field_name"),
        )
        for inv in invalid_raw
    )
    return ParseResult(
        file_format=UniversalFileFormat(run.file_format),
        parser_id=run.parser_id,
        parser_version=run.parser_version,
        document_sha256=run.document_sha256,
        byte_size=run.byte_size,
        scope=scope,
        entries=entries,
        invalid_rows=invalid_rows,
        formula_warnings_count=run.formula_warnings_count,
        coverage_notes=tuple(json.loads(run.coverage_notes_json)),
        total_rows_seen=run.total_rows_seen,
    )


def _validate_active_link_for_scope(
    link: DataHubAccountLinkModel,
    *,
    owner_id: UUID,
    source_namespace: str,
    institution_code: str,
    external_account_id: str,
    declared_currency: str,
    now: datetime,
    require_confirm_capability: bool = False,
) -> None:
    if link.owner_id != owner_key(owner_id):
        raise DataHubError(DataHubErrorCode.OWNER_SCOPE_DENIED, status_code=403)
    if link.state != "ACTIVE" or link.revoked_at is not None:
        raise DataHubError(DataHubErrorCode.AUTHORIZATION_REVOKED_OR_EXPIRED, status_code=403)
    valid_until = datetime.fromisoformat(link.valid_until)
    if valid_until.tzinfo is None:
        valid_until = valid_until.replace(tzinfo=timezone.utc)
    if valid_until <= now:
        raise DataHubError(DataHubErrorCode.AUTHORIZATION_REVOKED_OR_EXPIRED, status_code=403)
    caps = set(json.loads(link.capabilities_json))
    if require_confirm_capability and "data_hub.confirm" not in caps:
        raise DataHubError(DataHubErrorCode.CONFIRM_CAPABILITY_REQUIRED, status_code=403)
    if (
        link.source_namespace != source_namespace
        or link.institution_code != institution_code
        or link.external_account_id != external_account_id
    ):
        raise DataHubError(DataHubErrorCode.ACCOUNT_SCOPE_MISMATCH, status_code=422)
    if link.currency_code != declared_currency:
        raise DataHubError(DataHubErrorCode.CURRENCY_SCOPE_MISMATCH, status_code=422)


def create_staging_run(
    db: Session,
    *,
    owner_id: UUID,
    parse_result: ParseResult,
    ownership_declaration_acknowledged: bool,
    account_link_id: str | None = None,
    canonical_account_id: str | None = None,
    confirmation_enabled: bool | None = None,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    """Persist immutable staging run & rows (ZERO financial writes to transactions)."""
    ensure_data_hub_schema(db)
    if not ownership_declaration_acknowledged:
        raise DataHubError(DataHubErrorCode.OWNERSHIP_DECLARATION_REQUIRED, status_code=422)

    now = _utc_now(clock)
    source_ns = (
        "OFX"
        if parse_result.file_format in (UniversalFileFormat.OFX_XML, UniversalFileFormat.OFX_SGML)
        else "CSV"
    )

    link: DataHubAccountLinkModel | None = None
    linked_canonical: CanonicalAccountSummary | None = None
    link_state = "UNLINKED"

    if account_link_id and account_link_id.strip():
        link = (
            db.execute(
                select(DataHubAccountLinkModel).where(
                    DataHubAccountLinkModel.id == account_link_id.strip()
                )
            )
            .scalar_one_or_none()
        )
        if link is None:
            raise DataHubError(DataHubErrorCode.LINK_NOT_FOUND, status_code=404)
        _validate_active_link_for_scope(
            link,
            owner_id=owner_id,
            source_namespace=source_ns,
            institution_code=parse_result.scope.institution_code,
            external_account_id=parse_result.scope.external_account_id,
            declared_currency=parse_result.scope.declared_currency,
            now=now,
            require_confirm_capability=False,
        )
        linked_canonical = _load_canonical_account(db, _link_account_key(link))
        link_state = "DATA_HUB_LINK_ACTIVE"
    elif canonical_account_id and canonical_account_id.strip():
        linked_canonical = _load_canonical_account(db, canonical_account_id)
        link_state = "USER_DECLARED_LINK_UNVERIFIED"

    auth_ctx = DataHubAuthorizationContext(
        owner_id=owner_id,
        scope_boundary="DATA_HUB_GOVERNED_STAGING_V1",
        ownership_declaration_acknowledged=True,
        document_proves_ownership=False,
        confirmation_enabled=False,
        linked_account=linked_canonical,
        link_state=link_state,
    )

    run_id = str(uuid4())
    scope_dict = {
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
        "encoding_used": parse_result.scope.encoding_used,
        "layout_id": parse_result.scope.layout_id,
    }
    invalid_list = [
        {"row_number": inv.row_number, "error_code": inv.error_code, "field_name": inv.field_name}
        for inv in parse_result.invalid_rows
    ]

    run = DataHubStagingRunModel(
        id=run_id,
        owner_id=owner_key(owner_id),
        account_link_id=link.id if link is not None else None,
        account_link_revision=link.revision if link is not None else None,
        canonical_provider=(
            parse_account_key(linked_canonical.account_id).provider if linked_canonical is not None else None
        ),
        canonical_external_id=(
            parse_account_key(linked_canonical.account_id).external_id if linked_canonical is not None else None
        ),
        file_format=parse_result.file_format.value,
        source_namespace=source_ns,
        parser_id=parse_result.parser_id,
        parser_version=parse_result.parser_version,
        layout_id=parse_result.scope.layout_id,
        encoding_used=parse_result.scope.encoding_used,
        document_sha256=parse_result.document_sha256,
        byte_size=parse_result.byte_size,
        institution_code=parse_result.scope.institution_code,
        external_account_id=parse_result.scope.external_account_id,
        declared_currency=parse_result.scope.declared_currency,
        scope_json=json.dumps(scope_dict, sort_keys=True),
        authorization_snapshot_json=json.dumps(
            {**auth_ctx.to_public_dict(), "link_snapshot": _link_snapshot_for_digest(link)},
            sort_keys=True,
        ),
        coverage_notes_json=json.dumps(list(parse_result.coverage_notes)),
        invalid_rows_json=json.dumps(invalid_list),
        total_rows_seen=parse_result.total_rows_seen,
        valid_rows_parsed=len(parse_result.entries),
        invalid_rows_count=len(parse_result.invalid_rows),
        formula_warnings_count=parse_result.formula_warnings_count,
        state="STAGED",
        revision=1,
        created_at=now.isoformat(),
        updated_at=now.isoformat(),
    )
    db.add(run)
    # Mappers have no relationship(): flush explicitly so the parent row exists before its
    # children when foreign keys are enforced (as they are on the application engine).
    db.flush()

    for entry in parse_result.entries:
        db.add(
            DataHubStagedEntryModel(
                id=str(uuid4()),
                run_id=run_id,
                row_number=entry.row_number,
                row_fingerprint=_entry_fingerprint(entry),
                source_namespace=entry.source_namespace,
                institution_code=entry.institution_code,
                external_account_id=entry.external_account_id,
                external_account_type=entry.external_account_type,
                fitid=entry.fitid,
                effective_date=entry.effective_date.isoformat(),
                competence_month=entry.competence_month,
                currency=entry.currency,
                entry_type=entry.entry_type,
                amount_decimal_text=format(entry.amount, "f"),
                description=entry.description,
                formula_injection_flagged=entry.formula_injection_flagged,
                provenance_json=json.dumps(dict(entry.provenance), sort_keys=True),
            )
        )

    db.commit()
    return get_run_preview(
        db,
        owner_id=owner_id,
        run_id=run_id,
        confirmation_enabled=confirmation_enabled,
        clock=clock,
    )


def list_staging_runs(
    db: Session, *, owner_id: UUID
) -> list[dict[str, Any]]:
    ensure_data_hub_schema(db)
    runs = (
        db.execute(
            select(DataHubStagingRunModel)
            .where(DataHubStagingRunModel.owner_id == owner_key(owner_id))
            .order_by(DataHubStagingRunModel.created_at.desc())
        )
        .scalars()
        .all()
    )
    result: list[dict[str, Any]] = []
    for run in runs:
        conf = json.loads(run.confirmation_result_json) if run.confirmation_result_json else None
        result.append({
            "run_id": run.id,
            "state": run.state,
            "revision": run.revision,
            "file_format": run.file_format,
            "source_namespace": run.source_namespace,
            "institution_code": run.institution_code,
            "external_account_id": run.external_account_id,
            "declared_currency": run.declared_currency,
            "canonical_account_id": _run_account_key(run),
            "account_link_id": run.account_link_id,
            "document_sha256": run.document_sha256,
            "total_rows_seen": run.total_rows_seen,
            "valid_rows_parsed": run.valid_rows_parsed,
            "invalid_rows_count": run.invalid_rows_count,
            "created_at": run.created_at,
            "updated_at": run.updated_at,
            "confirmed_at": run.confirmed_at,
            "admitted_count": conf.get("admitted_count", 0) if conf else 0,
            "skipped_count": conf.get("skipped_count", 0) if conf else 0,
        })
    return result


def _load_run_and_validate_owner(
    db: Session, owner_id: UUID, run_id: str
) -> DataHubStagingRunModel:
    run = (
        db.execute(select(DataHubStagingRunModel).where(DataHubStagingRunModel.id == run_id))
        .scalar_one_or_none()
    )
    if run is None:
        raise DataHubError(DataHubErrorCode.RUN_NOT_FOUND, status_code=404)
    if run.owner_id != owner_key(owner_id):
        raise DataHubError(DataHubErrorCode.OWNER_SCOPE_DENIED, status_code=403)
    return run


def _compute_run_preview_bundle(
    db: Session,
    *,
    owner_id: UUID,
    run: DataHubStagingRunModel,
    now: datetime,
    runtime_confirm_enabled: bool,
) -> tuple[dict[str, Any], DataHubAccountLinkModel | None, list[DataHubStagedEntryModel], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    entries = (
        db.execute(
            select(DataHubStagedEntryModel)
            .where(DataHubStagedEntryModel.run_id == run.id)
            .order_by(DataHubStagedEntryModel.row_number.asc())
        )
        .scalars()
        .all()
    )
    parse_result = _reconstruct_parse_result(run, entries)

    link: DataHubAccountLinkModel | None = None
    if run.account_link_id:
        link = (
            db.execute(
                select(DataHubAccountLinkModel).where(
                    DataHubAccountLinkModel.id == run.account_link_id
                )
            )
            .scalar_one_or_none()
        )

    linked_canonical: CanonicalAccountSummary | None = None
    if _run_account_key(run):
        linked_canonical = _load_canonical_account(db, _run_account_key(run))

    link_state = "UNLINKED"
    if link is not None:
        valid_until = datetime.fromisoformat(link.valid_until)
        if valid_until.tzinfo is None:
            valid_until = valid_until.replace(tzinfo=timezone.utc)
        if link.state == "REVOKED" or link.revoked_at is not None:
            link_state = "DATA_HUB_LINK_REVOKED"
        elif valid_until <= now:
            link_state = "DATA_HUB_LINK_EXPIRED"
        else:
            link_state = "DATA_HUB_LINK_ACTIVE"
    elif linked_canonical is not None:
        link_state = "USER_DECLARED_LINK_UNVERIFIED"

    auth_ctx = DataHubAuthorizationContext(
        owner_id=owner_id,
        scope_boundary="DATA_HUB_GOVERNED_STAGING_V1",
        ownership_declaration_acknowledged=True,
        document_proves_ownership=False,
        confirmation_enabled=runtime_confirm_enabled,
        linked_account=linked_canonical,
        link_state=link_state,
    )

    baseline = load_owner_baseline_records(
        db,
        owner_id=owner_id,
        linked_account_key=linked_canonical.account_id if linked_canonical is not None else None,
    )
    preview = build_universal_preview(
        parse_result,
        auth_ctx=auth_ctx,
        baseline_records=baseline,
        link_snapshot=_link_snapshot_for_digest(link),
        now=now,
    )

    # Load append-only decision history for this run
    decision_rows = (
        db.execute(
            select(DataHubDecisionEventModel)
            .where(DataHubDecisionEventModel.run_id == run.id)
            .order_by(DataHubDecisionEventModel.decided_at.asc(), DataHubDecisionEventModel.run_revision.asc())
        )
        .scalars()
        .all()
    )
    current_digest = preview["preview_digest"]
    active_decisions_by_fp: dict[str, dict[str, Any]] = {}
    decision_history: list[dict[str, Any]] = []
    for d in decision_rows:
        item = {
            "decision_id": d.id,
            "run_revision": d.run_revision,
            "preview_digest": d.preview_digest,
            "matches_current_preview": d.preview_digest == current_digest,
            "row_fingerprint": d.row_fingerprint,
            "row_number": d.row_number,
            "effect_at_decision": d.effect_at_decision,
            "action": d.action,
            "reason": d.reason,
            "actor_id": d.actor_id,
            "decided_at": d.decided_at,
        }
        decision_history.append(item)
        if d.preview_digest == current_digest:
            active_decisions_by_fp[d.row_fingerprint] = item

    return preview, link, entries, active_decisions_by_fp, decision_history


def _evaluate_confirmation_readiness(
    *,
    run: DataHubStagingRunModel,
    preview: dict[str, Any],
    link: DataHubAccountLinkModel | None,
    active_decisions_by_fp: dict[str, dict[str, Any]],
    runtime_confirm_enabled: bool,
    now: datetime,
) -> dict[str, Any]:
    blocking_reasons: list[str] = []
    unresolved_fingerprints: list[str] = []

    if run.state == "CONFIRMED":
        blocking_reasons.append("RUN_ALREADY_CONFIRMED")
    if not runtime_confirm_enabled:
        blocking_reasons.append(DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED.value)

    if link is None:
        blocking_reasons.append(DataHubErrorCode.CONFIRM_CAPABILITY_REQUIRED.value)
    else:
        if link.state != "ACTIVE" or link.revoked_at is not None:
            blocking_reasons.append(DataHubErrorCode.AUTHORIZATION_REVOKED_OR_EXPIRED.value)
        else:
            valid_until = datetime.fromisoformat(link.valid_until)
            if valid_until.tzinfo is None:
                valid_until = valid_until.replace(tzinfo=timezone.utc)
            if valid_until <= now:
                blocking_reasons.append(DataHubErrorCode.AUTHORIZATION_REVOKED_OR_EXPIRED.value)
        caps = set(json.loads(link.capabilities_json))
        if "data_hub.confirm" not in caps:
            blocking_reasons.append(DataHubErrorCode.CONFIRM_CAPABILITY_REQUIRED.value)
        if run.account_link_revision is not None and link.revision != run.account_link_revision:
            blocking_reasons.append(DataHubErrorCode.LINK_REVISION_STALE.value)

    if preview["invalid_rows"]:
        blocking_reasons.append(DataHubErrorCode.BLOCKING_ERRORS_PRESENT.value)

    planned_admit = 0
    planned_skip = 0
    for item in preview["items"]:
        eff = item["effect"]
        fp = item["row_fingerprint"]
        dec = active_decisions_by_fp.get(fp)

        if eff in _BLOCKING_EFFECTS:
            if DataHubErrorCode.BLOCKING_ERRORS_PRESENT.value not in blocking_reasons:
                blocking_reasons.append(DataHubErrorCode.BLOCKING_ERRORS_PRESENT.value)
            continue

        if eff == PreviewEffectKind.EXACT_DUPLICATE.value:
            planned_skip += 1
            continue

        if eff == PreviewEffectKind.NEW_ENTRY.value:
            if dec and dec["action"] == DecisionAction.SKIP_SOURCE.value:
                planned_skip += 1
            else:
                planned_admit += 1
            continue

        if eff == PreviewEffectKind.PROBABLE_DUPLICATE.value:
            if dec is None:
                unresolved_fingerprints.append(fp)
            elif dec["action"] == DecisionAction.ADMIT_NEW.value:
                planned_admit += 1
            else:
                planned_skip += 1
            continue

        if eff in _DIVERGENCE_EFFECTS:
            if dec is None:
                unresolved_fingerprints.append(fp)
            elif dec["action"] == DecisionAction.ADMIT_NEW.value:
                blocking_reasons.append(DataHubErrorCode.DIVERGENCE_OVERWRITE_FORBIDDEN.value)
            else:
                planned_skip += 1

    if unresolved_fingerprints:
        blocking_reasons.append(DataHubErrorCode.DECISIONS_INCOMPLETE.value)

    deduped_reasons = list(dict.fromkeys(blocking_reasons))
    return {
        "ready": len(deduped_reasons) == 0,
        "runtime_confirmation_enabled": runtime_confirm_enabled,
        "blocking_reasons": deduped_reasons,
        "unresolved_fingerprints": unresolved_fingerprints,
        "planned_admit_count": planned_admit,
        "planned_skip_count": planned_skip,
        "expected_revision": run.revision,
        "preview_digest": preview["preview_digest"],
    }


def get_run_preview(
    db: Session,
    *,
    owner_id: UUID,
    run_id: str,
    confirmation_enabled: bool | None = None,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    ensure_data_hub_schema(db)
    now = _utc_now(clock)
    runtime_confirm = (
        is_data_hub_confirmation_runtime_enabled()
        if confirmation_enabled is None
        else bool(confirmation_enabled)
    )
    run = _load_run_and_validate_owner(db, owner_id, run_id)
    preview, link, _entries, active_decisions, decision_history = _compute_run_preview_bundle(
        db, owner_id=owner_id, run=run, now=now, runtime_confirm_enabled=runtime_confirm
    )
    readiness = _evaluate_confirmation_readiness(
        run=run,
        preview=preview,
        link=link,
        active_decisions_by_fp=active_decisions,
        runtime_confirm_enabled=runtime_confirm,
        now=now,
    )

    enriched_items = [
        {**item, "active_decision": active_decisions.get(item["row_fingerprint"])}
        for item in preview["items"]
    ]
    confirmation_result = (
        json.loads(run.confirmation_result_json) if run.confirmation_result_json else None
    )

    return {
        **preview,
        "run_id": run.id,
        "run_state": run.state,
        "revision": run.revision,
        "account_link": _serialize_link(link, now=now) if link is not None else None,
        "items": enriched_items,
        "divergences": [
            item
            for item in enriched_items
            if item["effect"]
            not in (PreviewEffectKind.NEW_ENTRY.value, PreviewEffectKind.EXACT_DUPLICATE.value)
        ],
        "decisions": active_decisions,
        "decision_history": decision_history,
        "confirmation_readiness": readiness,
        "confirmation_result": confirmation_result,
        "confirmation_contract": {
            "enabled": runtime_confirm,
            "status": (
                "CONFIRMED"
                if run.state == "CONFIRMED"
                else (
                    "READY_FOR_EXPLICIT_CONFIRMATION"
                    if readiness["ready"]
                    else (
                        "BLOCKED_OPERATIONAL_GATE_CLOSED"
                        if not runtime_confirm
                        else "AWAITING_DECISIONS_OR_AUTHORIZATION"
                    )
                )
            ),
            "reason_code": (
                None
                if (runtime_confirm and readiness["ready"])
                else (
                    readiness["blocking_reasons"][0]
                    if readiness["blocking_reasons"]
                    else DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED.value
                )
            ),
            "expected_revision": run.revision,
            "expected_preview_digest": preview["preview_digest"],
            "requires_separate_authorization": True,
            "financial_writes_performed": (
                confirmation_result.get("admitted_count", 0) if confirmation_result else 0
            ),
        },
    }


# ---------------------------------------------------------------------------
# 3. Append-Only Explicit Decisions
# ---------------------------------------------------------------------------


def record_run_decisions(
    db: Session,
    *,
    owner_id: UUID,
    run_id: str,
    expected_revision: int,
    preview_digest: str,
    decisions: Sequence[dict[str, str]],
    confirmation_enabled: bool | None = None,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    ensure_data_hub_schema(db)
    if not decisions:
        raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)

    now = _utc_now(clock)
    runtime_confirm = (
        is_data_hub_confirmation_runtime_enabled()
        if confirmation_enabled is None
        else bool(confirmation_enabled)
    )
    run = _load_run_and_validate_owner(db, owner_id, run_id)
    if run.state != "STAGED":
        raise DataHubError(DataHubErrorCode.REVISION_STALE, status_code=409)
    if int(run.revision) != int(expected_revision):
        raise DataHubError(DataHubErrorCode.REVISION_STALE, status_code=409)

    preview, _link, _entries, _active, _hist = _compute_run_preview_bundle(
        db, owner_id=owner_id, run=run, now=now, runtime_confirm_enabled=runtime_confirm
    )
    if preview["preview_digest"] != preview_digest:
        raise DataHubError(DataHubErrorCode.PREVIEW_STALE, status_code=409)

    items_by_fp = {item["row_fingerprint"]: item for item in preview["items"]}
    next_revision = int(run.revision) + 1

    for raw in decisions:
        fp = str(raw.get("row_fingerprint", "")).strip()
        action_raw = str(raw.get("action", "")).strip().upper()
        reason = str(raw.get("reason", "")).strip()[:240]

        if not fp or fp not in items_by_fp or len(reason) < 3:
            raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)
        try:
            action = DecisionAction(action_raw)
        except ValueError:
            raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422) from None

        item = items_by_fp[fp]
        eff = item["effect"]
        if eff in _BLOCKING_EFFECTS and action is DecisionAction.ADMIT_NEW:
            raise DataHubError(DataHubErrorCode.BLOCKING_ERRORS_PRESENT, status_code=422)
        if eff == PreviewEffectKind.EXACT_DUPLICATE.value and action is DecisionAction.ADMIT_NEW:
            raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)
        if eff in _DIVERGENCE_EFFECTS and action is DecisionAction.ADMIT_NEW:
            raise DataHubError(DataHubErrorCode.DIVERGENCE_OVERWRITE_FORBIDDEN, status_code=422)

        db.add(
            DataHubDecisionEventModel(
                id=str(uuid4()),
                run_id=run.id,
                owner_id=owner_key(owner_id),
                run_revision=next_revision,
                preview_digest=preview_digest,
                row_fingerprint=fp,
                row_number=int(item["row_number"]),
                effect_at_decision=eff,
                action=action.value,
                reason=reason,
                actor_id=owner_key(owner_id),
                decided_at=now.isoformat(),
            )
        )

    run.revision = next_revision
    run.updated_at = now.isoformat()
    db.commit()

    return get_run_preview(
        db,
        owner_id=owner_id,
        run_id=run_id,
        confirmation_enabled=confirmation_enabled,
        clock=clock,
    )


# ---------------------------------------------------------------------------
# 4. Transactional, Atomic, Idempotent Governed Confirmation
# ---------------------------------------------------------------------------


def _validate_two_decimal_amount(amount: Decimal) -> Decimal:
    try:
        quantized = amount.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise DataHubError(DataHubErrorCode.AMOUNT_PRECISION_UNSUPPORTED, status_code=422) from exc
    if not amount.is_finite() or amount != quantized or abs(amount) > _NUMERIC_12_2_MAX:
        raise DataHubError(DataHubErrorCode.AMOUNT_PRECISION_UNSUPPORTED, status_code=422)
    return quantized


def _begin_sqlite_immediate(db: Session) -> None:
    """Acquire an atomic write lock on SQLite with bounded busy retry for concurrent confirms."""
    bind = db.get_bind()
    if bind.dialect.name != "sqlite":
        return
    if db.in_transaction():
        db.rollback()
    for attempt in range(10):
        try:
            db.execute(text("BEGIN IMMEDIATE"))
            return
        except (OperationalError, sqlite3.OperationalError) as exc:
            msg = str(exc).lower()
            if "locked" in msg or "busy" in msg:
                time.sleep(0.02 * (attempt + 1))
                continue
            raise
    raise DataHubError(DataHubErrorCode.REVISION_STALE, status_code=409)


def confirm_staging_run(
    db: Session,
    *,
    owner_id: UUID,
    run_id: str,
    expected_revision: int,
    preview_digest: str,
    idempotency_key: str,
    confirmed_by_holder: bool,
    confirmation_enabled: bool | None = None,
    clock: Callable[[], datetime] | None = None,
    fail_after_n_inserts: int | None = None,
) -> dict[str, Any]:
    """Execute atomic, idempotent governed confirmation inside BEGIN IMMEDIATE."""
    runtime_confirm = (
        is_data_hub_confirmation_runtime_enabled()
        if confirmation_enabled is None
        else bool(confirmation_enabled)
    )
    if not runtime_confirm:
        raise DataHubError(DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED, status_code=403)

    ensure_data_hub_schema(db)

    if not confirmed_by_holder:
        raise DataHubError(DataHubErrorCode.CONFIRMATION_ACK_REQUIRED, status_code=422)
    clean_idem = idempotency_key.strip()
    if not 1 <= len(clean_idem) <= 128 or clean_idem != idempotency_key:
        raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)

    now = _utc_now(clock)

    _begin_sqlite_immediate(db)
    try:
        run = _load_run_and_validate_owner(db, owner_id, run_id)

        # Revalidate the dedicated authorization even for a repeated request.
        # An idempotent replay must not disclose a prior financial result after revocation.
        if not run.account_link_id:
            raise DataHubError(DataHubErrorCode.CONFIRM_CAPABILITY_REQUIRED, status_code=403)
        link = (
            db.execute(
                select(DataHubAccountLinkModel).where(
                    DataHubAccountLinkModel.id == run.account_link_id
                )
            )
            .scalar_one_or_none()
        )
        if link is None:
            raise DataHubError(DataHubErrorCode.LINK_NOT_FOUND, status_code=404)

        _validate_active_link_for_scope(
            link,
            owner_id=owner_id,
            source_namespace=run.source_namespace,
            institution_code=run.institution_code,
            external_account_id=run.external_account_id,
            declared_currency=run.declared_currency,
            now=now,
            require_confirm_capability=True,
        )
        if run.account_link_revision is not None and int(link.revision) != int(run.account_link_revision):
            raise DataHubError(DataHubErrorCode.LINK_REVISION_STALE, status_code=409)

        canonical_key = _link_account_key(link)
        try:
            load_ledger_account(db, parse_account_key(canonical_key))
        except DataHubError as exc:
            raise DataHubError(DataHubErrorCode.ACCOUNT_NOT_FOUND, status_code=422) from exc

        # Only an authorized caller may receive an earlier confirmation result.
        if run.state == "CONFIRMED":
            if (
                run.confirmation_idempotency_key == clean_idem
                and run.confirmed_preview_digest == preview_digest
                and run.confirmation_result_json
            ):
                replay = json.loads(run.confirmation_result_json)
                db.rollback()
                return {**replay, "idempotent_replay": True}
            raise DataHubError(DataHubErrorCode.IDEMPOTENCY_CONFLICT, status_code=409)

        existing_idem_run = (
            db.execute(
                select(DataHubStagingRunModel).where(
                    DataHubStagingRunModel.owner_id == owner_key(owner_id),
                    DataHubStagingRunModel.confirmation_idempotency_key == clean_idem,
                )
            )
            .scalar_one_or_none()
        )
        if existing_idem_run is not None and existing_idem_run.id != run.id:
            raise DataHubError(DataHubErrorCode.IDEMPOTENCY_CONFLICT, status_code=409)

        if run.state != "STAGED":
            raise DataHubError(DataHubErrorCode.REVISION_STALE, status_code=409)
        if int(run.revision) != int(expected_revision):
            raise DataHubError(DataHubErrorCode.REVISION_STALE, status_code=409)

        # Recompute fresh preview against current ledger baseline inside BEGIN IMMEDIATE
        preview, _link2, staged_entries, active_decisions, _hist = _compute_run_preview_bundle(
            db, owner_id=owner_id, run=run, now=now, runtime_confirm_enabled=True
        )
        if preview["preview_digest"] != preview_digest:
            raise DataHubError(DataHubErrorCode.PREVIEW_STALE, status_code=409)

        readiness = _evaluate_confirmation_readiness(
            run=run,
            preview=preview,
            link=link,
            active_decisions_by_fp=active_decisions,
            runtime_confirm_enabled=True,
            now=now,
        )
        if not readiness["ready"]:
            first_code = readiness["blocking_reasons"][0]
            try:
                err_enum = DataHubErrorCode(first_code)
            except ValueError:
                err_enum = DataHubErrorCode.BLOCKING_ERRORS_PRESENT
            status = 403 if err_enum in (
                DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED,
                DataHubErrorCode.AUTHORIZATION_REVOKED_OR_EXPIRED,
                DataHubErrorCode.CONFIRM_CAPABILITY_REQUIRED,
            ) else 422
            raise DataHubError(err_enum, status_code=status)

        entries_by_fp = {e.row_fingerprint: e for e in staged_entries}
        admitted_records: list[dict[str, Any]] = []
        skipped_records: list[dict[str, Any]] = []
        inserted_count = 0

        for item in preview["items"]:
            fp = item["row_fingerprint"]
            eff = item["effect"]
            dec = active_decisions.get(fp)
            staged = entries_by_fp[fp]

            should_admit = (
                (eff == PreviewEffectKind.NEW_ENTRY.value and (dec is None or dec["action"] == DecisionAction.ADMIT_NEW.value))
                or (eff == PreviewEffectKind.PROBABLE_DUPLICATE.value and dec is not None and dec["action"] == DecisionAction.ADMIT_NEW.value)
            )
            if not should_admit:
                skipped_records.append({
                    "row_number": item["row_number"],
                    "row_fingerprint": fp,
                    "effect": eff,
                    "action": dec["action"] if dec else "NO_OP_EXACT_DUPLICATE",
                    "reason": dec["reason"] if dec else "EXACT_DUPLICATE_SAME_SOURCE_NO_OP",
                })
                continue

            quantized = _validate_two_decimal_amount(Decimal(staged.amount_decimal_text))
            entry_id = str(uuid4())
            canonical_ref = parse_account_key(canonical_key)

            db.add(
                DataHubObservedEntryModel(
                    id=entry_id,
                    owner_id=owner_key(owner_id),
                    run_id=run.id,
                    staged_entry_id=staged.id,
                    account_link_id=link.id,
                    canonical_ref_kind=PIERRE_ACCOUNT_KIND,
                    canonical_provider=canonical_ref.provider,
                    canonical_external_id=canonical_ref.external_id,
                    source_namespace=staged.source_namespace,
                    institution_code=staged.institution_code,
                    external_account_id=staged.external_account_id,
                    fitid=staged.fitid,
                    row_fingerprint=fp,
                    entry_type=staged.entry_type,
                    amount_decimal_text=format(quantized, "f"),
                    currency=staged.currency,
                    effective_date=staged.effective_date,
                    competence_month=staged.competence_month,
                    description=staged.description or f"{staged.source_namespace} #{staged.row_number}",
                    matched_reference=(item.get("matched_reference") or None),
                    decision_id=dec["decision_id"] if dec else None,
                    document_sha256=run.document_sha256,
                    parser_id=run.parser_id,
                    parser_version=run.parser_version,
                    preview_digest=preview_digest,
                    idempotency_key=clean_idem,
                    admitted_at=now.isoformat(),
                )
            )
            db.flush()
            inserted_count += 1
            admitted_records.append({
                "row_number": item["row_number"],
                "row_fingerprint": fp,
                "entry_id": entry_id,
                "amount": format(quantized, "f"),
                "currency": staged.currency,
                "effective_date": staged.effective_date,
                "fitid": staged.fitid,
            })
            if fail_after_n_inserts is not None and inserted_count == fail_after_n_inserts:
                raise RuntimeError("SYNTHETIC_MID_TRANSACTION_FAILURE")

        final_revision = int(run.revision) + 1
        result_payload = {
            "contract": "DATA_HUB_CONFIRMATION_RESULT.v1",
            "run_id": run.id,
            "state": "CONFIRMED",
            "revision": final_revision,
            "preview_digest": preview_digest,
            "idempotency_key": clean_idem,
            "idempotent_replay": False,
            "confirmed_at": now.isoformat(),
            "canonical_account_id": canonical_key,
            "account_link_id": link.id,
            "admitted_count": len(admitted_records),
            "skipped_count": len(skipped_records),
            "admitted_entries": admitted_records,
            "skipped_items": skipped_records,
            "ledger_writes_performed": 0,
            "financial_writes_performed": len(admitted_records),
        }

        run.state = "CONFIRMED"
        run.revision = final_revision
        run.confirmed_at = now.isoformat()
        run.confirmed_preview_digest = preview_digest
        run.confirmation_idempotency_key = clean_idem
        run.confirmation_result_json = json.dumps(result_payload, sort_keys=True)
        run.updated_at = now.isoformat()

        db.commit()
        return result_payload
    except DataHubError:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise DataHubError(DataHubErrorCode.IDEMPOTENCY_CONFLICT, status_code=409) from None
    except Exception:
        db.rollback()
        raise
