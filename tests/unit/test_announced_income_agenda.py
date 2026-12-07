from backend.application.services.announced_income_agenda import read_announced_income_agenda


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
