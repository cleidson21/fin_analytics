"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type ClassWeight = { asset_class: string; percent: string };
type Target = { state: "PENDING_MIGRATION" | "NOT_DEFINED" | "ACTIVE"; revision: number;
  classes: ClassWeight[]; recognized_classes: string[]; updated_at?: string };
type History = { state: string; revisions: { revision: number; classes: ClassWeight[]; changed_at: string }[] };

const LABELS: Record<string, string> = {
  FIXED_INCOME: "Renda Fixa", STOCK: "Ações", FII: "FIIs", BDR: "BDRs",
  ETF_GLOBAL: "ETFs Globais", CRYPTO: "Cripto", OTHER: "Outros",
};

export function DesiredAllocationPanel() {
  const { user, token } = useAuth();
  const [target, setTarget] = useState<Target | null>(null);
  const [history, setHistory] = useState<History | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!user || !token) { setTarget(null); setHistory(null); setDraft({}); return; }
    const controller = new AbortController();
    Promise.all([
      requestFromAPI<Target>("/investments/desired-allocation", { signal: controller.signal }),
      requestFromAPI<History>("/investments/desired-allocation/revisions", { signal: controller.signal }),
    ]).then(([value, revisions]) => {
      if (controller.signal.aborted) return;
      setTarget(value); setHistory(revisions);
      setDraft(Object.fromEntries(value.classes.map(item => [item.asset_class, item.percent])));
      setError("");
    }).catch(() => { if (!controller.signal.aborted) setError("Distribuição desejada indisponível neste escopo."); });
    return () => controller.abort();
  }, [user, token]);

  async function save() {
    if (!target || target.state === "PENDING_MIGRATION" || saving) return;
    setSaving(true); setError("");
    try {
      const classes = Object.entries(draft).filter(([, percent]) => percent.trim() !== "")
        .map(([asset_class, percent]) => ({ asset_class, percent: percent.trim() }));
      const updated = await requestFromAPI<Target>("/investments/desired-allocation", {
        method: "PUT", body: JSON.stringify({ expected_revision: target.revision, classes }),
      });
      setTarget({ ...updated, recognized_classes: target.recognized_classes });
      const revisions = await requestFromAPI<History>("/investments/desired-allocation/revisions");
      setHistory(revisions);
    } catch { setError("Não foi possível salvar. Confira a soma exata de 100% e a revisão atual antes de tentar novamente."); }
    finally { setSaving(false); }
  }

  return <section className="rounded-xl border border-border bg-card p-4" aria-label="Distribuição patrimonial desejada">
    <h2 className="text-lg font-semibold">Distribuição desejada por classe</h2>
    <p className="mt-1 text-sm text-muted-foreground">Premissa declarada por você. Não representa a composição observada nem produz ordens de rebalanceamento.</p>
    {!user && <p role="status" className="mt-2 text-sm">Entre na sua conta para consultar a distribuição.</p>}
    {user && !target && !error && <p role="status" className="mt-2 text-sm">Carregando distribuição…</p>}
    {target?.state === "PENDING_MIGRATION" && <p role="status" className="mt-2 text-sm">Cadastro aguardando ativação da migration autorizada em uma etapa futura.</p>}
    {target && target.state !== "PENDING_MIGRATION" && <>
      <p className="mt-2 text-sm">{target.state === "NOT_DEFINED" ? "Nenhuma distribuição cadastrada." : `Revisão ${target.revision} · atualizada em ${target.updated_at}`}</p>
      <p className="mt-2 text-sm text-muted-foreground">Comparação com a composição atual indisponível: as posições MyProfit ainda não têm valoração e escopo integralmente certificados.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {target.recognized_classes.map(assetClass => <label key={assetClass} className="flex flex-col gap-1 text-sm">
          {LABELS[assetClass] ?? assetClass} (%)
          <input type="text" inputMode="decimal" value={draft[assetClass] ?? ""}
            onChange={event => setDraft(previous => ({ ...previous, [assetClass]: event.target.value }))}
            placeholder="Não incluída" className="rounded-md border border-input bg-background px-3 py-2" />
        </label>)}
      </div>
      <button type="button" onClick={save} disabled={saving} className="mt-4 rounded-md border border-border px-3 py-2 text-sm disabled:opacity-50">
        {saving ? "Salvando…" : "Salvar distribuição de 100%"}
      </button>
      {history && history.revisions.length > 0 && <details className="mt-3 text-sm"><summary>Revisões anteriores</summary>
        <ul className="mt-2 space-y-1">{history.revisions.map(item => <li key={item.revision}>Revisão {item.revision} · {item.changed_at} · {item.classes.map(weight => `${LABELS[weight.asset_class] ?? weight.asset_class} ${weight.percent}%`).join(", ")}</li>)}</ul>
      </details>}
    </>}
    {error && <p role="alert" className="mt-2 text-sm">{error}</p>}
  </section>;
}
