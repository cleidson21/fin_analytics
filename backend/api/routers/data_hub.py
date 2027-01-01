"""Data Hub 01 FastAPI router — Governed Universal File Import Preview (OFX XML/SGML & CSV).

Security & Governance invariants:
- Separate authorization boundary from Pierre and Wealth D3 certificates.
- Read-only preview only: ZERO writes to financial tables, ZERO confirmation enabled.
- Sanitizes all HTTP error payloads so financial values/descriptions never leak in errors or logs.
- Enforces file size limit before reading unbounded upload bytes.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.database.session import SessionLocal
from backend.domains.data_hub.adapters import (
    ADMITTED_CSV_DELIMITERS,
    ADMITTED_DATE_FORMATS,
    ADMITTED_DECIMAL_SEPARATORS,
    ADMITTED_ENCODINGS,
    MAX_FILE_BYTES,
    MAX_ROWS,
    MAX_XML_DEPTH,
    inspect_csv_structure,
    parse_csv_versioned,
    parse_ofx_sgml,
    parse_ofx_xml,
)
from backend.domains.data_hub.authorization import (
    authorize_data_hub_preview,
    is_data_hub_confirmation_runtime_enabled,
    list_owner_canonical_accounts,
    require_confirmation_authorized,
    resolve_data_hub_owner,
)
from backend.domains.data_hub.confirmation_service import (
    confirm_staging_run,
    create_account_link,
    create_staging_run,
    get_run_preview,
    list_account_links,
    list_staging_runs,
    record_run_decisions,
    revoke_account_link,
)
from backend.domains.data_hub.contracts import (
    CSV_LAYOUT_REGISTRY,
    CsvColumnMapping,
    DataHubError,
    DataHubErrorCode,
    UniversalFileFormat,
)
from backend.domains.data_hub.preview_engine import (
    build_universal_preview,
    load_owner_baseline_records,
)
from backend.domains.data_hub.observed_read import list_observed_entries, observed_summary
from backend.domains.data_hub.reconciliation_engine import build_owner_reconciliation_proposals

router = APIRouter(prefix="/governance/data-hub", tags=["Data Hub 01"])


def get_data_hub_db():
    """Yield a sync SessionLocal; tests may override this dependency with disposable SQLite."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_data_hub_confirmation_enabled() -> bool:
    """Operational confirmation gate dependency (always False operationally until OPS authorization)."""
    return is_data_hub_confirmation_runtime_enabled()


class CreateAccountLinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    canonical_account_id: str = Field(min_length=1, max_length=64)
    source_namespace: str = Field(pattern=r"^(OFX|CSV)$")
    institution_code: str = Field(min_length=1, max_length=96)
    external_account_id: str = Field(min_length=1, max_length=96)
    currency_code: str = Field(min_length=3, max_length=3)
    grant_confirm_capability: bool = False
    valid_days: int = Field(default=30, ge=1, le=365)
    ownership_evidence_note: str | None = Field(default=None, max_length=240)


class RevokeAccountLinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=240)


class DecisionInputItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    row_fingerprint: str = Field(min_length=8, max_length=64)
    action: str = Field(pattern=r"^(ADMIT_NEW|SKIP_SOURCE|KEEP_EXISTING)$")
    reason: str = Field(min_length=3, max_length=240)


class RecordDecisionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1)
    preview_digest: str = Field(min_length=64, max_length=64)
    decisions: list[DecisionInputItem] = Field(min_length=1, max_length=500)


class ConfirmRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1)
    preview_digest: str = Field(min_length=64, max_length=64)
    idempotency_key: str = Field(min_length=1, max_length=128)
    confirmed_by_holder: bool = False


async def _read_bounded_upload(file: UploadFile) -> bytes:
    data = await file.read(MAX_FILE_BYTES + 1)
    if not data:
        raise HTTPException(422, detail={"code": DataHubErrorCode.FILE_EMPTY.value})
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(413, detail={"code": DataHubErrorCode.FILE_TOO_LARGE.value})
    return data


