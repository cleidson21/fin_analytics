// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authState = vi.hoisted(() => ({
  user: { id: "u1", name: "Titular", email: "t@example.test", role: "USER" },
  token: "tok-1",
  login: vi.fn(),
  logout: vi.fn(),
  isLoading: false,
}));

const mockRequestFromAPI = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return vi.fn();
});

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

vi.mock("@/components/charts/MeasuredChart", () => ({
  MeasuredChart: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="measured-chart">{children}</div>
  ),
}));

import DividendsPage from "./page";

const INCOME_FIXTURE = {
  state: "AVAILABLE",
  methodology: "MYPROFIT_RECORDED_V1",
  as_of: "2026-12-10",
  observed_event_count: 3,
  excluded_future_dated_count: 0,
  coverage: "FULL",
  limitations: [],
  monthly: [
    { month: "2025-11", event_count: 1, amount: null, currency: null, coverage: "FULL", reason: null },
    { month: "2026-11", event_count: 2, amount: null, currency: null, coverage: "FULL", reason: null },
  ],
  events: [
    {
      id: "ev-1",
      payment_date: "2025-11-15",
      asset_id: "a1",
      ticker: "KNCR11",
      asset_class: "FII",
      event_type: "RENDIMENTO",
      recorded_amount: "150.00",
      currency: "BRL",
      amount_basis: "RECORDED",
      source: "MYPROFIT",
      run_id: "run-1",
      event_state: "MYPROFIT_RECORDED_PAST",
    },
    {
      id: "ev-2",
      payment_date: "2026-11-14",
      asset_id: "a1",
      ticker: "KNCR11",
      asset_class: "FII",
      event_type: "RENDIMENTO",
      recorded_amount: "220.40",
      currency: "BRL",
      amount_basis: "RECORDED",
      source: "MYPROFIT",
      run_id: "run-2",
      event_state: "MYPROFIT_RECORDED_PAST",
    },
    {
      id: "ev-3",
      payment_date: "2026-11-20",
      asset_id: "a2",
      ticker: "ITUB4",
      asset_class: "STOCK",
      event_type: "JCP",
      recorded_amount: "85.60",
      currency: "BRL",
      amount_basis: "RECORDED",
      source: "MYPROFIT",
      run_id: "run-2",
      event_state: "MYPROFIT_RECORDED_PAST",
    },
  ],
  recorded_myprofit: {
    state: "AVAILABLE",
    included_count: 3,
    excluded_unverified_count: 0,
    excluded_future_count: 0,
    amount_basis: "RECORDED",
    coverage: "FULL",
    monthly: [
      { month: "2025-11", currency: "BRL", event_type: "RENDIMENTO", amount: "150.00", event_count: 1 },
      { month: "2026-11", currency: "BRL", event_type: "RENDIMENTO", amount: "220.40", event_count: 1 },
      { month: "2026-11", currency: "BRL", event_type: "JCP", amount: "85.60", event_count: 1 },
    ],
    totals_by_currency_and_type: [
      {
        currency: "BRL",
        event_type: "RENDIMENTO",
        current_month: "220.40",
        current_year: "220.40",
        trailing_12_months: "370.40",
        observed_month_average: "185.20",
        observed_month_count: 2,
        by_asset: [{ ticker: "KNCR11", amount: "370.40", share_percent: "100.00" }],
        by_class: [{ asset_class: "FII", amount: "370.40", share_percent: "100.00" }],
      },
      {
        currency: "BRL",
        event_type: "JCP",
        current_month: "85.60",
        current_year: "85.60",
        trailing_12_months: "85.60",
        observed_month_average: "85.60",
        observed_month_count: 1,
        by_asset: [{ ticker: "ITUB4", amount: "85.60", share_percent: "100.00" }],
        by_class: [{ asset_class: "STOCK", amount: "85.60", share_percent: "100.00" }],
      },
    ],
  },
};

describe("DividendsPage monthly monetary totals, period delimitation, and bottom consolidation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockRequestFromAPI.mockResolvedValue(INCOME_FIXTURE);
  });

  afterEach(() => {
    cleanup();
  });

  it("shows monthly monetary KPIs, updates selected-month balance, supports period/year filter, and renders consolidation at the bottom", async () => {
    render(<DividendsPage />);

    // Latest month monetary sum across RENDIMENTO + JCP (220.40 + 85.60 = R$ 306,00)
    expect(await screen.findByText("Último mês (11/2026)")).toBeTruthy();
    expect(screen.getByText("R$ 306,00")).toBeTruthy();
    expect(screen.getByText("R$ 456,00")).toBeTruthy(); // trailing 12M (370.40 + 85.60)

    // Period/year delimitation buttons exist and update total in window
    const year2025Button = screen.getByRole("button", { name: "2025" });
    fireEvent.click(year2025Button);
    expect(await screen.findByText("Total no recorte: R$ 150,00")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "2026" }));
    expect(await screen.findByText("Total no recorte: R$ 306,00")).toBeTruthy();

    // Selecting month displays explicit month proventos KPI + filtered subtotal strip
    fireEvent.change(screen.getByLabelText("Competência"), {
      target: { value: "2026-11" },
    });
    await waitFor(() => {
      expect(screen.getByText("Proventos em 11/2026")).toBeTruthy();
      expect(screen.getByText("Total filtrado em 11/2026:")).toBeTruthy();
    });

    // Consolidação por moeda e tipo must come AFTER the payments history section in DOM order
    const historySection = screen.getByLabelText("Filtrar histórico");
    const consolidationSection = screen.getByLabelText("Consolidação por moeda e tipo");
    expect(
      Boolean(historySection.compareDocumentPosition(consolidationSection) & Node.DOCUMENT_POSITION_FOLLOWING),
    ).toBe(true);
  });
});
