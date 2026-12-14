// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ResumeImportDialog } from "./ResumeImportDialog";

afterEach(cleanup);

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: vi.fn(),
}));

import { requestLedgerFromAPI } from "@/lib/ledgerApi";

const CHECKSUM = "b".repeat(64);

describe("ResumeImportDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requires explicit acknowledgement, sends exact resume payload, and calls onResumed without auto-confirm", async () => {
    vi.mocked(requestLedgerFromAPI).mockResolvedValueOnce({
      run_id: "syn-run-1",
      state: "AWAITING_REVIEW",
      already_resumed: false,
      source_sha256: CHECKSUM,
    });

    const onOpenChange = vi.fn();
    const onResumed = vi.fn();

    render(
      <ResumeImportDialog
        open
        onOpenChange={onOpenChange}
        runId="syn-run-1"
        fileName="proventos_sintetico.xlsx"
        sourceType="MYPROFIT_PROVENTOS"
        checksum={CHECKSUM}
        recovery={{
          state: "AVAILABLE_FOR_EXPLICIT_RESUME",
          reason: "RECORDED_CANCELLATION",
          requires_explicit_acknowledgement: true,
        }}
        onResumed={onResumed}
      />,
    );

    const submitBtn = screen.getByRole("button", { name: /Confirmar retomada/i }) as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);

    fireEvent.click(screen.getByRole("checkbox"));
    expect(submitBtn.disabled).toBe(false);

    fireEvent.click(submitBtn);

    await waitFor(() => expect(onResumed).toHaveBeenCalledTimes(1));
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(requestLedgerFromAPI).toHaveBeenCalledTimes(1);
    expect(requestLedgerFromAPI).toHaveBeenCalledWith(
      "/governance/imports/syn-run-1/resume",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          expected_source_sha256: CHECKSUM,
          acknowledge_resume: true,
        }),
      }),
    );
  });

  it("keeps dialog open and shows translated error on SOURCE_HASH_CHANGED", async () => {
    vi.mocked(requestLedgerFromAPI).mockRejectedValueOnce(new Error("SOURCE_HASH_CHANGED"));
    const onOpenChange = vi.fn();
    const onResumed = vi.fn();

    render(
      <ResumeImportDialog
        open
        onOpenChange={onOpenChange}
        runId="syn-run-2"
        fileName="evolucao_sintetico.xlsx"
        sourceType="MYPROFIT_EVOLUCAO"
        checksum={CHECKSUM}
        recovery={{
          state: "AVAILABLE_FOR_EXPLICIT_RESUME",
          reason: "LEGACY_FAILED_WITH_INTACT_STAGING",
        }}
        onResumed={onResumed}
      />,
    );

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Confirmar retomada/i }));

    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toMatch(/integridade do arquivo/i),
    );
    expect(onResumed).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });
});
