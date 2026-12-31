/**
 * Deterministic, local-only file recognition for Smart Import 01.
 *
 * Design invariants:
 * - Zero network calls, zero AI inference, zero financial authority.
 * - Server remains the final validation authority on every preview/staging request.
 * - Surfaces explicit ambiguity flags whenever date order, decimal separator,
 *   delimiter, or column mapping cannot be proven deterministically.
 * - Recognizes MyProfit patrimonial exports so they are routed to the existing
 *   governed MyProfit workflow (never processed as generic income/expense rows).
 */

export type SmartUniversalFormat = "OFX_XML" | "OFX_SGML" | "CSV_VERSIONED";

export type SmartDocumentKind =
  | "BANK_STATEMENT"
  | "CREDIT_CARD_BILL"
  | "MYPROFIT_EVOLUCAO"
  | "MYPROFIT_PROVENTOS"
  | "MYPROFIT_ATIVOS"
  | "UNKNOWN";

export type SmartAmbiguityCode =
  | "DATE_FORMAT_AMBIGUOUS"
  | "AMOUNT_DECIMAL_AMBIGUOUS"
  | "DELIMITER_AMBIGUOUS"
  | "MISSING_REQUIRED_COLUMNS"
  | "MULTI_ACCOUNT_OFX_DETECTED"
  | "INSTITUTION_OR_ACCOUNT_MISSING"
  | "DOCUMENT_KIND_UNKNOWN";

export interface SmartAmbiguity {
  code: SmartAmbiguityCode;
  message: string;
}

export interface SmartCsvMapping {
  dateColumn: string;
  amountColumn: string;
  descriptionColumn: string;
  fitidColumn: string;
  typeColumn: string;
  currencyColumn: string;
}

export interface SmartCsvDetection {
  delimiter: string;
  decimalSeparator: string;
  thousandsSeparator: string;
  dateFormat: string;
  headers: string[];
  headerFingerprint: string;
  estimatedRows: number;
  mapping: SmartCsvMapping;
  matchedPresetId: string | null;
  matchedPresetLabel: string | null;
}

export interface SmartOfxDetection {
  institutionCode: string | null;
  institutionDisplayName: string | null;
  externalAccountId: string | null;
  accountType: string | null;
  currency: string | null;
  statementStartDate: string | null;
  statementEndDate: string | null;
  estimatedEntries: number;
  multiAccountDetected: boolean;
}

export interface SmartImportAnalysis {
  documentKind: SmartDocumentKind;
  format: SmartUniversalFormat | null;
  encoding: "utf-8" | "cp1252" | "latin-1";
  encodingNote: string | null;
  confidence: "HIGH" | "MEDIUM" | "LOW";
  ambiguities: SmartAmbiguity[];
  ofx: SmartOfxDetection | null;
  csv: SmartCsvDetection | null;
  recommendedRoute: "/governance/imports" | null;
  summaryBadges: string[];
}

export interface SmartCsvPreset {
  id: string;
  label: string;
  backendLayoutId: string;
  delimiter: string;
  decimalSeparator: string;
  thousandsSeparator: string;
  dateFormat: string;
  encoding: "utf-8" | "cp1252" | "latin-1";
  documentKind: "BANK_STATEMENT" | "CREDIT_CARD_BILL";
  matchHeaders: (normalizedHeaders: Set<string>) => boolean;
}

const KNOWN_BR_BANK_NAMES: Record<string, string> = {
  "0001": "Banco do Brasil",
  "1": "Banco do Brasil",
  "0033": "Santander",
  "33": "Santander",
  "0077": "Banco Inter",
  "77": "Banco Inter",
  "0104": "Caixa Econômica",
  "104": "Caixa Econômica",
  "0208": "BTG Pactual",
  "208": "BTG Pactual",
  "0237": "Bradesco",
  "237": "Bradesco",
  "0260": "Nubank",
  "260": "Nubank",
  "0336": "C6 Bank",
  "336": "C6 Bank",
  "0341": "Itaú Unibanco",
  "341": "Itaú Unibanco",
  "0748": "Sicredi",
  "748": "Sicredi",
  "0756": "Sicoob",
  "756": "Sicoob",
};

