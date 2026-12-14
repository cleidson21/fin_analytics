"use client";

import { useEffect, useState } from "react";
import { APIRequestError, requestFromAPI } from "@/lib/api";

export type ObservedCompositionState = "AVAILABLE" | "PARTIAL" | "UNAVAILABLE" | "BLOCKED";

export interface ObservedCompositionCoverage {
  included: number;
  source_rows: number;
  excluded: number;
}

export interface ObservedCompositionClassItem {
  asset_class: string;
  value: string;
  share_percent: string | null;
}

export interface ObservedCompositionPositionItem {
  asset_id: string;
  source_label: string;
  asset_class: string;
  value: string;
  share_percent: string | null;
}

export interface ObservedCompositionExcludedRow {
  source_line_no: number | null;
  reason: string;
}

export interface ObservedCompositionResponse {
  state: ObservedCompositionState;
  reason?: string;
  authority: string;
  derived_authority?: string;
  certified_10_5_b: boolean;
  account_id?: string;
  run_id?: string;
  source_sha256?: string;
  reference_date?: string;
  reference_kind?: string;
  export_scope?: string | null;
  currency?: string;
  denominator?: string;
  coverage?: ObservedCompositionCoverage;
  observed_subtotal?: string;
  excluded?: ObservedCompositionExcludedRow[];
  by_class?: ObservedCompositionClassItem[];
  top_positions?: ObservedCompositionPositionItem[];
  top5_concentration_percent?: string | null;
}

export interface UseObservedCompositionResult {
  data: ObservedCompositionResponse | null;
  isLoading: boolean;
  errorStatus: number | null;
}

export function formatCurrencyAmount(value: string | number | null | undefined, currency?: string | null): string {
  if (value === null || value === undefined || value === "") return "Indisponível";
  const num = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(num)) return String(value);
  const formatted = num.toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  if (!currency) return formatted;
  if (currency === "BRL") return `R$ ${formatted}`;
  if (currency === "USD") return `US$ ${formatted}`;
  if (currency === "EUR") return `€ ${formatted}`;
  return `${currency} ${formatted}`;
}

export function translateObservedCompositionReason(reason?: string | null): string {
  if (!reason) return "Composição indisponível para a referência atual.";
  const map: Record<string, string> = {
    NO_CONFIRMED_SOURCE_SNAPSHOT: "Nenhuma importação confirmada de posições do MyProfit foi encontrada.",
    MULTIPLE_PORTFOLIO_SCOPES: "Existem múltiplas contas de carteira no escopo; a consolidação automática foi bloqueada.",
    SOURCE_EVIDENCE_INCOMPLETE: "O arquivo de origem não possui evidência completa de integridade ou linhas de staging.",
    STAGING_INVALID: "Os dados armazenados no staging da última importação estão em formato inválido.",
    POSITION_IDENTITY_AMBIGUOUS: "Há posições com identificação ambígua na referência selecionada.",
    POSITION_PROVENANCE_INVALID: "A procedência de uma ou mais posições não pôde ser confirmada.",
    NO_ELIGIBLE_SOURCE_VALUES: "Nenhuma posição da última importação possui valor e moeda informados.",
    NO_HOMOGENEOUS_PRESENTATION_CURRENCY: "As posições usam moedas diferentes sem conversão homogênea disponível.",
    QUANTITY_MISMATCH: "Divergência entre a quantidade do arquivo e a posição registrada.",
    VALUE_OR_CURRENCY_UNPROVEN: "Valor atual ou moeda de apresentação ausente no arquivo.",
  };
  return map[reason] ?? reason;
}

export function useObservedComposition(
  options: { asOf?: string; topN?: number } = {},
): UseObservedCompositionResult {
  const { asOf, topN = 5 } = options;
  const [data, setData] = useState<ObservedCompositionResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setErrorStatus(null);

    const params = new URLSearchParams();
    if (asOf) params.set("as_of", asOf);
    params.set("top_n", String(Math.min(20, Math.max(1, topN))));

    requestFromAPI<ObservedCompositionResponse>(
      `/investments/observed-composition?${params.toString()}`,
      { signal: controller.signal },
    )
      .then((payload) => {
        if (!controller.signal.aborted) {
          setData(payload);
        }
      })
      .catch((caught: unknown) => {
        if (
          controller.signal.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        setData(null);
        setErrorStatus(caught instanceof APIRequestError ? caught.status : 500);
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoading(false);
      });

    return () => controller.abort();
  }, [asOf, topN]);

  return { data, isLoading, errorStatus };
}
