"""
Parser MyProfit — suporta os três tipos de exportação:
  - MYPROFIT_ATIVOS:    carteira atual (Ativo, Qtd, Preço médio, Setor, ...)
  - MYPROFIT_EVOLUCAO:  evolução patrimonial mensal (Data, Patrimônio, ...)
  - MYPROFIT_PROVENTOS: histórico de proventos (Ativo, Recebido, Tipo, Data pgto., ...)

Regras comuns a todos os tipos:
  - Identifica colunas pelo nome/header, nunca pela posição.
  - Tolera ordem diferente de colunas, colunas extras, BOM, encoding Windows,
    separador ; ou , detectável automaticamente, valores PT-BR.
  - O nome físico do arquivo NÃO é utilizado como critério de identificação.
"""

import csv
import io
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Any, Optional, Tuple


# --------------------------------------------------------------------------
# Definição de colunas por tipo
# --------------------------------------------------------------------------

# Colunas identificadas pelo header normalizado (sem acentos, lowercase, underscores)
MYPROFIT_ATIVOS_REQUIRED = {"ativo", "qtd"}
MYPROFIT_ATIVOS_OPTIONAL = {"preco_medio", "setor", "total_investido", "total_atual", "preco_atual", "corretora", "custodia", "cambio_compra", "moeda"}
MYPROFIT_ATIVOS_IGNORED = {
    "preco_de_aquisicao", "operacao",
    "ganho", "pct_ganho", "pct_patrimonio"
}

MYPROFIT_EVOLUCAO_REQUIRED = {"data", "patrimonio"}
MYPROFIT_EVOLUCAO_OPTIONAL = {
    "pct_mensal", "pct_acumulada", "compras", "vendas", "op_finalizadas", "proventos",
    "ibov_mensal", "ibov_acumulado", "cdi_mensal", "cdi_acumulado",
    "ipca_mensal", "ipca_acumulado", "ifix_mensal", "ifix_acumulado",
    "s&p_mensal", "s&p_acumulado", "idiv_mensal", "idiv_acumulado"
}
MYPROFIT_PROVENTOS_REQUIRED = {"ativo", "recebido", "data_pgto", "data_com", "valor_por_cota", "cotas"}
MYPROFIT_PROVENTOS_OPTIONAL = {"tipo", "yoc", "dy", "preco_medio", "cotacao", "moeda"}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _normalize_header(header: str) -> str:
    """Normaliza um header: remove acentos, lowercase, underscores, strip."""
    h = unicodedata.normalize("NFKD", header).encode("ASCII", "ignore").decode("utf-8")
    return (
        h.strip()
        .lower()
        .replace(" ", "_")
        .replace(".", "")
        .replace("%", "pct")
        .replace("/", "_")
        .replace("-", "_")
    )


def _decimal_text(val: str, *, percentage: bool = False) -> Optional[str]:
    """Parse an unambiguous source number without passing through binary float."""
    raw = (val or "").strip()
    raw = re.sub(r"^(-?)\s*(R\$|US\$|€|EUR)\s*", r"\1", raw, flags=re.I)
    raw = raw.strip()
    if percentage:
        raw = raw.removesuffix("%").strip()
    if not raw or raw == "-":
        return None
    if re.fullmatch(r"-?[0-9]{1,3}(\.[0-9]{3})+,[0-9]+", raw):
        normalized = raw.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?[0-9]+,[0-9]+", raw):
        normalized = raw.replace(",", ".")
    elif re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", raw):
        if ("," not in raw and re.fullmatch(r"-?[0-9]{1,3}(\.[0-9]{3})+", raw)
                and raw.lstrip("-").split(".", 1)[0] != "0"):
            return None  # e.g. 1.250: decimal or thousands is not established.
        normalized = raw
    else:
        return None
    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return format(value / Decimal(100) if percentage else value, "f")


def parse_pt_br_amount(val: str) -> Optional[str]:
    """Preserve quantities/cotas as Decimal strings in JSON staging."""
    return _decimal_text(val)


