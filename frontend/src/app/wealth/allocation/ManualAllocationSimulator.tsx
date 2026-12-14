"use client";

import { useEffect, useState } from "react";
import { Calculator } from "lucide-react";

import { Button } from "@/components/ui/button";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

const labels: Record<string, string> = {
  FIXED_INCOME: "Renda Fixa",
  STOCK: "Ações",
  FII: "FIIs",
  ETF_GLOBAL: "ETFs Globais",
  BDR: "BDRs",
  CRYPTO: "Cripto",
  OTHER: "Outros",
};

type ClassRow = {
  asset_class: string;
  declared_current_percent: string;
  declared_desired_percent: string;
  declared_current_amount: string;
  declared_contribution_amount: string;
  hypothetical_after_amount: string;
  hypothetical_after_percent: string;
  hypothetical_deviation_pp: string;
};

type Simulation = {
  state: string;
  scenario_only: boolean;
  portfolio_total: string;
  contribution_total: string;
  hypothetical_total_after: string;
  declared_input_mode: string;
  classes: ClassRow[];
};

export function ManualAllocationSimulator() {
  const { user, token } = useAuth();
  const [classes, setClasses] = useState<string[]>([]);
  const [principal, setPrincipal] = useState("");
  const [currentMode, setCurrentMode] = useState<"PERCENTAGES" | "AMOUNTS">("PERCENTAGES");
  const [contribution, setContribution] = useState("0");
  const [current, setCurrent] = useState<Record<string, string>>({});
  const [currentAmounts, setCurrentAmounts] = useState<Record<string, string>>({});
  const [excluded, setExcluded] = useState<string[]>([]);
  const [desired, setDesired] = useState<Record<string, string>>({});
  const [distribution, setDistribution] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Simulation | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!user || !token) {
      setClasses([]);
      setResult(null);
      setCurrent({});
      setCurrentAmounts({});
      setDesired({});
      setDistribution({});
      setExcluded([]);
      return;
    }
    const controller = new AbortController();
    requestFromAPI<{ recognized_classes: string[] }>(
      "/investments/allocation/manual-simulation/classes",
      { signal: controller.signal },
    )
      .then((data) => {
        if (!controller.signal.aborted) setClasses(data.recognized_classes);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Classes de ativos indisponíveis.");
      });
    return () => controller.abort();
  }, [user, token]);

  function change(
    setter: React.Dispatch<React.SetStateAction<Record<string, string>>>,
    key: string,
    value: string,
  ) {
    setter((old) => ({ ...old, [key]: value }));
    setResult(null);
    setError("");
  }

  async function loadSavedDesired() {
    setResult(null);
    setError("");
    try {
      const saved = await requestFromAPI<{
        state: string;
        classes: { asset_class: string; percent: string }[];
      }>("/investments/desired-allocation");
      if (saved.state !== "ACTIVE") {
        setError("Nenhuma distribuição desejada cadastrada está disponível.");
        return;
      }
      setDesired(Object.fromEntries(saved.classes.map((item) => [item.asset_class, item.percent])));
    } catch {
      setError("Distribuição cadastrada indisponível; informe os percentuais manualmente.");
    }
  }

  async function simulate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setResult(null);
    setError("");
    const percentages = (values: Record<string, string>) =>
      Object.entries(values)
        .filter(([, value]) => value.trim())
        .map(([asset_class, percent]) => ({ asset_class, percent: percent.trim() }));
    try {
      const model = await requestFromAPI<Simulation>(
        "/investments/allocation/manual-simulation",
        {
          method: "POST",
          body: JSON.stringify({
            portfolio_total: currentMode === "AMOUNTS" ? null : principal.trim(),
            contribution_total: contribution.trim(),
            current: currentMode === "PERCENTAGES" ? percentages(current) : [],
            current_amounts:
              currentMode === "AMOUNTS"
                ? Object.entries(currentAmounts)
                    .filter(([, value]) => value.trim())
                    .map(([asset_class, amount]) => ({ asset_class, amount: amount.trim() }))
                : [],
            desired: percentages(desired),
            excluded_classes: excluded,
            contributions: Object.entries(distribution)
              .filter(([, value]) => value.trim())
              .map(([asset_class, amount]) => ({ asset_class, amount: amount.trim() })),
          }),
        },
      );
      setResult(model);
    } catch {
      setError(
        "Premissas inválidas: confira valores, classes, soma de 100% da distribuição desejada, aporte e restrições declaradas.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <SurfaceCard
      as="section"
      aria-label="Simulador manual de alocação"
      className="border-dashed bg-surface/40"
    >
      <SurfaceCardHeader>
        <div className="flex items-center gap-2">
          <Calculator className="h-4 w-4 text-info-foreground" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-foreground">
            Simulação manual de alocação
          </h3>
        </div>
        <StatusBadge tone="info">Cenário hipotético</StatusBadge>
      </SurfaceCardHeader>

      <SurfaceCardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">
          Cenário hipotético somente com valores informados por você. Nenhuma posição real, meta ou
          ordem é alterada.
        </p>

        {!user ? (
          <p role="status" className="text-sm text-muted-foreground">
            Entre na sua conta para simular.
          </p>
        ) : (
          <form onSubmit={simulate} className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <FieldLabel htmlFor="sim-current-mode">Base atual declarada</FieldLabel>
                <Select
                  id="sim-current-mode"
                  aria-label="Base atual declarada"
                  value={currentMode}
                  onChange={(e) => {
                    setCurrentMode(e.target.value as "PERCENTAGES" | "AMOUNTS");
                    setResult(null);
                    setError("");
                  }}
                >
                  <option value="PERCENTAGES">Percentuais e patrimônio total</option>
                  <option value="AMOUNTS">Valores por classe</option>
                </Select>
              </div>

              {currentMode === "PERCENTAGES" && (
                <div>
                  <FieldLabel htmlFor="sim-principal">Patrimônio declarado (BRL)</FieldLabel>
                  <Input
                    id="sim-principal"
                    aria-label="Patrimônio declarado"
                    inputMode="decimal"
                    value={principal}
                    onChange={(e) => {
                      setPrincipal(e.target.value);
                      setResult(null);
                    }}
                    placeholder="0,00"
                  />
                </div>
              )}

              <div>
                <FieldLabel htmlFor="sim-contribution">Aporte declarado (BRL)</FieldLabel>
                <Input
                  id="sim-contribution"
                  aria-label="Aporte declarado"
                  inputMode="decimal"
                  value={contribution}
                  onChange={(e) => {
                    setContribution(e.target.value);
                    setResult(null);
                  }}
                  placeholder="0,00"
                />
              </div>
            </div>

            {currentMode === "AMOUNTS" && (
              <p className="text-xs text-muted-foreground">
                O patrimônio hipotético será a soma dos valores declarados por classe. Não são lidas
                posições reais.
              </p>
            )}

            <div className="overflow-x-auto rounded-lg border border-border bg-card">
              <table className="w-full min-w-[620px] text-sm">
                <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2.5 text-left font-semibold">Classe</th>
                    <th className="px-3 py-2.5 text-left font-semibold">
                      {currentMode === "AMOUNTS"
                        ? "Valor atual hipotético (BRL)"
                        : "Atual declarada %"}
                    </th>
                    <th className="px-3 py-2.5 text-left font-semibold">Desejada %</th>
                    <th className="px-3 py-2.5 text-left font-semibold">
                      Aporte para classe (BRL)
                    </th>
                    <th className="px-3 py-2.5 text-left font-semibold">Restrição</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {classes.map((assetClass) => (
                    <tr key={assetClass}>
                      <td className="px-3 py-2 font-medium text-foreground">
                        {labels[assetClass] ?? assetClass}
                      </td>
                      <td className="px-3 py-2">
                        <Input
                          aria-label={`Atual ${labels[assetClass] ?? assetClass}`}
                          inputMode="decimal"
                          value={(currentMode === "AMOUNTS" ? currentAmounts : current)[assetClass] ?? ""}
                          onChange={(e) =>
                            change(
                              currentMode === "AMOUNTS" ? setCurrentAmounts : setCurrent,
                              assetClass,
                              e.target.value,
                            )
                          }
                        />
                      </td>
                      <td className="px-3 py-2">
                        <Input
                          aria-label={`Desejada ${labels[assetClass] ?? assetClass}`}
                          inputMode="decimal"
                          value={desired[assetClass] ?? ""}
                          onChange={(e) => change(setDesired, assetClass, e.target.value)}
                        />
                      </td>
                      <td className="px-3 py-2">
                        <Input
                          aria-label={`Aporte ${labels[assetClass] ?? assetClass}`}
                          inputMode="decimal"
                          disabled={excluded.includes(assetClass)}
                          value={distribution[assetClass] ?? ""}
                          onChange={(e) => change(setDistribution, assetClass, e.target.value)}
                        />
                      </td>
                      <td className="px-3 py-2">
                        <label className="inline-flex cursor-pointer items-center gap-2 whitespace-nowrap text-xs text-muted-foreground">
                          <input
                            type="checkbox"
                            className="h-4 w-4 rounded border-input accent-brand"
                            checked={excluded.includes(assetClass)}
                            onChange={(e) => {
                              setExcluded((old) =>
                                e.target.checked
                                  ? [...old, assetClass]
                                  : old.filter((item) => item !== assetClass),
                              );
                              setDistribution((old) => ({ ...old, [assetClass]: "" }));
                              setResult(null);
                            }}
                          />
                          Não aportar
                        </label>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" size="sm" disabled={busy || classes.length === 0}>
                {busy ? "Calculando…" : "Calcular cenário declarado"}
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void loadSavedDesired()}
              >
                Usar distribuição desejada cadastrada
              </Button>
            </div>

            {error && (
              <p role="alert" className="text-xs font-medium text-destructive">
                {error}
              </p>
            )}

            {result && (
              <div
                role="status"
                className="space-y-2.5 rounded-xl border border-info/30 bg-info/8 p-4 text-xs"
              >
                <p className="font-medium text-foreground">
                  Patrimônio hipotético declarado: {result.portfolio_total} BRL; após aporte:{" "}
                  {result.hypothetical_total_after} BRL. Resultado matemático, sem valoração
                  certificada da carteira real.
                </p>
                <ul className="space-y-1 text-muted-foreground">
                  {result.classes.map((row) => (
                    <li key={row.asset_class}>
                      <strong className="text-foreground">
                        {labels[row.asset_class] ?? row.asset_class}:
                      </strong>{" "}
                      atual declarada {row.declared_current_percent}%, desejada{" "}
                      {row.declared_desired_percent}%, após aporte {row.hypothetical_after_percent}%,
                      diferença {row.hypothetical_deviation_pp} p.p.; aporte declarado{" "}
                      {row.declared_contribution_amount} BRL.
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </form>
        )}
      </SurfaceCardContent>
    </SurfaceCard>
  );
}
