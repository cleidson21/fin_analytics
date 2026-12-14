"use client";

import { useEffect, useState } from "react";
import { Sliders } from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { FieldLabel, Input } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import type { ObservedCompositionResponse } from "@/hooks/useObservedComposition";
import { requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDecimal } from "@/lib/formatters";

type ClassWeight = { asset_class: string; percent: string };
type Target = {
  state: "PENDING_MIGRATION" | "NOT_DEFINED" | "ACTIVE";
  revision: number;
  classes: ClassWeight[];
  recognized_classes: string[];
  updated_at?: string;
};
type History = {
  state: string;
  revisions: { revision: number; classes: ClassWeight[]; changed_at: string }[];
};

const LABELS: Record<string, string> = {
  FIXED_INCOME: "Renda Fixa",
  STOCK: "Ações",
  FII: "FIIs",
  BDR: "BDRs",
  ETF_GLOBAL: "ETFs Globais",
  CRYPTO: "Cripto",
  OTHER: "Outros",
};

interface DesiredAllocationPanelProps {
  observedComposition?: ObservedCompositionResponse | null;
}

export function DesiredAllocationPanel({
  observedComposition = null,
}: DesiredAllocationPanelProps) {
  const { user, token } = useAuth();
  const [target, setTarget] = useState<Target | null>(null);
  const [history, setHistory] = useState<History | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!user || !token) {
      setTarget(null);
      setHistory(null);
      setDraft({});
      return;
    }
    const controller = new AbortController();
    Promise.all([
      requestFromAPI<Target>("/investments/desired-allocation", { signal: controller.signal }),
      requestFromAPI<History>("/investments/desired-allocation/revisions", {
        signal: controller.signal,
      }),
    ])
      .then(([value, revisions]) => {
        if (controller.signal.aborted) return;
        setTarget(value);
        setHistory(revisions);
        setDraft(Object.fromEntries(value.classes.map((item) => [item.asset_class, item.percent])));
        setError("");
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setError("Distribuição desejada indisponível neste escopo.");
        }
      });
    return () => controller.abort();
  }, [user, token]);

  async function save() {
    if (!target || target.state === "PENDING_MIGRATION" || saving) return;
    setSaving(true);
    setError("");
    try {
      const classes = Object.entries(draft)
        .filter(([, percent]) => percent.trim() !== "")
        .map(([asset_class, percent]) => ({ asset_class, percent: percent.trim() }));
      const updated = await requestFromAPI<Target>("/investments/desired-allocation", {
        method: "PUT",
        body: JSON.stringify({ expected_revision: target.revision, classes }),
      });
      setTarget({ ...updated, recognized_classes: target.recognized_classes });
      const revisions = await requestFromAPI<History>("/investments/desired-allocation/revisions");
      setHistory(revisions);
    } catch {
      setError(
        "Não foi possível salvar. Confira a soma exata de 100% e a revisão atual antes de tentar novamente.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <SurfaceCard
      as="section"
      aria-label="Distribuição patrimonial desejada"
      className="border-dashed bg-surface/40"
    >
      <SurfaceCardHeader>
        <div className="flex items-center gap-2">
          <Sliders className="h-4 w-4 text-info-foreground" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-foreground">
            Distribuição desejada por classe
          </h3>
        </div>
        <StatusBadge tone="info">Premissa declarada</StatusBadge>
      </SurfaceCardHeader>

      <SurfaceCardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">
          Premissa declarada por você. Não representa a composição observada nem produz ordens de
          rebalanceamento.
        </p>

        {!user && (
          <p role="status" className="text-sm text-muted-foreground">
            Entre na sua conta para consultar a distribuição.
          </p>
        )}

        {user && !target && !error && (
          <p role="status" className="text-sm text-muted-foreground">
            Carregando distribuição…
          </p>
        )}

        {target?.state === "PENDING_MIGRATION" && (
          <StatePanel
            kind="unavailable"
            title="Persistência aguardando ativação"
            description="Cadastro aguardando ativação da migration autorizada em uma etapa futura."
          />
        )}

        {target && target.state !== "PENDING_MIGRATION" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-medium text-foreground">
                {target.state === "NOT_DEFINED"
                  ? "Nenhuma distribuição cadastrada."
                  : `Revisão ${target.revision} · atualizada em ${formatBrDate(target.updated_at)}`}
              </span>
              <span className="text-muted-foreground">
                {observedComposition &&
                (observedComposition.state === "AVAILABLE" ||
                  observedComposition.state === "PARTIAL")
                  ? observedComposition.state === "PARTIAL"
                    ? "Comparação indicativa com base parcial do MyProfit."
                    : "Comparação indicativa com a composição informada pelo MyProfit."
                  : "Comparação indisponível sem composição informada elegível."}
              </span>
            </div>

            {target.state === "ACTIVE" &&
              observedComposition &&
              (observedComposition.state === "AVAILABLE" ||
                observedComposition.state === "PARTIAL") &&
              (observedComposition.by_class?.length ?? 0) > 0 && (
                <div className="rounded-xl border border-border-subtle bg-card/70 p-3.5">
                  <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-foreground">
                      Comparação indicativa · Informado pelo MyProfit vs. Desejada
                    </span>
                    <div className="flex items-center gap-1.5">
                      {observedComposition.state === "PARTIAL" && (
                        <StatusBadge tone="warning">Dados parciais</StatusBadge>
                      )}
                      <StatusBadge tone="info">Indicativa</StatusBadge>
                    </div>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-border-subtle text-[11px] text-muted-foreground">
                          <th className="pb-2 font-medium">Classe</th>
                          <th className="pb-2 text-right font-medium">Atual (MyProfit)</th>
                          <th className="pb-2 text-right font-medium">Desejada</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border-subtle">
                        {Array.from(
                          new Set([
                            ...target.classes.map((c) => c.asset_class),
                            ...(observedComposition.by_class ?? []).map((c) => c.asset_class),
                          ]),
                        ).map((assetClass) => {
                          const desiredItem = target.classes.find(
                            (c) => c.asset_class === assetClass,
                          );
                          const observedItem = observedComposition.by_class?.find(
                            (c) => c.asset_class === assetClass,
                          );
                          return (
                            <tr key={assetClass}>
                              <td className="py-2 font-medium text-foreground">
                                {LABELS[assetClass] ?? assetClass}
                              </td>
                              <td className="financial-figure py-2 text-right text-foreground">
                                {observedItem?.share_percent != null
                                  ? `${formatBrDecimal(observedItem.share_percent)}%`
                                  : "—"}
                              </td>
                              <td className="financial-figure py-2 text-right text-info-foreground">
                                {desiredItem ? `${formatBrDecimal(desiredItem.percent)}%` : "—"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <p className="mt-2 text-[11px] text-muted-foreground">
                    Referência {formatBrDate(observedComposition.reference_date)} ·{" "}
                    {observedComposition.currency ?? "moeda não informada"}. Comparação apenas
                    informativa; não gera ordens nem substitui patrimônio consolidado.
                  </p>
                </div>
              )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {target.recognized_classes.map((assetClass) => {
                const inputId = `desired-class-${assetClass}`;
                return (
                  <div key={assetClass}>
                    <FieldLabel htmlFor={inputId}>
                      {LABELS[assetClass] ?? assetClass} (%)
                    </FieldLabel>
                    <Input
                      id={inputId}
                      type="text"
                      inputMode="decimal"
                      value={draft[assetClass] ?? ""}
                      onChange={(event) =>
                        setDraft((previous) => ({
                          ...previous,
                          [assetClass]: event.target.value,
                        }))
                      }
                      placeholder="Não incluída"
                    />
                  </div>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button type="button" size="sm" onClick={save} disabled={saving}>
                {saving ? "Salvando…" : "Salvar distribuição de 100%"}
              </Button>
            </div>

            {history && history.revisions.length > 0 && (
              <CollapsibleSection
                title="Revisões anteriores"
                subtitle={`${history.revisions.length} registrada${history.revisions.length > 1 ? "s" : ""}`}
              >
                <ul className="space-y-1.5 text-xs text-muted-foreground">
                  {history.revisions.map((item) => (
                    <li key={item.revision}>
                      <strong className="text-foreground">Revisão {item.revision}</strong> ·{" "}
                      {item.changed_at} ·{" "}
                      {item.classes
                        .map(
                          (weight) =>
                            `${LABELS[weight.asset_class] ?? weight.asset_class} ${weight.percent}%`,
                        )
                        .join(", ")}
                    </li>
                  ))}
                </ul>
              </CollapsibleSection>
            )}
          </div>
        )}

        {error && (
          <p role="alert" className="text-xs font-medium text-destructive">
            {error}
          </p>
        )}
      </SurfaceCardContent>
    </SurfaceCard>
  );
}
