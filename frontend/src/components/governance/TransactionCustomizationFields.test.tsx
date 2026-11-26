// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
const { TransactionCustomizationFields } = await import("./TransactionCustomizationFields");
const path = "/governance/transactions/pierre/synthetic";
const category = { provider: "pierre", name: "Alimentação" };
const catalog = [category, { ...category, provider: "PIERRE" }];
type TestFetch = (url: string, options: RequestInit) => Promise<Response>;
const initial = {
  revision: 4, custom_description: "Rótulo vigente", custom_category: category,
  effective_description: "Rótulo vigente", effective_category: "Alimentação",
  description_source: "USER_OVERRIDE" as const, category_source: "USER_OVERRIDE" as const,
};

beforeEach(() => localStorage.setItem("fin_token", "fake-test-token"));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear(); });

it("removes only the selected field and requires composite identity for homonyms", async () => {
  const fetchMock = vi.fn<TestFetch>(async () => new Response(JSON.stringify({
    customization: { ...initial, revision: 5, custom_description: null, effective_description: "Texto da fonte" },
  })));
  vi.stubGlobal("fetch", fetchMock);
  const refreshed = vi.fn();
  render(<TransactionCustomizationFields path={path} initial={initial} catalog={catalog} onSaved={refreshed} />);
  expect(screen.getByRole("option", { name: "Alimentação (pierre)" })).toBeTruthy();
  expect(screen.getByRole("option", { name: "Alimentação (PIERRE)" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Remover descrição" }));
  fireEvent.click(screen.getByRole("button", { name: "Salvar personalização" }));
  await waitFor(() => expect(refreshed).toHaveBeenCalledOnce());
  expect(fetchMock.mock.calls[0][0]).toBe(`https://example.test/api/v1${path}/customization`);
  expect(JSON.parse(String(fetchMock.mock.calls[0][1].body))).toEqual({ expected_revision: 4, custom_description: null });
  expect(screen.getByText("Personalização salva.")).toBeTruthy();
});

it("retains the draft on 409 and requires a deliberate retry after reviewing current data", async () => {
  const fetchMock = vi.fn<TestFetch>(async () => new Response(null, { status: 500 }));
  fetchMock.mockResolvedValueOnce(new Response("{}", { status: 409 }));
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ customization: { ...initial, revision: 5,
    custom_description: "Versão concorrente", effective_description: "Versão concorrente" } })));
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ customization: { ...initial, revision: 6,
    custom_description: "Meu rascunho", effective_description: "Meu rascunho" } })));
  vi.stubGlobal("fetch", fetchMock);
  const refreshed = vi.fn();
  render(<TransactionCustomizationFields path={path} initial={initial} catalog={catalog} onSaved={refreshed} />);
  const input = screen.getByRole("textbox", { name: "Descrição personalizada" }) as HTMLInputElement;
  const save = screen.getByRole("button", { name: "Salvar personalização" }) as HTMLButtonElement;
  fireEvent.change(input, { target: { value: "Meu rascunho" } });
  fireEvent.click(save);
  await screen.findByRole("alert");
  expect(input.value).toBe("Meu rascunho");
  expect(save.disabled).toBe(true);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "Consultar versão atual" }));
  await waitFor(() => expect(save.disabled).toBe(false));
  expect(input.value).toBe("Meu rascunho");
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(refreshed).not.toHaveBeenCalled();
  fireEvent.click(save);
  await waitFor(() => expect(refreshed).toHaveBeenCalledOnce());
  expect(JSON.parse(String(fetchMock.mock.calls[2][1].body))).toEqual({ expected_revision: 5, custom_description: "Meu rascunho" });
});

it("shows save progress and a Portuguese error without leaking the server response", async () => {
  let finish!: (response: Response) => void;
  const fetchMock = vi.fn<TestFetch>(() => new Promise((resolve) => { finish = resolve; }));
  vi.stubGlobal("fetch", fetchMock);
  const refreshed = vi.fn();
  render(<TransactionCustomizationFields path={path} initial={initial} catalog={catalog} onSaved={refreshed} />);
  const input = screen.getByRole("textbox", { name: "Descrição personalizada" }) as HTMLInputElement;
  fireEvent.change(input, { target: { value: "Meu rascunho" } });
  fireEvent.click(screen.getByRole("button", { name: "Salvar personalização" }));
  expect(screen.getByRole("button", { name: "Salvando personalização…" })).toBeTruthy();
  finish(new Response('{"detail":"internal SQL"}', { status: 500 }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Não foi possível salvar a personalização. Seu rascunho foi mantido.");
  expect(input.value).toBe("Meu rascunho");
  expect(refreshed).not.toHaveBeenCalled();
});
