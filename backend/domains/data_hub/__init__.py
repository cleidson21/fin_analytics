"""Data Hub 01 — Governed universal file import domain (OFX XML, OFX SGML, versioned CSV).

Strictly preview-only in Data Hub 01: zero financial writes, zero automatic confirmation,
zero reuse of Pierre/Wealth D3 certificates for new sources, zero AI involvement.
"""
from backend.domains.data_hub.contracts import (
    CSV_LAYOUT_REGISTRY,
    CsvColumnMapping,
    CsvLayoutSpec,
    DataHubError,
    DataHubErrorCode,
    DocumentScope,
    ParseResult,
    PreviewEffectKind,
    StagedUniversalEntry,
    UniversalFileFormat,
)

__all__ = [
    "CSV_LAYOUT_REGISTRY",
    "CsvColumnMapping",
    "CsvLayoutSpec",
    "DataHubError",
    "DataHubErrorCode",
    "DocumentScope",
    "ParseResult",
    "PreviewEffectKind",
    "StagedUniversalEntry",
    "UniversalFileFormat",
]
