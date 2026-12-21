import type { StatusTone } from "@/components/ui/StatusBadge";
import { formatBrDate } from "@/lib/formatters";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

export type ImportRecoveryState =
  | "AVAILABLE_FOR_EXPLICIT_RESUME"
  | "BLOCKED"
  | "NOT_APPLICABLE";

export interface ImportRecoveryInfo {
  state: ImportRecoveryState;
  reason: string | null;
  requires_explicit_acknowledgement?: boolean;
}

export interface ResumeImportResponse {
  run_id: string;
  state: string;
  already_resumed: boolean;
  source_sha256?: string;
}

export type ImportLifecycleKey =
  | "RESUMABLE"
  | "AWAITING_REVIEW"
  | "WITH_DIVERGENCES"
  | "COMPLETED"
  | "INTERRUPTED_OR_DISCARDED";

export interface ImportLifecyclePresentation {
  key: ImportLifecycleKey;
  label: string;
  tone: StatusTone;
  summary: string;
}

export function classifyImportLifecycle(input: {
  status: string;
  recovery?: ImportRecoveryInfo | null;
  hasDivergences?: boolean;
}): ImportLifecyclePresentation {
  const status = input.status.toUpperCase();

  if (input.recovery?.state === "AVAILABLE_FOR_EXPLICIT_RESUME") {
    return {
      key: "RESUMABLE",
      label: "Pode ser retomada",
      tone: "info",
      summary:
        "A revisão foi interrompida antes da confirmação, mas o arquivo em staging foi preservado e pode ser retomado para nova análise.",
    };
  }

  if (status === "RUNNING" || status === "AWAITING_CONFIRMATION" || status === "PENDING") {
    if (input.hasDivergences) {
      return {
        key: "WITH_DIVERGENCES",
        label: "Com divergências",
        tone: "warning",
        summary:
          "Existem diferenças entre o arquivo e os registros já gravados na conta. Revise cada ocorrência antes de decidir.",
      };
    }
    return {
      key: "AWAITING_REVIEW",
      label: "Aguardando revisão",
      tone: "warning",
      summary:
        "Arquivo carregado em staging. Execute a análise de efeitos na conta antes de confirmar a importação.",
    };
  }

  if (status === "PARTIAL" || (input.hasDivergences && (status === "SUCCESS" || status === "CONFIRMED"))) {
    return {
      key: "WITH_DIVERGENCES",
      label: "Concluída com divergências",
      tone: "info",
      summary:
        "Importação aplicada com divergências mantidas em aberto para acompanhamento separado.",
    };
  }

  if (status === "SUCCESS" || status === "CONFIRMED") {
    return {
      key: "COMPLETED",
      label: "Concluída",
      tone: "positive",
      summary: "Importação confirmada e registrada na conta de destino.",
    };
  }

  return {
    key: "INTERRUPTED_OR_DISCARDED",
    label: status === "CANCELLED" || status === "CANCELED" ? "Descartada" : "Interrompida ou descartada",
    tone: status === "CANCELLED" || status === "CANCELED" ? "neutral" : "negative",
    summary:
      "Importação interrompida ou descartada antes da confirmação. O staging é preservado para auditoria.",
  };
}

const RECOVERY_REASON_LABELS: Record<string, string> = {
  RECORDED_CANCELLATION:
    "Revisão descartada anteriormente, com os dados originais preservados em staging.",
  LEGACY_FAILED_WITH_INTACT_STAGING:
    "Execução interrompida antes da confirmação, com os dados originais íntegros em staging.",
  SOURCE_TYPE_NOT_RECOVERABLE:
    "A retomada de revisão está disponível apenas para importações MyProfit de Evolução e Proventos.",
  RUN_NOT_FAILED: "Esta execução não está em estado interrompido ou descartado.",
  RUN_ALREADY_HAS_FINANCIAL_ROWS:
    "Esta execução já possui registros gravados na carteira e não pode ser retomada.",
  CONFIRMATION_ERROR_REQUIRES_REVIEW:
    "Houve erro durante a tentativa anterior de confirmação; revise o arquivo e envie uma nova importação.",
  PRIOR_CONFIRMATION_EVIDENCE_PRESENT:
    "Já existe evidência de confirmação anterior associada a esta execução.",
  SOURCE_HASH_UNAVAILABLE:
    "A verificação de integridade do arquivo original não está disponível para esta execução.",
  PARSE_REPORT_INVALID:
    "A leitura inicial do arquivo apresentou erros bloqueantes que impedem a retomada.",
  STAGING_INCOMPLETE:
    "Os registros preservados em staging estão incompletos para retomar a revisão com segurança.",
  STAGING_ORDINAL_INVALID:
    "A sequência de linhas preservada em staging está inconsistente.",
  STAGING_LINE_IDENTITY_AMBIGUOUS:
    "A identificação das linhas originais em staging está ambígua.",
  STAGING_FINANCIAL_IDENTITY_AMBIGUOUS:
    "Há registros com identidade financeira ambígua nos dados preservados em staging.",
};

