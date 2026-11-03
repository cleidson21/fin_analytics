// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
vi.hoisted(() => vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1"));
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { APIRequestError } from "@/lib/api";
const api = vi.hoisted(() => ({ info: vi.fn(), generate: vi.fn() }));
vi.mock("@/lib/planning", () => ({ getGeminiLab: api.info, generateGeminiLab: api.generate }));
import { GeminiPlanningLab } from "./GeminiPlanningLab";
const result = { status: "APPROVED", validation: "VALIDATED", provider_id: "gemini", model_id: "models/gemini-3.5-flash-lite", output: { initial_wealth: "50000.00", monthly_contribution: "1000.00", hypothetical_final_wealth: "170000.00", explanation: ["Exemplo fictício aprovado."] }, sources: ["synthetic.planning.fixture-v1"], metrics: { input_tokens: 80, output_tokens: 120, provider_latency_ms: 100 } };
beforeEach(() => { api.info.mockReset().mockResolvedValue({ enabled: true, model_id: result.model_id }); api.generate.mockReset().mockResolvedValue(result); });
afterEach(cleanup);
async function ready() { render(<GeminiPlanningLab />); return screen.findByRole("button", { name: "Gerar explicação com Gemini" }); }
async function execute() { const button = await ready(); fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(button); return button; }
describe("isolated Gemini synthetic lab", () => {
  it("hides disabled service", async () => { api.info.mockRejectedValue(new Error()); render(<GeminiPlanningLab />); await waitFor(() => expect(api.info).toHaveBeenCalled()); expect(screen.queryByText(/Laboratório Gemini —/)).toBeNull(); });
  it("keeps a consumed permit disabled after reload", async () => { api.info.mockResolvedValue({ enabled: true, used: true, model_id: result.model_id }); const button = await ready(); expect((button as HTMLButtonElement).disabled).toBe(true); expect(screen.getByText(/A tentativa desta sessão/)).toBeTruthy(); });
  it("requires consent and explains online fixed privacy boundary", async () => { const button = await ready(); expect((button as HTMLButtonElement).disabled).toBe(true); expect(screen.getByText(/API online/)).toBeTruthy(); expect(screen.getByText(/Nenhuma informação da sua carteira/)).toBeTruthy(); fireEvent.click(button); expect(api.generate).not.toHaveBeenCalled(); });
  it("renders approved model values sources metrics without personal result", async () => { await execute(); await screen.findByText(/Explicação gerada por Gemini/); expect(screen.getAllByText(/R\$ 170.000,00/).length).toBeGreaterThan(0); expect(screen.getByText(/Fontes: synthetic.planning/)).toBeTruthy(); expect(screen.queryByText("Explicar este resultado")).toBeNull(); expect(api.generate).toHaveBeenCalledOnce(); });
  it("blocks duplicates during and after request", async () => { let finish!: (value: unknown) => void; api.generate.mockReturnValue(new Promise(resolve => { finish = resolve; })); const button = await execute(); expect(screen.getByRole("status").textContent).toMatch(/Gerando/); fireEvent.click(button); expect(api.generate).toHaveBeenCalledOnce(); finish(result); await screen.findByText(/Explicação gerada por Gemini/); fireEvent.click(button); expect(api.generate).toHaveBeenCalledOnce(); });
  it.each(["EXPLANATION_REJECTED", "TIMEOUT", "QUOTA_EXHAUSTED", "AUDIT_UNAVAILABLE", "LAB_ALREADY_USED", "AUTHORIZATION_DENIED", "MODEL_UNAVAILABLE"])("safe error %s has no fallback", async code => { api.generate.mockRejectedValue(new APIRequestError(503, "/lab", code)); await execute(); await screen.findByRole("alert"); expect(screen.queryByText(/Explicação gerada por Gemini/)).toBeNull(); expect(api.generate).toHaveBeenCalledOnce(); });
  it("rejects fake response substituted for Gemini", async () => { api.generate.mockResolvedValue({ ...result, provider_id: "planning.fake" }); await execute(); await screen.findByRole("alert"); expect(screen.queryByText(/Exemplo fictício aprovado/)).toBeNull(); });
});
