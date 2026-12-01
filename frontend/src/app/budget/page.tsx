"use client";

import { useCallback, useEffect, useState } from "react";
import { Wallet } from "lucide-react";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import { APIRequestError } from "@/lib/api";
import { getCurrentMonth } from "@/lib/period";

type Category = { provider: string; name: string; display_name?: string };
type BudgetRow = {
  category_provider: string; category_name: string; limit_brl: string | null;
  category_display_name?: string;
  revision: number; realized_brl: string | null; remaining_brl: string | null;
  exceeded_brl: string | null; used_percent: string | null;
  uncovered_count: number; provisional: boolean;
};
type Budget = { month: string; partial_month: boolean; planned_brl: string | null;
  realized_brl: string | null; provisional: boolean; categories: BudgetRow[] };
const field = "w-full rounded-lg border border-input bg-background px-3 py-2 text-foreground";

export default function MonthlyBudgetPage() {
  const [month, setMonth] = useState(getCurrentMonth);
  const [budget, setBudget] = useState<Budget | null>(null);
  const [catalog, setCatalog] = useState<Category[]>([]);
  const [selected, setSelected] = useState("");
  const [limit, setLimit] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("Carregando orçamento…");
  const [revision, setRevision] = useState(0);

  const load = useCallback(async (signal: AbortSignal) => {
    setStatus("Carregando orçamento…");
    try {
      const [data, categories] = await Promise.all([
        requestLedgerFromAPI<Budget>(`/budget/monthly/${month}`, { signal }),
        requestLedgerFromAPI<Category[]>("/budget/monthly/categories", { signal }),
      ]);
      setBudget(data);
      setCatalog(categories);
      setStatus("");
    } catch (error) {
      if (signal.aborted) return;
      setBudget(null);
      setStatus(error instanceof APIRequestError && error.status === 503
        ? "O orçamento aguarda a atualização do banco desta instalação."
        : "Não foi possível consultar o orçamento.");
    }
  }, [month]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load, revision]);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const category = catalog.find((item) => `${item.provider}\u0000${item.name}` === selected);
    if (!category || busy) return;
    const previous = budget?.categories.find((item) => item.category_provider === category.provider && item.category_name === category.name);
    setBusy(true);
    try {
      await requestLedgerFromAPI(`/budget/monthly/limits`, {
        method: "PUT",
        body: JSON.stringify({ month, category_provider: category.provider, category_name: category.name,
          limit_brl: limit, expected_revision: previous?.revision ?? 0 }),
      });
      setLimit("");
      setStatus("Limite salvo.");
      setRevision((value) => value + 1);
    } catch (error) {
      setStatus(error instanceof APIRequestError && error.status === 409
        ? "O limite mudou em outra sessão. Recarregue antes de editar."
        : "Não foi possível salvar o limite.");
    } finally {
      setBusy(false);
    }
  }

  return <PageLayout title="Orçamento mensal" subtitle="Limites planejados e despesas governadas por competência">
    <div className="max-w-4xl space-y-5">
      <label className="block max-w-xs space-y-1 text-sm"><span>Competência</span>
        <input type="month" value={month} onChange={(event) => setMonth(event.target.value)} className={field} />
      </label>
      {status && <p role="status" className="text-sm text-muted-foreground">{status}</p>}
      {budget && <>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-border bg-card p-4"><p className="text-sm text-muted-foreground">Limites planejados</p><p className="font-semibold">{budget.planned_brl ?? "Sem limites"}</p></div>
          <div className="rounded-xl border border-border bg-card p-4"><p className="text-sm text-muted-foreground">Despesas elegíveis</p><p className="font-semibold">{budget.realized_brl ?? "Cobertura monetária insuficiente"}</p></div>
        </div>
        {(budget.partial_month || budget.provisional) && <p className="text-sm text-muted-foreground">{budget.partial_month ? "Competência em andamento. " : ""}{budget.provisional ? "Inclui transações provisórias." : ""}</p>}
        <form onSubmit={save} className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
          <label className="space-y-1 text-sm"><span>Categoria</span><select required className={field} value={selected} onChange={(event) => { setSelected(event.target.value); setLimit(""); }}>
            <option value="">Selecione</option>{catalog.map((item) => <option key={`${item.provider}:${item.name}`} value={`${item.provider}\u0000${item.name}`}>{item.display_name ?? item.name} · {item.provider === "finanalytics" ? "própria" : item.provider}</option>)}
          </select></label>
          <label className="space-y-1 text-sm"><span>Limite em BRL</span><input required inputMode="decimal" pattern="(0|[1-9][0-9]{0,9})(\.[0-9]{2})?" value={limit} onChange={(event) => setLimit(event.target.value)} className={field} /></label>
          <Button type="submit" disabled={busy}>Salvar limite</Button>
        </form>
        {budget.categories.length === 0 ? <p className="text-sm text-muted-foreground">Sem despesas classificadas ou limites cadastrados nesta competência.</p> :
          <ul className="divide-y divide-border rounded-xl border border-border bg-card">{budget.categories.map((row) => <li key={`${row.category_provider}:${row.category_name}`} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div><p className="font-medium">{row.category_display_name ?? row.category_name}</p><p className="text-xs text-muted-foreground">{row.category_provider}{row.provisional ? " · Provisório" : ""}</p></div>
            <div className="text-right text-sm"><p>Limite {row.limit_brl ?? "não definido"} · Realizado {row.realized_brl ?? "sem cobertura"}</p>
              {row.uncovered_count > 0 && <p>Despesas sem cobertura {row.uncovered_count}</p>}
              {row.limit_brl !== null && <p>{row.exceeded_brl && row.exceeded_brl !== "0" ? `Excedido ${row.exceeded_brl}` : `Restante ${row.remaining_brl}`}{row.used_percent !== null ? ` · ${row.used_percent}% utilizado` : ""}</p>}
              <button type="button" className="text-primary underline" onClick={() => { setSelected(`${row.category_provider}\u0000${row.category_name}`); setLimit(row.limit_brl ?? ""); }}>Editar limite</button>
            </div>
          </li>)}</ul>}
      </>}
      <p className="text-xs text-muted-foreground"><Wallet className="mr-1 inline size-3" />O restante do limite representa apenas planejamento desta competência.</p>
    </div>
  </PageLayout>;
}