def parse_pt_br_money_text(val: str) -> Optional[str]:
    """Preserve the exact decimal amount through JSON staging, including zero."""
    return _decimal_text(val)


def explicit_currency(val: str) -> Optional[str]:
    """Only literal source evidence, never the ticker or account default."""
    raw = (val or "").strip().lstrip("-").strip()
    if raw.startswith("R$"):
        return "BRL"
    if raw.startswith("US$"):
        return "USD"
    if raw.startswith("€") or raw.upper().startswith("EUR"):
        return "EUR"
    return None


MONTH_MAP = {
    "jan": "01", "fev": "02", "mar": "03", "abr": "04",
    "mai": "05", "jun": "06", "jul": "07", "ago": "08",
    "set": "09", "out": "10", "nov": "11", "dez": "12"
}


def parse_pt_br_month(val: str) -> Optional[str]:
    """Converte 'Set-2022' para '2022-09'."""
    if not val:
        return None
    parts = val.split("-")
    if len(parts) == 2:
        m, y = parts
        m_lower = m.lower()
        if m_lower in MONTH_MAP and re.fullmatch(r"[1-9][0-9]{3}", y):
            return f"{y}-{MONTH_MAP[m_lower]}"
    return None


def parse_pt_br_date(val: str):
    """Converte 'DD/MM/YYYY' para datetime.date."""
    if not val or val.strip() == "-":
        return None
    try:
        from datetime import datetime
        return datetime.strptime(val.strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


def parse_pt_br_percentage(val: str) -> Optional[str]:
    """Converte '5,45 %' para decimal: 0.0545"""
    return _decimal_text(val, percentage=True)


def _is_total_row(row: Dict[str, Any]) -> bool:
    """
    Detecta a linha de totais do MyProfit.
    Exemplos de linhas que devem ser ignoradas:
      "26 ativos",,Total:,,,R$ 105.611,25,...
    Heurística: o campo 'ativo' contém ' ativos' ou o campo normalizado
    de ticker termina com ' ativos'.
    """
    ativo = (row.get("ativo") or "").strip().lower()
    return ativo in {"total", "total:"} or bool(re.fullmatch(r"[0-9]+\s+ativos?", ativo))


# --------------------------------------------------------------------------
# Classe principal
# --------------------------------------------------------------------------

class MyProfitParser:
    """
    Parser unificado para os três formatos de exportação MyProfit.

    Uso:
        parser = MyProfitParser(file_content)
        rows, report = parser.parse_ativos()
    """

    def __init__(self, file_content: bytes):
        try:
            self.raw_content = file_content.decode("utf-8-sig")  # BOM UTF-8
        except UnicodeDecodeError:
            self.raw_content = file_content.decode("iso-8859-1")
        
        self.raw_content = self.raw_content.strip()

        # Limpeza de formatações corrompidas onde o CSV inteiro foi envelopado em aspas duplas (Excel export bug)
        try:
            import csv
            import io
            
            # Detectamos o delimitador PRIMEIRO usando a heurística normal
            first_line = self.raw_content.split("\n")[0] if self.raw_content else ""
            counts = {
                ";": first_line.count(";"),
                ",": first_line.count(","),
                "\t": first_line.count("\t"),
                "|": first_line.count("|")
            }
            initial_delimiter = max(counts, key=counts.get) if any(counts.values()) else ","
            
            reader = csv.reader(io.StringIO(self.raw_content), delimiter=initial_delimiter)
            first_row = next(reader, [])
            
            # Se o parser leu APENAS UMA coluna E ela contém o delimitador,
            # significa que a linha INTEIRA foi englobada por aspas pelo exportador.
            if len(first_row) == 1 and (',' in first_row[0] or ';' in first_row[0]):
                # Se detectou, iteramos linha por linha tirando o conteúdo escapado
                unescaped_lines = [first_row[0]]
                for row in reader:
                    if row:
                        unescaped_lines.append(row[0])
                
                new_raw = '\n'.join(unescaped_lines)
                if new_raw.strip():
                    self.raw_content = new_raw
        except Exception:
            pass

        # Auto-detectar delimitador final (pode ter mudado após desescapar)
        first_line = self.raw_content.split("\n")[0] if self.raw_content else ""
        counts = {
            ";": first_line.count(";"),
            ",": first_line.count(","),
            "\t": first_line.count("\t"),
            "|": first_line.count("|")
        }
        self.delimiter = max(counts, key=counts.get) if any(counts.values()) else ","

    def _read_rows(self) -> Tuple[List[str], List[Dict[str, str]]]:
        """
        Lê o CSV, normaliza headers, retorna (headers_normalizados, rows_brutas).
        """
        reader = csv.DictReader(io.StringIO(self.raw_content), delimiter=self.delimiter)
        if not reader.fieldnames:
            return [], []

        self.original_headers = list(reader.fieldnames)
        normalized_headers = [_normalize_header(h) for h in reader.fieldnames]
        reader.fieldnames = normalized_headers

        rows = []
        for row in reader:
            cleaned = {}
            for k, v in row.items():
                if not k:
                    continue
                val = v.strip() if v else None
                if val == "-":
                    val = None
                cleaned[k] = val
            if any(cleaned.values()):
                cleaned["_source_line_no"] = reader.line_num
                rows.append(cleaned)

        return normalized_headers, rows

    def validate_headers(self, source_type: str) -> Dict[str, Any]:
        """
        Valida se os headers do CSV são compatíveis com o source_type selecionado.
        Retorna relatório com colunas presentes, ausentes, opcionais e ignoradas.
        Lança ValueError se colunas obrigatórias estiverem ausentes.
        """
        headers, _ = self._read_rows()
        header_set = set(headers)

        if source_type == "MYPROFIT_ATIVOS":
            required = MYPROFIT_ATIVOS_REQUIRED
            optional = MYPROFIT_ATIVOS_OPTIONAL
            ignored = MYPROFIT_ATIVOS_IGNORED
        elif source_type == "MYPROFIT_EVOLUCAO":
            required = MYPROFIT_EVOLUCAO_REQUIRED
            optional = MYPROFIT_EVOLUCAO_OPTIONAL
            ignored = set()
        elif source_type == "MYPROFIT_PROVENTOS":
            required = MYPROFIT_PROVENTOS_REQUIRED
            optional = MYPROFIT_PROVENTOS_OPTIONAL
            ignored = set()
        else:
            raise ValueError(f"Tipo desconhecido: {source_type}")

        missing = required - header_set
        present_required = required & header_set
        present_optional = optional & header_set
        present_ignored = header_set - required - optional  # tudo mais é ignorado

        report = {
            "required_columns": sorted(present_required),
            "optional_columns": sorted(present_optional),
            "source_headers": getattr(self, "original_headers", headers),
            "missing_columns": sorted(missing),
            "ignored_columns": sorted(present_ignored),
            "errors": [],
            "warnings": [],
        }

        if missing:
            report["errors"].append(
                f"Colunas obrigatórias ausentes para {source_type}: {', '.join(sorted(missing))}. "
                "Verifique se o tipo selecionado corresponde ao arquivo."
            )

        return report

    def parse(self) -> List[Dict[str, Any]]:
        """
        Modo genérico: normaliza headers e retorna todas as linhas.
        Usado para compatibilidade com código legado (UploadImportUseCase).
        """
        _, rows = self._read_rows()
        return rows

    def parse_ativos(self) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Parseia CSV do tipo MYPROFIT_ATIVOS.
        Valida headers obrigatórios, ignora linha de totais.
        Retorna (linhas_válidas, relatório).
        """
        report = self.validate_headers("MYPROFIT_ATIVOS")
        if report["errors"]:
            return [], report

        _, rows = self._read_rows()

        valid_rows = []
        skipped_total = 0

        for row in rows:
            # Ignorar linha de totais do MyProfit
            if _is_total_row(row):
                skipped_total += 1
                continue

            ticker = (row.get("ativo") or "").strip()
            if not ticker:
                report["warnings"].append("Linha ignorada: ticker vazio.")
                continue

            qty_raw = row.get("qtd")
            qty = parse_pt_br_amount(qty_raw or "") if qty_raw else None
            sector = (row.get("setor") or "").strip() or None

            if qty is None and sector != "RDB":
                report["warnings"].append(
                    f"Ativo '{ticker}' ignorado: quantidade '{qty_raw}' não é um número válido e não é RDB."
                )
                continue

            avg_price = parse_pt_br_money_text(row.get("preco_medio") or "")
            total_investido = parse_pt_br_money_text(row.get("total_investido") or "")
            total_atual = parse_pt_br_money_text(row.get("total_atual") or "")

            valid_rows.append({
                "ticker": ticker,
                "source_line_no": row["_source_line_no"],
                "quantity": qty,
                "avg_price": avg_price,
                "sector": sector,
                "total_investido": total_investido,
                "total_atual": total_atual,
                "preco_atual": parse_pt_br_money_text(row.get("preco_atual") or ""),
                "cambio_compra": parse_pt_br_money_text(row.get("cambio_compra") or ""),
                "corretora": row.get("corretora"),
                "custodia": row.get("custodia"),
                "moeda_nativa_fonte": row.get("moeda"),
                "moeda_apresentacao_fonte": explicit_currency(row.get("total_atual") or ""),
                "moeda_preco_atual_fonte": explicit_currency(row.get("preco_atual") or ""),
                "monetary_source_text": {field: row.get(field) for field in
                                         ("preco_medio", "preco_atual", "total_investido", "total_atual", "cambio_compra")},
            })

        if skipped_total > 0:
            report["warnings"].append(
                f"{skipped_total} linha(s) de totais do MyProfit detectada(s) e ignorada(s)."
            )

        report["total_rows"] = len(rows)
        report["valid_rows"] = len(valid_rows)

        return valid_rows, report

    def parse_evolucao(self) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Parseia CSV do tipo MYPROFIT_EVOLUCAO.
        Valida headers obrigatórios, normaliza datas e valores, trata porcentagens como frações.
        Retorna (linhas_válidas, relatório).
        """
        report = self.validate_headers("MYPROFIT_EVOLUCAO")
        if report["errors"]:
            return [], report

        _, rows = self._read_rows()
        valid_rows = []

        for row in rows:
            raw_data = row.get("data")
            if not raw_data:
                continue
            
            ref_month = parse_pt_br_month(raw_data)
            if not ref_month:
                report["warnings"].append(f"Linha ignorada: data inválida '{raw_data}'.")
                continue
                
            patrimonio = parse_pt_br_money_text(row.get("patrimonio") or "")
            if patrimonio is None:
                report["warnings"].append(f"Mês '{ref_month}' ignorado: patrimônio não é numérico.")
                continue

            valid_rows.append({
                "reference_month": ref_month,
                "source_line_no": row["_source_line_no"],
                "patrimonio": patrimonio,
                "moeda_apresentacao_fonte": explicit_currency(row.get("patrimonio") or ""),
                "monetary_source_text": {field: row.get(field) for field in
                                         ("patrimonio", "compras", "vendas", "op_finalizadas", "proventos")},
                "pct_mensal": parse_pt_br_percentage(row.get("pct_mensal") or ""),
                "pct_acumulada": parse_pt_br_percentage(row.get("pct_acumulada") or ""),
                "compras": parse_pt_br_money_text(row.get("compras") or ""),
                "vendas": parse_pt_br_money_text(row.get("vendas") or ""),
                "op_finalizadas": parse_pt_br_money_text(row.get("op_finalizadas") or ""),
                "proventos": parse_pt_br_money_text(row.get("proventos") or ""),
                "ibov_mensal": parse_pt_br_percentage(row.get("ibov_mensal") or ""),
                "ibov_acumulado": parse_pt_br_percentage(row.get("ibov_acumulado") or ""),
                "cdi_mensal": parse_pt_br_percentage(row.get("cdi_mensal") or ""),
                "cdi_acumulado": parse_pt_br_percentage(row.get("cdi_acumulado") or ""),
                "ipca_mensal": parse_pt_br_percentage(row.get("ipca_mensal") or ""),
                "ipca_acumulado": parse_pt_br_percentage(row.get("ipca_acumulado") or ""),
                "ifix_mensal": parse_pt_br_percentage(row.get("ifix_mensal") or ""),
                "ifix_acumulado": parse_pt_br_percentage(row.get("ifix_acumulado") or ""),
                "sp_mensal": parse_pt_br_percentage(row.get("s&p_mensal") or ""),
                "sp_acumulado": parse_pt_br_percentage(row.get("s&p_acumulado") or ""),
                "idiv_mensal": parse_pt_br_percentage(row.get("idiv_mensal") or ""),
                "idiv_acumulado": parse_pt_br_percentage(row.get("idiv_acumulado") or ""),
            })

        report["total_rows"] = len(rows)
        report["valid_rows"] = len(valid_rows)

        return valid_rows, report

    def parse_proventos(self) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Parseia CSV do tipo MYPROFIT_PROVENTOS.
        """
        report = self.validate_headers("MYPROFIT_PROVENTOS")
        if report["errors"]:
            return [], report

        _, rows = self._read_rows()

        valid_rows = []
        skipped_total = 0

        for row in rows:
            if _is_total_row(row):
                skipped_total += 1
                continue

            ativo = (row.get("ativo") or "").strip()
            if not ativo:
                report["warnings"].append(f"Linha ignorada: ativo vazio.")
                continue

            tipo = (row.get("tipo") or "").strip() or "DESCONHECIDO"

            data_pgto_str = row.get("data_pgto")
            data_com_str = row.get("data_com")
            
            data_pgto = parse_pt_br_date(data_pgto_str)
            data_com = parse_pt_br_date(data_com_str)

            if not data_pgto:
                report["warnings"].append(f"Linha ignorada: data_pgto inválida ({data_pgto_str}) em {ativo}.")
                continue

            recebido = parse_pt_br_money_text(row.get("recebido") or "")
            cotas = parse_pt_br_amount(row.get("cotas") or "")
            valor_por_cota = parse_pt_br_money_text(row.get("valor_por_cota") or "")

            if recebido is None or cotas is None or valor_por_cota is None:
                report["warnings"].append(f"Linha ignorada: recebido, cotas ou valor_por_cota inválido em {ativo} ({data_pgto_str}).")
                continue

            yoc = parse_pt_br_percentage(row.get("yoc") or "")
            dy = parse_pt_br_percentage(row.get("dy") or "")

            valid_rows.append({
                "ativo": ativo,
                "source_line_no": row["_source_line_no"],
                "tipo": tipo,
                "data_pgto": data_pgto.isoformat() if data_pgto else None,
                "data_com": data_com.isoformat() if data_com else None,
                "recebido": recebido,
                # The symbol on Recebido identifies the displayed measure only.
                # It cannot certify the payment or instrument's native currency.
                "moeda_recebido_fonte": explicit_currency(row.get("recebido") or ""),
                "presentation_currency_source": explicit_currency(row.get("recebido") or ""),
                "payment_currency_source": None,
                "instrument_native_currency_source": None,
                "natureza_recebido": "INDETERMINATE",
                "monetary_source_text": {field: row.get(field) for field in ("recebido", "valor_por_cota")},
                "cotas": cotas,
                "valor_por_cota": valor_por_cota,
                "yoc": yoc,
                "dy": dy,
            })

        report["total_rows"] = len(rows)
        report["valid_rows"] = len(valid_rows)

        return valid_rows, report

