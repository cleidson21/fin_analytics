import { describe, expect, it } from "vitest";
import { activeCapPremise, selectCapPremise, type CapReference } from "./capReference";

const reference: CapReference = { ownerId: "owner-a", sessionId: "session-a",
  observedAt: "2026-12-02T12:00:00Z", status: "REDUCED_COVERAGE", coverageMonths: 6,
  provenance: "CERTIFIED_GOVERNED_CASHFLOW", estimated: "720.00", residual: "420.00" };

describe("transient gated CAP reference", () => {
  it("selects only on explicit action and distinguishes estimated from residual", () => {
    const selected = selectCapPremise(reference, "RESIDUAL", "owner-a", "session-a", "2026-12-02T12:01:00Z");
    expect(selected?.amount).toBe("420.00");
    expect(selected?.kind).toBe("RESIDUAL");
    expect(activeCapPremise(selected, "owner-a", "session-a", reference.observedAt)).toEqual(selected);
    expect(activeCapPremise(null, "owner-a", "session-a", reference.observedAt)).toBeNull();
  });

  it("discards on session, owner, or source change and refuses unavailable evidence", () => {
    const selected = selectCapPremise(reference, "ESTIMATED", "owner-a", "session-a", "2026-12-02T12:01:00Z");
    expect(activeCapPremise(selected, "owner-a", "session-b", reference.observedAt)).toBeNull();
    expect(activeCapPremise(selected, "owner-b", "session-a", reference.observedAt)).toBeNull();
    expect(activeCapPremise(selected, "owner-a", "session-a", "2026-12-02T12:02:00Z")).toBeNull();
    expect(selectCapPremise({ ...reference, status: "UNAVAILABLE" }, "ESTIMATED", "owner-a", "session-a", "2026-12-02T12:01:00Z")).toBeNull();
    expect(selectCapPremise(reference, "ESTIMATED", "owner-b", "session-a", "2026-12-02T12:01:00Z")).toBeNull();
  });
});
