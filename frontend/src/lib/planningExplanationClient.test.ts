// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from "vitest";

vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
const { explainPlanningProjection } = await import("./planning");
const { APIRequestError } = await import("./api");

beforeEach(() => { localStorage.setItem("fin_token", "synthetic-session"); });
afterEach(() => { localStorage.clear(); vi.unstubAllGlobals(); });

it("uses the shared auth boundary and sends only the reference/action", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "APPROVED" })));
  vi.stubGlobal("fetch", fetcher);
  await explainPlanningProjection("x".repeat(43));
  const [url, options] = fetcher.mock.calls[0];
  expect(url).toBe("https://example.test/api/v1/planning/projection/explanation");
  expect(options.headers.Authorization).toBe("Bearer synthetic-session");
  expect(JSON.parse(options.body)).toEqual({ reference: "x".repeat(43), explanation_requested: true });
  expect(options.cache).toBe("no-store");
});

it.each(["DEMO_DISABLED", "AUDIT_UNAVAILABLE", "REFERENCE_EXPIRED", "REFERENCE_OWNER_MISMATCH", "EXPLANATION_REJECTED"])("preserves allowlisted safe error %s", async code => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: { code, private_message: "sensitive-canary" } }), { status: 503 })));
  try { await explainPlanningProjection("x".repeat(43)); throw new Error("Expected refusal"); }
  catch (error) {
    expect(error).toBeInstanceOf(APIRequestError);
    expect((error as InstanceType<typeof APIRequestError>).code).toBe(code);
    expect(JSON.stringify(error)).not.toContain("sensitive-canary");
  }
});

it("does not retain unknown arbitrary server error content", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: { code: "sensitive-canary" } }), { status: 500 })));
  await expect(explainPlanningProjection("x".repeat(43))).rejects.toMatchObject({ status: 500, code: undefined });
});

it("keeps a replacement session when an obsolete request returns 401", async () => {
  let resolve!: (response: Response) => void;
  vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(r => { resolve = r; })));
  const controller = new AbortController();
  const promise = explainPlanningProjection("x".repeat(43), controller.signal);
  controller.abort(); localStorage.setItem("fin_token", "replacement-session");
  resolve(new Response("{}", { status: 401 }));
  await expect(promise).rejects.toMatchObject({ name: "AbortError" });
  expect(localStorage.getItem("fin_token")).toBe("replacement-session");
});
