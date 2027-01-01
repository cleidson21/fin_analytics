"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookmarkCheck,
  CheckCircle2,
  ChevronDown,
  FileSpreadsheet,
  FileUp,
  Layers,
  Loader2,
  Lock,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";

import {
  DataHubConflictAndConfirmSection,
  DataHubLinksPanel,
  DataHubRunsHistoryPanel,
  type DataHubAccountLink,
  type DataHubConfirmationReadiness,
  type DataHubConfirmationResult,
  type DataHubDecisionRecord,
  type DataHubRunSummary,
} from "./DataHubGovernancePanels";
import { DataHubReconciliationPanel } from "./DataHubReconciliationPanel";

import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDecimal } from "@/lib/formatters";
import {
  analyzeSmartImportFile,
  type SmartDocumentKind,
  type SmartImportAnalysis,
  type SmartUniversalFormat,
} from "@/lib/smartImportDetector";
import {
  deleteSavedCsvLayout,
  findSavedCsvLayout,
  saveApprovedCsvLayout,
  type SavedCsvLayoutRecord,
} from "@/lib/smartImportLayoutMemory";
import { cn } from "@/lib/utils";

type UniversalFormatId = SmartUniversalFormat;

interface CsvLayoutOption {
  layout_id: string;
  version: string;
  label: string;
  description: string;
  delimiter: string;
  decimal_separator: string;
  thousands_separator: string | null;
  date_format: string;
  encoding: string;
  default_mapping: {
    date_column: string;
    amount_column: string;
    description_column: string;
    fitid_column: string | null;
    type_column: string | null;
    currency_column: string | null;
  };
}

interface CanonicalAccountOption {
  account_id: string;
  name: string;
  provider: string;
  account_type: string;
  currency_code: string;
  is_active: boolean;
}

interface DataHubCapabilities {
  contract: string;
  formats: Array<{
    id: UniversalFormatId;
    label: string;
    description: string;
    extensions: string[];
  }>;
  csv_layouts: CsvLayoutOption[];
  admitted_options: {
    delimiters: string[];
    decimal_separators: string[];
    date_formats: string[];
    encodings: string[];
  };
  security_limits: {
    max_file_bytes: number;
    max_rows: number;
    max_xml_depth: number;
  };
  authorization_boundary: {
    scope_boundary: string;
    reuses_pierre_certificate: boolean;
    reuses_wealth_d3_certificate: boolean;
    confirmation_enabled: boolean;
    confirmation_reason_code: string;
    document_proves_ownership: boolean;
    generative_ai_used: boolean;
  };
  canonical_accounts: CanonicalAccountOption[];
}

interface CsvInspectResponse {
  document_sha256: string;
  byte_size: number;
  encoding_used: string;
  delimiter: string;
  columns: string[];
  data_row_count: number;
  formula_cells_flagged: number;
}

interface PreviewEffectItem {
  row_number: number;
  effect: string;
  source_namespace?: string;
  reason_code: string | null;
  secondary_flags: string[];
  identity_key: string[] | null;
  institution_code: string;
  external_account_id: string;
  fitid: string | null;
  effective_date: string;
  competence_month: string;
  currency: string;
  entry_type: string;
  amount: string;
  description: string;
  formula_injection_flagged: boolean;
  matched_reference: string | null;
  prior_comparison: {
    origin: string;
    row_number?: number;
    record_id?: string;
    effective_date: string;
    amount: string;
    currency: string;
    description?: string;
    provider?: string;
  } | null;
  row_fingerprint: string;
  active_decision?: DataHubDecisionRecord | null;
}

interface InvalidRowItem {
  row_number: number;
  effect: string;
  error_code: string;
  field_name: string | null;
}

interface UniversalPreviewResponse {
  contract: string;
  evaluated_at: string;
  idempotency_key: string;
  preview_digest: string;
  document: {
    file_format: UniversalFormatId;
    parser_id: string;
    parser_version: string;
    document_sha256: string;
    byte_size: number;
    encoding_used: string;
    layout_id: string | null;
    total_rows_seen: number;
    valid_rows_parsed: number;
    invalid_rows_count: number;
    formula_warnings_count: number;
  };
  source_identity: {
    institution_code: string;
    external_account_id: string;
    declared_currency: string;
    document_institution: string | null;
    document_account_id: string | null;
    document_account_type: string | null;
    document_currency: string | null;
    statement_start_date: string | null;
    statement_end_date: string | null;
    ownership_proven: boolean;
  };
  authorization: {
    scope_boundary: string;
    reuses_pierre_certificate: boolean;
    reuses_wealth_d3_certificate: boolean;
    ownership_declaration_acknowledged: boolean;
    document_proves_ownership: boolean;
    confirmation_enabled: boolean;
    link_state: string;
    linked_canonical_account: {
      account_id: string;
      name: string;
      provider: string;
      account_type: string;
      currency_code: string;
    } | null;
    limits_notice: string;
  };
  coverage: {
    state: string;
    gaps: string[];
    baseline_compared: boolean;
    cross_account_fitid_collisions: number;
    installment_grouping_inferred: boolean;
    auto_deduplication_applied: boolean;
    generative_ai_used: boolean;
  };
  summary: Record<string, number>;
  observed_totals?: {
    authority: string;
    in_certified_ledger: boolean;
    used_by_budget_or_balance_engines: boolean;
    total_entries: number;
    inflow_count: number;
    outflow_count: number;
    inflow_total: string | null;
    outflow_total: string | null;
    net_total: string | null;
    currency: string | null;
    mixed_currencies: boolean;
    observed_currencies: string[];
    earliest_entry_date: string | null;
    latest_entry_date: string | null;
  };
  items: PreviewEffectItem[];
  divergences: PreviewEffectItem[];
  invalid_rows: InvalidRowItem[];
  confirmation_contract: {
    enabled: boolean;
    status: string;
    reason_code: string | null;
    expected_revision?: number;
    expected_preview_digest: string;
    requires_separate_authorization: boolean;
    financial_writes_performed: number;
  };
  // Optional staged-run fields (Data Hub 01.2.1)
  run_id?: string;
  run_state?: string;
  revision?: number;
  account_link?: DataHubAccountLink | null;
  decision_history?: DataHubDecisionRecord[];
  confirmation_readiness?: DataHubConfirmationReadiness;
  confirmation_result?: DataHubConfirmationResult | null;
}

const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;

const EFFECT_META: Record<string, { label: string; tone: StatusTone }> = {
  NEW_ENTRY: { label: "Novo lançamento", tone: "positive" },
  EXACT_DUPLICATE: { label: "Duplicata exata", tone: "neutral" },
  PROBABLE_DUPLICATE: { label: "Provável duplicidade", tone: "warning" },
  IDENTITY_DIVERGENCE: { label: "Divergência de identidade", tone: "negative" },
  AMOUNT_DIVERGENCE: { label: "Divergência de valor", tone: "negative" },
  DATE_DIVERGENCE: { label: "Divergência de data", tone: "negative" },
  UNLINKED_ACCOUNT: { label: "Conta não vinculada", tone: "warning" },
  INCOMPATIBLE_CURRENCY: { label: "Moeda incompatível", tone: "negative" },
  INVALID_ROW: { label: "Linha inválida", tone: "negative" },
  INCOMPLETE_COVERAGE: { label: "Cobertura incompleta", tone: "warning" },
};

const COVERAGE_GAP_LABELS: Record<string, string> = {
  UNLINKED_CANONICAL_ACCOUNT: "Conta canônica não vinculada (sem comparação contra ledger existente)",
  STATEMENT_PERIOD_BOUNDS_MISSING: "Extrato sem data inicial/final declarada (DTSTART/DTEND)",
  STATEMENT_PERIOD_INVALID: "Intervalo de datas do extrato inválido",
  DOCUMENT_ACCOUNT_ID_MISSING: "Arquivo sem identificador interno de conta (ACCTID)",
  MISSING_FITID_IN_ROWS: "Há linhas sem FITID ou identificador estável",
  INVALID_ROWS_PRESENT: "Há linhas inválidas rejeitadas na análise",
  CSV_NO_STATEMENT_HEADER_PERIOD: "CSV não possui cabeçalho oficial de período do extrato",
  OFX_SGML_LEGACY_PARSER: "Analisado pelo parser estrutural de OFX SGML legado (1.x)",
  CROSS_ACCOUNT_FITID_COLLISION: "FITID já existente em outra conta canônica do titular",
  CROSS_ACCOUNT_IDENTITY_CONFLICT:
    "Mesma identidade composta (fonte, instituição, conta externa e FITID) já vinculada a outra conta canônica",
};

