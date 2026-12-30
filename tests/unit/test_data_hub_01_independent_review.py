"""Independent Data Hub 01 review: regression tests for all six reproduced defects.

All six defects reproduced during the Data Hub 01.1 adversarial review were
fixed in Data Hub 01.1.1 without weakening assertions. Everything here is
synthetic and uses the disposable SQLite fixture from the existing Data Hub
HTTP suite.
"""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from backend.domains.data_hub.adapters import parse_ofx_sgml, parse_ofx_xml
from backend.domains.data_hub.contracts import DataHubError
from backend.domains.data_hub.authorization import CanonicalAccountSummary, DataHubAuthorizationContext
from backend.domains.data_hub.preview_engine import ExistingBaselineRecord, build_universal_preview
from backend.domains.pierre.models import Transaction as LedgerTransaction
from test_data_hub_01_universal_import import _build_synthetic_fastapi


def test_http_rejects_mixed_account_ofx_xml_before_preview():
    client, _db = _build_synthetic_fastapi()
    xml = ("<OFX><FI><FID>0341</FID></FI><BANKMSGSRSV1>"
           "<STMTTRNRS><STMTRS><CURDEF>BRL</CURDEF><BANKACCTFROM><ACCTID>OWN</ACCTID></BANKACCTFROM>"
           "<BANKTRANLIST><STMTTRN><DTPOSTED>20261201</DTPOSTED><TRNAMT>-10.00</TRNAMT>"
           "<FITID>OWN-1</FITID></STMTTRN></BANKTRANLIST></STMTRS></STMTTRNRS>"
           "<STMTTRNRS><STMTRS><CURDEF>BRL</CURDEF><BANKACCTFROM><ACCTID>OTHER</ACCTID></BANKACCTFROM>"
           "<BANKTRANLIST><STMTTRN><DTPOSTED>20261202</DTPOSTED><TRNAMT>-20.00</TRNAMT>"
           "<FITID>OTHER-1</FITID></STMTTRN></BANKTRANLIST></STMTRS></STMTTRNRS>"
           "</BANKMSGSRSV1></OFX>").encode()
    response = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("synthetic.ofx", xml, "application/xml")},
        data={"file_format": "OFX_XML", "institution_code": "0341", "external_account_id": "OWN",
              "declared_currency": "BRL", "ownership_declaration_acknowledged": "true",
              "canonical_account_id": "pierre:synthetic-account"},
    )
    assert response.status_code == 422


def test_sgml_rejects_mixed_account_file():
    header = b"OFXHEADER:100\r\nDATA:OFXSGML\r\nVERSION:102\r\nENCODING:USASCII\r\nCHARSET:1252\r\n\r\n"
    body = (b"<OFX><FI><FID>0341</FI><BANKACCTFROM><ACCTID>OWN</BANKACCTFROM>"
            b"<BANKTRANLIST><STMTTRN><DTPOSTED>20261201<TRNAMT>-10.00<FITID>OWN-1</STMTTRN></BANKTRANLIST>"
            b"<BANKACCTFROM><ACCTID>OTHER</BANKACCTFROM>"
            b"<BANKTRANLIST><STMTTRN><DTPOSTED>20261202<TRNAMT>-20.00<FITID>OTHER-1</STMTTRN></BANKTRANLIST></OFX>")
    with pytest.raises(DataHubError):
        parse_ofx_sgml(header + body, institution_code="0341", external_account_id="OWN", declared_currency="BRL")


def test_http_rejects_ambiguous_duplicate_csv_headers():
    client, _db = _build_synthetic_fastapi()
    csv_bytes = ("data;valor;valor;descricao;fitid;tipo;moeda\n"
                 "01/12/2026;10,00;999,00;Sintetico;F1;DEBIT;BRL\n").encode()
    response = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("synthetic.csv", csv_bytes, "text/csv")},
        data={"file_format": "CSV_VERSIONED", "institution_code": "0341",
              "external_account_id": "OWN", "declared_currency": "BRL",
              "ownership_declaration_acknowledged": "true", "canonical_account_id": "pierre:synthetic-account"},
    )
    assert response.status_code == 422


def _preview_with_prior(amount: str, *, provider: str = "OFX", institution: str | None = "0341") -> dict:
    xml = (b"<OFX><FI><FID>0341</FID></FI><BANKACCTFROM><ACCTID>OWN</ACCTID></BANKACCTFROM>"
           b"<CURDEF>BRL</CURDEF><BANKTRANLIST><STMTTRN><DTPOSTED>20261201</DTPOSTED>"
           b"<TRNAMT>-15.00</TRNAMT><FITID>F-1</FITID></STMTTRN></BANKTRANLIST></OFX>")
    parsed = parse_ofx_xml(xml, institution_code="0341", external_account_id="OWN", declared_currency="BRL")
    auth = DataHubAuthorizationContext(
        owner_id=uuid4(),
        linked_account=CanonicalAccountSummary("acct", "Synthetic", "MANUAL", "CHECKING", "BRL", True),
    )
    prior = ExistingBaselineRecord("rec", "acct", provider, "F-1", institution,
                                   "OWN" if institution else None, date(2026, 12, 1),
                                   Decimal(amount), "BRL", "Synthetic")
    return build_universal_preview(parsed, auth_ctx=auth, baseline_records=[prior])


