// Disposable browser fixture: in-memory SQLite owner, no real backend or data.
import { createServer } from "node:http";
import { DatabaseSync } from "node:sqlite";

const db = new DatabaseSync(":memory:");
db.exec("CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE, password TEXT, name TEXT)");
db.prepare("INSERT INTO users VALUES (?, ?, ?, ?)").run(
  "synthetic-owner", "e2e@example.test", "Synthetic-Only-2026!", "E2E Synthetic Owner",
);
const token = "synthetic-e2e-token";
const json = (response, status, body) => {
  response.writeHead(status, {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "http://127.0.0.1:3100",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, OPTIONS",
  });
  response.end(JSON.stringify(body));
};
const readBody = async (request) => {
  let value = "";
  for await (const chunk of request) {
    value += chunk;
    if (value.length > 4096) throw new Error("body too large");
  }
  return JSON.parse(value || "{}");
};
const readMultipartText = async (request) => {
  let value = "";
  for await (const chunk of request) {
    value += chunk;
    if (value.length > 512 * 1024) throw new Error("multipart too large");
  }
  return value;
};
const buildD7PreviewPayload = (runId) => {
  const effects = Array.from({ length: 52 }, (_, idx) => {
    const year = 2022 + Math.floor(idx / 12);
    const month = String((idx % 12) + 1).padStart(2, "0");
    const ref = `${year}-${month}`;
    const changed = idx >= 45;
    return {
      reference_month: ref,
      changed_fields: changed ? ["patrimonio", "proventos", "pct_mensal"] : [],
      before: { patrimonio: "210000.00", proventos: "520.00", pct_mensal: "1.12" },
      after: {
        patrimonio: changed ? "214800.00" : "210000.00",
        proventos: changed ? "560.00" : "520.00",
        pct_mensal: changed ? "1.45" : "1.12",
      },
    };
  });
  return {
    run_id: runId,
    account_id: "carteira-principal",
    export_scope: { value: "Carteira Principal", authority: "USER_DECLARED" },
    presentation_currency: { value: "BRL", authority: "OBSERVED_FROM_FILE" },
    independently_recalculated_sha256: SYNTHETIC_SOURCE_SHA256,
    source_rows: 52,
    changed_months: 7,
    digest: "d".repeat(64),
    effects,
  };
};
const resumedSyntheticRuns = new Set();
const SYNTHETIC_SOURCE_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

// Synthetic operational vs full transactions matching backend OperationalTransactionOut / TransactionGovernanceOut
const SYNTHETIC_TRANSACTIONS_FULL = [
  {
    raw: {
      provider: "pierre", external_id: "syn-tx-1", account_external_id: "acc-1", account_provider: "pierre",
      account_name: "Conta Principal", description: "Salário Mensal · Crédito Sintético",
      original_description: "TED SALARIO SYNTHETIC EMPREGADOR", category: "FINANCAS", original_category: "FINANCAS",
      amount: 14500.0, currency: "BRL", date: "2026-12-09T00:00:00", status: "POSTED", type: "CREDIT",
      merchant_name: "Empregador Sintético SA", bill_id: null, installment_number: null, total_installments: null,
      receiver_name: "E2E Synthetic Owner", payer_name: "Empregador Sintético SA",
      monetary: { original_amount: "14500.00", original_currency: "BRL", brl_amount: "14500.00", source: "ORIGINAL_BRL", status: "REPORTED", reason: null },
    },
    governance: { governance_status: "CLASSIFIED", economic_classification: "ENTRADA", investment_name: null, notes: "Crédito mensal sintético", governed_at: "2026-12-09T10:00:00Z" },
    customization: { effective_description: "Salário Mensal · Crédito Sintético", effective_category: "FINANCAS", effective_category_provider: "pierre", custom_description: null, custom_category: null, revision: 0 },
  },
  {
    raw: {
      provider: "pierre", external_id: "syn-tx-2", account_external_id: "acc-1", account_provider: "pierre",
      account_name: "Conta Principal", description: "Condomínio Residencial Horizonte",
      original_description: "BOLETO COND HORIZONTE 12/2026", category: "MORADIA", original_category: "MORADIA",
      amount: 1850.0, currency: "BRL", date: "2026-12-08T00:00:00", status: "POSTED", type: "DEBIT",
      merchant_name: "Administradora Horizonte", bill_id: null, installment_number: null, total_installments: null,
      receiver_name: "Condomínio Horizonte", payer_name: "E2E Synthetic Owner",
      monetary: { original_amount: "1850.00", original_currency: "BRL", brl_amount: "1850.00", source: "ORIGINAL_BRL", status: "REPORTED", reason: null },
    },
    governance: { governance_status: "CLASSIFIED", economic_classification: "SAIDA", investment_name: null, notes: null, governed_at: "2026-12-08T11:00:00Z" },
    customization: { effective_description: "Condomínio Residencial Horizonte", effective_category: "MORADIA", effective_category_provider: "pierre", custom_description: "Condomínio Residencial Horizonte", custom_category: null, revision: 1 },
  },
  {
    raw: {
      provider: "pierre", external_id: "syn-tx-3", account_external_id: "acc-2", account_provider: "pierre",
      account_name: "Cartão Corporativo", description: "Supermercado Central Sintético",
      original_description: "SUPERMERCADO CENTRAL LTDA", category: "ALIMENTACAO", original_category: "ALIMENTACAO",
      amount: 642.8, currency: "BRL", date: "2026-12-07T00:00:00", status: "POSTED", type: "DEBIT",
      merchant_name: "Supermercado Central", bill_id: "bill-2026-12", installment_number: null, total_installments: null,
      receiver_name: null, payer_name: null,
      monetary: { original_amount: "642.80", original_currency: "BRL", brl_amount: "642.80", source: "ORIGINAL_BRL", status: "REPORTED", reason: null },
    },
    governance: { governance_status: "CLASSIFIED", economic_classification: "SAIDA", investment_name: null, notes: null, governed_at: "2026-12-07T14:00:00Z" },
    customization: { effective_description: "Supermercado Central Sintético", effective_category: "ALIMENTACAO", effective_category_provider: "pierre", custom_description: null, custom_category: null, revision: 0 },
  },
  {
    raw: {
      provider: "pierre", external_id: "syn-tx-4", account_external_id: "acc-2", account_provider: "pierre",
      account_name: "Cartão Corporativo", description: "Assinatura Cloud Analytics",
      original_description: "CLOUD ANALYTICS INC SAN FRANCISCO", category: "ASSINATURAS", original_category: "ASSINATURAS",
      amount: 49.0, currency: "USD", date: "2026-12-05T00:00:00", status: "POSTED", type: "DEBIT",
      merchant_name: "Cloud Analytics Inc", bill_id: "bill-2026-12", installment_number: null, total_installments: null,
      receiver_name: null, payer_name: null,
      monetary: { original_amount: "49.00", original_currency: "USD", brl_amount: null, source: null, status: "UNAVAILABLE", reason: "NON_BRL_WITHOUT_FX" },
    },
    governance: { governance_status: "PENDING", economic_classification: null, investment_name: null, notes: null, governed_at: null },
    customization: { effective_description: "Assinatura Cloud Analytics", effective_category: "ASSINATURAS", effective_category_provider: "pierre", custom_description: null, custom_category: null, revision: 0 },
  },
];

const SYNTHETIC_TRANSACTIONS_OPERATIONAL = SYNTHETIC_TRANSACTIONS_FULL.map((tx) => ({
  provider: tx.raw.provider,
  external_id: tx.raw.external_id,
  account_provider: tx.raw.account_provider,
  account_external_id: tx.raw.account_external_id,
  account_name: tx.raw.account_name,
  date: tx.raw.date,
  description: tx.customization.effective_description,
  description_source: tx.customization.custom_description ? "USER_OVERRIDE" : "OBSERVED",
  category_provider: tx.customization.effective_category_provider,
  category_name: tx.customization.effective_category,
  category_display_name: tx.customization.effective_category,
  category_source: tx.customization.custom_category ? "USER_OVERRIDE" : "OBSERVED",
  governance_status: tx.governance.governance_status,
  economic_classification: tx.governance.economic_classification,
  transaction_status: tx.raw.status,
  transaction_type: tx.raw.type,
  original_amount: tx.raw.monetary.original_amount,
  original_currency: tx.raw.monetary.original_currency,
  brl_amount: tx.raw.monetary.brl_amount,
  money_status: tx.raw.monetary.status,
  money_source: tx.raw.monetary.source,
  money_reason: tx.raw.monetary.reason,
}));

const FP_1 = "sha256:" + "1".repeat(64);
const FP_2 = "sha256:" + "2".repeat(64);
const FP_3 = "sha256:" + "3".repeat(64);

const SYNTHETIC_RECURRING_CANDIDATES = [
  {
    candidate_id: "rec-1", evidence_fingerprint: FP_1, display_name: "Condomínio Residencial Horizonte",
    category_provider: "pierre", category_name: "MORADIA", category_display_name: "Moradia",
    periodicity: "MONTHLY", state: "CONFIRMED", decision: "CONFIRMED", decision_revision: 1,
    occurrence_count: 6, observed_months: ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"],
    first_occurrence_on: "2026-07-08", last_occurrence_on: "2026-12-08", window_start: "2026-06-10", window_end: "2026-12-10",
    current_month_partial: false, money_coverage: "COMPLETE", uncovered_count: 0,
    observed_total_brl: "11100.00", last_amount_brl: "1850.00", estimated_monthly_brl: "1850.00", annual_equivalent_brl: "22200.00",
    estimate_reference_brl: "1850.00", estimate_reference_on: "2026-12-08", estimate_money_source: "ORIGINAL_BRL",
    estimate_status: "AVAILABLE", estimate_reason: null, duplicate_like: false,
    occurrences: Array.from({ length: 6 }, (_, i) => ({
      source_key: `occ-1-${i + 1}`, occurred_on: `2026-${String(12 - i).padStart(2, "0")}-08`,
      description: `Boleto Condomínio Horizonte ${String(12 - i).padStart(2, "0")}/2026`,
      original_amount: "1850.00", original_currency: "BRL", amount_brl: "1850.00",
      money_source: "ORIGINAL_BRL", provisional: false,
    })),
  },
  {
    candidate_id: "rec-2", evidence_fingerprint: FP_2, display_name: "Internet Fibra 600Mbps",
    category_provider: "pierre", category_name: "ASSINATURAS", category_display_name: "Assinaturas",
    periodicity: "MONTHLY", state: "CONFIRMED", decision: "CONFIRMED", decision_revision: 1,
    occurrence_count: 5, observed_months: ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"],
    first_occurrence_on: "2026-08-05", last_occurrence_on: "2026-12-05", window_start: "2026-06-10", window_end: "2026-12-10",
    current_month_partial: false, money_coverage: "COMPLETE", uncovered_count: 0,
    observed_total_brl: "649.50", last_amount_brl: "129.90", estimated_monthly_brl: "129.90", annual_equivalent_brl: "1558.80",
    estimate_reference_brl: "129.90", estimate_reference_on: "2026-12-05", estimate_money_source: "ORIGINAL_BRL",
    estimate_status: "AVAILABLE", estimate_reason: null, duplicate_like: false,
    occurrences: Array.from({ length: 5 }, (_, i) => ({
      source_key: `occ-2-${i + 1}`, occurred_on: `2026-${String(12 - i).padStart(2, "0")}-05`,
      description: `Fatura Fibra Sintética ${String(12 - i).padStart(2, "0")}/2026`,
      original_amount: "129.90", original_currency: "BRL", amount_brl: "129.90",
      money_source: "ORIGINAL_BRL", provisional: false,
    })),
  },
  {
    candidate_id: "rec-3", evidence_fingerprint: FP_3, display_name: "Streaming Música & Podcasts",
    category_provider: "pierre", category_name: "ASSINATURAS", category_display_name: "Assinaturas",
    periodicity: "MONTHLY", state: "CANDIDATE", decision: null, decision_revision: 0,
    occurrence_count: 3, observed_months: ["2026-10", "2026-11", "2026-12"],
    first_occurrence_on: "2026-10-04", last_occurrence_on: "2026-12-04", window_start: "2026-06-10", window_end: "2026-12-10",
    current_month_partial: true, money_coverage: "COMPLETE", uncovered_count: 0,
    observed_total_brl: "104.70", last_amount_brl: "34.90", estimated_monthly_brl: null, annual_equivalent_brl: null,
    estimate_reference_brl: null, estimate_reference_on: null, estimate_money_source: null,
    estimate_status: "NOT_CONFIRMED", estimate_reason: null, duplicate_like: false,
    occurrences: Array.from({ length: 3 }, (_, i) => ({
      source_key: `occ-3-${i + 1}`, occurred_on: `2026-${String(12 - i).padStart(2, "0")}-04`,
      description: `Streaming Plano Família ${String(12 - i).padStart(2, "0")}/2026`,
      original_amount: "34.90", original_currency: "BRL", amount_brl: "34.90",
      money_source: "ORIGINAL_BRL", provisional: false,
    })),
  },
];

const SYNTHETIC_OBSERVED_INSTALLMENTS = Array.from({ length: 60 }, (_, idx) => {
  const num = idx + 1;
  const day = String(Math.max(1, 28 - (idx % 27))).padStart(2, "0");
  const month = idx < 30 ? "12" : "11";
  const isSecondAccount = idx % 2 === 1;
  const isUnverifiedCurrency = idx === 1;
  const isForeign = idx === 2;
  const isIncomplete = idx === 3;
  return {
    provider: "pierre",
    external_id: `syn-inst-${num}`,
    account_provider: "pierre",
    account_external_id: isSecondAccount ? "acc-2" : "acc-1",
    account_name: isSecondAccount ? "Cartão Corporativo" : "Conta Principal",
    description:
      idx === 0
        ? "Notebook Trabalho 14\" 06/12"
        : idx === 1
          ? "Compra Exterior Sem Moeda 02/03"
          : idx === 2
            ? "Assinatura Internacional USD 04/12"
            : `Parcela Sintética #${num} 0${(idx % 6) + 1}/06`,
    description_source: "OBSERVED",
    category_provider: "pierre",
    category_name: idx === 0 ? "ELETRONICOS" : idx === 2 ? "ASSINATURAS" : "COMPRAS",
    category_display_name: idx === 0 ? "Eletrônicos" : idx === 2 ? "Assinaturas" : "Compras",
    category_source: "OBSERVED",
    date: `2026-${month}-${day}`,
    transaction_status: "POSTED",
    installment_number: isIncomplete ? null : (idx % 6) + 1,
    total_installments: idx === 0 || idx === 2 ? 12 : idx === 1 ? 3 : 6,
    metadata_status: isIncomplete ? "INCOMPLETE" : "COMPLETE",
    original_amount: idx === 0 ? "450.00" : isForeign ? "49.00" : `${(120 + idx * 5).toFixed(2)}`,
    original_currency: isUnverifiedCurrency ? null : isForeign ? "USD" : "BRL",
    brl_amount: isUnverifiedCurrency || isForeign ? null : idx === 0 ? "450.00" : `${(120 + idx * 5).toFixed(2)}`,
    money_status: isUnverifiedCurrency || isForeign ? "UNAVAILABLE" : "REPORTED",
    money_reason: isUnverifiedCurrency ? "CURRENCY_UNVERIFIED" : isForeign ? "FX_UNAVAILABLE" : null,
  };
});

const CERTIFIED_ACCOUNTS = new Set(["pierre:acc-1", "pierre:acc-2"]);

