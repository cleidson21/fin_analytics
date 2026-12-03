"""Bounded official CVM public-file adapter for two explicitly identified entities.

No financial owner data, ticker, or portfolio identity is sent to CVM. Files are
read in memory through the existing MarketDataService cache; no ledger is built.
"""
from __future__ import annotations

import csv
import hashlib
import io
import unicodedata
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

import httpx


SOURCES = {
    "PETROBRAS_DFP_2025": ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2025.zip", 18_000_000),
    "PETROBRAS_ITR_2026": ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_2026.zip", 36_000_000),
    "VIA_PARQUE_FII_2026": ("https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_2026.zip", 5_000_000),
}
COMPANY_CNPJ = "33.000.167/0001-01"
COMPANY_CVM = "009512"
FII_CNPJ = "00.332.266/0001-31"
FII_ISIN = "BRFVPQCTF015"
MAX_MEMBER_BYTES = 80_000_000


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


def _rows(archive: zipfile.ZipFile, suffix: str, predicate) -> list[dict[str, str]]:
    matches = [item for item in archive.infolist() if item.filename.endswith(suffix)]
    if len(matches) != 1 or matches[0].file_size > MAX_MEMBER_BYTES or "/" in matches[0].filename or "\\" in matches[0].filename:
        raise ValueError("CVM_ARCHIVE_MEMBER_INVALID")
    with archive.open(matches[0]) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="latin-1"), delimiter=";")
        return [row for row in reader if predicate(row)]


def _fetch(key: str, client: httpx.Client | None = None) -> tuple[bytes, str, str]:
    if key not in SOURCES:
        raise ValueError("CVM_DATASET_NOT_ADMITTED")
    url, limit = SOURCES[key]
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


def _company(archive: zipfile.ZipFile, kind: str) -> dict:
    prefix = "dfp" if kind == "DFP" else "itr"
    year = "2025" if kind == "DFP" else "2026"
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
            archive, "DFP" if "DFP" in key else "ITR")
    return {**result, "dataset": key, "source": "CVM_DADOS_ABERTOS",
            "source_url": url, "license": "ODbL; SEE_CVM_DATASET_PAGE",
            "archive_sha256": digest, "archive_bytes": len(data),
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "coverage": "ONE_EXPLICIT_PUBLIC_ENTITY; NOT_TICKER_LINKED"}
