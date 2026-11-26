"use client";

import { useEffect, useState } from "react";
import { requestFromAPI } from "@/lib/api";
import { GeminiPlanningLab } from "./GeminiPlanningLab";
import { SimulatedComparison } from "./SimulatedComparison";

interface LabStatus {
  gemini_enabled: boolean;
  comparison_enabled: boolean;
}

export function PlanningLabAvailability() {
  const [status, setStatus] = useState<LabStatus | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void requestFromAPI<LabStatus>("/planning/ai-lab/status", { signal: controller.signal })
      .then(result => {
        if (controller.signal.aborted) return;
        if (typeof result?.gemini_enabled !== "boolean" || typeof result?.comparison_enabled !== "boolean") {
          setFailed(true);
          return;
        }
        setStatus(result);
      })
      .catch(error => {
        if (!controller.signal.aborted && !(error instanceof DOMException && error.name === "AbortError")) setFailed(true);
      });
    return () => controller.abort();
  }, [attempt]);

  if (failed) {
    return (
      <section role="alert" className="space-y-2 rounded-xl border border-border bg-card p-4">
        <p className="text-sm">Não foi possível verificar a disponibilidade do laboratório.</p>
        <button type="button" className="rounded-md border border-border px-3 py-2 text-sm"
          onClick={() => { setFailed(false); setAttempt(value => value + 1); }}>Tentar novamente</button>
      </section>
    );
  }

  if (!status) return null;

  return (
    <>
      {(!status.gemini_enabled || !status.comparison_enabled) && (
        <p role="status" className="rounded-xl border border-border bg-card p-4 text-sm text-muted-foreground">
          {!status.gemini_enabled && !status.comparison_enabled ? "O laboratório de IA está desativado neste ambiente."
            : !status.gemini_enabled ? "O laboratório Gemini está desativado neste ambiente."
            : "A comparação simulada está desativada neste ambiente."}
        </p>
      )}
      {status.gemini_enabled && <GeminiPlanningLab />}
      {status.comparison_enabled && <SimulatedComparison />}
    </>
  );
}
