"use client";

import { useEffect, useRef, useState } from "react";
import { APIRequestError, AuthError } from "@/lib/api";
import {
  createSavedScenario, deleteSavedScenario, getSavedScenario, listSavedScenarios, updateSavedScenario,
  type SavedScenarioSummary, type SaveScenarioPayload,
} from "@/lib/savedPlanningScenarios";
import { formatBRDate } from "@/lib/planningLocale";

import { toInitialWealthSelector, toProjectionAssumptions, PlanningInputError, type PlanningInputState } from "./planningForm";
import { seedProjectionInput } from "./projectionTransfer";

type Selection = Pick<SavedScenarioSummary, "id" | "revision"> & { snapshot: string; asOf: string; observedAt: string };
type Creation = { snapshot: string; key: string; payload: SaveScenarioPayload; startedAt: number; expired?: boolean };

const actionClass = "min-h-10 rounded-lg border border-border px-3 py-1 text-sm disabled:opacity-50";

function errorMessage(error: unknown, operation: string) {
  if (error instanceof AuthError) return "Entre na sua conta para acessar os cenários.";
  if (error instanceof PlanningInputError) return error.message;
  if (error instanceof APIRequestError) {
    if (error.status === 403) return "Esta sessão não pode acessar os cenários.";
    if (error.status === 404) return "Cenário indisponível. Atualize a lista.";
    if (error.status === 409 && operation === "retomar") return "O cenário salvo é incompatível com a versão atual.";
    if (error.status === 409) return "O cenário mudou ou o salvamento anterior está em conflito. Atualize a lista e confira o cenário antes de tentar novamente.";
    if (error.status === 422) return "Revise o nome e as premissas declaradas.";
  }
  return `Não foi possível ${operation}. Confira a conexão e tente novamente.`;
}