export function translateRecoveryReason(reason: string | null | undefined): string {
  if (!reason) return "Verifique os detalhes da execução para continuar.";
  return RECOVERY_REASON_LABELS[reason] ?? "Retomada indisponível para esta execução.";
}

const CONFLICT_REASON_LABELS: Record<string, string> = {
  PAYMENT_AMOUNT_DIFFERS:
    "O valor recebido no novo arquivo é diferente do valor já registrado para este mesmo provento.",
  EVENT_VALUES_DIFFER:
    "Quantidade, valor por cota ou indicadores do provento diferem do registro já gravado.",
  MONTHLY_VALUES_DIFFER:
    "Os valores mensais deste arquivo diferem dos valores já registrados nesta competência.",
  EVOLUTION_VERSIONS_NOT_COMPARABLE:
    "Esta competência não é comparável integralmente entre a versão registrada e o novo arquivo (escopo, moeda, origem ou data incompatíveis).",
  POSITION_DIFFERS_OR_MANUAL:
    "A posição informada difere do registro existente nesta data ou possui ajuste manual anterior.",
  INVALID_POSITION:
    "Os dados desta posição estão incompletos ou em formato incompatível no arquivo.",
  AMBIGUOUS_ASSET_IDENTITY:
    "Mais de um ativo na conta corresponde a este identificador.",
  AMBIGUOUS_DESTINATION:
    "Mais de um registro já gravado na conta corresponde a este mesmo evento ou competência.",
  DUPLICATE_SOURCE_IDENTITY:
    "O arquivo contém mais de uma linha para o mesmo evento ou competência.",
  SOURCE_ABSENCE_OR_LEGACY_STORAGE_SCALE:
    "Registro já existe na conta; a diferença observada é apenas de arredondamento ou campos ausentes no arquivo.",
  AUXILIARY_FIELDS_OR_LEGACY_STORAGE_SCALE:
    "Evento já existe na conta; a diferença observada está apenas em campos auxiliares ou arredondamento.",
};

export function translateImportLineReason(reason: string | null | undefined): string {
  if (!reason) return "—";
  return CONFLICT_REASON_LABELS[reason] ?? reason;
}

export function formatCompetenceMonth(value: string | null | undefined): string {
  if (!value) return "—";
  const match = value.trim().match(/^(\d{4})-(\d{2})$/);
  if (match) return `${match[2]}/${match[1]}`;
  return formatBrDate(value);
}

export function formatExactDecimalPtBr(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "Indisponível";
  const text = String(value).trim();
  const match = text.match(/^([+-]?)(\d+)(?:\.(\d+))?$/);
  if (!match) return text;
  const [, sign, intPart, fracPart] = match;
  const groupedInt = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  if (!fracPart) return `${sign}${groupedInt}`;
  const trimmedFrac = fracPart.length <= 2 ? fracPart.padEnd(2, "0") : fracPart.replace(/0+$/, "");
  return trimmedFrac ? `${sign}${groupedInt},${trimmedFrac}` : `${sign}${groupedInt}`;
}

export function formatCurrencyHint(currency: string | null | undefined, fallback: string): string {
  if (!currency || !currency.trim()) return fallback;
  const normalized = currency.trim().toUpperCase();
  if (normalized === "BRL" || normalized === "R$") return "BRL";
  if (normalized === "USD" || normalized === "US$") return "USD";
  return normalized;
}

export function translateResumeError(error: unknown): string {
  const raw = error instanceof Error ? error.message : "";
  if (raw.includes("SOURCE_HASH_CHANGED")) {
    return "A verificação de integridade do arquivo foi alterada. Recarregue os detalhes da execução antes de tentar novamente.";
  }
  if (raw.includes("RUN_RECOVERY_BLOCKED")) {
    return "Esta importação não está mais elegível para retomada. Recarregue a página para verificar o status atual.";
  }
  if (raw.includes("EXPLICIT_RESUME_ACK_REQUIRED")) {
    return "É necessário confirmar explicitamente a retomada antes de continuar.";
  }
  return raw || "Não foi possível retomar a revisão desta importação.";
}

