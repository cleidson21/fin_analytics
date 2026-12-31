"""Data Hub 01 comprehensive unit, security (P3), governance (P2), and FastAPI tests."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import data_hub
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.database.base import Base
from backend.domain.enums.user_role import UserRole
from backend.domains.data_hub.adapters import (
    MAX_FILE_BYTES,
    MAX_IDENTIFIER_LEN,
    MAX_ROWS,
    MAX_XML_DEPTH,
    escape_csv_export_cell,
    inspect_csv_structure,
    parse_csv_versioned,
    parse_ofx_sgml,
    parse_ofx_xml,
)
from backend.domains.data_hub.upload_guard import (
    DataHubMultipartLimitMiddleware,
    MAX_DATA_HUB_MULTIPART_BODY_BYTES,
)
from backend.domains.data_hub.authorization import (
    CanonicalAccountSummary,
    DataHubAuthorizationContext,
)
from backend.domains.data_hub.contracts import (
    CsvColumnMapping,
    DataHubError,
    DataHubErrorCode,
    PreviewEffectKind,
)
from backend.domains.data_hub.preview_engine import (
    ExistingBaselineRecord,
    build_universal_preview,
)
from backend.domains.pierre.models import Transaction as LedgerTransaction


def _make_user(user_id: uuid.UUID | None = None, email: str = "titular@example.test") -> UserResponseDTO:
    return UserResponseDTO(
        id=user_id or uuid.uuid4(),
        name="Titular Data Hub 01",
        email=email,
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        last_login_at=None,
    )


def _sample_ofx_xml(
    *,
    fid: str = "0341",
    acct: str = "12345-6",
    currency: str = "BRL",
    txns: str = "",
    dtstart: str = "20261201",
    dtend: str = "20261220",
) -> bytes:
    body = f"""<?xml version="1.0" encoding="UTF-8"?>
<?OFX OFXHEADER="200" VERSION="220" SECURITY="NONE" OLDFILEUID="NONE" NEWFILEUID="NONE"?>
<OFX>
  <SIGNONMSGSRSV1><SONRS><FI><ORG>BANCO_SYN</ORG><FID>{fid}</FID></FI></SONRS></SIGNONMSGSRSV1>
  <BANKMSGSRSV1>
    <STMTTRNRS>
      <STMTRS>
        <CURDEF>{currency}</CURDEF>
        <BANKACCTFROM><BANKID>{fid}</BANKID><ACCTID>{acct}</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>
        <BANKTRANLIST>
          <DTSTART>{dtstart}</DTSTART>
          <DTEND>{dtend}</DTEND>
          {txns}
        </BANKTRANLIST>
      </STMTRS>
    </STMTTRNRS>
  </BANKMSGSRSV1>
