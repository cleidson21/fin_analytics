/**
 * Centralized Brazilian Portuguese (pt-BR) formatters and technical-state translators.
 *
 * Financial governance rules:
 * - Never invent or rescale units when semantics are unverified.
 * - Never equate sync completion (SUCCESS) with proven economic freshness.
 * - Keep exact decimal strings intact without introducing floating-point drift.
 */

const BR_MONTH_SHORT = [
  "jan",
  "fev",
  "mar",
  "abr",
  "mai",
  "jun",
  "jul",
  "ago",
  "set",
  "out",
  "nov",
  "dez",
];

/** Formats YYYY-MM-DD or ISO timestamps to DD/MM/YYYY. Formats YYYY-MM to MM/YYYY. */
export function formatBrDate(raw: string | null | undefined): string {
  if (!raw) return "—";
  const trimmed = raw.trim();
  const isoDate = trimmed.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (isoDate) {
    return `${isoDate[3]}/${isoDate[2]}/${isoDate[1]}`;
  }
  const isoMonth = trimmed.match(/^(\d{4})-(\d{2})$/);
  if (isoMonth) {
    return `${isoMonth[2]}/${isoMonth[1]}`;
  }
  return trimmed;
}

/** Formats YYYY-MM to "nov/2026" or "11/2026" (default short numeric). */
export function formatBrMonth(raw: string | null | undefined, style: "numeric" | "short" = "numeric"): string {
  if (!raw) return "—";
  const match = raw.trim().match(/^(\d{4})-(\d{2})$/);
  if (!match) return raw;
  if (style === "short") {
    const idx = Number.parseInt(match[2], 10) - 1;
    const label = BR_MONTH_SHORT[idx];
    if (label) return `${label}/${match[1]}`;
  }
  return `${match[2]}/${match[1]}`;
}

/** Formats ISO timestamp to "DD/MM/YYYY HH:mm" in pt-BR without throwing on invalid input. */
export function formatBrDateTime(raw: string | null | undefined): string {
  if (!raw) return "—";
  const match = raw.trim().match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (match) {
    return `${match[3]}/${match[2]}/${match[1]} ${match[4]}:${match[5]}`;
  }
  return formatBrDate(raw);
}

/**
 * Formats an exact decimal string into pt-BR grouping/comma without float drift.
 * Example: "13.75" -> "13,75", "1248750.40" -> "1.248.750,40".
 */
export function formatBrDecimal(raw: string | number | null | undefined): string {
  if (raw === null || raw === undefined || raw === "") return "—";
  const str = String(raw).trim();
  const match = str.match(/^(-?)(\d+)(?:\.(\d+))?$/);
  if (!match) return str;
  const [, sign, intPart, fracPart] = match;
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return fracPart !== undefined ? `${sign}${grouped},${fracPart}` : `${sign}${grouped}`;
}

/**
 * Presentation-only half-up rounding for excessive decimal precision in percentages
 * (e.g. "82.34567890123456789012%" -> "82,35%"), using exact BigInt arithmetic
 * without altering canonical backend values.
 */
export function formatBrPercentDisplay(raw: string | null | undefined, maxDecimals = 2): string {
  if (!raw) return "—";
  const trimmed = raw.trim();
  const match = trimmed.match(/^(-?)(\d+)(?:\.(\d+))?%$/);
  if (!match) return trimmed;
  const [, sign, intPart, fracPart = ""] = match;
  if (fracPart.length <= maxDecimals) {
    return `${formatBrDecimal(fracPart ? `${sign}${intPart}.${fracPart}` : `${sign}${intPart}`)}%`;
  }
  const kept = fracPart.slice(0, maxDecimals);
  const nextDigit = Number.parseInt(fracPart[maxDecimals] ?? "0", 10);
  const scale = BigInt(10) ** BigInt(maxDecimals);
  let scaled = BigInt(intPart) * scale + BigInt(kept || "0");
  if (nextDigit >= 5) {
    scaled += BigInt(1);
  }
  const roundedInt = (scaled / scale).toString();
  const roundedFrac = (scaled % scale).toString().padStart(maxDecimals, "0");
  const grouped = roundedInt.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `${sign}${grouped},${roundedFrac}%`;
}

/**
 * Smart quantity formatter preserving exact decimal precision without noisy trailing zeros.
 * - Whole numbers: 0 decimals ("120.00000000" -> "120", "1000.00000000" -> "1.000")
 * - 1–2 significant fractional digits: 2 decimals ("12.50000000" -> "12,50")
 * - >2 significant fractional digits (e.g. BTC): exact trimmed digits ("0.01542800" -> "0,015428")
 */