export async function resumeImportRun(
  runId: string,
  expectedSourceSha256: string,
): Promise<ResumeImportResponse> {
  const checksum = expectedSourceSha256.trim();
  if (!/^[0-9a-f]{64}$/i.test(checksum)) {
    throw new Error("Verificação de integridade do arquivo ausente ou inválida.");
  }
  return requestLedgerFromAPI<ResumeImportResponse>(
    `/governance/imports/${encodeURIComponent(runId)}/resume`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        expected_source_sha256: checksum,
        acknowledge_resume: true,
      }),
    },
  );
}

// ---------------------------------------------------------------------------
// D1 — MyProfit Evolução competence review contracts & helpers
// ---------------------------------------------------------------------------

export type EvolutionReviewAction = "KEEP_EXISTING" | "ADMIT_SOURCE";
export type EvolutionPeriodState = "OPEN_MONTH" | "CLOSED_MONTH";

export interface EvolutionFieldDiff {
  existing: string | null;
  source: string | null;
  match: string;
}

export interface EvolutionConflictComparison {
  reference_month: string;
  fields: Record<string, EvolutionFieldDiff>;
  existing_run_id: string | null;
  source_run_id: string | null;
}

export interface EvolutionDecisionDraft {
  action?: EvolutionReviewAction;
  reason: string;
}

export interface EvolutionDecisionPayload {
  source_line_no: number;
  decision_fingerprint: string;
  action: EvolutionReviewAction;
  reason: string;
}

export const EVOLUTION_FIELD_META: Record<string, { label: string; kind: "money" | "percent" }> = {
  patrimonio: { label: "Patrimônio", kind: "money" },
  compras: { label: "Compras", kind: "money" },
  vendas: { label: "Vendas", kind: "money" },
  op_finalizadas: { label: "Operações finalizadas", kind: "money" },
  proventos: { label: "Proventos", kind: "money" },
  pct_mensal: { label: "Rentabilidade mensal", kind: "percent" },
  pct_acumulada: { label: "Rentabilidade acumulada", kind: "percent" },
  ibov_mensal: { label: "IBOV mensal", kind: "percent" },
  ibov_acumulado: { label: "IBOV acumulado", kind: "percent" },
  cdi_mensal: { label: "CDI mensal", kind: "percent" },
  cdi_acumulado: { label: "CDI acumulado", kind: "percent" },
  ipca_mensal: { label: "IPCA mensal", kind: "percent" },
  ipca_acumulado: { label: "IPCA acumulado", kind: "percent" },
  ifix_mensal: { label: "IFIX mensal", kind: "percent" },
  ifix_acumulado: { label: "IFIX acumulado", kind: "percent" },
  sp_mensal: { label: "S&P 500 mensal", kind: "percent" },
  sp_acumulado: { label: "S&P 500 acumulado", kind: "percent" },
  idiv_mensal: { label: "IDIV mensal", kind: "percent" },
  idiv_acumulado: { label: "IDIV acumulado", kind: "percent" },
};

export function isEvolutionConflictComparison(
  value: unknown,
): value is EvolutionConflictComparison {
  return (
    typeof value === "object" &&
    value !== null &&
    "fields" in value &&
    typeof (value as { fields?: unknown }).fields === "object" &&
    (value as { fields?: unknown }).fields !== null
  );
}

export function translatePeriodState(state: string | null | undefined): {
  label: string;
  tone: StatusTone;
} {
  if (state === "OPEN_MONTH") return { label: "Mês em aberto", tone: "warning" };
  if (state === "CLOSED_MONTH") return { label: "Mês encerrado", tone: "neutral" };
  return { label: "Competência", tone: "neutral" };
}

export function translateEvolutionAction(action: EvolutionReviewAction): string {
  return action === "KEEP_EXISTING" ? "Manter informação anterior" : "Atualizar competência";
}

export function formatEvolutionFieldValue(
  field: string,
  raw: string | null | undefined,
  currency: string | null | undefined,
): string {
  if (raw === null || raw === undefined || raw === "") return "Não informado";
  const meta = EVOLUTION_FIELD_META[field];
  const formatted = formatExactDecimalPtBr(raw);
  if (meta?.kind === "percent") {
    return `${formatted}%`;
  }
  if (meta?.kind === "money") {
    const cur = currency?.trim().toUpperCase();
    if (cur === "BRL") return `R$ ${formatted}`;
    if (cur === "USD") return `US$ ${formatted}`;
    if (cur === "EUR") return `€ ${formatted}`;
    return cur ? `${cur} ${formatted}` : formatted;
  }
  return formatted;
}

export interface TranslatedEvolutionError {
  message: string;
  invalidatePreview: boolean;
  code: string | null;
}

