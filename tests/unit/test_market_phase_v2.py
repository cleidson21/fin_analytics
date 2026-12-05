"""Synthetic regression fixtures; real-provider acquisition is reported separately."""
import io
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal

import httpx
import pytest

from backend.domains.market.fundamentals import compare_annual_company_facts
from backend.domains.market.instrument_identity import InstrumentLinkEvidence, resolve_instrument
from backend.infrastructure.external.cvm_public_adapter import (
    read_cvm_fca_instrument_evidence, read_cvm_official_events,
)
from backend.integrations.brapi.provider import BrapiProvider


def _annual(year: int, *, profit: str = "150000", equity: str = "1000000",
            assets: str = "2000000", revenue: str = "500000") -> dict:
    end = f"{year}-12-31"
    def fact(code, value):
        return {"account_code": code, "normalized_value": value,
                "basis": "CONSOLIDATED", "currency": "BRL", "period_kind": "ANNUAL",
                "reference_date": end, "version": "1",
                "period_start": f"{year}-01-01" if code.startswith("3.") else None,
                "period_end": end}
    return {"entity_kind": "COMPANY", "cnpj": "00.000.000/0000-00",
            "reference_date": end, "version": "1", "dataset": f"SYNTH_DFP_{year}",
            "archive_sha256": "synthetic", "publication_date": f"{year+1}-03-01",
            "facts": [fact("1", assets), fact("2.03", equity),
                      fact("3.01", revenue), fact("3.11", profit)]}


def test_annual_roe_roa_growth_decimal_and_loss_preserved():
    previous = _annual(2024, profit="100000", equity="1000000", assets="2000000")
    current = _annual(2025)
    result = compare_annual_company_facts(previous, current)
    assert result["state"] == "AVAILABLE"
    assert Decimal(result["metrics"]["ROE"]["percent"]) == Decimal("15")
    assert Decimal(result["metrics"]["ROA"]["percent"]) == Decimal("7.5")
    assert Decimal(result["metrics"]["PROFIT_GROWTH"]["percent"]) == Decimal("50")
    loss = compare_annual_company_facts(previous, _annual(2025, profit="-150000"))
    assert Decimal(loss["metrics"]["ROE"]["percent"]) == Decimal("-15")


def test_annual_refuses_nonpositive_denominator_and_incompatible_basis():
    previous = _annual(2024, profit="0", equity="-100", assets="0")
    result = compare_annual_company_facts(previous, _annual(2025))
    assert result["state"] == "PARTIAL"
    assert result["metrics"]["PROFIT_GROWTH"]["percent"] is None
    assert result["metrics"]["PROFIT_GROWTH"]["absolute_change"] == "150000"
    assert result["metrics"]["ROE"]["state"] == "UNAVAILABLE"
    assert result["metrics"]["ROA"]["state"] == "UNAVAILABLE"
    current = _annual(2025)
    current["facts"][0]["basis"] = "INDIVIDUAL"
    assert compare_annual_company_facts(_annual(2024), current)["state"] == "UNAVAILABLE"
    assert compare_annual_company_facts(_annual(2023), _annual(2025))["state"] == "UNAVAILABLE"


def test_ipe_metadata_dedupes_and_rejects_unsafe_links():
    header = "CNPJ_Companhia;Codigo_CVM;Categoria;Assunto;Data_Referencia;Data_Entrega;Protocolo_Entrega;Versao;Link_Download\n"
    def row(protocol, version, url, category="Fato Relevante"):
        return f"33.000.167/0001-01;9512;{category};Title;2026-06-01;2026-06-02;{protocol};{version};{url}\n"
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("ipe_cia_aberta_2026.csv", (header +
            row("009512IPE123-45", 1, "https://www.rad.cvm.gov.br/old") +
            row("009512IPE123-45", 2, "https://www.rad.cvm.gov.br/new") +
            row("009512IPE999-88", 1, "javascript:alert(1)") +
            row("009512IPE777-66", 1, "https://evil.example/doc") +
            row("009512IPE555-44", 1, "https://www.rad.cvm.gov.br/other", "Assembleia")
        ).encode("cp1252"))
    with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=data.getvalue()))) as client:
        result = read_cvm_official_events(client)
    assert result["eligible_count"] == 1
    assert result["events"][0]["version"] == "2"
    assert result["events"][0]["delivery_date"] == "2026-06-02"
    assert result["events"][0]["publication_date"] is None
    assert result["events"][0]["url"].endswith("/new")


