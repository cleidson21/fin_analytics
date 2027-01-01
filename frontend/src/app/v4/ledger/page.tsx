"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BookmarkPlus,
  CalendarClock,
  Check,
  CreditCard,
  Database,
  Eye,
  EyeOff,
  KeyRound,
  Landmark,
  Link2,
  Loader2,
  Lock,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDecimal } from "@/lib/formatters";

interface V4Account {
  id: string;
  name: string;
  account_type: string;
  currency_code: string;
  institution_name: string;
}

interface V4Balance {
  id: string;
  account_id: string;
  account_name: string;
  account_type: string;
  balance_type: string;
  amount: string | null;
  currency_code: string;
  reference_at: string;
  availability_state: string;
  freshness_state: string;
  source_namespace: string;
  observed_at: string;
}

interface V4Connection {
  id: string;
  provider: string;
  external_item_id?: string;
  institution_name: string;
  connector_kind: string;
  transport_mode?: string;
  consent_state: string;
  last_synced_at: string | null;
  last_sync_status?: string | null;
}

interface V4Coverage {
  id: string;
  account_id: string;
  account_name: string;
  source_namespace: string;
  resource_kind: string;
  coverage_state: string;
  freshness_state?: string;
  period_start: string | null;
  period_end: string | null;
  record_count: number;
  reason_code: string | null;
  limitations: string[];
}

interface V4FinancialPeriod {
  month: string;
  currencies: {
    currency_code: string;
    observed_spending?: string;
    provisional_card_spending?: string;
    observed_refunds?: string;
    settled_inflows?: string;
    settled_outflows?: string;
    settled_bill_payments?: string;
  }[];
}

interface V4InvestmentProbe {
  id: string;
  connection_id: string;
  transport_mode: string;
  coverage_verdict: string;
  resources_endpoint_state: string;
  http_calls_used: number;
  probed_at: string;
  summary: {
    observed_types?: string[];
    total_positions_observed?: number;
    has_variable_income?: boolean;
    has_fixed_income_or_funds?: boolean;
    missing_average_price_count?: number;
  };
}

interface V4PluggyReadinessResponse {
  contract: string;
  live_read_enabled: boolean;
  simulated_transport_available: boolean;
  live_sync_available: boolean;
  credential_custody: {
    custody_kind?: string;
    configured?: boolean | null;
    created_at?: string | null;
    expires_at?: string | null;
    is_expired?: boolean | null;
  };
  pilot_policy: {
    timeout_seconds: number;
    max_calls_per_sync: number;
    max_wall_seconds: number;
    max_retries: number;
    max_pages_per_account: number;
    tx_window_days: number;
    authorized_resources: string[];
  };
  investment_coverage_probe_ready: boolean;
  myprofit_complementary_domains: string[];
}

interface V4OverviewResponse {
  contract: string;
  governance: {
    feeds_certified_balance_budget_health: boolean;
    feeds_planning: boolean;
    authority: string;
    simulated_transport_only?: boolean;
    has_live_data?: boolean;
    has_simulated_data?: boolean;
    notice: string;
  };
  summary: {
    accounts_count: number;
    connections_count: number;
    transactions_count: number;
    needs_review_count: number;
    classified_count: number;
    pending_count: number;
    future_installments_count?: number;
    realized_expenses_count?: number;
    reconciliation_candidates_count: number;
    investments_count: number;
  };
  financial_control?: { periods: V4FinancialPeriod[] };
  accounts: V4Account[];
  balances?: V4Balance[];
  connections?: V4Connection[];
  coverage: V4Coverage[];
  investment_probes?: V4InvestmentProbe[];
}

interface V4TransactionItem {
  id: string;
  account_id: string;
  account_name: string;
  account_type: string;
  source_namespace: string;
  external_record_id: string | null;
  provider_id: string | null;
  occurred_on: string;
  purchase_date?: string | null;
  official_due_date?: string | null;
  bill_forecast_date?: string | null;
  competence_month: string;
  amount: string;
  currency_code: string;
  direction: string;
  status: string;
  raw_status?: string;
  status_interpretation: string;
  raw_description: string;
  merchant_name: string | null;
  raw_provider_category_name: string | null;
  installment_number: number | null;
  total_installments: number | null;
  bill_external_id?: string | null;
  reconciliation_flag: string;
  classification: {
    economic_nature: string;
    category_id: string | null;
    category_name: string | null;
    classification_source: string;
    confidence: string | null;
    needs_review: boolean;
    reason_code: string;
    decision_revision: number;
  };
}

interface V4Category {
  id: string;
  slug: string;
  display_name: string;
  default_economic_nature: string;
  is_system: boolean;
}

interface V4InvestmentItem {
  id: string;
  account_name: string;
  source_namespace: string;
  instrument_code: string | null;
  instrument_name: string;
  asset_class: string;
  quantity: string | null;
  unit_value: string | null;
  balance: string | null;
  amount_original: string | null;
  average_price: string | null;
  cost_basis_status: string;
  currency_code: string;
  as_of_date: string;
}

const SOURCE_LABELS: Record<string, string> = {
  PLUGGY: "Pluggy",
  OFX: "OFX · Smart Import",
  CSV: "CSV · Smart Import",
  PIERRE_HISTORICAL: "Histórico Pierre",
};

const NATURE_LABELS: Record<string, string> = {
  EXPENSE: "Despesa",
  INCOME: "Receita",
  TRANSFER: "Transferência",
  CARD_PAYMENT: "Pagamento de fatura",
  INVESTMENT: "Investimento",
  REFUND: "Estorno",
  IGNORE: "Ignorar",
  UNDECIDED: "A definir",
};

const CLS_SOURCE_META: Record<string, { label: string; tone: StatusTone }> = {
  USER_OVERRIDE: { label: "Confirmada por você", tone: "positive" },
  HOLDER_RULE: { label: "Regra aprovada", tone: "positive" },
  HOLDER_MEMORY: { label: "Memória local", tone: "positive" },
  EXTERNAL_CATEGORY_MAPPED: { label: "Sugestão Pluggy", tone: "info" },
  ECONOMIC_DETERMINISTIC: { label: "Evento econômico", tone: "info" },
  ABSTAINED: { label: "Revisar categoria", tone: "warning" },
};

const REC_FLAG_META: Record<string, { label: string; tone: StatusTone }> = {
  PROBABLE_DUPLICATE: { label: "Possível duplicidade", tone: "warning" },
  RECONNECTION_CANDIDATE: { label: "Possível reconexão (sem providerId)", tone: "warning" },
  TRANSFER_CANDIDATE: { label: "Par de transferência", tone: "info" },
  CARD_PAYMENT_CANDIDATE: { label: "Pagamento de fatura", tone: "info" },
  ORDER_CONFLICT: { label: "Conflito de ordem", tone: "negative" },
};