const DATA_HUB_ERROR_MESSAGES: Record<string, string> = {
  DATA_HUB_FILE_EMPTY: "O arquivo enviado está vazio. Exporte o extrato novamente e tente outra vez.",
  DATA_HUB_FILE_TOO_LARGE:
    "O arquivo excede o limite de 2 MiB permitido nesta etapa. Tente exportar um período menor.",
  DATA_HUB_TOO_MANY_ROWS:
    "O arquivo ultrapassa o limite de 5.000 lançamentos por análise. Divida a exportação em períodos menores.",
  DATA_HUB_ENCODING_UNSUPPORTED:
    "A codificação de caracteres do arquivo não pôde ser lida. Em Configurações avançadas, tente UTF-8 ou Windows-1252.",
  DATA_HUB_UNEXPECTED_CONTENT:
    "O conteúdo do arquivo não corresponde a um extrato OFX ou CSV válido e foi recusado por segurança.",
  DATA_HUB_TRUNCATED_FILE:
    "O arquivo parece incompleto ou cortado. Faça uma nova exportação na instituição.",
  DATA_HUB_XML_UNSAFE_DECLARATION:
    "Arquivo XML recusado pela validação de segurança por conter declarações externas não permitidas.",
  DATA_HUB_XML_DEPTH_EXCEEDED: "O arquivo XML tem estrutura mais complexa que o limite permitido.",
  DATA_HUB_XML_NODE_LIMIT_EXCEEDED:
    "O arquivo XML possui mais elementos que o limite permitido por análise.",
  DATA_HUB_INVALID_OFX_XML:
    "Não foi possível ler este arquivo como OFX XML (2.x). Em Configurações avançadas, tente selecionar OFX SGML legado (1.x).",
  DATA_HUB_INVALID_OFX_SGML:
    "Não foi possível ler este arquivo como OFX SGML legado (1.x). Em Configurações avançadas, tente OFX XML (2.x) ou exporte novamente.",
  DATA_HUB_MULTI_ACCOUNT_OFX_UNSUPPORTED:
    "Este arquivo OFX reúne mais de uma conta ou cartão. Exporte um arquivo separado para cada conta.",
  DATA_HUB_FORMAT_MISMATCH:
    "O conteúdo do arquivo não corresponde ao formato configurado. Revise em Configurações avançadas.",
  DATA_HUB_SOURCE_SCOPE_REQUIRED:
    "Preencha a instituição, a conta externa e a moeda (ex.: BRL) antes de gerar a prévia.",
  DATA_HUB_INSTITUTION_SCOPE_MISMATCH:
    "A instituição informada não coincide com o código encontrado dentro do arquivo OFX.",
  DATA_HUB_ACCOUNT_SCOPE_MISMATCH:
    "A conta externa informada não coincide com a conta (ACCTID) encontrada dentro do arquivo OFX.",
  DATA_HUB_CURRENCY_SCOPE_MISMATCH:
    "A moeda informada não coincide com a moeda do arquivo ou da conta selecionada.",
  DATA_HUB_INVALID_CSV:
    "Não foi possível identificar a estrutura de colunas deste CSV. Revise o delimitador em Configurações avançadas.",
  DATA_HUB_DUPLICATE_CSV_HEADERS:
    "O CSV possui nomes de colunas repetidos ou ambíguos. Renomeie as colunas duplicadas antes de importar.",
  DATA_HUB_AMBIGUOUS_CSV_LAYOUT:
    "Configuração CSV incompatível: delimitador, separador decimal e separador de milhar precisam ser diferentes.",
  DATA_HUB_UNKNOWN_CSV_LAYOUT: "Layout de CSV selecionado não é reconhecido.",
  DATA_HUB_CSV_COLUMNS_MISSING:
    "Uma ou mais colunas obrigatórias (data, valor ou descrição) não foram encontradas no CSV. Abra Configurações avançadas para ajustar o mapeamento.",
  DATA_HUB_IDENTIFIER_TOO_LONG:
    "Há um identificador de lançamento (FITID) maior que o limite suportado (255 caracteres).",
  DATA_HUB_DATE_LAYOUT_UNSUPPORTED:
    "O formato de data escolhido não corresponde às datas do arquivo.",
  DATA_HUB_OWNERSHIP_DECLARATION_REQUIRED:
    "Marque a declaração de exportação voluntária antes de continuar.",
  DATA_HUB_ACCOUNT_OWNER_MISMATCH: "A conta selecionada não pertence ao titular desta sessão.",
  DATA_HUB_ACCOUNT_NOT_FOUND: "Conta selecionada não encontrada.",
  DATA_HUB_OWNER_SCOPE_DENIED: "Sessão sem autorização para acessar os dados deste titular.",
  DATA_HUB_CONFIRMATION_NOT_AUTHORIZED:
    "Gravação desativada neste ambiente: a importação universal está liberada apenas para prévia.",
  DATA_HUB_SCHEMA_PENDING:
    "Persistência governada aguardando aplicação autorizada da migration Data Hub.",
  DATA_HUB_LINK_NOT_FOUND: "Vínculo autorizado não encontrado.",
  DATA_HUB_LINK_CONFLICT: "Já existe um vínculo ativo para esta instituição e conta externa.",
  DATA_HUB_AUTHORIZATION_REVOKED_OR_EXPIRED:
    "Este vínculo foi revogado ou expirou. Crie um novo vínculo se desejar continuar.",
  DATA_HUB_CONFIRM_CAPABILITY_REQUIRED:
    "Este vínculo permite apenas prévia e não possui permissão de confirmação.",
  DATA_HUB_RUN_NOT_FOUND: "Execução de revisão não encontrada.",
  DATA_HUB_REVISION_STALE:
    "Esta revisão foi atualizada em outra ação. Recarregue os dados antes de continuar.",
  DATA_HUB_LINK_REVISION_STALE:
    "O vínculo da conta mudou após o carregamento do arquivo. Gere uma nova revisão.",
  DATA_HUB_PREVIEW_STALE:
    "Os registros da conta mudaram desde a última análise. Gere a prévia novamente para atualizar a comparação.",
  DATA_HUB_IDEMPOTENCY_CONFLICT:
    "Esta confirmação já foi registrada anteriormente com outro conteúdo. Recarregue a execução antes de tentar novamente.",
  DATA_HUB_DECISIONS_INCOMPLETE:
    "Resolva todas as prováveis duplicidades e divergências antes de confirmar.",
  DATA_HUB_DIVERGENCE_OVERWRITE_FORBIDDEN:
    "Divergências não substituem registros já existentes. Escolha manter o registro atual ou ignorar a linha do arquivo.",
  DATA_HUB_BLOCKING_ERRORS_PRESENT:
    "Existem linhas inválidas, moeda incompatível ou conta não vinculada impedindo a confirmação.",
  DATA_HUB_AMOUNT_PRECISION_UNSUPPORTED:
    "Há valores com mais de 2 casas decimais. Ajuste o formato numérico do arquivo para centavos (2 casas).",
  DATA_HUB_CONFIRMATION_ACK_REQUIRED:
    "Marque a confirmação explícita do titular antes de prosseguir.",
  DATA_HUB_DECISION_INVALID:
    "Decisão inválida ou justificativa curta demais (informe ao menos 3 caracteres).",
};

const REASON_LABELS: Record<string, string> = {
  ELIGIBLE_NEW_ENTRY_PREVIEW: "Sem correspondência nos registros atuais",
  EXACT_DUPLICATE_EXISTING: "Mesma origem, conta, identificador, data e valor já registrados",
  EXACT_DUPLICATE_IN_FILE: "Linha repetida dentro do próprio arquivo",
  CROSS_PROVIDER_PROBABLE_DUPLICATE:
    "Coincidência com registro de outra origem (revisão manual necessária)",
  PROBABLE_DUPLICATE_EXISTING_DISTINCT_FITID:
    "Mesma data, valor e descrição com outro identificador",
  PROBABLE_DUPLICATE_IN_FILE_DISTINCT_FITID: "Possível duplicidade dentro do próprio arquivo",
  NO_FITID_PROBABLE_DUPLICATE_EXISTING:
    "Sem identificador (FITID) e com coincidência em registro existente",
  NO_FITID_PROBABLE_DUPLICATE_IN_FILE: "Sem identificador (FITID) e repetido no arquivo",
  AMOUNT_DIVERGENCE_EXISTING: "Mesmo identificador com valor diferente do registro existente",
  DATE_DIVERGENCE_EXISTING: "Mesmo identificador com data diferente do registro existente",
  MULTI_FIELD_IDENTITY_DIVERGENCE_EXISTING:
    "Mesmo identificador com data e valor diferentes",
  CURRENCY_MISMATCH_WITH_SCOPE_OR_ACCOUNT:
    "Moeda da linha difere da moeda declarada ou da conta",
  CANONICAL_ACCOUNT_NOT_LINKED:
    "Selecione uma conta canônica para comparar com registros existentes",
  MISSING_FITID_REQUIRES_EXPLICIT_REVIEW:
    "Linha sem identificador estável (FITID); exige revisão explícita",
};

const INVALID_ROW_ERROR_LABELS: Record<string, string> = {
  INVALID_DATE: "Data inválida ou fora do formato configurado",
  INVALID_AMOUNT: "Valor numérico inválido",
  INVALID_CURRENCY: "Código de moeda inválido",
  MISSING_REQUIRED_FIELD: "Campo obrigatório vazio",
  IDENTIFIER_TOO_LONG: "Identificador (FITID) acima de 255 caracteres",
};

const MYPROFIT_KIND_META: Record<
  "MYPROFIT_EVOLUCAO" | "MYPROFIT_PROVENTOS" | "MYPROFIT_ATIVOS",
  { title: string; description: string }
> = {
  MYPROFIT_EVOLUCAO: {
    title: "Planilha de Evolução Patrimonial (MyProfit)",
    description:
      "Este arquivo contém série histórica patrimonial do MyProfit e deve seguir a revisão dedicada de competências (D1/D7), sem ser interpretado como receitas ou despesas.",
  },
  MYPROFIT_PROVENTOS: {
    title: "Planilha de Proventos (MyProfit)",
    description:
      "Este arquivo contém pagamentos de proventos do MyProfit e deve seguir o fluxo patrimonial governado, preservando ativo, data de pagamento e histórico de dividendos.",
  },
  MYPROFIT_ATIVOS: {
    title: "Planilha de Posições e Ativos (MyProfit)",
    description:
      "Este arquivo contém posições de carteira do MyProfit e deve seguir o fluxo patrimonial governado, sem passar pelo importador genérico de extratos.",
  },
};

function formatOriginBadge(namespace?: string | null, fallbackFormat?: UniversalFormatId): string {
  const ns = (namespace ?? "").trim().toUpperCase();
  if (ns === "PIERRE") return "Pierre · ledger certificado";
  if (ns === "OFX" || ns === "DATA_HUB_OFX") return "OFX · observado";
  if (ns === "CSV" || ns === "DATA_HUB_CSV") return "CSV · observado";
  if (ns) return `${ns} · observado`;
  if (fallbackFormat === "CSV_VERSIONED") return "CSV · observado";
  return "OFX · observado";
}

function formatPriorOrigin(origin: string, provider?: string, rowNumber?: number): string {
  if (origin === "IN_FILE") {
    return rowNumber ? `Mesmo arquivo (linha #${rowNumber})` : "Mesmo arquivo";
  }
  const p = (provider ?? "").trim().toUpperCase();
  if (p === "PIERRE") return "Ledger certificado (Pierre)";
  if (p === "OFX" || p === "DATA_HUB_OFX") return "Registro observado (OFX)";
  if (p === "CSV" || p === "DATA_HUB_CSV") return "Registro observado (CSV)";
  return "Registro existente";
}

function translateDataHubError(err: unknown): string {
  if (err instanceof APIRequestError) {
    if (err.code && DATA_HUB_ERROR_MESSAGES[err.code]) {
      return DATA_HUB_ERROR_MESSAGES[err.code];
    }
    if (err.status === 413) return DATA_HUB_ERROR_MESSAGES.DATA_HUB_FILE_TOO_LARGE;
    if (err.status === 401) return "Sessão expirada. Entre novamente para continuar.";
    if (err.status === 403) return "Acesso negado pela fronteira de autorização do Data Hub 01.";
  }
  return "Não foi possível processar a prévia do arquivo com segurança.";
}

function formatMoneyAmount(amount: string, currency: string): string {
  const formatted = formatBrDecimal(amount);
  if (currency.toUpperCase() === "BRL") return `R$ ${formatted}`;
  return `${formatted} ${currency.toUpperCase()}`;
}