export function normalizeHeaderToken(raw: string): string {
  return raw
    .replace(/^\uFEFF/, "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function computeHeaderFingerprint(headers: string[], delimiter: string): string {
  const normalized = headers.map(normalizeHeaderToken).join("|");
  // Deterministic non-cryptographic structural fingerprint (only header names + delimiter, zero financial data)
  let h1 = 0x811c9dc5;
  const input = `v1:${delimiter}:${normalized}`;
  for (let i = 0; i < input.length; i += 1) {
    h1 ^= input.charCodeAt(i);
    h1 = Math.imul(h1, 0x01000193);
  }
  return `hdr_${(h1 >>> 0).toString(16).padStart(8, "0")}_${headers.length}`;
}

export const SMART_CSV_PRESETS: SmartCsvPreset[] = [
  {
    id: "preset.nubank.csv.v1",
    label: "Extrato / Fatura CSV (padrão ISO: date, title, amount)",
    backendLayoutId: "finanalytics.csv.generic.v1",
    delimiter: ",",
    decimalSeparator: ".",
    thousandsSeparator: "",
    dateFormat: "%Y-%m-%d",
    encoding: "utf-8",
    documentKind: "CREDIT_CARD_BILL",
    matchHeaders: (h) => h.has("date") && h.has("amount") && (h.has("title") || h.has("description")),
  },
  {
    id: "preset.br.semicolon.v1",
    label: "Extrato bancário BR (ponto e vírgula · DD/MM/AAAA · vírgula decimal)",
    backendLayoutId: "br.bank.semicolon_br.v1",
    delimiter: ";",
    decimalSeparator: ",",
    thousandsSeparator: ".",
    dateFormat: "%d/%m/%Y",
    encoding: "utf-8",
    documentKind: "BANK_STATEMENT",
    matchHeaders: (h) =>
      (h.has("data") || h.has("data lancamento")) &&
      (h.has("valor") || h.has("valor r")) &&
      (h.has("descricao") || h.has("historico") || h.has("lancamento")),
  },
  {
    id: "preset.generic.v1",
    label: "CSV Genérico Mapeado (v1)",
    backendLayoutId: "finanalytics.csv.generic.v1",
    delimiter: ";",
    decimalSeparator: ",",
    thousandsSeparator: "",
    dateFormat: "%d/%m/%Y",
    encoding: "utf-8",
    documentKind: "BANK_STATEMENT",
    matchHeaders: () => false,
  },
];

export function decodeBytesDeterministically(bytes: Uint8Array): {
  text: string;
  encoding: "utf-8" | "cp1252" | "latin-1";
  note: string | null;
} {
  // Check UTF-8 BOM
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    const text = new TextDecoder("utf-8", { fatal: false }).decode(bytes.subarray(3));
    return { text, encoding: "utf-8", note: "UTF-8 (com BOM)" };
  }
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    return { text, encoding: "utf-8", note: null };
  } catch {
    try {
      const text = new TextDecoder("windows-1252", { fatal: false }).decode(bytes);
      return { text, encoding: "cp1252", note: "Codificação Windows-1252 detectada automaticamente" };
    } catch {
      const text = new TextDecoder("iso-8859-1", { fatal: false }).decode(bytes);
      return { text, encoding: "latin-1", note: "Codificação ISO-8859-1 detectada automaticamente" };
    }
  }
}

function parseOfxDateToIso(raw: string | null): string | null {
  if (!raw) return null;
  const m = raw.trim().match(/^(\d{4})(\d{2})(\d{2})/);
  if (!m) return null;
  return `${m[1]}-${m[2]}-${m[3]}`;
}