export function SavedScenarios({ input, onResume }: {
  input: PlanningInputState;
  onResume: (input: PlanningInputState) => void;
}) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [selection, setSelection] = useState<Selection | null>(null);
  const [items, setItems] = useState<SavedScenarioSummary[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [confirmation, setConfirmation] = useState<SavedScenarioSummary | null>(null);
  const operation = useRef<AbortController | null>(null);
  const creation = useRef<Creation | null>(null);
  const currentInput = useRef(input);
  const [initialSnapshot] = useState(() => JSON.stringify(input));
  const snapshot = JSON.stringify([name, input]);
  const dirty = selection ? selection.snapshot !== snapshot : Boolean(name) || JSON.stringify(input) !== initialSnapshot;

  useEffect(() => () => { operation.current?.abort(); operation.current = null; }, []);
  useEffect(() => { currentInput.current = input; }, [input]);

  async function run(label: string, work: (signal: AbortSignal) => Promise<void>) {
    if (operation.current) return;
    const controller = new AbortController();
    operation.current = controller;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await work(controller.signal);
    } catch (caught) {
      if (!controller.signal.aborted) setError(errorMessage(caught, label));
    } finally {
      if (operation.current === controller) {
        operation.current = null;
        setBusy(false);
      }
    }
  }

  async function refresh(signal: AbortSignal) {
    const list = await listSavedScenarios(signal);
    if (!signal.aborted) setItems(list);
  }

  async function reviewList(signal: AbortSignal) {
    await refresh(signal);
    if (!signal.aborted && creation.current?.expired) {
      creation.current = null;
      setMessage("Confira a lista antes de iniciar outro salvamento.");
    }
  }

  function show() {
    setOpen(true);
    void run("listar os cenários", refresh);
  }

  function save(update: boolean) {
    void run("salvar o cenário", async signal => {
      const trimmed = name.trim();
      if (!trimmed || [...trimmed].length > 120) {
        setError("Informe um nome de 1 a 120 caracteres.");
        return;
      }
      if (input.source !== "USER_PROVIDED_SCENARIO") {
        setError("Use patrimônio inicial declarado para salvar o cenário.");
        return;
      }
      const now = new Date();
      const reusable = !update && creation.current?.snapshot === snapshot ? creation.current : null;
      if (reusable && now.getTime() - reusable.startedAt >= 24 * 60 * 60 * 1000) {
        reusable.expired = true;
        setError("A janela de reenvio terminou. Atualize a lista antes de iniciar um novo salvamento.");
        return;
      }
      const savedInput: PlanningInputState | null = update && selection ? JSON.parse(selection.snapshot)[1] : null;
      const wealth = toInitialWealthSelector(input, now);
      const assumptions = toProjectionAssumptions(input, now);
      if (selection && savedInput && !input.asOfDate.trim() && !savedInput.asOfDate.trim()) {
        assumptions.as_of_date = selection.asOf;
      }
      if (selection && savedInput && wealth.source === "USER_PROVIDED_SCENARIO"
        && !input.observedAt.trim() && !savedInput.observedAt.trim()) {
        wealth.observed_at = selection.observedAt;
      }
      const payload = reusable?.payload ?? {
        name: trimmed, projection: { initial_wealth: wealth, assumptions },
      };
      const observedAt = payload.projection.initial_wealth.source === "USER_PROVIDED_SCENARIO"
        ? payload.projection.initial_wealth.observed_at : "";
      const temporal = { asOf: payload.projection.assumptions.as_of_date, observedAt };
      if (update && selection) {
        const saved = await updateSavedScenario(selection.id, selection.revision, payload, signal);
        if (signal.aborted) return;
        setSelection({ id: saved.id, revision: saved.revision, snapshot, ...temporal });
        setMessage("Cenário atualizado.");
      } else {
        const attempt = reusable ?? { snapshot, key: crypto.randomUUID(), payload, startedAt: now.getTime() };
        creation.current = attempt;
        const receipt = await createSavedScenario(payload, attempt.key, signal);
        if (signal.aborted) return;
        creation.current = null;
        setSelection({ id: receipt.id, revision: receipt.revision, snapshot, ...temporal });
        setMessage("Cenário salvo.");
      }
      await refresh(signal);
    });
  }

  function resume(item: SavedScenarioSummary) {
    if (dirty && !window.confirm("Retomar este cenário e descartar as alterações não salvas?")) return;
    void run("retomar", async signal => {
      const saved = await getSavedScenario(item.id, signal);
      if (signal.aborted) return;
      if (currentInput.current !== input) {
        setError("As premissas mudaram durante a consulta. Selecione o cenário novamente para retomar.");
        return;
      }
      const restored = seedProjectionInput({ request: saved.projection, submittedAt: new Date() }, true);
      if (!restored || saved.projection.initial_wealth.source !== "USER_PROVIDED_SCENARIO") {
        setError("As premissas salvas não podem ser restauradas com a precisão necessária.");
        return;
      }
      creation.current = null;
      onResume(restored);
      setName(saved.name);
      setSelection({
        id: saved.id, revision: saved.revision, snapshot: JSON.stringify([saved.name, restored]),
        asOf: saved.projection.assumptions.as_of_date, observedAt: saved.projection.initial_wealth.observed_at,
      });
      setMessage("Cenário retomado. Revise as premissas antes de executar a projeção.");
    });
  }

  function remove(item: SavedScenarioSummary) {
    void run("excluir o cenário", async signal => {
      await deleteSavedScenario(item.id, item.revision, signal);
      if (signal.aborted) return;
      if (selection?.id === item.id) setSelection(null);
      setConfirmation(null);
      setItems(current => current?.filter(candidate => candidate.id !== item.id) ?? null);
      setMessage("Cenário excluído.");
      await refresh(signal);
    });
  }

  return (
    <section aria-label="Meus cenários" className="my-4 space-y-3 rounded-xl border border-border p-3 sm:p-4">
      {!open ? <button type="button" className={actionClass} onClick={show}>Meus cenários</button> : <>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold">Meus cenários</h3>
          <button type="button" className={actionClass} disabled={busy} onClick={() => void run("listar os cenários", reviewList)}>Atualizar lista</button>
        </div>
        <label className="block text-sm">
          Nome do cenário
          <input className="mt-1 block w-full rounded-lg border border-border bg-background px-3 py-2"
            value={name} onChange={event => setName(event.target.value)} disabled={busy} />
        </label>
        <p className="text-sm text-muted-foreground">O salvamento guarda as hipóteses da projeção, inclusive taxas adotadas e a data-base efetiva.</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={actionClass} disabled={busy} onClick={() => save(false)}>Salvar {selection ? "como novo cenário" : "cenário"}</button>
          {selection && <button type="button" className={actionClass} disabled={busy || !dirty} onClick={() => save(true)}>Atualizar cenário</button>}
        </div>
        {selection && <p className="break-words text-sm">Data-base salva {formatBRDate(selection.asOf)} · Revisão {selection.revision}
          <span className="block text-muted-foreground">Instante declarado {selection.observedAt}</span>
        </p>}
        {dirty && <p className="text-sm text-muted-foreground">Alterações não salvas</p>}
        {busy && <p role="status">Carregando cenários…</p>}
        {error && <p role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}
        {items?.length === 0 && <p>Nenhum cenário salvo.</p>}
        {!!items?.length && <ul className="divide-y divide-border">
          {items.map(item => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <div className="min-w-0 max-w-full [overflow-wrap:anywhere]">
              <span className="font-medium">{item.name}</span>
              <p className="text-sm text-muted-foreground">{formatBRDate(item.updated_at.slice(0, 10))} · Revisão {item.revision}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="button" className={actionClass} disabled={busy} onClick={() => resume(item)}>Retomar</button>
              <button type="button" className={actionClass} disabled={busy} onClick={() => setConfirmation(item)}>Excluir</button>
            </div>
          </li>)}
        </ul>}
        {confirmation && <div role="group" aria-label="Confirmar exclusão" className="space-y-2 border-t border-border pt-2">
          <p className="break-words">Excluir definitivamente “{confirmation.name}”?</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={actionClass} disabled={busy} onClick={() => remove(confirmation)}>Confirmar exclusão</button>
            <button type="button" className={actionClass} disabled={busy} onClick={() => setConfirmation(null)}>Cancelar</button>
          </div>
        </div>}
      </>}
    </section>
  );
}