</OFX>"""
    return body.encode("utf-8")


def _sample_ofx_sgml(encoding: str = "cp1252") -> bytes:
    charset = "UTF-8" if encoding == "utf-8" else "1252"
    enc_hdr = "UTF-8" if encoding == "utf-8" else "USASCII"
    header = (
        f"OFXHEADER:100\r\nDATA:OFXSGML\r\nVERSION:102\r\nSECURITY:NONE\r\n"
        f"ENCODING:{enc_hdr}\r\nCHARSET:{charset}\r\nCOMPRESSION:NONE\r\n"
        f"OLDFILEUID:NONE\r\nNEWFILEUID:NONE\r\n\r\n"
    ).encode("ascii")
    body = (
        "<OFX>\n"
        "<SIGNONMSGSRSV1><SONRS><FI><ORG>BANCO_SGML<FID>0001</FI></SONRS></SIGNONMSGSRSV1>\n"
        "<CREDITCARDMSGSRSV1><CCSTMTTRNRS><CCSTMTRS>\n"
        "<CURDEF>BRL\n"
        "<CCACCTFROM><ACCTID>CARD-9001</CCACCTFROM>\n"
        "<BANKTRANLIST>\n"
        "<DTSTART>20261201000000[-3:BRT]\n"
        "<DTEND>20261215000000[-3:BRT]\n"
        "<STMTTRN>\n"
        "<TRNTYPE>DEBIT\n"
        "<DTPOSTED>20261205120000[-3:BRT]\n"
        "<TRNAMT>-142.90\n"
        "<FITID>SGML-001\n"
        "<MEMO>Café São Paulo 2/10\n"
        "</STMTTRN>\n"
        "<STMTTRN>\n"
        "<TRNTYPE>CREDIT\n"
        "<DTPOSTED>20261210\n"
        "<TRNAMT>500.00\n"
        "<FITID>SGML-002\n"
        "<NAME>Pagamento Fatura\n"
        "</STMTTRN>\n"
        "</BANKTRANLIST>\n"
        "</CCSTMTRS></CCSTMTTRNRS></CREDITCARDMSGSRSV1>\n"
        "</OFX>\n"
    ).encode(encoding)
    return header + body


# ---------------------------------------------------------------------------
# P1 — Adapters: OFX XML, OFX SGML, Versioned CSV
# ---------------------------------------------------------------------------


def test_p1_ofx_xml_preserves_decimal_currency_provenance_and_negative_values():
    raw = _sample_ofx_xml(
        txns=(
            "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261203</DTPOSTED>"
            "<TRNAMT>-189.45</TRNAMT><FITID>TX-101</FITID><NAME>Mercado Central</NAME></STMTTRN>"
            "<STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20261205</DTPOSTED>"
            "<TRNAMT>3500.00</TRNAMT><FITID>TX-102</FITID><MEMO>Salário</MEMO></STMTTRN>"
        )
    )
    parsed = parse_ofx_xml(
        raw, institution_code="0341", external_account_id="12345-6", declared_currency="BRL"
    )
    assert parsed.parser_id == "data_hub.ofx_xml"
    assert len(parsed.entries) == 2
    assert parsed.entries[0].amount == Decimal("-189.45")
    assert parsed.entries[0].competence_month == "2026-12"
    assert parsed.entries[0].fitid == "TX-101"
    assert parsed.entries[0].ofx_identity_key == ("0341", "12345-6", "TX-101")
    assert parsed.entries[1].amount == Decimal("3500.00")
    assert parsed.scope.ownership_proven is False
    assert len(parsed.document_sha256) == 64


def test_p1_ofx_sgml_legacy_parses_cp1252_and_preserves_credit_card_entries():
    raw = _sample_ofx_sgml("cp1252")
    parsed = parse_ofx_sgml(
        raw, institution_code="0001", external_account_id="CARD-9001", declared_currency="BRL"
    )
    assert parsed.parser_id == "data_hub.ofx_sgml"
    assert parsed.scope.encoding_used == "cp1252"
    assert parsed.scope.document_account_type == "CREDITCARD"
    assert len(parsed.entries) == 2
    assert parsed.entries[0].description == "Café São Paulo 2/10"
    assert parsed.entries[0].amount == Decimal("-142.90")
    assert parsed.entries[0].fitid == "SGML-001"
    assert parsed.entries[1].amount == Decimal("500.00")


def test_p1_csv_versioned_inspect_and_parse_with_explicit_mapping_and_formula_flagging():
    csv_raw = (
        "Data;Valor;Descricao;Identificador;Tipo;Moeda\n"
        "02/12/2026;-1.250,40;=CMD|'/C calc'!A0;CSV-1;DEBIT;BRL\n"
        "03/12/2026;450,00;Reembolso Viagem;;CREDIT;BRL\n"
        "31/02/2026;-10,00;Data invalida;CSV-3;DEBIT;BRL\n"
    ).encode("utf-8")

    inspected = inspect_csv_structure(csv_raw, delimiter=";", encoding="utf-8")
    assert inspected["columns"] == ["Data", "Valor", "Descricao", "Identificador", "Tipo", "Moeda"]
    assert inspected["data_row_count"] == 3
    assert inspected["formula_cells_flagged"] == 1

    parsed = parse_csv_versioned(
        csv_raw,
        institution_code="BANCO_BR",
        external_account_id="CC-42",
        declared_currency="BRL",
        layout_id="br.bank.semicolon_br.v1",
        mapping=CsvColumnMapping(
            date_column="Data",
            amount_column="Valor",
            description_column="Descricao",
            fitid_column="Identificador",
            type_column="Tipo",
            currency_column="Moeda",
        ),
    )
    assert len(parsed.entries) == 2
    assert len(parsed.invalid_rows) == 1
    assert parsed.invalid_rows[0].error_code == "INVALID_DATE"
    assert parsed.entries[0].amount == Decimal("-1250.40")
    assert parsed.entries[0].formula_injection_flagged is True
    assert parsed.entries[0].description.startswith("'=CMD")
    assert parsed.formula_warnings_count == 1
    assert parsed.entries[1].fitid is None


def test_explicit_month_first_csv_date_requires_full_file_validation():
    raw = b"data;valor;descricao\n12/31/2026;-10,50;Valid\n31/12/2026;-1,00;Invalid\n"
    parsed = parse_csv_versioned(
        raw,
        institution_code="SYN",
        external_account_id="A1",
        declared_currency="BRL",
        layout_id="finanalytics.csv.generic.v1",
        date_format="%m/%d/%Y",
        mapping=CsvColumnMapping("data", "valor", "descricao"),
    )
    assert len(parsed.entries) == 1
    assert parsed.entries[0].effective_date == date(2026, 12, 31)
    assert len(parsed.invalid_rows) == 1
    assert parsed.invalid_rows[0].error_code == "INVALID_DATE"


# ---------------------------------------------------------------------------
# P2 — All 10 Governed Preview Classifications + Zero Auto-Deduplication
# ---------------------------------------------------------------------------


def test_p2_preview_distinguishes_all_ten_classifications_without_auto_dedup():
    owner_id = uuid.uuid4()
    linked = CanonicalAccountSummary(
        account_id="acct-canonical-1",
        name="Conta Corrente Principal",
        provider="MANUAL",
        account_type="CHECKING",
        currency_code="BRL",
        is_active=True,
    )
    auth_linked = DataHubAuthorizationContext(
        owner_id=owner_id,
        ownership_declaration_acknowledged=True,
        linked_account=linked,
        link_state="USER_DECLARED_LINK_UNVERIFIED",
    )

    baseline = [
        ExistingBaselineRecord(
            record_id="tx-existing-exact",
            canonical_account_id="acct-canonical-1",
            provider="OFX",
            external_id="F-EXACT",
            institution_code="0341",
            external_account_id="12345-6",
            effective_date=date(2026, 12, 1),
            amount=Decimal("-50.00"),
            currency="BRL",
            description="Padaria",
        ),
        ExistingBaselineRecord(
            record_id="tx-existing-amt",
            canonical_account_id="acct-canonical-1",
            provider="OFX",
            external_id="F-AMT",
            institution_code="0341",
            external_account_id="12345-6",
            effective_date=date(2026, 12, 2),
            amount=Decimal("-80.00"),
            currency="BRL",
            description="Farmácia",
        ),
        ExistingBaselineRecord(
            record_id="tx-existing-date",
            canonical_account_id="acct-canonical-1",
            provider="OFX",
            external_id="F-DATE",
            institution_code="0341",
            external_account_id="12345-6",
            effective_date=date(2026, 12, 3),
            amount=Decimal("-90.00"),
            currency="BRL",
            description="Restaurante",
        ),
        ExistingBaselineRecord(
            record_id="tx-existing-prob",
            canonical_account_id="acct-canonical-1",
            provider="PIERRE",
            external_id="PIERRE-999",
            institution_code=None,
            external_account_id=None,
            effective_date=date(2026, 12, 4),
            amount=Decimal("-35.00"),
            currency="BRL",
            description="Transporte App",
        ),
        ExistingBaselineRecord(
            record_id="tx-other-account-collision",
            canonical_account_id="acct-canonical-OTHER",
            provider="OFX",
            external_id="F-COLLISION",
            institution_code="0341",
            external_account_id="12345-6",
            effective_date=date(2026, 12, 5),
            amount=Decimal("-120.00"),
            currency="BRL",
            description="Outro Cartão",
        ),
    ]

    txns_xml = (
        # 1. NEW_ENTRY
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261206</DTPOSTED><TRNAMT>-42.10</TRNAMT><FITID>F-NEW</FITID><NAME>Livraria 1/3</NAME></STMTTRN>"
        # 2. EXACT_DUPLICATE
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261201</DTPOSTED><TRNAMT>-50.00</TRNAMT><FITID>F-EXACT</FITID><NAME>Padaria</NAME></STMTTRN>"
        # 3. AMOUNT_DIVERGENCE
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261202</DTPOSTED><TRNAMT>-85.00</TRNAMT><FITID>F-AMT</FITID><NAME>Farmácia</NAME></STMTTRN>"
        # 4. DATE_DIVERGENCE
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261209</DTPOSTED><TRNAMT>-90.00</TRNAMT><FITID>F-DATE</FITID><NAME>Restaurante</NAME></STMTTRN>"
        # 5. PROBABLE_DUPLICATE (no FITID, matches date+amount+description -> NOT auto-deduplicated!)
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261204</DTPOSTED><TRNAMT>-35.00</TRNAMT><NAME>Transporte App</NAME></STMTTRN>"
        # 6. IDENTITY_DIVERGENCE (cross-account FITID collision)
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261205</DTPOSTED><TRNAMT>-120.00</TRNAMT><FITID>F-COLLISION</FITID><NAME>Outro Cartão</NAME></STMTTRN>"
        # 7. INCOMPATIBLE_CURRENCY
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261207</DTPOSTED><TRNAMT>-15.00</TRNAMT><FITID>F-USD</FITID><NAME>Cloud</NAME><CURRENCY><CURSYM>USD</CURSYM></CURRENCY></STMTTRN>"
        # 8. INVALID_ROW
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260230</DTPOSTED><TRNAMT>-10.00</TRNAMT><FITID>F-BAD</FITID><NAME>Bad Date</NAME></STMTTRN>"
    )
    parsed = parse_ofx_xml(
        _sample_ofx_xml(txns=txns_xml),
        institution_code="0341",
        external_account_id="12345-6",
        declared_currency="BRL",
    )
    preview = build_universal_preview(parsed, auth_ctx=auth_linked, baseline_records=baseline)

    summary = preview["summary"]
    assert summary[PreviewEffectKind.NEW_ENTRY.value] == 1
    assert summary[PreviewEffectKind.EXACT_DUPLICATE.value] == 1
    assert summary[PreviewEffectKind.AMOUNT_DIVERGENCE.value] == 1
    assert summary[PreviewEffectKind.DATE_DIVERGENCE.value] == 1
    assert summary[PreviewEffectKind.PROBABLE_DUPLICATE.value] == 1
    assert summary[PreviewEffectKind.IDENTITY_DIVERGENCE.value] == 1
    assert summary[PreviewEffectKind.INCOMPATIBLE_CURRENCY.value] == 1
    assert summary[PreviewEffectKind.INVALID_ROW.value] == 1
    assert summary[PreviewEffectKind.INCOMPLETE_COVERAGE.value] >= 1
    assert preview["coverage"]["auto_deduplication_applied"] is False
    assert preview["coverage"]["installment_grouping_inferred"] is False
    assert preview["coverage"]["generative_ai_used"] is False
    assert preview["confirmation_contract"]["enabled"] is False
    assert preview["confirmation_contract"]["financial_writes_performed"] == 0

    # Also test UNLINKED_ACCOUNT explicitly
    auth_unlinked = DataHubAuthorizationContext(
        owner_id=owner_id,
        ownership_declaration_acknowledged=True,
        linked_account=None,
        link_state="UNLINKED",
    )
    unlinked_preview = build_universal_preview(parsed, auth_ctx=auth_unlinked, baseline_records=baseline)
    assert unlinked_preview["summary"][PreviewEffectKind.UNLINKED_ACCOUNT.value] >= 1
    assert "UNLINKED_CANONICAL_ACCOUNT" in unlinked_preview["coverage"]["gaps"]


# ---------------------------------------------------------------------------
# P3 — Hostile Files & Security Boundary Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload,expected_code",
    [
        (b'<?xml version="1.0"?><!DOCTYPE OFX [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><OFX>&xxe;</OFX>', DataHubErrorCode.XML_UNSAFE_DECLARATION),
        (b'<?xml version="1.0"?><?xml-stylesheet type="text/xsl" href="http://evil"?><OFX/>', DataHubErrorCode.XML_UNSAFE_DECLARATION),
        (b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>", DataHubErrorCode.UNEXPECTED_CONTENT),
        (b"PK\x03\x04fakezip", DataHubErrorCode.UNEXPECTED_CONTENT),
        (b"<OFX>\x00</OFX>", DataHubErrorCode.UNEXPECTED_CONTENT),
        (b"", DataHubErrorCode.FILE_EMPTY),
        (b"a" * (MAX_FILE_BYTES + 1), DataHubErrorCode.FILE_TOO_LARGE),
        (b"\xff\xfe<OFX></OFX>", DataHubErrorCode.ENCODING_UNSUPPORTED),
        (b"<OFX><BANKTRANLIST><STMTTRN><FITID>1", DataHubErrorCode.TRUNCATED_FILE),
        (b"<OFX>" + (b"<A>" * (MAX_XML_DEPTH + 5)) + (b"</A>" * (MAX_XML_DEPTH + 5)) + b"</OFX>", DataHubErrorCode.XML_DEPTH_EXCEEDED),
    ],
    ids=[
        "xxe-entity",
        "xml-stylesheet",
        "pdf-magic",
        "zip-magic",
        "null-bytes",
        "empty",
        "too-large-2mib",
        "bad-utf8",
        "truncated-xml",
        "xml-depth-bomb",
    ],
)
def test_p3_ofx_xml_security_rejects_hostile_payloads(payload: bytes, expected_code: DataHubErrorCode):
    with pytest.raises(DataHubError) as exc:
        parse_ofx_xml(
            payload, institution_code="0341", external_account_id="12345-6", declared_currency="BRL"
        )
    assert exc.value.code is expected_code


def test_p3_ofx_sgml_rejects_truncated_and_unsafe_entity():
    truncated = _sample_ofx_sgml("utf-8").replace(b"</STMTTRN>", b"", 1)
    with pytest.raises(DataHubError) as exc:
        parse_ofx_sgml(
            truncated, institution_code="0001", external_account_id="CARD-9001", declared_currency="BRL"
        )
    assert exc.value.code is DataHubErrorCode.TRUNCATED_FILE

    unsafe_sgml = _sample_ofx_sgml("utf-8").replace(b"<OFX>", b"<OFX><!ENTITY x 'boom'>", 1)
    with pytest.raises(DataHubError) as exc2:
        parse_ofx_sgml(
            unsafe_sgml, institution_code="0001", external_account_id="CARD-9001", declared_currency="BRL"
        )
    assert exc2.value.code is DataHubErrorCode.XML_UNSAFE_DECLARATION


def test_p3_csv_security_ambiguity_row_limit_and_no_financial_leak_in_errors():
    # Ambiguous decimal without thousands_separator -> per-row INVALID_ROW with sanitized error_code
    ambig_csv = b"data;valor;descricao\n01/12/2026;1.234,56;SEGREDO_FINANCEIRO_999\n"
    parsed = parse_csv_versioned(
        ambig_csv,
        institution_code="B1",
        external_account_id="A1",
        declared_currency="BRL",
        layout_id="finanalytics.csv.generic.v1",
        mapping=CsvColumnMapping("data", "valor", "descricao"),
    )
    assert len(parsed.entries) == 0
    assert len(parsed.invalid_rows) == 1
    assert parsed.invalid_rows[0].error_code == "AMBIGUOUS_DECIMAL"
    assert "SEGREDO_FINANCEIRO_999" not in repr(parsed.invalid_rows)

    # Ambiguous CSV layout (delimiter == decimal_separator)
    with pytest.raises(DataHubError) as exc_amb:
        parse_csv_versioned(
            b"data,valor,descricao\n2026-12-01,10,50,Desc\n",
            institution_code="B1",
            external_account_id="A1",
            declared_currency="BRL",
            layout_id="finanalytics.csv.generic.v1",
            delimiter=",",
            decimal_separator=",",
        )
    assert exc_amb.value.code is DataHubErrorCode.AMBIGUOUS_CSV_LAYOUT

    # Excess rows (> MAX_ROWS)
    many_rows = "data;valor;descricao\n" + ("01/12/2026;-1,00;x\n" * (MAX_ROWS + 2))
    with pytest.raises(DataHubError) as exc_rows:
        parse_csv_versioned(
            many_rows.encode("utf-8"),
            institution_code="B1",
            external_account_id="A1",
            declared_currency="BRL",
            layout_id="finanalytics.csv.generic.v1",
            mapping=CsvColumnMapping("data", "valor", "descricao"),
        )
    assert exc_rows.value.code is DataHubErrorCode.TOO_MANY_ROWS


# ---------------------------------------------------------------------------
# P2 / P5 / P6 — FastAPI + Disposable SQLite Integration (Zero Financial Writes)
# ---------------------------------------------------------------------------


def _build_synthetic_fastapi():
    """Real Data Hub router over a SQLite image created by the OFFICIAL Alembic chain."""
    from tests.support.data_hub_chain import build_env_anywhere

    env = build_env_anywhere(confirmation_enabled=False)
    return env["client"], env["Session"]()

def test_p6_fastapi_data_hub_capabilities_preview_owner_isolation_and_blocked_confirm():
    client, db = _build_synthetic_fastapi()
    ledger_rows = db.execute(select(func.count()).select_from(LedgerTransaction)).scalar_one()

    # 1. Capabilities expose formats, CSV layouts, limits, and strictly owner accounts
    cap = client.get("/api/v1/governance/data-hub/capabilities")
    assert cap.status_code == 200
    body = cap.json()
    assert body["authorization_boundary"]["reuses_pierre_certificate"] is False
    assert body["authorization_boundary"]["reuses_wealth_d3_certificate"] is False
    assert body["authorization_boundary"]["confirmation_enabled"] is False
    assert [a["account_id"] for a in body["canonical_accounts"]] == ["pierre:synthetic-account", "pierre:synthetic-card"]

    # 2. Preview requires explicit ownership_declaration_acknowledged=true
    ofx_bytes = _sample_ofx_xml(
        txns="<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261210</DTPOSTED><TRNAMT>-75.00</TRNAMT><FITID>DH-1</FITID><NAME>Assinatura</NAME></STMTTRN>"
    )
    r_no_ack = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("extrato.ofx", ofx_bytes, "application/xml")},
        data={
            "file_format": "OFX_XML",
            "institution_code": "0341",
            "external_account_id": "12345-6",
            "declared_currency": "BRL",
            "ownership_declaration_acknowledged": "false",
        },
    )
    assert r_no_ack.status_code == 422
    assert r_no_ack.json()["detail"]["code"] == "DATA_HUB_OWNERSHIP_DECLARATION_REQUIRED"

    # 3. A canonical account that does not exist in the composite Pierre ledger is rejected (404)
    r_foreign = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("extrato.ofx", ofx_bytes, "application/xml")},
        data={
            "file_format": "OFX_XML",
            "institution_code": "0341",
            "external_account_id": "12345-6",
            "declared_currency": "BRL",
            "ownership_declaration_acknowledged": "true",
            "canonical_account_id": "pierre:no-such-account",
        },
    )
    assert r_foreign.status_code == 404
    assert r_foreign.json()["detail"]["code"] == "DATA_HUB_ACCOUNT_NOT_FOUND"

    # 4. Authorized preview succeeds, returns deterministic digest, and writes ZERO transactions
    r_ok = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("extrato.ofx", ofx_bytes, "application/xml")},
        data={
            "file_format": "OFX_XML",
            "institution_code": "0341",
            "external_account_id": "12345-6",
            "declared_currency": "BRL",
            "ownership_declaration_acknowledged": "true",
            "canonical_account_id": "pierre:synthetic-account",
        },
    )
    assert r_ok.status_code == 200
    pv = r_ok.json()
    assert pv["summary"]["NEW_ENTRY"] == 1
    assert pv["confirmation_contract"]["enabled"] is False
    assert pv["authorization"]["document_proves_ownership"] is False
    assert len(pv["preview_digest"]) == 64
    assert db.execute(select(func.count()).select_from(LedgerTransaction)).scalar_one() == ledger_rows

    # 5. Confirm endpoint ALWAYS fails closed in Data Hub 01
    r_confirm = client.post("/api/v1/governance/data-hub/confirm")
    assert r_confirm.status_code == 403
    assert r_confirm.json()["detail"]["code"] == "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED"
    assert db.execute(select(func.count()).select_from(LedgerTransaction)).scalar_one() == ledger_rows


# ---------------------------------------------------------------------------
# Data Hub 01.1.1 — Adversarial Findings Remediation & Edge-Case Fixtures
# ---------------------------------------------------------------------------


def test_dh01_1_1_p0_csv_rejects_case_bom_whitespace_and_accent_ambiguous_headers():
    ambiguous_samples = [
        b"data;valor;valor;descricao\n01/12/2026;-10,00;-20,00;x\n",
        b"Data;data;valor;descricao\n01/12/2026;02/12/2026;-10,00;x\n",
        "\ufeffdata; data ;valor;descricao\n01/12/2026;02/12/2026;-10,00;x\n".encode("utf-8"),
        "data;valor;Descri\u00e7\u00e3o;Descricao\n01/12/2026;-10,00;A;B\n".encode("utf-8"),
    ]
    for payload in ambiguous_samples:
        with pytest.raises(DataHubError) as exc_insp:
            inspect_csv_structure(payload, delimiter=";", encoding="utf-8")
        assert exc_insp.value.code is DataHubErrorCode.DUPLICATE_CSV_HEADERS

        with pytest.raises(DataHubError) as exc_parse:
            parse_csv_versioned(
                payload,
                institution_code="0341",
                external_account_id="A1",
                declared_currency="BRL",
                layout_id="finanalytics.csv.generic.v1",
                mapping=CsvColumnMapping("data", "valor", "descricao"),
            )
        assert exc_parse.value.code is DataHubErrorCode.DUPLICATE_CSV_HEADERS


def test_dh01_1_1_p0_preview_digest_invalidates_on_any_relevant_baseline_change():
    owner_id = uuid.uuid4()
    linked = CanonicalAccountSummary("acct-1", "Principal", "MANUAL", "CHECKING", "BRL", True)
    auth = DataHubAuthorizationContext(
        owner_id=owner_id,
        ownership_declaration_acknowledged=True,
        linked_account=linked,
        link_state="USER_DECLARED_LINK_UNVERIFIED",
    )
    parsed = parse_ofx_xml(
        _sample_ofx_xml(
            txns="<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261201</DTPOSTED><TRNAMT>-15.00</TRNAMT><FITID>F-1</FITID><NAME>Cafe</NAME></STMTTRN>"
        ),
        institution_code="0341",
        external_account_id="12345-6",
        declared_currency="BRL",
    )

    base_rec = ExistingBaselineRecord(
        "rec-1", "acct-1", "OFX", "F-1", "0341", "12345-6",
        date(2026, 12, 1), Decimal("-10.00"), "BRL", "Cafe", record_version="v1",
    )
    changed_amount = ExistingBaselineRecord(
        "rec-1", "acct-1", "OFX", "F-1", "0341", "12345-6",
        date(2026, 12, 1), Decimal("-11.00"), "BRL", "Cafe", record_version="v1",
    )
    changed_version = ExistingBaselineRecord(
        "rec-1", "acct-1", "OFX", "F-1", "0341", "12345-6",
        date(2026, 12, 1), Decimal("-10.00"), "BRL", "Cafe", record_version="v2",
    )
    extra_rec = ExistingBaselineRecord(
        "rec-2", "acct-1", "OFX", "F-2", "0341", "12345-6",
        date(2026, 12, 2), Decimal("-5.00"), "BRL", "Extra", record_version="v1",
    )

    d_base = build_universal_preview(parsed, auth_ctx=auth, baseline_records=[base_rec])["preview_digest"]
    d_amt = build_universal_preview(parsed, auth_ctx=auth, baseline_records=[changed_amount])["preview_digest"]
    d_ver = build_universal_preview(parsed, auth_ctx=auth, baseline_records=[changed_version])["preview_digest"]
    d_extra = build_universal_preview(parsed, auth_ctx=auth, baseline_records=[base_rec, extra_rec])["preview_digest"]

    assert len({d_base, d_amt, d_ver, d_extra}) == 4


def test_dh01_1_1_p1_namespaces_distinct_account_fitids_and_overlong_fitid_rejection():
    owner_id = uuid.uuid4()
    linked = CanonicalAccountSummary("acct-1", "Principal", "MANUAL", "CHECKING", "BRL", True)
    auth = DataHubAuthorizationContext(
        owner_id=owner_id,
        ownership_declaration_acknowledged=True,
        linked_account=linked,
        link_state="USER_DECLARED_LINK_UNVERIFIED",
    )

    # 1. Equal FITID in another account with DIFFERENT external_account_id is NOT a collision
    other_acct_same_fitid = ExistingBaselineRecord(
        "rec-other", "acct-2", "OFX", "SEQ-0001", "0341", "99999-9",
        date(2026, 12, 1), Decimal("-50.00"), "BRL", "Outro Extrato",
    )
    # 2. Cross-provider (CSV vs OFX) same external_id + same amount/date is PROBABLE_DUPLICATE, never EXACT_DUPLICATE
    csv_prior = ExistingBaselineRecord(
        "rec-csv", "acct-1", "CSV", "SEQ-0002", "0341", "12345-6",
        date(2026, 12, 2), Decimal("-70.00"), "BRL", "Mercado",
    )
    # 3. OFX entry with FITID > 255 chars is rejected as INVALID_ROW (IDENTIFIER_TOO_LONG), never truncated
    too_long_fitid = "Z" * (MAX_IDENTIFIER_LEN + 1)

    parsed = parse_ofx_xml(
        _sample_ofx_xml(
            txns=(
                "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261201</DTPOSTED><TRNAMT>-50.00</TRNAMT><FITID>SEQ-0001</FITID><NAME>Compra Conta 1</NAME></STMTTRN>"
                "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261202</DTPOSTED><TRNAMT>-70.00</TRNAMT><FITID>SEQ-0002</FITID><NAME>Mercado</NAME></STMTTRN>"
                f"<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261203</DTPOSTED><TRNAMT>-10.00</TRNAMT><FITID>{too_long_fitid}</FITID><NAME>Oversize ID</NAME></STMTTRN>"
            )
        ),
        institution_code="0341",
        external_account_id="12345-6",
        declared_currency="BRL",
    )
    assert len(parsed.entries) == 2
    assert len(parsed.invalid_rows) == 1
    assert parsed.invalid_rows[0].error_code == "IDENTIFIER_TOO_LONG"
    assert parsed.invalid_rows[0].field_name == "FITID"

    preview = build_universal_preview(
        parsed, auth_ctx=auth, baseline_records=[other_acct_same_fitid, csv_prior]
    )
    by_fitid = {item["fitid"]: item for item in preview["items"]}
    assert by_fitid["SEQ-0001"]["effect"] == "NEW_ENTRY"
    assert by_fitid["SEQ-0001"]["secondary_flags"] == []
    assert by_fitid["SEQ-0002"]["effect"] == "PROBABLE_DUPLICATE"
    assert by_fitid["SEQ-0002"]["reason_code"] == "CROSS_PROVIDER_PROBABLE_DUPLICATE"


def test_dh01_1_1_p2_multipart_ingress_limit_blocks_oversized_content_length_and_streaming():
    client, _db = _build_synthetic_fastapi()

    # 1. Oversized multipart body (> 2 MiB + 64 KiB) rejected by ASGI middleware with 413
    oversized = b"A" * (MAX_DATA_HUB_MULTIPART_BODY_BYTES + 4096)
    resp = client.post(
        "/api/v1/governance/data-hub/preview",
        files={"file": ("huge.ofx", oversized, "application/xml")},
        data={
            "file_format": "OFX_XML",
            "institution_code": "0341",
            "external_account_id": "12345-6",
            "declared_currency": "BRL",
            "ownership_declaration_acknowledged": "true",
        },
    )
    assert resp.status_code == 413
    assert resp.json()["detail"]["code"] == "DATA_HUB_FILE_TOO_LARGE"

    # 2. Direct ASGI streaming test without Content-Length header (chunked upload cap)
    import asyncio

    async def _run_chunked_guard() -> list[dict]:
        called_downstream = False

        async def downstream(scope, receive, send):
            nonlocal called_downstream
            called_downstream = True
            while True:
                msg = await receive()
                if not msg.get("more_body", False):
                    break

        guard = DataHubMultipartLimitMiddleware(downstream, max_body_bytes=1024)
        chunks = [
            {"type": "http.request", "body": b"X" * 600, "more_body": True},
            {"type": "http.request", "body": b"Y" * 600, "more_body": False},
        ]
        idx = 0

        async def receive():
            nonlocal idx
            item = chunks[idx]
            idx += 1
            return item

        sent: list[dict] = []

        async def send(msg):
            sent.append(msg)

        scope = {"type": "http", "method": "POST", "path": "/api/v1/governance/data-hub/preview", "headers": []}
        await guard(scope, receive, send)
        assert called_downstream is True
        return sent

    sent_msgs = asyncio.run(_run_chunked_guard())
    assert sent_msgs[0]["status"] == 413
    assert b"DATA_HUB_FILE_TOO_LARGE" in sent_msgs[1]["body"]


def test_dh01_1_1_p2_civil_dates_timezones_encodings_and_csv_export_escaping():
    # Civil date semantics: YYYYMMDD prefix preserved without UTC day rollover across -3:BRT, +0:UTC, -5:EST
    tz_ofx = _sample_ofx_xml(
        txns=(
            "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261231233000[-3:BRT]</DTPOSTED><TRNAMT>-12.00</TRNAMT><FITID>TZ-1</FITID><NAME>Virada BRT</NAME></STMTTRN>"
            "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261201001500[+0:UTC]</DTPOSTED><TRNAMT>-13.00</TRNAMT><FITID>TZ-2</FITID><NAME>Meia-noite UTC</NAME></STMTTRN>"
            "<STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20261215143022.500[-5:EST]</DTPOSTED><TRNAMT>99.50</TRNAMT><FITID>TZ-3</FITID><NAME>Fracionado EST</NAME></STMTTRN>"
        )
    )
    parsed_tz = parse_ofx_xml(
        tz_ofx, institution_code="0341", external_account_id="12345-6", declared_currency="BRL"
    )
    assert [e.effective_date for e in parsed_tz.entries] == [
        date(2026, 12, 31),
        date(2026, 12, 1),
        date(2026, 12, 15),
    ]
    assert all(e.provenance["date_semantics"] == "CIVIL_DATE_AS_DECLARED" for e in parsed_tz.entries)

    # UTF-8 BOM + CP1252 + Latin-1 CSV encoding fixtures
    bom_csv = "\ufeffData;Valor;Descricao;Identificador\n05/12/2026;-45,50;P\u00e3o de A\u00e7\u00facar;BOM-1\n".encode("utf-8")
    p_bom = parse_csv_versioned(
        bom_csv,
        institution_code="B1",
        external_account_id="C1",
        declared_currency="BRL",
        layout_id="br.bank.semicolon_br.v1",
        mapping=CsvColumnMapping("Data", "Valor", "Descricao", fitid_column="Identificador"),
    )
    assert p_bom.entries[0].description == "Pão de Açúcar"

    cp1252_csv = "Data;Valor;Descricao;Identificador\n06/12/2026;-19,90;Caf\u00e9 & A\u00e7a\u00ed;CP-1\n".encode("cp1252")
    p_cp = parse_csv_versioned(
        cp1252_csv,
        institution_code="B1",
        external_account_id="C1",
        declared_currency="BRL",
        layout_id="br.bank.semicolon_br.v1",
        encoding="cp1252",
        mapping=CsvColumnMapping("Data", "Valor", "Descricao", fitid_column="Identificador"),
    )
    assert p_cp.entries[0].description == "Café & Açaí"
    assert p_cp.scope.encoding_used == "cp1252"

    # CSV export neutralization helper
    assert escape_csv_export_cell("=SUM(A1:A5)") == "'=SUM(A1:A5)"
    assert escape_csv_export_cell("@cmd") == "'@cmd"
    assert escape_csv_export_cell("-125,40") == "-125,40"
    assert escape_csv_export_cell("Mercado Central") == "Mercado Central"
