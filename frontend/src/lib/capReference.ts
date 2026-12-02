/** Transient CAP reference for future gated Planning/FIRE readers. Never mutates a Goal or scenario. */
export type CapReference = {
  ownerId: string;
  sessionId: string;
  observedAt: string;
  status: "AVAILABLE" | "REDUCED_COVERAGE" | "UNAVAILABLE";
  coverageMonths: number;
  provenance: string;
  estimated: string | null;
  residual: string | null;
};

export type SelectedCapPremise = {
  ownerId: string;
  sessionId: string;
  sourceObservedAt: string;
  selectedAt: string;
  amount: string;
  kind: "ESTIMATED" | "RESIDUAL";
  provenance: string;
};

export function selectCapPremise(reference: CapReference, kind: "ESTIMATED" | "RESIDUAL",
  ownerId: string, sessionId: string, selectedAt: string): SelectedCapPremise | null {
  if (reference.ownerId !== ownerId || reference.sessionId !== sessionId ||
      reference.status === "UNAVAILABLE" || reference.coverageMonths < 6 ||
      !reference.provenance || !Number.isFinite(Date.parse(reference.observedAt)) ||
      !Number.isFinite(Date.parse(selectedAt)) || Date.parse(reference.observedAt) > Date.parse(selectedAt)) return null;
  const amount = kind === "RESIDUAL" ? reference.residual : reference.estimated;
  if (amount === null || !/^(0|[1-9]\d*)(\.\d{1,2})?$/.test(amount)) return null;
  return { ownerId, sessionId, sourceObservedAt: reference.observedAt, selectedAt,
    amount, kind, provenance: reference.provenance };
}

export function activeCapPremise(selection: SelectedCapPremise | null, ownerId: string,
  sessionId: string, latestSourceObservedAt: string): SelectedCapPremise | null {
  if (!selection || selection.ownerId !== ownerId || selection.sessionId !== sessionId ||
      selection.sourceObservedAt !== latestSourceObservedAt) return null;
  return selection;
}
