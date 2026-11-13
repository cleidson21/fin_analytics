// @vitest-environment jsdom
// @vitest-environment-options {"url":"http://127.0.0.1:3000"}
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { canCopyHealthBudget, openHealthBudgetSession, probeHealthBudget, readHealthBudget } from "./healthBudget";
import type { GoalBudgetContext } from "./planning";

const request = vi.fn();
const signal = () => new AbortController().signal;
function token(changes: Record<string, unknown> = {}) {
  const now = Math.floor(Date.now() / 1000);
  return "header." + btoa(JSON.stringify({ sub: "owner", type: "access", scope: "health.goal_budget.read",
    session_id: "synthetic-window", iat: now, exp: now + 60, ...changes })) + ".synthetic-signature";
}
const session = (value = token()) => ({ token: value, ownerId: "owner", expiresAt: Date.now() + 60000 });
const reference: GoalBudgetContext = {
  reference_type: "HEALTH_SAVINGS_AMOUNT", value: "150.00", currency: "BRL", as_of_date: "2026-10-28",
  reference_period: "2026-10", source_as_of_date: "2026-10-31", source: "FINANCIAL_HEALTH",
  semantic_type: "DERIVED", scope: "CONSOLIDATED_HEALTH", availability: "SUGGESTED_REFERENCE",
  freshness: "CLOSED_PERIOD", eligible: true, ineligibility_reason: null,
};
const response = (status: number, payload: unknown = null) => ({ status, ok: status >= 200 && status < 300,
  headers: new Headers({ "X-Health-Session": "synthetic-window" }),
  json: vi.fn().mockResolvedValue(payload) });
beforeEach(() => { request.mockReset(); vi.stubGlobal("fetch", request); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); vi.useRealTimers(); });

