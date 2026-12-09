"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

const labels: Record<string, string> = {
  FIXED_INCOME: "Renda Fixa", STOCK: "Ações", FII: "FIIs", ETF_GLOBAL: "ETFs Globais",
  BDR: "BDRs", CRYPTO: "Cripto", OTHER: "Outros",
};
type ClassRow = { asset_class: string; declared_current_percent: string;
  declared_desired_percent: string; declared_current_amount: string;
  declared_contribution_amount: string; hypothetical_after_amount: string;
  hypothetical_after_percent: string; hypothetical_deviation_pp: string };
type Simulation = { state: string; scenario_only: boolean; portfolio_total: string;
  contribution_total: string; hypothetical_total_after: string; declared_input_mode: string; classes: ClassRow[] };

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
    if (!user || !token) { setClasses([]); setResult(null); setCurrent({}); setCurrentAmounts({}); setDesired({}); setDistribution({}); setExcluded([]); return; }
    const controller = new AbortController();
    requestFromAPI<{ recognized_classes: string[] }>("/investments/allocation/manual-simulation/classes",
      { signal: controller.signal }).then(data => { if (!controller.signal.aborted) setClasses(data.recognized_classes); })
      .catch(() => { if (!controller.signal.aborted) setError("Classes de ativos indisponíveis."); });
    return () => controller.abort();
  }, [user, token]);

  function change(setter: React.Dispatch<React.SetStateAction<Record<string, string>>>, key: string, value: string) {
    setter(old => ({ ...old, [key]: value })); setResult(null); setError("");
  }

  async function loadSavedDesired() {
    setResult(null); setError("");
    try {
      const saved = await requestFromAPI<{ state: string; classes: { asset_class: string; percent: string }[] }>(
        "/investments/desired-allocation");
      if (saved.state !== "ACTIVE") { setError("Nenhuma distribuição desejada cadastrada está disponível."); return; }
      setDesired(Object.fromEntries(saved.classes.map(item => [item.asset_class, item.percent])));
    } catch { setError("Distribuição cadastrada indisponível; informe os percentuais manualmente."); }
  }

  async function simulate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (busy) return;
    setBusy(true); setResult(null); setError("");
    const percentages = (values: Record<string, string>) => Object.entries(values)
      .filter(([, value]) => value.trim()).map(([asset_class, percent]) => ({ asset_class, percent: percent.trim() }));
    try {
      const model = await requestFromAPI<Simulation>("/investments/allocation/manual-simulation", {
        method: "POST", body: JSON.stringify({ portfolio_total: currentMode === "AMOUNTS" ? null : principal.trim(),
          contribution_total: contribution.trim(), current: currentMode === "PERCENTAGES" ? percentages(current) : [],
          current_amounts: currentMode === "AMOUNTS" ? Object.entries(currentAmounts).filter(([, value]) => value.trim())
            .map(([asset_class, amount]) => ({ asset_class, amount: amount.trim() })) : [],
          desired: percentages(desired), excluded_classes: excluded,
          contributions: Object.entries(distribution).filter(([, value]) => value.trim())
            .map(([asset_class, amount]) => ({ asset_class, amount: amount.trim() })) }),
      });
      setResult(model);
    } catch { setError("Premissas inválidas: confira valores, classes, soma de 100% da distribuição desejada, aporte e restrições declaradas."); }
    finally { setBusy(false); }
  }

  return <section className="rounded-xl border border-border bg-card p-4" aria-label="Simulador manual de alocação">
    <h2 className="text-lg font-semibold">Simulação manual de alocação</h2>
    <p className="mt-1 text-sm text-muted-foreground">Cenário hipotético somente com valores informados por você. Nenhuma posição real, meta ou ordem é alterada.</p>
    {!user ? <p role="status">Entre na sua conta para simular.</p> : <form onSubmit={simulate} className="mt-4 space-y-4">
      <label className="block text-sm">Base atual declarada
        <select aria-label="Base atual declarada" className="ml-2 rounded border border-input bg-background p-2" value={currentMode}
          onChange={e => { setCurrentMode(e.target.value as "PERCENTAGES" | "AMOUNTS"); setResult(null); setError(""); }}>
          <option value="PERCENTAGES">Percentuais e patrimônio total</option>
          <option value="AMOUNTS">Valores por classe</option>
        </select>
      </label>
      <div className="flex flex-wrap gap-3 text-sm">
        {currentMode === "PERCENTAGES" && <label>Patrimônio declarado (BRL)<input aria-label="Patrimônio declarado" className="ml-2 rounded border border-input bg-background p-2" inputMode="decimal" value={principal} onChange={e => { setPrincipal(e.target.value); setResult(null); }} /></label>}
        <label>Aporte declarado (BRL)<input aria-label="Aporte declarado" className="ml-2 rounded border border-input bg-background p-2" inputMode="decimal" value={contribution} onChange={e => { setContribution(e.target.value); setResult(null); }} /></label>
      </div>
      {currentMode === "AMOUNTS" && <p className="text-sm text-muted-foreground">O patrimônio hipotético será a soma dos valores declarados por classe. Não são lidas posições reais.</p>}
      <button type="button" className="rounded border border-border px-3 py-2 text-sm" onClick={() => void loadSavedDesired()}>Usar distribuição desejada cadastrada</button>
      <div className="overflow-x-auto"><table className="w-full min-w-[620px] text-sm">
        <thead><tr><th className="p-2 text-left">Classe</th><th className="p-2">{currentMode === "AMOUNTS" ? "Valor atual hipotético (BRL)" : "Atual declarada %"}</th><th className="p-2">Desejada %</th><th className="p-2">Aporte para classe (BRL)</th><th className="p-2">Restrição</th></tr></thead>
        <tbody>{classes.map(assetClass => <tr key={assetClass} className="border-t border-border">
          <td className="p-2">{labels[assetClass] ?? assetClass}</td>
          <td className="p-2"><input aria-label={`Atual ${labels[assetClass] ?? assetClass}`} className="w-full rounded border border-input bg-background p-2" inputMode="decimal" value={(currentMode === "AMOUNTS" ? currentAmounts : current)[assetClass] ?? ""} onChange={e => change(currentMode === "AMOUNTS" ? setCurrentAmounts : setCurrent, assetClass, e.target.value)} /></td>
          <td className="p-2"><input aria-label={`Desejada ${labels[assetClass] ?? assetClass}`} className="w-full rounded border border-input bg-background p-2" inputMode="decimal" value={desired[assetClass] ?? ""} onChange={e => change(setDesired, assetClass, e.target.value)} /></td>
          <td className="p-2"><input aria-label={`Aporte ${labels[assetClass] ?? assetClass}`} className="w-full rounded border border-input bg-background p-2" inputMode="decimal" disabled={excluded.includes(assetClass)} value={distribution[assetClass] ?? ""} onChange={e => change(setDistribution, assetClass, e.target.value)} /></td>
          <td className="p-2"><label className="whitespace-nowrap"><input type="checkbox" checked={excluded.includes(assetClass)} onChange={e => { setExcluded(old => e.target.checked ? [...old, assetClass] : old.filter(item => item !== assetClass)); setDistribution(old => ({ ...old, [assetClass]: "" })); setResult(null); }} /> Não aportar</label></td>
        </tr>)}</tbody>
      </table></div>
      <button type="submit" disabled={busy || classes.length === 0} className="rounded border border-border px-3 py-2 text-sm disabled:opacity-50">{busy ? "Calculando…" : "Calcular cenário declarado"}</button>
      {error && <p role="alert">{error}</p>}
      {result && <div role="status" className="space-y-2">
        <p>Patrimônio hipotético declarado: {result.portfolio_total} BRL; após aporte: {result.hypothetical_total_after} BRL. Resultado matemático, sem valoração certificada da carteira real.</p>
        <ul className="space-y-1">{result.classes.map(row => <li key={row.asset_class}>
          {labels[row.asset_class] ?? row.asset_class}: atual declarada {row.declared_current_percent}%, desejada {row.declared_desired_percent}%, após aporte {row.hypothetical_after_percent}%, diferença {row.hypothetical_deviation_pp} p.p.; aporte declarado {row.declared_contribution_amount} BRL.
        </li>)}</ul>
      </div>}
    </form>}
  </section>;
}
