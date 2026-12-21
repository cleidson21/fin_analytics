// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const requestLedgerMock = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return vi.fn();
});

import { APIRequestError } from "@/lib/api";
import { EvolutionRegularizationD7Panel } from "./EvolutionRegularizationD7Panel";

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: (...args: unknown[]) => requestLedgerMock(...args),
}));

function build52CompetencePreview(changedCount = 7) {
  const effects = Array.from({ length: 52 }, (_, idx) => {
    const year = 2022 + Math.floor(idx / 12);
    const month = String((idx % 12) + 1).padStart(2, "0");
    const ref = `${year}-${month}`;
    const changed = idx >= 52 - changedCount;
    return {
      reference_month: ref,
      changed_fields: changed ? ["patrimonio", "proventos", "pct_mensal"] : [],
      before: { patrimonio: "180000.00", proventos: "520.00", pct_mensal: "1.10" },
      after: {
        patrimonio: changed ? "184500.00" : "180000.00",
        proventos: changed ? "540.00" : "520.00",
        pct_mensal: changed ? "1.35" : "1.10",
      },
    };
  });
  return {
    run_id: "syn-run-d7",
    account_id: "acc-1",
    export_scope: { value: "Carteira Principal", authority: "USER_DECLARED" },
    presentation_currency: { value: "BRL", authority: "OBSERVED_FROM_FILE" },
    independently_recalculated_sha256: "a".repeat(64),
    source_rows: 52,
    changed_months: changedCount,
    digest: "d".repeat(64),
    effects,
  };
}

