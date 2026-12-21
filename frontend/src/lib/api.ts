import { resetServerAiAuthorization } from "@/lib/localAiPreference";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL;

if (!API_BASE_URL) {
  throw new Error("Falta configurar a variável NEXT_PUBLIC_API_URL no .env.local");
}

export class AuthError extends Error {
  constructor() {
    super("Autenticação necessária");
    this.name = "AuthError";
  }
}

export class APIRequestError extends Error {
  constructor(
    public readonly status: number,
    public readonly endpoint: string,
    public readonly code?: string,
  ) {
    super(`API request failed with status ${status}`);
    this.name = "APIRequestError";
  }
}

export async function requestFromAPI<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("fin_token") : null;
  const authHeaders: Record<string, string> = {};
  if (token) {
    authHeaders["Authorization"] = `Bearer ${token}`;
  }

  const isFormData = options.body instanceof FormData;
  const defaultHeaders: Record<string, string> = {};
  if (!isFormData) {
    defaultHeaders["Content-Type"] = "application/json";
  }

  const finalHeaders: Record<string, string> = {
    ...defaultHeaders,
    ...authHeaders,
  };
  if (options.headers) {
    const extraHeaders = options.headers as Record<string, string>;
    for (const [key, value] of Object.entries(extraHeaders)) {
      if (value !== undefined) finalHeaders[key] = value;
    }
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: finalHeaders,
    cache: "no-store",
  });

  // Any obsolete request, including one without AbortSignal, must not clear a
  // replacement session when its old token receives a delayed 401.
  if (options.signal?.aborted || (typeof window !== "undefined" && localStorage.getItem("fin_token") !== token)) {
    throw new DOMException("Request belongs to an inactive session", "AbortError");
  }

  if (response.status === 401) {
    resetServerAiAuthorization();
    if (typeof window !== "undefined") {
      localStorage.removeItem("fin_token");
      localStorage.removeItem("fin_user");
      window.location.href = "/login";
    }
    throw new AuthError();
  }

  if (!response.ok) {
    // Only public technical codes; never retain arbitrary server error payloads.
    let code: string | undefined;
    try {
      const payload = await response.json();
      const candidate: unknown = payload?.detail?.code;
      const previewCodes = ["PORTFOLIO_PREVIEW_INVALID_REQUEST", "PORTFOLIO_PREVIEW_FORBIDDEN",
        "PORTFOLIO_PREVIEW_NO_DATA", "PORTFOLIO_PREVIEW_NO_ELIGIBLE_AS_OF",
        "PORTFOLIO_PREVIEW_UNAVAILABLE", "PORTFOLIO_PREVIEW_READ_FAILED"];
      if (typeof candidate === "string" && (previewCodes.includes(candidate) || ["INCOMPATIBLE_CURRENCY", "INSTALLMENTS_SCOPE_UNCERTIFIED"].includes(candidate))) code = candidate;
      if (typeof candidate === "string" && ["PATRIMONIAL_REVISION_CONFLICT", "PATRIMONIAL_COVERAGE_INCOMPLETE", "MYPROFIT_MONTH_NOT_AVAILABLE", "BEFORE_COMPONENT_START"].includes(candidate)) code = candidate;
      if (candidate === "WATCHLIST_SCHEMA_PENDING") code = candidate;
      if (candidate === "MONITOR_SCHEMA_PENDING") code = candidate;
      if (
        typeof candidate === "string" &&
        [
          "EVOLUTION_REVISION_SCHEMA_PENDING",
          "EVOLUTION_REVIEW_STALE_OR_UNACKNOWLEDGED",
          "EVOLUTION_REVIEW_INELIGIBLE_OR_STALE",
          "EVOLUTION_REVIEW_INCOMPLETE",
          "MYPROFIT_DESTINATION_CONFLICT",
          "WEALTH_SCOPE_UNAVAILABLE",
          "MONITOR_PIERRE_SCOPE_UNAVAILABLE",
          "MONITOR_EVALUATOR_UNAVAILABLE",
          "BRIEFING_RUNS_SCHEMA_PENDING",
          "BRIEFING_RUN_OVERLAP_BLOCKED",
          "BRIEFING_IDEMPOTENCY_CONFLICT",
          "BRIEFING_RUN_NOT_FOUND",
          "BRIEFING_RUN_STILL_ACTIVE",
          "BRIEFING_RUN_NOT_RUNNING",
          "BRIEFING_RUN_STATE_CONFLICT",
          "BRIEFING_RECOVERY_ACK_REQUIRED",
          "BRIEFING_RECOVERY_REASON_INVALID",
          "BRIEFING_LOCK_CONTENTION",
          "BRIEFING_LOCK_PERMISSION_DENIED",
          "BRIEFING_LOCK_FILESYSTEM_ERROR",
          "BRIEFING_LOCK_MECHANISM_UNAVAILABLE",
          "INTELLIGENCE_BANKING_SCOPE_DENIED",
          "INTELLIGENCE_WEALTH_SCOPE_DENIED",
          "INTELLIGENCE_DOMAIN_SCOPE_DENIED",
          "AI_LOCAL_EXECUTION_GATED",
          "TOOL_DENIED",
          "D7_SCHEMA_PENDING",
          "D7_OWNER_MISMATCH",
          "D7_FILE_SIZE_INVALID",
          "D7_EXPORT_SCOPE_REQUIRED",
          "D7_PRESENTATION_CURRENCY_INVALID",
          "D7_EVOLUTION_ONLY",
          "D7_FILE_HASH_MISMATCH",
          "D7_DECLARED_SCOPE_MISMATCH",
          "D7_STAGING_INCOMPLETE",
          "D7_DOCUMENT_PARSE_INVALID",
          "D7_DOCUMENT_COVERAGE_INCOMPLETE",
          "D7_DOCUMENT_IDENTITY_OR_CURRENCY_INVALID",
          "D7_STAGING_IDENTITY_MISMATCH",
          "D7_STAGING_LINE_MISMATCH",
          "D7_STAGING_VALUES_MISMATCH",
          "D7_RUN_NOT_REVIEWABLE",
          "D7_ACTIVE_ORIGIN_NOT_FOUND",
          "D7_ACTIVE_ORIGIN_MISMATCH",
          "D7_UNCONFIRMED_RUN_HAS_FINANCIAL_ROWS",
          "D7_BINDING_ALREADY_DIFFERENT",
          "D7_EVIDENCE_PREVIEW_STALE",
          "D7_RUN_NOT_AWAITING_REVIEW",
          "D7_REASON_REQUIRED",
          "D7_COMPLETE_UNIVERSE_REQUIRED",
          "D7_ACTIVE_ORIGIN_AMBIGUOUS",
          "D7_ALREADY_CONFIRMED_DIFFERENTLY",
          "D7_BASELINE_PREVIEW_STALE",
          "D7_EXPLICIT_ACK_REQUIRED",
        ].includes(candidate)
      ) {
        code = candidate;
      }
      if (typeof candidate === "string" && ["COMPARISON_DISABLED", "COMPARISON_FIXTURE_UNAVAILABLE", "COMPARISON_UNAVAILABLE", "LAB_RESPONSE_NOT_FOUND", "LAB_RESPONSE_EXPIRED", "LAB_RESPONSE_INVALID", "LAB_DISABLED", "LAB_UNAVAILABLE", "LAB_ALREADY_USED", "CONSENT_REQUIRED", "TIMEOUT", "RATE_LIMITED", "QUOTA_EXHAUSTED", "MODEL_UNAVAILABLE", "PROVIDER_OVERLOADED", "PROVIDER_UNAVAILABLE", "DEMO_DISABLED", "AUDIT_UNAVAILABLE", "REFERENCE_NOT_FOUND", "REFERENCE_INVALID", "REFERENCE_EXPIRED", "REFERENCE_OWNER_MISMATCH", "AUTHORIZATION_DENIED", "EXPLANATION_REJECTED", "EXPLANATION_UNAVAILABLE"].includes(candidate)) code = candidate;
    } catch { /* Status-only errors remain supported. */ }
    throw new APIRequestError(response.status, endpoint, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function fetchFromAPI<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T | null> {
  try {
    return await requestFromAPI<T>(endpoint, options);
  } catch (error) {
    if (error instanceof AuthError) {
      throw error; // Let the caller handle 401
    }
    console.error(`[API FETCH ERROR] Falha ao aceder a ${endpoint}:`, error);
    return null;
  }
}
