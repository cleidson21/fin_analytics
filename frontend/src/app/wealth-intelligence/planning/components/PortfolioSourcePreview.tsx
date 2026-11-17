"use client";

import { useEffect, useRef, useState } from "react";
import { APIRequestError } from "@/lib/api";
import { getPortfolioSourcePreview, type InitialWealthFact, type PortfolioSourcePreview } from "@/lib/planning";
import { formatBRDate, formatBRLDecimalString, formatReferenceMonth } from "@/lib/planningLocale";
import { resolveAsOfDate } from "./planningForm";

type PreviewState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "invalid-date" }
  | { status: "ready"; preview: PortfolioSourcePreview }
  | { status: "empty" | "unavailable" | "forbidden" | "error"; message: string };

function failureState(error: unknown): PreviewState {
  if (error instanceof APIRequestError) {
    if (error.status === 403) return { status: "forbidden", message: "Acesso à origem patrimonial não autorizado." };
    if (error.code === "PORTFOLIO_PREVIEW_NO_DATA") {
      return { status: "empty", message: "Não há dados patrimoniais elegíveis nesta fonte." };
    }
    if (error.code === "PORTFOLIO_PREVIEW_NO_ELIGIBLE_AS_OF") {
      return { status: "empty", message: "Não há patrimônio elegível para esta data-base. Versões importadas depois dela ficam fora da consulta." };
    }
    if (error.status === 422) return { status: "unavailable", message: "A fonte patrimonial está indisponível para esta consulta." };
  }
  return { status: "error", message: "Não foi possível consultar a origem patrimonial. Tente novamente." };
}

export function usePortfolioSourcePreview(enabled: boolean, asOfDateInput: string) {
  const [revision, setRevision] = useState(0);
  const [entry, setEntry] = useState<{ key: string; state: PreviewState } | null>(null);
  const controller = useRef<AbortController | null>(null);
  let asOfDate: string | null = null;
  try { asOfDate = resolveAsOfDate(asOfDateInput, new Date()); } catch { /* Form validation remains authoritative. */ }
  const key = enabled && asOfDate ? `${asOfDate}:${revision}` : null;

  useEffect(() => {
    if (!key || !asOfDate) return;
    const abort = new AbortController();
    controller.current = abort;
    getPortfolioSourcePreview(asOfDate, abort.signal).then(
      preview => { if (!abort.signal.aborted) setEntry({ key, state: { status: "ready", preview } }); },
      error => { if (!abort.signal.aborted) setEntry({ key, state: failureState(error) }); },
    );
    return () => abort.abort();
  }, [key, asOfDate]);

  function refresh() {
    controller.current?.abort();
    setRevision(value => value + 1);
  }

  function invalidate() {
    controller.current?.abort();
    if (key) setEntry({ key, state: { status: "unavailable",
      message: "Consulte novamente a prévia após a falha ao validar a origem no cálculo." } });
  }

  const state: PreviewState = !enabled ? { status: "idle" }
    : !asOfDate ? { status: "invalid-date" }
    : entry?.key === key ? entry.state : { status: "loading" };
  return { state, refresh, invalidate };
}

export function PortfolioPreview({ state: queryState, onRefresh }: { state: PreviewState; onRefresh: () => void }) {
  let state = queryState;
  let amount: string | undefined;
  if (state.status === "ready") {
    try { amount = formatBRLDecimalString(state.preview.amount); }
    catch { state = { status: "unavailable", message: "Prévia indisponível. A precisão recebida não atende ao contrato de apresentação monetária." }; }
  }
  if (state.status === "idle") return null;
  return (
    <section aria-label="Prévia patrimonial MyProfit" aria-live="polite" aria-busy={state.status === "loading"}
      className="min-w-0 rounded-xl border border-border bg-muted/20 p-4 text-sm">
      {state.status === "loading" ? <p>Consultando patrimônio MyProfit…</p>
        : state.status === "invalid-date" ? <p>Informe uma data-base válida para consultar a prévia.</p>
        : state.status === "ready" ? (
          <>
            <p className="text-muted-foreground">Patrimônio de investimentos MyProfit · Disponível</p>
            <p className="my-1 break-words text-lg font-semibold">{amount}</p>
            <p>Competência {formatReferenceMonth(state.preview.reference_month)} · BRL</p>
            <p className="text-xs text-muted-foreground">Data-base consultada {formatBRDate(state.preview.as_of_date)}</p>
            <p className="mt-2 text-xs text-muted-foreground">A origem será consultada novamente ao executar a projeção.</p>
          </>
        ) : <p role={state.status === "error" || state.status === "forbidden" ? "alert" : "status"}>{state.message}</p>}
      {state.status !== "loading" && state.status !== "invalid-date" && state.status !== "forbidden" ? (
        <button type="button" onClick={onRefresh} className="mt-3 min-h-10 rounded-lg border border-border px-3">
          Atualizar prévia
        </button>
      ) : null}
    </section>
  );
}

function normalizedDecimal(value: string) {
  const [integer, fraction = ""] = value.split(".");
  const normalized = `${integer.replace(/^(-?)0+(?=\d)/, "$1")}.${fraction.replace(/0+$/, "")}`;
  return normalized === "-0." ? "0." : normalized;
}

export function portfolioPreviewChanged(preview: PortfolioSourcePreview, fact: InitialWealthFact, asOfDate: string) {
  return preview.as_of_date !== asOfDate || normalizedDecimal(preview.amount) !== normalizedDecimal(fact.amount)
    || preview.reference_month !== fact.as_of.reference_month || preview.source_type !== fact.provenance.source_type
    || preview.snapshot_version_updated_at !== fact.provenance.updated_at;
}