function analyzeOfxContent(
  text: string,
  encoding: "utf-8" | "cp1252" | "latin-1",
  encodingNote: string | null,
): SmartImportAnalysis {
  const upper = text.toUpperCase();
  const isSgml = upper.includes("OFXHEADER:100") || upper.includes("DATA:OFXSGML");
  const format: SmartUniversalFormat = isSgml ? "OFX_SGML" : "OFX_XML";

  const extractTag = (tag: string): string | null => {
    const match = text.match(new RegExp(`<${tag}>\\s*([^<\\r\\n]+)`, "i"));
    const val = match?.[1]?.trim();
    return val && val.length <= 96 ? val : null;
  };

  const hasBankAcct = /<BANKACCTFROM>/i.test(text);
  const hasCardAcct = /<CCACCTFROM>/i.test(text);
  const stmtBlocks = (text.match(/<(?:STMTRS|CCSTMTRS)>/gi) ?? []).length;
  const acctBlocks = (text.match(/<(?:BANKACCTFROM|CCACCTFROM)>/gi) ?? []).length;
  const multiAccountDetected = stmtBlocks > 1 || acctBlocks > 1 || (hasBankAcct && hasCardAcct);

  const documentKind: SmartDocumentKind = hasCardAcct && !hasBankAcct
    ? "CREDIT_CARD_BILL"
    : "BANK_STATEMENT";

  const fid = extractTag("FID");
  const org = extractTag("ORG");
  const institutionCode = fid ?? org;
  const institutionDisplayName = institutionCode
    ? (KNOWN_BR_BANK_NAMES[institutionCode] ?? (org && org !== institutionCode ? org : null))
    : null;
  const externalAccountId = extractTag("ACCTID");
  const accountType = extractTag("ACCTTYPE") ?? (hasCardAcct ? "CREDITLINE" : null);
  const rawCur = extractTag("CURDEF")?.toUpperCase() ?? null;
  const currency = rawCur && /^[A-Z]{3}$/.test(rawCur) ? rawCur : null;
  const statementStartDate = parseOfxDateToIso(extractTag("DTSTART"));
  const statementEndDate = parseOfxDateToIso(extractTag("DTEND"));
  const estimatedEntries = (text.match(/<STMTTRN>/gi) ?? []).length;

  const ambiguities: SmartAmbiguity[] = [];
  if (multiAccountDetected) {
    ambiguities.push({
      code: "MULTI_ACCOUNT_OFX_DETECTED",
      message:
        "Este arquivo OFX parece conter mais de uma conta ou cartão. Exporte um arquivo separado por conta.",
    });
  }
  if (!institutionCode || !externalAccountId) {
    ambiguities.push({
      code: "INSTITUTION_OR_ACCOUNT_MISSING",
      message:
        "O cabeçalho OFX não informou instituição ou conta completa. Preencha os campos faltantes antes de gerar a prévia.",
    });
  }

  const effectiveEncoding =
    isSgml && /CHARSET\s*:\s*1252/i.test(text) ? "cp1252" : encoding;

  const summaryBadges = [
    documentKind === "CREDIT_CARD_BILL" ? "Fatura de cartão" : "Extrato bancário",
    isSgml ? "OFX SGML (1.x)" : "OFX XML (2.x)",
    institutionDisplayName
      ? `${institutionDisplayName} (${institutionCode})`
      : institutionCode
        ? `Instituição ${institutionCode}`
        : null,
    externalAccountId ? `Conta ${externalAccountId}` : null,
    currency ? `Moeda ${currency}` : null,
  ].filter((x): x is string => Boolean(x));

  return {
    documentKind,
    format,
    encoding: effectiveEncoding,
    encodingNote,
    confidence: ambiguities.length === 0 ? "HIGH" : "MEDIUM",
    ambiguities,
    ofx: {
      institutionCode,
      institutionDisplayName,
      externalAccountId,
      accountType,
      currency,
      statementStartDate,
      statementEndDate,
      estimatedEntries,
      multiAccountDetected,
    },
    csv: null,
    recommendedRoute: null,
    summaryBadges,
  };
}

function splitCsvLine(line: string, delimiter: string): string[] {
  const out: string[] = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === delimiter && !inQuotes) {
      out.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  out.push(cur.trim());
  return out;
}

