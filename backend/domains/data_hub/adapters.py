"""Hardened, deterministic parsers for OFX XML, OFX SGML 1.x legacy, and versioned CSV.

Security invariants (P3):
- Rejects files > MAX_FILE_BYTES (2 MiB) or rows > MAX_ROWS (5,000).
- Rejects binary magic headers (PDF/ZIP/PNG/EXE/null bytes).
- Blocks XML DOCTYPE, ENTITY, xml-stylesheet, SYSTEM/PUBLIC declarations before parsing.
- Bounds XML tree depth (<= 32) and total XML nodes (<= 100,000) via streaming iterparse.
- Parses legacy OFX 1.x SGML with an explicit bounded block/leaf tokenizer (no unsafe generic
  SGML-to-XML rewriting, strict encoding allowlist, strict truncation detection).
- Parses CSV strictly with declared delimiter, decimal separator, optional thousands separator,
  date format, and explicit column mapping; detects and flags spreadsheet formula injection.
- Never includes raw financial values, descriptions, or PII in exception messages or logs.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.domains.data_hub.contracts import (
    CSV_LAYOUT_REGISTRY,
    CsvColumnMapping,
    DataHubError,
    DataHubErrorCode,
    DocumentScope,
    InvalidStagedRow,
    ParseResult,
    StagedUniversalEntry,
    UniversalFileFormat,
)

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB
MAX_ROWS = 5_000
MAX_XML_DEPTH = 32
MAX_XML_NODES = 100_000
MAX_DESCRIPTION_LEN = 240
MAX_IDENTIFIER_LEN = 255  # OFX 2.2 specification ceiling; identifiers > 255 are rejected, never truncated

OFX_XML_PARSER_ID = "data_hub.ofx_xml"
OFX_XML_PARSER_VERSION = "1.0.0"
OFX_SGML_PARSER_ID = "data_hub.ofx_sgml"
OFX_SGML_PARSER_VERSION = "1.0.0"
CSV_PARSER_ID = "data_hub.csv_versioned"
CSV_PARSER_VERSION = "1.0.0"

ADMITTED_CSV_DELIMITERS = frozenset({",", ";", "\t"})
ADMITTED_DECIMAL_SEPARATORS = frozenset({".", ","})
ADMITTED_DATE_FORMATS = frozenset({"%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"})
ADMITTED_ENCODINGS = frozenset({"utf-8", "utf-8-sig", "cp1252", "latin-1"})

_BINARY_PREFIXES = (
    b"%PDF-",
    b"PK\x03\x04",
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",
    b"GIF8",
    b"MZ",
    b"\x7fELF",
    b"SQLite format 3\x00",
)

_UNSAFE_XML_RE = re.compile(
    r"<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)\b|<\?\s*xml-stylesheet\b",
    re.IGNORECASE,
)
_OFX_DATE_RE = re.compile(
    r"^([0-9]{4})([0-9]{2})([0-9]{2})(?:[0-9]{4,6}(?:\.[0-9]{1,3})?)?(?:\[[^\]]{1,24}\])?$"
)
_ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_SAFE_SCOPE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/ -]{0,95}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SGML_TAG_RE = re.compile(r"<(/?)([A-Za-z0-9_.]{1,48})>")
_PURE_NUMERIC_RE = re.compile(r"^[+-]?\d[\d.,]*$")

_OFX_TYPE_MAP: dict[str, str] = {
    "DEBIT": "DEBIT",
    "CREDIT": "CREDIT",
    "INT": "INTEREST",
    "DIV": "DIVIDEND",
    "FEE": "FEE",
    "SRVCHG": "FEE",
    "DEP": "CREDIT",
    "ATM": "DEBIT",
    "POS": "DEBIT",
    "XFER": "TRANSFER",
    "CHECK": "DEBIT",
    "PAYMENT": "PAYMENT",
    "CASH": "DEBIT",
    "DIRECTDEP": "CREDIT",
    "DIRECTDEBIT": "DEBIT",
    "REPEATPMT": "PAYMENT",
    "OTHER": "OTHER",
}


def _validate_raw_bytes(raw: bytes) -> str:
    if not raw:
        raise DataHubError(DataHubErrorCode.FILE_EMPTY, status_code=422)
    if len(raw) > MAX_FILE_BYTES:
        raise DataHubError(DataHubErrorCode.FILE_TOO_LARGE, status_code=413)
    if b"\x00" in raw:
        raise DataHubError(DataHubErrorCode.UNEXPECTED_CONTENT, status_code=422)
    for prefix in _BINARY_PREFIXES:
        if raw.startswith(prefix):
            raise DataHubError(DataHubErrorCode.UNEXPECTED_CONTENT, status_code=422)
    return hashlib.sha256(raw).hexdigest()


def _validate_declared_scope(
    institution_code: str,
    external_account_id: str,
    declared_currency: str,
) -> tuple[str, str, str]:
    inst = institution_code.strip()
    acct = external_account_id.strip()
    curr = declared_currency.strip().upper()
    if (
        not inst
        or not acct
        or not _SAFE_SCOPE_RE.fullmatch(inst)
        or not _SAFE_SCOPE_RE.fullmatch(acct)
        or not _ISO_CURRENCY_RE.fullmatch(curr)
    ):
        raise DataHubError(DataHubErrorCode.SOURCE_SCOPE_REQUIRED, status_code=422)
    return inst, acct, curr


def _decode_strict(raw: bytes, encoding: str) -> str:
    norm_enc = encoding.strip().lower()
    if norm_enc not in ADMITTED_ENCODINGS:
        raise DataHubError(DataHubErrorCode.ENCODING_UNSUPPORTED, status_code=422)
    codec = "utf-8-sig" if norm_enc == "utf-8" else norm_enc
    try:
        return raw.decode(codec, errors="strict")
    except UnicodeDecodeError as exc:
        raise DataHubError(DataHubErrorCode.ENCODING_UNSUPPORTED, status_code=422) from exc


def is_formula_injection_cell(raw_value: str) -> bool:
    """Detect spreadsheet formula prefixes (OWASP CSV injection), excluding pure signed numbers."""
    if not raw_value:
        return False
    stripped = raw_value.lstrip(" ")
    if not stripped:
        return False
    first = stripped[0]
    if first in ("=", "@", "\t", "\r"):
        return True
    if first in ("+", "-"):
        # Pure numeric values like "-125,40" or "+50.00" are valid amounts, not formulas
        if _PURE_NUMERIC_RE.fullmatch(stripped):
            return False
        return True
    return False


def sanitize_description(raw_value: str | None) -> tuple[str, bool]:
    """Sanitize description text and flag/neutralize spreadsheet formula payloads."""
    if raw_value is None:
        return "", False
    cleaned = _CONTROL_CHARS_RE.sub(" ", raw_value).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    flagged = is_formula_injection_cell(cleaned)
    if flagged:
        cleaned = f"'{cleaned}"
    return cleaned[:MAX_DESCRIPTION_LEN], flagged


def escape_csv_export_cell(value: str | None) -> str:
    """Safely neutralize any spreadsheet formula prefix before exporting text back to CSV."""
    if not value:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", value)
    if is_formula_injection_cell(cleaned):
        return f"'{cleaned}"
    return cleaned


def _validate_fitid(raw_value: str | None) -> str | None:
    """Validate FITID / source identifier strictly without silent truncation."""
    if raw_value is None:
        return None
    cleaned = _CONTROL_CHARS_RE.sub("", raw_value).strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_IDENTIFIER_LEN:
        raise ValueError("IDENTIFIER_TOO_LONG")
    return cleaned


def _validate_and_normalize_csv_headers(raw_headers: list[str]) -> tuple[list[str], dict[str, int]]:
    """Validate CSV headers rejecting empty, exact, case/space/BOM, and accent-folded duplicates."""
    if not raw_headers:
        raise DataHubError(DataHubErrorCode.CSV_COLUMNS_MISSING, status_code=422)

    clean_headers: list[str] = []
    seen_exact: set[str] = set()
    seen_case: set[str] = set()
    seen_semantic: set[str] = set()
    index_by_header: dict[str, int] = {}

    for idx, raw in enumerate(raw_headers):
        stripped = raw.lstrip("\ufeff")
        cleaned = _CONTROL_CHARS_RE.sub("", stripped).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        cleaned = unicodedata.normalize("NFKC", cleaned)
        if not cleaned or len(cleaned) > 80:
            raise DataHubError(DataHubErrorCode.INVALID_CSV, status_code=422)

        case_key = cleaned.casefold()
        semantic_key = "".join(
            ch for ch in unicodedata.normalize("NFKD", case_key) if not unicodedata.combining(ch)
        )
        if cleaned in seen_exact or case_key in seen_case or semantic_key in seen_semantic:
            raise DataHubError(DataHubErrorCode.DUPLICATE_CSV_HEADERS, status_code=422)

        seen_exact.add(cleaned)
        seen_case.add(case_key)
        seen_semantic.add(semantic_key)
        clean_headers.append(cleaned)
        index_by_header[cleaned] = idx

    return clean_headers, index_by_header


def parse_strict_decimal(
    raw_value: str,
    *,
    decimal_separator: str = ".",
    thousands_separator: str | None = None,
) -> Decimal:
    """Parse strict Decimal without silently resolving ambiguous separators or floats."""
    if decimal_separator not in ADMITTED_DECIMAL_SEPARATORS:
        raise ValueError("DECIMAL_LAYOUT_UNSUPPORTED")
    if thousands_separator is not None and (
        thousands_separator not in (".", ",", " ") or thousands_separator == decimal_separator
    ):
        raise ValueError("AMBIGUOUS_CSV_LAYOUT")

    text = raw_value.strip()
    if not text:
        raise ValueError("INVALID_AMOUNT")

    # Reject scientific notation or currency symbols embedded in amount cells
    if any(ch in text for ch in ("e", "E", "$", "R", "%", "€", "£")):
        raise ValueError("INVALID_AMOUNT")

    sign = ""
    if text[0] in ("+", "-"):
        sign, text = text[0], text[1:].strip()
    if not text:
        raise ValueError("INVALID_AMOUNT")

    if thousands_separator is not None:
        if thousands_separator in text:
            # Validate strict 3-digit grouping before stripping thousands separator
            parts_dec = text.split(decimal_separator)
            if len(parts_dec) > 2:
                raise ValueError("AMBIGUOUS_DECIMAL")
            int_part = parts_dec[0]
            groups = int_part.split(thousands_separator)
            if (
                not groups[0].isdigit()
                or not 1 <= len(groups[0]) <= 3
                or any(not g.isdigit() or len(g) != 3 for g in groups[1:])
            ):
                raise ValueError("AMBIGUOUS_DECIMAL")
            text = "".join(groups) + (f"{decimal_separator}{parts_dec[1]}" if len(parts_dec) == 2 else "")
    else:
        other_sep = "." if decimal_separator == "," else ","
        if other_sep in text:
            raise ValueError("AMBIGUOUS_DECIMAL")

    if text.count(decimal_separator) > 1:
        raise ValueError("AMBIGUOUS_DECIMAL")

    canonical = text.replace(decimal_separator, ".") if decimal_separator == "," else text
    if not re.fullmatch(r"\d+(?:\.\d+)?", canonical):
        raise ValueError("INVALID_AMOUNT")

    try:
        dec = Decimal(f"{sign}{canonical}")
    except InvalidOperation as exc:
        raise ValueError("INVALID_AMOUNT") from exc
    if not dec.is_finite():
        raise ValueError("INVALID_AMOUNT")
    return dec


def _parse_ofx_date(raw: str | None) -> date:
    if not raw:
        raise ValueError("INVALID_DATE")
    match = _OFX_DATE_RE.fullmatch(raw.strip())
    if not match:
        raise ValueError("INVALID_DATE")
    y, m, d = int(match.group(1)), int(match.group(2)), int(match.group(3))
    try:
        return date(y, m, d)
    except ValueError as exc:
        raise ValueError("INVALID_DATE") from exc


def _parse_csv_date(raw: str | None, date_format: str) -> date:
    if not raw or date_format not in ADMITTED_DATE_FORMATS:
        raise ValueError("INVALID_DATE")
    text = raw.strip()
    try:
        return datetime.strptime(text, date_format).date()
    except ValueError as exc:
        raise ValueError("INVALID_DATE") from exc


def _normalize_ofx_type(raw_type: str | None, amount: Decimal) -> str:
    if raw_type:
        upper = raw_type.strip().upper()
        if upper in _OFX_TYPE_MAP:
            return _OFX_TYPE_MAP[upper]
    return "DEBIT" if amount < 0 else "CREDIT"


def _strip_xml_ns(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _parse_xml_bounded(text: str) -> ET.Element:
    """Stream-parse XML enforcing strict depth and node count limits."""
    depth = 0
    node_count = 0
    root: ET.Element | None = None
    try:
        context = ET.iterparse(io.StringIO(text), events=("start", "end"))
        for event, elem in context:
            if event == "start":
                depth += 1
                node_count += 1
                if depth > MAX_XML_DEPTH:
                    raise DataHubError(DataHubErrorCode.XML_DEPTH_EXCEEDED, status_code=422)
                if node_count > MAX_XML_NODES:
                    raise DataHubError(DataHubErrorCode.XML_NODE_LIMIT_EXCEEDED, status_code=422)
                if root is None:
                    root = elem
            else:
                depth -= 1
    except DataHubError:
        raise
    except ET.ParseError as exc:
        msg = str(exc).lower()
        if "no element found" in msg or "unclosed token" in msg or "unexpected end" in msg:
            raise DataHubError(DataHubErrorCode.TRUNCATED_FILE, status_code=422) from None
        raise DataHubError(DataHubErrorCode.INVALID_OFX_XML, status_code=422) from None

    if root is None or _strip_xml_ns(root.tag).upper() != "OFX":
        raise DataHubError(DataHubErrorCode.INVALID_OFX_XML, status_code=422)
    return root


def _find_child_text(parent: ET.Element, *tag_names: str) -> str | None:
    targets = {t.upper() for t in tag_names}
    for child in parent:
        if _strip_xml_ns(child.tag).upper() in targets:
            return (child.text or "").strip() or None
    return None


def _find_descendant_text(root: ET.Element, path_tags: tuple[str, ...]) -> str | None:
    current: list[ET.Element] = [root]
    for step in path_tags:
        step_up = step.upper()
        next_level: list[ET.Element] = []
        for elem in current:
            for desc in elem.iter():
                if desc is not elem and _strip_xml_ns(desc.tag).upper() == step_up:
                    next_level.append(desc)
        if not next_level:
            return None
        current = next_level
    return (current[0].text or "").strip() or None


def parse_ofx_xml(
    raw: bytes,
    *,
    institution_code: str,
    external_account_id: str,
    declared_currency: str,
) -> ParseResult:
    """Parse OFX 2.x XML with strict XML security controls and full provenance."""
    sha256 = _validate_raw_bytes(raw)
    inst, acct, curr = _validate_declared_scope(
        institution_code, external_account_id, declared_currency
    )
    text = _decode_strict(raw, "utf-8")

    if _UNSAFE_XML_RE.search(text):
        raise DataHubError(DataHubErrorCode.XML_UNSAFE_DECLARATION, status_code=422)

    stripped_head = text.lstrip()
    if stripped_head.upper().startswith("OFXHEADER:"):
        raise DataHubError(DataHubErrorCode.FORMAT_MISMATCH, status_code=422)

    # Strip optional OFX 2.x processing instruction <?OFX ...?> before XML parsing
    cleaned_xml = re.sub(r"<\?OFX\b[^>]*\?>", "", text, flags=re.IGNORECASE)
    root = _parse_xml_bounded(cleaned_xml)

    # P0: Reject multi-account / multi-statement OFX XML files explicitly before preview
    stmt_blocks = [
        e for e in root.iter() if _strip_xml_ns(e.tag).upper() in ("STMTRS", "CCSTMTRS")
    ]
    acct_blocks = [
        e for e in root.iter() if _strip_xml_ns(e.tag).upper() in ("BANKACCTFROM", "CCACCTFROM")
    ]
    tranlist_blocks = [
        e for e in root.iter() if _strip_xml_ns(e.tag).upper() == "BANKTRANLIST"
    ]
    acctid_elems = [
        e for e in root.iter() if _strip_xml_ns(e.tag).upper() == "ACCTID"
    ]
    curdef_elems = [
        e for e in root.iter() if _strip_xml_ns(e.tag).upper() == "CURDEF"
    ]
    fi_blocks = [
        e for e in root.iter() if _strip_xml_ns(e.tag).upper() == "FI"
    ]
    distinct_fis = {
        (_find_child_text(fi, "FID"), _find_child_text(fi, "ORG")) for fi in fi_blocks
    }
    if (
        len(stmt_blocks) > 1
        or len(acct_blocks) > 1
        or len(tranlist_blocks) > 1
        or len(acctid_elems) > 1
        or len(curdef_elems) > 1
        or len(distinct_fis) > 1
    ):
        raise DataHubError(DataHubErrorCode.MULTI_ACCOUNT_OFX_UNSUPPORTED, status_code=422)

    # A sole statement does not authorize transactions located outside that statement.
    if stmt_blocks:
        statement_nodes = set(stmt_blocks[0].iter())
        if any(block not in statement_nodes for block in (*acct_blocks, *tranlist_blocks)):
            raise DataHubError(DataHubErrorCode.MULTI_ACCOUNT_OFX_UNSUPPORTED, status_code=422)

    scope_root = stmt_blocks[0] if stmt_blocks else root

    doc_fid = _find_descendant_text(root, ("FI", "FID"))
    doc_org = _find_descendant_text(root, ("FI", "ORG"))
    doc_inst = doc_fid or doc_org
    if doc_fid and doc_fid != inst and (not doc_org or doc_org != inst):
        raise DataHubError(DataHubErrorCode.INSTITUTION_SCOPE_MISMATCH, status_code=422)

    doc_acct = _find_descendant_text(scope_root, ("BANKACCTFROM", "ACCTID")) or _find_descendant_text(
        scope_root, ("CCACCTFROM", "ACCTID")
    )
    doc_acct_type = _find_descendant_text(scope_root, ("BANKACCTFROM", "ACCTTYPE"))
    if doc_acct_type is None and _find_descendant_text(scope_root, ("CCACCTFROM", "ACCTID")):
        doc_acct_type = "CREDITCARD"

    if doc_acct is not None and doc_acct != acct:
        raise DataHubError(DataHubErrorCode.ACCOUNT_SCOPE_MISMATCH, status_code=422)

    doc_currency_raw = _find_descendant_text(scope_root, ("CURDEF",))
    doc_currency = doc_currency_raw.upper() if doc_currency_raw else None
    if doc_currency and not _ISO_CURRENCY_RE.fullmatch(doc_currency):
        raise DataHubError(DataHubErrorCode.CURRENCY_SCOPE_MISMATCH, status_code=422)

    dtstart_raw = _find_descendant_text(scope_root, ("BANKTRANLIST", "DTSTART"))
    dtend_raw = _find_descendant_text(scope_root, ("BANKTRANLIST", "DTEND"))
    stmt_start: date | None = None
    stmt_end: date | None = None
    coverage_notes: list[str] = []
    try:
        stmt_start = _parse_ofx_date(dtstart_raw) if dtstart_raw else None
        stmt_end = _parse_ofx_date(dtend_raw) if dtend_raw else None
    except ValueError:
        coverage_notes.append("STATEMENT_PERIOD_INVALID")

    if stmt_start is None or stmt_end is None:
        coverage_notes.append("STATEMENT_PERIOD_BOUNDS_MISSING")
    if doc_acct is None:
        coverage_notes.append("DOCUMENT_ACCOUNT_ID_MISSING")

    all_stmttrn_nodes = [
        elem for elem in root.iter() if _strip_xml_ns(elem.tag).upper() == "STMTTRN"
    ]
    if tranlist_blocks:
        stmttrn_nodes = [
            elem for elem in tranlist_blocks[0].iter() if _strip_xml_ns(elem.tag).upper() == "STMTTRN"
        ]
        if len(stmttrn_nodes) != len(all_stmttrn_nodes):
            raise DataHubError(DataHubErrorCode.MULTI_ACCOUNT_OFX_UNSUPPORTED, status_code=422)
    else:
        if all_stmttrn_nodes:
            raise DataHubError(DataHubErrorCode.INVALID_OFX_XML, status_code=422)
        stmttrn_nodes = []

    if len(stmttrn_nodes) > MAX_ROWS:
        raise DataHubError(DataHubErrorCode.TOO_MANY_ROWS, status_code=422)

    entries: list[StagedUniversalEntry] = []
    invalid_rows: list[InvalidStagedRow] = []
    formula_warnings = 0

    for idx, node in enumerate(stmttrn_nodes, 1):
        dtposted_raw = _find_child_text(node, "DTPOSTED")
        trnamt_raw = _find_child_text(node, "TRNAMT")
        fitid_raw = _find_child_text(node, "FITID")
        trntype_raw = _find_child_text(node, "TRNTYPE")
        name_raw = _find_child_text(node, "NAME")
        memo_raw = _find_child_text(node, "MEMO")
        row_cur_raw = _find_descendant_text(node, ("CURRENCY", "CURSYM"))

        try:
            eff_date = _parse_ofx_date(dtposted_raw)
        except ValueError:
            invalid_rows.append(InvalidStagedRow(idx, "INVALID_DATE", "DTPOSTED"))
            continue

        try:
            # OFX specification mandates dot decimal (some Brazilian banks emit comma without dot)
            amt_str = (trnamt_raw or "").strip()
            dec_sep = "," if ("," in amt_str and "." not in amt_str) else "."
            amount = parse_strict_decimal(amt_str, decimal_separator=dec_sep)
        except ValueError as err:
            invalid_rows.append(InvalidStagedRow(idx, str(err), "TRNAMT"))
            continue

        row_currency = (row_cur_raw or doc_currency or curr).upper()
        if not _ISO_CURRENCY_RE.fullmatch(row_currency):
            invalid_rows.append(InvalidStagedRow(idx, "INVALID_CURRENCY", "CURSYM"))
            continue

        try:
            fitid = _validate_fitid(fitid_raw)
        except ValueError:
            invalid_rows.append(InvalidStagedRow(idx, "IDENTIFIER_TOO_LONG", "FITID"))
            continue

        combined_desc = " — ".join(p for p in (name_raw, memo_raw) if p)
        desc, flagged = sanitize_description(combined_desc)
        if flagged:
            formula_warnings += 1

        if fitid is None:
            if "MISSING_FITID_IN_ROWS" not in coverage_notes:
                coverage_notes.append("MISSING_FITID_IN_ROWS")

        entries.append(
            StagedUniversalEntry(
                row_number=idx,
                parser_id=OFX_XML_PARSER_ID,
                parser_version=OFX_XML_PARSER_VERSION,
                file_format=UniversalFileFormat.OFX_XML,
                document_sha256=sha256,
                institution_code=inst,
                external_account_id=acct,
                external_account_type=doc_acct_type,
                fitid=fitid,
                effective_date=eff_date,
                competence_month=eff_date.strftime("%Y-%m"),
                currency=row_currency,
                entry_type=_normalize_ofx_type(trntype_raw, amount),
                amount=amount,
                description=desc,
                formula_injection_flagged=flagged,
                provenance={
                    "file_format": UniversalFileFormat.OFX_XML.value,
                    "parser_id": OFX_XML_PARSER_ID,
                    "parser_version": OFX_XML_PARSER_VERSION,
                    "document_sha256": sha256,
                    "source_line_no": idx,
                    "date_semantics": "CIVIL_DATE_AS_DECLARED",
                    "raw_trntype": (trntype_raw or "")[:32] or None,
                    "ownership_proven": False,
                },
            )
        )

    scope = DocumentScope(
        institution_code=inst,
        external_account_id=acct,
        declared_currency=curr,
        document_institution=doc_inst,
        document_account_id=doc_acct,
        document_account_type=doc_acct_type,
        document_currency=doc_currency,
        statement_start_date=stmt_start,
        statement_end_date=stmt_end,
        encoding_used="utf-8",
        ownership_proven=False,
    )
    return ParseResult(
        file_format=UniversalFileFormat.OFX_XML,
        parser_id=OFX_XML_PARSER_ID,
        parser_version=OFX_XML_PARSER_VERSION,
        document_sha256=sha256,
        byte_size=len(raw),
        scope=scope,
        entries=tuple(entries),
        invalid_rows=tuple(invalid_rows),
        formula_warnings_count=formula_warnings,
        coverage_notes=tuple(coverage_notes),
        total_rows_seen=len(stmttrn_nodes),
    )


def _detect_sgml_encoding(header_bytes: bytes) -> str:
    """Resolve encoding strictly from OFX 1.x header lines without guessing."""
    try:
        header_ascii = header_bytes.decode("ascii", errors="strict")
    except UnicodeDecodeError as exc:
        raise DataHubError(DataHubErrorCode.INVALID_OFX_SGML, status_code=422) from exc

    headers: dict[str, str] = {}
    for line in header_ascii.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" not in line:
            raise DataHubError(DataHubErrorCode.INVALID_OFX_SGML, status_code=422)
        key, val = line.split(":", 1)
        headers[key.strip().upper()] = val.strip().upper()

    if headers.get("OFXHEADER") != "100" or headers.get("DATA") != "OFXSGML":
        raise DataHubError(DataHubErrorCode.INVALID_OFX_SGML, status_code=422)

    enc = headers.get("ENCODING", "USASCII")
    charset = headers.get("CHARSET", "1252")
    if enc == "UTF-8" or charset == "UTF-8":
        return "utf-8"
    if charset in ("1252", "WINDOWS-1252"):
        return "cp1252"
    if charset in ("ISO-8859-1", "8859-1", "NONE"):
        return "latin-1"
    raise DataHubError(DataHubErrorCode.ENCODING_UNSUPPORTED, status_code=422)


def _extract_sgml_leaf(block: str, tag_name: str) -> str | None:
    pattern = re.compile(
        rf"<{re.escape(tag_name)}>([^<\r\n]+?)(?:</{re.escape(tag_name)}>|(?=<|\r|\n|$))",
        re.IGNORECASE,
    )
    match = pattern.search(block)
    if not match:
        return None
    val = match.group(1).strip()
    return val or None


def _extract_sgml_section(body: str, tag_name: str) -> str | None:
    pattern = re.compile(
        rf"<{re.escape(tag_name)}>(.*?)</{re.escape(tag_name)}>",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(body)
    return match.group(1) if match else None


def parse_ofx_sgml(
    raw: bytes,
    *,
    institution_code: str,
    external_account_id: str,
    declared_currency: str,
) -> ParseResult:
    """Safe, bounded parser for legacy OFX 1.x SGML (OFXHEADER:100 / DATA:OFXSGML).

    Explicitly rejects unsafe XML declarations, truncated <OFX> / <STMTTRN> blocks,
    and arbitrary malformed SGML rather than attempting generic SGML-to-XML rewriting.
    """
    sha256 = _validate_raw_bytes(raw)
    inst, acct, curr = _validate_declared_scope(
        institution_code, external_account_id, declared_currency
    )

    # Locate <OFX> start in raw bytes before decoding body with declared header charset
    ofx_idx = raw.upper().find(b"<OFX>")
    if ofx_idx <= 0:
        raise DataHubError(DataHubErrorCode.INVALID_OFX_SGML, status_code=422)

    header_bytes = raw[:ofx_idx]
    encoding = _detect_sgml_encoding(header_bytes)
    body = _decode_strict(raw[ofx_idx:], encoding)

    if _UNSAFE_XML_RE.search(body):
        raise DataHubError(DataHubErrorCode.XML_UNSAFE_DECLARATION, status_code=422)

    if "</OFX>" not in body.upper():
        raise DataHubError(DataHubErrorCode.TRUNCATED_FILE, status_code=422)

    # Count opening vs closing <STMTTRN> strictly to detect truncated transactions
    open_trn = len(re.findall(r"<STMTTRN>", body, re.IGNORECASE))
    close_trn = len(re.findall(r"</STMTTRN>", body, re.IGNORECASE))
    if open_trn != close_trn:
        raise DataHubError(DataHubErrorCode.TRUNCATED_FILE, status_code=422)
    if open_trn > MAX_ROWS:
        raise DataHubError(DataHubErrorCode.TOO_MANY_ROWS, status_code=422)

    # P0: Reject multi-account / multi-statement OFX SGML files explicitly before preview
    sgml_stmt_count = len(re.findall(r"<(?:STMTRS|CCSTMTRS)>", body, re.IGNORECASE))
    sgml_acct_block_count = len(re.findall(r"<(?:BANKACCTFROM|CCACCTFROM)>", body, re.IGNORECASE))
    sgml_tranlist_count = len(re.findall(r"<BANKTRANLIST>", body, re.IGNORECASE))
    sgml_acctid_count = len(re.findall(r"<ACCTID>", body, re.IGNORECASE))
    sgml_curdef_count = len(re.findall(r"<CURDEF>", body, re.IGNORECASE))
    if (
        sgml_stmt_count > 1
        or sgml_acct_block_count > 1
        or sgml_tranlist_count > 1
        or sgml_acctid_count > 1
        or sgml_curdef_count > 1
    ):
        raise DataHubError(DataHubErrorCode.MULTI_ACCOUNT_OFX_UNSUPPORTED, status_code=422)

    if sgml_stmt_count == 1:
        statement_block = _extract_sgml_section(body, "STMTRS") or _extract_sgml_section(body, "CCSTMTRS")
        if statement_block is None or (
            (sgml_acct_block_count and not re.search(r"<(?:BANKACCTFROM|CCACCTFROM)>", statement_block, re.IGNORECASE))
            or (sgml_tranlist_count and "<BANKTRANLIST>" not in statement_block.upper())
        ):
            raise DataHubError(DataHubErrorCode.MULTI_ACCOUNT_OFX_UNSUPPORTED, status_code=422)

    fi_block = _extract_sgml_section(body, "FI") or ""
    doc_fid = _extract_sgml_leaf(fi_block, "FID")
    doc_org = _extract_sgml_leaf(fi_block, "ORG")
    doc_inst = doc_fid or doc_org
    if doc_fid and doc_fid != inst and (not doc_org or doc_org != inst):
        raise DataHubError(DataHubErrorCode.INSTITUTION_SCOPE_MISMATCH, status_code=422)

    bank_acct_block = _extract_sgml_section(body, "BANKACCTFROM")
    cc_acct_block = _extract_sgml_section(body, "CCACCTFROM")
    acct_block = bank_acct_block or cc_acct_block or ""
    doc_acct = _extract_sgml_leaf(acct_block, "ACCTID")
    doc_acct_type = (
        _extract_sgml_leaf(bank_acct_block, "ACCTTYPE")
        if bank_acct_block
        else ("CREDITCARD" if cc_acct_block else None)
    )
    if doc_acct is not None and doc_acct != acct:
        raise DataHubError(DataHubErrorCode.ACCOUNT_SCOPE_MISMATCH, status_code=422)

    doc_currency_raw = _extract_sgml_leaf(body, "CURDEF")
    doc_currency = doc_currency_raw.upper() if doc_currency_raw else None
    if doc_currency and not _ISO_CURRENCY_RE.fullmatch(doc_currency):
        raise DataHubError(DataHubErrorCode.CURRENCY_SCOPE_MISMATCH, status_code=422)

    tranlist_block = _extract_sgml_section(body, "BANKTRANLIST")
    dtstart_raw = _extract_sgml_leaf(tranlist_block or "", "DTSTART")
    dtend_raw = _extract_sgml_leaf(tranlist_block or "", "DTEND")
    stmt_start: date | None = None
    stmt_end: date | None = None
    coverage_notes: list[str] = ["OFX_SGML_LEGACY_PARSER"]
    try:
        stmt_start = _parse_ofx_date(dtstart_raw) if dtstart_raw else None
        stmt_end = _parse_ofx_date(dtend_raw) if dtend_raw else None
    except ValueError:
        coverage_notes.append("STATEMENT_PERIOD_INVALID")

    if stmt_start is None or stmt_end is None:
        coverage_notes.append("STATEMENT_PERIOD_BOUNDS_MISSING")
    if doc_acct is None:
        coverage_notes.append("DOCUMENT_ACCOUNT_ID_MISSING")

    if tranlist_block is not None:
        trn_blocks = re.findall(
            r"<STMTTRN>(.*?)</STMTTRN>", tranlist_block, flags=re.IGNORECASE | re.DOTALL
        )
        if len(trn_blocks) != open_trn:
            raise DataHubError(DataHubErrorCode.MULTI_ACCOUNT_OFX_UNSUPPORTED, status_code=422)
    else:
        if open_trn:
            raise DataHubError(DataHubErrorCode.INVALID_OFX_SGML, status_code=422)
        trn_blocks = []

    entries: list[StagedUniversalEntry] = []
    invalid_rows: list[InvalidStagedRow] = []
    formula_warnings = 0

    for idx, block in enumerate(trn_blocks, 1):
        dtposted_raw = _extract_sgml_leaf(block, "DTPOSTED")
        trnamt_raw = _extract_sgml_leaf(block, "TRNAMT")
        fitid_raw = _extract_sgml_leaf(block, "FITID")
        trntype_raw = _extract_sgml_leaf(block, "TRNTYPE")
        name_raw = _extract_sgml_leaf(block, "NAME")
        memo_raw = _extract_sgml_leaf(block, "MEMO")
        row_cur_raw = _extract_sgml_leaf(block, "CURSYM")

        try:
            eff_date = _parse_ofx_date(dtposted_raw)
        except ValueError:
            invalid_rows.append(InvalidStagedRow(idx, "INVALID_DATE", "DTPOSTED"))
            continue

        try:
            amt_str = (trnamt_raw or "").strip()
            dec_sep = "," if ("," in amt_str and "." not in amt_str) else "."
            amount = parse_strict_decimal(amt_str, decimal_separator=dec_sep)
        except ValueError as err:
            invalid_rows.append(InvalidStagedRow(idx, str(err), "TRNAMT"))
            continue

        row_currency = (row_cur_raw or doc_currency or curr).upper()
        if not _ISO_CURRENCY_RE.fullmatch(row_currency):
            invalid_rows.append(InvalidStagedRow(idx, "INVALID_CURRENCY", "CURSYM"))
            continue

        try:
            fitid = _validate_fitid(fitid_raw)
        except ValueError:
            invalid_rows.append(InvalidStagedRow(idx, "IDENTIFIER_TOO_LONG", "FITID"))
            continue

        combined_desc = " — ".join(p for p in (name_raw, memo_raw) if p)
        desc, flagged = sanitize_description(combined_desc)
        if flagged:
            formula_warnings += 1

        if fitid is None and "MISSING_FITID_IN_ROWS" not in coverage_notes:
            coverage_notes.append("MISSING_FITID_IN_ROWS")

        entries.append(
            StagedUniversalEntry(
                row_number=idx,
                parser_id=OFX_SGML_PARSER_ID,
                parser_version=OFX_SGML_PARSER_VERSION,
                file_format=UniversalFileFormat.OFX_SGML,
                document_sha256=sha256,
                institution_code=inst,
                external_account_id=acct,
                external_account_type=doc_acct_type,
                fitid=fitid,
                effective_date=eff_date,
                competence_month=eff_date.strftime("%Y-%m"),
                currency=row_currency,
                entry_type=_normalize_ofx_type(trntype_raw, amount),
                amount=amount,
                description=desc,
                formula_injection_flagged=flagged,
                provenance={
                    "file_format": UniversalFileFormat.OFX_SGML.value,
                    "parser_id": OFX_SGML_PARSER_ID,
                    "parser_version": OFX_SGML_PARSER_VERSION,
                    "document_sha256": sha256,
                    "source_line_no": idx,
                    "encoding_used": encoding,
                    "date_semantics": "CIVIL_DATE_AS_DECLARED",
                    "raw_trntype": (trntype_raw or "")[:32] or None,
                    "ownership_proven": False,
                },
            )
        )

    scope = DocumentScope(
        institution_code=inst,
        external_account_id=acct,
        declared_currency=curr,
        document_institution=doc_inst,
        document_account_id=doc_acct,
        document_account_type=doc_acct_type,
        document_currency=doc_currency,
        statement_start_date=stmt_start,
        statement_end_date=stmt_end,
        encoding_used=encoding,
        ownership_proven=False,
    )
    return ParseResult(
        file_format=UniversalFileFormat.OFX_SGML,
        parser_id=OFX_SGML_PARSER_ID,
        parser_version=OFX_SGML_PARSER_VERSION,
        document_sha256=sha256,
        byte_size=len(raw),
        scope=scope,
        entries=tuple(entries),
        invalid_rows=tuple(invalid_rows),
        formula_warnings_count=formula_warnings,
        coverage_notes=tuple(coverage_notes),
        total_rows_seen=len(trn_blocks),
    )


def inspect_csv_structure(
    raw: bytes,
    *,
    delimiter: str = ";",
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Safely inspect CSV column names and structural counts without leaking financial values."""
    sha256 = _validate_raw_bytes(raw)
    if delimiter not in ADMITTED_CSV_DELIMITERS:
        raise DataHubError(DataHubErrorCode.AMBIGUOUS_CSV_LAYOUT, status_code=422)
    text = _decode_strict(raw, encoding)

    try:
        reader = csv.reader(io.StringIO(text), delimiter=delimiter, strict=True)
        headers = next(reader, None)
        if not headers:
            raise DataHubError(DataHubErrorCode.CSV_COLUMNS_MISSING, status_code=422)
        clean_headers, _ = _validate_and_normalize_csv_headers(headers)

        row_count = 0
        formula_cells = 0
        for row in reader:
            row_count += 1
            if row_count > MAX_ROWS:
                raise DataHubError(DataHubErrorCode.TOO_MANY_ROWS, status_code=422)
            for cell in row:
                if is_formula_injection_cell(cell):
                    formula_cells += 1
    except DataHubError:
        raise
    except csv.Error as exc:
        raise DataHubError(DataHubErrorCode.INVALID_CSV, status_code=422) from exc

    return {
        "document_sha256": sha256,
        "byte_size": len(raw),
        "encoding_used": encoding.lower(),
        "delimiter": delimiter,
        "columns": clean_headers,
        "data_row_count": row_count,
        "formula_cells_flagged": formula_cells,
    }