describe("fixed dedicated Health browser transport", () => {
  it("probes without credentials, Authorization, JSON parsing, redirect or cache", async () => {
    const reply = response(401); request.mockResolvedValue(reply);
    await probeHealthBudget("2026-10-28", signal());
    expect(request).toHaveBeenCalledWith("http://127.0.0.1:8084/api/v1/planning/goals/budget-context?as_of_date=2026-10-28",
      expect.objectContaining({ credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer" }));
    expect(request.mock.calls[0][1].headers).toBeUndefined();
    expect(reply.json).not.toHaveBeenCalled();
  });
  it.each([403, 503, 200, 404])("rejects probe status %s without retry", async status => {
    request.mockResolvedValue(response(status));
    await expect(probeHealthBudget("2026-10-28", signal())).rejects.toThrow();
    expect(request).toHaveBeenCalledTimes(1);
  });
  it("discards the token of a previous dedicated window without an authenticated read", async () => {
    const reply = response(401);
    reply.headers.set("X-Health-Session", "new-window");
    request.mockResolvedValue(reply);
    await expect(probeHealthBudget("2026-10-28", signal(), session())).rejects.toMatchObject({ kind: "expired" });
    expect(request.mock.calls[0][1].headers).toBeUndefined();
  });
  it("accepts only the matching availability marker while connected", async () => {
    request.mockResolvedValue(response(401));
    await probeHealthBudget("2026-10-28", signal(), session());
    const missing = response(401); missing.headers.delete("X-Health-Session");
    request.mockResolvedValue(missing);
    await expect(probeHealthBudget("2026-10-28", signal(), session())).rejects.toMatchObject({ kind: "expired" });
  });
  it("rejects malformed date injection before fetch", async () => {
    await expect(probeHealthBudget("2026-10-28&url=https://evil.example", signal())).rejects.toThrow();
    expect(request).not.toHaveBeenCalled();
  });
  it("refuses a page outside the existing local origin allowlist", async () => {
    vi.stubGlobal("window", { location: { origin: "https://untrusted.example" } });
    await expect(probeHealthBudget("2026-10-28", signal())).rejects.toMatchObject({ kind: "disabled" });
    expect(request).not.toHaveBeenCalled();
  });
  it("times out a silent local connection without retry", async () => {
    vi.useFakeTimers();
    request.mockImplementation((_url, options) => new Promise((_resolve, reject) =>
      options.signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))));
    const pending = expect(probeHealthBudget("2026-10-28", signal())).rejects.toMatchObject({ kind: "disabled" });
    await vi.advanceTimersByTimeAsync(10000);
    await pending;
    expect(request).toHaveBeenCalledTimes(1);
  });
  it("uses only the password endpoint and keeps the scoped session outside browser storage", async () => {
    const save = vi.spyOn(Storage.prototype, "setItem");
    const access = token();
    request.mockResolvedValue(response(200, { access_token: access, refresh_token: "", expires_in: 60, user: { id: "owner" } }));
    const current = await openHealthBudgetSession("synthetic@example.test", "SyntheticOnly!", "owner", signal());
    expect(current.token).toBe(access);
    expect(request.mock.calls[0][0]).toBe("http://127.0.0.1:8084/api/v1/planning/goals/budget-context/session");
    expect(request.mock.calls[0][1]).toMatchObject({ method: "POST", headers: { "Content-Type": "application/json" } });
    expect(save).not.toHaveBeenCalled();
  });
  it.each([
    { refresh_token: "forbidden" }, { expires_in: 901 }, { user: { id: "other" } }, { access_token: "invalid" },
  ])("rejects inconsistent login response %j", async changes => {
    request.mockResolvedValue(response(200, { access_token: token(), refresh_token: "", expires_in: 60,
      user: { id: "owner" }, ...changes }));
    await expect(openHealthBudgetSession("synthetic", "password", "owner", signal())).rejects.toThrow();
  });
  it.each([{ scope: undefined }, { scope: "read" }, { session_id: undefined }, { sub: "other" },
    { type: "refresh" }, { exp: 1 }, { iat: 1, exp: 1000 }])(
    "never forwards a conventional, foreign or invalid scoped token %j", async changes => {
      await expect(readHealthBudget(session(token(changes)), reference.as_of_date, signal())).rejects.toThrow();
      expect(request).not.toHaveBeenCalled();
    });
  it("reads only the requested context with the Health bearer", async () => {
    const current = session(); request.mockResolvedValue(response(200, reference));
    expect(await readHealthBudget(current, reference.as_of_date, signal())).toEqual(reference);
    expect(request.mock.calls[0][1].headers).toEqual({ Authorization: "Bearer " + current.token });
  });
  it.each([401, 403, 503])("controls context status %s", async status => {
    request.mockResolvedValue(response(status));
    await expect(readHealthBudget(session(), reference.as_of_date, signal())).rejects.toThrow();
  });
  it.each([{ as_of_date: "2026-09-28" }, { source: "OTHER" }, { reference_type: "OTHER" },
    { value: -1 }, { value: "150.00", ineligibility_reason: "INVALID_AMOUNT" }])(
    "rejects incompatible response %j", async changes => {
      request.mockResolvedValue(response(200, { ...reference, ...changes }));
      await expect(readHealthBudget(session(), reference.as_of_date, signal())).rejects.toThrow();
    });
  it("preserves unavailable null and legitimate zero independently", async () => {
    const absent = { ...reference, value: null, freshness: null, eligible: false,
      availability: "INCOMPLETE_OR_UNAVAILABLE", ineligibility_reason: "INVALID_AMOUNT" };
    request.mockResolvedValueOnce(response(200, absent)).mockResolvedValueOnce(response(200, { ...reference, value: "0.00" }));
    expect((await readHealthBudget(session(), reference.as_of_date, signal())).value).toBeNull();
    expect(canCopyHealthBudget(absent, reference.as_of_date)).toBe(false);
    const zero = await readHealthBudget(session(), reference.as_of_date, signal());
    expect(zero.value).toBe("0.00");
    vi.useFakeTimers(); vi.setSystemTime(new Date(2026, 10, 12));
    expect(canCopyHealthBudget(zero, reference.as_of_date)).toBe(true);
    expect(canCopyHealthBudget({ ...zero, freshness: "PARTIAL_PERIOD" }, reference.as_of_date)).toBe(false);
    expect(canCopyHealthBudget(zero, "2026-09-28")).toBe(false);
  });
  it("controls network failure without retries", async () => {
    request.mockRejectedValue(new TypeError("private network error"));
    await expect(probeHealthBudget("2026-10-28", signal())).rejects.toMatchObject({ kind: "disabled" });
    expect(request).toHaveBeenCalledTimes(1);
  });
  it("aborts stale requests", async () => {
    request.mockImplementation((_url, options) => new Promise((_resolve, reject) =>
      options.signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))));
    const control = new AbortController();
    const pending = probeHealthBudget("2026-10-28", control.signal);
    control.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  });
});