function detectDelimiter(lines: string[]): { delimiter: string; ambiguous: boolean } {
  const candidates = [";", ",", "\t"];
  const sample = lines.slice(0, 15);
  let best = ";";
  let bestScore = -1;
  let tie = false;

  for (const delim of candidates) {
    const counts = sample.map((line) => splitCsvLine(line, delim).length);
    const headerCount = counts[0] ?? 0;
    if (headerCount < 2) continue;
    const consistentRows = counts.filter((c) => c === headerCount).length;
    const score = consistentRows * 100 + headerCount;
    if (score > bestScore) {
      bestScore = score;
      best = delim;
      tie = false;
    } else if (score === bestScore) {
      tie = true;
    }
  }

  return { delimiter: best, ambiguous: bestScore < 0 || tie };
}

function matchColumnBySynonyms(headers: string[], synonyms: string[]): string {
  const normList = headers.map((h) => ({ raw: h, norm: normalizeHeaderToken(h) }));
  for (const syn of synonyms) {
    const exact = normList.find((item) => item.norm === syn);
    if (exact) return exact.raw;
  }
  for (const syn of synonyms) {
    const partial = normList.find((item) => item.norm.includes(syn));
    if (partial) return partial.raw;
  }
  return "";
}

function detectDatePattern(samples: string[]): { dateFormat: string; ambiguous: boolean } {
  const clean = samples.map((s) => s.trim()).filter(Boolean).slice(0, 30);
  if (clean.length === 0) return { dateFormat: "%d/%m/%Y", ambiguous: true };

  if (clean.every((s) => /^\d{4}-\d{2}-\d{2}/.test(s))) {
    return { dateFormat: "%Y-%m-%d", ambiguous: false };
  }
  if (clean.every((s) => /^\d{4}\/\d{2}\/\d{2}/.test(s))) {
    return { dateFormat: "%Y/%m/%d", ambiguous: false };
  }
  const slashMatches = clean.map((s) => s.match(/^(\d{2})\/(\d{2})\/(\d{4})$/)).filter(Boolean) as RegExpMatchArray[];
  if (slashMatches.length === clean.length) {
    const provesDayFirst = slashMatches.some((m) => Number(m[1]) > 12);
    const provesMonthFirst = slashMatches.some((m) => Number(m[2]) > 12);
    if (provesDayFirst && !provesMonthFirst) {
      return { dateFormat: "%d/%m/%Y", ambiguous: false };
    }
    // All dates have both day & month <= 12 -> explicitly flag ambiguity instead of silently guessing
    return { dateFormat: "%d/%m/%Y", ambiguous: true };
  }
  const dashMatches = clean.map((s) => s.match(/^(\d{2})-(\d{2})-(\d{4})$/)).filter(Boolean) as RegExpMatchArray[];
  if (dashMatches.length === clean.length) {
    const provesDayFirst = dashMatches.some((m) => Number(m[1]) > 12);
    return { dateFormat: "%d-%m-%Y", ambiguous: !provesDayFirst };
  }
  return { dateFormat: "%d/%m/%Y", ambiguous: true };
}