def test_fca_exact_instrument_evidence_is_reference_dated_and_conflicts_stay_ambiguous():
    header = ("CNPJ_Companhia;Data_Referencia;Versao;ID_Documento;Codigo_Negociacao;"
              "Mercado;Sigla_Entidade_Administradora;Data_Inicio_Negociacao;Data_Fim_Negociacao\n")
    def row(cnpj, symbol, version, document, reference="2026-01-01", market="Bolsa"):
        return (f"{cnpj};{reference};{version};{document};{symbol};{market};B3;"
                "2018-05-14;\n")
    content = header + row("33.000.167/0001-01", "PETR3", 1, 123) + row(
        "33.000.167/0001-01", "PETR4", 1, 123) + row(
        "33.000.167/0001-01", "PETR4", 2, 124) + row(
        "00.000.000/0000-01", "PETR4", 1, 125) + row(
        "33.000.167/0001-01", "PETR4", 1, 126, reference="2027-01-01") + row(
        "33.000.167/0001-01", "PETR4", 1, 127, market="Balcão")
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("fca_cia_aberta_valor_mobiliario_2026.csv", content.encode("cp1252"))
    with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=data.getvalue()))) as client:
        result = read_cvm_fca_instrument_evidence(client)
    links = {item["symbol"]: item for item in result["links"]}
    assert links["PETR3"]["state"] == "CONFIRMED"
    assert links["PETR3"]["as_of"] == "2026-01-01"
    assert links["PETR4"]["state"] == "AMBIGUOUS"
    assert links["PETR4"]["issuer_cnpj"] is None
    assert links["PETR4"]["document_ids"] == ["124", "125"]
    assert "CURRENT_AND_PRIOR_HISTORY_UNVERIFIED" in result["coverage"]


@pytest.mark.parametrize("year", [2024, 2025])
def test_fca_historical_years_use_only_admitted_archive_and_point_reference(year):
    header = ("CNPJ_Companhia;Data_Referencia;Versao;ID_Documento;Codigo_Negociacao;"
              "Mercado;Sigla_Entidade_Administradora;Data_Inicio_Negociacao;Data_Fim_Negociacao\n")
    body = header + f"33.000.167/0001-01;{year}-01-01;1;123;PETR4;Bolsa;B3;2018-05-14;\n"
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(f"fca_cia_aberta_valor_mobiliario_{year}.csv", body.encode("cp1252"))
    requests = []
    def respond(request):
        requests.append(str(request.url))
        return httpx.Response(200, content=data.getvalue())
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = read_cvm_fca_instrument_evidence(client, year=year)
    assert requests == [f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{year}.zip"]
    petr4 = next(link for link in result["links"] if link["symbol"] == "PETR4")
    assert petr4["as_of"] == f"{year}-01-01"
    assert petr4["state"] == "CONFIRMED"
    assert next(link for link in result["links"] if link["symbol"] == "PETR3")["state"] == "INDETERMINATE"
    assert "FCA_REFERENCE_DATE_ONLY" in result["coverage"]


def test_authenticated_non_demo_symbol_requires_header_and_exact_identity():
    calls = []
    def handler(request):
        calls.append(request)
        row = {"symbol": "WEGE3", "requestedSymbol": "WEGE3", "changed": False,
               "data": {"currency": "BRL"} if request.url.path.endswith("/quote") else
               {"usedRange": "3mo", "usedInterval": "1d",
                "historicalDataPrice": [{"date": 1780099200, "adjustedClose": 10.125}]}}
        return httpx.Response(200, json={"results": [row]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert BrapiProvider(client).get_adjusted_history("B3", "WEGE3").state == "AUTH_REQUIRED"
        result = BrapiProvider(client, token="synthetic-key").get_adjusted_history("B3", "WEGE3")
    assert result.state == "AVAILABLE"
    assert result.observations[0].price == Decimal("10.125")
    assert len(calls) == 2
    assert all(call.headers["Authorization"] == "Bearer synthetic-key" for call in calls)
    assert all("synthetic-key" not in str(call.url) for call in calls)


def test_instrument_identity_requires_explicit_temporal_evidence_and_detects_conflicts():
    def link(cnpj, start, end=None, confirmation="CONFIRMED"):
        return InstrumentLinkEvidence("B3", "SYNTH4", cnpj, "00123", "BRSYNTH00001",
            date.fromisoformat(start), date.fromisoformat(end) if end else None,
            "SYNTHETIC_B3_FILE", "synthetic-document-id", datetime(2026, 12, 1, tzinfo=timezone.utc),
            "1", confirmation)
    first = link("00.000.000/0000-01", "2025-01-01", "2025-12-31")
    second = link("00.000.000/0000-02", "2026-01-01")
    assert resolve_instrument("B3", "SYNTH4", date(2024, 12, 31), (first, second))["state"] == "INDETERMINATE"
    assert resolve_instrument("B3", "SYNTH4", date(2025, 6, 1), (first, second))["issuer_cnpj"] == "00.000.000/0000-01"
    assert resolve_instrument("B3", "SYNTH4", date(2026, 6, 1), (first, second))["issuer_cnpj"] == "00.000.000/0000-02"
    assert resolve_instrument("B3", "SYNTH4", date(2025, 6, 1), (first, link("00.000.000/0000-03", "2025-01-01")))["state"] == "AMBIGUOUS"
    assert resolve_instrument("B3", "SYNTH4", date(2025, 6, 1), (link("00.000.000/0000-01", "2025-01-01", confirmation="UNREVIEWED"),))["state"] == "INDETERMINATE"
