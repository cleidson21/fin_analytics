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