function detectAmountSeparators(samples: string[]): {
  decimalSeparator: string;
  thousandsSeparator: string;
  ambiguous: boolean;
} {
  const clean = samples
    .map((s) => s.replace(/R\$|BRL|USD|EUR|\s+/gi, "").trim())
    .filter((s) => s.length > 0 && /^-?[\d.,]+$/.test(s))
    .slice(0, 30);

  if (clean.length === 0) {
    return { decimalSeparator: ",", thousandsSeparator: "", ambiguous: true };
  }

  let hasBrBoth = false; // 1.234,56
  let hasUsBoth = false; // 1,234.56
  let hasCommaTwo = false; // 123,45
  let hasDotTwo = false; // 123.45
  let hasAmbiguousThree = false; // 1,234 or 1.234 alone

  for (const val of clean) {
    if (/^-?\d{1,3}(\.\d{3})+,\d{1,2}$/.test(val)) hasBrBoth = true;
    else if (/^-?\d{1,3}(,\d{3})+\.\d{1,2}$/.test(val)) hasUsBoth = true;
    else if (/^-?\d+,\d{1,2}$/.test(val)) hasCommaTwo = true;
    else if (/^-?\d+\.\d{1,2}$/.test(val)) hasDotTwo = true;
    else if (/^-?\d{1,3}[.,]\d{3}$/.test(val)) hasAmbiguousThree = true;
  }

  if (hasBrBoth && !hasUsBoth && !hasDotTwo) {
    return { decimalSeparator: ",", thousandsSeparator: ".", ambiguous: false };
  }
  if (hasUsBoth && !hasBrBoth && !hasCommaTwo) {
    return { decimalSeparator: ".", thousandsSeparator: ",", ambiguous: false };
  }
  if (hasCommaTwo && !hasDotTwo && !hasUsBoth) {
    return { decimalSeparator: ",", thousandsSeparator: "", ambiguous: false };
  }
  if (hasDotTwo && !hasCommaTwo && !hasBrBoth) {
    return { decimalSeparator: ".", thousandsSeparator: "", ambiguous: false };
  }
  if (hasAmbiguousThree) {
    return { decimalSeparator: ",", thousandsSeparator: ".", ambiguous: true };
  }
  return { decimalSeparator: ",", thousandsSeparator: "", ambiguous: true };
}

function detectMyProfitDocumentKind(normHeaders: Set<string>): SmartDocumentKind | null {
  // MyProfit Evolução: Data;Patrimônio
  if (normHeaders.has("data") && normHeaders.has("patrimonio") && normHeaders.size <= 4) {
    return "MYPROFIT_EVOLUCAO";
  }
  // MyProfit Proventos: Ativo, Recebido, Tipo, Data pgto., Data COM, Valor por cota, Cotas
  if (
    normHeaders.has("ativo") &&
    normHeaders.has("recebido") &&
    (normHeaders.has("data pgto") || normHeaders.has("data com") || normHeaders.has("valor por cota"))
  ) {
    return "MYPROFIT_PROVENTOS";
  }
  // MyProfit Ativos: Ativo, Quantidade / Preço médio / Posição / Saldo
  if (
    normHeaders.has("ativo") &&
    (normHeaders.has("quantidade") || normHeaders.has("preco medio") || normHeaders.has("cotas")) &&
    !normHeaders.has("recebido")
  ) {
    return "MYPROFIT_ATIVOS";
  }
  return null;
}