createServer(async (request, response) => {
  if (request.method === "OPTIONS") return json(response, 204, {});
  if (request.url === "/health") return json(response, 200, { state: "SYNTHETIC" });
  if (request.url === "/api/v1/auth/login" && request.method === "POST") {
    try {
      const body = await readBody(request);
      const user = db.prepare("SELECT id,email,name FROM users WHERE email=? AND password=?")
        .get(body.email, body.password);
      if (!user) return json(response, 401, { detail: "Credenciais sintéticas inválidas" });
      return json(response, 200, { access_token: token, token_type: "bearer", expires_in: 3600,
        user: { ...user, role: "VIEWER", is_active: true, is_verified: true } });
    } catch { return json(response, 400, { detail: "Requisição inválida" }); }
  }
  if (request.headers.authorization !== `Bearer ${token}`) return json(response, 401, { detail: "Unauthorized" });
  const parsedUrl = new URL(request.url, "http://127.0.0.1:38080");
  const path = parsedUrl.pathname;

  // --- Controle Financeiro synthetic endpoints reflecting real backend contracts ---
  if (path === "/api/v1/governance/transactions") {
    const view = parsedUrl.searchParams.get("view") ?? "full";
    const items = view === "operational" ? SYNTHETIC_TRANSACTIONS_OPERATIONAL : SYNTHETIC_TRANSACTIONS_FULL;
    return json(response, 200, { items, total: items.length, page: 1, page_size: 50, total_pages: 1 });
  }
  if (path.startsWith("/api/v1/governance/transactions/")) {
    const parts = path.split("/");
    const extId = decodeURIComponent(parts[6] ?? "");
    const action = parts[7] ?? "";
    const match = SYNTHETIC_TRANSACTIONS_FULL.find((item) => item.raw.external_id === extId);
    if (!match) return json(response, 404, { detail: "Transação indisponível" });
    if (action === "history" && request.method === "GET") {
      return json(response, 200, []);
    }
    if (action === "classify" && request.method === "PATCH") {
      const body = await readBody(request);
      if (body.reason === "SIMULAR_ERRO") {
        return json(response, 500, { detail: "Falha simulada ao classificar" });
      }
      match.governance = {
        ...match.governance,
        governance_status: "CLASSIFIED",
        economic_classification: body.economic_classification,
        investment_name: body.investment_name ?? null,
        notes: body.notes ?? null,
      };
      return json(response, 200, match);
    }
    return json(response, 200, { ...match, history: [], history_available: true });
  }
  if (path === "/api/v1/governance/summary") {
    return json(response, 200, {
      total_entrada: 14500.0, total_saida: 2492.8, resultado: 12007.2,
      currency_status: "BRL", provisional: false, pending_count: 1, classified_count: 3, ignored_count: 0,
    });
  }
  if (path === "/api/v1/categories") {
    return json(response, 200, [
      { provider: "pierre", name: "MORADIA", display_name: "Moradia" },
      { provider: "pierre", name: "ALIMENTACAO", display_name: "Alimentação" },
      { provider: "finanalytics", name: "educacao", display_name: "Educação continuada" },
    ]);
  }
  if (path === "/api/v1/categories/own") {
    return json(response, 200, [
      { provider: "finanalytics", name: "educacao", display_name: "Educação continuada", archived: false, revision: 2 },
    ]);
  }
  if (path === "/api/v1/accounts") {
    return json(response, 200, [
      { name: "Conta Principal", provider: "pierre", external_id: "acc-1" },
      { name: "Cartão Corporativo", provider: "pierre", external_id: "acc-2" },
    ]);
  }
  if (path === "/api/v1/recurring-expenses") {
    const includeOccurrences = parsedUrl.searchParams.get("include_occurrences") !== "false";
    const candidates = includeOccurrences
      ? SYNTHETIC_RECURRING_CANDIDATES
      : SYNTHETIC_RECURRING_CANDIDATES.map(({ occurrences: _ignored, ...rest }) => rest);
    return json(response, 200, {
      as_of: "2026-12-10", source: "GOVERNED_PIERRE_EXPENSES", candidates,
      estimate_summary: {
        confirmed_count: 2, estimated_count: 2, unavailable_count: 0, coverage: "COMPLETE",
        available_monthly_brl: "1979.90", available_annual_brl: "23758.80",
        method: "LAST_CONFIRMED", not_future_obligation: true,
      },
    });
  }
  const occMatch = path.match(/^\/api\/v1\/recurring-expenses\/([^/]+)\/occurrences$/);
  if (occMatch) {
    const candidateId = decodeURIComponent(occMatch[1]);
    const item = SYNTHETIC_RECURRING_CANDIDATES.find((c) => c.candidate_id === candidateId);
    if (!item) return json(response, 404, { detail: "Candidato indisponível" });
    return json(response, 200, {
      candidate_id: item.candidate_id, as_of: "2026-12-10",
      evidence_fingerprint: item.evidence_fingerprint, state: item.state,
      occurrence_count: item.occurrence_count, money_coverage: item.money_coverage,
      occurrences: item.occurrences,
    });
  }
  const histMatch = path.match(/^\/api\/v1\/recurring-expenses\/([^/]+)\/history$/);
  if (histMatch) {
    return json(response, 200, [{
      decision: "CONFIRMED", revision: 1, evidence_fingerprint: FP_1,
      observed_count: 6, last_occurrence_on: "2026-12-08", changed_at: "2026-11-15T12:00:00Z",
      periodicity: "MONTHLY", money_coverage: "COMPLETE", observed_total_brl: "11100.00", source_keys: ["occ-1-1"],
    }]);
  }
  if (path === "/api/v1/budget/monthly/categories") {
    return json(response, 200, [
      { provider: "pierre", name: "MORADIA", display_name: "Moradia" },
      { provider: "pierre", name: "ALIMENTACAO", display_name: "Alimentação" },
      { provider: "finanalytics", name: "educacao", display_name: "Educação continuada" },
    ]);
  }
  if (/^\/api\/v1\/budget\/monthly\/\d{4}-\d{2}$/.test(path)) {
    const month = path.split("/").pop();
    return json(response, 200, {
      month, partial_month: true, planned_brl: "7000.00", realized_brl: "6530.50", provisional: false,
      categories: [
        { category_provider: "pierre", category_name: "MORADIA", category_display_name: "Moradia", limit_brl: "4000.00", revision: 1, realized_brl: "3920.00", remaining_brl: "80.00", exceeded_brl: "0.00", used_percent: "98.0", uncovered_count: 0, provisional: false },
        { category_provider: "pierre", category_name: "ALIMENTACAO", category_display_name: "Alimentação", limit_brl: "2000.00", revision: 1, realized_brl: "2490.50", remaining_brl: "0.00", exceeded_brl: "490.50", used_percent: "124.5", uncovered_count: 0, provisional: false },
      ],
    });
  }
  if (path === "/api/v1/pierre/installments/observed") {
    const startDate = parsedUrl.searchParams.get("start_date");
    const endDate = parsedUrl.searchParams.get("end_date");
    const accountProvider = parsedUrl.searchParams.get("account_provider");
    const accountExternalId = parsedUrl.searchParams.get("account_external_id");
    const qRaw = parsedUrl.searchParams.get("q");
    const q = qRaw ? qRaw.trim() : null;
    const metadataStatusRaw = parsedUrl.searchParams.get("metadata_status");
    const metadataStatus = metadataStatusRaw ? metadataStatusRaw.trim().toUpperCase() : null;
    const page = Math.max(1, Number(parsedUrl.searchParams.get("page") ?? "1"));
    const pageSize = Math.min(200, Math.max(1, Number(parsedUrl.searchParams.get("page_size") ?? "50")));

    if (startDate && endDate && startDate > endDate) {
      return json(response, 422, { detail: "Invalid date range" });
    }
    if ((accountProvider === null) !== (accountExternalId === null)) {
      return json(response, 422, { detail: "Account requires provider and external_id" });
    }
    if (accountProvider !== null && !CERTIFIED_ACCOUNTS.has(`${accountProvider}:${accountExternalId}`)) {
      return json(response, 403, { detail: "Account outside certified scope" });
    }
    if (q && q.length > 120) {
      return json(response, 422, { detail: "Search exceeds 120 characters" });
    }
    if (metadataStatus && !["COMPLETE", "INCOMPLETE", "INCONSISTENT"].includes(metadataStatus)) {
      return json(response, 422, { detail: "Invalid metadata status" });
    }

    const filtered = SYNTHETIC_OBSERVED_INSTALLMENTS.filter((item) => {
      if (accountProvider && (item.account_provider !== accountProvider || item.account_external_id !== accountExternalId)) {
        return false;
      }
      if (startDate && item.date < startDate) return false;
      if (endDate && item.date > endDate) return false;
      if (metadataStatus && item.metadata_status !== metadataStatus) return false;
      if (q && !item.description.toLowerCase().includes(q.toLowerCase())) return false;
      return true;
    });

    const total = filtered.length;
    const completeMetadataCount = filtered.filter((i) => i.metadata_status === "COMPLETE").length;
    const insufficientBrlCount = filtered.filter((i) => i.brl_amount === null).length;
    const brlCoveredCount = total - insufficientBrlCount;
    const pct = (num, den) => (den > 0 ? ((num / den) * 100).toFixed(2) : null);
    const filtersApplied = [];
    if (startDate) filtersApplied.push("start_date");
    if (endDate) filtersApplied.push("end_date");
    if (accountProvider) filtersApplied.push("account");
    if (q) filtersApplied.push("q");
    if (metadataStatus) filtersApplied.push("metadata_status");

    const slice = filtered.slice((page - 1) * pageSize, page * pageSize);
    return json(response, 200, {
      source: "GOVERNED_PIERRE_TRANSACTIONS",
      state: total > 0 ? "OBSERVED" : "NO_OBSERVATIONS",
      coverage: "OBSERVED_ONLY",
      purchase_grouping_available: false,
      purchase_grouping_reason: "ORIGINAL_PURCHASE_ID_NOT_PRESERVED",
      future_obligations_available: false,
      filtered_summary: {
        complete_metadata_count: completeMetadataCount,
        insufficient_brl_evidence_count: insufficientBrlCount,
        metadata_coverage: { numerator: completeMetadataCount, denominator: total, percent: pct(completeMetadataCount, total) },
        brl_evidence_coverage: { numerator: brlCoveredCount, denominator: total, percent: pct(brlCoveredCount, total) },
        filters_applied: filtersApplied,
      },
      items: slice,
      total,
      page,
      page_size: pageSize,
    });
  }
  if (path === "/api/v1/pierre/installments") {
    // Mirrors current real backend scope gate until certified account scope is restored
    return json(response, 403, { detail: { code: "INSTALLMENTS_SCOPE_UNCERTIFIED" } });
  }
  if (path === "/api/v1/dashboard/wealth") {
    return json(response, 200, {
      month: parsedUrl.searchParams.get("month") ?? "2026-12", reference_date: "2026-12-08", coverage: "PARTIAL",
      investment_portfolio: { amount: "248750.40", currency: "BRL", reference_month: "2026-11", source: "MYPROFIT_EVOLUCAO" },
      bank_availability: "34210.85", recognized_liabilities: "4890.00", gross_wealth: null, net_wealth: null,
      reasons: ["ASSET_COVERAGE_UNCONFIRMED"],
    });
  }
  if (path === "/api/v1/dashboard/summary-v2") {
    return json(response, 200, {
      currency_status: "BRL",
      month: parsedUrl.searchParams.get("month") ?? "2026-12",
      coverage: {
        current: { state: "OBSERVED_WITH_PENDING", classified_count: 3, pending_count: 1 },
        previous: { state: "OBSERVED_PARTIAL", classified_count: 4, pending_count: 0 },
      },
      receitas: { current: 18450.0, previous: 17200.0, delta_pct: 7.3 },
      despesas: { current: 9640.5, previous: 10380.25, delta_pct: -7.1 },
      saldo_liquido: { current: 8809.5, previous: 6819.75, delta_pct: 29.2 },
    });
  }
  if (path === "/api/v1/dashboard/pacing-v2") {
    return json(response, 200, {
      currency_status: "BRL", current_month: "2026-12", previous_month: "2026-11",
      current_expenses: 9640.5, previous_expenses: 10380.25, delta_percentage: -7.1,
      trend: "DOWN", severity: "LOW", message: "Ritmo abaixo do mês anterior.",
      daily_data: [
        { date: "2026-12-01", current_amount: 1200, previous_amount: 1450 },
        { date: "2026-12-05", current_amount: 4120, previous_amount: 4980 },
        { date: "2026-12-12", current_amount: 9640.5, previous_amount: 10380.25 },
      ],
    });
  }
  if (path === "/api/v1/dashboard/heatmap") {
    return json(response, 200, Array.from({ length: 31 }, (_, i) => ({
      date: `2026-12-${String(i + 1).padStart(2, "0")}`,
      amount: i < 10 ? "350.00" : "0.00",
      intensity: i < 10 ? ((i % 4) + 1) * 0.22 : 0,
    })));
  }
  if (path === "/api/v1/dashboard/categories") {
    return json(response, 200, [
      { category: "MORADIA", category_provider: "pierre", category_name: "MORADIA", total: 3920.0 },
      { category: "ALIMENTACAO", category_provider: "pierre", category_name: "ALIMENTACAO", total: 2490.5 },
      { category: "TRANSPORTE", category_provider: "pierre", category_name: "TRANSPORTE", total: 1120.0 },
    ]);
  }

  // --- Existing Market / Explore / Monitor / Income / Operations endpoints ---
  if (path === "/api/v1/watchlist") return json(response, 200, [{ market: "B3", symbol: "SYNTH4" }]);
  if (path === "/api/v1/market/catalog") return json(response, 200, [
    { market: "B3", symbol: "PETR4", source: "BRAPI_DEMO" },
    { market: "B3", symbol: "WEGE3", source: "BRAPI_AUTHENTICATED" },
  ]);
  if (path === "/api/v1/market/indicators") return json(response, 200, [
    { key: "BCB_SGS_SELIC_TARGET", concept: "Meta Selic", frequency: "DAILY", unit: "PERCENT_PER_YEAR", source: "BCB/SGS" },
    { key: "BCB_SGS_IPCA_MONTHLY", concept: "IPCA mensal", frequency: "MONTHLY", unit: "PERCENT_PER_MONTH", source: "BCB/SGS" },
  ]);
  if (path.startsWith("/api/v1/market/indicators/")) {
    if (request.method === "POST") return json(response, 200, { status: "SUCCESS" });
    const indicatorKey = decodeURIComponent(path.split("/").pop() ?? "BCB_SGS_SELIC_TARGET");
    const isIpca = indicatorKey === "BCB_SGS_IPCA_MONTHLY";
    const unit = isIpca ? "PERCENT_PER_MONTH" : "PERCENT_PER_YEAR";
    return json(response, 200, {
      key: indicatorKey, concept: isIpca ? "IPCA mensal" : "Meta Selic",
      frequency: isIpca ? "MONTHLY" : "DAILY", unit, source: "BCB/SGS", series_id: isIpca ? "433" : "432",
      source_url: "https://api.bcb.gov.br/", license_id: "ODbL", period_days: 90,
      last_known: { observation_date: "2026-12-08", value: isIpca ? "0.42" : "12.25", unit,
        published_at: "2026-12-08", retrieved_at: "2026-12-10T10:00:00Z", revision_count: 0 },
      history: [
        { observation_date: "2026-10-01", value: isIpca ? "0.35" : "10.75", unit, published_at: "2026-10-01", retrieved_at: "2026-12-10T10:00:00Z", revision_count: 0 },
        { observation_date: "2026-11-01", value: isIpca ? "0.39" : "11.25", unit, published_at: "2026-11-01", retrieved_at: "2026-12-10T10:00:00Z", revision_count: 0 },
        { observation_date: "2026-12-08", value: isIpca ? "0.42" : "12.25", unit, published_at: "2026-12-08", retrieved_at: "2026-12-10T10:00:00Z", revision_count: 0 },
      ],
      value_status: "LAST_KNOWN", freshness: "UNKNOWN", availability: "PARTIAL",
      coverage_start: "2026-10-01", coverage_end: "2026-12-08",
      sync_state: "SUCCESS", last_success_at: "2026-12-10T10:00:00Z",
      reason: null, mode: "SYNTHETIC_FIXTURE", as_of: "2026-12-10T10:00:00Z",
    });
  }
  const publicAssetMatch = path.match(/^\/api\/v1\/market\/assets\/([^/]+)\/([^/]+)$/);
  if (publicAssetMatch) {
    const market = decodeURIComponent(publicAssetMatch[1]).toUpperCase();
    const symbol = decodeURIComponent(publicAssetMatch[2]).toUpperCase();
    const period = parsedUrl.searchParams.get("period") ?? "3mo";
    const admitted = new Set(["PETR4", "VALE3", "ITUB4", "WEGE3", "SYNTH4"]);
    if (market !== "B3" || !admitted.has(symbol)) {
      return json(response, 404, { detail: { code: "PUBLIC_INSTRUMENT_NOT_ADMITTED" } });
    }
    return json(response, 200, {
      contract: "PUBLIC_ASSET_R3_G.v1",
      identity: { market, symbol, state: "ADMITTED_FOR_BRAPI_ADJUSTED_CLOSE" },
      quote: { state: "NOT_ADMITTED", value: null, reason: "CURRENT_QUOTE_FIELD_NOT_ADMITTED" },
      history: {
        state: "OBSERVED", provider_state: "AVAILABLE", reason: null, period,
        price_basis: "ADJUSTED", currency: "BRL",
        last_observed: { date: "2026-12-08", adjusted_close: "37.85", currency: "BRL", source: "BRAPI_FREE", acquired_at: "2026-12-10T10:00:00Z" },
        points: [
          { date: "2026-10-10", adjusted_close: "35.40" },
          { date: "2026-11-10", adjusted_close: "36.75" },
          { date: "2026-12-08", adjusted_close: "37.85" },
        ],
        observed_sessions: 3, known_gaps: 0, coverage: "OBSERVED_SESSIONS_ONLY",
        freshness: "UNKNOWN", freshness_reason: "TRADING_CALENDAR_NOT_CERTIFIED",
        acquisition_health: "UNKNOWN",
      },
      technical: {
        indicators: [
          { key: "RSI14", label: "RSI 14", state: "AVAILABLE", value: "58.40", unit: null },
          { key: "SMA20", label: "Média 20d", state: "AVAILABLE", value: "36.90", unit: "BRL" },
        ],
      },
      fundamentals: { state: "NOT_LINKED", reason: "POINT_IN_TIME_ISSUER_LINK_NOT_CERTIFIED" },
      private_position: { state: "NOT_INCLUDED", reason: "PUBLIC_READ_INDEPENDENT_OF_PORTFOLIO" },
      provenance: { provider: "BRAPI_FREE", attribution: "brapi.dev", observation_source: "BRAPI_FREE", acquired_at: "2026-12-10T10:00:00Z" },
      portfolio_valuation_authority: false,
    });
  }
  if (path.startsWith("/api/v1/market/radar/")) return json(response, 200, {
    identity: { market: "B3", symbol: "SYNTH4" }, state: "SOURCE_NOT_ADMITTED",
    reason: "SYNTHETIC_UNAVAILABLE", last_observed: null, history: [], price_change: null,
    technical: { indicators: [] },
  });
  if (path === "/api/v1/market/news/cvm") return json(response, 200, {
    state: "AVAILABLE", returned_count: 1, eligible_count: 1, coverage: "SYNTHETIC",
    acquired_at: "2026-12-04T00:00:00Z", events: [{ id: "SYNTH-1", version: "1",
      category: "Fato Relevante", title: "Documento sintético", reference_date: "2026-12-01",
      delivery_date: "2026-12-02", publication_date: null,
      url: "https://www.rad.cvm.gov.br/", source: "CVM_IPE" }],
  });
  if (path === "/api/v1/market/announced-distributions/cvm") return json(response, 200, {
    state: "EVIDENCE_REQUIRED", reason: "DOCUMENT_TERMS_NOT_ADMITTED",
    announced_events: [], review_documents: [{ issuer_cnpj: "synthetic", document_id: "SYNTH-2",
      version: "1", title: "Aviso sintético para revisão", document_url: "https://www.rad.cvm.gov.br/",
      delivery_date: "2026-12-02", publication_date: null,
      terms_state: "NOT_EXTRACTED", payment_state: "NOT_OBSERVED" }],
  });
  if (path === "/api/v1/market/fundamentals/cvm-annual-comparison") return json(response, 200, {
    state: "AVAILABLE", reason: null, period_start: "2024-12-31", period_end: "2025-12-31",
    basis: "CONSOLIDATED", currency: "BRL", methodology: "SYNTHETIC_FIXTURE",
    metrics: { ROE: { state: "AVAILABLE", percent: "15", reason: null },
      ROA: { state: "AVAILABLE", percent: "7.5", reason: null } },
  });
  if (path === "/api/v1/market/instruments/cvm-fca") return json(response, 200, {
    state: "AVAILABLE", source_url: "https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca",
    license: "ODbL", archive_sha256: "synthetic-only", acquired_at: "2026-12-04T00:00:00Z",
    coverage: "FCA_REFERENCE_DATE_ONLY; SYNTHETIC_FIXTURE",
    links: [{ market: "B3", symbol: "PETR4", state: "CONFIRMED", as_of: "2024-01-01",
      issuer_cnpj: "33.000.167/0001-01", document_ids: ["synthetic-document"], versions: ["1"] }],
  });
  if (path === "/api/v1/market/explore/compare") return json(response, 200, {
    state: "UNAVAILABLE", reason: "SYNTHETIC_NO_COMPARABLE_PERIOD", period: "3mo", assets: [],
  });
  if (path === "/api/v1/income/payments") return json(response, 200, {
    state: "PARTIAL", methodology: "SYNTHETIC_INC", as_of: "2026-12-04",
    observed_event_count: 4, excluded_future_dated_count: 1,
    coverage: "SYNTHETIC_ONLY", limitations: ["CURRENCY_UNVERIFIED"],
    monthly: [
      { month: "2025-11", event_count: 1, amount: null, currency: null, coverage: "SYNTHETIC_ONLY", reason: null },
      { month: "2026-10", event_count: 1, amount: null, currency: null, coverage: "SYNTHETIC_ONLY", reason: null },
      { month: "2026-11", event_count: 2, amount: null, currency: null, coverage: "SYNTHETIC_ONLY", reason: "CURRENCY_UNVERIFIED" },
    ],
    recorded_myprofit: {
      state: "PARTIAL",
      included_count: 3,
      excluded_unverified_count: 1,
      excluded_future_count: 1,
      observed_count: 4,
      amount_basis: "RECEIVED_UNSPECIFIED_GROSS_OR_NET",
      coverage: "SYNTHETIC_ONLY",
      monthly: [
        { month: "2025-11", currency: "BRL", event_type: "RENDIMENTO", amount: "180.00", event_count: 1 },
        { month: "2026-10", currency: "BRL", event_type: "RENDIMENTO", amount: "210.50", event_count: 1 },
        { month: "2026-11", currency: "BRL", event_type: "RENDIMENTO", amount: "225.40", event_count: 1 },
      ],
      totals_by_currency_and_type: [
        {
          currency: "BRL",
          event_type: "RENDIMENTO",
          current_month: "225.40",
          current_year: "435.90",
          trailing_12_months: "615.90",
          observed_month_average: "205.30",
          observed_month_count: 3,
          by_asset: [{ ticker: "KNCR11", amount: "615.90", share_percent: "100.00" }],
          by_class: [{ asset_class: "FII", amount: "615.90", share_percent: "100.00" }],
        },
      ],
    },
    events: [
      { id: "syn-ev-3", payment_date: "2026-11-14", asset_id: "22222222-2222-4222-8222-222222222222",
        ticker: "KNCR11", asset_class: "FII", event_type: "RENDIMENTO",
        recorded_amount: "225.40", currency: "BRL", amount_basis: "RECEIVED_UNSPECIFIED_GROSS_OR_NET",
        source: "MYPROFIT_PROVENTOS", run_id: "synthetic-run", event_state: "MYPROFIT_RECORDED_PAST" },
      { id: "synthetic-event", payment_date: "2026-11-01", asset_id: "synthetic-asset",
        ticker: "SYNTH4", asset_class: "STOCK", event_type: "DIVIDENDO",
        recorded_amount: "1.25", currency: null, amount_basis: "UNSPECIFIED",
        source: "SYNTHETIC", run_id: "synthetic-run", event_state: "MYPROFIT_RECORDED_PAST" },
      { id: "syn-ev-2", payment_date: "2026-10-14", asset_id: "22222222-2222-4222-8222-222222222222",
        ticker: "KNCR11", asset_class: "FII", event_type: "RENDIMENTO",
        recorded_amount: "210.50", currency: "BRL", amount_basis: "RECEIVED_UNSPECIFIED_GROSS_OR_NET",
        source: "MYPROFIT_PROVENTOS", run_id: "synthetic-run", event_state: "MYPROFIT_RECORDED_PAST" },
      { id: "syn-ev-1", payment_date: "2025-11-14", asset_id: "22222222-2222-4222-8222-222222222222",
        ticker: "KNCR11", asset_class: "FII", event_type: "RENDIMENTO",
        recorded_amount: "180.00", currency: "BRL", amount_basis: "RECEIVED_UNSPECIFIED_GROSS_OR_NET",
        source: "MYPROFIT_PROVENTOS", run_id: "synthetic-run", event_state: "MYPROFIT_RECORDED_PAST" },
    ],
    future_events: [{ id: "synthetic-future-1", payment_date: "2027-01-15", asset_id: "synthetic-asset",
      ticker: "SYNTH4", source: "MYPROFIT_PROVENTOS", run_id: "synthetic-run",
      event_state: "FUTURE_DATED_NOT_OFFICIAL_ANNOUNCEMENT" }],
  });
  if (path.startsWith("/api/v1/investments/asset/")) {
    const rawId = path.slice("/api/v1/investments/asset/".length);
    const identifier = decodeURIComponent(rawId);
    const includeMarket = parsedUrl.searchParams.get("include_market") === "true";
    const key = identifier.toUpperCase();

    if (key === "KNCR11") {
      return json(response, 200, {
        position: {
          ticker: "KNCR11", quantidade: 180, preco_medio: 100.85, valor_investido: 18153.0,
          preco_atual: 104.2, valor_atual: 18756.0, ganho: 603.0,
          position_date: "2026-12-02", valuation_source: "YFINANCE", price_date: "2026-12-10",
          fetched_at: "2026-12-10T14:20:00Z", fx_source_ticker: null,
          asset_class: "FII", asset_subclass: "Papel", peso: 16.4,
        },
        market_data: {
          available: includeMarket,
          provider: "Yahoo Finance",
          currency: "BRL",
          history: includeMarket
            ? [
                { date: "2026-09-10", close: 101.1, open: 100.8, high: 101.4, low: 100.6, volume: 182000 },
                { date: "2026-10-10", close: 102.4, open: 101.9, high: 102.8, low: 101.7, volume: 215000 },
                { date: "2026-11-10", close: 103.5, open: 103.1, high: 103.9, low: 102.9, volume: 194000 },
                { date: "2026-12-10", close: 104.2, open: 103.8, high: 104.5, low: 103.6, volume: 238400 },
              ]
            : [],
        },
        indicators: {
          available: true,
          indicators: {
            "Div. Yield": "11,85%",
            "P/VP": "1,02",
            "Último Rendimento": "R$ 1,05",
            "Liquidez Diária": "R$ 24,8M",
          },
        },
        dividends: {
          items: [
            { data: "2026-11-14", valor: 189.0, tipo: "RENDIMENTO" },
            { data: "2026-10-14", valor: 185.4, tipo: "RENDIMENTO" },
            { data: "2026-09-13", valor: 180.0, tipo: "RENDIMENTO" },
          ],
          kpis: { total: 2140.5, last_12m: 2140.5, yield_on_cost_12m_pct: 11.79 },
        },
        timeline: [
          { date: "2026-12-02", title: "Posição observada", description: "Snapshot importado do MyProfit.", type: "SNAPSHOT" },
          { date: "2026-11-14", title: "Rendimento creditado", description: "R$ 189,00 registrado na fonte.", type: "DIVIDEND" },
        ],
      });
    }

    if (key === "RDB PÓS 100% CDI" || key === "RDB POS 100% CDI") {
      return json(response, 200, {
        position: {
          ticker: "RDB Pós 100% CDI", quantidade: 1, preco_medio: 35000.0, valor_investido: 35000.0,
          preco_atual: null, valor_atual: 38920.4, ganho: 3920.4,
          position_date: "2026-12-02", valuation_source: "GOVERNANCE", price_date: null,
          fetched_at: null, fx_source_ticker: null,
          asset_class: "FIXED_INCOME", asset_subclass: "Pós-fixado", peso: 31.2,
        },
        market_data: { available: false, history: [] },
        indicators: { available: false, indicators: {} },
        dividends: { items: [], kpis: { total: 0, last_12m: 0, yield_on_cost_12m_pct: null } },
        timeline: [
          { date: "2026-12-02", title: "Posição registrada", description: "Saldo observado em Renda Fixa.", type: "SNAPSHOT" },
        ],
      });
    }

    if (key === "PETR4") {
      return json(response, 200, {
        position: {
          ticker: "PETR4", quantidade: 250, preco_medio: 34.2, valor_investido: 8550.0,
          preco_atual: 37.85, valor_atual: 9462.5, ganho: 912.5,
          position_date: "2026-12-02", valuation_source: "YFINANCE", price_date: "2026-09-15",
          price_freshness: "STALE",
          fetched_at: "2026-09-15T18:00:00Z", fx_source_ticker: null,
          asset_class: "STOCK", asset_subclass: "Ações BR", peso: 8.3,
        },
        market_data: { available: false, provider: "Yahoo Finance", currency: "BRL", history: [] },
        indicators: {
          available: true,
          indicators: { "P/L": "5,2", "P/VP": "1,18", "Div. Yield": "14,2%", ROE: "22,6%" },
        },
        dividends: {
          items: [{ data: "2026-11-21", valor: 310.0, tipo: "DIVIDENDO" }],
          kpis: { total: 1120.0, last_12m: 1120.0, yield_on_cost_12m_pct: 13.1 },
        },
        timeline: [],
      });
    }

    if (key === "NOQUOTE4") {
      return json(response, 200, {
        position: {
          ticker: "NOQUOTE4", quantidade: 40, preco_medio: 25.0, valor_investido: 1000.0,
          preco_atual: null, valor_atual: null, ganho: null,
          position_date: "2026-12-02", valuation_source: null, price_date: null,
          fetched_at: null, fx_source_ticker: null,
          asset_class: "STOCK", asset_subclass: "Ações BR", peso: 1.2,
        },
        market_data: { available: false, history: [] },
        indicators: { available: true, indicators: { "P/L": "7,4", ROE: "16,8%" } },
        dividends: { items: [], kpis: { total: 0, last_12m: 0, yield_on_cost_12m_pct: null } },
        timeline: [],
      });
    }

    return json(response, 404, { detail: "Ativo não encontrado" });
  }
  const SYNTHETIC_OWNED_ASSETS = [
    {
      identity: {
        asset_id: "11111111-1111-4111-8111-111111111111",
        kind: "PRODUCT_WITHOUT_CERTIFIED_TICKER",
        source_label: "RDB Pós 100% CDI",
        reported_symbol: null, market: null, issuer: null,
        public_identity_state: "UNVERIFIED",
        asset_class: "FIXED_INCOME", asset_class_source: "MYPROFIT_ATIVOS",
      },
      position: {
        quantity: "1", average_purchase_price: "35000.00", reported_current_value: "38920.40",
        value_status: "LEGACY_SEMANTICS_UNVERIFIED", reference_date: "2026-12-02",
        reference_date_status: "DECLARED_OR_IMPORTED_NOT_CERTIFIED",
        custody: null, custody_status: "NOT_CERTIFIED",
        native_currency: null, presentation_currency: null,
        source: "MYPROFIT_ATIVOS", run_id: "syn-run-ativos",
      },
    },
    {
      identity: {
        asset_id: "22222222-2222-4222-8222-222222222222",
        kind: "REPORTED_LISTED_INSTRUMENT",
        source_label: "KNCR11",
        reported_symbol: "KNCR11", market: null, issuer: null,
        public_identity_state: "UNVERIFIED",
        asset_class: "FII", asset_class_source: "MYPROFIT_ATIVOS",
      },
      position: {
        quantity: "180.00000000", average_purchase_price: "100.85", reported_current_value: "18756.00",
        value_status: "LEGACY_SEMANTICS_UNVERIFIED", reference_date: "2026-12-02",
        reference_date_status: "DECLARED_OR_IMPORTED_NOT_CERTIFIED",
        custody: null, custody_status: "NOT_CERTIFIED",
        native_currency: null, presentation_currency: "BRL",
        source: "MYPROFIT_ATIVOS", run_id: "syn-run-ativos",
      },
    },
    {
      identity: {
        asset_id: "33333333-3333-4333-8333-333333333333",
        kind: "REPORTED_LISTED_INSTRUMENT",
        source_label: "BTC",
        reported_symbol: "BTC", market: null, issuer: null,
        public_identity_state: "UNVERIFIED",
        asset_class: "CRYPTO", asset_class_source: "MYPROFIT_ATIVOS",
      },
      position: {
        quantity: "0.01542800", average_purchase_price: "480000.00", reported_current_value: "9500.00",
        value_status: "LEGACY_SEMANTICS_UNVERIFIED", reference_date: "2026-12-02",
        reference_date_status: "DECLARED_OR_IMPORTED_NOT_CERTIFIED",
        custody: null, custody_status: "NOT_CERTIFIED",
        native_currency: null, presentation_currency: "BRL",
        source: "MYPROFIT_ATIVOS", run_id: "syn-run-ativos",
      },
    },
  ];
  if (path === "/api/v1/investments/observed-composition") {
    return json(response, 200, {
      state: "AVAILABLE",
      authority: "SOURCE_OBSERVED",
      derived_authority: "INTERNAL_DERIVED",
      certified_10_5_b: false,
      account_id: "carteira-principal",
      run_id: "syn-run-ativos",
      source_sha256: SYNTHETIC_SOURCE_SHA256,
      reference_date: "2026-12-02",
      reference_kind: "IMPORTED_SNAPSHOT",
      export_scope: "Carteira Principal",
      currency: "BRL",
      denominator: "COVERED_SOURCE_ROWS_ONLY",
      coverage: { included: 3, source_rows: 3, excluded: 0 },
      observed_subtotal: "67176.40",
      top5_concentration_percent: "100.00",
      excluded: [],
      by_class: [
        { asset_class: "FIXED_INCOME", value: "38920.40", share_percent: "57.94" },
        { asset_class: "FII", value: "18756.00", share_percent: "27.92" },
        { asset_class: "CRYPTO", value: "9500.00", share_percent: "14.14" },
      ],
      top_positions: [
        { asset_id: "11111111-1111-4111-8111-111111111111", source_label: "RDB Pós 100% CDI", asset_class: "FIXED_INCOME", value: "38920.40", share_percent: "57.94" },
        { asset_id: "22222222-2222-4222-8222-222222222222", source_label: "KNCR11", asset_class: "FII", value: "18756.00", share_percent: "27.92" },
        { asset_id: "33333333-3333-4333-8333-333333333333", source_label: "BTC", asset_class: "CRYPTO", value: "9500.00", share_percent: "14.14" },
      ],
    });
  }
  if (path === "/api/v1/investments/owned-assets") {
    return json(response, 200, {
      state: "OBSERVED_NOT_CERTIFIED",
      coverage: "OWNED_SCOPE_ONLY; POSITION_VALUATION_UNCERTIFIED",
      portfolio_readiness: {
        state: "EVIDENCE_REQUIRED",
        reasons: ["CUSTODY_NOT_CERTIFIED", "POSITION_VALUE_SEMANTICS_NOT_CERTIFIED"],
      },
      items: SYNTHETIC_OWNED_ASSETS,
    });
  }
  if (path.startsWith("/api/v1/investments/owned-assets/")) {
    const requestedId = decodeURIComponent(path.slice("/api/v1/investments/owned-assets/".length));
    const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
    if (!uuidRe.test(requestedId)) {
      return json(response, 422, { detail: { code: "ASSET_ID_INVALID" } });
    }
    const found = SYNTHETIC_OWNED_ASSETS.find((item) => item.identity.asset_id === requestedId);
    if (!found) {
      return json(response, 404, { detail: { code: "OWNED_ASSET_NOT_FOUND" } });
    }
    return json(response, 200, {
      state: "OBSERVED_NOT_CERTIFIED",
      coverage: "OWNED_SCOPE_ONLY; POSITION_VALUATION_UNCERTIFIED",
      portfolio_readiness: {
        state: "EVIDENCE_REQUIRED",
        reasons: ["CUSTODY_NOT_CERTIFIED", "POSITION_VALUE_SEMANTICS_NOT_CERTIFIED"],
      },
      ...found,
    });
  }
  if (path === "/api/v1/investments/portfolio-readiness") return json(response, 200, {
    state: "EVIDENCE_REQUIRED",
    aggregate_observation: {
      value_brl: "248750.40", reference_month: "2026-11", source: "MYPROFIT_EVOLUCAO",
      run_id: "syn-run-1", scope: "syn-scope-1", temporal_granularity: "MONTH",
    },
    positions: {
      snapshot_count: 14, value_present_count: 14, declared_reference_date: "2026-12-08",
      coverage: "PARTIAL_EVIDENCE_NOT_CERTIFIED",
    },
    certified_position_total_brl: null,
    certified_composition_available: false,
    reasons: [
      "AGGREGATE_POSITION_PERIOD_MISMATCH",
      "SOURCE_EFFECTIVE_DATE_NOT_CERTIFIED",
      "CUSTODY_NOT_CERTIFIED",
      "POSITION_VALUE_SEMANTICS_NOT_CERTIFIED",
    ],
  });
  if (path === "/api/v1/investments/desired-allocation") return json(response, 200, {
    state: "PENDING_MIGRATION", revision: 0, classes: [], recognized_classes: ["STOCK", "FIXED_INCOME"],
  });
  if (path === "/api/v1/investments/desired-allocation/revisions") return json(response, 200, {
    state: "PENDING_MIGRATION", revisions: [],
  });
  if (path === "/api/v1/investments/allocation/manual-simulation/classes") return json(response, 200, {
    recognized_classes: ["FIXED_INCOME", "STOCK"],
  });
  if (path === "/api/v1/investments/allocation/manual-simulation" && request.method === "POST") {
    const body = await readBody(request);
    const amountMode = body.current_amounts?.length === 2;
    const declaredAmounts = Object.fromEntries((body.current_amounts ?? []).map(item => [item.asset_class, item.amount]));
    if (body.contribution_total !== "100.00" || body.desired.length !== 2 ||
        (amountMode ? body.portfolio_total !== null || body.current.length !== 0 ||
          declaredAmounts.FIXED_INCOME !== "400.00" || declaredAmounts.STOCK !== "600.00" ||
          body.excluded_classes[0] !== "STOCK"
          : body.portfolio_total !== "1000.00" || body.current.length !== 2))
      return json(response, 422, { detail: "invalid fixture" });
    return json(response, 200, { state: "AVAILABLE", scenario_only: true,
      portfolio_total: "1000.00", contribution_total: "100.00", hypothetical_total_after: "1100.00",
      declared_input_mode: amountMode ? "AMOUNTS" : "PERCENTAGES",
      classes: [{ asset_class: "STOCK", declared_current_percent: "60", declared_desired_percent: "50",
        declared_contribution_amount: "0", hypothetical_after_percent: "54.5455",
        hypothetical_deviation_pp: "4.5455" }],
    });
  }
  if (path === "/api/v1/investments/dashboard/allocation") {
    return json(response, 409, {
      detail: {
        code: "LEGACY_ALLOCATION_UNCERTIFIED",
        readiness: "/api/v1/investments/portfolio-readiness",
      },
    });
  }
  if (path === "/api/v1/investments/evolution/summary") {
    return json(response, 200, {
      current_wealth: 184250.0,
      current_wealth_decimal: "184250.00",
      reference_month: "2026-11",
      accumulated_return_pct: 18.42,
      total_dividends: null,
      total_invested: null,
      yield_on_cost_pct: null,
      ibov_acumulado: 12.15,
      cdi_acumulado: 13.75,
      alpha_vs_ibov: null,
      alpha_vs_cdi: null,
      observation_basis: "MYPROFIT_EVOLUTION_SOURCE_REPORTED",
    });
  }
  if (path === "/api/v1/investments/evolution/history") {
    return json(response, 200, [
      {
        month: "2026-09", patrimonio: "172100.00", patrimonio_value: 172100,
        compras: "2500.00", compras_value: 2500, vendas: "0.00", vendas_value: 0,
        proventos: "480.00", proventos_value: 480,
        rentabilidade_mensal_pct: 1.4, rentabilidade_acumulada_pct: 14.8,
        ibov_mensal_pct: 0.9, ibov_acumulado_pct: 10.1,
        cdi_mensal_pct: 1.05, cdi_acumulado_pct: 11.4,
      },
      {
        month: "2026-10", patrimonio: "178400.00", patrimonio_value: 178400,
        compras: "3000.00", compras_value: 3000, vendas: "0.00", vendas_value: 0,
        proventos: "520.00", proventos_value: 520,
        rentabilidade_mensal_pct: 1.8, rentabilidade_acumulada_pct: 16.9,
        ibov_mensal_pct: 1.1, ibov_acumulado_pct: 11.3,
        cdi_mensal_pct: 1.08, cdi_acumulado_pct: 12.6,
      },
      {
        month: "2026-11", patrimonio: "184250.00", patrimonio_value: 184250,
        compras: "2800.00", compras_value: 2800, vendas: "0.00", vendas_value: 0,
        proventos: "540.00", proventos_value: 540,
        rentabilidade_mensal_pct: 1.3, rentabilidade_acumulada_pct: 18.42,
        ibov_mensal_pct: 0.8, ibov_acumulado_pct: 12.15,
        cdi_mensal_pct: 1.02, cdi_acumulado_pct: 13.75,
      },
    ]);
  }
  if (path === "/api/v1/intelligence/insights") return json(response, 200, {
    contract: "DETERMINISTIC_INSIGHTS.v1", month: "2026-11", generated_at: "2026-12-08T00:00:00Z",
    state: "PARTIAL", historical_mode: "RECOMPUTED_CURRENT_EVIDENCE",
    limitations: ["COMPLETENESS"],
    facts: [
      { code: "CASHFLOW_EXPENSE", label: "Despesas elegíveis observadas", value: "R$ 3.420,00",
        source: "GOVERNED_CASHFLOW", reference: "2026-11", coverage: "PARTIAL", href: "/transactions" },
      { code: "BUDGET_USED", label: "Orçamento utilizado", value: "74,2%",
        source: "MONTHLY_BUDGET", reference: "2026-11", coverage: "AVAILABLE", href: "/budget" },
      { code: "GOALS_ACTIVE", label: "Metas ativas", value: "3 metas",
        source: "OWNED_GOALS", reference: "2026-11", coverage: "COMPLETE", href: "/wealth-intelligence/goals" },
      { code: "OBSERVED_PORTFOLIO_SUBTOTAL", label: "Subtotal informado da carteira (MyProfit)", value: "67176.40 BRL",
        source: "OBSERVED_COMPOSITION", reference: "2026-12-02", coverage: "SOURCE_OBSERVED; 3/3 posições", href: "/wealth/allocation" },
    ],
    insights: [
      { id: "BUDGET_EXCEEDED:2026-11", code: "BUDGET_EXCEEDED", severity: "OCCURRENCE",
        title: "Limite orçamentário excedido em Alimentação", detail: "Diferença observada de R$ 120,00 acima do teto mensal declarado.", source: "MONTHLY_BUDGET",
        reference: "2026-11", href: "/budget" },
      { id: "GOALS_TRACKING:2026-11", code: "GOALS_TRACKING", severity: "INFORMATION",
        title: "Reserva de emergência em andamento", detail: "Meta ativa com acompanhamento mensal configurado.", source: "OWNED_GOALS",
        reference: "2026-11", href: "/wealth-intelligence/goals" },
    ],
    next_steps: [
      {
        id: "STEP:REVIEW_PENDING_IMPORTS",
        code: "REVIEW_PENDING_IMPORTS",
        title: "Concluir revisão de importações pendentes",
        detail: "1 importação MyProfit aguarda análise de efeitos e decisão.",
        href: "/governance/imports",
        cta_label: "Revisar importações",
      },
    ],
  });
  if (path === "/api/v1/intelligence/briefings/runs" && request.method === "GET") {
    return json(response, 200, {
      items: [
        {
          run_id: "syn-br-1",
          kind: "MONTHLY",
          month: "2026-11",
          reference_date: "2026-12-14",
          period_key: "2026-11",
          state: "SUCCEEDED",
          attempt: 1,
          started_at: "2026-12-14T18:00:00Z",
          finished_at: "2026-12-14T18:00:01Z",
          failure_code: null,
          coverage: "PARTIAL",
          methodology: "DETERMINISTIC_TEMPLATE.v1",
          sources: ["MONTHLY_BUDGET", "OWNED_GOALS"],
          limitations: ["MONTHLY_COMPLETENESS_UNAVAILABLE"],
          persisted: true,
          historical_mode: "PERSISTED_SNAPSHOT",
        },
      ],
      total: 1,
      limit: 10,
      offset: 0,
    });
  }
  if (path === "/api/v1/intelligence/briefings/runs" && request.method === "POST") {
    const body = await readBody(request);
    const kind = body.kind ?? "MONTHLY";
    const month = body.month ?? "2026-11";
    const attempt = body.force_refresh ? 2 : 1;
    return json(response, 200, {
      run_id: `syn-br-${attempt}`,
      kind,
      month,
      reference_date: "2026-12-14",
      period_key: month,
      state: "SUCCEEDED",
      attempt,
      started_at: "2026-12-14T21:15:00Z",
      finished_at: "2026-12-14T21:15:01Z",
      failure_code: null,
      coverage: "PARTIAL",
      methodology: "DETERMINISTIC_TEMPLATE.v1",
      sources: ["MONTHLY_BUDGET", "OWNED_GOALS", "OBSERVED_COMPOSITION"],
      limitations: ["MONTHLY_COMPLETENESS_UNAVAILABLE"],
      persisted: true,
      historical_mode: "PERSISTED_SNAPSHOT",
      idempotent_replay: !body.force_refresh,
      briefing: {
        kind,
        reference_date: "2026-12-14",
        month,
        state: "PARTIAL",
        content: `Snapshot persistido (${kind} · ${month}): orçamento com 1 categoria acima do teto, 3 metas ativas e subtotal informado da carteira em R$ 67.176,40.`,
        sources: ["MONTHLY_BUDGET", "OWNED_GOALS", "OBSERVED_COMPOSITION"],
        limitations: ["MONTHLY_COMPLETENESS_UNAVAILABLE"],
        llm_used: false,
      },
    });
  }
  const briefingRecoverMatch = path.match(/^\/api\/v1\/intelligence\/briefings\/runs\/([^/]+)\/recover$/);
  if (briefingRecoverMatch && request.method === "POST") {
    const runId = decodeURIComponent(briefingRecoverMatch[1]);
    return readBody(request).then((body) => {
      if (!body.acknowledge_abandonment) {
        return json(response, 422, { detail: { code: "BRIEFING_RECOVERY_ACK_REQUIRED" } });
      }
      const reason = String(body.reason ?? "").trim();
      if (reason.length < 5) {
        return json(response, 422, { detail: { code: "BRIEFING_RECOVERY_REASON_INVALID" } });
      }
      const recoveredAt = "2026-12-16T14:30:00Z";
      return json(response, 200, {
        run_id: runId,
        kind: "MONTHLY",
        month: "2026-11",
        reference_date: "2026-12-16",
        period_key: "2026-11",
        state: "FAILED",
        attempt: 2,
        started_at: "2026-12-16T14:00:00Z",
        finished_at: recoveredAt,
        failure_code: "INTERRUPTED_PROCESS_RECOVERED",
        coverage: null,
        methodology: null,
        sources: [],
        limitations: [],
        recovery: {
          actor_id: "synthetic-owner",
          recovered_at: recoveredAt,
          previous_state: "RUNNING",
          new_state: "FAILED",
          transition: "RUNNING->FAILED",
          reason,
          abandonment_proof: "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE",
        },
        persisted: true,
        historical_mode: "PERSISTED_SNAPSHOT",
        briefing: null,
        recovered: true,
        recovery_reason: reason,
        abandonment_proof: "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE",
      });
    });
  }
  if (path.startsWith("/api/v1/intelligence/briefings/runs/") && request.method === "GET") {
    const runId = path.slice("/api/v1/intelligence/briefings/runs/".length);
    return json(response, 200, {
      run_id: runId,
      kind: "MONTHLY",
      month: "2026-11",
      reference_date: "2026-12-14",
      period_key: "2026-11",
      state: "SUCCEEDED",
      attempt: 1,
      started_at: "2026-12-14T18:00:00Z",
      finished_at: "2026-12-14T18:00:01Z",
      failure_code: null,
      coverage: "PARTIAL",
      methodology: "DETERMINISTIC_TEMPLATE.v1",
      sources: ["MONTHLY_BUDGET", "OWNED_GOALS"],
      limitations: [],
      persisted: true,
      historical_mode: "PERSISTED_SNAPSHOT",
      briefing: {
        kind: "MONTHLY",
        reference_date: "2026-12-14",
        month: "2026-11",
        state: "PARTIAL",
        content: `Snapshot histórico recuperado (${runId}): 1 categoria acima do teto e 3 metas ativas.`,
        sources: ["MONTHLY_BUDGET", "OWNED_GOALS"],
        limitations: [],
        llm_used: false,
      },
    });
  }
  if (path.startsWith("/api/v1/intelligence/briefings/")) {
    const kind = path.slice("/api/v1/intelligence/briefings/".length);
    return json(response, 200, {
      kind, reference_date: "2026-12-08", month: "2026-11", state: "PARTIAL",
      content: `Briefing sintético (${kind}): orçamento com 1 categoria acima do teto e 3 metas ativas registradas.`,
      sources: ["BUDGET", "GOALS"], limitations: ["COMPLETENESS"], llm_used: false,
    });
  }
  if (path === "/api/v1/intelligence/ask") {
    const intent = parsedUrl.searchParams.get("intent") ?? "BUDGET";
    return json(response, 200, {
      intent, state: "AVAILABLE",
      answer: `Resposta determinística sintética para ${intent}: 1 categoria acima do teto no mês de referência.`,
      model_id: "DETERMINISTIC_NO_LLM.v1", sources: ["BUDGET"], limitations: [], llm_used: false,
    });
  }
  if (path === "/api/v1/wealth-home") {
    const refMonth = parsedUrl.searchParams.get("reference_month") ?? "2026-11";
    return json(response, 200, {
      contract_version: "wealth-home-v2", status: "AVAILABLE", reference_month: refMonth,
      scope: "AUTHENTICATED_SINGLE_USER", generated_at: "2026-12-08T10:00:00Z",
      health: {
        status: "AVAILABLE", reference_month: refMonth, currency: "BRL", net_cashflow: "4180.00", reason: null,
        source: { authority: "FINANCIAL_HEALTH", reader: "PlanningHealthReadAdapter", version: "10.2",
          scope: "CONSOLIDATED_LOCAL_TENANT", read_at: "2026-12-08T10:00:00Z", updated_at: null,
          freshness: "CLOSED_PERIOD", completeness: "UNKNOWN" },
      },
      goals: {
        status: "AVAILABLE", total_count: 3,
        by_status: [{ status: "ACTIVE", count: 2 }, { status: "ACHIEVED", count: 1 }, { status: "PAUSED", count: 0 }, { status: "CANCELLED", count: 0 }],
        reason: null,
        source: { authority: "GOALS", reader: "PlanningGoalReadQuery", version: "10.3.1",
          scope: "AUTHENTICATED_USER_OWNED_GOALS", read_at: "2026-12-08T10:00:00Z", updated_at: "2026-12-05T10:00:00Z",
          freshness: "CURRENT", completeness: "COMPLETE" },
      },
      investments: {
        status: "AVAILABLE", requested_reference_month: refMonth, snapshot_reference_month: "2026-11",
        currency: "BRL", investment_wealth: "184250.00", source_type: "MYPROFIT_EVOLUCAO",
        portfolio_scope: "syn-portfolio-1", run_id: "syn-run-1", reason: null,
        source: { authority: "INVESTMENT_PORTFOLIO", reader: "PlanningPortfolioSourceResolver", version: "10.3.10B1",
          scope: "AUTHENTICATED_CANONICAL_MYPROFIT_PORTFOLIO", read_at: "2026-12-08T10:00:00Z", updated_at: "2026-11-30T10:00:00Z",
          freshness: "CLOSED_PERIOD", completeness: "UNKNOWN" },
      },
    });
  }
  if (path === "/api/v1/financial-health/cashflow") {
    const refMonth = parsedUrl.searchParams.get("reference_month") ?? "2026-11";
    return json(response, 200, {
      reference_month: refMonth, total_income: "12500.00", total_expense: "8320.00",
      net_cashflow: "4180.00", savings_amount: "4180.00", savings_rate: "0.3344",
      average_monthly_income: "12100.00", average_monthly_expense: "8150.00",
      average_monthly_net_cashflow: "3950.00", has_contributions: true,
    });
  }
  if (path === "/api/v1/financial-health/history") {
    return json(response, 200, [
      { reference_month: "2026-09", total_income: "11800.00", total_expense: "7900.00", net_cashflow: "3900.00", savings_amount: "3900.00", savings_rate: "0.3305" },
      { reference_month: "2026-10", total_income: "12100.00", total_expense: "8200.00", net_cashflow: "3900.00", savings_amount: "3900.00", savings_rate: "0.3223" },
      { reference_month: "2026-11", total_income: "12500.00", total_expense: "8320.00", net_cashflow: "4180.00", savings_amount: "4180.00", savings_rate: "0.3344" },
    ]);
  }
  if (path === "/api/v1/financial-health/categories") {
    const refMonth = parsedUrl.searchParams.get("reference_month") ?? "2026-11";
    const topCategory = { category: "Moradia", expense_total: "3200.00", share_of_expenses: "0.3846", rank: 1 };
    return json(response, 200, {
      reference_month: refMonth, total_expense: "8320.00",
      categories: [
        topCategory,
        { category: "Alimentação", expense_total: "1820.00", share_of_expenses: "0.2188", rank: 2 },
        { category: "Transporte", expense_total: "980.00", share_of_expenses: "0.1178", rank: 3 },
      ],
      top_category: topCategory,
    });
  }
  if (path === "/api/v1/financial-health/anomalies") {
    const refMonth = parsedUrl.searchParams.get("reference_month") ?? "2026-11";
    return json(response, 200, {
      target_reference_month: refMonth, global_status: "OK", evaluations: [], anomalies: [],
    });
  }
  if (path === "/api/v1/financial-health/trends") {
    const refMonth = parsedUrl.searchParams.get("reference_month") ?? "2026-11";
    return json(response, 200, {
      requested_reference_month: refMonth, trend_target_month: refMonth, comparison_month: "2026-10",
      status: "OK",
      global: {
        status: "OK",
        metrics: [
          { metric: "total_income", current_value: "12500.00", previous_value: "12100.00", direction: "INCREASED", absolute_delta: "400.00", percentage_delta: "0.0331" },
          { metric: "total_expense", current_value: "8320.00", previous_value: "8200.00", direction: "INCREASED", absolute_delta: "120.00", percentage_delta: "0.0146" },
          { metric: "net_cashflow", current_value: "4180.00", previous_value: "3900.00", direction: "INCREASED", absolute_delta: "280.00", percentage_delta: "0.0718" },
          { metric: "savings_rate", current_value: "0.3344", previous_value: "0.3223", direction: "INCREASED", absolute_delta: "0.0121", percentage_delta: null },
        ],
      },
      categories: { status: "OK", items: [] },
    });
  }
  if (path === "/api/v1/financial-health/sustainable-capacity") {
    return json(response, 200, {
      status: "UNAVAILABLE", reason: "COMPLETENESS_NOT_CERTIFIED", method: "P25_NEAREST_RANK",
      margin: parsedUrl.searchParams.get("margin") ?? "0.20", eligible_months: 0, coverage_window: 12,
      period_start: "2026-09", period_end: "2026-11",
      months: [
        { month: "2026-10", net_cashflow: "3900.00", complete: false, provisional: false },
        { month: "2026-11", net_cashflow: "4180.00", complete: false, provisional: false },
      ],
      mean: null, median: null, p25: null, minimum: null, maximum: null, amplitude: null,
      deficit_months: null, capacity_estimated: null, reserve_destination: null,
      capacity_residual: null, reserve_shortfall: null, provenance: "CERTIFIED_CLOSED_MONTHLY_CASHFLOW_REQUIRED",
    });
  }
  if (path === "/api/v1/patrimonial/register") {
    return json(response, 200, {
      available: true,
      subjects: [
        { id: "sub-cash-1", label: "Conta Corrente Principal", kind: "CASH", starts_on: "2026-01-01", account_provider: "pierre" },
      ],
      certified_accounts: [
        { provider: "pierre", external_id: "acc-1", name: "Conta Principal", type: "BANK" },
      ],
      observations: [
        {
          subject_id: "sub-cash-1", label: "Conta Corrente Principal", kind: "CASH",
          reference_date: "2026-12-08", revision: 1, current: true, amount: "18450.00", currency: "BRL",
          reconciliation: "OUTSIDE", source: "MANUAL", evidence_reference: "extrato-dez",
          recorded_at: "2026-12-08T12:00:00Z", amount_brl: "18450.00", fx_date: null, fx_rate: null,
          fx_status: "NATIVE_BRL", fx_reason: null, fx_version: null,
        },
      ],
      declarations: [],
      composition: {
        reference_month: "2026-12", state: "PARTIAL",
        observed_portfolio_brl: "184250.00", observed_portfolio_reference_month: "2026-11",
        observed_portfolio_source: "MYPROFIT_EVOLUCAO",
        consolidated_net_worth_brl: null,
        total_assets_brl: null, total_liabilities_brl: null, cash_brl: "18450.00",
        limitations: ["ASSETS_COVERAGE_UNDECLARED", "LIABILITIES_COVERAGE_UNDECLARED"],
      },
    });
  }
  if (path === "/api/v1/planning/goals/overview" && request.method === "GET") {
    return json(response, 200, {
      summary: {
        total_goals: 3, not_started: 0, in_progress: 2, achieved: 1,
        exceeded: 0, negative_current: 0, unavailable: 0,
      },
      goals: [
        {
          goal_id: "goal-syn-1", name: "Reserva de emergência", goal_type: "EMERGENCY_RESERVE",
          status: "ACTIVE", target_amount: "50000.00", current_amount: "32500.00",
          planned_monthly_contribution: "1500.00", target_date: "2027-06-30",
          gap_amount: "17500.00", completion_percent: "65.00",
          progress_state: "IN_PROGRESS", data_flags: [],
        },
        {
          goal_id: "goal-syn-2", name: "Independência financeira", goal_type: "RETIREMENT",
          status: "ACTIVE", target_amount: "1500000.00", current_amount: "184250.00",
          planned_monthly_contribution: "2500.00", target_date: "2038-12-31",
          gap_amount: "1315750.00", completion_percent: "12.28",
          progress_state: "IN_PROGRESS", data_flags: [],
        },
        {
          goal_id: "goal-syn-3", name: "Viagem internacional", goal_type: "TRAVEL",
          status: "ACHIEVED", target_amount: "18000.00", current_amount: "18000.00",
          planned_monthly_contribution: null, target_date: "2026-09-01",
          gap_amount: "0.00", completion_percent: "100.00",
          progress_state: "ACHIEVED", data_flags: ["MONTHLY_CONTRIBUTION_MISSING"],
        },
      ],
    });
  }
  if (path === "/api/v1/planning/goals/batch-contribution-preview" && request.method === "POST") {
    const body = await readBody(request);
    const ids = Array.isArray(body.goal_ids) ? body.goal_ids : [];
    const map = {
      "goal-syn-1": { name: "Reserva de emergência", target_amount: "50000.00", current_amount: "32500.00", required_monthly_contribution: "198.45" },
      "goal-syn-2": { name: "Independência financeira", target_amount: "1500000.00", current_amount: "184250.00", required_monthly_contribution: "14820.10" },
    };
    return json(response, 200, {
      results: ids.map((goalId) => {
        const found = map[goalId];
        return found
          ? {
              goal_id: goalId,
              name: found.name,
              target_amount: found.target_amount,
              current_amount: found.current_amount,
              target_value_basis: body.target_value_basis ?? "NOMINAL",
              availability: "CALCULATED",
              impediment_code: null,
              calculation_status: "SOLVED",
              required_monthly_contribution: found.required_monthly_contribution,
            }
          : {
              goal_id: goalId,
              name: "Meta",
              target_amount: null,
              current_amount: null,
              target_value_basis: body.target_value_basis ?? "NOMINAL",
              availability: "UNAVAILABLE",
              impediment_code: "GOAL_NOT_ACTIVE",
              calculation_status: null,
              required_monthly_contribution: null,
            };
      }),
    });
  }
  if (path === "/api/v1/goals" && request.method === "GET") {
    return json(response, 200, [
      {
        id: "goal-syn-1", user_id: "synthetic-owner", name: "Reserva de emergência",
        description: "Seis meses de despesas essenciais em liquidez diária.",
        goal_type: "EMERGENCY_RESERVE", target_amount: 50000, current_amount: 32500,
        progress_pct: 65.0, monthly_contribution: 1500, target_date: "2027-06-30",
        status: "ACTIVE", priority: 1, created_at: "2026-01-10T10:00:00Z", updated_at: "2026-12-01T10:00:00Z",
      },
      {
        id: "goal-syn-2", user_id: "synthetic-owner", name: "Independência financeira",
        description: "Patrimônio alvo para renda passiva sustentável.",
        goal_type: "RETIREMENT", target_amount: 1500000, current_amount: 184250,
        progress_pct: 12.3, monthly_contribution: 2500, target_date: "2038-12-31",
        status: "ACTIVE", priority: 2, created_at: "2026-02-15T10:00:00Z", updated_at: "2026-12-01T10:00:00Z",
      },
      {
        id: "goal-syn-3", user_id: "synthetic-owner", name: "Viagem internacional",
        description: "Concluída em 2026.",
        goal_type: "TRAVEL", target_amount: 18000, current_amount: 18000,
        progress_pct: 100.0, monthly_contribution: null, target_date: "2026-09-01",
        status: "ACHIEVED", priority: 3, created_at: "2025-06-01T10:00:00Z", updated_at: "2026-09-01T10:00:00Z",
      },
    ]);
  }
  if (path === "/api/v1/fire/analysis" && request.method === "POST") {
    const body = await readBody(request);
    const wealthAmount =
      typeof body.initial_wealth === "object" && body.initial_wealth?.amount
        ? body.initial_wealth.amount
        : "184250.00";
    const wealthSource =
      typeof body.initial_wealth === "object" && body.initial_wealth?.source
        ? body.initial_wealth.source
        : "INVESTMENT_PORTFOLIO_SNAPSHOT";
    return json(response, 200, {
      analysis_type: body.analysis_type ?? "SUMMARY",
      as_of_date: body.as_of_date ?? "2026-12-08",
      basis: "REAL",
      summary: {
        monthly_retirement_spending: body.monthly_retirement_spending ?? "6000.00",
        annual_required_spending: "72000.00",
        assumed_annual_withdrawal_rate: body.assumed_annual_withdrawal_rate ?? "0.04",
        fire_target: "1800000.00",
        eligible_investment_wealth: wealthAmount,
        gap_to_fire: "1615750.00",
        progress_ratio: "0.10236111",
        supported_annual_withdrawal: "7370.00",
        supported_monthly_withdrawal: "614.17",
        summary_status: "BELOW_FIRE_TARGET",
      },
      projection: body.analysis_type === "PROJECTED_DATE"
        ? {
            status: "ACHIEVED",
            target_amount: "1800000.00",
            achievement_period: 120,
            achievement_date: "2036-12-08",
            months_required: 120,
            achieved_wealth: "1815400.00",
            target_value_basis: "REAL",
            initial_wealth_fact: {
              source: wealthSource,
              amount: wealthAmount,
              scope: wealthSource === "USER_PROVIDED_SCENARIO" ? "USER_SCENARIO" : "INVESTMENT_PORTFOLIO",
              as_of: { reference_month: "2026-11", observed_at: null },
              provenance: {
                source_type: "MYPROFIT_EVOLUCAO", goal_id: null, account_id: null,
                reference_month: "2026-11", run_id: "syn-run-1", created_at: null, updated_at: "2026-11-30T10:00:00Z",
              },
            },
            assumptions: {
              as_of_date: body.as_of_date ?? "2026-12-08",
              scenario_monthly_contribution: body.scenario_monthly_contribution ?? "6000.00",
              expected_return_rate: body.expected_return_rate ?? "0.05",
              return_type: body.return_type ?? "REAL",
              output_mode: "REAL",
              inflation_rate: body.inflation_rate ?? null,
              horizon_months: body.horizon_months ?? 120,
              target_date: null,
              rate_basis: "EFFECTIVE_ANNUAL",
              contribution_timing: "END_OF_MONTH",
            },
            projection_result: {
              initial_wealth_fact: {
                source: wealthSource,
                amount: wealthAmount,
                scope: wealthSource === "USER_PROVIDED_SCENARIO" ? "USER_SCENARIO" : "INVESTMENT_PORTFOLIO",
                as_of: { reference_month: "2026-11", observed_at: null },
                provenance: {
                  source_type: "MYPROFIT_EVOLUCAO", goal_id: null, account_id: null,
                  reference_month: "2026-11", run_id: "syn-run-1", created_at: null, updated_at: "2026-11-30T10:00:00Z",
                },
              },
              assumptions: {
                as_of_date: body.as_of_date ?? "2026-12-08",
                scenario_monthly_contribution: body.scenario_monthly_contribution ?? "6000.00",
                expected_return_rate: body.expected_return_rate ?? "0.05",
                return_type: body.return_type ?? "REAL",
                output_mode: "REAL",
                inflation_rate: body.inflation_rate ?? null,
                horizon_months: body.horizon_months ?? 120,
                target_date: null,
                rate_basis: "EFFECTIVE_ANNUAL",
                contribution_timing: "END_OF_MONTH",
              },
              effective_projection_annual_rate: body.expected_return_rate ?? "0.05",
              monthly_equivalent_rate: "0.004074",
              initial_wealth: wealthAmount,
              final_wealth: "1815400.00",
              total_contributions: "720000.00",
              total_projected_growth: "911150.00",
              as_of_date: body.as_of_date ?? "2026-12-08",
              horizon_months: body.horizon_months ?? 120,
              periods: Array.from({ length: 24 }, (_, idx) => {
                const p = (idx + 1) * 5;
                const yr = 2027 + Math.floor(p / 12);
                const mo = String((p % 12) + 1).padStart(2, "0");
                const endVal = 184250 + p * 13593;
                const contrib = p * 6000;
                return {
                  period: p,
                  period_end: `${yr}-${mo}-08`,
                  opening_wealth: `${endVal - 13593}.00`,
                  contribution: "6000.00",
                  projected_return: "7593.00",
                  ending_wealth: `${endVal}.00`,
                  cumulative_contributions: `${contrib}.00`,
                  cumulative_projected_growth: `${endVal - 184250 - contrib}.00`,
                };
              }),
            },
          }
        : null,
      required_contribution: body.analysis_type === "REQUIRED_CONTRIBUTION"
        ? {
            status: "SOLVED",
            required_monthly_contribution: "4850.00",
            target_amount: "1800000.00",
            target_value_basis: "REAL",
            target_achievement_result: {
              status: "ACHIEVED",
              target_amount: "1800000.00",
              achievement_period: 120,
              achievement_date: "2036-12-08",
              months_required: 120,
              achieved_wealth: "1800000.00",
              projection_result: null,
            },
          }
        : null,
      assumptions: {
        monthly_retirement_spending: body.monthly_retirement_spending ?? "6000.00",
        assumed_annual_withdrawal_rate: body.assumed_annual_withdrawal_rate ?? "0.04",
        expected_return_rate: body.expected_return_rate ?? null,
        return_type: body.return_type ?? null,
        inflation_rate: body.inflation_rate ?? null,
        scenario_monthly_contribution: body.scenario_monthly_contribution ?? null,
        horizon_months: body.horizon_months ?? null,
        desired_fire_date: body.desired_fire_date ?? null,
      },
      provenance: {
        initial_wealth_fact: {
          source: wealthSource,
          amount: wealthAmount,
          scope: wealthSource === "USER_PROVIDED_SCENARIO" ? "USER_SCENARIO" : "INVESTMENT_PORTFOLIO",
          as_of: { reference_month: "2026-11", observed_at: null },
          provenance: {
            source_type: "MYPROFIT_EVOLUCAO", goal_id: null, account_id: null,
            reference_month: "2026-11", run_id: "syn-run-1", created_at: null, updated_at: "2026-11-30T10:00:00Z",
          },
        },
      },
    });
  }
  if (path === "/api/v1/auth/password-change/availability") {
    return json(response, 200, { available: true });
  }
  if (path === "/api/v1/operations/ai/probe-local" && request.method === "POST") {
    return json(response, 200, {
      probe_state: "SERVICE_FOUND_MODELS_IDENTIFIED",
      service_available: true,
      model_installed: true,
      configured_policy_state: "EXECUTION_SUSPENDED",
      execution_policy_state: "EXECUTION_SUSPENDED",
      execution_policy: "LIVE_GATED",
      inference_authorization: {
        authorized: false,
        state: "BLOCKED_BY_GATES",
        local_flag_enabled: false,
        r4_gate_open: false,
        durable_audit_ready: false,
        unmet_requirements: [
          "LOCAL_EXECUTION_FLAG_DISABLED",
          "R4_GATE_CLOSED",
          "DURABLE_AUDIT_NOT_PROVISIONED",
        ],
      },
      service_version: "0.40.6",
      models: [
        {
          model_id: "qwen3.5:4b-q4_K_M",
          digest_prefix: "sha256:aaaaaaaaaaaa",
          family: "qwen3",
          parameter_size: "4B",
          quantization_level: "Q4_K_M",
        },
      ],
      model_count: 1,
      priority_model: {
        id: "qwen3.5:4b",
        label: "Qwen 3.5 4B",
        detected: true,
        matched_model_id: "qwen3.5:4b-q4_K_M",
      },
      redirect_blocked: false,
      inference_executed: false,
      reason: null,
      probed_at: "2026-12-14T21:20:00Z",
    });
  }
  const resolveSyntheticModel = (preferred) => {
    const requested = preferred ?? "qwen3.5:4b-q4_K_M";
    const admitted = new Set(["qwen3.5:4b-q4_K_M", "qwen3.5:9b-q4_K_M"]);
    if (!admitted.has(requested)) {
      return { error: true };
    }
    const overridden = requested !== "qwen3.5:4b-q4_K_M";
    return {
      error: false,
      selected_model_id: requested,
      effective_model_id: "qwen3.5:4b-q4_K_M",
      preference_overridden_by_server: overridden,
    };
  };
  if (path === "/api/v1/planning/projection" && request.method === "POST") {
    return readBody(request).then((body) => {
      const initial = body.initial_wealth?.amount ?? "50000.00";
      const contrib = body.assumptions?.scenario_monthly_contribution ?? "1500.00";
      const horizon = Number(body.assumptions?.horizon_months ?? 24);
      const asOf = body.assumptions?.as_of_date ?? "2026-12-18";
      return json(response, 200, {
        initial_wealth_fact: {
          source: "USER_PROVIDED_SCENARIO",
          scope: "USER_DECLARED_SCENARIO",
          amount: initial,
          as_of: {
            reference_month: null,
            observed_at: "2026-12-18T12:00:00Z",
          },
          provenance: {
            source_type: null,
            goal_id: null,
            account_id: null,
            reference_month: null,
            run_id: null,
            created_at: null,
            updated_at: null,
          },
        },
        assumptions: {
          as_of_date: asOf,
          scenario_monthly_contribution: contrib,
          expected_return_rate: body.assumptions?.expected_return_rate ?? "0.10",
          return_type: "NOMINAL",
          output_mode: "NOMINAL",
          inflation_rate: null,
          horizon_months: horizon,
          target_date: null,
          rate_basis: "EFFECTIVE_ANNUAL",
          contribution_timing: "END_OF_MONTH",
        },
        effective_projection_annual_rate: "0.10",
        monthly_equivalent_rate: "0.007974",
        periods: [
          {
            period: 1,
            period_end: "2027-01-31",
            opening_wealth: initial,
            contribution: contrib,
            projected_return: "398.71",
            ending_wealth: "51898.71",
            cumulative_contributions: contrib,
            cumulative_projected_growth: "398.71",
          },
          {
            period: horizon,
            period_end: "2028-12-31",
            opening_wealth: "89250.00",
            contribution: contrib,
            projected_return: "700.25",
            ending_wealth: "91450.25",
            cumulative_contributions: "36000.00",
            cumulative_projected_growth: "5450.25",
          },
        ],
        initial_wealth: initial,
        final_wealth: "91450.25",
        total_contributions: "36000.00",
        total_projected_growth: "5450.25",
        as_of_date: asOf,
        horizon_months: horizon,
      });
    });
  }
  if (path === "/api/v1/ai/explain-projection" && request.method === "POST") {
    return readBody(request).then((body) => {
      const modelPolicy = resolveSyntheticModel(body.preferred_model_id);
      if (modelPolicy.error) {
        return json(response, 422, { detail: { code: "UNSUPPORTED_LOCAL_MODEL_ID" } });
      }
      const initial = body.initial_wealth?.amount ?? "50000.00";
      const horizon = Number(body.assumptions?.horizon_months ?? 24);
      return json(response, 200, {
        state: "BLOCKED",
        code: "AI_LOCAL_EXECUTION_GATED",
        llm_used: false,
        selected_model_id: modelPolicy.selected_model_id,
        effective_model_id: modelPolicy.effective_model_id,
        preference_overridden_by_server: modelPolicy.preference_overridden_by_server,
        gate: {
          runtime_authorized: false,
          durable_audit_ready: false,
          r4_gate_open: false,
          inference_allowed: false,
        },
        reason:
          "A explicação generativa local permanece bloqueada enquanto os requisitos de R4, autorização de runtime e auditoria durável não estiverem ativos. Os fatos, premissas e limitações abaixo provêm exclusivamente do motor determinístico.",
        explanation: {
          summary: `No cenário hipotético, o patrimônio inicial de ${initial} BRL corresponde à projeção final de 91450.25 BRL no horizonte de ${horizon} meses.`,
          financial_meaning:
            "O resultado condicional inclui aportes de 36000.00 BRL e crescimento projetado de 5450.25 BRL.",
          important_assumptions: [
            `Aporte mensal assumido: ${body.assumptions?.scenario_monthly_contribution ?? "1500.00"} BRL.`,
            `Retorno esperado assumido como fração anual: ${body.assumptions?.expected_return_rate ?? "0.10"}.`,
          ],
          limitations: [
            "Projeção condicionada às premissas; não garante resultado futuro.",
            "Não inclui recomendação de compra ou venda nem conversão monetária.",
          ],
        },
        calculated_result: {
          initial_wealth: initial,
          final_wealth: "91450.25",
          total_contributions: "36000.00",
          total_projected_growth: "5450.25",
          horizon_months: horizon,
        },
        sources: [
          {
            reference_id: `planning:projection:${body.scenario_id ?? "declared-projection"}`,
            source_type: "ForwardProjectionEngine",
            owner: "synthetic-owner",
            version: "1.0",
          },
        ],
      });
    });
  }
  if (path === "/api/v1/ai/advisor/analyze" && request.method === "POST") {
    return readBody(request).then((body) => {
      const modelPolicy = resolveSyntheticModel(body.preferred_model_id);
      if (modelPolicy.error) {
        return json(response, 422, { detail: { code: "UNSUPPORTED_LOCAL_MODEL_ID" } });
      }
      return json(response, 200, {
        contract: "STRUCTURED_ADVISOR.v1",
        month: body.month ?? "2026-11",
        as_of_date: "2026-12-14",
        generated_at: "2026-12-14T21:30:00Z",
        state: "AVAILABLE",
        selected_model_id: modelPolicy.selected_model_id,
        effective_model_id: modelPolicy.effective_model_id,
        preference_overridden_by_server: modelPolicy.preference_overridden_by_server,
        authorized_domains:
          body.domain === "BANKING"
            ? ["BANKING"]
            : body.domain === "WEALTH"
              ? ["WEALTH"]
              : ["BANKING", "WEALTH"],
        summary: "Foram identificados 2 fato(s) elegível(is) e 1 ponto(s) de atenção na competência 2026-11.",
        available_facts: [
          {
            code: "BUDGET_PLANNED",
            label: "Orçamento planejado",
            value: "R$ 4.000,00",
            source: "MONTHLY_BUDGET",
            reference: "2026-11",
            coverage: "COMPLETE",
            href: "/budget",
          },
          {
            code: "PORTFOLIO_OBSERVED",
            label: "Carteira observada (MyProfit)",
            value: "R$ 184.250,00",
            source: "OBSERVED_COMPOSITION",
            reference: "2026-11",
            coverage: "PARTIAL",
            href: "/wealth",
          },
        ],
        attention_points: [
          {
            id: "att-moradia",
            code: "BUDGET_CATEGORY_OVER",
            severity: "ATTENTION",
            title: "Moradia acima do teto mensal",
            detail: "Despesa realizada superou o limite planejado na competência.",
            source: "MONTHLY_BUDGET",
            reference: "2026-11",
            href: "/budget",
          },
        ],
        next_steps: [
          {
            id: "ns-budget",
            code: "REVIEW_BUDGET",
            title: "Revisar limites do orçamento",
            detail: "Verifique a distribuição mensal de categorias em Orçamento.",
            href: "/budget",
            cta_label: "Abrir Orçamento",
          },
        ],
        limitations: [
          "Diagnóstico estruturado somente leitura, sem uso de LLM ou escrita financeira.",
        ],
        source_reference_ids: ["MONTHLY_BUDGET:2026-11", "OBSERVED_COMPOSITION:2026-11"],
        allowed_tools: ["read_home_context"],
        read_only: true,
        llm_used: false,
        generative_gate_state: "BLOCKED_BY_R4_GATE",
      });
    });
  }
  if (path === "/api/v1/ai/copilot/query" && request.method === "POST") {
    return readBody(request).then((body) => {
      const modelPolicy = resolveSyntheticModel(body.preferred_model_id);
      if (modelPolicy.error) {
        return json(response, 422, { detail: { code: "UNSUPPORTED_LOCAL_MODEL_ID" } });
      }
      const subject = body.subject ?? "PLANNING";
      const toolMap = {
        HOME: "read_home_context",
        PLANNING: "read_planning_context",
        GOAL: "read_goal_context",
        FIRE: "read_fire_context",
      };
      if (body.requested_tool && body.requested_tool !== toolMap[subject]) {
        return json(response, 403, { detail: { code: "TOOL_DENIED" } });
      }
      const tool = toolMap[subject] ?? "read_planning_context";
      return json(response, 200, {
        contract: "STRUCTURED_COPILOT.v1",
        subject,
        selected_model_id: modelPolicy.selected_model_id,
        effective_model_id: modelPolicy.effective_model_id,
        preference_overridden_by_server: modelPolicy.preference_overridden_by_server,
        as_of_date: "2026-12-14",
        generated_at: "2026-12-14T21:30:00Z",
        state: "AVAILABLE",
        answer: `Contexto mínimo de ${subject} carregado exclusivamente via ferramenta somente leitura (${tool}) com 1 referência verificável.`,
        minimal_context: { [subject.toLowerCase()]: { status: "AVAILABLE", currency: "BRL" } },
        owned_goal_context: null,
        completeness: "COMPLETE",
        missing_fields: [],
        sources: [
          {
            reference_id: `ref:${tool}:2026-12-14`,
            source_type: "r2-smart-context-b7",
            owner: "synthetic-owner",
            version: "1.0",
            as_of_timestamp: "2026-12-14T21:30:00Z",
          },
        ],
        source_reference_ids: [`ref:${tool}:2026-12-14`],
        executed_tools: [tool],
        read_only: true,
        llm_used: false,
        generative_gate_state: "BLOCKED_BY_R4_GATE",
      });
    });
  }
  if (path === "/api/v1/operations/status") return json(response, 200, {
    session: "AUTHENTICATED_REQUEST", certificate: { state: "VALID", expires_at: "2027-12-31", days_remaining: 380, expiry_attention: false },
    wealth_authorization: { enabled: false, state: "DISABLED_LEGACY_FALLBACK", expires_at: null, days_remaining: null, expiry_attention: false, capabilities: [] },
    ai_runtime: {
      execution_policy: "LIVE_GATED",
      deterministic_state: "IMPLEMENTED_NOT_PROBED",
      ollama_state: "SUSPENDED_NOT_PROBED",
      remote_consent_state: "NOT_EVALUATED",
    },
    ai_governance: {
      execution_policy: "LIVE_GATED",
      runtime_availability: "NOT_PROBED",
      priority_model: { id: "qwen3.5:4b", label: "Qwen 3.5 4B" },
      recommended_model_id: "qwen3.5:4b-q4_K_M",
      homologated_models: [
        {
          id: "qwen3.5:4b-q4_K_M",
          label: "Qwen 3.5 4B (Q4_K_M)",
          recommended: true,
          homologation_status: "APPROVED",
          vram_profile: "100% GPU · 3,2 GiB VRAM · contexto 8K",
          summary: "Modelo padrão homologado (6/6 tarefas aprovadas, 5,5–12,2s, sem offload em GPU de 8 GB).",
        },
        {
          id: "qwen3.5:9b-q4_K_M",
          label: "Qwen 3.5 9B (Q4_K_M)",
          recommended: false,
          homologation_status: "EXPERIMENTAL_VRAM_CONSTRAINED",
          vram_profile: "88% GPU / 12% CPU · ~6,1 GiB · offload parcial",
          summary: "Opcional/experimental: satura GPUs de 8 GB em 8K de contexto e pode exceder prazo em Planejamento.",
        },
      ],
      inference_authorized: false,
      audit_state: "DURABLE_AUDIT_NOT_PROVISIONED",
      r4_gate_open: false,
      controlled_activation_ready: false,
      controlled_activation_steps: [
        "Executar diagnóstico loopback sob demanda para verificar serviço local Ollama.",
        "Confirmar presença local do modelo prioritário Qwen 3.5 4B.",
        "Provisionar trilha durável de auditoria de IA em SQLite dedicado.",
        "Ativar autorização operacional no servidor (controles da interface nunca contornam gates).",
      ],
      limitations: [
        "Sonda Ollama positiva não equivale a autorização de inferência.",
        "Modelos nunca recalculam resultados financeiros oficiais nem gravam dados.",
        "Provedores remotos (Gemini) exigem consentimento versionado e redação prévia.",
      ],
    },
    database: { schema_version: "20261201_01", quick_check: null, check_kind: "NOT_RUN_LIGHT_STATUS" },
    services: { backend: "RESPONDING", frontend: "NOT_PROBED_BY_BACKEND" },
    providers: { BCB_SGS: "ADMITTED_NOT_PROBED", CVM: "ADMITTED_NOT_PROBED", brapi: "ABSENT", yfinance: "LEGACY_NOT_PROBED" },
    backups: { state: "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST" }, evaluated_at: "2026-12-13T10:00:00Z",
  });
  if (path === "/api/v1/operations/database") {
    const deep = parsedUrl.searchParams.get("deep") === "true";
    return json(response, 200, {
      schema_version: "20261201_01", available_revisions: ["20261201_01", "20261115_01"],
      database_file_bytes: 2097152, wal_file_bytes: 32768, journal_mode: "wal",
      quick_check: deep ? "ok" : null,
      foreign_key_issues: deep ? 0 : null,
      check_kind: deep ? "READ_ONLY_QUICK_CHECK_AND_FOREIGN_KEYS" : "NOT_RUN_LIGHT_DIAGNOSTIC",
      owned_import_runs: 4,
      backups: { state: "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST", paths_disclosed: false },
      evaluated_at: "2026-12-13T10:00:00Z",
    });
  }
  if (path === "/api/v1/operations/backups") return json(response, 200, {
    state: "NO_RECOGNIZED_BACKUPS", items: [], backups: [], paths_disclosed: false,
    verification: "SHA256_AND_READ_ONLY_QUICK_CHECK_NOT_RESTORE_TEST",
  });
  if (path === "/api/v1/governance/pending-actions") {
    const page = Math.max(1, Number(parsedUrl.searchParams.get("page") ?? "1"));
    const pageSize = Math.min(100, Math.max(1, Number(parsedUrl.searchParams.get("page_size") ?? "20")));
    const allPending = [
      {
        id: "import:syn-run-proventos:review",
        nature: "FINANCIAL_REVIEW",
        severity: "NOT_CLASSIFIED",
        state: "PENDING_REVIEW",
        source: "MYPROFIT_PROVENTOS",
        competence: null,
        run_id: "syn-run-proventos",
        reason: "IMPORT_AWAITING_EXPLICIT_CONFIRMATION",
        evidence: { source_hash_present: true, rows_reported: 18 },
        actions: [{ code: "OPEN_IMPORT_REVIEW", href: "/governance/imports/review?run=syn-run-proventos" }],
        detail_api: "/api/v1/governance/imports/syn-run-proventos",
        reference_time: "2026-12-10T11:30:00Z",
      },
      {
        id: "divergence:syn-run-evolucao:3:fp-syn",
        nature: "FINANCIAL_DIVERGENCE",
        severity: "NOT_CLASSIFIED",
        state: "EXCLUDED_FROM_CONFIRMATION",
        source: "MYPROFIT_EVOLUCAO",
        competence: null,
        run_id: "syn-run-evolucao",
        source_line_no: 3,
        reason: "DOCUMENTARY_CONFLICT",
        evidence: { source_hash_present: true, decision_recorded: true, financial_correction: "NOT_PERFORMED" },
        actions: [{ code: "VIEW_DIVERGENCE", href: "/governance/imports/review?run=syn-run-evolucao" }],
        detail_api: "/api/v1/governance/imports/syn-run-evolucao/divergences",
        reference_time: "2026-12-01T09:15:00Z",
      },
    ];
    const start = (page - 1) * pageSize;
    return json(response, 200, {
      contract: "GOVERNANCE_PENDING.v1",
      items: allPending.slice(start, start + pageSize),
      page, page_size: pageSize, total: allPending.length,
      has_next: start + pageSize < allPending.length,
      scope: "CERTIFIED_OWNER_MYPROFIT_RUNS",
      summary: { financial_review: 1, technical_failure: 0, documentary_divergence: 1 },
    });
  }
  if (path === "/api/v1/governance/imports") {
    const limit = Math.min(100, Math.max(1, Number(parsedUrl.searchParams.get("limit") ?? "20")));
    const offset = Math.max(0, Number(parsedUrl.searchParams.get("offset") ?? "0"));
    const statusParam = (parsedUrl.searchParams.get("status") ?? "").toUpperCase();
    const domainParam = (parsedUrl.searchParams.get("source_domain") ?? "ALL").toUpperCase();
    const qParam = (parsedUrl.searchParams.get("q") ?? "").trim().toLowerCase();
    const allRuns = [
      { id: "syn-run-proventos", source_type: "MYPROFIT_PROVENTOS", file_name: "proventos_dez_2026.csv", started_at: "2026-12-10T11:30:00Z", status: "RUNNING", rows_read: 18, rows_inserted: null, rows_updated: null, rows_failed: null },
      { id: "syn-run-ativos", source_type: "MYPROFIT_ATIVOS", file_name: "ativos_dez_2026.csv", started_at: "2026-12-08T15:10:00Z", status: "SUCCESS", rows_read: 14, rows_inserted: 14, rows_updated: 0, rows_failed: 0 },
      { id: "syn-run-evolucao", source_type: "MYPROFIT_EVOLUCAO", file_name: "evolucao_2026.csv", started_at: "2026-12-01T09:00:00Z", status: "PARTIAL", rows_read: 12, rows_inserted: 11, rows_updated: 0, rows_failed: 1 },
      { id: "syn-run-pierre", source_type: "PIERRE", file_name: "API Pierre", started_at: "2026-12-05T08:00:00Z", status: "SUCCESS", rows_read: 42, rows_inserted: 42, rows_updated: 0, rows_failed: 0 },
      { id: "syn-run-discarded", source_type: "MYPROFIT_ATIVOS", file_name: "ativos_duplicado_nov.csv", started_at: "2026-11-28T08:40:00Z", status: "CANCELLED", rows_read: 14, rows_inserted: null, rows_updated: null, rows_failed: null },
    ];
    const filtered = allRuns.filter((run) => {
      if (domainParam === "PIERRE" && run.source_type !== "PIERRE") return false;
      if (domainParam === "MYPROFIT" && !run.source_type.startsWith("MYPROFIT_")) return false;
      if (statusParam && run.status !== statusParam) return false;
      if (qParam && !run.file_name.toLowerCase().includes(qParam)) return false;
      return true;
    });
    return json(response, 200, {
      total: filtered.length,
      limit,
      offset,
      items: filtered.slice(offset, offset + limit),
    });
  }
  const d7BaselinePreview = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/observed-baseline\/preview$/);
  if (d7BaselinePreview && request.method === "POST") {
    const id = decodeURIComponent(d7BaselinePreview[1]);
    return readMultipartText(request).then((raw) => {
      if (raw.includes("wrong_checksum.csv")) {
        return json(response, 422, { detail: { code: "D7_FILE_HASH_MISMATCH" } });
      }
      return json(response, 200, buildD7PreviewPayload(id));
    });
  }
  const d7BaselineConfirm = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/observed-baseline\/confirm$/);
  if (d7BaselineConfirm && request.method === "POST") {
    const id = decodeURIComponent(d7BaselineConfirm[1]);
    return readMultipartText(request).then((raw) => {
      if (raw.includes("STALE_TEST")) {
        return json(response, 409, { detail: { code: "D7_BASELINE_PREVIEW_STALE" } });
      }
      return json(response, 200, {
        transition_id: "syn-d7-transition-001",
        already_confirmed: false,
        run_id: id,
        source_rows: 52,
        changed_months: 7,
      });
    });
  }
  const d7EvidencePreview = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/evolution-evidence\/preview$/);
  if (d7EvidencePreview && request.method === "POST") {
    const id = decodeURIComponent(d7EvidencePreview[1]);
    return readMultipartText(request).then(() =>
      json(response, 200, {
        run_id: id,
        account_id: "carteira-principal",
        export_scope: { value: "Carteira Principal", authority: "USER_DECLARED" },
        presentation_currency: { value: "BRL", authority: "OBSERVED_FROM_FILE" },
        independently_recalculated_sha256: SYNTHETIC_SOURCE_SHA256,
        source_rows: 52,
        digest: "e".repeat(64),
        already_bound: false,
      }),
    );
  }
  const d7EvidenceConfirm = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/evolution-evidence\/confirm$/);
  if (d7EvidenceConfirm && request.method === "POST") {
    const id = decodeURIComponent(d7EvidenceConfirm[1]);
    return readMultipartText(request).then(() =>
      json(response, 200, {
        run_id: id,
        account_id: "carteira-principal",
        export_scope: { value: "Carteira Principal", authority: "USER_DECLARED" },
        presentation_currency: { value: "BRL", authority: "OBSERVED_FROM_FILE" },
        independently_recalculated_sha256: SYNTHETIC_SOURCE_SHA256,
        source_rows: 52,
        digest: "e".repeat(64),
        already_bound: false,
      }),
    );
  }
  const importResumeMatch = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/resume$/);
  if (importResumeMatch && request.method === "POST") {
    const id = decodeURIComponent(importResumeMatch[1]);
    return readBody(request).then((body) => {
      if (!body.acknowledge_resume) {
        return json(response, 422, { detail: { code: "EXPLICIT_RESUME_ACK_REQUIRED" } });
      }
      if (body.expected_source_sha256 !== SYNTHETIC_SOURCE_SHA256) {
        return json(response, 409, { detail: { code: "SOURCE_HASH_CHANGED" } });
      }
      const already = resumedSyntheticRuns.has(id);
      resumedSyntheticRuns.add(id);
      return json(response, 200, {
        run_id: id,
        state: "AWAITING_REVIEW",
        already_resumed: already,
        source_sha256: SYNTHETIC_SOURCE_SHA256,
      });
    });
  }
  const importConfirmMatch = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/confirm$/);
  if (importConfirmMatch && request.method === "POST") {
    const id = decodeURIComponent(importConfirmMatch[1]);
    return readBody(request).then((body) => {
      if (id === "syn-run-evolucao-d7") {
      return json(response, 200, {
        id,
        source_type: "MYPROFIT_EVOLUCAO",
        file_name: "evolucao_completa_52m_sintetico.xlsx",
        checksum: SYNTHETIC_SOURCE_SHA256,
        started_at: "2026-12-14T10:00:00Z",
        finished_at: null,
        status: "RUNNING",
        rows_read: 52,
        rows_inserted: null,
        rows_updated: null,
        rows_failed: 0,
        created_by: "e2e@example.test",
        error_log: null,
        canonical_account_id: "carteira-principal",
        reference_date: null,
        account_id: "carteira-principal",
        recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
      });
    }
    if (id === "syn-run-evolucao-d1") {
        if (!body.acknowledge_evolution_review || !body.expected_decision_digest || !(body.evolution_decisions?.length === 5)) {
          return json(response, 409, { detail: "Prévia da revisão ausente ou desatualizada" });
        }
        return json(response, 200, { success: true, report: { rows_inserted: 0, rows_updated: 4 } });
      }
      return json(response, 200, { success: true, report: { rows_inserted: 1 } });
    });
  }
  const importPreviewMatch = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/preview$/);
  if (importPreviewMatch && request.method === "POST") {
    const id = decodeURIComponent(importPreviewMatch[1]);
    if (id === "syn-run-evolucao-d7") {
      return json(response, 200, {
        id,
        source_type: "MYPROFIT_EVOLUCAO",
        file_name: "evolucao_completa_52m_sintetico.xlsx",
        checksum: SYNTHETIC_SOURCE_SHA256,
        started_at: "2026-12-14T10:00:00Z",
        finished_at: null,
        status: "RUNNING",
        rows_read: 52,
        rows_inserted: null,
        rows_updated: null,
        rows_failed: 0,
        created_by: "e2e@example.test",
        error_log: null,
        canonical_account_id: "carteira-principal",
        reference_date: null,
        account_id: "carteira-principal",
        recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
      });
    }
    if (id === "syn-run-evolucao-d1") {
      return readBody(request).then((body) => {
        const d1Months = ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"];
        const rev = "1".repeat(64);
        const dig = "2".repeat(64);
        const items = d1Months.map((m, idx) => ({
          source_line_no: idx + 2,
          label: m,
          status: "CONFLICT",
          reason: "MONTHLY_VALUES_DIFFER",
          review_eligible: true,
          previous_run_id: "syn-run-evolucao-prev",
          presentation_currency: "BRL",
          export_scope: "Carteira Principal",
          period_state: m === "2026-12" ? "OPEN_MONTH" : "CLOSED_MONTH",
          decision_fingerprint: String(idx + 3).repeat(64),
          comparison: {
            reference_month: m,
            existing_run_id: "syn-run-evolucao-prev",
            source_run_id: id,
            fields: {
              patrimonio: { existing: `${210000 + idx * 8000}.00`, source: `${211450 + idx * 8000}.00`, match: "DIFFERENT" },
              proventos: { existing: `${520 + idx * 15}.00`, source: `${545 + idx * 15}.00`, match: "DIFFERENT" },
              pct_mensal: { existing: "1.12", source: "1.34", match: "DIFFERENT" },
            },
          },
        }));
        const evoDecisions = Array.isArray(body.evolution_decisions) ? body.evolution_decisions : [];
        const ready = evoDecisions.length === 5 && body.acknowledge_evolution_review === true && body.expected_revision === rev;
        return json(response, 200, {
          state: ready ? "READY" : "BLOCKED",
          revision: rev,
          decision_digest: ready ? dig : undefined,
          source_sha256: SYNTHETIC_SOURCE_SHA256,
          source_headers: ["Mes", "Patrimonio", "Proventos", "Rentabilidade"],
          declarations: { export_scope: "Carteira Principal" },
          declaration_warnings: [],
          new: 0,
          existing_new_evidence: 0,
          existing_limited_evidence: 0,
          conflicts: 5,
          review_decisions: ready ? evoDecisions.map((d, idx) => ({ ...d, reference_month: d1Months[idx] })) : undefined,
          items,
        });
      });
    }
    if (id === "syn-run-evolucao-resumable") {
      return json(response, 200, {
        state: "BLOCKED",
        source_sha256: SYNTHETIC_SOURCE_SHA256,
        source_headers: ["Mes", "Patrimonio", "Rentabilidade"],
        declarations: { export_scope: "Carteira Principal" },
        declaration_warnings: [],
        new: 1,
        existing_new_evidence: 0,
        existing_limited_evidence: 0,
        conflicts: 1,
        items: [
          { source_line_no: 2, label: "2026-12", status: "NEW", reason: null },
          {
            source_line_no: 3,
            label: "2026-11",
            status: "CONFLICT",
            reason: "MONTHLY_VALUES_DIFFER",
          },
        ],
      });
    }
    return json(response, 200, {
      state: "BLOCKED",
      revision: "a".repeat(64),
      decision_digest: null,
      excluded_conflicts: 0,
      unresolved_conflicts: 1,
      source_sha256: SYNTHETIC_SOURCE_SHA256,
      source_headers: ["Ativo", "Tipo", "Data Pagamento", "Valor Líquido"],
      declarations: { export_scope: "Carteira Principal" },
      declaration_warnings: [],
      new: 1,
      existing_new_evidence: 0,
      existing_limited_evidence: 0,
      conflicts: 1,
      items: [
        { source_line_no: 2, label: "KNCR11", status: "NEW", reason: null },
        {
          source_line_no: 3, label: "PETR4", status: "CONFLICT", reason: "PAYMENT_AMOUNT_DIFFERS",
          record_id: "inc-syn-petr4-20261121",
          decision_fingerprint: "b".repeat(64),
          comparison: {
            account_id: "carteira-principal", asset: "PETR4", event_type: "DIVIDENDO",
            payment_date: "2026-11-21", ex_date: "2026-11-05",
            existing_amount: "310.00", source_amount: "318.50", difference: "+8.50",
            existing_currency: null, source_presentation_currency: "BRL", payment_currency: null,
            existing_quantity: "250", source_quantity: "250",
            existing_value_per_unit: "1.24", source_value_per_unit: "1.274",
          },
        },
      ],
    });
  }
  const importStagingMatch = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)\/staging-items$/);
  if (importStagingMatch) {
    const id = decodeURIComponent(importStagingMatch[1]);
    if (id === "syn-run-evolucao-d7") {
      return json(response, 200, {
        id,
        source_type: "MYPROFIT_EVOLUCAO",
        file_name: "evolucao_completa_52m_sintetico.xlsx",
        checksum: SYNTHETIC_SOURCE_SHA256,
        started_at: "2026-12-14T10:00:00Z",
        finished_at: null,
        status: "RUNNING",
        rows_read: 52,
        rows_inserted: null,
        rows_updated: null,
        rows_failed: 0,
        created_by: "e2e@example.test",
        error_log: null,
        canonical_account_id: "carteira-principal",
        reference_date: null,
        account_id: "carteira-principal",
        recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
      });
    }
    if (id === "syn-run-evolucao-d1") {
      return json(response, 200, {
        run_id: id,
        file_type: "MYPROFIT_EVOLUCAO",
        items: ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"].map((m, idx) => ({
          source_line_no: idx + 2,
          ticker: m,
          avg_price: `${211450 + idx * 8000}.00`,
          validation_status: "VALID",
          validation_message: null,
        })),
      });
    }
    if (id === "syn-run-evolucao-resumable") {
      return json(response, 200, {
        run_id: id,
        file_type: "MYPROFIT_EVOLUCAO",
        items: [
          { source_line_no: 2, ticker: "2026-12", avg_price: "254100.00", validation_status: "VALID", validation_message: null },
          { source_line_no: 3, ticker: "2026-11", avg_price: "248500.00", validation_status: "VALID", validation_message: null },
        ],
      });
    }
    return json(response, 200, {
      run_id: id,
      file_type: "MYPROFIT_PROVENTOS",
      items: [
        { source_line_no: 2, ticker: "KNCR11", validation_status: "VALID", validation_message: null },
        { source_line_no: 3, ticker: "PETR4", validation_status: "VALID", validation_message: null },
      ],
    });
  }
  const importDetailMatch = path.match(/^\/api\/v1\/governance\/imports\/([^/]+)$/);
  if (importDetailMatch) {
    const id = decodeURIComponent(importDetailMatch[1]);
    if (id === "syn-run-evolucao-d7") {
      return json(response, 200, {
        id,
        source_type: "MYPROFIT_EVOLUCAO",
        file_name: "evolucao_completa_52m_sintetico.xlsx",
        checksum: SYNTHETIC_SOURCE_SHA256,
        started_at: "2026-12-14T10:00:00Z",
        finished_at: null,
        status: "RUNNING",
        rows_read: 52,
        rows_inserted: null,
        rows_updated: null,
        rows_failed: 0,
        created_by: "e2e@example.test",
        error_log: null,
        canonical_account_id: "carteira-principal",
        reference_date: null,
        account_id: "carteira-principal",
        recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
      });
    }
    if (id === "syn-run-evolucao-d1") {
      const resumed = resumedSyntheticRuns.has(id);
      return json(response, 200, {
        id,
        source_type: "MYPROFIT_EVOLUCAO",
        file_name: "evolucao_ago_dez_2026_sintetico.xlsx",
        checksum: SYNTHETIC_SOURCE_SHA256,
        started_at: "2026-12-13T15:00:00Z",
        finished_at: resumed ? null : "2026-12-13T15:05:00Z",
        status: resumed ? "RUNNING" : "FAILED",
        rows_read: 5,
        rows_inserted: null,
        rows_updated: null,
        rows_failed: 0,
        created_by: "e2e@example.test",
        error_log: null,
        canonical_account_id: "carteira-principal",
        reference_date: null,
        account_id: "carteira-principal",
        recovery: resumed
          ? { state: "BLOCKED", reason: "RUN_NOT_FAILED" }
          : {
              state: "AVAILABLE_FOR_EXPLICIT_RESUME",
              reason: "RECORDED_CANCELLATION",
              requires_explicit_acknowledgement: true,
            },
      });
    }
    if (id === "syn-run-evolucao-resumable") {
      const resumed = resumedSyntheticRuns.has(id);
      return json(response, 200, {
        id,
        source_type: "MYPROFIT_EVOLUCAO",
        file_name: "evolucao_2026_retomavel.xlsx",
        checksum: SYNTHETIC_SOURCE_SHA256,
        started_at: "2026-12-09T14:20:00Z",
        finished_at: resumed ? null : "2026-12-09T14:22:00Z",
        status: resumed ? "RUNNING" : "FAILED",
        rows_read: 2,
        rows_inserted: 0,
        rows_updated: 0,
        rows_failed: 0,
        created_by: "e2e@example.test",
        error_log: null,
        canonical_account_id: "carteira-principal",
        reference_date: null,
        account_id: "carteira-principal",
        recovery: resumed
          ? { state: "BLOCKED", reason: "RUN_NOT_FAILED" }
          : {
              state: "AVAILABLE_FOR_EXPLICIT_RESUME",
              reason: "LEGACY_FAILED_WITH_INTACT_STAGING",
              requires_explicit_acknowledgement: true,
            },
      });
    }
    const isAtivos = id === "syn-run-ativos";
    return json(response, 200, {
      id,
      source_type: isAtivos ? "MYPROFIT_ATIVOS" : "MYPROFIT_PROVENTOS",
      file_name: isAtivos ? "ativos_dez_2026.csv" : "proventos_dez_2026.csv",
      checksum: SYNTHETIC_SOURCE_SHA256,
      started_at: isAtivos ? "2026-12-08T15:10:00Z" : "2026-12-10T11:30:00Z",
      finished_at: isAtivos ? "2026-12-08T15:10:12Z" : null,
      status: isAtivos ? "SUCCESS" : "RUNNING",
      rows_read: isAtivos ? 14 : 18,
      rows_inserted: isAtivos ? 14 : 0,
      rows_updated: 0,
      rows_failed: 0,
      created_by: "e2e@example.test",
      error_log: null,
      canonical_account_id: "carteira-principal",
      reference_date: isAtivos ? "2026-12-02" : null,
      account_id: "carteira-principal",
      recovery: { state: isAtivos ? "NOT_APPLICABLE" : "BLOCKED", reason: isAtivos ? "SOURCE_TYPE_NOT_RECOVERABLE" : "RUN_NOT_FAILED" },
      correction_impact: {
        state: "POLICY_PENDING_D5",
        source_type: isAtivos ? "MYPROFIT_ATIVOS" : "MYPROFIT_PROVENTOS",
        confirmed_account_id: "carteira-principal",
        direct_fact_count: isAtivos ? 14 : 18,
        linked_existing_fact_count: isAtivos ? 3 : 5,
        dependent_run_ids: isAtivos ? ["syn-run-evolucao"] : [],
        identity_state: "SOURCE_AND_FACT_MATCH_REQUIRES_REVIEW",
        fact_identity_contract: isAtivos
          ? "ACCOUNT_ASSET_REFERENCE_DATE; CUSTODY_NOT_IN_FACT_IDENTITY"
          : "ACCOUNT_ASSET_TYPE_PAYMENT_EX_DATE_AMOUNT; NULL_EX_DATE_AND_AMOUNT_CHANGE_NEED_REVIEW",
        reversibility: "NOT_ESTABLISHED",
        affected_read_models: isAtivos
          ? ["OBSERVED_COMPOSITION", "POSITION_DETAIL"]
          : ["INCOME_REALIZED", "INCOME_COVERAGE"],
        financial_correction_enabled: false,
        run_confirmed: isAtivos,
      },
    });
  }
  if (path === "/api/v1/governance/audit-log") {
    const extFilter = parsedUrl.searchParams.get("external_id");
    const actionFilter = parsedUrl.searchParams.get("action");
    const allAudit = [
      {
        id: 42, provider: "pierre", external_id: "tx-1",
        transaction_description: "Supermercado Central Sintético",
        action: "CREATE_CLASSIFICATION",
        changed_at: "2026-12-10T09:15:00Z", reason: "Confirmado no extrato bancário",
        before_json: { governance_status: "PENDING", description: "Supermercado Central Sintético" },
        after_json: { governance_status: "CLASSIFIED", economic_classification: "SAIDA", description: "Supermercado Central Sintético" },
      },
      {
        id: 41, provider: "pierre", external_id: "tx-2",
        transaction_description: "Aluguel Residencial Sintético",
        action: "UPDATE_CUSTOMIZATION",
        changed_at: "2026-12-09T18:40:00Z", reason: "Padronização de categoria",
        before_json: { custom_description: null, description: "Aluguel Residencial Sintético" },
        after_json: { custom_description: "Aluguel Mensal", description: "Aluguel Residencial Sintético" },
      },
    ];
    return json(
      response,
      200,
      allAudit.filter((ev) => (!extFilter || ev.external_id === extFilter) && (!actionFilter || ev.action === actionFilter)),
    );
  }
  if (path.startsWith("/api/v1/governance/data-quality/monthly/")) {
    const month = path.split("/").pop() ?? "2026-12";
    return json(response, 200, {
      month, source: null, mode: "RECOMPUTED", transactions_analyzed: 42, issue_occurrences: 3,
      affected_transactions: 2, current_month_partial: true, available_sources: ["pierre"],
      available_types: ["DEBIT", "CREDIT"], filtered_transactions: 2, offset: 0, limit: 100,
      global_score: {
        method_version: "DQ_V1", status: "PARTIAL", score_percent: "94.50",
        applicable_rules: 4, evaluable_rules: 3, indeterminate_occurrences: 1,
        included_rules: ["ECONOMIC_CLASSIFICATION", "MONETARY_EVIDENCE", "CATEGORY_ASSIGNED"],
        excluded_rules: [{ rule_id: "DUPLICATE_DETECTION", reason: "INSUFFICIENT_SCOPE" }],
        population: "GOVERNED_MONTH",
      },
      rules: [
        { rule_id: "ECONOMIC_CLASSIFICATION", eligible: 42, evaluable: 42, valid: 41, attention: 1, inconsistent: 0, indeterminate: 0, not_applicable: 0, issue_occurrences: 1, affected_transactions: 1, quality_percent: "97.62", coverage_percent: "100.00", numerator: 41, denominator: 42, eligibility: "ALL" },
        { rule_id: "MONETARY_EVIDENCE", eligible: 42, evaluable: 41, valid: 39, attention: 2, inconsistent: 0, indeterminate: 1, not_applicable: 0, issue_occurrences: 2, affected_transactions: 2, quality_percent: "95.12", coverage_percent: "97.62", numerator: 39, denominator: 41, eligibility: "ALL" },
      ],
      rows: [
        {
          provider: "pierre", external_id: "tx-3", date: "2026-12-06", type: "DEBIT",
          description: "Transferência Sem Categoria Sintética", category: null,
          rules: {
            ECONOMIC_CLASSIFICATION: { state: "ATTENTION", evidence: "Transação ainda pendente de classificação manual." },
            MONETARY_EVIDENCE: { state: "VALID", evidence: "Valor em BRL confirmado pela origem." },
          },
        },
      ],
    });
  }
  if (path.startsWith("/api/v1/governance/data-quality/completeness/")) {
    return json(response, 200, {
      state: "OPEN", contract_version: "COMPLETENESS_V1", mode: "RECOMPUTED",
      purpose: "CASHFLOW", accounts: ["Conta Principal", "Cartão Corporativo"],
      reasons: ["CALENDAR_MONTH_NOT_CLOSED", "CLASSIFICATION_GAP"],
      evidence: ["rcpt-2026-12-01"], receipt_count: 1, transaction_count: 42,
      evaluated_at: "2026-12-10T18:00:00Z",
    });
  }
  if (path === "/api/v1/governance/learning/metrics") {
    return json(response, 200, {
      memory_health_score: 92, total_rules: 8, active_rules: 6, observing_rules: 1, quarantined_rules: 1,
    });
  }
  if (path === "/api/v1/governance/learning/rules/top" || path === "/api/v1/governance/learning/rules") {
    return json(response, 200, [
      { id: "r-1", pattern: "SUPERMERCADO CENTRAL*", rule_type: "CATEGORY", status: "ACTIVE", confidence_score: 0.96, hit_count: 24, miss_count: 1, evidence_count: 25, created_at: "2026-10-01T10:00:00Z" },
    ]);
  }
  if (path === "/api/v1/governance/learning/rules/problematic") {
    return json(response, 200, [
      { id: "r-2", pattern: "PIX GENERICO*", rule_type: "CLASSIFICATION", status: "QUARANTINED", confidence_score: 0.42, hit_count: 3, miss_count: 4, evidence_count: 7, created_at: "2026-11-01T10:00:00Z" },
    ]);
  }
  if (path === "/api/v1/governance/reconciliation/diagnostics") return json(response, 200, {
    contract: "GOVERNANCE_RECONCILIATION_DIAGNOSTIC.v1",
    items: [{ run_id: "synthetic-run", source: "MYPROFIT_PROVENTOS", status: "RUNNING",
      started_at: "2026-12-08T00:00:00Z", rows_reported: 1,
      parse_warning_count: 0, documentary_divergence_count: null,
      divergence_state: "REVIEW_IN_IMPORT", has_source_hash: true }],
    scope: "CERTIFIED_OWNER_IMPORT_RUNS", cross_source_matching: "NOT_CONTRACTED",
    limitations: ["SYNTHETIC_ONLY"], evaluated_at: "2026-12-08T00:00:00Z",
  });
  if (path === "/api/v1/governance/data-hub/capabilities" && request.method === "GET") {
    return json(response, 200, {
      contract: "DATA_HUB_CAPABILITIES.v1",
      formats: [
        { id: "OFX_XML", label: "OFX XML (2.x)", description: "XML UTF-8 com proteção XXE/DTD e limite de profundidade.", extensions: [".ofx", ".xml"] },
        { id: "OFX_SGML", label: "OFX SGML legado (1.x)", description: "Parser estrutural limitado para OFXHEADER:100 / DATA:OFXSGML.", extensions: [".ofx"] },
        { id: "CSV_VERSIONED", label: "CSV com layout versionado", description: "Exige delimitador, separador decimal, formato de data e mapeamento explícito.", extensions: [".csv", ".txt"] },
      ],
      csv_layouts: [
        {
          layout_id: "finanalytics.csv.generic.v1",
          version: "1.0.0",
          label: "CSV Genérico Mapeado (v1)",
          description: "Layout explícito com seleção manual de colunas.",
          delimiter: ";",
          decimal_separator: ",",
          thousands_separator: null,
          date_format: "%d/%m/%Y",
          encoding: "utf-8",
          default_mapping: { date_column: "data", amount_column: "valor", description_column: "descricao", fitid_column: "fitid", type_column: "tipo", currency_column: "moeda" },
        },
        {
          layout_id: "br.bank.semicolon_br.v1",
          version: "1.0.0",
          label: "Extrato Bancário BR (ponto-e-vírgula, vírgula decimal · v1)",
          description: "Preset bancário BR.",
          delimiter: ";",
          decimal_separator: ",",
          thousands_separator: ".",
          date_format: "%d/%m/%Y",
          encoding: "utf-8",
          default_mapping: { date_column: "Data", amount_column: "Valor", description_column: "Descricao", fitid_column: "Identificador", type_column: "Tipo", currency_column: null },
        },
      ],
      admitted_options: { delimiters: [",", ";", "\t"], decimal_separators: [",", "."], date_formats: ["%d/%m/%Y", "%Y-%m-%d"], encodings: ["utf-8", "cp1252", "latin-1"] },
      security_limits: { max_file_bytes: 2097152, max_rows: 5000, max_xml_depth: 32 },
      authorization_boundary: {
        scope_boundary: "DATA_HUB_FILE_PREVIEW_V1",
        reuses_pierre_certificate: false,
        reuses_wealth_d3_certificate: false,
        confirmation_enabled: false,
        confirmation_reason_code: "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED",
        document_proves_ownership: false,
        generative_ai_used: false,
      },
      canonical_accounts: [
        { account_id: "acct-syn-1", name: "Conta Corrente Principal", provider: "MANUAL", account_type: "CHECKING", currency_code: "BRL", is_active: true },
      ],
    });
  }
  if (path === "/api/v1/governance/data-hub/inspect-csv" && request.method === "POST") {
    await readMultipartText(request);
    return json(response, 200, {
      document_sha256: SYNTHETIC_SOURCE_SHA256,
      byte_size: 248,
      encoding_used: "utf-8",
      delimiter: ";",
      columns: ["Data", "Valor", "Descricao", "Identificador", "Tipo"],
      data_row_count: 3,
      formula_cells_flagged: 1,
    });
  }
  if (path === "/api/v1/governance/data-hub/preview" && request.method === "POST") {
    const rawMp = await readMultipartText(request);
    const isCsv = rawMp.includes("CSV_VERSIONED");
    return json(response, 200, {
      contract: "DATA_HUB_UNIVERSAL_PREVIEW.v1",
      evaluated_at: "2026-12-20T23:00:00Z",
      idempotency_key: "dh-syn-idem-01",
      preview_digest: "c".repeat(64),
      document: {
        file_format: isCsv ? "CSV_VERSIONED" : "OFX_XML",
        parser_id: isCsv ? "data_hub.csv_versioned" : "data_hub.ofx_xml",
        parser_version: isCsv ? "1.0.0:br.bank.semicolon_br.v1@1.0.0" : "1.0.0",
        document_sha256: SYNTHETIC_SOURCE_SHA256,
        byte_size: 640,
        encoding_used: "utf-8",
        layout_id: isCsv ? "br.bank.semicolon_br.v1" : null,
        total_rows_seen: 4,
        valid_rows_parsed: 3,
        invalid_rows_count: 1,
        formula_warnings_count: isCsv ? 1 : 0,
      },
      source_identity: {
        institution_code: "0341",
        external_account_id: "12345-6",
        declared_currency: "BRL",
        document_institution: isCsv ? null : "0341",
        document_account_id: isCsv ? null : "12345-6",
        document_account_type: isCsv ? null : "CHECKING",
        document_currency: isCsv ? null : "BRL",
        statement_start_date: "2026-12-01",
        statement_end_date: "2026-12-20",
        ownership_proven: false,
      },
      authorization: {
        scope_boundary: "DATA_HUB_FILE_PREVIEW_V1",
        reuses_pierre_certificate: false,
        reuses_wealth_d3_certificate: false,
        ownership_declaration_acknowledged: true,
        document_proves_ownership: false,
        confirmation_enabled: false,
        link_state: "USER_DECLARED_LINK_UNVERIFIED",
        linked_canonical_account: { account_id: "acct-syn-1", name: "Conta Corrente Principal", provider: "MANUAL", account_type: "CHECKING", currency_code: "BRL" },
        limits_notice: "A identidade declarada no arquivo não comprova titularidade isoladamente. Esta fronteira de autorização é independente dos certificados Pierre e Wealth D3. A confirmação operacional de fatos financeiros permanece bloqueada no Data Hub 01.",
      },
      coverage: {
        state: "INCOMPLETE_COVERAGE",
        gaps: isCsv ? ["CSV_NO_STATEMENT_HEADER_PERIOD", "INVALID_ROWS_PRESENT"] : ["INVALID_ROWS_PRESENT"],
        baseline_compared: true,
        cross_account_fitid_collisions: 0,
        installment_grouping_inferred: false,
        auto_deduplication_applied: false,
        generative_ai_used: false,
      },
      summary: {
        NEW_ENTRY: 1,
        EXACT_DUPLICATE: 0,
        PROBABLE_DUPLICATE: 1,
        IDENTITY_DIVERGENCE: 0,
        AMOUNT_DIVERGENCE: 1,
        DATE_DIVERGENCE: 0,
        UNLINKED_ACCOUNT: 0,
        INCOMPATIBLE_CURRENCY: 0,
        INVALID_ROW: 1,
        INCOMPLETE_COVERAGE: isCsv ? 2 : 1,
      },
      items: [
        {
          row_number: 1, effect: "NEW_ENTRY", reason_code: "ELIGIBLE_NEW_ENTRY_PREVIEW",
          secondary_flags: isCsv ? ["CSV_FORMULA_NEUTRALIZED"] : [],
          identity_key: ["0341", "12345-6", "FIT-101"], institution_code: "0341", external_account_id: "12345-6",
          fitid: "FIT-101", effective_date: "2026-12-03", competence_month: "2026-12", currency: "BRL",
          entry_type: "DEBIT", amount: "-189.45", description: isCsv ? "'=CMD|calc" : "Mercado Sintético",
          formula_injection_flagged: isCsv, matched_reference: null, prior_comparison: null, row_fingerprint: "fp-syn-1",
        },
        {
          row_number: 2, effect: "AMOUNT_DIVERGENCE", reason_code: "AMOUNT_DIVERGENCE_EXISTING",
          secondary_flags: [], identity_key: ["0341", "12345-6", "FIT-102"], institution_code: "0341",
          external_account_id: "12345-6", fitid: "FIT-102", effective_date: "2026-12-05", competence_month: "2026-12",
          currency: "BRL", entry_type: "DEBIT", amount: "-85.00", description: "Farmácia Sintética",
          formula_injection_flagged: false, matched_reference: "transaction:tx-syn-2",
          prior_comparison: { origin: "EXISTING_LEDGER", record_id: "tx-syn-2", effective_date: "2026-12-05", amount: "-80.00", currency: "BRL" },
          row_fingerprint: "fp-syn-2",
        },
        {
          row_number: 3, effect: "PROBABLE_DUPLICATE", reason_code: "NO_FITID_PROBABLE_DUPLICATE_EXISTING",
          secondary_flags: [], identity_key: null, institution_code: "0341", external_account_id: "12345-6",
          fitid: null, effective_date: "2026-12-06", competence_month: "2026-12", currency: "BRL",
          entry_type: "DEBIT", amount: "-35.00", description: "Transporte Sintético",
          formula_injection_flagged: false, matched_reference: "transaction:tx-syn-3",
          prior_comparison: { origin: "EXISTING_LEDGER", record_id: "tx-syn-3", effective_date: "2026-12-06", amount: "-35.00", currency: "BRL" },
          row_fingerprint: "fp-syn-3",
        },
      ],
      divergences: [
        {
          row_number: 2, effect: "AMOUNT_DIVERGENCE", reason_code: "AMOUNT_DIVERGENCE_EXISTING",
          secondary_flags: [], identity_key: ["0341", "12345-6", "FIT-102"], institution_code: "0341",
          external_account_id: "12345-6", fitid: "FIT-102", effective_date: "2026-12-05", competence_month: "2026-12",
          currency: "BRL", entry_type: "DEBIT", amount: "-85.00", description: "Farmácia Sintética",
          formula_injection_flagged: false, matched_reference: "transaction:tx-syn-2",
          prior_comparison: { origin: "EXISTING_LEDGER", record_id: "tx-syn-2", effective_date: "2026-12-05", amount: "-80.00", currency: "BRL" },
          row_fingerprint: "fp-syn-2",
        },
        {
          row_number: 3, effect: "PROBABLE_DUPLICATE", reason_code: "NO_FITID_PROBABLE_DUPLICATE_EXISTING",
          secondary_flags: [], identity_key: null, institution_code: "0341", external_account_id: "12345-6",
          fitid: null, effective_date: "2026-12-06", competence_month: "2026-12", currency: "BRL",
          entry_type: "DEBIT", amount: "-35.00", description: "Transporte Sintético",
          formula_injection_flagged: false, matched_reference: "transaction:tx-syn-3",
          prior_comparison: { origin: "EXISTING_LEDGER", record_id: "tx-syn-3", effective_date: "2026-12-06", amount: "-35.00", currency: "BRL" },
          row_fingerprint: "fp-syn-3",
        },
      ],
      invalid_rows: [{ row_number: 4, effect: "INVALID_ROW", error_code: "INVALID_DATE", field_name: "DTPOSTED" }],
      confirmation_contract: {
        enabled: false,
        status: "BLOCKED_DATA_HUB_01_PREVIEW_ONLY",
        reason_code: "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED",
        expected_preview_digest: "c".repeat(64),
        requires_separate_authorization: true,
        financial_writes_performed: 0,
      },
    });
  }
  if (path === "/api/v1/governance/data-hub/confirm" && request.method === "POST") {
    return json(response, 403, { detail: { code: "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED" } });
  }
  // --- Data Hub 01.2.1 synthetic staging, links, decisions & governed confirmation ---
  if (path === "/api/v1/governance/data-hub/links" && request.method === "GET") {
    return json(response, 200, {
      items: globalThis.__dhLinks ?? [
        {
          link_id: "link-syn-1",
          installation_id: "finanalytics-synthetic",
          canonical_account_id: "acct-syn-1",
          source_namespace: "OFX",
          institution_code: "0341",
          external_account_id: "12345-6",
          currency_code: "BRL",
          capabilities: ["data_hub.preview", "data_hub.confirm"],
          can_confirm: true,
          ownership_evidence_kind: "HOLDER_EXPLICIT_LINK_ATTESTATION",
          ownership_evidence_note: "Vínculo sintético homologação",
          revision: 1,
          valid_until: "2027-01-20T00:00:00Z",
          state: "ACTIVE",
          revoked_at: null,
          revocation_reason: null,
          created_at: "2026-12-21T12:00:00Z",
          updated_at: "2026-12-21T12:00:00Z",
          reuses_pierre_certificate: false,
          reuses_wealth_d3_certificate: false,
        },
      ],
      total: (globalThis.__dhLinks ?? [1]).length,
    });
  }
  if (path === "/api/v1/governance/data-hub/links" && request.method === "POST") {
    const body = await readBody(request);
    const created = {
      link_id: `link-syn-${Date.now()}`,
      installation_id: "finanalytics-synthetic",
      canonical_account_id: body.canonical_account_id,
      source_namespace: body.source_namespace,
      institution_code: body.institution_code,
      external_account_id: body.external_account_id,
      currency_code: body.currency_code,
      capabilities: body.grant_confirm_capability ? ["data_hub.preview", "data_hub.confirm"] : ["data_hub.preview"],
      can_confirm: Boolean(body.grant_confirm_capability),
      ownership_evidence_kind: "HOLDER_EXPLICIT_LINK_ATTESTATION",
      ownership_evidence_note: body.ownership_evidence_note ?? null,
      revision: 1,
      valid_until: "2027-01-20T00:00:00Z",
      state: "ACTIVE",
      revoked_at: null,
      revocation_reason: null,
      created_at: "2026-12-21T12:00:00Z",
      updated_at: "2026-12-21T12:00:00Z",
      reuses_pierre_certificate: false,
      reuses_wealth_d3_certificate: false,
    };
    globalThis.__dhLinks = [created, ...(globalThis.__dhLinks ?? [])];
    return json(response, 201, created);
  }
  if (path.startsWith("/api/v1/governance/data-hub/links/") && path.endsWith("/revoke") && request.method === "POST") {
    const linkId = path.split("/")[6];
    const body = await readBody(request);
    const list = globalThis.__dhLinks ?? [];
    const target = list.find((l) => l.link_id === linkId);
    if (target) {
      target.state = "REVOKED";
      target.can_confirm = false;
      target.revoked_at = "2026-12-21T15:00:00Z";
      target.revocation_reason = body.reason;
      target.revision += 1;
    }
    return json(response, 200, target ?? { link_id: linkId, state: "REVOKED" });
  }
  if (path === "/api/v1/governance/data-hub/runs" && request.method === "GET") {
    const run = globalThis.__dhActiveRun;
    const items = run
      ? [{
          run_id: run.run_id,
          state: run.run_state,
          revision: run.revision,
          file_format: run.document.file_format,
          source_namespace: "OFX",
          institution_code: run.source_identity.institution_code,
          external_account_id: run.source_identity.external_account_id,
          declared_currency: "BRL",
          canonical_account_id: "acct-syn-1",
          account_link_id: "link-syn-1",
          document_sha256: run.document.document_sha256,
          total_rows_seen: 2,
          valid_rows_parsed: 2,
          invalid_rows_count: 0,
          created_at: "2026-12-21T14:00:00Z",
          updated_at: "2026-12-21T14:05:00Z",
          confirmed_at: run.confirmation_result?.confirmed_at ?? null,
          admitted_count: run.confirmation_result?.admitted_count ?? 0,
          skipped_count: run.confirmation_result?.skipped_count ?? 0,
        }]
      : [];
    return json(response, 200, { items, total: items.length });
  }
  if (path === "/api/v1/governance/data-hub/runs" && request.method === "POST") {
    const chunks = [];
    for await (const c of request) chunks.push(c);
    const digest = "d".repeat(64);
    const runObj = {
      contract: "DATA_HUB_UNIVERSAL_PREVIEW.v1",
      run_id: "run-syn-0121",
      run_state: "STAGED",
      revision: 1,
      evaluated_at: "2026-12-21T14:00:00Z",
      idempotency_key: "idem-syn-0121",
      preview_digest: digest,
      document: {
        file_format: "OFX_XML",
        parser_id: "data_hub.ofx_xml",
        parser_version: "1.0.0",
        document_sha256: "b".repeat(64),
        byte_size: 512,
        encoding_used: "utf-8",
        layout_id: null,
        total_rows_seen: 2,
        valid_rows_parsed: 2,
        invalid_rows_count: 0,
        formula_warnings_count: 0,
      },
      source_identity: {
        institution_code: "0341",
        external_account_id: "12345-6",
        declared_currency: "BRL",
        document_institution: "0341",
        document_account_id: "12345-6",
        document_account_type: "CHECKING",
        document_currency: "BRL",
        statement_start_date: "2026-12-01",
        statement_end_date: "2026-12-15",
        ownership_proven: false,
      },
      authorization: {
        scope_boundary: "DATA_HUB_GOVERNED_STAGING_V1",
        reuses_pierre_certificate: false,
        reuses_wealth_d3_certificate: false,
        ownership_declaration_acknowledged: true,
        document_proves_ownership: false,
        confirmation_enabled: true,
        link_state: "DATA_HUB_LINK_ACTIVE",
        linked_canonical_account: {
          account_id: "acct-syn-1",
          name: "Conta Corrente Sintética",
          provider: "MANUAL",
          account_type: "CHECKING",
          currency_code: "BRL",
        },
        limits_notice: "Homologação sintética isolada; confirmação real permanece bloqueada no ambiente operacional.",
      },
      coverage: {
        state: "COMPLETE",
        gaps: [],
        baseline_compared: true,
        cross_account_fitid_collisions: 0,
        installment_grouping_inferred: false,
        auto_deduplication_applied: false,
        generative_ai_used: false,
      },
      summary: { NEW_ENTRY: 1, PROBABLE_DUPLICATE: 1 },
      items: [
        {
          row_number: 1, effect: "NEW_ENTRY", reason_code: "ELIGIBLE_NEW_ENTRY_PREVIEW", secondary_flags: [],
          identity_key: ["OFX", "0341", "12345-6", "FIT-201"], institution_code: "0341", external_account_id: "12345-6",
          fitid: "FIT-201", effective_date: "2026-12-06", competence_month: "2026-12", currency: "BRL",
          entry_type: "DEBIT", amount: "-120.50", description: "Mercado Sintético Confirmável",
          formula_injection_flagged: false, matched_reference: null, prior_comparison: null, row_fingerprint: "fp-syn-new-1",
        },
        {
          row_number: 2, effect: "PROBABLE_DUPLICATE", reason_code: "CROSS_PROVIDER_PROBABLE_DUPLICATE", secondary_flags: [],
          identity_key: ["OFX", "0341", "12345-6", "FIT-202"], institution_code: "0341", external_account_id: "12345-6",
          fitid: "FIT-202", effective_date: "2026-12-04", competence_month: "2026-12", currency: "BRL",
          entry_type: "DEBIT", amount: "-35.00", description: "Transporte Conflito Sintético",
          formula_injection_flagged: false, matched_reference: "transaction:tx-pierre-1",
          prior_comparison: { origin: "EXISTING_LEDGER", record_id: "tx-pierre-1", effective_date: "2026-12-04", amount: "-35.00", currency: "BRL" },
          row_fingerprint: "fp-syn-prob-2",
        },
      ],
      divergences: [],
      invalid_rows: [],
      decision_history: [],
      confirmation_readiness: {
        ready: false,
        runtime_confirmation_enabled: true,
        blocking_reasons: ["DATA_HUB_DECISIONS_INCOMPLETE"],
        unresolved_fingerprints: ["fp-syn-prob-2"],
        planned_admit_count: 1,
        planned_skip_count: 0,
        expected_revision: 1,
        preview_digest: digest,
      },
      confirmation_result: null,
      confirmation_contract: {
        enabled: true,
        status: "AWAITING_DECISIONS_OR_AUTHORIZATION",
        reason_code: "DATA_HUB_DECISIONS_INCOMPLETE",
        expected_revision: 1,
        expected_preview_digest: digest,
        requires_separate_authorization: true,
        financial_writes_performed: 0,
      },
    };
    runObj.divergences = [runObj.items[1]];
    globalThis.__dhActiveRun = runObj;
    return json(response, 201, runObj);
  }
  if (path === "/api/v1/governance/data-hub/runs/run-syn-0121/preview" && request.method === "GET") {
    return json(response, 200, globalThis.__dhActiveRun);
  }
  if (path === "/api/v1/governance/data-hub/runs/run-syn-0121/decisions" && request.method === "PUT") {
    const body = await readBody(request);
    const runObj = globalThis.__dhActiveRun;
    runObj.revision += 1;
    const dec = body.decisions[0];
    const rec = {
      decision_id: "dec-syn-1",
      run_revision: runObj.revision,
      preview_digest: runObj.preview_digest,
      matches_current_preview: true,
      row_fingerprint: dec.row_fingerprint,
      row_number: 2,
      effect_at_decision: "PROBABLE_DUPLICATE",
      action: dec.action,
      reason: dec.reason,
      actor_id: "syn-owner",
      decided_at: "2026-12-21T14:02:00Z",
    };
    runObj.items[1].active_decision = rec;
    runObj.decision_history = [...runObj.decision_history, rec];
    runObj.confirmation_readiness = {
      ready: true,
      runtime_confirmation_enabled: true,
      blocking_reasons: [],
      unresolved_fingerprints: [],
      planned_admit_count: dec.action === "ADMIT_NEW" ? 2 : 1,
      planned_skip_count: dec.action === "ADMIT_NEW" ? 0 : 1,
      expected_revision: runObj.revision,
      preview_digest: runObj.preview_digest,
    };
    return json(response, 200, runObj);
  }
  if (path === "/api/v1/governance/data-hub/runs/run-syn-0121/confirm" && request.method === "POST") {
    const body = await readBody(request);
    const runObj = globalThis.__dhActiveRun;
    runObj.run_state = "CONFIRMED";
    runObj.revision += 1;
    const result = {
      contract: "DATA_HUB_CONFIRMATION_RESULT.v1",
      run_id: runObj.run_id,
      state: "CONFIRMED",
      revision: runObj.revision,
      preview_digest: runObj.preview_digest,
      idempotency_key: body.idempotency_key,
      idempotent_replay: false,
      confirmed_at: "2026-12-21T14:05:00Z",
      canonical_account_id: "acct-syn-1",
      account_link_id: "link-syn-1",
      admitted_count: 2,
      skipped_count: 0,
      admitted_entries: [
        { row_number: 1, row_fingerprint: "fp-syn-new-1", entry_id: "entry-admit-1", amount: "-120.50", currency: "BRL", effective_date: "2026-12-06", fitid: "FIT-201" },
        { row_number: 2, row_fingerprint: "fp-syn-prob-2", entry_id: "entry-admit-2", amount: "-35.00", currency: "BRL", effective_date: "2026-12-04", fitid: "FIT-202" },
      ],
      skipped_items: [],
      financial_writes_performed: 2,
    };
    runObj.confirmation_result = result;
    runObj.confirmation_readiness.ready = false;
    runObj.confirmation_readiness.blocking_reasons = ["RUN_ALREADY_CONFIRMED"];
    return json(response, 200, result);
  }
  if (path === "/api/v1/governance/data-hub/reconciliation/proposals" && request.method === "GET") {
    const onlyAmbiguous = parsedUrl.searchParams.get("only_ambiguous") === "true";
    const allItems = [
      {
        proposal_id: "prop-syn-dup-000001",
        kind: "PROBABLE_DUPLICATE",
        requires_human_review: true,
        review_priority: "MEDIUM",
        automation_state: "REQUIRES_REVIEW",
        evidence_refs: ["pierre:pierre:tx-1", "staged:run-syn-0121:row:1"],
        evidence_items: [
          {
            ref: "pierre:pierre:tx-1",
            source_namespace: "PIERRE",
            authority: "CERTIFIED_PIERRE_LEDGER",
            in_certified_ledger: true,
            canonical_account_id: "acct-syn-1",
            canonical_account_name: "Conta Corrente Sintética",
            account_type: "CHECKING",
            institution_code: null,
            external_account_id: null,
            source_id: "tx-p-1",
            occurred_on: "2026-12-06",
            amount: "-120.50",
            currency: "BRL",
            description: "Supermercado Central",
            role: "ORDINARY",
            status: "POSTED",
            run_id: null,
          },
          {
            ref: "staged:run-syn-0121:row:1",
            source_namespace: "OFX",
            authority: "STAGED_PREVIEW_ONLY",
            in_certified_ledger: false,
            canonical_account_id: "acct-syn-1",
            canonical_account_name: "Conta Corrente Sintética",
            account_type: "CHECKING",
            institution_code: "0341",
            external_account_id: "12345-6",
            source_id: "FIT-201",
            occurred_on: "2026-12-06",
            amount: "-120.50",
            currency: "BRL",
            description: "Mercado Sintético Confirmável",
            role: "ORDINARY",
            status: "POSTED",
            run_id: "run-syn-0121",
          },
        ],
        reason_codes: ["SAME_ACCOUNT_DATE_AMOUNT_CURRENCY", "CROSS_SOURCE_ID_UNPROVEN", "DESCRIPTION_DIFFERS"],
        financial_writes: 0,
        financial_effects: null,
        certified_balance_delta: null,
        budget_delta: null,
        health_delta: null,
        decision: "REVIEW_REQUIRED",
      },
      {
        proposal_id: "prop-syn-card-00002",
        kind: "CARD_SETTLEMENT_CANDIDATE",
        requires_human_review: true,
        review_priority: "MEDIUM",
        automation_state: "REQUIRES_REVIEW",
        evidence_refs: ["pierre:pierre:tx-bill", "observed:obs-card-1"],
        evidence_items: [
          {
            ref: "pierre:pierre:tx-bill",
            source_namespace: "PIERRE",
            authority: "CERTIFIED_PIERRE_LEDGER",
            in_certified_ledger: true,
            canonical_account_id: "acct-syn-1",
            canonical_account_name: "Conta Corrente Sintética",
            account_type: "CHECKING",
            institution_code: null,
            external_account_id: null,
            source_id: "tx-bill-1",
            occurred_on: "2026-12-10",
            amount: "-500.00",
            currency: "BRL",
            description: "Pagamento fatura cartão",
            role: "CARD_PAYMENT",
            status: "POSTED",
            run_id: null,
          },
          {
            ref: "observed:obs-card-1",
            source_namespace: "OFX",
            authority: "OBSERVED_FROM_GOVERNED_DOCUMENT",
            in_certified_ledger: false,
            canonical_account_id: "acct-syn-card",
            canonical_account_name: "Cartão Sintético",
            account_type: "CREDIT_CARD",
            institution_code: "0260",
            external_account_id: "CARD-9999",
            source_id: "FIT-CARD-1",
            occurred_on: "2026-12-10",
            amount: "500.00",
            currency: "BRL",
            description: "Pagamento recebido fatura",
            role: "CARD_CREDIT",
            status: "POSTED",
            run_id: null,
          },
        ],
        reason_codes: ["OPPOSITE_SIGN_BANK_TO_CARD", "RELATION_UNPROVEN"],
        financial_writes: 0,
        financial_effects: null,
        certified_balance_delta: null,
        budget_delta: null,
        health_delta: null,
        decision: "REVIEW_REQUIRED",
      },
      {
        proposal_id: "prop-syn-auto-00003",
        kind: "SAME_SOURCE_REPEAT",
        requires_human_review: false,
        review_priority: "INFO",
        automation_state: "AUTO_CLASSIFIED_OBSERVATIONAL",
        evidence_refs: ["observed:obs-rep-1", "observed:obs-rep-2"],
        evidence_items: [
          {
            ref: "observed:obs-rep-1",
            source_namespace: "OFX",
            authority: "OBSERVED_FROM_GOVERNED_DOCUMENT",
            in_certified_ledger: false,
            canonical_account_id: "acct-syn-1",
            canonical_account_name: "Conta Corrente Sintética",
            account_type: "CHECKING",
            institution_code: "0341",
            external_account_id: "12345-6",
            source_id: "FIT-REP",
            occurred_on: "2026-12-03",
            amount: "-19.90",
            currency: "BRL",
            description: "Assinatura",
            role: "ORDINARY",
            status: "POSTED",
            run_id: null,
          },
        ],
        reason_codes: ["SAME_COMPOSITE_ID_AND_FACT"],
        financial_writes: 0,
        financial_effects: null,
        certified_balance_delta: null,
        budget_delta: null,
        health_delta: null,
        decision: "AUTO_OBSERVED",
      },
    ];
    const items = onlyAmbiguous ? allItems.filter((i) => i.requires_human_review) : allItems;
    return json(response, 200, {
      contract: "DATA_HUB_04_RECONCILIATION_PROPOSALS.v1",
      evaluated_at: "2026-12-31T16:30:00Z",
      scope: {
        canonical_account_id: parsedUrl.searchParams.get("canonical_account_id"),
        month: parsedUrl.searchParams.get("month"),
        run_id: parsedUrl.searchParams.get("run_id"),
        only_ambiguous: onlyAmbiguous,
        kind: null,
      },
      governance: {
        read_only: true,
        financial_writes: 0,
        financial_effects: null,
        in_certified_ledger_modified: false,
        used_by_budget_or_balance_engines: false,
        used_by_health_engine: false,
        data_hub_schema_pending: false,
        limits_notice: "Propostas exclusivamente em modo leitura. Nenhuma proposta altera o ledger certificado Pierre, saldos, orçamento ou Health.",
      },
      source_coverage: [
        {
          source_namespace: "PIERRE",
          authority: "CERTIFIED_PIERRE_LEDGER",
          in_certified_ledger: true,
          canonical_account_id: "acct-syn-1",
          canonical_account_name: "Conta Corrente Sintética",
          currency: "BRL",
          start_date: "2026-12-01",
          end_date: "2026-12-15",
          entry_count: 2,
          complete: true,
          coverage_state: "OBSERVED_COMPLETE",
        },
        {
          source_namespace: "OFX",
          authority: "OBSERVED_FROM_GOVERNED_DOCUMENT",
          in_certified_ledger: false,
          canonical_account_id: "acct-syn-1",
          canonical_account_name: "Conta Corrente Sintética",
          currency: "BRL",
          start_date: "2026-12-03",
          end_date: "2026-12-10",
          entry_count: 2,
          complete: false,
          coverage_state: "PARTIAL",
        },
      ],
      blocking_metrics: {
        naive_cross_source_comparisons: 12,
        blocked_cross_source_comparisons: 3,
        relationship_candidate_comparisons: 1,
        total_candidate_comparisons: 4,
        comparisons_saved_pct: 66.7,
      },
      attention_summary: {
        total_proposals: 3,
        requires_review_count: 2,
        auto_classified_count: 1,
        by_kind: {
          PROBABLE_DUPLICATE: 1,
          CARD_SETTLEMENT_CANDIDATE: 1,
          SAME_SOURCE_REPEAT: 1,
        },
      },
      items,
      total: items.length,
      limit: 100,
      offset: 0,
    });
  }
  if (path === "/api/v1/market/integrations/health" && request.method === "GET") {
    return json(response, 200, {
      as_of: "2026-12-21T14:00:00Z",
      persistent_cache_mode: "PROCESS_MEMORY_BOUNDED",
      semantic_policy_version: "data-hub-02.v1",
      summary: {
        total_sources: 4,
        fresh_count: 1,
        stale_count: 1,
        unavailable_count: 0,
        blocked_count: 0,
        on_demand_count: 2,
      },
      sources: [
        {
          source_id: "BCB_SGS",
          label: "Banco Central (SGS)",
          semantic_categories: ["MACRO_INDICATOR"],
          last_updated_at: "2026-12-21T12:00:00Z",
          freshness_state: "FRESH",
          availability_state: "AVAILABLE",
          coverage_summary: "5/5 séries oficiais atualizadas",
          quota: {
            locally_observed_used: 2,
            locally_observed_limit: 60,
            locally_observed_window_seconds: 3600,
            provider_reported_remaining: null,
            provider_reported_limit: null,
            provider_reported_reset_at: null,
            provider_reported_note: "API pública REST/JSON do Banco Central sem cabeçalho de franquia.",
          },
          retention: {
            rights_state: "AUTHORIZED_PUBLIC_OFFICIAL",
            persistence_allowed: true,
            persisted_entries: 5,
            notes: "Dados públicos oficiais do Banco Central do Brasil.",
          },
          circuit_state: "CLOSED",
          impediments: [],
          allowed_manual_action: {
            action: "REFRESH_BCB_SERIES",
            label: "Atualizar séries BCB",
            target_route: "/wealth/market",
            enabled: true,
          },
        },
        {
          source_id: "CVM_OPEN_DATA",
          label: "CVM Dados Abertos",
          semantic_categories: ["CORPORATE_EVENT", "ANNOUNCED_DIVIDEND"],
          last_updated_at: "2026-12-19T18:30:00Z",
          freshness_state: "STALE",
          availability_state: "PARTIAL",
          coverage_summary: "Conjuntos DFP/IPE/FCA expirados em memória",
          quota: {
            locally_observed_used: 3,
            locally_observed_limit: 30,
            locally_observed_window_seconds: 3600,
            provider_reported_remaining: null,
            provider_reported_limit: null,
            provider_reported_reset_at: null,
            provider_reported_note: "Portal de Dados Abertos da CVM sem cabeçalho de franquia.",
          },
          retention: {
            rights_state: "AUTHORIZED_PUBLIC_OFFICIAL",
            persistence_allowed: true,
            persisted_entries: 2,
            notes: "Dados abertos públicos da CVM.",
          },
          circuit_state: "CLOSED",
          impediments: ["Conjuntos CVM em cache expiraram; nova leitura sob demanda necessária."],
          allowed_manual_action: {
            action: "OPEN_MARKET_CVM",
            label: "Consultar eventos CVM",
            target_route: "/wealth/market",
            enabled: true,
          },
        },
        {
          source_id: "BRAPI",
          label: "brapi.dev (B3)",
          semantic_categories: ["ADJUSTED_QUOTE", "MARKET_OBSERVATION"],
          last_updated_at: null,
          freshness_state: "NOT_PROBED",
          availability_state: "ON_DEMAND",
          coverage_summary: "4 símbolos B3 admitidos (0 em memória fresca; credencial: MISSING)",
          quota: {
            locally_observed_used: 0,
            locally_observed_limit: 12,
            locally_observed_window_seconds: 86400,
            provider_reported_remaining: null,
            provider_reported_limit: null,
            provider_reported_reset_at: null,
            provider_reported_note: "Franquia real do fornecedor só é conhecida quando retornada em cabeçalhos oficiais.",
          },
          retention: {
            rights_state: "PENDING_TERMS_VERIFICATION",
            persistence_allowed: false,
            persisted_entries: 0,
            notes: "Retenção persistente bloqueada até verificação formal dos termos.",
          },
          circuit_state: "CLOSED",
          impediments: [
            "Credencial brapi ausente; apenas símbolos públicos de demonstração estão admitidos.",
            "Retenção persistente desativada até confirmação formal dos termos da brapi.dev.",
          ],
          allowed_manual_action: {
            action: "PROBE_BRAPI_CREDENTIAL",
            label: "Testar credencial brapi",
            target_route: "/settings",
            enabled: true,
          },
        },
        {
          source_id: "YFINANCE",
          label: "Yahoo Finance (Auxiliar)",
          semantic_categories: ["NOMINAL_QUOTE", "MARKET_OBSERVATION"],
          last_updated_at: null,
          freshness_state: "NOT_PROBED",
          availability_state: "AUXILIARY_ONLY",
          coverage_summary: "0 observações em memória temporária (sem persistência em disco)",
          quota: {
            locally_observed_used: 0,
            locally_observed_limit: 20,
            locally_observed_window_seconds: 3600,
            provider_reported_remaining: null,
            provider_reported_limit: null,
            provider_reported_reset_at: null,
            provider_reported_note: "Fonte não oficial sem contrato de quota.",
          },
          retention: {
            rights_state: "PROHIBITED_BY_POLICY",
            persistence_allowed: false,
            persisted_entries: 0,
            notes: "Persistência proibida por política.",
          },
          circuit_state: "CLOSED",
          impediments: [
            "Fonte auxiliar de mercado; nunca utilizada como autoridade patrimonial nem como fallback automático.",
          ],
          allowed_manual_action: null,
        },
      ],
    });
  }
  if (path === "/api/v1/monitor/rules") return json(response, 200, { rules: [] });
  if (path === "/api/v1/monitor/occurrences") return json(response, 200, []);
  return json(response, 404, { detail: "Synthetic endpoint unavailable" });
}).listen(38080, "127.0.0.1");
