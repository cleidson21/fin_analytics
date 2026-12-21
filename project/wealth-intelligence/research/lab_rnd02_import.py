"""Isolated OFX/CSV preview experiment. Synthetic bytes only; no financial writes.

Run: python project/wealth-intelligence/research/lab_rnd02_import.py
The public functions deliberately require explicit source identity and CSV layout.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unittest
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

MAX_BYTES = 1_000_000
MAX_ROWS = 10_000


@dataclass(frozen=True)
class StagedRow:
    institution: str
    account: str
    fitid: str | None
    date: str
    amount: str
    currency: str
    document_sha256: str
    row_number: int

    @property
    def key(self) -> tuple[str, str, str] | None:
        return (self.institution, self.account, self.fitid) if self.fitid else None

    @property
    def comparable(self) -> tuple[str, str, str]:
        return (self.date, self.amount, self.currency)


def _bounded(raw: bytes) -> str:
    if len(raw) > MAX_BYTES:
        raise ValueError("FILE_TOO_LARGE")
    if not raw:
        raise ValueError("EMPTY_FILE")
    try:
        return raw.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError("ENCODING_UNSUPPORTED") from error


def _amount(value: str, decimal_separator: str = ".") -> str:
    value = value.strip()
    if decimal_separator not in (".", ","):
        raise ValueError("DECIMAL_LAYOUT_UNSUPPORTED")
    if decimal_separator == ",":
        if "." in value or value.count(",") > 1:
            raise ValueError("AMBIGUOUS_DECIMAL")
        value = value.replace(",", ".")
    elif "," in value:
        raise ValueError("AMBIGUOUS_DECIMAL")
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("INVALID_AMOUNT") from error
    if not number.is_finite():
        raise ValueError("INVALID_AMOUNT")
    return str(number)


def _civil(value: str, fmt: str) -> str:
    try:
        return datetime.strptime(value, fmt).date().isoformat()
    except ValueError as error:
        raise ValueError("INVALID_DATE") from error


def parse_ofx_xml(raw: bytes, *, institution: str, account: str, currency: str) -> list[StagedRow]:
    text = _bounded(raw)
    if not institution or not account or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("SOURCE_SCOPE_REQUIRED")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise ValueError("XML_DECLARATION_FORBIDDEN")
    if text.lstrip().upper().startswith("OFXHEADER:"):
        raise ValueError("OFX_SGML_REQUIRES_LAYOUT_ADAPTER")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise ValueError("INVALID_OFX_XML") from error
    if root.tag != "OFX":
        raise ValueError("INVALID_OFX_ROOT")
    # The caller's certified account remains authoritative. A conflicting
    # document account is a hard stop, never an automatic account creation.
    document_institution = root.findtext(".//FI/FID")
    if document_institution and document_institution != institution:
        raise ValueError("INSTITUTION_SCOPE_MISMATCH")
    document_account = root.findtext(".//BANKACCTFROM/ACCTID") or root.findtext(".//CCACCTFROM/ACCTID")
    if document_account != account:
        raise ValueError("ACCOUNT_SCOPE_MISMATCH")
    document_currency = root.findtext(".//CURDEF")
    if document_currency and document_currency != currency:
        raise ValueError("CURRENCY_SCOPE_MISMATCH")
    nodes = root.findall(".//BANKTRANLIST/STMTTRN")
    if len(nodes) > MAX_ROWS:
        raise ValueError("TOO_MANY_ROWS")
    digest = hashlib.sha256(raw).hexdigest()
    result = []
    for number, node in enumerate(nodes, 1):
        date_text = node.findtext("DTPOSTED") or ""
        if not re.fullmatch(r"[0-9]{8}", date_text):
            raise ValueError("INVALID_DATE")
        fitid = (node.findtext("FITID") or "").strip() or None
        result.append(StagedRow(institution, account, fitid,
                                _civil(date_text, "%Y%m%d"),
                                _amount(node.findtext("TRNAMT") or ""),
                                currency, digest, number))
    return result


def parse_csv(raw: bytes, *, institution: str, account: str, currency: str,
              delimiter: str, decimal_separator: str, date_format: str) -> list[StagedRow]:
    text = _bounded(raw)
    if not institution or not account or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("SOURCE_SCOPE_REQUIRED")
    if delimiter not in (",", ";", "\t") or delimiter == decimal_separator:
        raise ValueError("AMBIGUOUS_CSV_LAYOUT")
    if date_format not in ("%Y-%m-%d", "%d/%m/%Y"):
        raise ValueError("DATE_LAYOUT_UNSUPPORTED")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter, strict=True)
    if not reader.fieldnames or not {"date", "amount"}.issubset(reader.fieldnames):
        raise ValueError("CSV_FIELDS_MISSING")
    digest = hashlib.sha256(raw).hexdigest()
    result = []
    try:
        for number, row in enumerate(reader, 1):
            if number > MAX_ROWS:
                raise ValueError("TOO_MANY_ROWS")
            if None in row:
                raise ValueError("CSV_EXTRA_FIELDS")
            fitid = (row.get("fitid") or "").strip() or None
            result.append(StagedRow(institution, account, fitid,
                                    _civil(row["date"], date_format),
                                    _amount(row["amount"], decimal_separator),
                                    currency, digest, number))
    except csv.Error as error:
        raise ValueError("INVALID_CSV") from error
    return result


def preview(rows: list[StagedRow], existing: dict[tuple[str, str, str], StagedRow]) -> list[dict]:
    """No mutation. A changed FITID or conflicting rows require human review."""
    seen: dict[tuple[str, str, str], StagedRow] = {}
    effects = []
    for row in rows:
        if row.key is None:
            status = "REVIEW_IDENTITY"
        elif row.key in seen:
            status = "DUPLICATE_IN_FILE" if seen[row.key].comparable == row.comparable else "CONFLICT_IN_FILE"
        else:
            seen[row.key] = row
            prior = existing.get(row.key)
            status = "NEW" if prior is None else ("UNCHANGED" if prior.comparable == row.comparable else "CHANGED_REVIEW")
        effects.append({"row": row.row_number, "status": status,
                        "key": list(row.key) if row.key else None,
                        "source_sha256": row.document_sha256})
    return effects


class LabTests(unittest.TestCase):
    def test_ofx_and_preview(self) -> None:
        template = ('<?xml version="1.0"?><OFX><BANKACCTFROM><ACCTID>{account}</ACCTID>'
                    '</BANKACCTFROM><CURDEF>BRL</CURDEF><BANKTRANLIST><STMTTRN>'
                    '<FITID>F1</FITID><DTPOSTED>{date}</DTPOSTED><TRNAMT>{amount}</TRNAMT>'
                    '</STMTTRN></BANKTRANLIST></OFX>')
        first = parse_ofx_xml(template.format(account="A", date="20261201", amount="-10.25").encode(),
                              institution="BANK", account="A", currency="BRL")[0]
        same = parse_ofx_xml(template.format(account="A", date="20261201", amount="-10.25").encode(),
                             institution="BANK", account="A", currency="BRL")[0]
        changed = parse_ofx_xml(template.format(account="A", date="20261202", amount="-11.25").encode(),
                                institution="BANK", account="A", currency="BRL")[0]
        other = parse_ofx_xml(template.format(account="B", date="20261201", amount="-10.25").encode(),
                              institution="BANK", account="B", currency="BRL")[0]
        self.assertEqual([v["status"] for v in preview([same, other], {first.key: first})],
                         ["UNCHANGED", "NEW"])
        self.assertEqual(preview([changed], {first.key: first})[0]["status"], "CHANGED_REVIEW")
        self.assertEqual(preview([same, changed], {first.key: first})[1]["status"], "CONFLICT_IN_FILE")
        self.assertEqual(first.amount, "-10.25")
        self.assertNotEqual(first.key, other.key)

    def test_csv_ambiguity_and_overlap(self) -> None:
        raw = b"date;amount;fitid\n01/12/2026;-10,25;F1\n02/12/2026;3,50;\n"
        rows = parse_csv(raw, institution="BANK", account="A", currency="BRL", delimiter=";",
                         decimal_separator=",", date_format="%d/%m/%Y")
        self.assertEqual([v["status"] for v in preview(rows + rows[:1], {})],
                         ["NEW", "REVIEW_IDENTITY", "DUPLICATE_IN_FILE"])
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_CSV_LAYOUT"):
            parse_csv(raw, institution="BANK", account="A", currency="BRL", delimiter=",",
                      decimal_separator=",", date_format="%d/%m/%Y")

    def test_hostile_and_incompatible(self) -> None:
        args = dict(institution="BANK", account="A", currency="BRL")
        for raw, code in [(b'<!DOCTYPE OFX [<!ENTITY x "bad">]><OFX/>', "XML_DECLARATION_FORBIDDEN"),
                          (b"OFXHEADER:100\n<OFX><STMTTRN><FITID>F1", "OFX_SGML_REQUIRES_LAYOUT_ADAPTER"),
                          (b"x" * (MAX_BYTES + 1), "FILE_TOO_LARGE")]:
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                parse_ofx_xml(raw, **args)
        with self.assertRaisesRegex(ValueError, "ENCODING_UNSUPPORTED"):
            parse_ofx_xml(b"\xff\xfe", **args)
        with self.assertRaisesRegex(ValueError, "ACCOUNT_SCOPE_MISMATCH"):
            parse_ofx_xml(b"<OFX><BANKACCTFROM><ACCTID>B</ACCTID></BANKACCTFROM></OFX>", **args)
        with self.assertRaisesRegex(ValueError, "INSTITUTION_SCOPE_MISMATCH"):
            parse_ofx_xml(b"<OFX><FI><FID>OTHER</FID></FI></OFX>", **args)
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL"):
            _amount("1.234,56")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LabTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps({"tests": result.testsRun, "failures": len(result.failures),
                      "errors": len(result.errors), "financial_writes": 0}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