export function formatSmartQuantity(raw: string | number | null | undefined): string {
  if (raw === null || raw === undefined || raw === "") return "—";
  const str = String(raw).trim();
  const match = str.match(/^(-?)(\d+)(?:\.(\d+))?$/);
  if (!match) return str;
  const [, sign, intPart, fracPart] = match;
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  if (!fracPart) return `${sign}${grouped}`;
  const trimmedFrac = fracPart.replace(/0+$/, "");
  if (trimmedFrac.length === 0) return `${sign}${grouped}`;
  if (trimmedFrac.length <= 2) return `${sign}${grouped},${trimmedFrac.padEnd(2, "0")}`;
  return `${sign}${grouped},${trimmedFrac}`;
}

/**
 * Exact decimal string addition using BigInt scaling (zero floating-point drift).
 * Callers must ONLY pass values denominated in the SAME verified currency.
 */
export function sumExactDecimalStrings(values: string[]): string {
  let maxScale = 2;
  const parsed: Array<{ sign: bigint; intPart: string; fracPart: string }> = [];
  for (const raw of values) {
    const match = raw.trim().match(/^([+-]?)(\d+)(?:\.(\d+))?$/);
    if (!match) continue;
    const sign = match[1] === "-" ? BigInt(-1) : BigInt(1);
    const fracPart = match[3] ?? "";
    if (fracPart.length > maxScale) maxScale = fracPart.length;
    parsed.push({ sign, intPart: match[2], fracPart });
  }
  const scaleFactor = BigInt(10) ** BigInt(maxScale);
  let total = BigInt(0);
  for (const item of parsed) {
    const intVal = BigInt(item.intPart) * scaleFactor;
    const fracVal = BigInt(item.fracPart.padEnd(maxScale, "0") || "0");
    total += item.sign * (intVal + fracVal);
  }
  const isNeg = total < BigInt(0);
  const absTotal = isNeg ? -total : total;
  const intOut = (absTotal / scaleFactor).toString();
  const fracOut = (absTotal % scaleFactor).toString().padStart(maxScale, "0");
  return `${isNeg ? "-" : ""}${intOut}.${fracOut}`;
}

/**
 * Formats an indicator value and verified unit in natural pt-BR.
 * Preserves unknown units verbatim without inventing meaning or changing scales.
 */
export function formatIndicatorValue(
  value: string | number | null | undefined,
  unit: string | null | undefined,
): string {
  if (value === null || value === undefined || value === "") return "Sem observação";
  const formatted = formatBrDecimal(value);
  switch (unit) {
    case "PERCENT_PER_YEAR":
    case "% a.a.":
      return `${formatted}% a.a.`;
    case "PERCENT_PER_MONTH":
    case "% a.m.":
      return `${formatted}% a.m.`;
    case "PERCENT":
    case "%":
      return `${formatted}%`;
    case "BRL_PER_USD":
      return `R$ ${formatted}`;
    default:
      return unit ? `${formatted} ${unit}` : formatted;
  }
}

export function translateUnitLabel(unit: string | null | undefined): string {
  if (!unit) return "—";
  switch (unit) {
    case "PERCENT_PER_YEAR":
      return "% a.a.";
    case "PERCENT_PER_MONTH":
      return "% a.m.";
    case "PERCENT":
      return "%";
    case "BRL_PER_USD":
      return "R$/USD";
    case "PRICE":
      return "Preço";
    case "RSI":
      return "RSI";
    default:
      return unit;
  }
}

const AVAILABILITY_LABELS: Record<string, string> = {
  AVAILABLE: "Disponível",
  COMPLETE: "Completa",
  OBSERVED: "Observado",
  OBSERVED_ONLY: "Somente observado",
  PARTIAL: "Parcial",
  PARTIAL_COVERAGE: "Cobertura parcial",
  UNAVAILABLE: "Indisponível",
  NO_OBSERVATIONS: "Sem registros",
  EVIDENCE_REQUIRED: "Informações pendentes",
  BLOCKED: "Bloqueado",
  SOURCE_NOT_ADMITTED: "Fonte não admitida",
  SOURCE_UNAVAILABLE: "Fonte indisponível",
  CONFIRMED: "Confirmado",
  PENDING_MIGRATION: "Aguardando ativação",
};

