// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { ledgerMock } = vi.hoisted(() => ({ ledgerMock: vi.fn() }));

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: (...args: unknown[]) => ledgerMock(...args),
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

import ImportsHubPage from "./page";

describe("ImportsHubPage server-side filters (source_domain, status, q)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    ledgerMock.mockResolvedValue({
      items: [
        {
          id: "run-1",
          source_type: "MYPROFIT_ATIVOS",
          file_name: "ativos_2026.xlsx",
          started_at: "2026-12-10T10:00:00Z",
          status: "SUCCESS",
          rows_read: 25,
          rows_inserted: 25,
          rows_updated: 0,
          rows_failed: 0,
        },
      ],
      total: 1,
      limit: 20,
      offset: 0,
    });
  });

  afterEach(() => cleanup());

  it("sends source_domain, status, and filename query q to /governance/imports", async () => {
    render(<ImportsHubPage />);

    expect(await screen.findByText("ativos_2026.xlsx")).toBeTruthy();
    expect(ledgerMock).toHaveBeenCalledWith(
      "/governance/imports?limit=20&offset=0&source_domain=ALL",
      expect.anything(),
    );

    fireEvent.click(screen.getByRole("tab", { name: "MyProfit" }));
    await waitFor(() =>
      expect(ledgerMock).toHaveBeenCalledWith(
        "/governance/imports?limit=20&offset=0&source_domain=MYPROFIT",
        expect.anything(),
      ),
    );

    fireEvent.click(screen.getByRole("tab", { name: "Concluídas" }));
    await waitFor(() =>
      expect(ledgerMock).toHaveBeenCalledWith(
        "/governance/imports?limit=20&offset=0&source_domain=MYPROFIT&status=SUCCESS",
        expect.anything(),
      ),
    );

    const search = screen.getByPlaceholderText("Buscar por nome do arquivo…");
    fireEvent.change(search, { target: { value: "ativos" } });
    await waitFor(
      () =>
        expect(ledgerMock).toHaveBeenCalledWith(
          "/governance/imports?limit=20&offset=0&source_domain=MYPROFIT&status=SUCCESS&q=ativos",
          expect.anything(),
        ),
      { timeout: 1500 },
    );
  });
});