export default function UniversalImportHubPage() {
  const { user, token, isLoading: authLoading } = useAuth();
  const [workspaceTab, setWorkspaceTab] = useState<string>("preview");
  const [capabilities, setCapabilities] = useState<DataHubCapabilities | null>(null);
  const [capError, setCapError] = useState<string | null>(null);
  const [capLoading, setCapLoading] = useState(true);

  // Data Hub 01.2.1 governed links & runs history state
  const [accountLinks, setAccountLinks] = useState<DataHubAccountLink[]>([]);
  const [runsHistory, setRunsHistory] = useState<DataHubRunSummary[]>([]);
  const [selectedLinkId, setSelectedLinkId] = useState<string>("");
  const [schemaPending, setSchemaPending] = useState(false);
  const [linksLoading, setLinksLoading] = useState(false);
  const [runsLoading, setRunsLoading] = useState(false);
  const [stagedRunPreview, setStagedRunPreview] = useState<UniversalPreviewResponse | null>(null);
  const [stagingBusy, setStagingBusy] = useState(false);

  // Smart Import 01 state: local deterministic analysis, layout memory & expandable advanced panel
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [localAnalysis, setLocalAnalysis] = useState<SmartImportAnalysis | null>(null);
  const [analyzingLocal, setAnalyzingLocal] = useState(false);
  const [manualDocumentKind, setManualDocumentKind] = useState<SmartDocumentKind | null>(null);
  const [appliedSavedLayout, setAppliedSavedLayout] = useState<SavedCsvLayoutRecord | null>(null);
  const [layoutSavedNotice, setLayoutSavedNotice] = useState<string | null>(null);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  // Format & source scope state (auto-filled by Smart Import, editable in Step 2 or Advanced)
  const [fileFormat, setFileFormat] = useState<UniversalFormatId>("OFX_XML");
  const [institutionCode, setInstitutionCode] = useState("");
  const [externalAccountId, setExternalAccountId] = useState("");
  const [declaredCurrency, setDeclaredCurrency] = useState("BRL");
  const [canonicalAccountId, setCanonicalAccountId] = useState("");
  const [ownershipDeclared, setOwnershipDeclared] = useState(false);

  // CSV technical settings (hidden in Advanced Settings unless needed)
  const [layoutId, setLayoutId] = useState("finanalytics.csv.generic.v1");
  const [delimiter, setDelimiter] = useState(";");
  const [decimalSeparator, setDecimalSeparator] = useState(",");
  const [thousandsSeparator, setThousandsSeparator] = useState("");
  const [dateFormat, setDateFormat] = useState("%d/%m/%Y");
  const [encoding, setEncoding] = useState<"utf-8" | "cp1252" | "latin-1">("utf-8");
  const [dateColumn, setDateColumn] = useState("data");
  const [amountColumn, setAmountColumn] = useState("valor");
  const [descriptionColumn, setDescriptionColumn] = useState("descricao");
  const [fitidColumn, setFitidColumn] = useState("");
  const [typeColumn, setTypeColumn] = useState("");
  const [currencyColumn, setCurrencyColumn] = useState("");
  const [csvInspection, setCsvInspection] = useState<CsvInspectResponse | null>(null);
  const [inspectBusy, setInspectBusy] = useState(false);

  // Preview state + P2 invalidation & stale async response guards
  const [preview, setPreview] = useState<UniversalPreviewResponse | null>(null);
  const [previewSignature, setPreviewSignature] = useState<string | null>(null);
  const [previewInvalidatedNotice, setPreviewInvalidatedNotice] = useState(false);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [effectFilter, setEffectFilter] = useState<string>("ALL");

  const analysisSeqRef = useRef(0);
  const previewSeqRef = useRef(0);
  const previewAbortRef = useRef<AbortController | null>(null);
  const inspectSeqRef = useRef(0);
  const inspectAbortRef = useRef<AbortController | null>(null);

  const currentInputSignature = useMemo(
    () =>
      JSON.stringify({
        fileFormat,
        file: selectedFile
          ? `${selectedFile.name}:${selectedFile.size}:${selectedFile.lastModified}`
          : null,
        institutionCode: institutionCode.trim(),
        externalAccountId: externalAccountId.trim(),
        declaredCurrency: declaredCurrency.trim().toUpperCase(),
        canonicalAccountId,
        ownershipDeclared,
        csv:
          fileFormat === "CSV_VERSIONED"
            ? {
                layoutId,
                delimiter,
                decimalSeparator,
                thousandsSeparator,
                dateFormat,
                encoding,
                dateColumn,
                amountColumn,
                descriptionColumn,
                fitidColumn,
                typeColumn,
                currencyColumn,
              }
            : null,
      }),
    [
      fileFormat,
      selectedFile,
      institutionCode,
      externalAccountId,
      declaredCurrency,
      canonicalAccountId,
      ownershipDeclared,
      layoutId,
      delimiter,
      decimalSeparator,
      thousandsSeparator,
      dateFormat,
      encoding,
      dateColumn,
      amountColumn,
      descriptionColumn,
      fitidColumn,
      typeColumn,
      currencyColumn,
    ],
  );
  const latestInputSignatureRef = useRef(currentInputSignature);

  const currentInspectSignature = useMemo(
    () =>
      JSON.stringify({
        fileFormat,
        file: selectedFile
          ? `${selectedFile.name}:${selectedFile.size}:${selectedFile.lastModified}`
          : null,
        delimiter,
        encoding,
      }),
    [fileFormat, selectedFile, delimiter, encoding],
  );
  const latestInspectSignatureRef = useRef(currentInspectSignature);

  // P2: Automatically invalidate preview & cancel in-flight preview requests when ANY input changes
  useEffect(() => {
    latestInputSignatureRef.current = currentInputSignature;
    previewAbortRef.current?.abort();
    previewAbortRef.current = null;
    previewSeqRef.current += 1;
    setPreviewBusy(false);

    if (previewSignature !== null && previewSignature !== currentInputSignature) {
      setPreview(null);
      setPreviewSignature(null);
      setPreviewInvalidatedNotice(true);
    }
  }, [currentInputSignature, previewSignature]);

  // Invalidate CSV inspection when file, delimiter, encoding, or format changes
  useEffect(() => {
    latestInspectSignatureRef.current = currentInspectSignature;
    inspectAbortRef.current?.abort();
    inspectAbortRef.current = null;
    inspectSeqRef.current += 1;
    setInspectBusy(false);
    setCsvInspection(null);
  }, [currentInspectSignature]);

  // Cleanup active requests on unmount
  useEffect(() => {
    return () => {
      previewAbortRef.current?.abort();
      inspectAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (!user || !token) return;
    let active = true;
    setCapLoading(true);
    setCapError(null);
    void requestFromAPI<DataHubCapabilities>("/governance/data-hub/capabilities")
      .then((res) => {
        if (!active) return;
        setCapabilities(res);
      })
      .catch((err) => {
        if (!active) return;
        setCapError(translateDataHubError(err));
      })
      .finally(() => {
        if (active) setCapLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user, token]);

  function applyLayoutPreset(nextLayoutId: string) {
    setLayoutId(nextLayoutId);
    setAppliedSavedLayout(null);
    setLayoutSavedNotice(null);
    const spec = capabilities?.csv_layouts.find((l) => l.layout_id === nextLayoutId);
    if (!spec) return;
    setDelimiter(spec.delimiter);
    setDecimalSeparator(spec.decimal_separator);
    setThousandsSeparator(spec.thousands_separator ?? "");
    setDateFormat(spec.date_format);
    if (spec.encoding === "utf-8" || spec.encoding === "cp1252" || spec.encoding === "latin-1") {
      setEncoding(spec.encoding);
    }
    setDateColumn(spec.default_mapping.date_column);
    setAmountColumn(spec.default_mapping.amount_column);
    setDescriptionColumn(spec.default_mapping.description_column);
    setFitidColumn(spec.default_mapping.fitid_column ?? "");
    setTypeColumn(spec.default_mapping.type_column ?? "");
    setCurrencyColumn(spec.default_mapping.currency_column ?? "");
    setCsvInspection(null);
    setPreview(null);
  }

  function resetSelectedFile() {
    analysisSeqRef.current += 1;
    setSelectedFile(null);
    setLocalAnalysis(null);
    setAnalyzingLocal(false);
    setManualDocumentKind(null);
    setAppliedSavedLayout(null);
    setLayoutSavedNotice(null);
    setAdvancedOpen(false);
    setCsvInspection(null);
    setPreview(null);
    setPreviewSignature(null);
    setPreviewInvalidatedNotice(false);
    setErrorMsg(null);
  }

  function handleFileChange(file: File | null) {
    const seq = ++analysisSeqRef.current;
    setSelectedFile(file);
    setLocalAnalysis(null);
    setManualDocumentKind(null);
    setAppliedSavedLayout(null);
    setLayoutSavedNotice(null);
    setCsvInspection(null);
    setPreview(null);
    setPreviewSignature(null);
    setPreviewInvalidatedNotice(false);
    setErrorMsg(null);
    setSelectedLinkId("");

    if (!file) {
      setAnalyzingLocal(false);
      setAdvancedOpen(false);
      return;
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      setAnalyzingLocal(false);
      setErrorMsg(DATA_HUB_ERROR_MESSAGES.DATA_HUB_FILE_TOO_LARGE);
      return;
    }

    setAnalyzingLocal(true);
    void analyzeSmartImportFile(file)
      .then((analysis) => {
        if (seq !== analysisSeqRef.current) return;
        setLocalAnalysis(analysis);
        setAnalyzingLocal(false);

        if (analysis.recommendedRoute === "/governance/imports") {
          setAdvancedOpen(false);
          return;
        }

        if (analysis.format) {
          setFileFormat(analysis.format);
        }
        setEncoding(analysis.encoding);

        if (analysis.ofx) {
          setInstitutionCode(analysis.ofx.institutionCode ?? "");
          setExternalAccountId(analysis.ofx.externalAccountId ?? "");
          if (analysis.ofx.currency) {
            setDeclaredCurrency(analysis.ofx.currency);
          }
          setAdvancedOpen(false);
        } else if (analysis.csv) {
          const saved = findSavedCsvLayout(user?.id ?? "", analysis.csv.headerFingerprint);
          if (saved) {
            setAppliedSavedLayout(saved);
            setLayoutId(saved.layoutId);
            setDelimiter(saved.delimiter);
            setDecimalSeparator(saved.decimalSeparator);
            setThousandsSeparator(saved.thousandsSeparator);
            setDateFormat(saved.dateFormat);
            setEncoding(saved.encoding);
            setDateColumn(saved.mapping.dateColumn);
            setAmountColumn(saved.mapping.amountColumn);
            setDescriptionColumn(saved.mapping.descriptionColumn);
            setFitidColumn(saved.mapping.fitidColumn);
            setTypeColumn(saved.mapping.typeColumn);
            setCurrencyColumn(saved.mapping.currencyColumn);
            setAdvancedOpen(false);
          } else {
            setLayoutId(analysis.csv.matchedPresetId ?? "finanalytics.csv.generic.v1");
            setDelimiter(analysis.csv.delimiter);
            setDecimalSeparator(analysis.csv.decimalSeparator);
            setThousandsSeparator(analysis.csv.thousandsSeparator);
            setDateFormat(analysis.csv.dateFormat);
            setDateColumn(analysis.csv.mapping.dateColumn || "data");
            setAmountColumn(analysis.csv.mapping.amountColumn || "valor");
            setDescriptionColumn(analysis.csv.mapping.descriptionColumn || "descricao");
            setFitidColumn(analysis.csv.mapping.fitidColumn);
            setTypeColumn(analysis.csv.mapping.typeColumn);
            setCurrencyColumn(analysis.csv.mapping.currencyColumn);
            const needsAdvanced = analysis.ambiguities.some(
              (a) =>
                a.code === "MISSING_REQUIRED_COLUMNS" ||
                a.code === "DELIMITER_AMBIGUOUS" ||
                a.code === "DOCUMENT_KIND_UNKNOWN",
            );
            setAdvancedOpen(needsAdvanced);
          }
        } else {
          setAdvancedOpen(true);
        }
      })
      .catch(() => {
        if (seq !== analysisSeqRef.current) return;
        setAnalyzingLocal(false);
        setAdvancedOpen(true);
      });
  }

  function handleSaveCurrentCsvLayout() {
    if (!localAnalysis?.csv) return;
    if (!user?.id) return;
    const saved = saveApprovedCsvLayout(user.id, {
      headerFingerprint: localAnalysis.csv.headerFingerprint,
      label:
        localAnalysis.csv.matchedPresetLabel ??
        `Layout CSV (${localAnalysis.csv.headers.slice(0, 3).join(", ")})`,
      layoutId,
      delimiter,
      decimalSeparator,
      thousandsSeparator,
      dateFormat,
      encoding,
      mapping: {
        dateColumn,
        amountColumn,
        descriptionColumn,
        fitidColumn,
        typeColumn,
        currencyColumn,
      },
    });
    setAppliedSavedLayout(saved);
    setLayoutSavedNotice(
      "Layout estrutural salvo localmente para próximos arquivos com o mesmo cabeçalho (nenhum extrato ou dado financeiro foi salvo).",
    );
  }

  function handleForgetSavedLayout() {
    if (!appliedSavedLayout) return;
    deleteSavedCsvLayout(user?.id ?? "", appliedSavedLayout.headerFingerprint);
    setAppliedSavedLayout(null);
    setLayoutSavedNotice("Layout salvo removido deste navegador.");
  }

  async function inspectCsvColumns() {
    if (!selectedFile) return;
    if (selectedFile.size > MAX_UPLOAD_BYTES) {
      setErrorMsg(DATA_HUB_ERROR_MESSAGES.DATA_HUB_FILE_TOO_LARGE);
      return;
    }
    inspectAbortRef.current?.abort();
    const controller = new AbortController();
    inspectAbortRef.current = controller;
    const reqSeq = ++inspectSeqRef.current;
    const reqSignature = currentInspectSignature;

    setInspectBusy(true);
    setErrorMsg(null);
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("delimiter", delimiter);
      formData.append("encoding", encoding);
      const res = await requestFromAPI<CsvInspectResponse>("/governance/data-hub/inspect-csv", {
        method: "POST",
        body: formData,
        signal: controller.signal,
      });
      if (
        controller.signal.aborted ||
        reqSeq !== inspectSeqRef.current ||
        reqSignature !== latestInspectSignatureRef.current
      ) {
        return;
      }
      setCsvInspection(res);
      if (res.columns.length > 0) {
        if (!res.columns.includes(dateColumn)) setDateColumn(res.columns[0]);
        if (!res.columns.includes(amountColumn)) {
          setAmountColumn(res.columns[1] ?? res.columns[0]);
        }
        if (!res.columns.includes(descriptionColumn)) {
          setDescriptionColumn(res.columns[2] ?? res.columns[0]);
        }
      }
    } catch (err) {
      if (
        controller.signal.aborted ||
        reqSeq !== inspectSeqRef.current ||
        (err instanceof DOMException && err.name === "AbortError")
      ) {
        return;
      }
      setCsvInspection(null);
      setErrorMsg(translateDataHubError(err));
    } finally {
      if (reqSeq === inspectSeqRef.current) {
        setInspectBusy(false);
      }
    }
  }

  function buildImportFormData(): FormData {
    const formData = new FormData();
    if (selectedFile) formData.append("file", selectedFile);
    formData.append("file_format", fileFormat);
    formData.append("institution_code", institutionCode.trim());
    formData.append("external_account_id", externalAccountId.trim());
    formData.append("declared_currency", declaredCurrency.trim().toUpperCase());
    formData.append("ownership_declaration_acknowledged", ownershipDeclared ? "true" : "false");
    if (selectedLinkId) {
      formData.append("account_link_id", selectedLinkId);
    }
    if (canonicalAccountId) {
      formData.append("canonical_account_id", canonicalAccountId);
    }
    if (fileFormat === "CSV_VERSIONED") {
      formData.append("layout_id", layoutId);
      formData.append("delimiter", delimiter);
      formData.append("decimal_separator", decimalSeparator);
      formData.append("thousands_separator", thousandsSeparator);
      formData.append("date_format", dateFormat);
      formData.append("encoding", encoding);
      formData.append("date_column", dateColumn);
      formData.append("amount_column", amountColumn);
      formData.append("description_column", descriptionColumn);
      if (fitidColumn) formData.append("fitid_column", fitidColumn);
      if (typeColumn) formData.append("type_column", typeColumn);
      if (currencyColumn) formData.append("currency_column", currencyColumn);
    }
    return formData;
  }

  async function runPreview(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedFile) return;
    if (selectedFile.size > MAX_UPLOAD_BYTES) {
      setErrorMsg(DATA_HUB_ERROR_MESSAGES.DATA_HUB_FILE_TOO_LARGE);
      return;
    }
    previewAbortRef.current?.abort();
    const controller = new AbortController();
    previewAbortRef.current = controller;
    const reqSeq = ++previewSeqRef.current;
    const reqSignature = currentInputSignature;

    setPreviewBusy(true);
    setPreviewInvalidatedNotice(false);
    setErrorMsg(null);
    setEffectFilter("ALL");
    try {
      const formData = buildImportFormData();
      const data = await requestFromAPI<UniversalPreviewResponse>("/governance/data-hub/preview", {
        method: "POST",
        body: formData,
        signal: controller.signal,
      });
      // P2: Discard stale async responses if inputs changed or a newer request superseded this one
      if (
        controller.signal.aborted ||
        reqSeq !== previewSeqRef.current ||
        reqSignature !== latestInputSignatureRef.current
      ) {
        return;
      }
      setPreview(data);
      setPreviewSignature(reqSignature);
    } catch (err) {
      if (
        controller.signal.aborted ||
        reqSeq !== previewSeqRef.current ||
        (err instanceof DOMException && err.name === "AbortError")
      ) {
        return;
      }
      setPreview(null);
      setPreviewSignature(null);
      setErrorMsg(translateDataHubError(err));
    } finally {
      if (reqSeq === previewSeqRef.current) {
        setPreviewBusy(false);
      }
    }
  }

  const loadLinks = useCallback(async () => {
    if (!user || !token) return;
    setLinksLoading(true);
    try {
      const res = await requestFromAPI<{ items: DataHubAccountLink[] }>("/governance/data-hub/links");
      setAccountLinks(res.items ?? []);
      setSchemaPending(false);
    } catch (err) {
      if (err instanceof APIRequestError && err.code === "DATA_HUB_SCHEMA_PENDING") {
        setSchemaPending(true);
      }
      setAccountLinks([]);
    } finally {
      setLinksLoading(false);
    }
  }, [user, token]);

  const loadRunsHistory = useCallback(async () => {
    if (!user || !token) return;
    setRunsLoading(true);
    try {
      const res = await requestFromAPI<{ items: DataHubRunSummary[] }>("/governance/data-hub/runs");
      setRunsHistory(res.items ?? []);
      setSchemaPending(false);
    } catch (err) {
      if (err instanceof APIRequestError && err.code === "DATA_HUB_SCHEMA_PENDING") {
        setSchemaPending(true);
      }
      setRunsHistory([]);
    } finally {
      setRunsLoading(false);
    }
  }, [user, token]);

  useEffect(() => {
    if (workspaceTab === "links") void loadLinks();
    if (workspaceTab === "history" || workspaceTab === "reconciliation") void loadRunsHistory();
  }, [workspaceTab, loadLinks, loadRunsHistory]);

  async function saveStagingRun() {
    if (!selectedFile || stagingBusy) return;
    if (selectedFile.size > MAX_UPLOAD_BYTES) {
      setErrorMsg(DATA_HUB_ERROR_MESSAGES.DATA_HUB_FILE_TOO_LARGE);
      return;
    }
    setStagingBusy(true);
    setErrorMsg(null);
    setEffectFilter("ALL");
    try {
      const formData = buildImportFormData();
      const data = await requestFromAPI<UniversalPreviewResponse>("/governance/data-hub/runs", {
        method: "POST",
        body: formData,
      });
      setStagedRunPreview(data);
      setPreview(null);
      setPreviewSignature(null);
      void loadRunsHistory();
    } catch (err) {
      setErrorMsg(translateDataHubError(err));
    } finally {
      setStagingBusy(false);
    }
  }

  async function openRunFromHistory(runId: string) {
    setStagingBusy(true);
    setErrorMsg(null);
    setEffectFilter("ALL");
    try {
      const data = await requestFromAPI<UniversalPreviewResponse>(
        `/governance/data-hub/runs/${runId}/preview`,
      );
      setStagedRunPreview(data);
      setPreview(null);
      setPreviewSignature(null);
      setWorkspaceTab("preview");
    } catch (err) {
      setErrorMsg(translateDataHubError(err));
    } finally {
      setStagingBusy(false);
    }
  }

  const activePreview =
    stagedRunPreview ??
    (preview !== null && previewSignature === currentInputSignature ? preview : null);

  const effectiveDocumentKind: SmartDocumentKind | null =
    manualDocumentKind ?? localAnalysis?.documentKind ?? null;

  const isMyProfitRouted =
    localAnalysis?.recommendedRoute === "/governance/imports" &&
    (localAnalysis.documentKind === "MYPROFIT_EVOLUCAO" ||
      localAnalysis.documentKind === "MYPROFIT_PROVENTOS" ||
      localAnalysis.documentKind === "MYPROFIT_ATIVOS");

  const activeAmbiguities = useMemo(() => {
    if (!localAnalysis) return [];
    // If a saved layout was explicitly reused, date/decimal/delimiter ambiguities from raw heuristics are already resolved
    if (appliedSavedLayout) {
      return localAnalysis.ambiguities.filter(
        (a) =>
          a.code !== "DATE_FORMAT_AMBIGUOUS" &&
          a.code !== "AMOUNT_DECIMAL_AMBIGUOUS" &&
          a.code !== "DELIMITER_AMBIGUOUS",
      );
    }
    return localAnalysis.ambiguities;
  }, [localAnalysis, appliedSavedLayout]);

  const hasDateAmbiguity = activeAmbiguities.some((a) => a.code === "DATE_FORMAT_AMBIGUOUS");
  const hasAmountAmbiguity = activeAmbiguities.some((a) => a.code === "AMOUNT_DECIMAL_AMBIGUOUS");

  const activeStep: 1 | 2 | 3 = activePreview ? 3 : selectedFile ? 2 : 1;

  const admittedFingerprints = useMemo(() => {
    const list = activePreview?.confirmation_result?.admitted_entries ?? [];
    return new Set(list.map((tx) => tx.row_fingerprint));
  }, [activePreview]);

  const filteredItems = useMemo(() => {
    if (!activePreview) return [];
    if (effectFilter === "ALL") return activePreview.items;
    if (effectFilter === "DIVERGENCES") return activePreview.divergences;
    if (effectFilter === "DUPLICATES") {
      return activePreview.items.filter(
        (item) => item.effect === "EXACT_DUPLICATE" || item.effect === "PROBABLE_DUPLICATE",
      );
    }
    return activePreview.items.filter((item) => item.effect === effectFilter);
  }, [activePreview, effectFilter]);

  if (!authLoading && (!user || !token)) {
    return (
      <PageLayout title="Importação universal (OFX / CSV)" hideTitle>
        <AuthRequiredCard title="Importação universal (OFX / CSV)" />
      </PageLayout>
    );
  }

  return (
    <PageLayout title="Importação universal (OFX / CSV)" hideTitle>
      <div className="mx-auto max-w-5xl space-y-5 pb-8">
        <h1 className="sr-only">Importação universal governada (OFX e CSV)</h1>

        {/* Top navigation & boundary header */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/governance/imports"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Voltar para Importações
            </Link>
            <StatusBadge tone="info" dot>
              Importação universal · Data Hub
            </StatusBadge>
            <StatusBadge
              tone={capabilities?.authorization_boundary.confirmation_enabled ? "positive" : "warning"}
            >
              <Lock className="h-3 w-3" aria-hidden="true" />
              {capabilities?.authorization_boundary.confirmation_enabled
                ? "Registro observacional habilitado"
                : "Somente prévia · gravação desativada"}
            </StatusBadge>
          </div>

          <ContextualHelp
            label="Sobre a importação universal inteligente"
            variant="popover"
            icon="info"
            title="Reconhecimento local e prévia governada"
          >
            <p>
              Ao selecionar um arquivo, o navegador identifica formato, separadores e colunas
              localmente para economizar configuração manual. O servidor continua sendo a
              autoridade final de validação.
            </p>
            <p>
              A autorização é independente dos certificados Pierre e Wealth D3. Nenhum lançamento é
              gravado no banco financeiro durante a prévia.
            </p>
          </ContextualHelp>
        </div>

        {capError && (
          <StatePanel
            kind="error"
            compact
            title="Não foi possível carregar as capacidades do Data Hub"
            description={capError}
          />
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <SegmentedTabs
            activeId={workspaceTab}
            onChange={setWorkspaceTab}
            ariaLabel="Seções da importação universal"
            items={[
              { id: "preview", label: "Prévia e revisão" },
              { id: "reconciliation", label: "Reconciliação" },
              { id: "links", label: "Vínculos autorizados", count: accountLinks.length || undefined },
              { id: "history", label: "Histórico de execuções", count: runsHistory.length || undefined },
            ]}
          />
          {stagedRunPreview && workspaceTab === "preview" && (
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setWorkspaceTab("reconciliation")}
              >
                Ver propostas de reconciliação
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setStagedRunPreview(null)}
              >
                Limpar staging carregado
              </Button>
            </div>
          )}
        </div>

        {workspaceTab === "reconciliation" && (
          <DataHubReconciliationPanel
            canonicalAccounts={capabilities?.canonical_accounts ?? []}
            runsHistory={runsHistory}
            initialRunId={stagedRunPreview?.run_id ?? null}
            translateError={translateDataHubError}
          />
        )}

        {workspaceTab === "links" && (
          <DataHubLinksPanel
            links={accountLinks}
            canonicalAccounts={capabilities?.canonical_accounts ?? []}
            schemaPending={schemaPending}
            loading={linksLoading}
            onLinksChanged={() => void loadLinks()}
            translateError={translateDataHubError}
          />
        )}

        {workspaceTab === "history" && (
          <DataHubRunsHistoryPanel
            runs={runsHistory}
            schemaPending={schemaPending}
            loading={runsLoading}
            onSelectRun={(id) => void openRunFromHistory(id)}
          />
        )}

        {workspaceTab === "preview" && (
          <>
            {/* 3-Step Visual Progress Indicator */}
            <nav aria-label="Etapas da importação" className="grid grid-cols-3 gap-2">
              {[
                { step: 1 as const, label: "1. Selecionar arquivo" },
                { step: 2 as const, label: "2. Conferir reconhecimento" },
                { step: 3 as const, label: "3. Revisar prévia" },
              ].map((item) => {
                const isDone = activeStep > item.step;
                const isCurrent = activeStep === item.step;
                return (
                  <div
                    key={item.step}
                    aria-current={isCurrent ? "step" : undefined}
                    className={cn(
                      "flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium transition-colors",
                      isCurrent
                        ? "border-brand/50 bg-brand-subtle/60 text-foreground"
                        : isDone
                          ? "border-positive/30 bg-positive/10 text-positive-foreground"
                          : "border-border-subtle bg-surface/40 text-muted-foreground",
                    )}
                  >
                    {isDone ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    ) : (
                      <span
                        className={cn(
                          "flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold",
                          isCurrent
                            ? "bg-brand text-brand-foreground"
                            : "bg-muted text-muted-foreground",
                        )}
                      >
                        {item.step}
                      </span>
                    )}
                    <span className="truncate">{item.label}</span>
                  </div>
                );
              })}
            </nav>

            <form onSubmit={(e) => void runPreview(e)} className="space-y-5">
              {/* STEP 1: Selecionar arquivo */}
              <SurfaceCard
                as="section"
                aria-label="Etapa 1: Selecionar arquivo"
                className="space-y-3 p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-foreground">1. Selecionar arquivo</h2>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted-foreground">
                      OFX ou CSV · até 2 MiB e 5.000 lançamentos
                    </span>
                    {selectedFile && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={resetSelectedFile}
                        className="h-7 px-2 text-xs text-muted-foreground"
                      >
                        Trocar arquivo
                      </Button>
                    )}
                  </div>
                </div>

                <label
                  htmlFor="data-hub-file-input"
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    const dropped = e.dataTransfer.files?.[0] ?? null;
                    handleFileChange(dropped);
                  }}
                  className={cn(
                    "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed px-4 text-center transition-colors hover:border-brand/50 hover:bg-surface/70",
                    selectedFile
                      ? "border-brand/40 bg-brand-subtle/20 py-4"
                      : "border-border bg-surface/40 py-8",
                  )}
                >
                  <FileUp className="h-6 w-6 text-brand" aria-hidden="true" />
                  <span className="text-xs font-medium text-foreground">
                    {selectedFile
                      ? `${selectedFile.name} (${(selectedFile.size / 1024).toFixed(1)} KiB)`
                      : "Arraste seu extrato OFX, fatura CSV ou planilha aqui — ou clique para escolher"}
                  </span>
                  <span className="text-[11px] text-muted-foreground">
                    {selectedFile
                      ? "Identificação local concluída sem gravar dados financeiros."
                      : "Reconhecemos formato, separadores e colunas automaticamente. Planilhas MyProfit são encaminhadas ao fluxo patrimonial."}
                  </span>
                  <input
                    id="data-hub-file-input"
                    type="file"
                    accept=".ofx,.xml,.csv,.txt"
                    className="sr-only"
                    onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
                  />
                </label>

                {analyzingLocal && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Analisando estrutura do arquivo localmente…
                  </div>
                )}
              </SurfaceCard>

              {/* STEP 2A: Smart Routing for MyProfit Patrimonial Files */}
              {selectedFile && isMyProfitRouted && localAnalysis && (
                <SurfaceCard
                  as="section"
                  aria-label="Encaminhamento para fluxo patrimonial MyProfit"
                  className="space-y-4 border-brand/35 bg-brand-subtle/20 p-5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-brand" aria-hidden="true" />
                      <h2 className="text-sm font-semibold text-foreground">
                        2. Arquivo patrimonial MyProfit identificado
                      </h2>
                    </div>
                    <StatusBadge tone="info">Encaminhamento automático</StatusBadge>
                  </div>

                  <div className="space-y-1.5 text-xs text-foreground">
                    <p className="font-medium">
                      {
                        MYPROFIT_KIND_META[
                          localAnalysis.documentKind as
                            | "MYPROFIT_EVOLUCAO"
                            | "MYPROFIT_PROVENTOS"
                            | "MYPROFIT_ATIVOS"
                        ].title
                      }
                    </p>
                    <p className="text-muted-foreground">
                      {
                        MYPROFIT_KIND_META[
                          localAnalysis.documentKind as
                            | "MYPROFIT_EVOLUCAO"
                            | "MYPROFIT_PROVENTOS"
                            | "MYPROFIT_ATIVOS"
                        ].description
                      }
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {localAnalysis.summaryBadges.map((badge) => (
                      <StatusBadge key={badge} tone="neutral">
                        {badge}
                      </StatusBadge>
                    ))}
                  </div>

                  <div className="flex flex-wrap items-center gap-3 pt-1">
                    <Link
                      href="/governance/imports"
                      className="inline-flex h-9 items-center gap-2 rounded-lg bg-brand px-4 text-xs font-medium text-brand-foreground transition-colors hover:bg-brand/90"
                    >
                      Abrir fluxo patrimonial MyProfit
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={resetSelectedFile}
                    >
                      Escolher outro arquivo
                    </Button>
                  </div>
                </SurfaceCard>
              )}

              {/* STEP 2B: Unknown Document Kind — Explicit User Choice */}
              {selectedFile &&
                !isMyProfitRouted &&
                !analyzingLocal &&
                effectiveDocumentKind === "UNKNOWN" && (
                  <SurfaceCard
                    as="section"
                    aria-label="Etapa 2: Escolher tipo de documento"
                    className="space-y-4 p-5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="text-sm font-semibold text-foreground">
                        2. Confirmar tipo de documento
                      </h2>
                      <StatusBadge tone="warning">Confirmação necessária</StatusBadge>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Não foi possível identificar com certeza o tipo deste arquivo. Escolha como
                      deseja prosseguir — nenhuma interpretação financeira será presumida.
                    </p>
                    <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                      <button
                        type="button"
                        onClick={() => {
                          setManualDocumentKind("BANK_STATEMENT");
                          setAdvancedOpen(true);
                        }}
                        className="rounded-xl border border-border bg-surface/50 p-3.5 text-left transition-colors hover:border-brand/50 hover:bg-accent"
                      >
                        <span className="block text-xs font-semibold text-foreground">
                          Extrato bancário (OFX / CSV)
                        </span>
                        <span className="mt-1 block text-[11px] text-muted-foreground">
                          Configurar formato e colunas manualmente para prévia.
                        </span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setManualDocumentKind("CREDIT_CARD_BILL");
                          setAdvancedOpen(true);
                        }}
                        className="rounded-xl border border-border bg-surface/50 p-3.5 text-left transition-colors hover:border-brand/50 hover:bg-accent"
                      >
                        <span className="block text-xs font-semibold text-foreground">
                          Fatura de cartão (OFX / CSV)
                        </span>
                        <span className="mt-1 block text-[11px] text-muted-foreground">
                          Importar lançamentos da fatura em modo observacional.
                        </span>
                      </button>
                      <Link
                        href="/governance/imports"
                        className="rounded-xl border border-border bg-surface/50 p-3.5 text-left transition-colors hover:border-brand/50 hover:bg-accent"
                      >
                        <span className="block text-xs font-semibold text-foreground">
                          MyProfit (Evolução / Proventos / Ativos)
                        </span>
                        <span className="mt-1 block text-[11px] text-muted-foreground">
                          Ir para o fluxo dedicado de importações patrimoniais.
                        </span>
                      </Link>
                    </div>
                  </SurfaceCard>
                )}

              {/* STEP 2C: Conferir reconhecimento automático (OFX / CSV) */}
              {selectedFile &&
                !isMyProfitRouted &&
                !analyzingLocal &&
                effectiveDocumentKind !== "UNKNOWN" && (
                  <SurfaceCard
                    as="section"
                    aria-label="Etapa 2: Conferir reconhecimento automático"
                    className="space-y-4 p-5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Sparkles className="h-4 w-4 text-brand" aria-hidden="true" />
                        <h2 className="text-sm font-semibold text-foreground">
                          2. Conferir reconhecimento automático
                        </h2>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        {appliedSavedLayout ? (
                          <StatusBadge tone="positive">
                            <BookmarkCheck className="h-3 w-3" aria-hidden="true" />
                            Layout salvo reutilizado
                          </StatusBadge>
                        ) : (
                          <StatusBadge
                            tone={activeAmbiguities.length === 0 ? "positive" : "warning"}
                          >
                            {activeAmbiguities.length === 0
                              ? "Reconhecido automaticamente"
                              : "Confirmação recomendada"}
                          </StatusBadge>
                        )}
                      </div>
                    </div>

                    {/* Recognition Summary Pills */}
                    {localAnalysis && (
                      <div
                        role="status"
                        className="space-y-2 rounded-xl border border-border-subtle bg-surface/60 p-3.5"
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          {localAnalysis.summaryBadges.map((badge) => (
                            <StatusBadge key={badge} tone="neutral">
                              {badge}
                            </StatusBadge>
                          ))}
                          {localAnalysis.encodingNote && (
                            <StatusBadge tone="info">{localAnalysis.encodingNote}</StatusBadge>
                          )}
                          {localAnalysis.ofx?.statementStartDate &&
                            localAnalysis.ofx?.statementEndDate && (
                              <StatusBadge tone="neutral">
                                Período: {formatBrDate(localAnalysis.ofx.statementStartDate)} a{" "}
                                {formatBrDate(localAnalysis.ofx.statementEndDate)}
                              </StatusBadge>
                            )}
                          {localAnalysis.csv?.matchedPresetLabel && !appliedSavedLayout && (
                            <StatusBadge tone="info">
                              Preset: {localAnalysis.csv.matchedPresetLabel}
                            </StatusBadge>
                          )}
                        </div>

                        {appliedSavedLayout && (
                          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-2 text-[11px] text-muted-foreground">
                            <span>
                              Layout <strong className="text-foreground">{appliedSavedLayout.label}</strong>{" "}
                              aplicado. Reutilizar um layout guarda apenas estrutura de colunas e não
                              comprova titularidade nem autoriza gravação.
                            </span>
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={handleForgetSavedLayout}
                              className="h-6 px-2 text-[11px] text-muted-foreground hover:text-destructive"
                            >
                              <Trash2 className="h-3 w-3" aria-hidden="true" />
                              Esquecer layout
                            </Button>
                          </div>
                        )}
                      </div>
                    )}

                    {/* Ambiguity Resolution Box — shown ONLY when ambiguities exist */}
                    {activeAmbiguities.length > 0 && (
                      <div
                        role="alert"
                        className="space-y-3 rounded-xl border border-warning/35 bg-warning/10 p-3.5 text-xs"
                      >
                        <div className="flex items-start gap-2">
                          <AlertTriangle
                            className="mt-0.5 h-4 w-4 shrink-0 text-warning-foreground"
                            aria-hidden="true"
                          />
                          <div className="space-y-1">
                            <p className="font-semibold text-foreground">
                              Confirme os pontos ambíguos antes de gerar a prévia
                            </p>
                            <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                              {activeAmbiguities.map((amb) => (
                                <li key={amb.code}>{amb.message}</li>
                              ))}
                            </ul>
                          </div>
                        </div>

                        {(hasDateAmbiguity || hasAmountAmbiguity) && fileFormat === "CSV_VERSIONED" && (
                          <div className="grid grid-cols-1 gap-3 border-t border-warning/25 pt-3 sm:grid-cols-3">
                            {hasDateAmbiguity && (
                              <div>
                                <FieldLabel htmlFor="dh-quick-datefmt">
                                  Confirmar formato de data
                                </FieldLabel>
                                <Select
                                  id="dh-quick-datefmt"
                                  value={dateFormat}
                                  onChange={(e) => setDateFormat(e.target.value)}
                                  className="h-9 text-xs"
                                >
                                  <option value="%d/%m/%Y">DD/MM/AAAA (Brasil)</option>
                                  <option value="%m/%d/%Y">MM/DD/AAAA</option>
                                  <option value="%Y-%m-%d">AAAA-MM-DD (ISO)</option>
                                  <option value="%d-%m-%Y">DD-MM-AAAA</option>
                                  <option value="%Y/%m/%d">AAAA/MM/DD</option>
                                </Select>
                              </div>
                            )}
                            {hasAmountAmbiguity && (
                              <>
                                <div>
                                  <FieldLabel htmlFor="dh-quick-decimal">
                                    Confirmar separador decimal
                                  </FieldLabel>
                                  <Select
                                    id="dh-quick-decimal"
                                    value={decimalSeparator}
                                    onChange={(e) => setDecimalSeparator(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    <option value=",">Vírgula (,) — ex.: 120,50</option>
                                    <option value=".">Ponto (.) — ex.: 120.50</option>
                                  </Select>
                                </div>
                                <div>
                                  <FieldLabel htmlFor="dh-quick-thousands">
                                    Separador de milhar
                                  </FieldLabel>
                                  <Select
                                    id="dh-quick-thousands"
                                    value={thousandsSeparator}
                                    onChange={(e) => setThousandsSeparator(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    <option value="">Nenhum</option>
                                    <option value=".">Ponto (.)</option>
                                    <option value=",">Vírgula (,)</option>
                                  </Select>
                                </div>
                              </>
                            )}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Minimal Confirmation Fields (Institution, External Account, Canonical Account) */}
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                      <div>
                        <FieldLabel htmlFor="dh-institution">Instituição externa</FieldLabel>
                        <Input
                          id="dh-institution"
                          required
                          placeholder="Ex.: 0341 ou Nubank"
                          value={institutionCode}
                          onChange={(e) => setInstitutionCode(e.target.value)}
                          className="h-9 text-xs"
                        />
                      </div>
                      <div>
                        <FieldLabel htmlFor="dh-external-account">Conta externa (ACCTID)</FieldLabel>
                        <Input
                          id="dh-external-account"
                          required
                          placeholder="Ex.: 12345-6"
                          value={externalAccountId}
                          onChange={(e) => setExternalAccountId(e.target.value)}
                          className="h-9 text-xs"
                        />
                      </div>
                      <div>
                        <FieldLabel htmlFor="dh-canonical-account">
                          Conta no FinAnalytics (opcional)
                        </FieldLabel>
                        <Select
                          id="dh-canonical-account"
                          value={canonicalAccountId}
                          onChange={(e) => setCanonicalAccountId(e.target.value)}
                          disabled={capLoading}
                          className="h-9 text-xs"
                        >
                          <option value="">Somente analisar o arquivo</option>
                          {(capabilities?.canonical_accounts ?? []).map((acct) => (
                            <option key={acct.account_id} value={acct.account_id}>
                              {acct.name} ({acct.currency_code} · {acct.provider})
                            </option>
                          ))}
                        </Select>
                      </div>
                    </div>

                    {/* Voluntary Export Declaration */}
                    <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border-subtle bg-surface/50 p-3 text-xs text-foreground">
                      <input
                        id="dh-ownership-ack"
                        type="checkbox"
                        checked={ownershipDeclared}
                        onChange={(e) => setOwnershipDeclared(e.target.checked)}
                        className="mt-0.5 h-4 w-4 accent-brand"
                      />
                      <span>
                        Declaro que este arquivo foi exportado voluntariamente por mim e reconheço
                        que o identificador presente no documento não comprova titularidade
                        isoladamente.
                      </span>
                    </label>

                    {/* Optional CSV layout save action */}
                    {fileFormat === "CSV_VERSIONED" && localAnalysis?.csv && (
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="text-[11px] text-muted-foreground">
                          {layoutSavedNotice ??
                            "Deseja lembrar este mapeamento estrutural de colunas em futuras importações CSV?"}
                        </span>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={handleSaveCurrentCsvLayout}
                          className="h-7 text-xs"
                        >
                          <BookmarkCheck className="h-3.5 w-3.5" aria-hidden="true" />
                          {appliedSavedLayout ? "Atualizar layout salvo" : "Salvar layout"}
                        </Button>
                      </div>
                    )}

                    {/* Collapsible Advanced Settings (collapsed by default!) */}
                    <div className="rounded-lg border border-border-subtle bg-surface/50">
                      <button
                        type="button"
                        aria-expanded={advancedOpen}
                        aria-controls="smart-import-advanced-panel"
                        onClick={() => setAdvancedOpen((prev) => !prev)}
                        className="flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-3.5 py-2.5 text-left text-xs font-semibold text-foreground transition-colors hover:bg-accent/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <span className="flex min-w-0 flex-wrap items-center gap-2">
                          <Settings2 className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
                          <span>Configurações avançadas</span>
                          <span className="text-[11px] font-normal text-muted-foreground">
                            Formato ({fileFormat}) · Moeda ({declaredCurrency})
                            {fileFormat === "CSV_VERSIONED" ? ` · ${encoding} · ${dateFormat}` : ""}
                          </span>
                        </span>
                        <ChevronDown
                          aria-hidden="true"
                          className={cn(
                            "h-3.5 w-3.5 shrink-0 text-muted-foreground transition-transform duration-150",
                            advancedOpen && "rotate-180",
                          )}
                        />
                      </button>

                      {advancedOpen && (
                        <div
                          id="smart-import-advanced-panel"
                          className="space-y-4 border-t border-border-subtle px-3.5 py-3.5 text-xs"
                        >
                          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                            <div>
                              <FieldLabel htmlFor="dh-file-format">Formato documental</FieldLabel>
                              <Select
                                id="dh-file-format"
                                value={fileFormat}
                                onChange={(e) => {
                                  setFileFormat(e.target.value as UniversalFormatId);
                                  setCsvInspection(null);
                                  setPreview(null);
                                  setErrorMsg(null);
                                }}
                                className="h-9 text-xs"
                              >
                                <option value="OFX_XML">OFX XML (2.x)</option>
                                <option value="OFX_SGML">OFX SGML legado (1.x)</option>
                                <option value="CSV_VERSIONED">CSV com layout versionado</option>
                              </Select>
                            </div>
                            <div>
                              <FieldLabel htmlFor="dh-currency">Moeda declarada (ISO)</FieldLabel>
                              <Select
                                id="dh-currency"
                                value={declaredCurrency}
                                onChange={(e) => setDeclaredCurrency(e.target.value)}
                                className="h-9 text-xs"
                              >
                                <option value="BRL">BRL — Real</option>
                                <option value="USD">USD — Dólar americano</option>
                                <option value="EUR">EUR — Euro</option>
                              </Select>
                            </div>
                            {accountLinks.some((l) => l.state === "ACTIVE") && (
                              <div>
                                <FieldLabel htmlFor="dh-dedicated-link">
                                  Vínculo Data Hub dedicado
                                </FieldLabel>
                                <Select
                                  id="dh-dedicated-link"
                                  aria-label="Vínculo Data Hub dedicado"
                                  value={selectedLinkId}
                                  onChange={(e) => {
                                    const id = e.target.value;
                                    setSelectedLinkId(id);
                                    const chosen = accountLinks.find((l) => l.link_id === id);
                                    if (chosen) {
                                      setInstitutionCode(chosen.institution_code);
                                      setExternalAccountId(chosen.external_account_id);
                                      setDeclaredCurrency(chosen.currency_code);
                                      setCanonicalAccountId(chosen.canonical_account_id);
                                    }
                                  }}
                                  className="h-9 text-xs"
                                >
                                  <option value="">Sem vínculo dedicado (somente prévia)</option>
                                  {accountLinks
                                    .filter((l) => l.state === "ACTIVE")
                                    .map((l) => (
                                      <option key={l.link_id} value={l.link_id}>
                                        {l.source_namespace} · {l.institution_code}/
                                        {l.external_account_id}
                                      </option>
                                    ))}
                                </Select>
                              </div>
                            )}
                          </div>

                          {fileFormat === "CSV_VERSIONED" && (
                            <div className="space-y-4 border-t border-border-subtle pt-3">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex items-center gap-1.5 font-semibold text-foreground">
                                  <FileSpreadsheet
                                    className="h-3.5 w-3.5 text-brand"
                                    aria-hidden="true"
                                  />
                                  <span>Layout e mapeamento CSV</span>
                                </div>
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  disabled={!selectedFile || inspectBusy}
                                  onClick={() => void inspectCsvColumns()}
                                >
                                  {inspectBusy ? (
                                    <>
                                      <Loader2
                                        className="h-3.5 w-3.5 animate-spin"
                                        aria-hidden="true"
                                      />
                                      Inspecionando cabeçalho…
                                    </>
                                  ) : (
                                    <>
                                      <Search className="h-3.5 w-3.5" aria-hidden="true" />
                                      Inspecionar colunas no servidor
                                    </>
                                  )}
                                </Button>
                              </div>

                              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                                <div className="sm:col-span-2 lg:col-span-3">
                                  <FieldLabel htmlFor="dh-csv-layout">Layout versionado</FieldLabel>
                                  <Select
                                    id="dh-csv-layout"
                                    value={layoutId}
                                    onChange={(e) => applyLayoutPreset(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    {(capabilities?.csv_layouts ?? []).map((spec) => (
                                      <option key={spec.layout_id} value={spec.layout_id}>
                                        {spec.label} ({spec.layout_id})
                                      </option>
                                    ))}
                                    {(!capabilities || capabilities.csv_layouts.length === 0) && (
                                      <option value="finanalytics.csv.generic.v1">
                                        CSV Genérico Mapeado (v1)
                                      </option>
                                    )}
                                  </Select>
                                </div>

                                <div>
                                  <FieldLabel htmlFor="dh-csv-delim">Delimitador</FieldLabel>
                                  <Select
                                    id="dh-csv-delim"
                                    value={delimiter}
                                    onChange={(e) => setDelimiter(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    <option value=";">Ponto e vírgula (;)</option>
                                    <option value=",">Vírgula (,)</option>
                                    <option value={"\t"}>Tabulação (TAB)</option>
                                  </Select>
                                </div>

                                <div>
                                  <FieldLabel htmlFor="dh-csv-decimal">Separador decimal</FieldLabel>
                                  <Select
                                    id="dh-csv-decimal"
                                    value={decimalSeparator}
                                    onChange={(e) => setDecimalSeparator(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    <option value=",">Vírgula (,)</option>
                                    <option value=".">Ponto (.)</option>
                                  </Select>
                                </div>

                                <div>
                                  <FieldLabel htmlFor="dh-csv-thousands">
                                    Separador de milhar
                                  </FieldLabel>
                                  <Select
                                    id="dh-csv-thousands"
                                    value={thousandsSeparator}
                                    onChange={(e) => setThousandsSeparator(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    <option value="">Nenhum (recusar ambíguos)</option>
                                    <option value=".">Ponto (.)</option>
                                    <option value=",">Vírgula (,)</option>
                                  </Select>
                                </div>

                                <div>
                                  <FieldLabel htmlFor="dh-csv-datefmt">Formato de data</FieldLabel>
                                  <Select
                                    id="dh-csv-datefmt"
                                    value={dateFormat}
                                    onChange={(e) => setDateFormat(e.target.value)}
                                    className="h-9 text-xs"
                                  >
                                    <option value="%d/%m/%Y">DD/MM/AAAA</option>
                                    <option value="%m/%d/%Y">MM/DD/AAAA</option>
                                    <option value="%Y-%m-%d">AAAA-MM-DD</option>
                                    <option value="%d-%m-%Y">DD-MM-AAAA</option>
                                    <option value="%Y/%m/%d">AAAA/MM/DD</option>
                                  </Select>
                                </div>

                                <div>
                                  <FieldLabel htmlFor="dh-csv-encoding">Codificação</FieldLabel>
                                  <Select
                                    id="dh-csv-encoding"
                                    value={encoding}
                                    onChange={(e) =>
                                      setEncoding(e.target.value as "utf-8" | "cp1252" | "latin-1")
                                    }
                                    className="h-9 text-xs"
                                  >
                                    <option value="utf-8">UTF-8</option>
                                    <option value="cp1252">Windows-1252 (cp1252)</option>
                                    <option value="latin-1">ISO-8859-1 (latin-1)</option>
                                  </Select>
                                </div>
                              </div>

                              {csvInspection && (
                                <div
                                  role="status"
                                  className="flex flex-wrap items-center gap-2 rounded-lg border border-border-subtle bg-surface/70 p-3 text-xs"
                                >
                                  <StatusBadge tone="positive">
                                    {csvInspection.columns.length} colunas ·{" "}
                                    {csvInspection.data_row_count} linhas
                                  </StatusBadge>
                                  {csvInspection.formula_cells_flagged > 0 && (
                                    <StatusBadge tone="warning">
                                      {csvInspection.formula_cells_flagged} célula(s) com prefixo de
                                      fórmula detectada(s)
                                    </StatusBadge>
                                  )}
                                  <span className="font-mono text-[11px] text-muted-foreground">
                                    Colunas: {csvInspection.columns.join(", ")}
                                  </span>
                                </div>
                              )}

                              <div className="grid grid-cols-1 gap-3 border-t border-border-subtle pt-3 sm:grid-cols-2 lg:grid-cols-3">
                                <div>
                                  <FieldLabel htmlFor="dh-col-date">Coluna de data *</FieldLabel>
                                  <Input
                                    id="dh-col-date"
                                    required
                                    value={dateColumn}
                                    onChange={(e) => setDateColumn(e.target.value)}
                                    className="h-9 text-xs"
                                  />
                                </div>
                                <div>
                                  <FieldLabel htmlFor="dh-col-amount">Coluna de valor *</FieldLabel>
                                  <Input
                                    id="dh-col-amount"
                                    required
                                    value={amountColumn}
                                    onChange={(e) => setAmountColumn(e.target.value)}
                                    className="h-9 text-xs"
                                  />
                                </div>
                                <div>
                                  <FieldLabel htmlFor="dh-col-desc">Coluna de descrição *</FieldLabel>
                                  <Input
                                    id="dh-col-desc"
                                    required
                                    value={descriptionColumn}
                                    onChange={(e) => setDescriptionColumn(e.target.value)}
                                    className="h-9 text-xs"
                                  />
                                </div>
                                <div>
                                  <FieldLabel htmlFor="dh-col-fitid">
                                    Coluna FITID / ID (opcional)
                                  </FieldLabel>
                                  <Input
                                    id="dh-col-fitid"
                                    value={fitidColumn}
                                    onChange={(e) => setFitidColumn(e.target.value)}
                                    placeholder="Ex.: fitid ou Identificador"
                                    className="h-9 text-xs"
                                  />
                                </div>
                                <div>
                                  <FieldLabel htmlFor="dh-col-type">
                                    Coluna de tipo (opcional)
                                  </FieldLabel>
                                  <Input
                                    id="dh-col-type"
                                    value={typeColumn}
                                    onChange={(e) => setTypeColumn(e.target.value)}
                                    placeholder="Ex.: tipo"
                                    className="h-9 text-xs"
                                  />
                                </div>
                                <div>
                                  <FieldLabel htmlFor="dh-col-currency">
                                    Coluna de moeda (opcional)
                                  </FieldLabel>
                                  <Input
                                    id="dh-col-currency"
                                    value={currencyColumn}
                                    onChange={(e) => setCurrencyColumn(e.target.value)}
                                    placeholder="Ex.: moeda"
                                    className="h-9 text-xs"
                                  />
                                </div>
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Primary & Secondary Actions */}
                    <div className="flex flex-wrap items-center justify-end gap-3 pt-1">
                      <Button
                        type="button"
                        variant="outline"
                        disabled={
                          stagingBusy ||
                          previewBusy ||
                          !selectedFile ||
                          !institutionCode.trim() ||
                          !externalAccountId.trim() ||
                          !ownershipDeclared
                        }
                        onClick={() => void saveStagingRun()}
                      >
                        {stagingBusy ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                            Salvando staging…
                          </>
                        ) : (
                          <>
                            <Layers className="h-4 w-4" aria-hidden="true" />
                            Salvar staging para revisão
                          </>
                        )}
                      </Button>
                      <Button
                        type="submit"
                        disabled={
                          previewBusy ||
                          !selectedFile ||
                          !institutionCode.trim() ||
                          !externalAccountId.trim() ||
                          !ownershipDeclared
                        }
                      >
                        {previewBusy ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                            Gerando prévia governada…
                          </>
                        ) : (
                          <>
                            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                            Gerar prévia de efeitos (somente leitura)
                          </>
                        )}
                      </Button>
                    </div>
                  </SurfaceCard>
                )}

              {errorMsg && (
                <StatePanel kind="error" compact title="Validação da prévia" description={errorMsg} />
              )}

              {previewInvalidatedNotice && !activePreview && !previewBusy && (
                <div
                  role="status"
                  className="flex flex-wrap items-center gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3.5 py-2.5 text-xs text-foreground"
                >
                  <AlertTriangle
                    className="h-4 w-4 shrink-0 text-warning-foreground"
                    aria-hidden="true"
                  />
                  <span>
                    Os parâmetros de entrada foram alterados. A prévia anterior e seu digest foram
                    invalidados — gere uma nova prévia antes de revisar os efeitos.
                  </span>
                </div>
              )}
            </form>

            {/* STEP 3: Revisar prévia e divergências */}
            {activePreview && (
              <div className="space-y-5 border-t border-border pt-5">
                <section aria-label="Etapa 3: Revisar prévia e divergências" className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-foreground">
                      3. Revisar prévia e divergências
                    </h2>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        tone={activePreview.coverage.state === "COMPLETE" ? "positive" : "warning"}
                      >
                        Cobertura:{" "}
                        {activePreview.coverage.state === "COMPLETE" ? "Completa" : "Incompleta"}
                      </StatusBadge>
                      <StatusBadge tone="neutral">
                        {activePreview.document.valid_rows_parsed} válidas ·{" "}
                        {activePreview.document.invalid_rows_count} inválidas
                      </StatusBadge>
                    </div>
                  </div>

                  {/* Observed file summary (strictly separate from certified ledger) */}
                  {activePreview.observed_totals && (
                    <div className="space-y-2.5 rounded-xl border border-border-subtle bg-surface/50 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-xs font-semibold text-foreground">
                          Resumo observado do arquivo
                        </p>
                        <StatusBadge tone="neutral">
                          Somente arquivo · não altera saldos nem orçamento certificados
                        </StatusBadge>
                      </div>
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <div>
                          <span className="block text-[11px] text-muted-foreground">
                            Período dos lançamentos
                          </span>
                          <span className="text-xs font-medium text-foreground">
                            {activePreview.observed_totals.earliest_entry_date &&
                            activePreview.observed_totals.latest_entry_date
                              ? `${formatBrDate(activePreview.observed_totals.earliest_entry_date)} a ${formatBrDate(activePreview.observed_totals.latest_entry_date)}`
                              : "Sem datas válidas"}
                          </span>
                          {activePreview.source_identity.statement_start_date &&
                            activePreview.source_identity.statement_end_date && (
                              <span className="block text-[11px] text-muted-foreground">
                                Extrato:{" "}
                                {formatBrDate(activePreview.source_identity.statement_start_date)} a{" "}
                                {formatBrDate(activePreview.source_identity.statement_end_date)}
                              </span>
                            )}
                        </div>
                        <div>
                          <span className="block text-[11px] text-muted-foreground">
                            Entradas observadas ({activePreview.observed_totals.inflow_count})
                          </span>
                          <span className="financial-figure text-sm font-semibold text-positive-foreground">
                            {activePreview.observed_totals.inflow_total !== null &&
                            activePreview.observed_totals.currency
                              ? formatMoneyAmount(
                                  activePreview.observed_totals.inflow_total,
                                  activePreview.observed_totals.currency,
                                )
                              : "Moedas mistas"}
                          </span>
                        </div>
                        <div>
                          <span className="block text-[11px] text-muted-foreground">
                            Saídas observadas ({activePreview.observed_totals.outflow_count})
                          </span>
                          <span className="financial-figure text-sm font-semibold text-foreground">
                            {activePreview.observed_totals.outflow_total !== null &&
                            activePreview.observed_totals.currency
                              ? formatMoneyAmount(
                                  activePreview.observed_totals.outflow_total,
                                  activePreview.observed_totals.currency,
                                )
                              : "Moedas mistas"}
                          </span>
                        </div>
                        <div>
                          <span className="block text-[11px] text-muted-foreground">
                            Líquido no arquivo ({activePreview.observed_totals.total_entries} lanç.)
                          </span>
                          <span className="financial-figure text-sm font-semibold text-foreground">
                            {activePreview.observed_totals.net_total !== null &&
                            activePreview.observed_totals.currency
                              ? formatMoneyAmount(
                                  activePreview.observed_totals.net_total,
                                  activePreview.observed_totals.currency,
                                )
                              : "Moedas mistas"}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                    <FinancialKpiCard
                      label="Novos lançamentos"
                      value={String(activePreview.summary.NEW_ENTRY ?? 0)}
                      valueClassName="text-positive-foreground"
                    />
                    <FinancialKpiCard
                      label="Duplicatas exatas"
                      value={String(activePreview.summary.EXACT_DUPLICATE ?? 0)}
                    />
                    <FinancialKpiCard
                      label="Prováveis duplicidades"
                      value={String(activePreview.summary.PROBABLE_DUPLICATE ?? 0)}
                      valueClassName={
                        activePreview.summary.PROBABLE_DUPLICATE
                          ? "text-warning-foreground"
                          : undefined
                      }
                    />
                    <FinancialKpiCard
                      label="Divergências"
                      value={String(
                        (activePreview.summary.IDENTITY_DIVERGENCE ?? 0) +
                          (activePreview.summary.AMOUNT_DIVERGENCE ?? 0) +
                          (activePreview.summary.DATE_DIVERGENCE ?? 0) +
                          (activePreview.summary.INCOMPATIBLE_CURRENCY ?? 0),
                      )}
                      valueClassName={
                        activePreview.divergences.length > 0 ? "text-destructive" : undefined
                      }
                    />
                    <FinancialKpiCard
                      label="Conta não vinculada / Inválidas"
                      value={`${activePreview.summary.UNLINKED_ACCOUNT ?? 0} / ${activePreview.summary.INVALID_ROW ?? 0}`}
                      valueClassName={
                        (activePreview.summary.UNLINKED_ACCOUNT ?? 0) +
                          (activePreview.summary.INVALID_ROW ?? 0) >
                        0
                          ? "text-warning-foreground"
                          : undefined
                      }
                    />
                  </div>
                </section>

                {/* Entries & Divergences Table */}
                <SurfaceCard
                  as="section"
                  aria-label="Lançamentos analisados e divergências"
                  className="space-y-4 p-5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h3 className="text-sm font-semibold text-foreground">
                      Lançamentos analisados ({filteredItems.length})
                    </h3>
                    <SegmentedTabs
                      activeId={effectFilter}
                      onChange={setEffectFilter}
                      ariaLabel="Filtrar prévia por classificação"
                      items={[
                        { id: "ALL", label: "Todos", count: activePreview.items.length },
                        {
                          id: "DIVERGENCES",
                          label: "Divergências / Revisão",
                          count: activePreview.divergences.length,
                        },
                        {
                          id: "DUPLICATES",
                          label: "Duplicidades",
                          count:
                            (activePreview.summary.EXACT_DUPLICATE ?? 0) +
                            (activePreview.summary.PROBABLE_DUPLICATE ?? 0),
                        },
                        {
                          id: "NEW_ENTRY",
                          label: "Novos",
                          count: activePreview.summary.NEW_ENTRY ?? 0,
                        },
                      ]}
                    />
                  </div>

                  {filteredItems.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      Nenhum lançamento nesta classificação.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-border text-[11px] uppercase tracking-wider text-muted-foreground">
                            <th className="py-2 pr-3">Linha</th>
                            <th className="py-2 pr-3">Classificação e origem</th>
                            <th className="py-2 pr-3">Data</th>
                            <th className="py-2 pr-3">Valor</th>
                            <th className="py-2 pr-3">Descrição</th>
                            <th className="py-2">Identificador e comparação</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border-subtle">
                          {filteredItems.map((item) => {
                            const meta = EFFECT_META[item.effect] ?? {
                              label: item.effect,
                              tone: "neutral" as StatusTone,
                            };
                            const reasonText = item.reason_code
                              ? (REASON_LABELS[item.reason_code] ?? null)
                              : null;
                            return (
                              <tr key={`${item.row_number}:${item.row_fingerprint}`}>
                                <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                                  #{item.row_number}
                                </td>
                                <td className="py-2.5 pr-3">
                                  <div className="flex flex-wrap items-center gap-1">
                                    <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                                    <StatusBadge tone="neutral">
                                      {formatOriginBadge(
                                        item.source_namespace,
                                        activePreview.document.file_format,
                                      )}
                                    </StatusBadge>
                                    {admittedFingerprints.has(item.row_fingerprint) && (
                                      <StatusBadge tone="positive">
                                        Registrado (observado)
                                      </StatusBadge>
                                    )}
                                    {item.formula_injection_flagged && (
                                      <StatusBadge tone="warning">Fórmula neutralizada</StatusBadge>
                                    )}
                                  </div>
                                  {reasonText && (
                                    <p className="mt-1 text-[11px] text-muted-foreground">
                                      {reasonText}
                                    </p>
                                  )}
                                </td>
                                <td className="py-2.5 pr-3 whitespace-nowrap">
                                  {formatBrDate(item.effective_date)}
                                </td>
                                <td className="financial-figure py-2.5 pr-3 font-semibold whitespace-nowrap">
                                  {formatMoneyAmount(item.amount, item.currency)}
                                </td>
                                <td className="py-2.5 pr-3 text-foreground">
                                  {item.description || "—"}
                                </td>
                                <td className="py-2.5 text-[11px] text-muted-foreground">
                                  <div className="font-mono">{item.fitid ?? "Sem FITID"}</div>
                                  {item.prior_comparison && (
                                    <div className="mt-0.5 text-warning-foreground">
                                      Já registrado em{" "}
                                      {formatPriorOrigin(
                                        item.prior_comparison.origin,
                                        item.prior_comparison.provider,
                                        item.prior_comparison.row_number,
                                      )}
                                      : {formatBrDate(item.prior_comparison.effective_date)} ·{" "}
                                      {formatMoneyAmount(
                                        item.prior_comparison.amount,
                                        item.prior_comparison.currency,
                                      )}
                                      {item.prior_comparison.description
                                        ? ` · ${item.prior_comparison.description}`
                                        : ""}
                                    </div>
                                  )}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {activePreview.invalid_rows.length > 0 && (
                    <div className="space-y-2 border-t border-border-subtle pt-4">
                      <p className="flex items-center gap-1.5 text-xs font-semibold text-destructive">
                        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                        Linhas inválidas rejeitadas ({activePreview.invalid_rows.length})
                      </p>
                      <ul className="space-y-1 text-xs text-muted-foreground">
                        {activePreview.invalid_rows.map((inv) => (
                          <li key={`${inv.row_number}:${inv.error_code}`}>
                            <span className="font-mono">Linha #{inv.row_number}</span> ·{" "}
                            {INVALID_ROW_ERROR_LABELS[inv.error_code] ?? inv.error_code}
                            {inv.field_name ? ` (campo: ${inv.field_name})` : ""}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </SurfaceCard>

                {/* Data Hub 01.2.1: Explicit Conflict Resolution & Server-Gated Confirmation */}
                {activePreview.run_id && activePreview.confirmation_readiness && (
                  <DataHubConflictAndConfirmSection
                    runId={activePreview.run_id}
                    runState={activePreview.run_state ?? "STAGED"}
                    revision={activePreview.revision ?? 1}
                    previewDigest={activePreview.preview_digest}
                    items={activePreview.items}
                    decisionHistory={activePreview.decision_history ?? []}
                    readiness={activePreview.confirmation_readiness}
                    confirmationResult={activePreview.confirmation_result ?? null}
                    onRunUpdated={(updated) => {
                      setStagedRunPreview(updated as UniversalPreviewResponse);
                      void loadRunsHistory();
                    }}
                    translateError={translateDataHubError}
                  />
                )}

                {/* Governance & Evidence Limits */}
                <SurfaceCard
                  as="section"
                  aria-label="Limites da evidência e da autorização"
                  className="space-y-4 p-5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-foreground">
                      Limites da evidência e autorização
                    </h3>
                    <StatusBadge tone="warning">
                      <Lock className="h-3 w-3" aria-hidden="true" />
                      Somente prévia · sem gravação financeira
                    </StatusBadge>
                  </div>

                  <div className="rounded-xl border border-warning/30 bg-warning/10 p-3.5 text-xs text-foreground">
                    <p className="font-medium">{activePreview.authorization.limits_notice}</p>
                    <p className="mt-1 text-muted-foreground">
                      Nenhum lançamento foi gravado no ledger certificado Pierre (
                      {activePreview.confirmation_contract.financial_writes_performed} fatos
                      observados registrados no Data Hub). Registros observados permanecem separados
                      e não alteram saldos nem o orçamento certificado.
                    </p>
                  </div>

                  {activePreview.coverage.gaps.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                        Lacunas de cobertura identificadas ({activePreview.coverage.gaps.length})
                      </p>
                      <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                        {activePreview.coverage.gaps.map((gap) => (
                          <li key={gap}>{COVERAGE_GAP_LABELS[gap] ?? gap}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <CollapsibleSection
                    title="Detalhes técnicos e proveniência documental"
                    subtitle={`${activePreview.document.parser_id} v${activePreview.document.parser_version}`}
                    defaultOpen={false}
                  >
                    <dl className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
                      <div>
                        <dt className="text-muted-foreground">SHA-256 do documento</dt>
                        <dd className="break-all font-mono text-[11px] text-foreground">
                          {activePreview.document.document_sha256}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Digest da prévia</dt>
                        <dd className="break-all font-mono text-[11px] text-foreground">
                          {activePreview.preview_digest}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Conta externa × Conta canônica</dt>
                        <dd className="text-foreground">
                          {activePreview.source_identity.institution_code} /{" "}
                          {activePreview.source_identity.external_account_id} →{" "}
                          {activePreview.authorization.linked_canonical_account
                            ? `${activePreview.authorization.linked_canonical_account.name} (${activePreview.authorization.link_state})`
                            : "Não vinculada"}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Invariantes de governança</dt>
                        <dd className="flex flex-wrap gap-1.5 pt-0.5">
                          <StatusBadge tone="positive">
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            Sem dedupe automático
                          </StatusBadge>
                          <StatusBadge tone="positive">Sem inferência de parcelas</StatusBadge>
                          <StatusBadge tone="positive">Sem IA generativa</StatusBadge>
                        </dd>
                      </div>
                    </dl>
                  </CollapsibleSection>
                </SurfaceCard>
              </div>
            )}
          </>
        )}
      </div>
    </PageLayout>
  );
}