def _to_http(error: DataHubError) -> HTTPException:
    # Strictly sanitized technical code — never raw financial values or descriptions
    return HTTPException(error.status_code, detail={"code": error.detail_code})


@router.get("/capabilities")
def data_hub_capabilities(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    """Return supported formats, versioned CSV layouts, limits, and owner's canonical accounts."""
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        accounts = list_owner_canonical_accounts(db, owner_id)
    except DataHubError as err:
        raise _to_http(err) from None

    return {
        "contract": "DATA_HUB_CAPABILITIES.v1",
        "formats": [
            {
                "id": UniversalFileFormat.OFX_XML.value,
                "label": "OFX XML (2.x)",
                "description": "Formato OFX baseado em XML UTF-8 com validação estrutural, proteção XXE/DTD e limite de profundidade.",
                "extensions": [".ofx", ".xml"],
            },
            {
                "id": UniversalFileFormat.OFX_SGML.value,
                "label": "OFX SGML legado (1.x)",
                "description": "Parser estrutural limitado para cabeçalho OFXHEADER:100 / DATA:OFXSGML (encoding declarado no cabeçalho).",
                "extensions": [".ofx"],
            },
            {
                "id": UniversalFileFormat.CSV_VERSIONED.value,
                "label": "CSV com layout versionado",
                "description": "Exige delimitador, separador decimal, formato de data e mapeamento explícito de colunas.",
                "extensions": [".csv", ".txt"],
            },
        ],
        "csv_layouts": [
            {
                "layout_id": spec.layout_id,
                "version": spec.version,
                "label": spec.label,
                "description": spec.description,
                "delimiter": spec.delimiter,
                "decimal_separator": spec.decimal_separator,
                "thousands_separator": spec.thousands_separator,
                "date_format": spec.date_format,
                "encoding": spec.encoding,
                "default_mapping": {
                    "date_column": spec.default_mapping.date_column,
                    "amount_column": spec.default_mapping.amount_column,
                    "description_column": spec.default_mapping.description_column,
                    "fitid_column": spec.default_mapping.fitid_column,
                    "type_column": spec.default_mapping.type_column,
                    "currency_column": spec.default_mapping.currency_column,
                },
            }
            for spec in CSV_LAYOUT_REGISTRY.values()
        ],
        "admitted_options": {
            "delimiters": sorted(ADMITTED_CSV_DELIMITERS),
            "decimal_separators": sorted(ADMITTED_DECIMAL_SEPARATORS),
            "date_formats": sorted(ADMITTED_DATE_FORMATS),
            "encodings": sorted(ADMITTED_ENCODINGS),
        },
        "security_limits": {
            "max_file_bytes": MAX_FILE_BYTES,
            "max_rows": MAX_ROWS,
            "max_xml_depth": MAX_XML_DEPTH,
        },
        "authorization_boundary": {
            "scope_boundary": "DATA_HUB_FILE_PREVIEW_V1",
            "reuses_pierre_certificate": False,
            "reuses_wealth_d3_certificate": False,
            "confirmation_enabled": is_data_hub_confirmation_runtime_enabled(),
            "confirmation_reason_code": (
                None if is_data_hub_confirmation_runtime_enabled()
                else DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED.value
            ),
            "document_proves_ownership": False,
            "generative_ai_used": False,
        },
        "canonical_accounts": [
            {
                "account_id": acct.account_id,
                "name": acct.name,
                "provider": acct.provider,
                "account_type": acct.account_type,
                "currency_code": acct.currency_code,
                "is_active": acct.is_active,
            }
            for acct in accounts
        ],
    }


@router.post("/inspect-csv")
async def data_hub_inspect_csv(
    file: UploadFile = File(...),
    delimiter: str = Form(";"),
    encoding: str = Form("utf-8"),
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    """Inspect CSV column names and structural safety counts prior to column mapping."""
    try:
        resolve_data_hub_owner(db, current_user)
        raw = await _read_bounded_upload(file)
        return inspect_csv_structure(raw, delimiter=delimiter, encoding=encoding)
    except DataHubError as err:
        raise _to_http(err) from None


@router.post("/preview")
async def data_hub_preview_import(
    file: UploadFile = File(...),
    file_format: str = Form(...),
    institution_code: str = Form(...),
    external_account_id: str = Form(...),
    declared_currency: str = Form("BRL"),
    ownership_declaration_acknowledged: bool = Form(False),
    canonical_account_id: str | None = Form(None),
    layout_id: str = Form("finanalytics.csv.generic.v1"),
    delimiter: str | None = Form(None),
    decimal_separator: str | None = Form(None),
    thousands_separator: str | None = Form(None),
    date_format: str | None = Form(None),
    encoding: str | None = Form(None),
    date_column: str | None = Form(None),
    amount_column: str | None = Form(None),
    description_column: str | None = Form(None),
    fitid_column: str | None = Form(None),
    type_column: str | None = Form(None),
    currency_column: str | None = Form(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    """Run governed universal file preview (read-only; performs zero financial writes)."""
    try:
        auth_ctx = authorize_data_hub_preview(
            db,
            principal=current_user,
            ownership_declaration_acknowledged=ownership_declaration_acknowledged,
            canonical_account_id=canonical_account_id,
        )
        raw = await _read_bounded_upload(file)

        try:
            fmt = UniversalFileFormat(file_format.strip().upper())
        except ValueError:
            raise DataHubError(DataHubErrorCode.FORMAT_MISMATCH, status_code=422) from None

        if fmt is UniversalFileFormat.OFX_XML:
            parsed = parse_ofx_xml(
                raw,
                institution_code=institution_code,
                external_account_id=external_account_id,
                declared_currency=declared_currency,
            )
        elif fmt is UniversalFileFormat.OFX_SGML:
            parsed = parse_ofx_sgml(
                raw,
                institution_code=institution_code,
                external_account_id=external_account_id,
                declared_currency=declared_currency,
            )
        else:
            mapping: CsvColumnMapping | None = None
            if date_column and amount_column and description_column:
                mapping = CsvColumnMapping(
                    date_column=date_column.strip(),
                    amount_column=amount_column.strip(),
                    description_column=description_column.strip(),
                    fitid_column=(fitid_column.strip() or None) if fitid_column else None,
                    type_column=(type_column.strip() or None) if type_column else None,
                    currency_column=(currency_column.strip() or None) if currency_column else None,
                )
            parsed = parse_csv_versioned(
                raw,
                institution_code=institution_code,
                external_account_id=external_account_id,
                declared_currency=declared_currency,
                layout_id=layout_id.strip(),
                delimiter=delimiter,
                decimal_separator=decimal_separator,
                thousands_separator=thousands_separator,
                date_format=date_format,
                encoding=encoding,
                mapping=mapping,
            )

        baseline = load_owner_baseline_records(
            db,
            owner_id=auth_ctx.owner_id,
            linked_account_key=(
                auth_ctx.linked_account.account_id if auth_ctx.linked_account is not None else None
            ),
        )
        return build_universal_preview(parsed, auth_ctx=auth_ctx, baseline_records=baseline)
    except DataHubError as err:
        raise _to_http(err) from None


@router.post("/confirm")
def data_hub_confirm_blocked(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    """Legacy stateless confirm endpoint: strictly blocked (governed confirmation requires a staged run)."""
    try:
        resolve_data_hub_owner(db, current_user)
        require_confirmation_authorized(enabled=False)
    except DataHubError as err:
        raise _to_http(err) from None
    raise HTTPException(403, detail={"code": DataHubErrorCode.CONFIRMATION_NOT_AUTHORIZED.value})


# ---------------------------------------------------------------------------
# Data Hub 01.2.1 — Dedicated Revocable Links, Immutable Staging, Decisions & Atomic Confirm
# ---------------------------------------------------------------------------


@router.get("/links")
def data_hub_list_links(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        items = list_account_links(db, owner_id=owner_id)
        return {"items": items, "total": len(items)}
    except DataHubError as err:
        raise _to_http(err) from None


@router.post("/links", status_code=201)
def data_hub_create_link(
    body: CreateAccountLinkRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return create_account_link(
            db,
            owner_id=owner_id,
            canonical_account_id=body.canonical_account_id,
            source_namespace=body.source_namespace,
            institution_code=body.institution_code,
            external_account_id=body.external_account_id,
            currency_code=body.currency_code,
            grant_confirm_capability=body.grant_confirm_capability,
            valid_days=body.valid_days,
            ownership_evidence_note=body.ownership_evidence_note,
        )
    except DataHubError as err:
        raise _to_http(err) from None


@router.post("/links/{link_id}/revoke")
def data_hub_revoke_link(
    link_id: str,
    body: RevokeAccountLinkRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return revoke_account_link(db, owner_id=owner_id, link_id=link_id, reason=body.reason)
    except DataHubError as err:
        raise _to_http(err) from None


@router.get("/observed-entries")
def data_hub_observed_entries(
    link_id: str | None = None,
    competence_month: str | None = None,
    limit: int = 100,
    offset: int = 0,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    """Admitted Data Hub facts with per-row provenance (not part of the certified Pierre ledger)."""
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return list_observed_entries(
            db, owner_id=owner_id, link_id=link_id, competence_month=competence_month,
            limit=limit, offset=offset,
        )
    except DataHubError as err:
        raise _to_http(err) from None


@router.get("/observed-summary")
def data_hub_observed_summary(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return observed_summary(db, owner_id=owner_id)
    except DataHubError as err:
        raise _to_http(err) from None


@router.get("/runs")
def data_hub_list_runs(
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        items = list_staging_runs(db, owner_id=owner_id)
        return {"items": items, "total": len(items)}
    except DataHubError as err:
        raise _to_http(err) from None


@router.post("/runs", status_code=201)
async def data_hub_create_run(
    file: UploadFile = File(...),
    file_format: str = Form(...),
    institution_code: str = Form(...),
    external_account_id: str = Form(...),
    declared_currency: str = Form("BRL"),
    ownership_declaration_acknowledged: bool = Form(False),
    account_link_id: str | None = Form(None),
    canonical_account_id: str | None = Form(None),
    layout_id: str = Form("finanalytics.csv.generic.v1"),
    delimiter: str | None = Form(None),
    decimal_separator: str | None = Form(None),
    thousands_separator: str | None = Form(None),
    date_format: str | None = Form(None),
    encoding: str | None = Form(None),
    date_column: str | None = Form(None),
    amount_column: str | None = Form(None),
    description_column: str | None = Form(None),
    fitid_column: str | None = Form(None),
    type_column: str | None = Form(None),
    currency_column: str | None = Form(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
    confirmation_enabled: bool = Depends(get_data_hub_confirmation_enabled),
) -> dict[str, Any]:
    """Upload and persist an immutable staging run (performs ZERO writes to financial transactions)."""
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        raw = await _read_bounded_upload(file)

        try:
            fmt = UniversalFileFormat(file_format.strip().upper())
        except ValueError:
            raise DataHubError(DataHubErrorCode.FORMAT_MISMATCH, status_code=422) from None

        if fmt is UniversalFileFormat.OFX_XML:
            parsed = parse_ofx_xml(
                raw,
                institution_code=institution_code,
                external_account_id=external_account_id,
                declared_currency=declared_currency,
            )
        elif fmt is UniversalFileFormat.OFX_SGML:
            parsed = parse_ofx_sgml(
                raw,
                institution_code=institution_code,
                external_account_id=external_account_id,
                declared_currency=declared_currency,
            )
        else:
            mapping: CsvColumnMapping | None = None
            if date_column and amount_column and description_column:
                mapping = CsvColumnMapping(
                    date_column=date_column.strip(),
                    amount_column=amount_column.strip(),
                    description_column=description_column.strip(),
                    fitid_column=(fitid_column.strip() or None) if fitid_column else None,
                    type_column=(type_column.strip() or None) if type_column else None,
                    currency_column=(currency_column.strip() or None) if currency_column else None,
                )
            parsed = parse_csv_versioned(
                raw,
                institution_code=institution_code,
                external_account_id=external_account_id,
                declared_currency=declared_currency,
                layout_id=layout_id.strip(),
                delimiter=delimiter,
                decimal_separator=decimal_separator,
                thousands_separator=thousands_separator,
                date_format=date_format,
                encoding=encoding,
                mapping=mapping,
            )

        return create_staging_run(
            db,
            owner_id=owner_id,
            parse_result=parsed,
            ownership_declaration_acknowledged=ownership_declaration_acknowledged,
            account_link_id=account_link_id,
            canonical_account_id=canonical_account_id,
            confirmation_enabled=confirmation_enabled,
        )
    except DataHubError as err:
        raise _to_http(err) from None


@router.get("/runs/{run_id}/preview")
def data_hub_get_run_preview(
    run_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
    confirmation_enabled: bool = Depends(get_data_hub_confirmation_enabled),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return get_run_preview(
            db,
            owner_id=owner_id,
            run_id=run_id,
            confirmation_enabled=confirmation_enabled,
        )
    except DataHubError as err:
        raise _to_http(err) from None


@router.put("/runs/{run_id}/decisions")
def data_hub_put_run_decisions(
    run_id: str,
    body: RecordDecisionsRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
    confirmation_enabled: bool = Depends(get_data_hub_confirmation_enabled),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return record_run_decisions(
            db,
            owner_id=owner_id,
            run_id=run_id,
            expected_revision=body.expected_revision,
            preview_digest=body.preview_digest,
            decisions=[d.model_dump() for d in body.decisions],
            confirmation_enabled=confirmation_enabled,
        )
    except DataHubError as err:
        raise _to_http(err) from None


@router.post("/runs/{run_id}/confirm")
def data_hub_confirm_run(
    run_id: str,
    body: ConfirmRunRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
    confirmation_enabled: bool = Depends(get_data_hub_confirmation_enabled),
) -> dict[str, Any]:
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return confirm_staging_run(
            db,
            owner_id=owner_id,
            run_id=run_id,
            expected_revision=body.expected_revision,
            preview_digest=body.preview_digest,
            idempotency_key=body.idempotency_key,
            confirmed_by_holder=body.confirmed_by_holder,
            confirmation_enabled=confirmation_enabled,
        )
    except DataHubError as err:
        raise _to_http(err) from None


# ---------------------------------------------------------------------------
# Data Hub 04.1 — Governed Read-Only Multi-Origin Reconciliation Proposals
# ---------------------------------------------------------------------------


@router.get("/reconciliation/proposals")
def data_hub_reconciliation_proposals(
    canonical_account_id: str | None = None,
    month: str | None = None,
    run_id: str | None = None,
    only_ambiguous: bool = False,
    kind: str | None = None,
    limit: int = 100,
    offset: int = 0,
    current_user: UserResponseDTO = Depends(get_current_user),
    db=Depends(get_data_hub_db),
) -> dict[str, Any]:
    """Read-only governed reconciliation proposals across Pierre, observed entries, and optional staged run."""
    try:
        owner_id = resolve_data_hub_owner(db, current_user)
        return build_owner_reconciliation_proposals(
            db,
            owner_id=owner_id,
            canonical_account_id=canonical_account_id,
            month=month,
            run_id=run_id,
            only_ambiguous=only_ambiguous,
            kind=kind,
            limit=limit,
            offset=offset,
        )
    except DataHubError as err:
        raise _to_http(err) from None