const RESOURCE_LABELS: Record<string, string> = {
  ACCOUNTS: "Contas",
  BALANCES: "Saldos",
  TRANSACTIONS: "Transações",
  BILLS: "Faturas",
  INVESTMENTS: "Investimentos",
  INVESTMENT_EVENTS: "Proventos",
};

const BALANCE_TYPE_LABELS: Record<string, string> = {
  BANK_CURRENT: "Saldo em conta",
  BANK_AVAILABLE: "Saldo disponível",
  CREDIT_CARD_CURRENT: "Saldo observado do cartão",
  CREDIT_LIMIT: "Limite total",
  AVAILABLE_CREDIT_LIMIT: "Limite disponível",
  INVESTMENT_TOTAL: "Saldo investido",
};

const COVERAGE_META: Record<string, { label: string; tone: StatusTone }> = {
  AVAILABLE: { label: "Disponível", tone: "positive" },
  EMPTY_CONFIRMED: { label: "Sem registros", tone: "neutral" },
  UNAVAILABLE: { label: "Indisponível", tone: "negative" },
  NOT_QUERIED: { label: "Não consultado", tone: "neutral" },
  PARTIAL: { label: "Parcial", tone: "warning" },
  STALE: { label: "Desatualizado", tone: "warning" },
  CONSENT_REVOKED: { label: "Consentimento revogado", tone: "negative" },
  TEMPORARY_FAILURE: { label: "Falha temporária", tone: "warning" },
  BLOCKED: { label: "Bloqueado", tone: "negative" },
};

const CONSENT_META: Record<string, { label: string; tone: StatusTone }> = {
  ACTIVE: { label: "Ativa", tone: "positive" },
  REVOKED: { label: "Revogada", tone: "negative" },
  EXPIRED: { label: "Expirada", tone: "warning" },
  LOGIN_ERROR: { label: "Erro de acesso", tone: "negative" },
  UNVERIFIED: { label: "Não verificada", tone: "warning" },
  STATIC_FILE: { label: "Arquivo local", tone: "neutral" },
};

const SYNC_STATUS_LABELS: Record<string, string> = {
  COMPLETED: "Concluída",
  PARTIAL: "Parcial",
  FAILED: "Falhou",
  INTERRUPTED: "Interrompida",
  RUNNING: "Em andamento",
};

const PROBE_VERDICT_META: Record<string, { label: string; tone: StatusTone }> = {
  VARIABLE_INCOME_AND_OTHER_AVAILABLE: { label: "Renda fixa e variável observadas", tone: "positive" },
  VARIABLE_INCOME_ONLY_AVAILABLE: { label: "Renda variável observada", tone: "positive" },
  PARTIAL_VARIABLE_INCOME_MISSING: { label: "Parcial · renda variável ausente na fonte", tone: "warning" },
  EMPTY_NOT_PROOF_OF_ZERO_POSITIONS: { label: "Sem posições retornadas (não comprova zero)", tone: "warning" },
  ENDPOINT_UNAVAILABLE_OR_DENIED: { label: "Endpoint indisponível ou negado na fonte", tone: "negative" },
  CONSENT_OR_SCOPE_UNAVAILABLE: { label: "Consentimento ou escopo indisponível", tone: "negative" },
};

function formatMoney(amount: string | null, currency: string): string {
  if (amount === null) return "Indisponível na fonte";
  const formatted = formatBrDecimal(amount);
  return currency.toUpperCase() === "BRL" ? `R$ ${formatted}` : `${formatted} ${currency.toUpperCase()}`;
}

function formatDateTimeShort(iso: string | null): string {
  if (!iso) return "Ainda não sincronizada";
  const datePart = iso.slice(0, 10);
  const timePart = iso.length >= 16 ? iso.slice(11, 16) : "";
  return timePart ? `${formatBrDate(datePart)} às ${timePart}` : formatBrDate(datePart);
}

