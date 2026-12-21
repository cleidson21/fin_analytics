import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

it("does not clear a replacement login when an old request receives a delayed 401", async () => {
  process.env.NEXT_PUBLIC_API_URL = "http://127.0.0.1:38080/api/v1";
  const storage = new Map([["fin_token", "old-token"], ["fin_user", "new-owner"]]);
  const localStorage = {
    getItem: (key: string) => storage.get(key) ?? null,
    removeItem: (key: string) => storage.delete(key),
  };
  vi.stubGlobal("window", { location: { href: "/" } });
  vi.stubGlobal("localStorage", localStorage);
  let finish!: (response: Response) => void;
  vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(resolve => { finish = resolve; })));
  const { requestFromAPI } = await import("./api");
  const pending = requestFromAPI("/operations/status");
  storage.set("fin_token", "new-token");
  finish(new Response(null, { status: 401 }));
  await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  expect(storage.get("fin_token")).toBe("new-token");
  expect(storage.get("fin_user")).toBe("new-owner");
});

it("preserves EVOLUTION_REVISION_SCHEMA_PENDING structured error code on 409 for clear user guidance", async () => {
  process.env.NEXT_PUBLIC_API_URL = "http://127.0.0.1:38080/api/v1";
  const storage = new Map([["fin_token", "valid-token"]]);
  vi.stubGlobal("window", { location: { href: "/" } });
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => storage.get(key) ?? null,
    removeItem: (key: string) => storage.delete(key),
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      new Response(
        JSON.stringify({ detail: { code: "EVOLUTION_REVISION_SCHEMA_PENDING" } }),
        { status: 409, headers: { "Content-Type": "application/json" } },
      ),
    ),
  );
  const { requestFromAPI, APIRequestError } = await import("./api");
  const { translateEvolutionReviewError } = await import("./importGovernance");

  let caught: unknown;
  try {
    await requestFromAPI("/governance/imports/run-1/confirm", { method: "POST" });
  } catch (err) {
    caught = err;
  }
  expect(caught).toBeInstanceOf(APIRequestError);
  expect((caught as InstanceType<typeof APIRequestError>).code).toBe(
    "EVOLUTION_REVISION_SCHEMA_PENDING",
  );
  const translated = translateEvolutionReviewError(caught);
  expect(translated.code).toBe("EVOLUTION_REVISION_SCHEMA_PENDING");
  expect(translated.invalidatePreview).toBe(false);
  expect(translated.message).toContain("migration de revisões");
  expect(translated.message).not.toContain("API request failed");
});
