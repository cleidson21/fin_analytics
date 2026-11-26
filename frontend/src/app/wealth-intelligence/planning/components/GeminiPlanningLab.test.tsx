// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
vi.hoisted(() => vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1"));
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { APIRequestError } from "@/lib/api";
const api = vi.hoisted(() => ({ info: vi.fn(), generate: vi.fn(), latest: vi.fn() }));
vi.mock("@/lib/planning", () => ({ getGeminiLab: api.info, getLatestGeminiLab: api.latest, generateGeminiLab: api.generate }));
import { GeminiPlanningLab } from "./GeminiPlanningLab";
const result = { status: "APPROVED", validation: "VALIDATED", provider_id: "gemini", model_id: "models/gemini-3.5-flash-lite", output: { initial_wealth: "50000.00", monthly_contribution: "1000.00", hypothetical_final_wealth: "170000.00", explanation: ["Exemplo fictício aprovado."] }, sources: ["synthetic.planning.fixture-v1"], metrics: { input_tokens: 80, output_tokens: 120, provider_latency_ms: 100 } };
beforeEach(() => { api.latest.mockReset().mockRejectedValue(new APIRequestError(404, "/latest")); api.info.mockReset().mockResolvedValue({ enabled: true, model_id: result.model_id }); api.generate.mockReset().mockResolvedValue(result); });
afterEach(cleanup);
async function ready() { render(<GeminiPlanningLab />); return screen.findByRole("button", { name: "Gerar explicação com Gemini" }); }
async function execute() { const button = await ready(); fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(button); return button; }
describe("isolated Gemini synthetic lab", () => {
  it("hides disabled service", async () => { api.info.mockRejectedValue(new Error()); api.latest.mockRejectedValue(new APIRequestError(503, "/latest")); render(<GeminiPlanningLab />); await waitFor(() => expect(api.info).toHaveBeenCalled()); expect(screen.queryByText(/Laboratório Gemini —/)).toBeNull(); });
  it("keeps a consumed permit disabled after reload", async () => { api.info.mockResolvedValue({ enabled: true, used: true, model_id: result.model_id }); const button = await ready(); expect((button as HTMLButtonElement).disabled).toBe(true); expect(screen.getByText(/A tentativa desta sessão/)).toBeTruthy(); });
  it("requires consent and explains online fixed privacy boundary", async () => { const button = await ready(); expect((button as HTMLButtonElement).disabled).toBe(true); expect(screen.getByText(/API online/)).toBeTruthy(); expect(screen.getByText(/Nenhuma informação da sua carteira/)).toBeTruthy(); fireEvent.click(button); expect(api.generate).not.toHaveBeenCalled(); });
  it("renders approved model values sources metrics without personal result", async () => { await execute(); await screen.findByText(/Explicação gerada por Gemini/); expect(screen.getAllByText(/R\$ 170.000,00/).length).toBeGreaterThan(0); expect(screen.getByText(/Fontes: synthetic.planning/)).toBeTruthy(); expect(screen.queryByText("Explicar este resultado")).toBeNull(); expect(api.generate).toHaveBeenCalledOnce(); });
  it("blocks duplicates during and after request", async () => { let finish!: (value: unknown) => void; api.generate.mockReturnValue(new Promise(resolve => { finish = resolve; })); const button = await execute(); expect(screen.getByRole("status").textContent).toMatch(/Gerando/); fireEvent.click(button); expect(api.generate).toHaveBeenCalledOnce(); finish(result); await screen.findByText(/Explicação gerada por Gemini/); fireEvent.click(button); expect(api.generate).toHaveBeenCalledOnce(); });
  it.each(["EXPLANATION_REJECTED", "TIMEOUT", "QUOTA_EXHAUSTED", "AUDIT_UNAVAILABLE", "LAB_ALREADY_USED", "AUTHORIZATION_DENIED", "MODEL_UNAVAILABLE"])("safe error %s has no fallback", async code => { api.generate.mockRejectedValue(new APIRequestError(503, "/lab", code)); await execute(); await screen.findByRole("alert"); expect(screen.queryByText(/Explicação gerada por Gemini/)).toBeNull(); expect(api.generate).toHaveBeenCalledOnce(); });
  it("rejects fake response substituted for Gemini", async () => { api.generate.mockResolvedValue({ ...result, provider_id: "planning.fake" }); await execute(); await screen.findByRole("alert"); expect(screen.queryByText(/Exemplo fictício aprovado/)).toBeNull(); });
});
it("recovers after mount without generation or permit", async () => {
 api.info.mockRejectedValue(new Error()); api.latest.mockResolvedValue(result);
 render(<GeminiPlanningLab />);
 await screen.findByText("Explicação Gemini recuperada — dados fictícios — nenhuma nova geração realizada.");
 expect(api.generate).not.toHaveBeenCalled();
});
it("repeated retrieval uses only latest and handles expiry", async () => {
 api.latest.mockResolvedValueOnce(result).mockRejectedValueOnce(new APIRequestError(410, "/latest"));
 render(<GeminiPlanningLab />);
 await screen.findByText(/Explicação Gemini recuperada/);
 fireEvent.click(screen.getByRole("button", {name:"Consultar última explicação"}));
 await screen.findByText(/A explicação expirou/);
 expect(screen.queryByText("Exemplo fictício aprovado.")).toBeNull();
 expect(api.generate).not.toHaveBeenCalled();
});
it("identity remount removes previous response", async () => {
 api.latest.mockResolvedValueOnce(result).mockRejectedValue(new APIRequestError(404, "/latest"));
 const view=render(<GeminiPlanningLab key="one" />); await screen.findByText(/Explicação Gemini recuperada/);
 view.rerender(<GeminiPlanningLab key="two" />);
 await waitFor(()=>expect(api.latest).toHaveBeenCalledTimes(2));
 expect(screen.queryByText("Exemplo fictício aprovado.")).toBeNull();
});

it("removes displayed content at expiry without requesting generation", async () => {
 vi.useFakeTimers();
 try {
 api.latest.mockResolvedValue({...result,expires_at:new Date(Date.now()+10000).toISOString()});
 await act(async()=>{render(<GeminiPlanningLab />);});
 expect(screen.getByText(/Explicação Gemini recuperada/)).toBeTruthy();
 await act(async()=>{vi.advanceTimersByTime(11000);});
 expect(screen.queryByText("Exemplo fictício aprovado.")).toBeNull();
 expect(screen.getByText(/O prazo indicado/)).toBeTruthy();expect(api.latest).toHaveBeenCalledOnce();expect(api.generate).not.toHaveBeenCalled();
 } finally {vi.useRealTimers();}
});
it("cleans expiry listeners on identity change", async () => {
 api.latest.mockResolvedValueOnce({...result,expires_at:new Date(Date.now()+10000).toISOString()}).mockRejectedValue(new APIRequestError(404,"/latest"));
 const view=render(<GeminiPlanningLab key="old" />);await screen.findByText(/Explicação Gemini recuperada/);
 view.rerender(<GeminiPlanningLab key="new" />);await waitFor(()=>expect(api.latest).toHaveBeenCalledTimes(2));
 fireEvent(document,new Event("visibilitychange"));expect(screen.queryByText("Exemplo fictício aprovado.")).toBeNull();expect(api.generate).not.toHaveBeenCalled();
});

it("stops waiting and ignores a late approval even if the transport resolves after abort", async () => {
  let finish!: (value: unknown) => void;
  api.generate.mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const generate = await execute();
  const signal = api.generate.mock.calls[0][0] as AbortSignal;
  fireEvent.click(screen.getByRole("button", { name: "Parar de aguardar" }));
  expect(signal.aborted).toBe(true);
  expect(screen.getByRole("alert").textContent).toContain("parou de aguardar");
  await act(async () => finish(result));
  expect(screen.queryByText(/Explicação gerada por Gemini/)).toBeNull();
  expect((generate as HTMLButtonElement).disabled).toBe(true);
  expect(api.generate).toHaveBeenCalledOnce();
});