function analyzeCsvContent(
  text: string,
  encoding: "utf-8" | "cp1252" | "latin-1",
  encodingNote: string | null,
): SmartImportAnalysis {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0);

  if (lines.length === 0) {
    return {
      documentKind: "UNKNOWN",
      format: "CSV_VERSIONED",
      encoding,
      encodingNote,
      confidence: "LOW",
      ambiguities: [
        {
          code: "DOCUMENT_KIND_UNKNOWN",
          message: "O arquivo CSV está vazio ou não possui cabeçalho legível.",
        },
      ],
      ofx: null,
      csv: null,
      recommendedRoute: null,
      summaryBadges: ["CSV vazio ou inválido"],
    };
  }

  const { delimiter, ambiguous: delimAmbiguous } = detectDelimiter(lines);
  const headers = splitCsvLine(lines[0], delimiter);
  const normHeaderSet = new Set(headers.map(normalizeHeaderToken));

  // P3: Smart routing for MyProfit patrimonial files (NEVER apply generic income/expense logic)
  const myProfitKind = detectMyProfitDocumentKind(normHeaderSet);
  if (myProfitKind) {
    const labelMap: Record<string, string> = {
      MYPROFIT_EVOLUCAO: "MyProfit · Evolução patrimonial",
      MYPROFIT_PROVENTOS: "MyProfit · Proventos",
      MYPROFIT_ATIVOS: "MyProfit · Posições / Ativos",
    };
    return {
      documentKind: myProfitKind,
      format: "CSV_VERSIONED",
      encoding,
      encodingNote,
      confidence: "HIGH",
      ambiguities: [],
      ofx: null,
      csv: null,
      recommendedRoute: "/governance/imports",
      summaryBadges: [labelMap[myProfitKind], "Fluxo patrimonial dedicado"],
    };
  }

  const dataRows = lines.slice(1, 31).map((line) => splitCsvLine(line, delimiter));
  const dateColumn = matchColumnBySynonyms(headers, [
    "data",
    "date",
    "data lancamento",
    "data movimento",
    "data compra",
    "dt",
    "transaction date",
    "posted date",
  ]);
  const amountColumn = matchColumnBySynonyms(headers, [
    "valor",
    "amount",
    "valor r",
    "valor brl",
    "quantia",
    "total",
  ]);
  const descriptionColumn = matchColumnBySynonyms(headers, [
    "descricao",
    "historico",
    "lancamento",
    "estabelecimento",
    "titulo",
    "title",
    "description",
    "memo",
    "detalhes",
  ]);
  const fitidColumn = matchColumnBySynonyms(headers, [
    "fitid",
    "identificador",
    "id",
    "codigo",
    "nsu",
    "documento",
    "referencia",
  ]);
  const typeColumn = matchColumnBySynonyms(headers, [
    "tipo",
    "natureza",
    "operacao",
    "type",
    "d c",
  ]);
  const currencyColumn = matchColumnBySynonyms(headers, ["moeda", "currency", "divisa"]);

  const dateIdx = dateColumn ? headers.indexOf(dateColumn) : -1;
  const amountIdx = amountColumn ? headers.indexOf(amountColumn) : -1;

  const dateSamples = dateIdx >= 0 ? dataRows.map((r) => r[dateIdx] ?? "") : [];
  const amountSamples = amountIdx >= 0 ? dataRows.map((r) => r[amountIdx] ?? "") : [];

  const { dateFormat, ambiguous: dateAmbiguous } = detectDatePattern(dateSamples);
  const { decimalSeparator, thousandsSeparator, ambiguous: amountAmbiguous } =
    detectAmountSeparators(amountSamples);

  const matchedPreset = SMART_CSV_PRESETS.find((p) => p.matchHeaders(normHeaderSet)) ?? null;
  const isCardHint =
    matchedPreset?.documentKind === "CREDIT_CARD_BILL" ||
    normHeaderSet.has("fatura") ||
    normHeaderSet.has("cartao") ||
    normHeaderSet.has("parcela");

  const documentKind: SmartDocumentKind =
    dateColumn && amountColumn && descriptionColumn
      ? isCardHint
        ? "CREDIT_CARD_BILL"
        : "BANK_STATEMENT"
      : "UNKNOWN";

  const ambiguities: SmartAmbiguity[] = [];
  if (delimAmbiguous) {
    ambiguities.push({
      code: "DELIMITER_AMBIGUOUS",
      message: "Não foi possível confirmar o delimitador do CSV com certeza. Revise nas configurações avançadas.",
    });
  }
  if (!dateColumn || !amountColumn || !descriptionColumn) {
    ambiguities.push({
      code: "MISSING_REQUIRED_COLUMNS",
      message:
        "Não reconhecemos automaticamente todas as colunas obrigatórias (data, valor e descrição). Ajuste o mapeamento abaixo.",
    });
  }
  if (dateColumn && dateAmbiguous) {
    ambiguities.push({
      code: "DATE_FORMAT_AMBIGUOUS",
      message:
        "As datas da amostra podem ser DD/MM/AAAA ou MM/DD/AAAA. Confirme o formato de data correto.",
    });
  }
  if (amountColumn && amountAmbiguous) {
    ambiguities.push({
      code: "AMOUNT_DECIMAL_AMBIGUOUS",
      message:
        "O separador decimal dos valores está ambíguo na amostra. Confirme se o arquivo usa vírgula ou ponto para centavos.",
    });
  }

  const delimLabel = delimiter === ";" ? "ponto e vírgula" : delimiter === "," ? "vírgula" : "TAB";
  const summaryBadges = [
    documentKind === "CREDIT_CARD_BILL"
      ? "Fatura de cartão (CSV)"
      : documentKind === "BANK_STATEMENT"
        ? "Extrato bancário (CSV)"
        : "CSV · tipo a confirmar",
    `${headers.length} colunas · ${Math.max(0, lines.length - 1)} linhas`,
    `Separador: ${delimLabel}`,
    `Decimal: ${decimalSeparator === "," ? "vírgula (,)" : "ponto (.)"}`,
  ];

  return {
    documentKind,
    format: "CSV_VERSIONED",
    encoding,
    encodingNote,
    confidence: ambiguities.length === 0 ? "HIGH" : documentKind === "UNKNOWN" ? "LOW" : "MEDIUM",
    ambiguities,
    ofx: null,
    csv: {
      delimiter,
      decimalSeparator,
      thousandsSeparator,
      dateFormat,
      headers,
      headerFingerprint: computeHeaderFingerprint(headers, delimiter),
      estimatedRows: Math.max(0, lines.length - 1),
      mapping: {
        dateColumn,
        amountColumn,
        descriptionColumn,
        fitidColumn,
        typeColumn,
        currencyColumn,
      },
      matchedPresetId: matchedPreset?.backendLayoutId ?? "finanalytics.csv.generic.v1",
      matchedPresetLabel: matchedPreset?.label ?? null,
    },
    recommendedRoute: null,
    summaryBadges,
  };
}

