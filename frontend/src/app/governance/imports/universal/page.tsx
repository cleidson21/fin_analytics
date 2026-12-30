"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FileSpreadsheet,
  FileUp,
  Layers,
  Loader2,
  Lock,
  Search,
  ShieldCheck,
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
import { cn } from "@/lib/utils";

type UniversalFormatId = "OFX_XML" | "OFX_SGML" | "CSV_VERSIONED";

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
  CROSS_ACCOUNT_IDENTITY_CONFLICT: "Mesma identidade composta (fonte, instituição, conta externa e FITID) já vinculada a outra conta canônica",
};

const DATA_HUB_ERROR_MESSAGES: Record<string, string> = {
  DATA_HUB_FILE_EMPTY: "O arquivo enviado está vazio.",
  DATA_HUB_FILE_TOO_LARGE: "O arquivo excede o limite de 2 MiB permitido no Data Hub 01.",
  DATA_HUB_TOO_MANY_ROWS: "O arquivo excede o limite de 5.000 linhas por prévia.",
  DATA_HUB_ENCODING_UNSUPPORTED: "Codificação de caracteres não suportada ou incompatível com o arquivo.",
  DATA_HUB_UNEXPECTED_CONTENT: "Conteúdo binário ou inesperado recusado pela validação de segurança.",
  DATA_HUB_TRUNCATED_FILE: "O arquivo parece truncado ou possui tags/blocos não fechados.",
  DATA_HUB_XML_UNSAFE_DECLARATION: "XML recusado por conter declaração insegura (DOCTYPE, ENTITY ou stylesheet).",
  DATA_HUB_XML_DEPTH_EXCEEDED: "XML excede o limite máximo de profundidade permitido.",
  DATA_HUB_XML_NODE_LIMIT_EXCEEDED: "XML excede o limite máximo de nós permitido.",
  DATA_HUB_INVALID_OFX_XML: "Estrutura OFX XML inválida.",
  DATA_HUB_INVALID_OFX_SGML: "Cabeçalho ou estrutura OFX SGML legado (OFXHEADER:100) inválida.",
  DATA_HUB_MULTI_ACCOUNT_OFX_UNSUPPORTED: "Arquivo OFX com múltiplas contas ou extratos não é suportado nesta etapa. Exporte um arquivo por conta.",
  DATA_HUB_FORMAT_MISMATCH: "O conteúdo do arquivo não corresponde ao formato selecionado.",
  DATA_HUB_SOURCE_SCOPE_REQUIRED: "Informe instituição, conta externa e moeda ISO (ex.: BRL) válidos.",
  DATA_HUB_INSTITUTION_SCOPE_MISMATCH: "A instituição declarada diverge da instituição informada no documento OFX.",
  DATA_HUB_ACCOUNT_SCOPE_MISMATCH: "A conta externa declarada diverge do ACCTID informado no documento OFX.",
  DATA_HUB_CURRENCY_SCOPE_MISMATCH: "A moeda do documento é inválida ou incompatível.",
  DATA_HUB_INVALID_CSV: "Estrutura CSV inválida ou cabeçalhos vazios.",
  DATA_HUB_DUPLICATE_CSV_HEADERS: "O CSV possui cabeçalhos duplicados ou semanticamente ambíguos (caixa, espaços, acentos ou BOM).",
  DATA_HUB_AMBIGUOUS_CSV_LAYOUT: "Configuração CSV ambígua (delimitador, decimal e milhar não podem coincidir).",
  DATA_HUB_UNKNOWN_CSV_LAYOUT: "Layout versionado de CSV não reconhecido.",
  DATA_HUB_CSV_COLUMNS_MISSING: "Colunas obrigatórias ou mapeadas não foram encontradas no CSV.",
  DATA_HUB_IDENTIFIER_TOO_LONG: "Há identificador FITID acima do limite suportado (255 caracteres).",
  DATA_HUB_DATE_LAYOUT_UNSUPPORTED: "Formato de data informado não é suportado.",
  DATA_HUB_OWNERSHIP_DECLARATION_REQUIRED: "Confirme a declaração explícita de origem voluntária do arquivo.",
  DATA_HUB_ACCOUNT_OWNER_MISMATCH: "A conta canônica selecionada não pertence ao titular autenticado.",
  DATA_HUB_ACCOUNT_NOT_FOUND: "Conta canônica selecionada não encontrada.",
  DATA_HUB_OWNER_SCOPE_DENIED: "Escopo de titularidade não autorizado para esta sessão.",
  DATA_HUB_CONFIRMATION_NOT_AUTHORIZED: "Confirmação operacional bloqueada no ambiente atual (somente prévia).",
  DATA_HUB_SCHEMA_PENDING: "Persistência governada aguardando aplicação autorizada da migration Data Hub.",
  DATA_HUB_LINK_NOT_FOUND: "Vínculo autorizado Data Hub não encontrado.",
  DATA_HUB_LINK_CONFLICT: "Já existe vínculo ativo para esta combinação de fonte, instituição e conta externa.",
  DATA_HUB_AUTHORIZATION_REVOKED_OR_EXPIRED: "Autorização do vínculo foi revogada ou expirou.",
  DATA_HUB_CONFIRM_CAPABILITY_REQUIRED: "Vínculo não possui permissão data_hub.confirm.",
  DATA_HUB_RUN_NOT_FOUND: "Execução de staging não encontrada.",
  DATA_HUB_REVISION_STALE: "A revisão desta execução mudou. Recarregue a prévia antes de continuar.",
  DATA_HUB_LINK_REVISION_STALE: "O vínculo foi alterado após o staging; gere novo staging.",
  DATA_HUB_PREVIEW_STALE: "O ledger foi alterado após a prévia. Recarregue a prévia para recomputar o digest.",
  DATA_HUB_IDEMPOTENCY_CONFLICT: "Chave de idempotência já utilizada com outro conteúdo ou digest.",
  DATA_HUB_DECISIONS_INCOMPLETE: "Resolva todas as prováveis duplicidades e divergências antes de confirmar.",
  DATA_HUB_DIVERGENCE_OVERWRITE_FORBIDDEN: "Divergências não podem sobrescrever registros já existentes no ledger.",
  DATA_HUB_BLOCKING_ERRORS_PRESENT: "Existem linhas inválidas, moeda incompatível ou conta não vinculada.",
  DATA_HUB_AMOUNT_PRECISION_UNSUPPORTED: "Há valor com precisão acima de 2 casas decimais não suportada pela tabela transactions.",
  DATA_HUB_CONFIRMATION_ACK_REQUIRED: "Marque a confirmação explícita do titular antes de confirmar.",
  DATA_HUB_DECISION_INVALID: "Decisão inválida ou motivo insuficiente (mínimo 3 caracteres).",
};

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

  // Step 1–4 state
  const [fileFormat, setFileFormat] = useState<UniversalFormatId>("OFX_XML");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [institutionCode, setInstitutionCode] = useState("");
  const [externalAccountId, setExternalAccountId] = useState("");
  const [declaredCurrency, setDeclaredCurrency] = useState("BRL");
  const [canonicalAccountId, setCanonicalAccountId] = useState("");
  const [ownershipDeclared, setOwnershipDeclared] = useState(false);

  // Step 5 CSV state
  const [layoutId, setLayoutId] = useState("finanalytics.csv.generic.v1");
  const [delimiter, setDelimiter] = useState(";");
  const [decimalSeparator, setDecimalSeparator] = useState(",");
  const [thousandsSeparator, setThousandsSeparator] = useState("");
  const [dateFormat, setDateFormat] = useState("%d/%m/%Y");
  const [encoding, setEncoding] = useState("utf-8");
  const [dateColumn, setDateColumn] = useState("data");
  const [amountColumn, setAmountColumn] = useState("valor");
  const [descriptionColumn, setDescriptionColumn] = useState("descricao");
  const [fitidColumn, setFitidColumn] = useState("");
  const [typeColumn, setTypeColumn] = useState("");
  const [currencyColumn, setCurrencyColumn] = useState("");
  const [csvInspection, setCsvInspection] = useState<CsvInspectResponse | null>(null);
  const [inspectBusy, setInspectBusy] = useState(false);

  // Step 6–8 Preview state + P2 invalidation & stale async response guards
  const [preview, setPreview] = useState<UniversalPreviewResponse | null>(null);
  const [previewSignature, setPreviewSignature] = useState<string | null>(null);
  const [previewInvalidatedNotice, setPreviewInvalidatedNotice] = useState(false);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [effectFilter, setEffectFilter] = useState<string>("ALL");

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
    const spec = capabilities?.csv_layouts.find((l) => l.layout_id === nextLayoutId);
    if (!spec) return;
    setDelimiter(spec.delimiter);
    setDecimalSeparator(spec.decimal_separator);
    setThousandsSeparator(spec.thousands_separator ?? "");
    setDateFormat(spec.date_format);
    setEncoding(spec.encoding);
    setDateColumn(spec.default_mapping.date_column);
    setAmountColumn(spec.default_mapping.amount_column);
    setDescriptionColumn(spec.default_mapping.description_column);
    setFitidColumn(spec.default_mapping.fitid_column ?? "");
    setTypeColumn(spec.default_mapping.type_column ?? "");
    setCurrencyColumn(spec.default_mapping.currency_column ?? "");
    setCsvInspection(null);
    setPreview(null);
  }

  function handleFileChange(file: File | null) {
    setSelectedFile(file);
    setCsvInspection(null);
    setPreview(null);
    setErrorMsg(null);
    if (file && file.size > MAX_UPLOAD_BYTES) {
      setErrorMsg(DATA_HUB_ERROR_MESSAGES.DATA_HUB_FILE_TOO_LARGE);
    }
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
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("file_format", fileFormat);
      formData.append("institution_code", institutionCode.trim());
      formData.append("external_account_id", externalAccountId.trim());
      formData.append("declared_currency", declaredCurrency.trim().toUpperCase());
      formData.append("ownership_declaration_acknowledged", ownershipDeclared ? "true" : "false");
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
    if (workspaceTab === "history") void loadRunsHistory();
  }, [workspaceTab, loadLinks, loadRunsHistory]);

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
              Data Hub 01 · Prévia governada
            </StatusBadge>
            <StatusBadge tone="warning">
              <Lock className="h-3 w-3" aria-hidden="true" />
              Confirmação financeira desativada
            </StatusBadge>
          </div>

          <ContextualHelp
            label="Sobre a fronteira de autorização do Data Hub 01"
            variant="popover"
            icon="info"
            title="Importação universal sem escrita financeira"
          >
            <p>
              Esta etapa valida formatos OFX XML, OFX SGML legado e CSV versionado em modo
              exclusivamente de prévia. Nenhum registro financeiro é gravado no banco operacional.
            </p>
            <p>
              A autorização de prévia é independente dos certificados Pierre e Wealth D3. Um
              identificador declarado no arquivo não comprova titularidade isoladamente.
            </p>
          </ContextualHelp>
        </div>

        {capError && (
          <StatePanel
            kind="error"
            compact
            title="Não foi possível carregar as capacidades do Data Hub 01"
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
              { id: "links", label: "Vínculos autorizados", count: accountLinks.length || undefined },
              { id: "history", label: "Histórico de execuções", count: runsHistory.length || undefined },
            ]}
          />
          {stagedRunPreview && workspaceTab === "preview" && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setStagedRunPreview(null)}
            >
              Limpar staging carregado
            </Button>
          )}
        </div>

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
        <form onSubmit={(e) => void runPreview(e)} className="space-y-5">
          {/* Step 1: Selecionar formato */}
          <SurfaceCard as="section" aria-label="1. Selecionar formato" className="space-y-4 p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground">1. Selecionar formato</h2>
              <span className="text-xs text-muted-foreground">Limite: 2 MiB · 5.000 linhas</span>
            </div>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              {(
                capabilities?.formats ?? [
                  {
                    id: "OFX_XML" as UniversalFormatId,
                    label: "OFX XML (2.x)",
                    description: "XML UTF-8 com proteção DTD/XXE e limite de profundidade.",
                    extensions: [".ofx", ".xml"],
                  },
                  {
                    id: "OFX_SGML" as UniversalFormatId,
                    label: "OFX SGML legado (1.x)",
                    description: "Cabeçalho OFXHEADER:100 / DATA:OFXSGML com parser estrutural.",
                    extensions: [".ofx"],
                  },
                  {
                    id: "CSV_VERSIONED" as UniversalFormatId,
                    label: "CSV com layout versionado",
                    description: "Delimitador, decimal, data e mapeamento explícito de colunas.",
                    extensions: [".csv", ".txt"],
                  },
                ]
              ).map((fmt) => {
                const selected = fileFormat === fmt.id;
                return (
                  <button
                    key={fmt.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => {
                      setFileFormat(fmt.id);
                      setCsvInspection(null);
                      setPreview(null);
                      setErrorMsg(null);
                    }}
                    className={cn(
                      "rounded-xl border p-3.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      selected
                        ? "border-brand/50 bg-brand-subtle/70 text-foreground"
                        : "border-border bg-surface/40 text-muted-foreground hover:bg-accent hover:text-foreground",
                    )}
                  >
                    <span className="block text-xs font-semibold text-foreground">{fmt.label}</span>
                    <span className="mt-1 block text-xs leading-snug text-muted-foreground">
                      {fmt.description}
                    </span>
                  </button>
                );
              })}
            </div>
          </SurfaceCard>

          {/* Step 2 & 3 & 4: Arquivo, Origem e Vínculo de Conta */}
          <SurfaceCard
            as="section"
            aria-label="2. Anexar arquivo, identificar origem e vincular conta"
            className="space-y-5 p-5"
          >
            <div className="space-y-3">
              <h2 className="text-sm font-semibold text-foreground">2. Anexar arquivo</h2>
              <label
                htmlFor="data-hub-file-input"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const dropped = e.dataTransfer.files?.[0] ?? null;
                  handleFileChange(dropped);
                }}
                className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-border bg-surface/40 px-4 py-6 text-center transition-colors hover:border-brand/50 hover:bg-surface/70"
              >
                <FileUp className="h-6 w-6 text-brand" aria-hidden="true" />
                <span className="text-xs font-medium text-foreground">
                  {selectedFile
                    ? `${selectedFile.name} (${(selectedFile.size / 1024).toFixed(1)} KiB)`
                    : "Arraste o arquivo OFX ou CSV aqui, ou clique para selecionar"}
                </span>
                <span className="text-[11px] text-muted-foreground">
                  O arquivo é analisado em memória sem persistir registros financeiros.
                </span>
                <input
                  id="data-hub-file-input"
                  type="file"
                  accept=".ofx,.xml,.csv,.txt"
                  className="sr-only"
                  onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>

            <div className="space-y-3 border-t border-border-subtle pt-4">
              <h2 className="text-sm font-semibold text-foreground">
                3. Identificar origem externa e 4. Vincular conta canônica (opcional)
              </h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <FieldLabel htmlFor="dh-institution">Instituição externa</FieldLabel>
                  <Input
                    id="dh-institution"
                    required
                    placeholder="Ex.: 0341 ou BANCO_BR"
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
                <div>
                  <FieldLabel htmlFor="dh-canonical-account">
                    Conta canônica FinAnalytics
                  </FieldLabel>
                  <Select
                    id="dh-canonical-account"
                    value={canonicalAccountId}
                    onChange={(e) => setCanonicalAccountId(e.target.value)}
                    disabled={capLoading}
                    className="h-9 text-xs"
                  >
                    <option value="">Não vincular (somente análise do arquivo)</option>
                    {(capabilities?.canonical_accounts ?? []).map((acct) => (
                      <option key={acct.account_id} value={acct.account_id}>
                        {acct.name} ({acct.currency_code} · {acct.provider})
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border-subtle bg-surface/50 p-3 text-xs text-foreground">
                <input
                  id="dh-ownership-ack"
                  type="checkbox"
                  checked={ownershipDeclared}
                  onChange={(e) => setOwnershipDeclared(e.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-brand"
                />
                <span>
                  Declaro que este arquivo foi exportado voluntariamente por mim e reconheço que o
                  identificador presente no documento não comprova titularidade isoladamente.
                </span>
              </label>
            </div>
          </SurfaceCard>

          {/* Step 5: Conferir colunas e mapeamento (CSV) */}
          {fileFormat === "CSV_VERSIONED" && (
            <SurfaceCard
              as="section"
              aria-label="5. Conferir colunas e mapeamento CSV"
              className="space-y-4 p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <FileSpreadsheet className="h-4 w-4 text-brand" aria-hidden="true" />
                  <h2 className="text-sm font-semibold text-foreground">
                    5. Conferir layout versionado e mapeamento CSV
                  </h2>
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
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      Inspecionando cabeçalho…
                    </>
                  ) : (
                    <>
                      <Search className="h-3.5 w-3.5" aria-hidden="true" />
                      Inspecionar colunas do CSV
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
                  <FieldLabel htmlFor="dh-csv-thousands">Separador de milhar</FieldLabel>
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
                    onChange={(e) => setEncoding(e.target.value)}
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
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-border-subtle bg-surface/60 p-3 text-xs"
                >
                  <StatusBadge tone="positive">
                    {csvInspection.columns.length} colunas · {csvInspection.data_row_count} linhas
                  </StatusBadge>
                  {csvInspection.formula_cells_flagged > 0 && (
                    <StatusBadge tone="warning">
                      {csvInspection.formula_cells_flagged} célula(s) com prefixo de fórmula detectada(s)
                    </StatusBadge>
                  )}
                  <span className="font-mono text-[11px] text-muted-foreground">
                    Colunas: {csvInspection.columns.join(", ")}
                  </span>
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 border-t border-border-subtle pt-4 sm:grid-cols-2 lg:grid-cols-3">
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
                  <FieldLabel htmlFor="dh-col-fitid">Coluna FITID / ID (opcional)</FieldLabel>
                  <Input
                    id="dh-col-fitid"
                    value={fitidColumn}
                    onChange={(e) => setFitidColumn(e.target.value)}
                    placeholder="Ex.: fitid ou Identificador"
                    className="h-9 text-xs"
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="dh-col-type">Coluna de tipo (opcional)</FieldLabel>
                  <Input
                    id="dh-col-type"
                    value={typeColumn}
                    onChange={(e) => setTypeColumn(e.target.value)}
                    placeholder="Ex.: tipo"
                    className="h-9 text-xs"
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="dh-col-currency">Coluna de moeda (opcional)</FieldLabel>
                  <Input
                    id="dh-col-currency"
                    value={currencyColumn}
                    onChange={(e) => setCurrencyColumn(e.target.value)}
                    placeholder="Ex.: moeda"
                    className="h-9 text-xs"
                  />
                </div>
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
              <AlertTriangle className="h-4 w-4 shrink-0 text-warning-foreground" aria-hidden="true" />
              <span>
                Os parâmetros de entrada foram alterados. A prévia anterior e seu digest foram
                invalidados — gere uma nova prévia antes de revisar os efeitos.
              </span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-end gap-3">
            {accountLinks.some((l) => l.state === "ACTIVE") && (
              <Select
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
                className="h-9 w-64 text-xs"
              >
                <option value="">Sem vínculo dedicado (somente prévia)</option>
                {accountLinks
                  .filter((l) => l.state === "ACTIVE")
                  .map((l) => (
                    <option key={l.link_id} value={l.link_id}>
                      {l.source_namespace} · {l.institution_code}/{l.external_account_id}
                    </option>
                  ))}
              </Select>
            )}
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
        </form>

        {/* Step 6, 7 & 8: Governed Preview, Divergences & Authorization Limits */}
        {activePreview && (
          <div className="space-y-5 border-t border-border pt-5">
            {/* Step 6: KPI Summary */}
            <section aria-label="6. Resumo da prévia governada" className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-foreground">
                  6. Prévia governada de efeitos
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
                    activePreview.summary.PROBABLE_DUPLICATE ? "text-warning-foreground" : undefined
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

            {/* Step 7: Examine Divergences & Entries */}
            <SurfaceCard
              as="section"
              aria-label="7. Examinar lançamentos e divergências"
              className="space-y-4 p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-sm font-semibold text-foreground">
                  7. Lançamentos analisados e divergências ({filteredItems.length})
                </h2>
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
                        <th className="py-2 pr-3">Classificação</th>
                        <th className="py-2 pr-3">Data</th>
                        <th className="py-2 pr-3">Valor (Decimal)</th>
                        <th className="py-2 pr-3">Descrição</th>
                        <th className="py-2">FITID / Comparação</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {filteredItems.map((item) => {
                        const meta = EFFECT_META[item.effect] ?? {
                          label: item.effect,
                          tone: "neutral" as StatusTone,
                        };
                        return (
                          <tr key={`${item.row_number}:${item.row_fingerprint}`}>
                            <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                              #{item.row_number}
                            </td>
                            <td className="py-2.5 pr-3">
                              <div className="flex flex-wrap items-center gap-1">
                                <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                                {admittedFingerprints.has(item.row_fingerprint) && (
                                  <StatusBadge tone="positive">Confirmado no ledger</StatusBadge>
                                )}
                                {item.formula_injection_flagged && (
                                  <StatusBadge tone="warning">Fórmula neutralizada</StatusBadge>
                                )}
                              </div>
                            </td>
                            <td className="py-2.5 pr-3 whitespace-nowrap">
                              {formatBrDate(item.effective_date)}
                            </td>
                            <td className="financial-figure py-2.5 pr-3 font-semibold whitespace-nowrap">
                              {formatMoneyAmount(item.amount, item.currency)}
                            </td>
                            <td className="py-2.5 pr-3 text-foreground">{item.description || "—"}</td>
                            <td className="py-2.5 text-[11px] text-muted-foreground">
                              <div className="font-mono">{item.fitid ?? "Sem FITID"}</div>
                              {item.prior_comparison && (
                                <div className="mt-0.5 text-warning-foreground">
                                  Anterior ({item.prior_comparison.origin}):{" "}
                                  {formatBrDate(item.prior_comparison.effective_date)} ·{" "}
                                  {formatMoneyAmount(
                                    item.prior_comparison.amount,
                                    item.prior_comparison.currency,
                                  )}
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
                      <li key={`${inv.row_number}:${inv.error_code}`} className="font-mono">
                        Linha #{inv.row_number} · {inv.error_code}
                        {inv.field_name ? ` (${inv.field_name})` : ""}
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

            {/* Step 8: Limits of Evidence & Authorization (NO operational confirm button!) */}
            <SurfaceCard
              as="section"
              aria-label="8. Limites da evidência e da autorização"
              className="space-y-4 p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-foreground">
                  8. Limites da evidência, cobertura e autorização
                </h2>
                <StatusBadge tone="warning">
                  <Lock className="h-3 w-3" aria-hidden="true" />
                  Confirmação indisponível no Data Hub 01
                </StatusBadge>
              </div>

              <div className="rounded-xl border border-warning/30 bg-warning/10 p-3.5 text-xs text-foreground">
                <p className="font-medium">{activePreview.authorization.limits_notice}</p>
                <p className="mt-1 text-muted-foreground">
                  Nenhum lançamento foi gravado no ledger certificado ({activePreview.confirmation_contract.financial_writes_performed}{" "}
                  fatos observados registrados no Data Hub). Esta superfície não exibe botão de confirmação operacional até que o
                  contrato de confirmação dedicado seja autorizado.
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
                    <dt className="text-muted-foreground">Digest da prévia (contrato futuro)</dt>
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
