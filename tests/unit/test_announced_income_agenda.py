import pytest

from backend.application.services.announced_income_agenda import (
    read_announced_income_agenda, structure_reviewed_distribution_terms,
)


def test_official_metadata_is_not_an_announced_payment():
    source = {"state": "AVAILABLE", "source_url": "https://dados.cvm.gov.br/ipe.zip",
              "events": [
                  {"source": "CVM_IPE", "category": "Aviso aos Acionistas", "issuer_cnpj": "synthetic",
                   "id": "DOC1", "version": "1", "url": "https://www.rad.cvm.gov.br/a",
                   "title": "Distribuição anunciada", "delivery_date": "2026-12-01"},
                  {"source": "CVM_IPE", "category": "Aviso aos Acionistas", "issuer_cnpj": "synthetic",
                   "id": "DOC1", "version": "2", "url": "https://www.rad.cvm.gov.br/b",
                   "title": "Distribuição revisada", "delivery_date": "2026-12-02"},
                  {"source": "CVM_IPE", "category": "Fato Relevante", "issuer_cnpj": "synthetic",
                   "id": "DOC2", "version": "1", "url": "https://www.rad.cvm.gov.br/c"},
              ]}
    result = read_announced_income_agenda(source)
    assert result["announced_events"] == []
    assert result["state"] == "EVIDENCE_REQUIRED"
    assert len(result["review_documents"]) == 1
    assert result["review_documents"][0]["version"] == "2"


def test_unavailable_index_stays_unavailable():
    result = read_announced_income_agenda({"state": "UNAVAILABLE"})
    assert result["state"] == "SOURCE_UNAVAILABLE"
    assert result["announced_events"] == []


def test_previously_reviewed_official_notice_stays_documentary():
    document = structure_reviewed_distribution_terms(
        document_url=("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx"
                      "?numProtocolo=1587545&numSequencia=1112251&numVersao=1"),
        announced_on="2026-11-10", com_date="2026-12-21", ex_date="2026-12-22",
        planned_payment_dates=("2027-02-22", "2027-03-22"),
        amount_per_unit="1.18732774", currency="BRL",
        instrument_classes=("ON", "PN"),
        limitations=("DISTRIBUTION_FORM_UNDETERMINED", "AMOUNT_SUBJECT_TO_SELIC_UPDATE",
                     "INSTRUMENT_POINT_IN_TIME_UNVERIFIED"),
    )
    assert document["state"] == "DOCUMENT_REVIEW"
    assert document["payment_state"] == "NOT_OBSERVED"
    assert document["distribution_form"] is None
    assert document["amount_per_unit"] == "1.18732774"
    assert len(document["planned_payment_dates"]) == 2


def test_documentary_terms_reject_untrusted_url_and_invalid_amount():
    with pytest.raises(ValueError, match="OFFICIAL_DOCUMENT_URL_REQUIRED"):
        structure_reviewed_distribution_terms(
            document_url="https://example.test/a", announced_on="2026-11-10",
            com_date=None, ex_date=None, planned_payment_dates=(),
            amount_per_unit=None, currency=None, instrument_classes=(), limitations=())
    with pytest.raises(ValueError, match="DOCUMENT_AMOUNT_OR_CURRENCY_INVALID"):
        structure_reviewed_distribution_terms(
            document_url="https://www.rad.cvm.gov.br/a", announced_on="2026-11-10",
            com_date=None, ex_date=None, planned_payment_dates=(),
            amount_per_unit="NaN", currency="BRL", instrument_classes=(), limitations=())