describe("EvolutionRegularizationD7Panel", () => {
  beforeEach(() => {
    requestLedgerMock.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it("validates missing scope without assuming defaults, renders 52 competences with 7 changed in default view, and confirms explicitly", async () => {
    const previewPayload = build52CompetencePreview(7);
    requestLedgerMock.mockResolvedValueOnce(previewPayload).mockResolvedValueOnce({
      transition_id: "d7-trans-001",
      already_confirmed: false,
    });

    render(
      <EvolutionRegularizationD7Panel
        runId="syn-run-d7"
        runStatus="RUNNING"
        accountId="acc-1"
      />,
    );

    const previewBtn = screen.getByRole("button", { name: /analisar efeitos da nova base/i });

    // Clicking without scope must show explicit validation error and never fire API
    fireEvent.click(previewBtn);
    expect(screen.getByRole("alert").textContent).toMatch(/escopo da exportação/i);
    expect(requestLedgerMock).not.toHaveBeenCalled();

    // Fill explicit scope, currency, file, and reason
    fireEvent.change(screen.getByLabelText(/escopo declarado da exportação/i), {
      target: { value: "Carteira Principal" },
    });
    fireEvent.change(screen.getByLabelText(/moeda de apresentação/i), {
      target: { value: "BRL" },
    });
    fireEvent.change(screen.getByLabelText(/arquivo original do run/i), {
      target: {
        files: [new File(["Mes;Patrimonio\n2026-12;184500"], "evolucao.csv", { type: "text/csv" })],
      },
    });
    fireEvent.change(screen.getByLabelText(/motivo para estabelecer nova base/i), {
      target: { value: "Série legada sem arquivo original; substituindo pela base integral." },
    });

    fireEvent.click(previewBtn);

    await waitFor(() => {
      expect(screen.getByText(/45 sem alteração de valor/i)).toBeTruthy();
    });

    // Default view renders ONLY the 7 changed competences (never forcing opening all 52)
    const compareButtons = screen.getAllByRole("button", { name: /comparar/i });
    expect(compareButtons.length).toBe(7);

    // Expand one changed competence and inspect Ant. vs Novo comparison
    fireEvent.click(compareButtons[0]);
    expect(screen.getByText(/180\.000,00/)).toBeTruthy();
    expect(screen.getByText(/184\.500,00/)).toBeTruthy();

    // Confirm stays disabled until explicit non-equivalence ack checkbox is checked
    const confirmBtn = screen.getByRole("button", {
      name: /confirmar nova base observada/i,
    }) as HTMLButtonElement;
    expect(confirmBtn.disabled).toBe(true);

    fireEvent.click(screen.getByRole("checkbox"));
    expect(confirmBtn.disabled).toBe(false);

    fireEvent.click(confirmBtn);
    await waitFor(() => {
      expect(screen.getByText(/nova base de referência observada estabelecida/i)).toBeTruthy();
    });

    expect(requestLedgerMock).toHaveBeenCalledTimes(2);
    expect(requestLedgerMock.mock.calls[0][0]).toBe(
      "/governance/imports/syn-run-d7/observed-baseline/preview",
    );
    expect(requestLedgerMock.mock.calls[1][0]).toBe(
      "/governance/imports/syn-run-d7/observed-baseline/confirm",
    );
  });

  it("handles D7_FILE_HASH_MISMATCH and invalidates preview on D7_BASELINE_PREVIEW_STALE", async () => {
    requestLedgerMock
      .mockRejectedValueOnce(new APIRequestError(422, "checksum mismatch", "D7_FILE_HASH_MISMATCH"))
      .mockResolvedValueOnce(build52CompetencePreview(2))
      .mockRejectedValueOnce(new APIRequestError(409, "stale preview", "D7_BASELINE_PREVIEW_STALE"));

    render(
      <EvolutionRegularizationD7Panel
        runId="syn-run-d7"
        runStatus="RUNNING"
        accountId="acc-1"
      />,
    );

    fireEvent.change(screen.getByLabelText(/escopo declarado da exportação/i), {
      target: { value: "Carteira Principal" },
    });
    fireEvent.change(screen.getByLabelText(/moeda de apresentação/i), {
      target: { value: "BRL" },
    });
    fireEvent.change(screen.getByLabelText(/arquivo original do run/i), {
      target: { files: [new File(["wrong"], "wrong.csv", { type: "text/csv" })] },
    });
    fireEvent.change(screen.getByLabelText(/motivo para estabelecer nova base/i), {
      target: { value: "Substituição de série legada." },
    });

    const previewBtn = screen.getByRole("button", { name: /analisar efeitos da nova base/i });

    // 1. Checksum mismatch
    fireEvent.click(previewBtn);
    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toMatch(/sha-256|checksum|não corresponde/i);
    });

    // 2. Preview succeeds, then confirm returns D7_BASELINE_PREVIEW_STALE -> preview invalidated
    fireEvent.click(previewBtn);
    await waitFor(() => {
      expect(screen.getByText(/50 sem alteração de valor/i)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /confirmar nova base observada/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toMatch(/desatualizad|gere uma nova prévia/i);
    });
    expect(screen.queryByRole("button", { name: /confirmar nova base observada/i })).toBeNull();
  });

  it("handles D7_SCHEMA_PENDING cleanly on Path A evidence preview", async () => {
    requestLedgerMock.mockRejectedValueOnce(
      new APIRequestError(503, "schema pending", "D7_SCHEMA_PENDING"),
    );

    render(
      <EvolutionRegularizationD7Panel
        runId="syn-run-d7"
        runStatus="SUCCESS"
        accountId="acc-1"
      />,
    );

    fireEvent.change(screen.getByLabelText(/escopo declarado da exportação/i), {
      target: { value: "Carteira Principal" },
    });
    fireEvent.change(screen.getByLabelText(/moeda de apresentação/i), {
      target: { value: "BRL" },
    });
    fireEvent.change(screen.getByLabelText(/arquivo original do run/i), {
      target: { files: [new File(["csv"], "orig.csv", { type: "text/csv" })] },
    });

    fireEvent.click(screen.getByRole("button", { name: /analisar evidência documental/i }));
    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toMatch(/migration|pendente/i);
    });
  });
});
