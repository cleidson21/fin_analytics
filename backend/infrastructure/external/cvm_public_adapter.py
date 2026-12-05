"""Bounded official CVM public-file adapter for two explicitly identified entities.

No financial owner data, ticker, or portfolio identity is sent to CVM. Files are
read in memory through the existing MarketDataService cache; no ledger is built.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

import httpx


SOURCES = {
    "PETROBRAS_DFP_2024": ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2024.zip", 18_000_000),
    "PETROBRAS_DFP_2025": ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2025.zip", 18_000_000),
    "PETROBRAS_ITR_2026": ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_2026.zip", 36_000_000),
    "VIA_PARQUE_FII_2026": ("https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_2026.zip", 5_000_000),
}
IPE_SOURCE = ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2026.zip", 4_000_000)
FCA_SOURCES = {year: (f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{year}.zip", 1_000_000)
               for year in (2024, 2025, 2026)}
IPE_CATEGORIES = frozenset({"Fato Relevante", "Comunicado ao Mercado", "Aviso aos Acionistas"})
COMPANY_CNPJ = "33.000.167/0001-01"
COMPANY_CVM = "009512"
FII_CNPJ = "00.332.266/0001-31"
FII_ISIN = "BRFVPQCTF015"
MAX_MEMBER_BYTES = 80_000_000


def read_cvm_fca_instrument_evidence(client: httpx.Client | None = None, *, year: int = 2026) -> dict:
    """Exact public issuer/ticker evidence at the FCA reference date only.

    A 2026 filing cannot establish the ticker's whole 2018-2025 history or
    certify that a quote is current after the filing's reference date.
    """
    from backend.domains.market.instrument_identity import InstrumentLinkEvidence, resolve_instrument

    if year not in FCA_SOURCES:
        raise ValueError("CVM_FCA_YEAR_NOT_ADMITTED")
    data, url, digest = _fetch_url(*FCA_SOURCES[year], client=client)
    acquired = datetime.now(timezone.utc)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = [item for item in archive.infolist()
                   if item.filename == f"fca_cia_aberta_valor_mobiliario_{year}.csv"]
        if len(members) != 1 or members[0].file_size > 4_000_000:
            raise ValueError("CVM_FCA_MEMBER_INVALID")
        rows = _rows(archive, f"fca_cia_aberta_valor_mobiliario_{year}.csv",
                     lambda row: row.get("Codigo_Negociacao") in {"PETR3", "PETR4"}, encoding="cp1252")
    evidence: dict[tuple[str, date], list[InstrumentLinkEvidence]] = {}
    for row in rows:
        try:
            reference = date.fromisoformat(row["Data_Referencia"])
            start = date.fromisoformat(row["Data_Inicio_Negociacao"])
            end = date.fromisoformat(row["Data_Fim_Negociacao"]) if row.get("Data_Fim_Negociacao") else None
        except (KeyError, TypeError, ValueError):
            continue
        version, document = row.get("Versao", ""), row.get("ID_Documento", "")
        if (row.get("Mercado") != "Bolsa" or row.get("Sigla_Entidade_Administradora") != "B3"
                or not re.fullmatch(r"\d{1,6}", version) or not re.fullmatch(r"\d{1,12}", document)
                or not re.fullmatch(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", row.get("CNPJ_Companhia", ""))
                or reference.year != year or start > reference or (end is not None and end < reference)
                or reference > acquired.date()):
            continue
        link = InstrumentLinkEvidence(
            market="B3", symbol=row["Codigo_Negociacao"], issuer_cnpj=row["CNPJ_Companhia"],
            issuer_cvm_code=None, isin=None, valid_from=reference, valid_through=reference,
            source=f"CVM_FCA_{year}", source_reference=document, acquired_at=acquired,
            version=version, confirmation="CONFIRMED")
        evidence.setdefault((link.symbol, reference), []).append(link)
    latest_reference = max((ref for _, ref in evidence), default=None)
    links = []
    if latest_reference:
        for symbol in ("PETR3", "PETR4"):
            candidates = evidence.get((symbol, latest_reference), [])
            if candidates:
                latest_by_issuer = {}
                for item in candidates:
                    current = latest_by_issuer.get(item.issuer_cnpj)
                    if current is None or int(item.version) > int(current.version):
                        latest_by_issuer[item.issuer_cnpj] = item
                candidates = list(latest_by_issuer.values())
            result = resolve_instrument("B3", symbol, latest_reference, tuple(candidates))
            links.append({**result, "reference_date": latest_reference.isoformat(),
                          "document_ids": sorted({item.source_reference for item in candidates}),
                          "versions": sorted({item.version for item in candidates})})
    return {"links": links, "source": f"CVM_FCA_{year}", "source_url": url,
            "archive_sha256": digest, "acquired_at": acquired.isoformat(),
            "license": "ODbL; SEE_CVM_DATASET_PAGE",
            "coverage": "ONE_PUBLIC_ISSUER; FCA_REFERENCE_DATE_ONLY; CURRENT_AND_PRIOR_HISTORY_UNVERIFIED"}


def _unaccent(value: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", value) if not unicodedata.combining(ch)).upper()


def _decimal(value: str | None) -> Decimal | None:
    if value is None or not value.strip():
        return None
    try:
        result = Decimal(value.strip().replace(",", "."))
    except InvalidOperation:
        return None
    return result if result.is_finite() else None


def _rows(archive: zipfile.ZipFile, suffix: str, predicate, *, encoding: str = "latin-1") -> list[dict[str, str]]:
    matches = [item for item in archive.infolist() if item.filename.endswith(suffix)]
    if len(matches) != 1 or matches[0].file_size > MAX_MEMBER_BYTES or "/" in matches[0].filename or "\\" in matches[0].filename:
        raise ValueError("CVM_ARCHIVE_MEMBER_INVALID")
    with archive.open(matches[0]) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding=encoding), delimiter=";")
        return [row for row in reader if predicate(row)]


def _fetch(key: str, client: httpx.Client | None = None) -> tuple[bytes, str, str]:
    if key not in SOURCES:
        raise ValueError("CVM_DATASET_NOT_ADMITTED")
    return _fetch_url(*SOURCES[key], client=client)


def _fetch_url(url: str, limit: int, client: httpx.Client | None = None) -> tuple[bytes, str, str]:
    owned = client is None
    source = client or httpx.Client(timeout=30, follow_redirects=False)
    try:
        with source.stream("GET", url) as response:
            response.raise_for_status()
            declared = response.headers.get("content-length")
            if declared and int(declared) > limit:
                raise ValueError("CVM_DOWNLOAD_LIMIT")
            chunks = []
            size = 0
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > limit:
                    raise ValueError("CVM_DOWNLOAD_LIMIT")
                chunks.append(chunk)
    finally:
        if owned:
            source.close()
    data = b"".join(chunks)
    if not zipfile.is_zipfile(io.BytesIO(data)):
        raise ValueError("CVM_ARCHIVE_INVALID")
    return data, url, hashlib.sha256(data).hexdigest()


def read_cvm_official_events(client: httpx.Client | None = None) -> dict:
    """2026 IPE metadata for one explicit issuer; no document bodies or ticker link."""
    data, url, digest = _fetch_url(*IPE_SOURCE, client=client)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        rows = _rows(archive, "ipe_cia_aberta_2026.csv", lambda row: (
            row.get("CNPJ_Companhia") == COMPANY_CNPJ
            and row.get("Codigo_CVM", "").lstrip("0") == COMPANY_CVM.lstrip("0")
            and row.get("Categoria") in IPE_CATEGORIES
        ), encoding="cp1252")
    current: dict[str, dict] = {}
    for row in rows:
        link = row.get("Link_Download", "")
        parsed = urlparse(link)
        protocol = row.get("Protocolo_Entrega", "")
        delivered = row.get("Data_Entrega", "")
        if (parsed.scheme != "https" or parsed.hostname != "www.rad.cvm.gov.br"
                or parsed.username or parsed.password or not re.fullmatch(r"[0-9A-Z-]{8,64}", protocol)
                or not delivered or delivered[:10] > date.today().isoformat()):
            continue
        version = row.get("Versao", "")
        if not version.isdigit():
            continue
        category = row["Categoria"]
        item = {
            "id": protocol, "version": version, "category": category,
            "title": " ".join((row.get("Assunto") or category).split())[:240] or category,
            "reference_date": row.get("Data_Referencia") or None,
            "delivery_date": delivered[:10], "publication_date": None, "url": link,
            "source": "CVM_IPE", "issuer_cnpj": COMPANY_CNPJ,
            "issuer_cvm_code": COMPANY_CVM,
            "instrument_mapping": "UNVERIFIED",
            "document_kind": "OFFICIAL_DOCUMENT_METADATA",
        }
        prior = current.get(protocol)
        if prior is None or (int(version), delivered[:10]) > (int(prior["version"]), prior["delivery_date"]):
            current[protocol] = item
    events = sorted(current.values(), key=lambda item: (item["delivery_date"], item["id"]), reverse=True)
    return {
        "entity_kind": "COMPANY", "issuer_cnpj": COMPANY_CNPJ,
        "issuer_cvm_code": COMPANY_CVM, "instrument_mapping": "UNVERIFIED",
        "events": events[:50], "eligible_count": len(events), "returned_count": min(len(events), 50),
        "source_url": url, "archive_sha256": digest,
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "license": "ODbL; SEE_CVM_DATASET_PAGE",
        "coverage": "ONE_ISSUER_2026; CURRENT_RECOMPUTATION; NOT_FULL_HISTORY",
    }


def _company(archive: zipfile.ZipFile, kind: str, year: str) -> dict:
    prefix = "dfp" if kind == "DFP" else "itr"
    stem = f"{prefix}_cia_aberta"
    identity = lambda row: row.get("CNPJ_CIA") == COMPANY_CNPJ and row.get("CD_CVM") == COMPANY_CVM
    metadata = _rows(archive, f"{stem}_{year}.csv", identity)
    if not metadata:
        raise ValueError("CVM_COMPANY_IDENTITY_MISSING")
    known = {(row["DT_REFER"], row["VERSAO"]): row for row in metadata
             if row.get("DT_RECEB") and row["DT_RECEB"] <= date.today().isoformat()}
    if not known:
        raise ValueError("CVM_PUBLICATION_MISSING")
    ref, version = max(known, key=lambda item: (item[0], int(item[1])))
    publication = known[(ref, version)]["DT_RECEB"]
    facts = []
    for statement, codes in (("BPA", {"1"}), ("BPP", {"2.01", "2.02", "2.03"}),
                             ("DRE", {"3.01", "3.11"})):
        suffix = f"{stem}_{statement}_con_{year}.csv"
        def eligible(row):
            return (identity(row) and row.get("DT_REFER") == ref and row.get("VERSAO") == version and
                    row.get("CD_CONTA") in codes and _unaccent(row.get("ORDEM_EXERC", "")) == "ULTIMO")
        for row in _rows(archive, suffix, eligible):
            raw = _decimal(row.get("VL_CONTA"))
            scale = row.get("ESCALA_MOEDA")
            currency = "BRL" if row.get("MOEDA") == "REAL" else None
            if raw is None or currency is None or scale not in {"MIL", "UNIDADE"}:
                continue
            period_start = row.get("DT_INI_EXERC") if statement == "DRE" else None
            period_end = row.get("DT_FIM_EXERC")
            # DRE is accumulated from January; a three-month flow is never
            # silently compared to an accumulated nine-month flow.
            if statement == "DRE" and period_start != f"{ref[:4]}-01-01":
                continue
            facts.append({"statement": statement, "account_code": row["CD_CONTA"],
                          "description": row.get("DS_CONTA"), "reference_date": ref,
                          "period_start": period_start, "period_end": period_end,
                          "period_kind": "ANNUAL" if kind == "DFP" else "ACCUMULATED_YTD",
                          "currency": currency, "reported_scale": scale,
                          "reported_value": str(raw),
                          "normalized_value": str(raw * (Decimal(1000) if scale == "MIL" else Decimal(1))),
                          "basis": "CONSOLIDATED", "version": version,
                          "publication_date": publication})
    keys = [(row["statement"], row["account_code"], row["period_start"]) for row in facts]
    if len(keys) != len(set(keys)):
        raise ValueError("CVM_DUPLICATE_FACT")
    by_code = {row["account_code"]: row for row in facts}
    margin = None
    if "3.01" in by_code and "3.11" in by_code:
        revenue = Decimal(by_code["3.01"]["normalized_value"])
        profit = Decimal(by_code["3.11"]["normalized_value"])
        if revenue > 0 and by_code["3.01"]["period_start"] == by_code["3.11"]["period_start"]:
            margin = str(profit / revenue * 100)
    return {"entity_kind": "COMPANY", "entity_name": known[(ref, version)]["DENOM_CIA"],
            "cnpj": COMPANY_CNPJ, "cvm_code": COMPANY_CVM,
            "instrument_mapping": "UNVERIFIED", "reference_date": ref,
            "version": version, "publication_date": publication,
            "facts": facts, "derived_net_margin_percent": margin,
            "derived_methodology": "NET_PROFIT_3.11_OVER_REVENUE_3.01_SAME_PERIOD_V1"}


def _fii(archive: zipfile.ZipFile) -> dict:
    year = "2026"
    identity = lambda row: row.get("CNPJ_Fundo_Classe") == FII_CNPJ
    general = _rows(archive, f"inf_mensal_fii_geral_{year}.csv", identity)
    complement = _rows(archive, f"inf_mensal_fii_complemento_{year}.csv", identity)
    indexed = {(row["Data_Referencia"], row["Versao"]): row for row in complement}
    eligible = [row for row in general if row.get("Codigo_ISIN") == FII_ISIN and
                (row["Data_Referencia"], row["Versao"]) in indexed and
                row.get("Data_Entrega") and row["Data_Entrega"] <= date.today().isoformat()]
    if not eligible:
        raise ValueError("CVM_FII_IDENTITY_OR_PUBLICATION_MISSING")
    chosen = max(eligible, key=lambda row: (row["Data_Referencia"], int(row["Versao"])))
    ref, version = chosen["Data_Referencia"], chosen["Versao"]
    values = indexed[(ref, version)]
    facts = []
    for column, unit in (("Patrimonio_Liquido", "REPORTED_CURRENCY"),
                         ("Cotas_Emitidas", "COTAS"),
                         ("Valor_Patrimonial_Cotas", "REPORTED_CURRENCY_PER_COTA")):
        amount = _decimal(values.get(column))
        if amount is not None:
            facts.append({"field": column, "value": str(amount), "unit": unit,
                          "kind": "OFFICIALLY_REPORTED"})
    return {"entity_kind": "FII", "entity_name": chosen["Nome_Fundo_Classe"],
            "cnpj": FII_CNPJ, "isin": FII_ISIN, "instrument_mapping": "ISIN_ONLY; TICKER_UNVERIFIED",
            "reference_date": ref, "version": version,
            "publication_date": chosen["Data_Entrega"], "currency": None,
            "facts": facts, "limitations": ["SOURCE_CURRENCY_FIELD_ABSENT"]}


def read_cvm_demo(key: str, client: httpx.Client | None = None) -> dict:
    data, url, digest = _fetch(key, client)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        result = _fii(archive) if key.startswith("VIA_PARQUE") else _company(
            archive, "DFP" if "DFP" in key else "ITR", key.rsplit("_", 1)[-1])
    return {**result, "dataset": key, "source": "CVM_DADOS_ABERTOS",
            "source_url": url, "license": "ODbL; SEE_CVM_DATASET_PAGE",
            "archive_sha256": digest, "archive_bytes": len(data),
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "coverage": "ONE_EXPLICIT_PUBLIC_ENTITY; NOT_TICKER_LINKED"}