/**
 * Analyze a locally selected file (OFX XML, OFX SGML, CSV, or MyProfit export)
 * deterministically from its raw bytes.
 */
export function analyzeSmartImportBytes(
  bytes: Uint8Array,
  fileName: string,
): SmartImportAnalysis {
  if (bytes.length === 0) {
    return {
      documentKind: "UNKNOWN",
      format: null,
      encoding: "utf-8",
      encodingNote: null,
      confidence: "LOW",
      ambiguities: [
        { code: "DOCUMENT_KIND_UNKNOWN", message: "O arquivo selecionado está vazio." },
      ],
      ofx: null,
      csv: null,
      recommendedRoute: null,
      summaryBadges: ["Arquivo vazio"],
    };
  }

  const { text, encoding, note } = decodeBytesDeterministically(bytes);
  const headUpper = text.slice(0, 2048).toUpperCase();
  const lowerName = fileName.toLowerCase();

  if (
    headUpper.includes("OFXHEADER:100") ||
    headUpper.includes("DATA:OFXSGML") ||
    headUpper.includes("<OFX") ||
    (headUpper.includes("<?XML") && headUpper.includes("OFX"))
  ) {
    return analyzeOfxContent(text, encoding, note);
  }

  if (lowerName.endsWith(".csv") || lowerName.endsWith(".txt") || text.includes(";") || text.includes(",")) {
    return analyzeCsvContent(text, encoding, note);
  }

  return {
    documentKind: "UNKNOWN",
    format: null,
    encoding,
    encodingNote: note,
    confidence: "LOW",
    ambiguities: [
      {
        code: "DOCUMENT_KIND_UNKNOWN",
        message:
          "Não foi possível reconhecer o tipo deste arquivo automaticamente. Selecione o formato manualmente nas configurações avançadas.",
      },
    ],
    ofx: null,
    csv: null,
    recommendedRoute: null,
    summaryBadges: ["Formato não reconhecido"],
  };
}

export async function analyzeSmartImportFile(file: File): Promise<SmartImportAnalysis> {
  // Read at most the first 64 KiB locally in the browser for fast, bounded deterministic detection
  const slice = file.slice(0, 65536);
  let bytes: Uint8Array;
  if (typeof slice.arrayBuffer === "function") {
    bytes = new Uint8Array(await slice.arrayBuffer());
  } else if (typeof slice.text === "function") {
    bytes = new TextEncoder().encode(await slice.text());
  } else {
    bytes = new Uint8Array(0);
  }
  return analyzeSmartImportBytes(bytes, file.name);
}