export default function V4LedgerPage() {
  const { user, token, isLoading: authLoading } = useAuth();
  const [overview, setOverview] = useState<V4OverviewResponse | null>(null);
  const [readiness, setReadiness] = useState<V4PluggyReadinessResponse | null>(null);
  const [transactions, setTransactions] = useState<V4TransactionItem[]>([]);
  const [categories, setCategories] = useState<V4Category[]>([]);
  const [investments, setInvestments] = useState<V4InvestmentItem[]>([]);

  const [showPluggySetup, setShowPluggySetup] = useState(false);
  const [clientIdInput, setClientIdInput] = useState("");
  const [clientSecretInput, setClientSecretInput] = useState("");
  const [showSecret, setShowSecret] = useState(false);
  const [liveItemIdInput, setLiveItemIdInput] = useState("");
  const [savingCreds, setSavingCreds] = useState(false);
  const [registeringLive, setRegisteringLive] = useState(false);
  const [probingId, setProbingId] = useState<string | null>(null);

  const [sectionTab, setSectionTab] = useState<string>("transactions");
  const [selectedMonth, setSelectedMonth] = useState("");
  const [financialView, setFinancialView] = useState<"spending" | "cash">("spending");
  const financialPeriods = overview?.financial_control?.periods;
  const financialPeriod = financialPeriods?.find((period) => period.month === selectedMonth)
    ?? financialPeriods?.[0];
  const [reviewFilter, setReviewFilter] = useState<string>("ALL");
  const [accountScopeFilter, setAccountScopeFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");

  const [loading, setLoading] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const [editingTxId, setEditingTxId] = useState<string | null>(null);
  const [editNature, setEditNature] = useState<string>("EXPENSE");
  const [editCategoryId, setEditCategoryId] = useState<string>("");
  const [savingTxId, setSavingTxId] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!user || !token) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const txParams = new URLSearchParams();
      if (reviewFilter !== "ALL") txParams.set("review_state", reviewFilter);
      if (statusFilter !== "ALL") txParams.set("status", statusFilter);
      if (accountScopeFilter === "CREDIT_CARD" || accountScopeFilter === "CHECKING") {
        txParams.set("account_type", accountScopeFilter);
      }
      const txQuery = txParams.toString() ? `?${txParams.toString()}` : "";

      const [ov, txs, cats, invs, ready] = await Promise.all([
        requestFromAPI<V4OverviewResponse>("/v4/ledger/overview"),
        requestFromAPI<{ items: V4TransactionItem[] }>(`/v4/ledger/transactions${txQuery}`),
        requestFromAPI<{ items: V4Category[] }>("/v4/ledger/categories"),
        requestFromAPI<{ items: V4InvestmentItem[] }>("/v4/ledger/investments"),
        requestFromAPI<V4PluggyReadinessResponse>("/v4/ledger/pluggy/readiness").catch(() => null),
      ]);
      setOverview(ov);
      setReadiness(ready);
      setTransactions(txs.items ?? []);
      setCategories(cats.items ?? []);
      setInvestments(invs.items ?? []);
    } catch (err) {
      if (err instanceof APIRequestError) {
        setErrorMsg(err.message || "Não foi possível carregar o núcleo V4.");
      } else {
        setErrorMsg("Não foi possível carregar o núcleo V4.");
      }
    } finally {
      setLoading(false);
    }
  }, [user, token, reviewFilter, statusFilter, accountScopeFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const simulatedNubankConn = useMemo(
    () =>
      (overview?.connections ?? []).find(
        (c) => c.provider === "PLUGGY" && c.transport_mode === "SIMULATED",
      ) ?? null,
    [overview?.connections],
  );

  const livePluggyConn = useMemo(
    () =>
      (overview?.connections ?? []).find(
        (c) => c.provider === "PLUGGY" && c.transport_mode === "LIVE_READ" && c.consent_state === "ACTIVE",
      ) ?? null,
    [overview?.connections],
  );

  const hasLiveData = overview?.governance.has_live_data === true;
  const hasSimulatedData =
    overview?.governance.has_simulated_data ?? (overview?.governance.simulated_transport_only ?? true);
  const liveReadEnabled = readiness?.live_read_enabled === true;
  const credsConfigured = readiness?.credential_custody?.configured === true;

  const balancesByAccount = useMemo(() => {
    const map = new Map<string, V4Balance[]>();
    for (const b of overview?.balances ?? []) {
      const list = map.get(b.account_id) ?? [];
      list.push(b);
      map.set(b.account_id, list);
    }
    return map;
  }, [overview?.balances]);

  const futureInstallments = useMemo(
    () => transactions.filter((t) => t.status_interpretation === "OBSERVED_FUTURE_INSTALLMENT"),
    [transactions],
  );

  async function handleConnectSimulatedNubank() {
    setConnecting(true);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const reg = await requestFromAPI<{
        created: boolean;
        connection: { id: string; institution_name: string };
      }>("/v4/ledger/connections/simulated-nubank", { method: "POST" });
      setFeedbackMsg(
        reg.created
          ? `Conexão ${reg.connection.institution_name} registrada (transporte simulado). Clique em Sincronizar para buscar contas, saldos e parcelas.`
          : `Conexão ${reg.connection.institution_name} pronta para sincronização simulada.`,
      );
      await loadAll();
    } catch {
      setErrorMsg("Não foi possível registrar a conexão simulada Nubank.");
    } finally {
      setConnecting(false);
    }
  }

  async function handleSyncConnection(connectionId: string, transportMode?: string) {
    setSyncingId(connectionId);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const isLive = transportMode === "LIVE_READ";
      const suffix = isLive ? "?include_investment_probe=true" : "";
      const res = await requestFromAPI<{
        status: string;
        transport_mode?: string;
        transactions_inserted: number;
        transactions_replayed: number;
        balances_inserted: number;
        error_message: string | null;
      }>(`/v4/ledger/connections/${connectionId}/sync${suffix}`, { method: "POST" });
      const modeLabel = isLive || res.transport_mode === "LIVE_READ" ? "real (Pluggy LIVE)" : "simulada";
      if (res.status === "COMPLETED") {
        setFeedbackMsg(
          res.transactions_inserted > 0
            ? `Sincronização ${modeLabel} concluída: ${res.transactions_inserted} transações e ${res.balances_inserted} saldos observados.`
            : `Sincronização ${modeLabel} concluída sem duplicidades (${res.transactions_replayed} observações já atualizadas).`,
        );
      } else {
        setErrorMsg(
          res.error_message ??
            "Sincronização parcial: parte das páginas foi salva com segurança. Clique em Sincronizar novamente para retomar.",
        );
      }
      await loadAll();
    } catch (err) {
      setErrorMsg(
        err instanceof APIRequestError && err.message
          ? err.message
          : "Não foi possível concluir a sincronização.",
      );
    } finally {
      setSyncingId(null);
    }
  }

  async function handleSavePluggyCredentials() {
    if (!clientIdInput.trim() || !clientSecretInput.trim()) {
      setErrorMsg("Informe o Client ID e o Client Secret antes de salvar no cofre local.");
      return;
    }
    setSavingCreds(true);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      await requestFromAPI("/v4/ledger/pluggy/credentials", {
        method: "POST",
        body: JSON.stringify({
          client_id: clientIdInput.trim(),
          client_secret: clientSecretInput.trim(),
        }),
      });
      setClientIdInput("");
      setClientSecretInput("");
      setShowSecret(false);
      setFeedbackMsg("Credenciais protegidas no cofre local Windows DPAPI (nunca expostas ao navegador).");
      await loadAll();
    } catch (err) {
      setErrorMsg(
        err instanceof APIRequestError && err.message
          ? err.message
          : "Não foi possível salvar as credenciais no cofre local.",
      );
    } finally {
      setSavingCreds(false);
    }
  }

  async function handleDeletePluggyCredentials() {
    setSavingCreds(true);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      await requestFromAPI("/v4/ledger/pluggy/credentials", { method: "DELETE" });
      setFeedbackMsg("Credenciais removidas do cofre local.");
      await loadAll();
    } catch {
      setErrorMsg("Não foi possível remover as credenciais do cofre local.");
    } finally {
      setSavingCreds(false);
    }
  }

  async function handleRegisterLivePluggy() {
    if (!liveItemIdInput.trim()) {
      setErrorMsg("Informe o Item ID da conexão Nubank na Pluggy.");
      return;
    }
    setRegisteringLive(true);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const reg = await requestFromAPI<{
        created: boolean;
        connection: { id: string; institution_name: string };
      }>("/v4/ledger/connections/pluggy-live", {
        method: "POST",
        body: JSON.stringify({ external_item_id: liveItemIdInput.trim() }),
      });
      setLiveItemIdInput("");
      setFeedbackMsg(
        reg.created
          ? `Conexão real ${reg.connection.institution_name} registrada (LIVE_READ). Clique em Sincronizar para ler os dados autorizados.`
          : `Conexão real ${reg.connection.institution_name} pronta para sincronização.`,
      );
      await loadAll();
    } catch (err) {
      setErrorMsg(
        err instanceof APIRequestError && err.message
          ? err.message
          : "Não foi possível registrar a conexão real Pluggy.",
      );
    } finally {
      setRegisteringLive(false);
    }
  }

  async function handleProbeInvestments(connectionId: string) {
    setProbingId(connectionId);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const res = await requestFromAPI<{ coverage_verdict: string; http_calls_used: number }>(
        `/v4/ledger/connections/${connectionId}/probe-investments`,
        { method: "POST" },
      );
      const label = PROBE_VERDICT_META[res.coverage_verdict]?.label ?? res.coverage_verdict;
      setFeedbackMsg(`Diagnóstico de investimentos concluído (${res.http_calls_used} chamada(s)): ${label}.`);
      setSectionTab("investments");
      await loadAll();
    } catch (err) {
      setErrorMsg(
        err instanceof APIRequestError && err.message
          ? err.message
          : "Não foi possível executar o diagnóstico de investimentos.",
      );
    } finally {
      setProbingId(null);
    }
  }

  async function handleLoadSynthetic() {
    setSeeding(true);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const res = await requestFromAPI<{
        total_transactions_inserted: number;
        total_transactions_replayed: number;
        total_investments_inserted: number;
      }>("/v4/ledger/synthetic/load", { method: "POST" });
      setFeedbackMsg(
        res.total_transactions_inserted > 0
          ? `Base sintética V4 carregada: ${res.total_transactions_inserted} transações e ${res.total_investments_inserted} posições observadas.`
          : `Importação idempotente: ${res.total_transactions_replayed} observações já estavam registradas e nenhuma duplicata foi criada.`,
      );
      await loadAll();
    } catch {
      setErrorMsg("Não foi possível carregar os dados sintéticos V4.");
    } finally {
      setSeeding(false);
    }
  }

  function startInlineEdit(tx: V4TransactionItem) {
    setEditingTxId(tx.id);
    setEditNature(
      tx.classification.economic_nature === "UNDECIDED"
        ? tx.direction === "CREDIT"
          ? "INCOME"
          : "EXPENSE"
        : tx.classification.economic_nature,
    );
    setEditCategoryId(tx.classification.category_id ?? "");
    setFeedbackMsg(null);
  }

  async function saveInlineEdit(tx: V4TransactionItem, createRule: boolean) {
    setSavingTxId(tx.id);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const res = await requestFromAPI<{
        created_rule_id: string | null;
        rule_applied_count: number;
      }>(`/v4/ledger/transactions/${tx.id}/classification`, {
        method: "PATCH",
        body: JSON.stringify({
          economic_nature: editNature,
          category_id: editCategoryId || null,
          expected_revision: tx.classification.decision_revision,
          create_rule: createRule,
        }),
      });
      setEditingTxId(null);
      setFeedbackMsg(
        createRule
          ? `Classificação salva e regra criada (aplicada a ${res.rule_applied_count} movimentação(ões) semelhante(s)).`
          : "Classificação confirmada e registrada na memória local.",
      );
      await loadAll();
    } catch {
      setErrorMsg("Não foi possível salvar a classificação. Recarregue e tente novamente.");
    } finally {
      setSavingTxId(null);
    }
  }

  if (!authLoading && (!user || !token)) {
    return (
      <PageLayout title="Núcleo Financeiro V4" hideTitle>
        <AuthRequiredCard title="Núcleo Financeiro V4" />
      </PageLayout>
    );
  }

  return (
    <PageLayout title="Núcleo Financeiro V4" hideTitle>
      <div className="mx-auto max-w-6xl space-y-5 pb-8">
        <h1 className="sr-only">FinAnalytics V4 — Núcleo Financeiro Observacional</h1>

        {/* Top header & explicit LIVE_READ vs SIMULATED boundary */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="info" dot>
              FinAnalytics V4 · Núcleo Neutro
            </StatusBadge>
            {hasLiveData && (
              <StatusBadge tone="positive" dot>
                <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                Dados reais · Pluggy LIVE
              </StatusBadge>
            )}
            {(!hasLiveData || hasSimulatedData) && (
              <StatusBadge tone="warning">
                <Lock className="h-3 w-3" aria-hidden="true" />
                {hasLiveData
                  ? "Inclui registros simulados"
                  : "Conexão simulada · sem efeito em saldo/orçamento"}
              </StatusBadge>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {livePluggyConn && liveReadEnabled ? (
              <Button
                type="button"
                size="sm"
                disabled={syncingId === livePluggyConn.id}
                onClick={() => void handleSyncConnection(livePluggyConn.id, "LIVE_READ")}
              >
                {syncingId === livePluggyConn.id ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Sincronizando…
                  </>
                ) : (
                  <>
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Sincronizar Pluggy
                  </>
                )}
              </Button>
            ) : !readiness?.simulated_transport_available || hasLiveData || liveReadEnabled ? null : !simulatedNubankConn ? (
              <Button
                type="button"
                size="sm"
                disabled={connecting}
                onClick={() => void handleConnectSimulatedNubank()}
              >
                {connecting ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Conectando…
                  </>
                ) : (
                  <>
                    <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Conectar Nubank (simulado)
                  </>
                )}
              </Button>
            ) : (
              <Button
                type="button"
                size="sm"
                disabled={syncingId === simulatedNubankConn.id || simulatedNubankConn.consent_state !== "ACTIVE"}
                onClick={() => void handleSyncConnection(simulatedNubankConn.id, "SIMULATED")}
              >
                {syncingId === simulatedNubankConn.id ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Sincronizando…
                  </>
                ) : (
                  <>
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Sincronizar
                  </>
                )}
              </Button>
            )}
            <Button
              type="button"
              variant={showPluggySetup ? "secondary" : "outline"}
              size="sm"
              aria-expanded={showPluggySetup}
              onClick={() => setShowPluggySetup((v) => !v)}
            >
              <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
              Configurar Pluggy
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={seeding}
              onClick={() => void handleLoadSynthetic()}
            >
              {seeding ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  Carregando…
                </>
              ) : (
                <>
                  <Database className="h-3.5 w-3.5" aria-hidden="true" />
                  Carregar dados sintéticos V4
                </>
              )}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={loading}
              onClick={() => void loadAll()}
              aria-label="Atualizar dados"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>

        {/* Collapsible 4-step Pluggy LIVE_READ Setup Drawer (zero clutter when closed) */}
        {showPluggySetup && (
          <SurfaceCard as="section" aria-label="Configuração da conexão Pluggy" className="space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-3">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Configurar Pluggy (leitura real)</h2>
                <p className="text-xs text-muted-foreground">
                  1. Credenciais no cofre local → 2. Registrar conexão Nubank → 3. Sincronizar → 4. Acompanhar finanças
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge tone={liveReadEnabled ? "positive" : "warning"}>
                  {liveReadEnabled ? "Transporte LIVE habilitado" : "Transporte LIVE desativado no servidor"}
                </StatusBadge>
                {liveReadEnabled && (
                  <StatusBadge tone={credsConfigured ? "positive" : "neutral"}>
                    {credsConfigured ? "Cofre DPAPI configurado" : "Cofre DPAPI pendente"}
                  </StatusBadge>
                )}
              </div>
            </div>

            {!liveReadEnabled ? (
              <div className="rounded-xl border border-border-subtle bg-surface/60 p-4 text-xs text-muted-foreground space-y-1.5">
                <p className="font-medium text-foreground">
                  A leitura autenticada Pluggy permanece bloqueada por padrão até autorização explícita.
                </p>
                <p>
                  Após a autorização, use o assistente privado{" "}
                  <code className="font-mono text-foreground">scripts/v4_nubank_pilot.ps1</code>.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="space-y-3 rounded-xl border border-border-subtle bg-surface/55 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-foreground">1. Credenciais locais (Windows DPAPI)</span>
                    {credsConfigured && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={savingCreds}
                        onClick={() => void handleDeletePluggyCredentials()}
                        className="h-7 text-[11px] text-negative-foreground"
                      >
                        <Trash2 className="h-3 w-3" aria-hidden="true" />
                        Remover
                      </Button>
                    )}
                  </div>
                  <div className="space-y-2">
                    <div>
                      <FieldLabel htmlFor="pluggy-client-id">Client ID</FieldLabel>
                      <Input
                        id="pluggy-client-id"
                        type="text"
                        autoComplete="off"
                        placeholder="Informe o Client ID da Pluggy"
                        value={clientIdInput}
                        onChange={(e) => setClientIdInput(e.target.value)}
                      />
                    </div>
                    <div>
                      <FieldLabel htmlFor="pluggy-client-secret">Client Secret</FieldLabel>
                      <div className="relative">
                        <Input
                          id="pluggy-client-secret"
                          type={showSecret ? "text" : "password"}
                          autoComplete="off"
                          placeholder="Armazenado localmente via DPAPI"
                          value={clientSecretInput}
                          onChange={(e) => setClientSecretInput(e.target.value)}
                          className="pr-9"
                        />
                        <button
                          type="button"
                          onClick={() => setShowSecret((v) => !v)}
                          aria-label={showSecret ? "Ocultar Client Secret" : "Mostrar Client Secret"}
                          className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                        >
                          {showSecret ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                        </button>
                      </div>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      disabled={savingCreds}
                      onClick={() => void handleSavePluggyCredentials()}
                    >
                      {savingCreds ? "Salvando…" : "Salvar no cofre local"}
                    </Button>
                  </div>
                </div>

                <div className="space-y-3 rounded-xl border border-border-subtle bg-surface/55 p-4">
                  <span className="block text-xs font-semibold text-foreground">2. Conectar conta Nubank (Item ID)</span>
                  <p className="text-[11px] text-muted-foreground">
                    Escopo restrito ao piloto Nubank ({readiness?.pilot_policy.tx_window_days ?? 90} dias · máx.{" "}
                    {readiness?.pilot_policy.max_calls_per_sync ?? 40} chamadas por sincronização).
                  </p>
                  <div>
                    <FieldLabel htmlFor="pluggy-item-id">Item ID Nubank</FieldLabel>
                    <Input
                      id="pluggy-item-id"
                      type="text"
                      autoComplete="off"
                      placeholder="UUID do item na Pluggy"
                      value={liveItemIdInput}
                      onChange={(e) => setLiveItemIdInput(e.target.value)}
                    />
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    disabled={registeringLive || !credsConfigured}
                    onClick={() => void handleRegisterLivePluggy()}
                  >
                    {registeringLive ? "Verificando item…" : "Registrar conexão real"}
                  </Button>
                </div>
              </div>
            )}
          </SurfaceCard>
        )}

        {/* Connections status strip */}
        {overview && (overview.connections?.length ?? 0) > 0 && (
          <SurfaceCard as="section" aria-label="Conexões financeiras V4" className="p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3">
                {(overview.connections ?? []).map((conn) => {
                  const cm = CONSENT_META[conn.consent_state] ?? {
                    label: conn.consent_state,
                    tone: "neutral" as StatusTone,
                  };
                  const isLiveConn = conn.transport_mode === "LIVE_READ";
                  return (
                    <div
                      key={conn.id}
                      className="flex flex-wrap items-center gap-2 rounded-lg border border-border-subtle bg-surface/60 px-3 py-2 text-xs"
                    >
                      <Landmark className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
                      <span className="font-semibold text-foreground">{conn.institution_name}</span>
                      <StatusBadge tone={cm.tone}>{cm.label}</StatusBadge>
                      {isLiveConn ? (
                        <StatusBadge tone="positive">Dados reais (LIVE)</StatusBadge>
                      ) : conn.transport_mode === "SIMULATED" ? (
                        <StatusBadge tone="info">Simulada</StatusBadge>
                      ) : null}
                      <span className="text-[11px] text-muted-foreground">
                        Última sincronização: {formatDateTimeShort(conn.last_synced_at)}
                        {conn.last_sync_status
                          ? ` · ${SYNC_STATUS_LABELS[conn.last_sync_status] ?? conn.last_sync_status}`
                          : ""}
                      </span>
                      {isLiveConn && liveReadEnabled && conn.consent_state === "ACTIVE" && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={probingId === conn.id}
                          onClick={() => void handleProbeInvestments(conn.id)}
                          className="h-6 text-[11px]"
                        >
                          {probingId === conn.id ? "Diagnosticando…" : "Diagnosticar investimentos"}
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>
              <span className="text-[11px] text-muted-foreground">
                {hasLiveData
                  ? "Leitura real autorizada · orçamento/saldo legado permanece isolado"
                  : "Transporte local simulado · nenhuma chamada à API real"}
              </span>
            </div>
          </SurfaceCard>
        )}

        {errorMsg && (
          <StatePanel kind="error" compact title="Aviso do núcleo V4" description={errorMsg} />
        )}

        {feedbackMsg && (
          <div
            role="status"
            className="flex items-center gap-2 rounded-xl border border-positive/30 bg-positive/10 px-4 py-2.5 text-xs text-foreground"
          >
            <Check className="h-4 w-4 shrink-0 text-positive-foreground" aria-hidden="true" />
            <span>{feedbackMsg}</span>
          </div>
        )}

        {/* Executive KPI Strip */}
        {overview && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <FinancialKpiCard
              label="Contas conectadas"
              value={String(overview.summary.accounts_count)}
            />
            <FinancialKpiCard
              label="Transações observadas"
              value={String(overview.summary.transactions_count)}
            />
            <FinancialKpiCard
              label="Parcelas futuras"
              value={String(overview.summary.future_installments_count ?? futureInstallments.length)}
            />
            <FinancialKpiCard
              label="Pendências de classificação"
              value={String(overview.summary.needs_review_count)}
              valueClassName={
                overview.summary.needs_review_count > 0
                  ? "text-warning-foreground"
                  : "text-positive-foreground"
              }
            />
          </div>
        )}

        {financialPeriod && (
          <SurfaceCard as="section" aria-label="Controle financeiro por período" className="space-y-4 p-4">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="flex flex-wrap gap-2">
                <Button variant={financialView === "spending" ? "default" : "outline"} size="sm"
                  aria-pressed={financialView === "spending"} onClick={() => setFinancialView("spending")}>
                  Gastos observados
                </Button>
                <Button variant={financialView === "cash" ? "default" : "outline"} size="sm"
                  aria-pressed={financialView === "cash"} onClick={() => setFinancialView("cash")}>
                  Fluxo de caixa realizado
                </Button>
              </div>
              <div className="min-w-36">
                <FieldLabel htmlFor="v4-financial-period">Período</FieldLabel>
                <Select id="v4-financial-period" value={financialPeriod.month}
                  onChange={(event) => setSelectedMonth(event.target.value)}>
                  {financialPeriods?.map(({ month }) => (
                    <option key={month} value={month}>{month.slice(5)}/{month.slice(0, 4)}</option>
                  ))}
                </Select>
              </div>
            </div>
            {financialPeriod.currencies.map((totals) => (
              <div key={totals.currency_code} className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {financialView === "spending" ? (
                  <>
                    <FinancialKpiCard label="Consumo observado"
                      value={formatMoney(totals.observed_spending ?? "0", totals.currency_code)} />
                    <FinancialKpiCard label="Inclui cartão pendente de consolidação"
                      value={formatMoney(totals.provisional_card_spending ?? "0", totals.currency_code)} />
                    <FinancialKpiCard label="Estornos observados"
                      value={formatMoney(totals.observed_refunds ?? "0", totals.currency_code)} />
                  </>
                ) : (
                  <>
                    <FinancialKpiCard label="Entradas bancárias liquidadas"
                      value={formatMoney(totals.settled_inflows ?? "0", totals.currency_code)} />
                    <FinancialKpiCard label="Saídas bancárias liquidadas"
                      value={formatMoney(totals.settled_outflows ?? "0", totals.currency_code)} />
                    <FinancialKpiCard label="Inclui pagamentos de fatura"
                      value={formatMoney(totals.settled_bill_payments ?? "0", totals.currency_code)} />
                  </>
                )}
              </div>
            ))}
          </SurfaceCard>
        )}

        {/* Observed Accounts & Balances (strict separation: bank vs credit card limit/balance vs unavailable) */}
        {overview && overview.accounts.length > 0 && (
          <section aria-label="Contas e saldos observados" className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {overview.accounts.map((acct) => {
              const acctBalances = balancesByAccount.get(acct.id) ?? [];
              const isCard = acct.account_type === "CREDIT_CARD";
              return (
                <SurfaceCard key={acct.id} className="space-y-2.5 p-4 text-xs">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-foreground">{acct.name}</p>
                      <p className="text-[11px] text-muted-foreground">{acct.institution_name}</p>
                    </div>
                    <StatusBadge tone="neutral">
                      {isCard ? (
                        <>
                          <CreditCard className="h-3 w-3" aria-hidden="true" />
                          Cartão
                        </>
                      ) : acct.account_type === "SAVINGS" ? (
                        "Reserva"
                      ) : (
                        "Conta bancária"
                      )}
                    </StatusBadge>
                  </div>
                  {acctBalances.length === 0 ? (
                    <p className="text-[11px] text-muted-foreground">Saldo ainda não observado.</p>
                  ) : (
                    <div className="space-y-1.5 border-t border-border-subtle pt-2">
                      {acctBalances.map((bal) => (
                        <div key={bal.id} className="flex items-baseline justify-between gap-2">
                          <span className="text-[11px] text-muted-foreground">
                            {BALANCE_TYPE_LABELS[bal.balance_type] ?? bal.balance_type}
                          </span>
                          <span
                            className={
                              bal.amount === null
                                ? "text-[11px] italic text-muted-foreground"
                                : "financial-figure font-semibold text-foreground"
                            }
                          >
                            {formatMoney(bal.amount, bal.currency_code)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </SurfaceCard>
              );
            })}
          </section>
        )}

        {/* Main section tabs */}
        <SegmentedTabs
          activeId={sectionTab}
          onChange={setSectionTab}
          ariaLabel="Seções do núcleo V4"
          items={[
            {
              id: "transactions",
              label: "Transações e cartões",
              count: overview?.summary.transactions_count,
            },
            {
              id: "installments",
              label: "Parcelas futuras",
              count: overview?.summary.future_installments_count ?? futureInstallments.length,
            },
            {
              id: "coverage",
              label: "Contas e cobertura",
              count: overview?.coverage.length,
            },
            {
              id: "investments",
              label: "Posições observadas",
              count: overview?.summary.investments_count,
            },
          ]}
        />

        {/* TAB 1: Observed Transactions with Inline Classification */}
        {sectionTab === "transactions" && (
          <SurfaceCard as="section" aria-label="Lista de transações observadas V4" className="space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <SegmentedTabs
                  activeId={reviewFilter}
                  onChange={setReviewFilter}
                  ariaLabel="Filtrar por estado de revisão"
                  items={[
                    { id: "ALL", label: "Todas" },
                    { id: "NEEDS_REVIEW", label: "Pendências" },
                    { id: "CLASSIFIED", label: "Classificadas" },
                  ]}
                />
                <Select
                  aria-label="Filtrar por tipo de conta"
                  value={accountScopeFilter}
                  onChange={(e) => setAccountScopeFilter(e.target.value)}
                  className="h-8 w-40 text-xs"
                >
                  <option value="ALL">Bancárias e cartões</option>
                  <option value="CHECKING">Somente bancárias</option>
                  <option value="CREDIT_CARD">Somente cartões</option>
                </Select>
                <Select
                  aria-label="Filtrar por status da transação"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="h-8 w-40 text-xs"
                >
                  <option value="ALL">Todos os status</option>
                  <option value="POSTED">Efetivadas</option>
                  <option value="PENDING">Pendentes</option>
                  <option value="CANCELLED">Canceladas</option>
                  <option value="UNKNOWN">Desconhecidos</option>
                </Select>
              </div>
              <span className="text-xs text-muted-foreground">
                {transactions.length} lançamento(s) exibido(s)
              </span>
            </div>

            {transactions.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-8 text-center text-xs text-muted-foreground">
                Nenhuma movimentação sincronizada ainda. Clique em{" "}
                <strong className="text-foreground">Conectar Nubank (simulado)</strong> ou{" "}
                <strong className="text-foreground">Carregar dados sintéticos V4</strong>.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-border text-[11px] uppercase tracking-wider text-muted-foreground">
                      <th className="py-2 pr-3">Data</th>
                      <th className="py-2 pr-3">Descrição e origem</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">Valor</th>
                      <th className="py-2 pr-3">Natureza e categoria</th>
                      <th className="py-2 text-right">Ação</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {transactions.map((tx) => {
                      const isEditing = editingTxId === tx.id;
                      const srcMeta = CLS_SOURCE_META[tx.classification.classification_source] ?? {
                        label: tx.classification.classification_source,
                        tone: "neutral" as StatusTone,
                      };
                      const recMeta = REC_FLAG_META[tx.reconciliation_flag];
                      return (
                        <tr key={tx.id} className="align-top">
                          <td className="py-3 pr-3 whitespace-nowrap text-muted-foreground">
                            {formatBrDate(tx.occurred_on)}
                          </td>
                          <td className="py-3 pr-3">
                            <p className="font-medium text-foreground">{tx.raw_description}</p>
                            <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                              <StatusBadge tone="neutral">
                                {SOURCE_LABELS[tx.source_namespace] ?? tx.source_namespace}
                              </StatusBadge>
                              <span>{tx.account_name}</span>
                              {tx.installment_number && tx.total_installments && (
                                <span>
                                  · Parcela {tx.installment_number}/{tx.total_installments}
                                </span>
                              )}
                              {tx.raw_provider_category_name && (
                                <span>· Externo: {tx.raw_provider_category_name}</span>
                              )}
                            </div>
                            {recMeta && (
                              <div className="mt-1">
                                <StatusBadge tone={recMeta.tone}>{recMeta.label}</StatusBadge>
                              </div>
                            )}
                          </td>
                          <td className="py-3 pr-3 whitespace-nowrap">
                            {tx.status === "POSTED" ? (
                              <StatusBadge tone="positive">
                                {tx.account_type === "CREDIT_CARD" ? "Registrada no cartão" : "Efetivada"}
                              </StatusBadge>
                            ) : tx.status === "CANCELLED" ? (
                              <StatusBadge tone="neutral">Cancelada na fonte</StatusBadge>
                            ) : tx.status === "UNKNOWN" ? (
                              <StatusBadge tone="negative">Status desconhecido</StatusBadge>
                            ) : (
                              <div className="space-y-0.5">
                                <StatusBadge tone="warning">
                                  {tx.status_interpretation === "OBSERVED_FUTURE_INSTALLMENT"
                                    ? "Parcela futura"
                                    : "Pendente"}
                                </StatusBadge>
                                <span className="block text-[10px] text-muted-foreground">
                                  {tx.status_interpretation === "OBSERVED_FUTURE_INSTALLMENT"
                                    ? "Observada na fonte"
                                    : tx.status_interpretation === "PENDING_UNVERIFIED_HISTORY"
                                      ? "Histórico sem fatura fechada"
                                      : tx.account_type === "CREDIT_CARD"
                                        ? "A consolidar na fatura"
                                        : "Processamento ou agendamento"}
                                </span>
                              </div>
                            )}
                          </td>
                          <td className="financial-figure py-3 pr-3 font-semibold whitespace-nowrap">
                            {formatMoney(tx.amount, tx.currency_code)}
                          </td>
                          <td className="py-3 pr-3">
                            {isEditing ? (
                              <div className="space-y-2 rounded-lg border border-brand/40 bg-surface p-2.5">
                                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                                  <div>
                                    <FieldLabel htmlFor={`nat-${tx.id}`}>Natureza econômica</FieldLabel>
                                    <Select
                                      id={`nat-${tx.id}`}
                                      value={editNature}
                                      onChange={(e) => setEditNature(e.target.value)}
                                      className="h-8 text-xs"
                                    >
                                      <option value="EXPENSE">Despesa</option>
                                      <option value="INCOME">Receita</option>
                                      <option value="TRANSFER">Transferência</option>
                                      <option value="CARD_PAYMENT">Pagamento de fatura</option>
                                      <option value="INVESTMENT">Investimento</option>
                                      <option value="REFUND">Estorno</option>
                                      <option value="IGNORE">Ignorar</option>
                                    </Select>
                                  </div>
                                  <div>
                                    <FieldLabel htmlFor={`cat-${tx.id}`}>Categoria</FieldLabel>
                                    <Select
                                      id={`cat-${tx.id}`}
                                      value={editCategoryId}
                                      onChange={(e) => setEditCategoryId(e.target.value)}
                                      className="h-8 text-xs"
                                    >
                                      <option value="">Sem categoria</option>
                                      {categories.map((cat) => (
                                        <option key={cat.id} value={cat.id}>
                                          {cat.display_name}
                                        </option>
                                      ))}
                                    </Select>
                                  </div>
                                </div>
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <Button
                                    type="button"
                                    size="sm"
                                    disabled={savingTxId === tx.id}
                                    onClick={() => void saveInlineEdit(tx, false)}
                                    className="h-7 text-[11px]"
                                  >
                                    <Check className="h-3 w-3" aria-hidden="true" />
                                    Salvar
                                  </Button>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    disabled={savingTxId === tx.id}
                                    onClick={() => void saveInlineEdit(tx, true)}
                                    className="h-7 text-[11px]"
                                  >
                                    <BookmarkPlus className="h-3 w-3" aria-hidden="true" />
                                    Salvar e criar regra
                                  </Button>
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setEditingTxId(null)}
                                    className="h-7 text-[11px]"
                                  >
                                    Cancelar
                                  </Button>
                                </div>
                              </div>
                            ) : (
                              <div className="space-y-1">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <span className="font-medium text-foreground">
                                    {tx.classification.category_name ?? "Sem categoria"}
                                  </span>
                                  <span className="text-[11px] text-muted-foreground">
                                    ({NATURE_LABELS[tx.classification.economic_nature] ?? tx.classification.economic_nature})
                                  </span>
                                </div>
                                <StatusBadge tone={srcMeta.tone}>
                                  <Sparkles className="h-2.5 w-2.5" aria-hidden="true" />
                                  {srcMeta.label}
                                </StatusBadge>
                              </div>
                            )}
                          </td>
                          <td className="py-3 text-right whitespace-nowrap">
                            {!isEditing && (
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => startInlineEdit(tx)}
                                className="h-7 text-[11px]"
                              >
                                Corrigir
                              </Button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </SurfaceCard>
        )}

        {/* TAB 2: Observed Future Installments (strictly separated from realized expenses & projections) */}
        {sectionTab === "installments" && (
          <SurfaceCard as="section" aria-label="Parcelas futuras observadas" className="space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CalendarClock className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-foreground">
                  Parcelas futuras observadas ({futureInstallments.length})
                </h2>
              </div>
              <StatusBadge tone="info">
                Fora das despesas realizadas · sem projeções estimadas
              </StatusBadge>
            </div>
            {futureInstallments.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                Nenhuma parcela futura observada nesta sincronização.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-border text-[11px] uppercase tracking-wider text-muted-foreground">
                      <th className="py-2 pr-3">Data da parcela</th>
                      <th className="py-2 pr-3">Compra</th>
                      <th className="py-2 pr-3">Descrição e cartão</th>
                      <th className="py-2 pr-3">Parcela</th>
                      <th className="py-2 pr-3">Faturamento / Vencimento</th>
                      <th className="py-2 text-right">Valor observado</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {futureInstallments.map((tx) => (
                      <tr key={tx.id}>
                        <td className="py-2.5 pr-3 whitespace-nowrap font-medium text-foreground">
                          {formatBrDate(tx.occurred_on)}
                        </td>
                        <td className="py-2.5 pr-3 whitespace-nowrap text-muted-foreground">
                          {tx.purchase_date ? formatBrDate(tx.purchase_date) : "Não informada"}
                        </td>
                        <td className="py-2.5 pr-3">
                          <p className="font-medium text-foreground">{tx.raw_description}</p>
                          <p className="text-[11px] text-muted-foreground">{tx.account_name}</p>
                        </td>
                        <td className="py-2.5 pr-3 whitespace-nowrap">
                          <StatusBadge tone="warning">
                            {tx.installment_number}/{tx.total_installments}
                          </StatusBadge>
                        </td>
                        <td className="py-2.5 pr-3 text-[11px] text-muted-foreground">
                          {tx.bill_forecast_date && (
                            <span className="block">
                              Previsto para {tx.bill_forecast_date.slice(5)}/{tx.bill_forecast_date.slice(0, 4)}
                            </span>
                          )}
                          {tx.official_due_date
                            ? `Vencimento ${formatBrDate(tx.official_due_date)}`
                            : "Fatura fechada indisponível"}
                        </td>
                        <td className="financial-figure py-2.5 text-right font-semibold whitespace-nowrap">
                          {formatMoney(tx.amount, tx.currency_code)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SurfaceCard>
        )}

        {/* TAB 3: Accounts & Explicit Resource Coverage / Limitations */}
        {sectionTab === "coverage" && overview && (
          <SurfaceCard as="section" aria-label="Cobertura por recurso e limitações" className="space-y-3 p-5">
            <h2 className="text-sm font-semibold text-foreground">
              Cobertura por fonte, recurso e limitações conhecidas
            </h2>
            <div className="space-y-2.5">
              {overview.coverage.map((cov) => {
                const meta = COVERAGE_META[cov.coverage_state] ?? {
                  label: cov.coverage_state,
                  tone: "neutral" as StatusTone,
                };
                return (
                  <div
                    key={cov.id}
                    className="space-y-1.5 rounded-xl border border-border-subtle bg-surface/55 p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                        <span className="font-semibold text-foreground">
                          {RESOURCE_LABELS[cov.resource_kind] ?? cov.resource_kind} · {cov.account_name}
                        </span>
                        <StatusBadge tone="neutral">
                          {SOURCE_LABELS[cov.source_namespace] ?? cov.source_namespace}
                        </StatusBadge>
                      </div>
                      <span className="text-[11px] text-muted-foreground">
                        {cov.record_count} registro(s)
                        {cov.period_start && cov.period_end
                          ? ` · ${formatBrDate(cov.period_start)} a ${formatBrDate(cov.period_end)}`
                          : ""}
                      </span>
                    </div>
                    {cov.limitations.length > 0 && (
                      <ul className="space-y-1 pt-1 text-[11px] text-muted-foreground">
                        {cov.limitations.map((lim) => (
                          <li key={lim} className="flex items-start gap-1.5">
                            <AlertTriangle
                              className="mt-0.5 h-3 w-3 shrink-0 text-warning-foreground"
                              aria-hidden="true"
                            />
                            <span>{lim}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                );
              })}
            </div>
          </SurfaceCard>
        )}

        {/* TAB 4: Observed Investment Positions + Sanitized Coverage Probes */}
        {sectionTab === "investments" && (
          <SurfaceCard as="section" aria-label="Posições observadas V4" className="space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground">
                Posições de investimento observadas ({investments.length})
              </h2>
              <StatusBadge tone="warning">
                Custo / preço médio nunca é inventado quando ausente na fonte
              </StatusBadge>
            </div>
            {(overview?.investment_probes?.length ?? 0) > 0 && (
              <div className="space-y-2 rounded-xl border border-border-subtle bg-surface/55 p-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-foreground">
                    Diagnóstico de cobertura Pluggy (somente leitura)
                  </span>
                  <span className="text-[11px] text-muted-foreground">
                    Complemento patrimonial: MyProfit (renda variável, preço médio e proventos)
                  </span>
                </div>
                {(overview?.investment_probes ?? []).map((probe) => {
                  const vm = PROBE_VERDICT_META[probe.coverage_verdict] ?? {
                    label: probe.coverage_verdict,
                    tone: "neutral" as StatusTone,
                  };
                  return (
                    <div key={probe.id} className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge tone={vm.tone}>{vm.label}</StatusBadge>
                        {probe.summary.observed_types && probe.summary.observed_types.length > 0 && (
                          <span className="text-[11px] text-muted-foreground">
                            Tipos observados: {probe.summary.observed_types.join(", ")}
                          </span>
                        )}
                      </div>
                      <span className="text-[11px] text-muted-foreground">
                        {formatDateTimeShort(probe.probed_at)} · {probe.http_calls_used} chamada(s)
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
            {investments.length === 0 ? (
              <p className="text-xs text-muted-foreground">Nenhuma posição observada carregada.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-border text-[11px] uppercase tracking-wider text-muted-foreground">
                      <th className="py-2 pr-3">Ativo</th>
                      <th className="py-2 pr-3">Classe</th>
                      <th className="py-2 pr-3">Saldo observado</th>
                      <th className="py-2 pr-3">Montante original</th>
                      <th className="py-2">Preço médio / Custo</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {investments.map((inv) => (
                      <tr key={inv.id}>
                        <td className="py-2.5 pr-3">
                          <p className="font-medium text-foreground">{inv.instrument_name}</p>
                          <p className="text-[11px] text-muted-foreground">
                            {inv.instrument_code ?? "Sem código"} · {inv.account_name}
                          </p>
                        </td>
                        <td className="py-2.5 pr-3">{inv.asset_class}</td>
                        <td className="financial-figure py-2.5 pr-3 font-semibold">
                          {formatMoney(inv.balance, inv.currency_code)}
                        </td>
                        <td className="financial-figure py-2.5 pr-3 text-muted-foreground">
                          {formatMoney(inv.amount_original, inv.currency_code)}
                        </td>
                        <td className="py-2.5">
                          {inv.cost_basis_status === "AVAILABLE" ? (
                            <span className="financial-figure font-medium text-foreground">
                              {formatMoney(inv.average_price, inv.currency_code)}
                            </span>
                          ) : (
                            <StatusBadge tone="warning">
                              Indisponível na fonte (use MyProfit)
                            </StatusBadge>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SurfaceCard>
        )}
      </div>
    </PageLayout>
  );
}
