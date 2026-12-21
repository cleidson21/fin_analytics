// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { LocalModelSelector } from "@/components/wealth-intelligence/LocalModelSelector";
import { DEFAULT_LOCAL_MODEL_ID } from "@/lib/localAiPreference";

describe("LocalModelSelector", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    cleanup();
  });

  it("defaults to qwen3.5:4b-q4_K_M and shows gate-closed status without enabling live inference", () => {
    render(<LocalModelSelector id="test-model-card" variant="card" inferenceAuthorized={false} />);

    const select = screen.getByLabelText("Modelo selecionado") as HTMLSelectElement;
    expect(select.value).toBe(DEFAULT_LOCAL_MODEL_ID);
    expect(screen.getByText(/Homologado · Padrão/i)).toBeTruthy();
    expect(screen.getByText(/Disponibilidade do modelo:/i)).toBeTruthy();
    expect(screen.getByText(/Autorização de execução:/i)).toBeTruthy();
    expect(screen.getByText(/Bloqueada \(gate R4 e auditoria durável pendentes\)/i)).toBeTruthy();
  });

  it("persists local model preference and warns about 8 GB VRAM offload when selecting 9B", () => {
    render(<LocalModelSelector id="test-model-card-9b" variant="card" inferenceAuthorized={false} />);

    const select = screen.getByLabelText("Modelo selecionado") as HTMLSelectElement;
    fireEvent.change(select, { target: { value: "qwen3.5:9b-q4_K_M" } });

    expect(select.value).toBe("qwen3.5:9b-q4_K_M");
    expect(window.localStorage.getItem("finanalytics_local_ai_model_preference")).toBe(
      "qwen3.5:9b-q4_K_M",
    );
    expect(screen.getByText(/Experimental · Limite VRAM/i)).toBeTruthy();
    expect(screen.getByRole("note").textContent).toMatch(/8 GB VRAM/i);
  });
});