def test_preview_digest_changes_when_compared_baseline_changes():
    assert _preview_with_prior("-10.00")["preview_digest"] != _preview_with_prior("-11.00")["preview_digest"]


def test_cross_source_external_id_is_not_exact_duplicate():
    preview = _preview_with_prior("-15.00", provider="PIERRE", institution=None)
    assert preview["items"][0]["effect"] != "EXACT_DUPLICATE"


def test_long_fitids_do_not_collapse():
    prefix = "A" * 128
    xml = ("<OFX><FI><FID>0341</FID></FI><BANKACCTFROM><ACCTID>OWN</ACCTID></BANKACCTFROM>"
           "<CURDEF>BRL</CURDEF><BANKTRANLIST>"
           + "".join(f"<STMTTRN><DTPOSTED>20261201</DTPOSTED><TRNAMT>-1.00</TRNAMT>"
                     f"<FITID>{prefix}{suffix}</FITID></STMTTRN>" for suffix in ("X", "Y"))
           + "</BANKTRANLIST></OFX>").encode()
    parsed = parse_ofx_xml(xml, institution_code="0341", external_account_id="OWN", declared_currency="BRL")
    assert parsed.entries[0].fitid != parsed.entries[1].fitid


@pytest.mark.parametrize(
    ("file_format", "document"),
    [
        (
            "OFX_XML",
            b"<OFX><FI><FID>0341</FID></FI><BANKACCTFROM><ACCTID>OWN</ACCTID></BANKACCTFROM>"
            b"<CURDEF>BRL</CURDEF><STMTTRN><DTPOSTED>20261201</DTPOSTED>"
            b"<TRNAMT>-10.00</TRNAMT><FITID>F1</FITID></STMTTRN></OFX>",
        ),
        (
            "OFX_SGML",
            b"OFXHEADER:100\r\nDATA:OFXSGML\r\nVERSION:102\r\nENCODING:USASCII\r\nCHARSET:1252\r\n\r\n"
            b"<OFX><FI><FID>0341</FI><BANKACCTFROM><ACCTID>OWN</BANKACCTFROM>"
            b"<CURDEF>BRL<STMTTRN><DTPOSTED>20261201<TRNAMT>-10.00<FITID>F1"
            b"</STMTTRN></OFX>",
        ),
    ],
)
def test_http_rejects_transaction_without_statement_transaction_list(file_format, document):
    client, db = _build_synthetic_fastapi()
    ledger_rows = db.query(LedgerTransaction).count()
    response = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("synthetic.ofx", document, "application/octet-stream")},
        data={
            "file_format": file_format,
            "institution_code": "0341",
            "external_account_id": "OWN",
            "declared_currency": "BRL",
            "ownership_declaration_acknowledged": "true",
            "canonical_account_id": "pierre:synthetic-account",
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == (
        "DATA_HUB_INVALID_OFX_XML" if file_format == "OFX_XML" else "DATA_HUB_INVALID_OFX_SGML"
    )
    assert db.query(LedgerTransaction).count() == ledger_rows


def test_http_rejects_transaction_list_detached_from_account_statement():
    client, db = _build_synthetic_fastapi()
    ledger_rows = db.query(LedgerTransaction).count()
    document = (
        b"<OFX><FI><FID>0341</FID></FI><STMTRS><CURDEF>BRL</CURDEF>"
        b"<BANKACCTFROM><ACCTID>OWN</ACCTID></BANKACCTFROM></STMTRS>"
        b"<BANKTRANLIST><STMTTRN><DTPOSTED>20261201</DTPOSTED>"
        b"<TRNAMT>-10.00</TRNAMT><FITID>F1</FITID></STMTTRN></BANKTRANLIST></OFX>"
    )
    response = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("synthetic.ofx", document, "application/xml")},
        data={
            "file_format": "OFX_XML",
            "institution_code": "0341",
            "external_account_id": "OWN",
            "declared_currency": "BRL",
            "ownership_declaration_acknowledged": "true",
            "canonical_account_id": "pierre:synthetic-account",
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "DATA_HUB_MULTI_ACCOUNT_OFX_UNSUPPORTED"
    assert db.query(LedgerTransaction).count() == ledger_rows
