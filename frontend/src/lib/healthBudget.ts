import type { GoalBudgetContext } from "./planning";

const HEALTH_ORIGIN = "http://127.0.0.1:8084";
const CONTEXT_PATH = "/api/v1/planning/goals/budget-context";
const LOCAL_ORIGINS = new Set(["http://127.0.0.1:3000", "http://localhost:3000"]);

export class HealthBudgetError extends Error {
  constructor(public readonly kind: "disabled" | "denied" | "expired" | "invalid" | "error") {
    super(`Health connection ${kind}`);
  }
}

export interface HealthBudgetSession {
  token: string;
  ownerId: string;
  expiresAt: number;
}

function claims(token: string) {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) throw new Error();
    const value = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    if (value.scope !== "health.goal_budget.read" || value.type !== "access"
        || typeof value.session_id !== "string" || !value.session_id
        || typeof value.sub !== "string" || !Number.isInteger(value.exp) || !Number.isInteger(value.iat)
        || value.exp <= value.iat || value.exp - value.iat > 900) throw new Error();
    return value as { sub: string; exp: number; iat: number; session_id: string };
  } catch { throw new HealthBudgetError("denied"); }
}

function checkSession(session: HealthBudgetSession) {
  const value = claims(session.token);
  if (value.sub !== session.ownerId) throw new HealthBudgetError("denied");
  if (Date.now() >= Math.min(session.expiresAt, value.exp * 1000)) throw new HealthBudgetError("expired");
}

async function healthFetch(path: string, signal: AbortSignal, options: RequestInit = {}, readBody = true) {
  if (typeof window === "undefined" || !LOCAL_ORIGINS.has(window.location.origin)) {
    throw new HealthBudgetError("disabled");
  }
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  const timeout = setTimeout(abort, 10000);
  try {
    const response = await fetch(HEALTH_ORIGIN + path, { ...options, signal: controller.signal,
      credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer" });
    const payload: unknown = response.ok && readBody ? await response.json() : null;
    return { ok: response.ok, status: response.status, payload,
      sessionId: response.headers.get("X-Health-Session") };
  } catch {
    if (signal.aborted) throw new DOMException("Inactive Health context", "AbortError");
    throw new HealthBudgetError("disabled");
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}

/** An unauthenticated 401 confirms availability. It never retrieves financial facts. */
export async function probeHealthBudget(asOfDate: string, signal: AbortSignal, session?: HealthBudgetSession) {
  if (session) checkSession(session);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(asOfDate)) throw new HealthBudgetError("invalid");
  const response = await healthFetch(CONTEXT_PATH + "?as_of_date=" + encodeURIComponent(asOfDate), signal, {}, false);
  if (response.status === 401) {
    if (session && response.sessionId !== claims(session.token).session_id) throw new HealthBudgetError("expired");
    return;
  }
  throw new HealthBudgetError(response.status === 403 ? "denied" : response.status === 503 ? "disabled" : "invalid");
}

export async function openHealthBudgetSession(identifier: string, password: string, ownerId: string,
                                              signal: AbortSignal): Promise<HealthBudgetSession> {
  const response = await healthFetch(CONTEXT_PATH + "/session", signal, { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: identifier, password }) });
  if (!response.ok) throw new HealthBudgetError([401, 403].includes(response.status) ? "denied" : "disabled");
  const payload = response.payload as { access_token?: unknown; refresh_token?: unknown;
    user?: { id?: unknown }; expires_in?: unknown } | null;
  if (payload === null || typeof payload !== "object") throw new HealthBudgetError("invalid");
  if (typeof payload.access_token !== "string" || payload.refresh_token !== "" || payload.user?.id !== ownerId
      || typeof payload.expires_in !== "number" || !Number.isInteger(payload.expires_in)
      || payload.expires_in <= 0 || payload.expires_in > 900) {
    throw new HealthBudgetError("denied");
  }
  const decoded = claims(payload.access_token);
  const session = { token: payload.access_token, ownerId,
    expiresAt: Math.min(Date.now() + payload.expires_in * 1000, decoded.exp * 1000) };
  checkSession(session);
  return session;
}

export async function readHealthBudget(session: HealthBudgetSession, asOfDate: string,
                                       signal: AbortSignal): Promise<GoalBudgetContext> {
  checkSession(session);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(asOfDate)) throw new HealthBudgetError("invalid");
  const response = await healthFetch(CONTEXT_PATH + "?as_of_date=" + encodeURIComponent(asOfDate), signal,
    { headers: { Authorization: "Bearer " + session.token } });
  if (!response.ok) throw new HealthBudgetError(response.status === 401 ? "expired" : response.status === 403 ? "denied" : "disabled");
  checkSession(session);
  const value = response.payload as GoalBudgetContext;
  if (!value || typeof value !== "object") throw new HealthBudgetError("invalid");
  if (value.reference_type !== "HEALTH_SAVINGS_AMOUNT" || value.source !== "FINANCIAL_HEALTH"
      || value.semantic_type !== "DERIVED" || value.scope !== "CONSOLIDATED_HEALTH" || value.currency !== "BRL"
      || value.as_of_date !== asOfDate || value.reference_period !== asOfDate.slice(0, 7)
      || typeof value.source_as_of_date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value.source_as_of_date)
      || value.source_as_of_date.slice(0, 7) !== value.reference_period
      || (value.value !== null && (typeof value.value !== "string" || !/^\d+\.\d{2}$/.test(value.value)))
      || typeof value.eligible !== "boolean" || typeof value.availability !== "string"
      || (value.freshness !== null && typeof value.freshness !== "string")
      || (value.ineligibility_reason !== null && typeof value.ineligibility_reason !== "string")
      || (value.ineligibility_reason === "INVALID_AMOUNT" && value.value !== null)) throw new HealthBudgetError("invalid");
  return value;
}

export function canCopyHealthBudget(reference: GoalBudgetContext, asOfDate: string) {
  const today = new Date();
  const month = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}`;
  const [year, number] = reference.reference_period.split("-").map(Number);
  const endOfMonth = `${reference.reference_period}-${new Date(year, number, 0).getDate()}`;
  return reference.eligible && reference.value !== null && /^\d+\.\d{2}$/.test(reference.value)
    && reference.as_of_date === asOfDate && reference.reference_period === asOfDate.slice(0, 7)
    && reference.reference_period < month && reference.freshness === "CLOSED_PERIOD"
    && reference.source_as_of_date === endOfMonth
    && reference.availability === "SUGGESTED_REFERENCE" && reference.ineligibility_reason === null;
}
