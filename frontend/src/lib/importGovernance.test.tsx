import { describe, expect, it, vi } from "vitest";

import {
  classifyImportLifecycle,
  formatCompetenceMonth,
  formatExactDecimalPtBr,
  resumeImportRun,
  translateImportLineReason,
  translateRecoveryReason,
  translateResumeError,
} from "./importGovernance";

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: vi.fn(),
}));

import { requestLedgerFromAPI } from "@/lib/ledgerApi";

describe("importGovernance", () => {
  it("distinguishes all five MyProfit import lifecycle states cleanly", () => {
    expect(
      classifyImportLifecycle({
        status: "FAILED",
        recovery: { state: "AVAILABLE_FOR_EXPLICIT_RESUME", reason: "RECORDED_CANCELLATION" },
      }),
    ).toMatchObject({ key: "RESUMABLE", label: "Pode ser retomada" });

    expect(classifyImportLifecycle({ status: "FAILED" })).toMatchObject({
      key: "INTERRUPTED_OR_DISCARDED",
      label: "Interrompida ou descartada",
    });

    expect(classifyImportLifecycle({ status: "RUNNING" })).toMatchObject({
      key: "AWAITING_REVIEW",
      label: "Aguardando revisão",
    });

    expect(
      classifyImportLifecycle({ status: "RUNNING", hasDivergences: true }),
    ).toMatchObject({
      key: "WITH_DIVERGENCES",
      label: "Com divergências",
    });

    expect(classifyImportLifecycle({ status: "SUCCESS" })).toMatchObject({
      key: "COMPLETED",
      label: "Concluída",
    });
  });

  it("translates technical recovery and conflict reasons into natural pt-BR", () => {
    expect(translateRecoveryReason("LEGACY_FAILED_WITH_INTACT_STAGING")).toContain(
      "staging",
    );
    expect(translateImportLineReason("PAYMENT_AMOUNT_DIFFERS")).toContain("valor recebido");
    expect(translateImportLineReason("MONTHLY_VALUES_DIFFER")).toContain("valores mensais");
    expect(formatCompetenceMonth("2026-11")).toBe("11/2026");
    expect(formatExactDecimalPtBr("1234.5")).toBe("1.234,50");
    expect(formatExactDecimalPtBr("-10.25")).toBe("-10,25");
  });

  it("submits exact explicit resume payload with expected_source_sha256 and acknowledge_resume", async () => {
    const checksum = "a".repeat(64);
    vi.mocked(requestLedgerFromAPI).mockResolvedValueOnce({
      run_id: "syn-run-resumable",
      state: "AWAITING_REVIEW",
      already_resumed: false,
      source_sha256: checksum,
    });

    const res = await resumeImportRun("syn-run-resumable", checksum);
    expect(res.state).toBe("AWAITING_REVIEW");
    expect(requestLedgerFromAPI).toHaveBeenCalledWith(
      "/governance/imports/syn-run-resumable/resume",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          expected_source_sha256: checksum,
          acknowledge_resume: true,
        }),
      }),
    );
  });

  it("maps resume conflict codes to clear user-facing messages", () => {
    expect(translateResumeError(new Error("SOURCE_HASH_CHANGED"))).toContain("integridade");
    expect(translateResumeError(new Error("RUN_RECOVERY_BLOCKED"))).toContain("elegível");
    expect(translateResumeError(new Error("EXPLICIT_RESUME_ACK_REQUIRED"))).toContain(
      "confirmar explicitamente",
    );
  });
});