export function translateAvailability(code: string | null | undefined): string {
  if (!code) return "Indisponível";
  return AVAILABILITY_LABELS[code] ?? code;
}

const FRESHNESS_LABELS: Record<string, string> = {
  RECENT: "Recente",
  FRESH: "Atualizado",
  STALE: "Defasado",
  UNKNOWN: "Atualidade não confirmada",
};

export function translateFreshness(code: string | null | undefined): string {
  if (!code) return "Atualidade não confirmada";
  return FRESHNESS_LABELS[code] ?? code;
}

const SYNC_STATE_LABELS: Record<string, string> = {
  SUCCESS: "Sincronização concluída",
  FAILED: "Falha na sincronização",
  PENDING: "Sincronização pendente",
  NEVER: "Não sincronizado",
};

export function translateSyncState(code: string | null | undefined): string {
  if (!code) return "Não sincronizado";
  return SYNC_STATE_LABELS[code] ?? code;
}

const FREQUENCY_LABELS: Record<string, string> = {
  DAILY: "Diária",
  WEEKLY: "Semanal",
  MONTHLY: "Mensal",
  QUARTERLY: "Trimestral",
  ANNUAL: "Anual",
};

export function translateFrequency(code: string | null | undefined): string {
  if (!code) return "—";
  return FREQUENCY_LABELS[code] ?? code;
}

const TRANSACTION_STATUS_LABELS: Record<string, string> = {
  POSTED: "Lançada",
  PENDING: "Pendente",
  CANCELLED: "Cancelada",
  CANCELED: "Cancelada",
};

export function translateTransactionStatus(code: string | null | undefined): string {
  if (!code) return "—";
  return TRANSACTION_STATUS_LABELS[code] ?? code;
}

const INCOME_EVENT_STATE_LABELS: Record<string, string> = {
  MYPROFIT_RECORDED_PAST: "Registrado no histórico (MyProfit)",
  FUTURE_DATED_NOT_OFFICIAL_ANNOUNCEMENT: "Data futura no arquivo (não é anúncio oficial)",
};

export function translateIncomeEventState(code: string | null | undefined): string {
  if (!code) return "Registrado na fonte";
  return INCOME_EVENT_STATE_LABELS[code] ?? code;
}

const ASSET_CLASS_LABELS: Record<string, string> = {
  FIXED_INCOME: "Renda Fixa",
  STOCK: "Ações",
  FII: "FIIs",
  ETF_GLOBAL: "ETFs Globais",
  BDR: "BDRs",
  CRYPTO: "Criptomoedas",
  OTHER: "Outros",
};

export function translateAssetClass(code: string | null | undefined): string {
  if (!code) return "Outros";
  return ASSET_CLASS_LABELS[code] ?? code;
}

const EVENT_TYPE_LABELS: Record<string, string> = {
  DIVIDENDO: "Dividendo",
  DIVIDEND: "Dividendo",
  JCP: "JCP",
  RENDIMENTO: "Rendimento",
  AMORTIZACAO: "Amortização",
  BONIFICACAO: "Bonificação",
};

export function translateEventType(code: string | null | undefined): string {
  if (!code) return "Provento";
  return EVENT_TYPE_LABELS[code.toUpperCase()] ?? code;
}

const MONITOR_KIND_LABELS: Record<string, string> = {
  MACRO: "Indicador macro",
  BUDGET_PERCENT: "Uso do orçamento",
  ASSET_PRICE: "Preço de ativo",
  RSI14: "RSI 14",
};

export function translateMonitorKind(code: string | null | undefined): string {
  if (!code) return "Regra";
  return MONITOR_KIND_LABELS[code] ?? code;
}

