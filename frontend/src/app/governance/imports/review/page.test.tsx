// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

const mockPush = vi.fn();
let currentSearch = "run=syn-run-evo";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
  useSearchParams: () => new URLSearchParams(currentSearch),
  usePathname: () => "/governance/imports/review",
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: vi.fn(),
}));

import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import GovernanceReviewPage from "./page";

const HASH = "c".repeat(64);
const FINGERPRINT = "d".repeat(64);

describe("GovernanceReviewPage recovery, discard copy, and divergence contracts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows Evolucao divergence comparison without offering Proventos partial exclusion and confirms staging is preserved on discard", async () => {
    currentSearch = "run=syn-run-evo";
    vi.mocked(requestLedgerFromAPI).mockImplementation(async (endpoint: string) => {
      if (endpoint === "/governance/imports/syn-run-evo") {
        return {
          id: "syn-run-evo",
          source_type: "MYPROFIT_EVOLUCAO",
          file_name: "evolucao_2026_sintetico.xlsx",
          checksum: HASH,
          started_at: "2026-12-08T10:00:00Z",
          finished_at: null,
          status: "RUNNING",
          rows_read: 2,
          rows_inserted: 0,
          rows_updated: 0,
          rows_failed: 0,
          created_by: "owner-1",
          error_log: null,
          canonical_account_id: "acct-myprofit-syn",
          recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo/staging-items") {
        return {
          run_id: "syn-run-evo",
          file_type: "MYPROFIT_EVOLUCAO",
          items: [
            {
              source_line_no: 2,
              ticker: "2026-11",
              avg_price: "248500.00",
              validation_status: "VALID",
              validation_message: null,
            },
          ],
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo/preview") {
        return {
          state: "BLOCKED",
          source_sha256: HASH,
          source_headers: ["Mes", "Patrimonio"],
          declarations: {},
          new: 0,
          existing_new_evidence: 0,
          existing_limited_evidence: 0,
          conflicts: 1,
          items: [
            {
              source_line_no: 2,
              label: "2026-11",
              status: "CONFLICT",
              reason: "MONTHLY_VALUES_DIFFER",
            },
          ],
        };
      }
      throw new Error(`Unexpected endpoint: ${endpoint}`);
    });

    render(<GovernanceReviewPage />);

    await screen.findByText("evolucao_2026_sintetico.xlsx");
    fireEvent.click(screen.getByRole("button", { name: "Analisar efeitos nesta conta" }));

    await screen.findByText("Divergências identificadas (1)");
    expect(screen.getByText("Competência 11/2026")).toBeTruthy();
    expect(
      screen.getAllByText(/Os valores mensais deste arquivo diferem dos valores já registrados/i)
        .length,
    ).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Patrimônio informado:/i)).toBeTruthy();
    expect(screen.getByText(/248\.500,00/)).toBeTruthy();
    // Must NEVER offer partial exclusion checkbox for Evolução!
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(
      screen.getByText(/A exclusão parcial por linha não está disponível/i),
    ).toBeTruthy();

    // Discard dialog must state that staging is preserved, not deleted!
    fireEvent.click(screen.getByRole("button", { name: /Descartar revisão/i }));
    expect(
      screen.getByText(/Os dados carregados em staging são preservados para auditoria/i),
    ).toBeTruthy();
  });

  it("resumes a FAILED run with AVAILABLE_FOR_EXPLICIT_RESUME and prompts new analysis without auto-confirming", async () => {
    currentSearch = "run=syn-run-resumable";
    let resumed = false;

    vi.mocked(requestLedgerFromAPI).mockImplementation(async (endpoint: string) => {
      if (endpoint === "/governance/imports/syn-run-resumable") {
        return {
          id: "syn-run-resumable",
          source_type: "MYPROFIT_PROVENTOS",
          file_name: "proventos_retomavel.xlsx",
          checksum: HASH,
          started_at: "2026-12-08T10:00:00Z",
          finished_at: resumed ? null : "2026-12-08T10:05:00Z",
          status: resumed ? "RUNNING" : "FAILED",
          rows_read: 1,
          rows_inserted: 0,
          rows_updated: 0,
          rows_failed: 0,
          created_by: "owner-1",
          error_log: null,
          canonical_account_id: "acct-myprofit-syn",
          recovery: resumed
            ? { state: "BLOCKED", reason: "RUN_NOT_FAILED" }
            : {
                state: "AVAILABLE_FOR_EXPLICIT_RESUME",
                reason: "RECORDED_CANCELLATION",
                requires_explicit_acknowledgement: true,
              },
        };
      }
      if (endpoint === "/governance/imports/syn-run-resumable/staging-items") {
        return {
          run_id: "syn-run-resumable",
          file_type: "MYPROFIT_PROVENTOS",
          items: [
            {
              source_line_no: 2,
              ticker: "KNCR11 (Rendimento)",
              validation_status: "VALID",
              validation_message: null,
            },
          ],
        };
      }
      if (endpoint === "/governance/imports/syn-run-resumable/resume") {
        resumed = true;
        return {
          run_id: "syn-run-resumable",
          state: "AWAITING_REVIEW",
          already_resumed: false,
          source_sha256: HASH,
        };
      }
      if (endpoint === "/governance/imports/syn-run-resumable/preview") {
        return {
          state: "BLOCKED",
          revision: FINGERPRINT,
          source_sha256: HASH,
          source_headers: ["Ativo", "Recebido"],
          declarations: {},
          new: 0,
          existing_new_evidence: 0,
          existing_limited_evidence: 0,
          conflicts: 1,
          items: [
            {
              source_line_no: 2,
              label: "KNCR11",
              status: "CONFLICT",
              reason: "PAYMENT_AMOUNT_DIFFERS",
              record_id: "inc-1",
              decision_fingerprint: FINGERPRINT,
              comparison: {
                account_id: "acct-myprofit-syn",
                asset: "KNCR11",
                event_type: "Rendimento",
                payment_date: "2026-12-05",
                ex_date: "2026-11-28",
                existing_amount: "118.40",
                source_amount: "120.00",
                difference: "1.60",
                existing_currency: null,
                source_presentation_currency: "BRL",
                payment_currency: null,
                existing_quantity: "100",
                source_quantity: "100",
                existing_value_per_unit: "1.184",
                source_value_per_unit: "1.20",
              },
            },
          ],
        };
      }
      throw new Error(`Unexpected endpoint: ${endpoint}`);
    });

    render(<GovernanceReviewPage />);

    await screen.findByText("Pode ser retomada");
    fireEvent.click(screen.getByRole("button", { name: /Retomar revisão/i }));

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Confirmar retomada/i }));

    await waitFor(() =>
      expect(
        screen.getByText(/Revisão retomada com sucesso — importação ainda não confirmada/i),
      ).toBeTruthy(),
    );

    // Must never have called /confirm automatically!
    expect(
      vi.mocked(requestLedgerFromAPI).mock.calls.some(([url]) => String(url).includes("/confirm")),
    ).toBe(false);

    // Now run destination preview and check Proventos side-by-side comparison + partial exclusion checkbox
    fireEvent.click(screen.getByRole("button", { name: "Analisar efeitos nesta conta" }));
    await screen.findByText("Divergências identificadas (1)");
    expect(screen.getByText(/118,40/)).toBeTruthy();
    expect(screen.getByText(/120,00/)).toBeTruthy();
    expect(screen.getByText(/1,60/)).toBeTruthy();
    expect(
      screen.getByRole("checkbox", { name: /Excluir somente esta linha da confirmação atual/i }),
    ).toBeTruthy();
  });

  it("handles D1 Evolution 5-competence review with zero pre-selection, collective fill, individual override, READY preview, and confirm", async () => {
    currentSearch = "run=syn-run-evo-d1";
    const REV = "1".repeat(64);
    const DIGEST = "2".repeat(64);
    const months = ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"];
    const makeConflictItems = () =>
      months.map((m, idx) => ({
        source_line_no: idx + 2,
        label: m,
        status: "CONFLICT",
        reason: "MONTHLY_VALUES_DIFFER",
        review_eligible: true,
        previous_run_id: "prior-run-1",
        presentation_currency: "BRL",
        export_scope: "Carteira Principal",
        period_state: m === "2026-12" ? "OPEN_MONTH" : "CLOSED_MONTH",
        decision_fingerprint: String(idx + 3).repeat(64),
        comparison: {
          reference_month: m,
          existing_run_id: "prior-run-1",
          source_run_id: "syn-run-evo-d1",
          fields: {
            patrimonio: { existing: `${200000 + idx * 5000}.00`, source: `${201250 + idx * 5000}.00`, match: "DIFFERENT" },
            proventos: { existing: "450.00", source: "480.00", match: "DIFFERENT" },
          },
        },
      }));

    let confirmPayload: Record<string, unknown> | null = null;
    vi.mocked(requestLedgerFromAPI).mockImplementation(async (endpoint: string, options?: RequestInit) => {
      if (endpoint === "/governance/imports/syn-run-evo-d1") {
        return {
          id: "syn-run-evo-d1",
          source_type: "MYPROFIT_EVOLUCAO",
          file_name: "evolucao_ago_dez_2026.xlsx",
          checksum: HASH,
          started_at: "2026-12-13T10:00:00Z",
          finished_at: null,
          status: "RUNNING",
          rows_read: 5,
          rows_inserted: 0,
          rows_updated: 0,
          rows_failed: 0,
          created_by: "owner-1",
          error_log: null,
          canonical_account_id: "acct-myprofit-syn",
          recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-d1/staging-items") {
        return {
          run_id: "syn-run-evo-d1",
          file_type: "MYPROFIT_EVOLUCAO",
          items: months.map((m, idx) => ({
            source_line_no: idx + 2,
            ticker: m,
            avg_price: `${201250 + idx * 5000}.00`,
            validation_status: "VALID",
            validation_message: null,
          })),
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-d1/preview") {
        const body = JSON.parse(String(options?.body ?? "{}")) as Record<string, unknown>;
        const evoDecisions = (body.evolution_decisions as Array<Record<string, unknown>> | undefined) ?? [];
        if (evoDecisions.length === 5 && body.acknowledge_evolution_review === true) {
          return {
            state: "READY",
            revision: REV,
            decision_digest: DIGEST,
            source_sha256: HASH,
            source_headers: ["Mes", "Patrimonio", "Proventos"],
            declarations: { export_scope: "Carteira Principal" },
            new: 0,
            existing_new_evidence: 0,
            existing_limited_evidence: 0,
            conflicts: 5,
            review_decisions: evoDecisions.map((d, idx) => ({ ...d, reference_month: months[idx] })),
            items: makeConflictItems(),
          };
        }
        return {
          state: "BLOCKED",
          revision: REV,
          source_sha256: HASH,
          source_headers: ["Mes", "Patrimonio", "Proventos"],
          declarations: { export_scope: "Carteira Principal" },
          new: 0,
          existing_new_evidence: 0,
          existing_limited_evidence: 0,
          conflicts: 5,
          items: makeConflictItems(),
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-d1/confirm") {
        confirmPayload = JSON.parse(String(options?.body ?? "{}")) as Record<string, unknown>;
        return { success: true, report: { rows_updated: 4 } };
      }
      throw new Error(`Unexpected endpoint: ${endpoint}`);
    });

    render(<GovernanceReviewPage />);
    await screen.findByText("evolucao_ago_dez_2026.xlsx");
    fireEvent.click(screen.getByRole("button", { name: "Analisar efeitos nesta conta" }));

    await screen.findByText("Divergências identificadas (5)");
    expect(screen.getByText("0 de 5 competências revisadas")).toBeTruthy();
    expect(screen.getByText("Mês em aberto")).toBeTruthy();

    // Confirm button MUST be disabled before preview is READY
    expect((screen.getByRole("button", { name: /Confirmar importação/i }) as HTMLButtonElement).disabled).toBe(true);

    // Collective fill for the 5 eligible competences
    fireEvent.click(screen.getByRole("button", { name: "Atualizar competência" }));
    fireEvent.change(screen.getByLabelText("Motivo comum"), {
      target: { value: "Reprocessamento oficial MyProfit" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Preencher 5 elegíveis" }));
    expect(screen.getByText("5 de 5 competências revisadas")).toBeTruthy();

    // Override first competence individually to KEEP_EXISTING
    const keepRadios = screen.getAllByRole("radio", { name: /Manter informação anterior/i });
    fireEvent.click(keepRadios[0]);

    // Explicitly acknowledge review and recalculate preview
    fireEvent.click(screen.getByRole("checkbox", { name: /Confirmo que revisei individualmente/i }));
    fireEvent.click(screen.getByRole("button", { name: "Recalcular efeitos da revisão" }));

    await screen.findByText(/Prévia da revisão de competências pronta/i);
    const confirmBtn = screen.getByRole("button", { name: "Confirmar revisão e importação" }) as HTMLButtonElement;
    expect(confirmBtn.disabled).toBe(false);

    fireEvent.click(confirmBtn);
    await screen.findByText("Importação confirmada com sucesso!");

    expect(confirmPayload).toMatchObject({
      account_id: "acct-myprofit-syn",
      expected_revision: REV,
      expected_decision_digest: DIGEST,
      acknowledge_evolution_review: true,
    });
    const sentDecisions = (confirmPayload as unknown as { evolution_decisions: Array<{ action: string; source_line_no: number }> }).evolution_decisions;
    expect(sentDecisions).toHaveLength(5);
    expect(sentDecisions[0].action).toBe("KEEP_EXISTING");
    expect(sentDecisions[1].action).toBe("ADMIT_SOURCE");
  });

  it("blocks collective resolution on incompatible conflicts, invalidates stale 409 revisions, and handles EVOLUTION_REVISION_SCHEMA_PENDING", async () => {
    const makeHttpError = (status: number, code: string) =>
      Object.assign(new Error(code), { status, code });
    currentSearch = "run=syn-run-evo-err";
    const REV = "5".repeat(64);
    const DIGEST = "6".repeat(64);
    let confirmErrorMode: "SCHEMA_PENDING" | "STALE" = "SCHEMA_PENDING";

    vi.mocked(requestLedgerFromAPI).mockImplementation(async (endpoint: string, options?: RequestInit) => {
      if (endpoint === "/governance/imports/syn-run-evo-err") {
        return {
          id: "syn-run-evo-err",
          source_type: "MYPROFIT_EVOLUCAO",
          file_name: "evolucao_erros.xlsx",
          checksum: HASH,
          started_at: "2026-12-13T10:00:00Z",
          finished_at: null,
          status: "RUNNING",
          rows_read: 1,
          rows_inserted: 0,
          rows_updated: 0,
          rows_failed: 0,
          created_by: "owner-1",
          error_log: null,
          canonical_account_id: "acct-myprofit-syn",
          recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-err/staging-items") {
        return {
          run_id: "syn-run-evo-err",
          file_type: "MYPROFIT_EVOLUCAO",
          items: [{ source_line_no: 2, ticker: "2026-11", avg_price: "250000.00", validation_status: "VALID", validation_message: null }],
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-err/preview") {
        const body = JSON.parse(String(options?.body ?? "{}")) as Record<string, unknown>;
        const evoDecisions = (body.evolution_decisions as Array<Record<string, unknown>> | undefined) ?? [];
        return {
          state: evoDecisions.length ? "READY" : "BLOCKED",
          revision: REV,
          decision_digest: evoDecisions.length ? DIGEST : undefined,
          source_sha256: HASH,
          source_headers: ["Mes", "Patrimonio"],
          declarations: { export_scope: "Carteira Principal" },
          new: 0,
          existing_new_evidence: 0,
          existing_limited_evidence: 0,
          conflicts: 1,
          review_decisions: evoDecisions.length ? [{ ...evoDecisions[0], reference_month: "2026-11" }] : undefined,
          items: [
            {
              source_line_no: 2,
              label: "2026-11",
              status: "CONFLICT",
              reason: "MONTHLY_VALUES_DIFFER",
              review_eligible: true,
              previous_run_id: "prior-1",
              presentation_currency: "BRL",
              export_scope: "Carteira Principal",
              period_state: "CLOSED_MONTH",
              decision_fingerprint: FINGERPRINT,
              comparison: {
                reference_month: "2026-11",
                existing_run_id: "prior-1",
                source_run_id: "syn-run-evo-err",
                fields: { patrimonio: { existing: "248000.00", source: "250000.00", match: "DIFFERENT" } },
              },
            },
          ],
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-err/confirm") {
        if (confirmErrorMode === "SCHEMA_PENDING") {
          throw makeHttpError(409, "EVOLUTION_REVISION_SCHEMA_PENDING");
        }
        throw makeHttpError(409, "EVOLUTION_REVIEW_STALE_OR_UNACKNOWLEDGED");
      }
      throw new Error(`Unexpected endpoint: ${endpoint}`);
    });

    render(<GovernanceReviewPage />);
    await screen.findByText("evolucao_erros.xlsx");
    fireEvent.click(screen.getByRole("button", { name: "Analisar efeitos nesta conta" }));
    await screen.findByText("Divergências identificadas (1)");

    fireEvent.click(screen.getByRole("radio", { name: /Atualizar competência/i }));
    fireEvent.change(screen.getByLabelText(/Motivo da decisão/i), {
      target: { value: "Correção de fechamento" },
    });
    fireEvent.click(screen.getByRole("checkbox", { name: /Confirmo que revisei/i }));
    fireEvent.click(screen.getByRole("button", { name: "Recalcular efeitos da revisão" }));
    await screen.findByText(/Prévia da revisão de competências pronta/i);

    // 1. Schema pending 409
    fireEvent.click(screen.getByRole("button", { name: "Confirmar revisão e importação" }));
    expect(await screen.findByText(/EVOLUTION_REVISION_SCHEMA_PENDING/i)).toBeTruthy();

    // 2. Stale revision 409 invalidates preview and requires fresh analysis
    confirmErrorMode = "STALE";
    fireEvent.click(screen.getByRole("button", { name: "Confirmar revisão e importação" }));
    expect(await screen.findByText(/A prévia anterior foi invalidada/i)).toBeTruthy();
    expect(screen.getByText(/Análise do destino pendente/i)).toBeTruthy();
  });

  it("excludes structural/incompatible conflicts from collective fill and keeps confirmation blocked", async () => {
    currentSearch = "run=syn-run-evo-mixed";
    const REV = "7".repeat(64);
    vi.mocked(requestLedgerFromAPI).mockImplementation(async (endpoint: string) => {
      if (endpoint === "/governance/imports/syn-run-evo-mixed") {
        return {
          id: "syn-run-evo-mixed",
          source_type: "MYPROFIT_EVOLUCAO",
          file_name: "evolucao_mista.xlsx",
          checksum: HASH,
          started_at: "2026-12-13T10:00:00Z",
          finished_at: null,
          status: "RUNNING",
          rows_read: 3,
          rows_inserted: 0,
          rows_updated: 0,
          rows_failed: 0,
          created_by: "owner-1",
          error_log: null,
          canonical_account_id: "acct-myprofit-syn",
          recovery: { state: "BLOCKED", reason: "RUN_NOT_FAILED" },
        };
      }
      if (endpoint === "/governance/imports/syn-run-evo-mixed/staging-items") {
        return { run_id: "syn-run-evo-mixed", file_type: "MYPROFIT_EVOLUCAO", items: [] };
      }
      if (endpoint === "/governance/imports/syn-run-evo-mixed/preview") {
        return {
          state: "BLOCKED",
          revision: REV,
          source_sha256: HASH,
          source_headers: ["Mes", "Patrimonio"],
          declarations: { export_scope: "Carteira Principal" },
          new: 0,
          existing_new_evidence: 0,
          existing_limited_evidence: 0,
          conflicts: 3,
          items: [
            {
              source_line_no: 2,
              label: "2026-10",
              status: "CONFLICT",
              reason: "MONTHLY_VALUES_DIFFER",
              review_eligible: true,
              presentation_currency: "BRL",
              period_state: "CLOSED_MONTH",
              decision_fingerprint: "a".repeat(64),
              comparison: {
                reference_month: "2026-10",
                existing_run_id: "prior-1",
                source_run_id: "syn-run-evo-mixed",
                fields: { patrimonio: { existing: "210000.00", source: "211000.00", match: "DIFFERENT" } },
              },
            },
            {
              source_line_no: 3,
              label: "2026-11",
              status: "CONFLICT",
              reason: "MONTHLY_VALUES_DIFFER",
              review_eligible: true,
              presentation_currency: "BRL",
              period_state: "CLOSED_MONTH",
              decision_fingerprint: "b".repeat(64),
              comparison: {
                reference_month: "2026-11",
                existing_run_id: "prior-1",
                source_run_id: "syn-run-evo-mixed",
                fields: { patrimonio: { existing: "220000.00", source: "221000.00", match: "DIFFERENT" } },
              },
            },
            {
              source_line_no: 4,
              label: "2026-12",
              status: "CONFLICT",
              reason: "EVOLUTION_VERSIONS_NOT_COMPARABLE",
              review_eligible: false,
            },
          ],
        };
      }
      throw new Error(`Unexpected endpoint: ${endpoint}`);
    });

    render(<GovernanceReviewPage />);
    await screen.findByText("evolucao_mista.xlsx");
    fireEvent.click(screen.getByRole("button", { name: "Analisar efeitos nesta conta" }));

    await screen.findByText("Divergências identificadas (3)");
    expect(screen.getByText(/1 conflito incompatível ou estrutural detectado/i)).toBeTruthy();
    // Bulk button explicitly targets ONLY the 2 eligible conflicts, never the 3rd incompatible one!
    expect(screen.getByRole("button", { name: "Preencher 2 elegíveis" })).toBeTruthy();
    expect(screen.queryByRole("checkbox", { name: /Confirmo que revisei/i })).toBeNull();
    expect((screen.getByRole("button", { name: /Confirmar importação/i }) as HTMLButtonElement).disabled).toBe(true);
  });
});