export function translateEvolutionReviewError(error: unknown): TranslatedEvolutionError {
  const errObj = typeof error === "object" && error !== null ? (error as { status?: unknown; code?: unknown }) : null;
  const status = typeof errObj?.status === "number" ? errObj.status : null;
  const code = typeof errObj?.code === "string" ? errObj.code : null;
  const rawMessage = error instanceof Error ? error.message : "";
  const combined = `${code ?? ""} ${rawMessage}`;

  if (combined.includes("EVOLUTION_REVISION_SCHEMA_PENDING")) {
    return {
      code: "EVOLUTION_REVISION_SCHEMA_PENDING",
      invalidatePreview: false,
      message:
        "A gravação de revisões de Evolução aguarda a ativação da migration de revisões no banco de dados (EVOLUTION_REVISION_SCHEMA_PENDING). Nenhuma alteração foi gravada.",
    };
  }

  if (
    status === 403 ||
    combined.includes("WEALTH_SCOPE_UNAVAILABLE") ||
    combined.includes("escopo patrimonial")
  ) {
    return {
      code: code ?? "WEALTH_SCOPE_FORBIDDEN",
      invalidatePreview: false,
      message:
        "Acesso bloqueado pelo escopo patrimonial: verifique a conta selecionada e a autorização de escrita de Investimentos.",
    };
  }

  if (
    combined.includes("EVOLUTION_REVIEW_STALE_OR_UNACKNOWLEDGED") ||
    combined.includes("EVOLUTION_REVIEW_INELIGIBLE_OR_STALE") ||
    combined.includes("Prévia da revisão ausente ou desatualizada") ||
    combined.includes("MYPROFIT_DESTINATION_CONFLICT") ||
    combined.includes("revisão diferente")
  ) {
    return {
      code: code ?? "EVOLUTION_REVIEW_STALE",
      invalidatePreview: true,
      message:
        "A revisão ficou desatualizada porque a carteira ou uma competência foi alterada desde a última análise. A prévia anterior foi invalidada — execute novamente 'Analisar efeitos nesta conta' para recalcular.",
    };
  }

  if (combined.includes("EVOLUTION_REVIEW_INCOMPLETE")) {
    return {
      code: "EVOLUTION_REVIEW_INCOMPLETE",
      invalidatePreview: false,
      message:
        "Todas as competências em conflito precisam de uma decisão individual (manter ou atualizar) com motivo preenchido antes de recalcular os efeitos.",
    };
  }

  if (status === 422) {
    return {
      code: code ?? "EVOLUTION_REVIEW_INVALID",
      invalidatePreview: false,
      message:
        rawMessage ||
        "As decisões informadas são incompatíveis com esta importação. Revise os campos e tente novamente.",
    };
  }

  if (status === 409) {
    return {
      code: code ?? "EVOLUTION_REVIEW_CONFLICT",
      invalidatePreview: true,
      message:
        rawMessage ||
        "Conflito de estado ao processar a revisão. Execute uma nova análise de efeitos antes de tentar novamente.",
    };
  }

  return {
    code,
    invalidatePreview: false,
    message: rawMessage || "Não foi possível processar a revisão de competências.",
  };
}

export interface D7EvidencePreviewResponse {
  contract: string;
  state: string;
  run_id: string;
  account_id: string;
  source_rows: number;
  recorded_sha256: string | null;
  independently_recalculated_sha256: string;
  export_scope: { value: string; authority: string };
  presentation_currency: { value: string; authority: string };
  previously_bound: boolean;
  already_bound?: boolean;
  digest: string;
}

export interface D7BaselineEffect {
  reference_month: string;
  changed_fields: string[];
  before: Record<string, string | null>;
  after: Record<string, string | null>;
}

export interface D7BaselinePreviewResponse {
  contract: string;
  state: string;
  run_id: string;
  account_id: string;
  authority: string;
  reconciled_10_5_b: boolean;
  prior_equivalence_certified: boolean;
  recorded_sha256: string | null;
  independently_recalculated_sha256: string;
  export_scope: { value: string; authority: string };
  presentation_currency: { value: string; authority: string };
  source_rows: number;
  changed_months: number;
  effects: D7BaselineEffect[];
  digest: string;
}

export interface D7BaselineConfirmResponse {
  state: string;
  already_confirmed: boolean;
  transition_id: string;
}

export interface TranslatedD7Error {
  code: string | null;
  message: string;
  invalidatePreview: boolean;
}