const REASON_LABELS: Record<string, string> = {
  ORIGINAL_PURCHASE_ID_NOT_PRESERVED:
    "A fonte não preserva o identificador da compra original, impedindo agrupar parcelas com segurança.",
  CURRENCY_UNVERIFIED: "Moeda de pagamento não comprovada pela origem.",
  FX_UNAVAILABLE: "Conversão para BRL indisponível para a data da transação.",
  NO_ELIGIBLE_AGGREGATE: "Nenhuma competência agregada da carteira está disponível neste escopo.",
  MULTIPLE_PORTFOLIO_SCOPES: "Mais de um escopo de carteira encontrado; requer conciliação.",
  AGGREGATE_PROVENANCE_INVALID: "Proveniência da série agregada não confirmada.",
  POSITION_DATE_INVALID: "Data de referência das posições inválida.",
  POSITION_PROVENANCE_INVALID: "Proveniência dos registros de posição não confirmada.",
  NO_POSITION_OBSERVATIONS: "Nenhuma posição individual registrada até a data de referência.",
  POSITION_VALUES_MISSING: "Parte das posições está sem valor de mercado preenchido.",
  AGGREGATE_POSITION_PERIOD_MISMATCH:
    "A data das posições difere da competência mensal da carteira agregada.",
  SOURCE_EFFECTIVE_DATE_NOT_CERTIFIED: "Data-base das posições ainda não confirmada pela fonte.",
  CUSTODY_NOT_CERTIFIED: "Instituição de custódia ainda não confirmada.",
  NATIVE_AND_PRESENTATION_CURRENCY_NOT_RECONCILED:
    "Moeda original e moeda exibida ainda não conciliadas.",
  POSITION_VALUE_SEMANTICS_NOT_CERTIFIED:
    "Critério de valoração informado pela fonte ainda não confirmado.",
  UNIVERSE_NOT_RECONCILED: "Lista completa de ativos ainda não conciliada.",
  DOCUMENT_TERMS_NOT_ADMITTED: "Termos financeiros ainda não extraídos dos documentos oficiais da CVM.",
  TRADING_CALENDAR_NOT_CERTIFIED: "Calendário de pregão ainda não padronizado para base comum.",
  SOURCE_NOT_ADMITTED: "Fonte de preços ainda não admitida para este instrumento.",
};

export function translateReason(code: string | null | undefined): string {
  if (!code) return "Indisponível";
  return REASON_LABELS[code] ?? code;
}

const IMPORT_SOURCE_LABELS: Record<string, string> = {
  MYPROFIT_ATIVOS: "MyProfit · Ativos",
  MYPROFIT_PROVENTOS: "MyProfit · Proventos",
  MYPROFIT_EVOLUCAO: "MyProfit · Evolução",
  PIERRE: "Pierre Finance",
  PIERRE_TRANSACTIONS: "Pierre Finance · Transações",
};

export function translateImportSource(code: string | null | undefined): string {
  if (!code) return "Origem não informada";
  return IMPORT_SOURCE_LABELS[code.toUpperCase()] ?? code;
}

const IMPORT_STATUS_LABELS: Record<string, string> = {
  CONFIRMED: "Concluída",
  SUCCESS: "Concluída",
  RUNNING: "Aguardando revisão",
  AWAITING_CONFIRMATION: "Aguardando revisão",
  PENDING: "Aguardando revisão",
  PARTIAL: "Confirmação parcial",
  CANCELLED: "Descartada",
  CANCELED: "Descartada",
  REJECTED: "Interrompida",
  FAILED: "Falha técnica",
};

export function translateImportStatus(code: string | null | undefined): string {
  if (!code) return "Desconhecido";
  return IMPORT_STATUS_LABELS[code.toUpperCase()] ?? code;
}

const DIVERGENCE_STATE_LABELS: Record<string, string> = {
  REVIEW_IN_IMPORT: "Revisar na importação",
  NO_CONFLICTS: "Sem conflitos avaliados",
  CONFLICTS_FOUND: "Conflitos detectados",
  NOT_EVALUATED: "Não avaliada",
  PARTIAL_EXCLUDED: "Parcial com divergências mantidas",
};

export function translateDivergenceState(code: string | null | undefined): string {
  if (!code) return "Não avaliada";
  return DIVERGENCE_STATE_LABELS[code.toUpperCase()] ?? code;
}

const CROSS_SOURCE_LABELS: Record<string, string> = {
  NOT_CONTRACTED: "Fontes avaliadas separadamente (sem vinculação automática)",
  CONTRACTED: "Conciliação entre fontes contratada",
};

export function translateCrossSourceMatching(code: string | null | undefined): string {
  if (!code) return "Não contratada";
  return CROSS_SOURCE_LABELS[code.toUpperCase()] ?? code;
}

const BACKUP_STATE_LABELS: Record<string, string> = {
  MANUAL_INVENTORY_AVAILABLE_ON_REQUEST: "Inventário disponível sob consulta",
  NO_CENTRAL_INVENTORY: "Sem inventário central de backups",
  NO_RECOGNIZED_BACKUPS: "Nenhum backup reconhecido",
  AVAILABLE: "Backups disponíveis",
};

export function translateBackupState(code: string | null | undefined): string {
  if (!code) return "Indisponível";
  return BACKUP_STATE_LABELS[code.toUpperCase()] ?? code;
}