def parse_csv_versioned(
    raw: bytes,
    *,
    institution_code: str,
    external_account_id: str,
    declared_currency: str,
    layout_id: str,
    delimiter: str | None = None,
    decimal_separator: str | None = None,
    thousands_separator: str | None = None,
    date_format: str | None = None,
    encoding: str | None = None,
    mapping: CsvColumnMapping | None = None,
) -> ParseResult:
    """Parse CSV strictly using a versioned layout specification and explicit column mapping."""
    sha256 = _validate_raw_bytes(raw)
    inst, acct, curr = _validate_declared_scope(
        institution_code, external_account_id, declared_currency
    )
    layout = CSV_LAYOUT_REGISTRY.get(layout_id)
    if layout is None:
        raise DataHubError(DataHubErrorCode.UNKNOWN_CSV_LAYOUT, status_code=422)

    eff_delim = delimiter if delimiter is not None else layout.delimiter
    eff_dec = decimal_separator if decimal_separator is not None else layout.decimal_separator
    eff_thou = thousands_separator if thousands_separator is not None else layout.thousands_separator
    if eff_thou == "":
        eff_thou = None
    eff_date_fmt = date_format if date_format is not None else layout.date_format
    eff_enc = encoding if encoding is not None else layout.encoding
    eff_map = mapping or layout.default_mapping

    if (
        eff_delim not in ADMITTED_CSV_DELIMITERS
        or eff_dec not in ADMITTED_DECIMAL_SEPARATORS
        or eff_delim == eff_dec
        or (eff_thou is not None and (eff_thou == eff_dec or eff_thou == eff_delim))
    ):
        raise DataHubError(DataHubErrorCode.AMBIGUOUS_CSV_LAYOUT, status_code=422)

    if eff_date_fmt not in ADMITTED_DATE_FORMATS:
        raise DataHubError(DataHubErrorCode.DATE_LAYOUT_UNSUPPORTED, status_code=422)

    text = _decode_strict(raw, eff_enc)

    # Reject XML/OFX documents misrouted as CSV
    head_upper = text.lstrip()[:64].upper()
    if head_upper.startswith("<?XML") or head_upper.startswith("<OFX") or head_upper.startswith("OFXHEADER:"):
        raise DataHubError(DataHubErrorCode.FORMAT_MISMATCH, status_code=422)

    try:
        reader = csv.reader(io.StringIO(text), delimiter=eff_delim, strict=True)
        raw_headers = next(reader, None)
        if not raw_headers:
            raise DataHubError(DataHubErrorCode.CSV_COLUMNS_MISSING, status_code=422)

        # P0: Validate exact, case/space/BOM/NFKC, and accent-folded header uniqueness BEFORE indexing rows
        clean_headers, col_index = _validate_and_normalize_csv_headers(raw_headers)
        expected_col_count = len(clean_headers)

        required_cols = [eff_map.date_column, eff_map.amount_column, eff_map.description_column]
        if len(set(required_cols)) != len(required_cols):
            raise DataHubError(DataHubErrorCode.AMBIGUOUS_CSV_LAYOUT, status_code=422)
        for req_col in required_cols:
            if req_col not in col_index:
                raise DataHubError(DataHubErrorCode.CSV_COLUMNS_MISSING, status_code=422)
        for opt_col in (eff_map.fitid_column, eff_map.type_column, eff_map.currency_column):
            if opt_col and opt_col not in col_index:
                raise DataHubError(DataHubErrorCode.CSV_COLUMNS_MISSING, status_code=422)

        date_idx = col_index[eff_map.date_column]
        amount_idx = col_index[eff_map.amount_column]
        desc_idx = col_index[eff_map.description_column]
        fitid_idx = col_index[eff_map.fitid_column] if eff_map.fitid_column else None
        type_idx = col_index[eff_map.type_column] if eff_map.type_column else None
        cur_idx = col_index[eff_map.currency_column] if eff_map.currency_column else None

        entries: list[StagedUniversalEntry] = []
        invalid_rows: list[InvalidStagedRow] = []
        formula_warnings = 0
        total_rows = 0
        min_date: date | None = None
        max_date: date | None = None
        coverage_notes: list[str] = ["CSV_NO_STATEMENT_HEADER_PERIOD"]

        for idx, row_values in enumerate(reader, 1):
            total_rows += 1
            if total_rows > MAX_ROWS:
                raise DataHubError(DataHubErrorCode.TOO_MANY_ROWS, status_code=422)
            if len(row_values) != expected_col_count:
                invalid_rows.append(InvalidStagedRow(idx, "COLUMN_COUNT_MISMATCH", None))
                continue

            raw_date = row_values[date_idx]
            raw_amt = row_values[amount_idx]
            raw_desc = row_values[desc_idx]
            raw_fitid = row_values[fitid_idx] if fitid_idx is not None else ""
            raw_type = row_values[type_idx] if type_idx is not None else ""
            raw_cur = row_values[cur_idx] if cur_idx is not None else ""

            try:
                eff_date = _parse_csv_date(raw_date, eff_date_fmt)
            except ValueError:
                invalid_rows.append(InvalidStagedRow(idx, "INVALID_DATE", eff_map.date_column))
                continue

            try:
                amount = parse_strict_decimal(
                    raw_amt,
                    decimal_separator=eff_dec,
                    thousands_separator=eff_thou,
                )
            except ValueError as err:
                invalid_rows.append(InvalidStagedRow(idx, str(err), eff_map.amount_column))
                continue

            row_currency = (raw_cur.strip().upper() if raw_cur.strip() else curr)
            if not _ISO_CURRENCY_RE.fullmatch(row_currency):
                invalid_rows.append(InvalidStagedRow(idx, "INVALID_CURRENCY", eff_map.currency_column))
                continue

            try:
                clean_fitid = _validate_fitid(raw_fitid)
            except ValueError:
                invalid_rows.append(
                    InvalidStagedRow(idx, "IDENTIFIER_TOO_LONG", eff_map.fitid_column or "FITID")
                )
                continue

            desc, flagged_desc = sanitize_description(raw_desc)
            flagged_other = any(
                is_formula_injection_cell(val)
                for val in (raw_fitid, raw_type)
                if val
            )
            flagged = flagged_desc or flagged_other
            if flagged:
                formula_warnings += 1

            if clean_fitid is None and "MISSING_FITID_IN_ROWS" not in coverage_notes:
                coverage_notes.append("MISSING_FITID_IN_ROWS")

            if min_date is None or eff_date < min_date:
                min_date = eff_date
            if max_date is None or eff_date > max_date:
                max_date = eff_date

            entries.append(
                StagedUniversalEntry(
                    row_number=idx,
                    parser_id=CSV_PARSER_ID,
                    parser_version=f"{CSV_PARSER_VERSION}:{layout.layout_id}@{layout.version}",
                    file_format=UniversalFileFormat.CSV_VERSIONED,
                    document_sha256=sha256,
                    institution_code=inst,
                    external_account_id=acct,
                    external_account_type=None,
                    fitid=clean_fitid,
                    effective_date=eff_date,
                    competence_month=eff_date.strftime("%Y-%m"),
                    currency=row_currency,
                    entry_type=_normalize_ofx_type(raw_type, amount),
                    amount=amount,
                    description=desc,
                    formula_injection_flagged=flagged,
                    provenance={
                        "file_format": UniversalFileFormat.CSV_VERSIONED.value,
                        "parser_id": CSV_PARSER_ID,
                        "parser_version": CSV_PARSER_VERSION,
                        "layout_id": layout.layout_id,
                        "layout_version": layout.version,
                        "document_sha256": sha256,
                        "source_line_no": idx,
                        "encoding_used": eff_enc.lower(),
                        "date_semantics": "CIVIL_DATE_AS_DECLARED",
                        "ownership_proven": False,
                    },
                )
            )
    except DataHubError:
        raise
    except csv.Error as exc:
        raise DataHubError(DataHubErrorCode.INVALID_CSV, status_code=422) from exc

    scope = DocumentScope(
        institution_code=inst,
        external_account_id=acct,
        declared_currency=curr,
        document_institution=None,
        document_account_id=None,
        document_account_type=None,
        document_currency=None,
        statement_start_date=min_date,
        statement_end_date=max_date,
        encoding_used=eff_enc.lower(),
        layout_id=layout.layout_id,
        ownership_proven=False,
    )
    return ParseResult(
        file_format=UniversalFileFormat.CSV_VERSIONED,
        parser_id=CSV_PARSER_ID,
        parser_version=f"{CSV_PARSER_VERSION}:{layout.layout_id}@{layout.version}",
        document_sha256=sha256,
        byte_size=len(raw),
        scope=scope,
        entries=tuple(entries),
        invalid_rows=tuple(invalid_rows),
        formula_warnings_count=formula_warnings,
        coverage_notes=tuple(coverage_notes),
        total_rows_seen=total_rows,
    )
