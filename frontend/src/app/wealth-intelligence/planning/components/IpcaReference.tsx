"use client";

import { useEffect, useRef, useState } from "react";
import { getPlanningIpcaReference, type PlanningIpcaReference } from "@/lib/planning";
import { formatBRDate, formatLocalISODate, formatReferenceMonth } from "@/lib/planningLocale";

type State =
  | { status: "idle" | "loading" | "error" }
  | { status: "ready"; reference: PlanningIpcaReference };

const outOfScope = "A consulta está disponível apenas para a data-base de hoje.";
const unavailable = {
  DATE_OUT_OF_SCOPE: outOfScope,
  NO_OBSERVATION: "Não há observação elegível na fonte governada.",
  TEMPORALLY_INCOMPATIBLE: "A observação é incompatível com a data-base ou com o instante da consulta.",
  INVALID_OBSERVATION: "A fonte ou a variação retornada é incompatível com esta referência.",
};

function validateReference(reference: PlanningIpcaReference, date: string) {
  if (reference.as_of_date !== date) throw new Error("Unexpected IPCA reference date");
  const { status, observation, freshness } = reference;
  if (Object.hasOwn(unavailable, status) && observation === null && freshness === null) return;
  const validFreshness = status === "AVAILABLE" ? freshness === "CURRENT"
    : status === "UNCONFIRMED_FRESHNESS" && (freshness === "UNKNOWN" || freshness === "STALE");
  if (!validFreshness || !observation || observation.provider !== "BCB_SGS"
    || observation.series_id !== "433" || observation.source_name !== "IBGE"
    || observation.unit !== "PERCENT_MONTHLY_CHANGE" || typeof observation.value !== "string"
    || !/^-?\d+\.\d{2}$/.test(observation.value) || observation.reference_period_end > date
    || !(Date.parse(observation.known_from) <= Date.parse(reference.consulted_at))) {
    throw new Error("Invalid monthly IPCA observation");
  }
  formatBRDate(observation.reference_period_end);
}

export function IpcaReference({ asOfDate }: { asOfDate: string | null }) {
  const [state, setState] = useState<State>({ status: "idle" });
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function consult() {
    if (!asOfDate || asOfDate !== formatLocalISODate(new Date())) {
      setState({ status: "idle" });
      return;
    }
    request.current?.abort();
    const abort = new AbortController();
    request.current = abort;
    setState({ status: "loading" });
    try {
      const reference = await getPlanningIpcaReference(asOfDate, abort.signal);
      if (abort.signal.aborted) return;
      if (!reference) throw new Error("Missing monthly IPCA response");
      validateReference(reference, asOfDate);
      setState({ status: "ready", reference });
    } catch {
      if (!abort.signal.aborted) setState({ status: "error" });
    }
  }

  const currentDate = asOfDate === formatLocalISODate(new Date());
  const reference = currentDate && state.status === "ready" ? state.reference : null;
  const observation = reference?.observation;
  const message = reference && (reference.status === "AVAILABLE" ? "Frescor confirmado na consulta."
    : reference.status === "UNCONFIRMED_FRESHNESS"
      ? reference.freshness === "STALE" ? "Observação desatualizada." : "Frescor não confirmado."
      : unavailable[reference.status]);

  return (
    <section aria-label="IPCA mensal" className="space-y-2 rounded-xl border border-border bg-muted/25 p-3 text-xs leading-relaxed text-muted-foreground">
      <h3 className="font-semibold text-foreground">IPCA mensal</h3>
      <p>Variação observada no mês. A hipótese anual da projeção é informada separadamente.</p>
      {!currentDate ? <p>{outOfScope}</p> : (
        <>
          <div role="status">
            {state.status === "loading" ? <p>Consultando IPCA mensal…</p> : null}
            {state.status === "error" ? <p>Não foi possível consultar o IPCA mensal.</p> : null}
            {observation ? (
              <p>
                <strong className="text-foreground">{observation.value.replace(".", ",")}% no mês</strong>
                {" · "}Competência {formatReferenceMonth(observation.reference_period_end.slice(0, 7))}
                {" · "}{observation.source_name} / BCB/SGS {observation.series_id}
              </p>
            ) : null}
            {message ? <p>{message}</p> : null}
          </div>
          <button type="button" onClick={() => void consult()} disabled={state.status === "loading"}
            className="min-h-10 rounded-lg border border-border px-2.5 font-medium text-foreground hover:bg-muted/50 focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60">
            Consultar IPCA mensal
          </button>
        </>
      )}
    </section>
  );
}
