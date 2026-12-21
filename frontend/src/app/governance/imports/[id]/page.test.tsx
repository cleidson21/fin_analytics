// @vitest-environment jsdom
import { Suspense } from "react";
import { act, cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { useAuditRunDetailMock } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return { useAuditRunDetailMock: vi.fn() };
});

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("@/hooks/useAudit", () => ({
  useAuditRunDetail: (...args: unknown[]) => useAuditRunDetailMock(...args),
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

import AuditRunPage from "./page";

describe("AuditRunPage correction_impact read-only diagnostic", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuditRunDetailMock.mockReturnValue({
      isLoading: false,
      isUnauthorized: false,
      error: null,
      reload: vi.fn(),
      data: {
        id: "run-proventos-1",
        file_name: "proventos_dez.csv",
        source_type: "MYPROFIT_PROVENTOS",
        checksum: "a".repeat(64),
        started_at: "2026-12-10T10:00:00Z",
        finished_at: "2026-12-10T10:01:00Z",
        status: "SUCCESS",
        created_by: "u1",
        rows_read: 50,
        rows_inserted: 48,
        rows_updated: 0,
        rows_failed: 0,
        correction_impact: {
          state: "POLICY_PENDING_D5",
          source_type: "MYPROFIT_PROVENTOS",
          confirmed_account_id: "acc-1",
          direct_fact_count: 48,
          linked_existing_fact_count: 12,
          dependent_run_ids: ["run-dep-99999999"],
          identity_state: "SOURCE_AND_FACT_MATCH_REQUIRES_REVIEW",
          fact_identity_contract: "ACCOUNT_ASSET_TYPE_PAYMENT_EX_DATE_AMOUNT",
          reversibility: "NOT_ESTABLISHED",
          affected_read_models: ["INCOME_REALIZED", "INCOME_COVERAGE"],
          financial_correction_enabled: false,
          run_confirmed: true,
        },
      },
    });
  });

  afterEach(() => cleanup());

  it("renders read-only correction impact counts and affected read models without offering correction actions", async () => {
    const params = Promise.resolve({ id: "run-proventos-1" });
    await act(async () => {
      render(
        <Suspense fallback={null}>
          <AuditRunPage params={params} />
        </Suspense>,
      );
    });

    expect(await screen.findByText("Diagnóstico de impacto de correção")).toBeTruthy();
    expect(screen.getByText("Somente leitura")).toBeTruthy();
    expect(screen.getByText("Proventos realizados")).toBeTruthy();
    expect(screen.getByText("Cobertura de proventos")).toBeTruthy();
    expect(screen.getByText("run-dep-…")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /retificar|corrigir|reverter/i })).toBeNull();
  });
});
