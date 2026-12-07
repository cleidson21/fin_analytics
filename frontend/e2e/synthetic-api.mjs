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
  response.writeHead(status, { "Content-Type": "application/json", "Access-Control-Allow-Origin": "http://127.0.0.1:3100",
    "Access-Control-Allow-Headers": "Authorization, Content-Type", "Access-Control-Allow-Methods": "GET, POST, OPTIONS" });
  response.end(JSON.stringify(body));
};
const readBody = async (request) => {
  let value = "";
  for await (const chunk of request) {
    value += chunk;
    if (value.length > 2048) throw new Error("body too large");
  }
  return JSON.parse(value || "{}");
};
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
  const path = new URL(request.url, "http://127.0.0.1:38080").pathname;
  if (path === "/api/v1/watchlist") return json(response, 200, [{ market: "B3", symbol: "SYNTH4" }]);
  if (path === "/api/v1/market/catalog") return json(response, 200, [
    { market: "B3", symbol: "PETR4", source: "BRAPI_DEMO" },
    { market: "B3", symbol: "WEGE3", source: "BRAPI_AUTHENTICATED" },
  ]);
  if (path === "/api/v1/market/indicators") return json(response, 200, []);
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
    observed_event_count: 1, excluded_future_dated_count: 0,
    coverage: "SYNTHETIC_ONLY", limitations: ["CURRENCY_UNVERIFIED"],
    monthly: [{ month: "2026-11", event_count: 1, amount: null, currency: null,
      coverage: "SYNTHETIC_ONLY", reason: "CURRENCY_UNVERIFIED" }],
    recorded_myprofit: { state: "PARTIAL", included_count: 0, excluded_unverified_count: 1,
      excluded_future_count: 0, observed_count: 1, amount_basis: "RECEIVED_UNSPECIFIED_GROSS_OR_NET",
      coverage: "SYNTHETIC_ONLY", totals_by_currency_and_type: [] },
    events: [{ id: "synthetic-event", payment_date: "2026-11-01", asset_id: "synthetic-asset",
      ticker: "SYNTH4", asset_class: "STOCK", event_type: "DIVIDENDO",
      recorded_amount: "1.25", currency: null, amount_basis: "UNSPECIFIED",
      source: "SYNTHETIC", run_id: "synthetic-run" }],
  });
  if (path === "/api/v1/investments/desired-allocation") return json(response, 200, {
    state: "PENDING_MIGRATION", revision: 0, classes: [], recognized_classes: ["STOCK", "FIXED_INCOME"],
  });
  if (path === "/api/v1/investments/desired-allocation/revisions") return json(response, 200, {
    state: "PENDING_MIGRATION", revisions: [],
  });
  if (path === "/api/v1/monitor/rules") return json(response, 200, { rules: [] });
  if (path === "/api/v1/monitor/occurrences") return json(response, 200, []);
  if (path === "/api/v1/budget/monthly/categories") return json(response, 200, []);
  return json(response, 404, { detail: "Synthetic endpoint unavailable" });
}).listen(38080, "127.0.0.1");