const D7_ERROR_MESSAGES: Record<string, { message: string; invalidatePreview?: boolean }> = {
  D7_SCHEMA_PENDING: {
    message:
      "A regularização D7 aguarda a ativação da migration de evidência/base observada no banco de dados (D7_SCHEMA_PENDING). Nenhum dado foi alterado.",
  },
  D7_STAGING_VALUES_MISMATCH: {
    message:
      "Os valores do arquivo selecionado divergem do staging registrado para esta execução (D7_STAGING_VALUES_MISMATCH). Selecione o arquivo original exato deste run.",
    invalidatePreview: true,
  },
  D7_FILE_HASH_MISMATCH: {
    message:
      "A assinatura SHA-256 do arquivo não corresponde ao hash original registrado para esta execução (D7_FILE_HASH_MISMATCH).",
    invalidatePreview: true,
  },
  D7_COMPLETE_UNIVERSE_REQUIRED: {
    message:
      "Para estabelecer nova base observada, o arquivo precisa cobrir exatamente todas as competências atualmente ativas na conta (D7_COMPLETE_UNIVERSE_REQUIRED).",
    invalidatePreview: true,
  },
  D7_BASELINE_PREVIEW_STALE: {
    message:
      "A prévia da nova base ficou obsoleta após alteração na conta ou nos parâmetros (D7_BASELINE_PREVIEW_STALE). Gere uma nova prévia antes de confirmar.",
    invalidatePreview: true,
  },
  D7_EVIDENCE_PREVIEW_STALE: {
    message:
      "A prévia de vínculo documental ficou obsoleta (D7_EVIDENCE_PREVIEW_STALE). Recalcule a prévia antes de confirmar.",
    invalidatePreview: true,
  },
  D7_EXPLICIT_ACK_REQUIRED: {
    message:
      "É obrigatório marcar o aceite explícito de que a nova base não certifica equivalência histórica nem 10.5-B (D7_EXPLICIT_ACK_REQUIRED).",
  },
  D7_EXPORT_SCOPE_REQUIRED: {
    message: "Informe explicitamente o escopo da exportação MyProfit (ex.: Carteira Principal).",
  },
  D7_PRESENTATION_CURRENCY_INVALID: {
    message: "Selecione explicitamente uma moeda de apresentação válida (BRL, USD ou EUR).",
  },
  D7_REASON_REQUIRED: {
    message: "Informe o motivo objetivo para estabelecer a nova base de referência observada.",
  },
  D7_DECLARED_SCOPE_MISMATCH: {
    message:
      "O escopo informado diverge do escopo previamente declarado na importação (D7_DECLARED_SCOPE_MISMATCH).",
  },
  D7_DOCUMENT_IDENTITY_OR_CURRENCY_INVALID: {
    message:
      "O arquivo possui competência inválida, duplicada, futura ou moeda divergente da selecionada.",
  },
  D7_DOCUMENT_COVERAGE_INCOMPLETE: {
    message:
      "O arquivo possui avisos/erros de leitura ou quantidade de linhas diferente do staging registrado.",
  },
  D7_STAGING_IDENTITY_MISMATCH: {
    message: "As competências do arquivo não coincidem com as competências do staging deste run.",
  },
  D7_STAGING_LINE_MISMATCH: {
    message: "A posição das linhas do arquivo diverge do staging registrado.",
  },
  D7_RUN_NOT_AWAITING_REVIEW: {
    message: "A nova base observada só pode ser aplicada em execuções aguardando revisão.",
  },
  D7_ACTIVE_ORIGIN_AMBIGUOUS: {
    message:
      "As competências ativas da conta não possuem origem única e rastreável de Evolução MyProfit para esta operação.",
  },
  D7_FILE_SIZE_INVALID: {
    message: "Arquivo vazio ou acima do limite máximo permitido (5 MiB).",
  },
};

export function translateD7Error(error: unknown): TranslatedD7Error {
  const errObj =
    typeof error === "object" && error !== null
      ? (error as { status?: unknown; code?: unknown })
      : null;
  const code = typeof errObj?.code === "string" ? errObj.code : null;
  const status = typeof errObj?.status === "number" ? errObj.status : null;
  const rawMessage = error instanceof Error ? error.message : "";

  if (code && D7_ERROR_MESSAGES[code]) {
    const match = D7_ERROR_MESSAGES[code];
    return {
      code,
      message: match.message,
      invalidatePreview: Boolean(match.invalidatePreview),
    };
  }
  if (status === 403) {
    return {
      code: code ?? "WEALTH_SCOPE_UNAVAILABLE",
      message:
        "Acesso negado pelo escopo patrimonial. Verifique a autorização de importação de Investimentos.",
      invalidatePreview: false,
    };
  }
  return {
    code,
    message: rawMessage || "Não foi possível processar a regularização D7.",
    invalidatePreview: status === 409,
  };
}
