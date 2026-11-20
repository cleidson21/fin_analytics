"use client";

import { useEffect, useRef, useState } from "react";
import { getPlanningSelicReference, type PlanningSelicReference } from "@/lib/planning";
import { formatBRDate, formatLocalISODate } from "@/lib/planningLocale";

type State =
  | { status: "idle" | "loading" | "error" }
  | { status: "ready"; reference: PlanningSelicReference };

const unavailableMessages: Record<Exclude<PlanningSelicReference["status"], "AVAILABLE">, string> = {
  NO_OBSERVATION: "Não há observação elegível na fonte governada.",
  UNCONFIRMED_FRESHNESS: "Frescor não confirmado. A cópia está indisponível.",
  DATE_OUT_OF_SCOPE: "A consulta está disponível apenas para a data-base de hoje.",
  TEMPORALLY_INCOMPATIBLE: "A observação não é compatível com a data-base ou com o instante da consulta.",
  INVALID_OBSERVATION: "A fonte ou a taxa retornada é incompatível com esta referência.",
};

const actionClass = "min-h-10 rounded-lg border border-border px-2.5 text-xs font-medium text-foreground hover:bg-muted/50 focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60";

function validateReference(result: PlanningSelicReference, asOfDate: string) {
  if (result.as_of_date !== asOfDate) throw new Error("Unexpected Selic reference date");
  const observation = result.observation;
  if (observation) {
    if (observation.provider !== "BCB_SGS" || observation.series_id !== "432"
      || observation.unit !== "PERCENT_PER_YEAR" || typeof observation.value !== "string"
      || !/^-?\d+\.\d{2}$/.test(observation.value)
      || observation.observation_date > asOfDate
      || !(Date.parse(observation.known_from) <= Date.parse(result.consulted_at))) {
      throw new Error("Invalid Selic observation");
    }
    formatBRDate(observation.observation_date);
  }
  if (result.status === "AVAILABLE" ? !observation || result.freshness !== "CURRENT"
    : !Object.hasOwn(unavailableMessages, result.status)) {
    throw new Error("Invalid Selic availability");
  }
}

export function SelicReference({ asOfDate, currentReturn, onAdopt }: {
  asOfDate: string | null;
  currentReturn: string;
  onAdopt: (percentage: string) => void;
}) {
  const [state, setState] = useState<State>({ status: "idle" });
  const [adopted, setAdopted] = useState<{ percentage: string; date: string } | null>(null);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);

  async function consult() {
    if (!asOfDate || asOfDate !== formatLocalISODate(new Date())) {
      setState({ status: "idle" });
      return;
    }
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setState({ status: "loading" });
    try {
      const reference = await getPlanningSelicReference(asOfDate, abort.signal);
      if (abort.signal.aborted) return;
      if (!reference) throw new Error("Missing Selic response");
      validateReference(reference, asOfDate);
      setState({ status: "ready", reference });
    } catch {
      if (!abort.signal.aborted) setState({ status: "error" });
    }
  }

  const currentDate = asOfDate !== null && asOfDate === formatLocalISODate(new Date());
  const reference = currentDate && state.status === "ready" ? state.reference : null;
  const observation = reference?.observation;
  const percentage = observation?.value.replace(".", ",");

  return (
    <section aria-label="Meta Selic — BCB/SGS 432" className="space-y-2 rounded-xl border border-border bg-muted/25 p-3 text-xs leading-relaxed text-muted-foreground">
      <h3 className="font-semibold text-foreground">Meta Selic — BCB/SGS 432</h3>
      <p>Taxa de política monetária. A adoção cria uma hipótese de simulação, sem previsão de rendimento.</p>
      {!currentDate ? <p>{unavailableMessages.DATE_OUT_OF_SCOPE}</p> : (
        <>
          {state.status === "loading" ? <p role="status">Consultando referência…</p> : null}
          {state.status === "error" ? <p role="status">Não foi possível ler a referência governada.</p> : null}
          {observation ? (
            <p>
              <strong className="text-foreground">{percentage}% a.a.</strong>
              {" · "}{formatBRDate(observation.observation_date)} · Banco Central do Brasil
            </p>
          ) : null}
          {reference ? <p role="status">{reference.status === "AVAILABLE"
            ? "Frescor confirmado na consulta."
            : unavailableMessages[reference.status]}</p> : null}
          <div className="flex flex-wrap gap-2">
            <button type="button" className={actionClass} onClick={() => void consult()} disabled={state.status === "loading"}>
              {state.status === "idle" ? "Consultar referência" : "Consultar novamente"}
            </button>
            {reference?.status === "AVAILABLE" && observation && percentage !== undefined ? (
              <button type="button" className={actionClass} onClick={() => {
                if (asOfDate !== formatLocalISODate(new Date())) { setState({ status: "idle" }); return; }
                setAdopted({ percentage, date: observation.observation_date });
                onAdopt(percentage);
              }}>Usar como hipótese</button>
            ) : null}
          </div>
        </>
      )}
      {currentDate && adopted ? (
        <p role="status">
          {currentReturn === adopted.percentage ? "Hipótese copiada da meta Selic" : "Retorno editado. Referência originalmente copiada"}
          {" · "}{adopted.percentage}% a.a. · {formatBRDate(adopted.date)}.
        </p>
      ) : null}
    </section>
  );
}
