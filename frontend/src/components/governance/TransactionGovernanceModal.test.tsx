// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { mockRequestLedger } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1");
  return { mockRequestLedger: vi.fn() };
});

vi.mock("@/lib/ledgerApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/ledgerApi")>()),
  requestLedgerFromAPI: (...args: unknown[]) => mockRequestLedger(...args),
}));

import { APIRequestError } from "@/lib/api";
import { TransactionGovernanceModal, type TransactionDetail } from "./TransactionGovernanceModal";

const BASE_TX: TransactionDetail = {
  raw: {
    provider: "pierre",
    external_id: "tx-1",
    account_external_id: "acc-1",
    account_name: "Conta Principal",
    description: "Assinatura Cloud Analytics",
    amount: 49,
    currency: "BRL",
    date: "2026-12-05",
    status: "POSTED",
    type: "DEBIT",
    category: "ASSINATURAS",
  },
  governance: {
    governance_status: "PENDING",
    economic_classification: null,
    investment_name: null,
    notes: null,
  },
  history: [],
};

describe("TransactionGovernanceModal auto-close, history permissions, and safety", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("closes automatically after successful classification save and notifies onSaved({ closed: true })", async () => {
    const onClose = vi.fn();
    const onSaved = vi.fn();
    mockRequestLedger.mockImplementation(async (endpoint: string) => {
      if (endpoint.endsWith("/history")) return [];
      return {
        ...BASE_TX,
        governance: { governance_status: "CLASSIFIED", economic_classification: "SAIDA" },
      };
    });

    render(<TransactionGovernanceModal {...BASE_TX} onClose={onClose} onSaved={onSaved} />);

    expect(screen.getByText("Conta Principal")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Saída" }));
    fireEvent.click(screen.getByRole("button", { name: "Salvar classificação" }));

    await waitFor(() => {
      expect(onSaved).toHaveBeenCalledWith({ closed: true });
      expect(onClose).toHaveBeenCalledTimes(1);
    });
  });

  it("keeps drawer open and displays error when save fails", async () => {
    const onClose = vi.fn();
    const onSaved = vi.fn();
    mockRequestLedger.mockImplementation(async (endpoint: string) => {
      if (endpoint.endsWith("/history")) return [];
      throw new Error("Network error");
    });

    render(<TransactionGovernanceModal {...BASE_TX} onClose={onClose} onSaved={onSaved} />);

    fireEvent.click(screen.getByRole("button", { name: "Saída" }));
    fireEvent.click(screen.getByRole("button", { name: "Salvar classificação" }));

    expect(
      await screen.findByText("Não foi possível salvar a classificação. Tente novamente."),
    ).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();
    expect(onSaved).not.toHaveBeenCalled();
  });

  it("prevents duplicate submissions while a save request is in flight", async () => {
    let resolveSave!: (value: unknown) => void;
    let classifyCalls = 0;
    mockRequestLedger.mockImplementation((endpoint: string) => {
      if (endpoint.endsWith("/history")) return Promise.resolve([]);
      classifyCalls += 1;
      return new Promise((resolve) => {
        resolveSave = resolve;
      });
    });
    const onClose = vi.fn();
    const onSaved = vi.fn();

    render(<TransactionGovernanceModal {...BASE_TX} onClose={onClose} onSaved={onSaved} />);

    fireEvent.click(screen.getByRole("button", { name: "Entrada" }));
    const saveBtn = screen.getByRole("button", { name: "Salvar classificação" });
    fireEvent.click(saveBtn);
    fireEvent.click(saveBtn);

    expect(classifyCalls).toBe(1);

    resolveSave({
      ...BASE_TX,
      governance: { governance_status: "CLASSIFIED", economic_classification: "ENTRADA" },
    });

    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
  });

  it("distinguishes history unavailable by 403 permission from genuinely empty history", async () => {
    mockRequestLedger.mockRejectedValueOnce(new APIRequestError(403, "/history"));

    const { rerender } = render(
      <TransactionGovernanceModal {...BASE_TX} onClose={vi.fn()} onSaved={vi.fn()} />,
    );

    expect(await screen.findByText("Histórico indisponível nesta sessão")).toBeTruthy();

    mockRequestLedger.mockResolvedValueOnce([]);
    rerender(
      <TransactionGovernanceModal
        {...BASE_TX}
        raw={{ ...BASE_TX.raw, external_id: "tx-2" }}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />,
    );

    expect(
      await screen.findByText(
        "Nenhuma alteração de classificação ou personalização registrada para esta transação.",
      ),
    ).toBeTruthy();
  });

  it("skips redundant /history probe when backend returns explicit history_available boolean", async () => {
    const { rerender } = render(
      <TransactionGovernanceModal
        {...BASE_TX}
        history_available={false}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />,
    );

    expect(screen.getByText("Histórico indisponível nesta sessão")).toBeTruthy();
    expect(mockRequestLedger).not.toHaveBeenCalled();

    rerender(
      <TransactionGovernanceModal
        {...BASE_TX}
        history_available={true}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />,
    );

    expect(
      screen.getByText(
        "Nenhuma alteração de classificação ou personalização registrada para esta transação.",
      ),
    ).toBeTruthy();
    expect(mockRequestLedger).not.toHaveBeenCalled();
  });
});
