"""Immutable contracts, versioned CSV layouts, and typed errors for Data Hub 01."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Mapping


class UniversalFileFormat(str, Enum):
    OFX_XML = "OFX_XML"
    OFX_SGML = "OFX_SGML"
    CSV_VERSIONED = "CSV_VERSIONED"


class PreviewEffectKind(str, Enum):
    NEW_ENTRY = "NEW_ENTRY"
    EXACT_DUPLICATE = "EXACT_DUPLICATE"
    PROBABLE_DUPLICATE = "PROBABLE_DUPLICATE"
    IDENTITY_DIVERGENCE = "IDENTITY_DIVERGENCE"
    AMOUNT_DIVERGENCE = "AMOUNT_DIVERGENCE"
    DATE_DIVERGENCE = "DATE_DIVERGENCE"
    UNLINKED_ACCOUNT = "UNLINKED_ACCOUNT"
    INCOMPATIBLE_CURRENCY = "INCOMPATIBLE_CURRENCY"
    INVALID_ROW = "INVALID_ROW"
    INCOMPLETE_COVERAGE = "INCOMPLETE_COVERAGE"


class DataHubErrorCode(str, Enum):
    FILE_EMPTY = "DATA_HUB_FILE_EMPTY"
    FILE_TOO_LARGE = "DATA_HUB_FILE_TOO_LARGE"
    TOO_MANY_ROWS = "DATA_HUB_TOO_MANY_ROWS"
    ENCODING_UNSUPPORTED = "DATA_HUB_ENCODING_UNSUPPORTED"
    UNEXPECTED_CONTENT = "DATA_HUB_UNEXPECTED_CONTENT"
    TRUNCATED_FILE = "DATA_HUB_TRUNCATED_FILE"
    XML_UNSAFE_DECLARATION = "DATA_HUB_XML_UNSAFE_DECLARATION"
    XML_DEPTH_EXCEEDED = "DATA_HUB_XML_DEPTH_EXCEEDED"
    XML_NODE_LIMIT_EXCEEDED = "DATA_HUB_XML_NODE_LIMIT_EXCEEDED"
    INVALID_OFX_XML = "DATA_HUB_INVALID_OFX_XML"
    INVALID_OFX_SGML = "DATA_HUB_INVALID_OFX_SGML"
    MULTI_ACCOUNT_OFX_UNSUPPORTED = "DATA_HUB_MULTI_ACCOUNT_OFX_UNSUPPORTED"
    FORMAT_MISMATCH = "DATA_HUB_FORMAT_MISMATCH"
    SOURCE_SCOPE_REQUIRED = "DATA_HUB_SOURCE_SCOPE_REQUIRED"
    INSTITUTION_SCOPE_MISMATCH = "DATA_HUB_INSTITUTION_SCOPE_MISMATCH"
    ACCOUNT_SCOPE_MISMATCH = "DATA_HUB_ACCOUNT_SCOPE_MISMATCH"
    CURRENCY_SCOPE_MISMATCH = "DATA_HUB_CURRENCY_SCOPE_MISMATCH"
    INVALID_CSV = "DATA_HUB_INVALID_CSV"
    DUPLICATE_CSV_HEADERS = "DATA_HUB_DUPLICATE_CSV_HEADERS"
    AMBIGUOUS_CSV_LAYOUT = "DATA_HUB_AMBIGUOUS_CSV_LAYOUT"
    UNKNOWN_CSV_LAYOUT = "DATA_HUB_UNKNOWN_CSV_LAYOUT"
    CSV_COLUMNS_MISSING = "DATA_HUB_CSV_COLUMNS_MISSING"
    IDENTIFIER_TOO_LONG = "DATA_HUB_IDENTIFIER_TOO_LONG"
    DATE_LAYOUT_UNSUPPORTED = "DATA_HUB_DATE_LAYOUT_UNSUPPORTED"
    OWNERSHIP_DECLARATION_REQUIRED = "DATA_HUB_OWNERSHIP_DECLARATION_REQUIRED"
    ACCOUNT_OWNER_MISMATCH = "DATA_HUB_ACCOUNT_OWNER_MISMATCH"
    ACCOUNT_NOT_FOUND = "DATA_HUB_ACCOUNT_NOT_FOUND"
    OWNER_SCOPE_DENIED = "DATA_HUB_OWNER_SCOPE_DENIED"
    CONFIRMATION_NOT_AUTHORIZED = "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED"
    SCHEMA_PENDING = "DATA_HUB_SCHEMA_PENDING"
    LINK_NOT_FOUND = "DATA_HUB_LINK_NOT_FOUND"
    LINK_CONFLICT = "DATA_HUB_LINK_CONFLICT"
    AUTHORIZATION_REVOKED_OR_EXPIRED = "DATA_HUB_AUTHORIZATION_REVOKED_OR_EXPIRED"
    CONFIRM_CAPABILITY_REQUIRED = "DATA_HUB_CONFIRM_CAPABILITY_REQUIRED"
    RUN_NOT_FOUND = "DATA_HUB_RUN_NOT_FOUND"
    REVISION_STALE = "DATA_HUB_REVISION_STALE"
    LINK_REVISION_STALE = "DATA_HUB_LINK_REVISION_STALE"
    PREVIEW_STALE = "DATA_HUB_PREVIEW_STALE"
    IDEMPOTENCY_CONFLICT = "DATA_HUB_IDEMPOTENCY_CONFLICT"
    DECISIONS_INCOMPLETE = "DATA_HUB_DECISIONS_INCOMPLETE"
    DIVERGENCE_OVERWRITE_FORBIDDEN = "DATA_HUB_DIVERGENCE_OVERWRITE_FORBIDDEN"
    BLOCKING_ERRORS_PRESENT = "DATA_HUB_BLOCKING_ERRORS_PRESENT"
    AMOUNT_PRECISION_UNSUPPORTED = "DATA_HUB_AMOUNT_PRECISION_UNSUPPORTED"
    CONFIRMATION_ACK_REQUIRED = "DATA_HUB_CONFIRMATION_ACK_REQUIRED"
    DECISION_INVALID = "DATA_HUB_DECISION_INVALID"


class DecisionAction(str, Enum):
    ADMIT_NEW = "ADMIT_NEW"
    SKIP_SOURCE = "SKIP_SOURCE"
    KEEP_EXISTING = "KEEP_EXISTING"


class DataHubError(Exception):
    """Sanitized domain error; NEVER carries raw financial amounts or row descriptions."""

    def __init__(
        self,
        code: DataHubErrorCode,
        *,
        status_code: int = 422,
        detail_code: str | None = None,
    ) -> None:
        self.code = code
        self.status_code = status_code
        self.detail_code = detail_code or code.value
        super().__init__(self.detail_code)


@dataclass(frozen=True)
class CsvColumnMapping:
    date_column: str
    amount_column: str
    description_column: str
    fitid_column: str | None = None
    type_column: str | None = None
    currency_column: str | None = None


@dataclass(frozen=True)
class CsvLayoutSpec:
    layout_id: str
    version: str
    label: str
    description: str
    delimiter: str
    decimal_separator: str
    thousands_separator: str | None
    date_format: str
    encoding: str
    default_mapping: CsvColumnMapping


CSV_LAYOUT_REGISTRY: Mapping[str, CsvLayoutSpec] = {
    "finanalytics.csv.generic.v1": CsvLayoutSpec(
        layout_id="finanalytics.csv.generic.v1",
        version="1.0.0",
        label="CSV Genérico Mapeado (v1)",
        description="Layout explícito com seleção manual de colunas, delimitador, separador decimal e formato de data.",
        delimiter=";",
        decimal_separator=",",
        thousands_separator=None,
        date_format="%d/%m/%Y",
        encoding="utf-8",
        default_mapping=CsvColumnMapping(
            date_column="data",
            amount_column="valor",
            description_column="descricao",
            fitid_column="fitid",
            type_column="tipo",
            currency_column="moeda",
        ),
    ),
    "br.bank.semicolon_br.v1": CsvLayoutSpec(
        layout_id="br.bank.semicolon_br.v1",
        version="1.0.0",
        label="Extrato Bancário BR (ponto-e-vírgula, vírgula decimal · v1)",
        description="Preset para extratos bancários brasileiros com delimitador ';', data DD/MM/AAAA e decimal ','.",
        delimiter=";",
        decimal_separator=",",
        thousands_separator=".",
        date_format="%d/%m/%Y",
        encoding="utf-8",
        default_mapping=CsvColumnMapping(
            date_column="Data",
            amount_column="Valor",
            description_column="Descricao",
            fitid_column="Identificador",
            type_column="Tipo",
            currency_column=None,
        ),
    ),
    "br.card.comma_iso.v1": CsvLayoutSpec(
        layout_id="br.card.comma_iso.v1",
        version="1.0.0",
        label="Extrato / Cartão ISO (vírgula, ponto decimal · v1)",
        description="Preset para exportações com delimitador ',', data AAAA-MM-DD e separador decimal '.'.",
        delimiter=",",
        decimal_separator=".",
        thousands_separator=None,
        date_format="%Y-%m-%d",
        encoding="utf-8",
        default_mapping=CsvColumnMapping(
            date_column="date",
            amount_column="amount",
            description_column="title",
            fitid_column="id",
            type_column="type",
            currency_column="currency",
        ),
    ),
}


@dataclass(frozen=True)
class DocumentScope:
    institution_code: str
    external_account_id: str
    declared_currency: str
    document_institution: str | None = None
    document_account_id: str | None = None
    document_account_type: str | None = None
    document_currency: str | None = None
    statement_start_date: date | None = None
    statement_end_date: date | None = None
    encoding_used: str = "utf-8"
    layout_id: str | None = None
    ownership_proven: bool = False


@dataclass(frozen=True)
class StagedUniversalEntry:
    row_number: int
    parser_id: str
    parser_version: str
    file_format: UniversalFileFormat
    document_sha256: str
    institution_code: str
    external_account_id: str
    external_account_type: str | None
    fitid: str | None
    effective_date: date
    competence_month: str
    currency: str
    entry_type: str
    amount: Decimal
    description: str
    formula_injection_flagged: bool = False
    provenance: Mapping[str, Any] = field(default_factory=dict)

    @property
    def source_namespace(self) -> str:
        """Canonical source namespace isolating OFX, CSV, Pierre, Pluggy, and future providers."""
        if self.file_format in (UniversalFileFormat.OFX_XML, UniversalFileFormat.OFX_SGML):
            return "OFX"
        if self.file_format is UniversalFileFormat.CSV_VERSIONED:
            return "CSV"
        return self.file_format.value.upper()

    @property
    def composite_identity_key(self) -> tuple[str, str, str, str] | None:
        """Namespaced composite identity: (source_namespace, institution, external_account, fitid)."""
        if not self.fitid:
            return None
        return (self.source_namespace, self.institution_code, self.external_account_id, self.fitid)

    @property
    def ofx_identity_key(self) -> tuple[str, str, str] | None:
        """Composite OFX/external identity: (institution, external_account, fitid)."""
        if not self.fitid:
            return None
        return (self.institution_code, self.external_account_id, self.fitid)


@dataclass(frozen=True)
class InvalidStagedRow:
    row_number: int
    error_code: str
    field_name: str | None = None


@dataclass(frozen=True)
class ParseResult:
    file_format: UniversalFileFormat
    parser_id: str
    parser_version: str
    document_sha256: str
    byte_size: int
    scope: DocumentScope
    entries: tuple[StagedUniversalEntry, ...]
    invalid_rows: tuple[InvalidStagedRow, ...]
    formula_warnings_count: int
    coverage_notes: tuple[str, ...]
    total_rows_seen: int
