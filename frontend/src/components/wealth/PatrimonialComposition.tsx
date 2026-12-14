import Link from "next/link";
import { ArrowUpRight, Building2, ChevronDown } from "lucide-react";

import { formatBRDate, formatBRLDecimalString, formatReferenceMonth } from "@/lib/planningLocale";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { cn } from "@/lib/utils";

export interface PatrimonialCompositionData {
  month?: string;
  reference_date?: string | null;
  coverage: "COMPLETE" | "PARTIAL" | "UNAVAILABLE";
  investment_portfolio: { amount: string; currency: "BRL"; reference_month: string; source: string } | null;
  bank_availability: string | null;
  recognized_liabilities: string | null;
  gross_wealth: string | null;
  net_wealth: string | null;
  reasons?: string[];
}

const reasons: Record<string, string> = {
  NO_MYPROFIT_SAME_MONTH: "Carteira MyProfit da competência indisponível.",
  ASSET_COVERAGE_UNCONFIRMED: "Falta confirmar a data da carteira e a cobertura dos ativos conciliados.",
  LIABILITY_COVERAGE_UNCONFIRMED: "A cobertura das obrigações em aberto ainda não foi confirmada.",
};

export const patrimonialFXReasons: Record<string, string> = {
  FX_SCHEMA_PENDING: "A evidência cambial ainda não está disponível neste banco.",
  FX_UNSUPPORTED_CURRENCY: "A conversão patrimonial ainda está restrita ao dólar americano.",
  FX_BEFORE_SERIES_FLOOR: "A data antecede a cobertura normalizada da série em reais.",
  FX_SOURCE_INTEGRITY: "A taxa não passou na verificação de integridade.",
  FX_RATE_TOO_OLD: "A última taxa disponível excede quatro dias corridos.",
  FX_NO_ELIGIBLE_RATE: "A cobertura consultada não contém uma taxa elegível.",
  FX_ACQUISITION_FAILED: "A aquisição da taxa falhou.",
  FX_ACQUISITION_PARTIAL: "A aquisição da taxa foi incompleta.",
  FX_COVERAGE_INCOMPLETE: "Falta comprovar a cobertura cambial para a data-base.",
};

export function displayWealthAmount(amount: string | null | undefined) {
  return amount == null ? "Indisponível" : formatBRLDecimalString(amount);
}

function getCoverageMeta(data: PatrimonialCompositionData | null | undefined): {
  label: string;
  tone: StatusTone;
} {
  if (data === undefined) return { label: "Carregando", tone: "neutral" };
  if (data === null || data.coverage === "UNAVAILABLE") {
    return { label: "Indisponível", tone: "unavailable" };
  }
  if (data.coverage === "COMPLETE") {
    return { label: "Cobertura completa", tone: "positive" };
  }
  return { label: "Cobertura parcial", tone: "warning" };
}

export function PatrimonialComposition({
  data,
  variant = "full",
  detailLinkLabel = "Ver em Investimentos",
  detailLinkHref = "/wealth/patrimonio",
}: {
  data: PatrimonialCompositionData | null | undefined;
  variant?: "compact" | "full";
  detailLinkLabel?: string;
  detailLinkHref?: string;
}) {
  const portfolio = data?.investment_portfolio;
  const coverage = getCoverageMeta(data);
  const resolvedReasons = (data?.reasons ?? [])
    .map((code) => reasons[code] ?? patrimonialFXReasons[code])
    .filter((message): message is string => Boolean(message));

  const breakdownItems = [
    { label: "Disponibilidades bancárias", raw: data?.bank_availability },
    { label: "Obrigações reconhecidas", raw: data?.recognized_liabilities },
    { label: "Patrimônio bruto", raw: data?.gross_wealth },
    { label: "Patrimônio líquido consolidado", raw: data?.net_wealth },
  ] as const;

  if (variant === "compact") {
    const availableHighlights = breakdownItems.filter((item) => item.raw != null).slice(0, 2);
    const unavailableCount = breakdownItems.filter((item) => item.raw == null).length;

    return (
      <section
        aria-label="Composição patrimonial"
        className="min-w-0 rounded-xl border border-border bg-card text-card-foreground shadow-xs"
      >
        <div className="flex flex-col gap-4 px-4 py-4 sm:px-5 lg:flex-row lg:items-center lg:justify-between">
          {/* Primary focal fact: Observed MyProfit portfolio */}
          <div className="flex min-w-0 items-start gap-3">
            <span
              aria-hidden="true"
              className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-brand/25 bg-brand-subtle text-brand"
            >
              <Building2 className="h-4 w-4" />
            </span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Carteira de investimentos
                </h2>
                <StatusBadge tone={coverage.tone} dot>
                  {coverage.label}
                </StatusBadge>
                <ContextualHelp
                  variant="popover"
                  icon="info"
                  label="Sobre a cobertura patrimonial"
                  title="Carteira observada vs. patrimônio consolidado"
                >
                  <p>
                    O valor exibido reflete apenas a carteira observada no MyProfit na competência
                    indicada e não equivale ao patrimônio líquido consolidado.
                  </p>
                  {resolvedReasons.length > 0 && (
                    <ul className="list-disc pl-4 space-y-1">
                      {resolvedReasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  )}
                </ContextualHelp>
              </div>
              <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                <p
                  className={cn(
                    "financial-figure text-2xl font-semibold tracking-tight",
                    portfolio?.amount == null && data !== undefined
                      ? "text-base font-medium text-unavailable-foreground"
                      : "text-foreground",
                  )}
                >
                  {data === undefined ? "Carregando…" : displayWealthAmount(portfolio?.amount)}
                </p>
                {portfolio && (
                  <span className="text-xs text-muted-foreground">
                    MyProfit · Competência {formatReferenceMonth(portfolio.reference_month)}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Available companion figures + Link to Investments */}
          <div className="flex flex-wrap items-center gap-3 lg:justify-end">
            {availableHighlights.map((item) => (
              <div
                key={item.label}
                className="rounded-lg border border-border-subtle bg-surface/75 px-3 py-2"
              >
                <p className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                  {item.label}
                </p>
                <p className="financial-figure mt-0.5 text-sm font-semibold text-foreground">
                  {displayWealthAmount(item.raw)}
                </p>
              </div>
            ))}

            <Link
              href={detailLinkHref}
              className="inline-flex h-9 items-center gap-1 rounded-lg border border-border bg-surface px-3 text-xs font-medium text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {detailLinkLabel}
              <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5 text-muted-foreground" />
            </Link>
          </div>
        </div>

        {/* Progressive disclosure for unavailable consolidated items, coverage notes & provenance */}
        <details className="group border-t border-border-subtle">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface/60 hover:text-foreground sm:px-5 [&::-webkit-details-marker]:hidden">
            <span>
              Detalhes da consolidação patrimonial
              {unavailableCount > 0 && data !== undefined
                ? ` · ${unavailableCount} indicador${unavailableCount !== 1 ? "es" : ""} indisponíve${unavailableCount !== 1 ? "is" : "l"}`
                : ""}
            </span>
            <ChevronDown
              aria-hidden="true"
              className="h-3.5 w-3.5 shrink-0 transition-transform duration-150 group-open:rotate-180 motion-reduce:transition-none"
            />
          </summary>

          <div className="space-y-3 border-t border-border-subtle bg-surface/40 px-4 py-3.5 sm:px-5">
            <dl className="grid min-w-0 grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {breakdownItems.map((item) => {
                const available = item.raw != null;
                return (
                  <div
                    key={item.label}
                    className="min-w-0 rounded-lg border border-border-subtle bg-card px-3 py-2.5"
                  >
                    <dt className="text-[11px] font-medium text-muted-foreground">{item.label}</dt>
                    <dd
                      className={cn(
                        "financial-figure mt-1 text-sm font-semibold tracking-tight",
                        available
                          ? "text-foreground"
                          : "text-xs font-medium text-unavailable-foreground",
                      )}
                    >
                      {displayWealthAmount(item.raw)}
                    </dd>
                  </div>
                );
              })}
            </dl>

            <div className="space-y-1 text-xs text-muted-foreground">
              {data?.reference_date && (
                <p>Data-base dos registros manuais: {formatBRDate(data.reference_date)}.</p>
              )}
              {data?.coverage === "COMPLETE" && (
                <p>Cobertura confirmada para a data-base.</p>
              )}
              {data?.coverage === "PARTIAL" && (
                <p>
                  Cobertura parcial: a carteira observada no MyProfit não substitui o patrimônio
                  líquido consolidado, que exige saldos, obrigações e custódias conciliados.
                </p>
              )}
              {resolvedReasons.length > 0 && (
                <ul className="space-y-1 pt-0.5">
                  {resolvedReasons.map((message) => (
                    <li key={message} className="flex items-start gap-1.5">
                      <span
                        aria-hidden="true"
                        className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-muted-foreground/70"
                      />
                      <span>{message}</span>
                    </li>
                  ))}
                </ul>
              )}
              {data === null && <p>A consulta patrimonial está indisponível.</p>}
            </div>
          </div>
        </details>
      </section>
    );
  }

  const availableHighlights = breakdownItems.filter((item) => item.raw != null);
  const unavailableCount = breakdownItems.filter((item) => item.raw == null).length;

  return (
    <section
      aria-label="Composição patrimonial"
      className="min-w-0 rounded-xl border border-border bg-card text-card-foreground shadow-xs"
    >
      <div className="flex flex-col gap-4 px-4 py-4 sm:px-5 lg:flex-row lg:items-center lg:justify-between">
        {/* Primary focal fact: Observed MyProfit portfolio */}
        <div className="flex min-w-0 items-start gap-3">
          <span
            aria-hidden="true"
            className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-brand/25 bg-brand-subtle text-brand"
          >
            <Building2 className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                Carteira de investimentos
              </h2>
              <StatusBadge tone={coverage.tone} dot>
                {coverage.label}
              </StatusBadge>
              <ContextualHelp
                variant="popover"
                icon="info"
                label="Sobre a cobertura patrimonial"
                title="Carteira observada vs. patrimônio consolidado"
              >
                <p>
                  O valor em destaque reflete apenas a carteira observada no MyProfit na
                  competência indicada e não substitui o patrimônio líquido consolidado.
                </p>
                {resolvedReasons.length > 0 && (
                  <ul className="list-disc space-y-1 pl-4">
                    {resolvedReasons.map((reason) => (
                      <li key={reason}>{reason}</li>
                    ))}
                  </ul>
                )}
              </ContextualHelp>
            </div>
            <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
              <p
                className={cn(
                  "financial-figure text-2xl font-semibold tracking-tight",
                  portfolio?.amount == null && data !== undefined
                    ? "text-base font-medium text-unavailable-foreground"
                    : "text-foreground",
                )}
              >
                {data === undefined ? "Carregando…" : displayWealthAmount(portfolio?.amount)}
              </p>
              <span className="text-xs text-muted-foreground">
                {portfolio
                  ? `MyProfit · Competência ${formatReferenceMonth(portfolio.reference_month)}`
                  : data === null
                    ? "Consulta patrimonial indisponível"
                    : ""}
                {data?.reference_date
                  ? ` · Base ${formatBRDate(data.reference_date)}`
                  : ""}
              </span>
            </div>
          </div>
        </div>

        {/* Right companion strip: available figures + explicit consolidated status when unavailable */}
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 lg:shrink-0">
          {availableHighlights.map((item) => (
            <div
              key={item.label}
              className="rounded-lg border border-border-subtle bg-surface/75 px-3 py-2"
            >
              <p className="whitespace-nowrap text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                {item.label}
              </p>
              <p className="financial-figure mt-0.5 whitespace-nowrap text-sm font-semibold text-foreground">
                {displayWealthAmount(item.raw)}
              </p>
            </div>
          ))}

          {data !== undefined && data?.net_wealth == null && (
            <div className="rounded-lg border border-dashed border-border bg-surface/40 px-3 py-2">
              <p className="whitespace-nowrap text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                Patrimônio consolidado
              </p>
              <p className="mt-0.5 whitespace-nowrap text-xs font-medium text-unavailable-foreground">
                Indisponível · cobertura parcial
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Progressive disclosure for full breakdown, coverage notes & impediments */}
      <details className="group border-t border-border-subtle">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface/60 hover:text-foreground sm:px-5 [&::-webkit-details-marker]:hidden">
          <span>
            Detalhes da consolidação patrimonial
            {unavailableCount > 0 && data !== undefined
              ? ` · ${unavailableCount} indicador${unavailableCount !== 1 ? "es" : ""} indisponíve${unavailableCount !== 1 ? "is" : "l"}`
              : ""}
            {resolvedReasons.length > 0
              ? ` · ${resolvedReasons.length} impedimento${resolvedReasons.length !== 1 ? "s" : ""}`
              : ""}
          </span>
          <ChevronDown
            aria-hidden="true"
            className="h-3.5 w-3.5 shrink-0 transition-transform duration-150 group-open:rotate-180 motion-reduce:transition-none"
          />
        </summary>

        <div className="space-y-3 border-t border-border-subtle bg-surface/40 px-4 py-3.5 sm:px-5">
          <dl className="grid min-w-0 grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {breakdownItems.map((item) => {
              const available = item.raw != null;
              return (
                <div
                  key={item.label}
                  className="min-w-0 rounded-lg border border-border-subtle bg-card px-3 py-2.5"
                >
                  <dt className="text-[11px] font-medium text-muted-foreground">{item.label}</dt>
                  <dd
                    className={cn(
                      "financial-figure mt-1 text-sm font-semibold tracking-tight",
                      available
                        ? "text-foreground"
                        : "text-xs font-medium text-unavailable-foreground",
                    )}
                  >
                    {displayWealthAmount(item.raw)}
                  </dd>
                </div>
              );
            })}
          </dl>

          <div className="space-y-1 text-xs text-muted-foreground">
            {data?.reference_date && (
              <p>Data-base dos registros manuais: {formatBRDate(data.reference_date)}.</p>
            )}
            {data?.coverage === "COMPLETE" && (
              <p>Cobertura confirmada para a data-base.</p>
            )}
            {data?.coverage === "PARTIAL" && (
              <p>
                Cobertura parcial: a carteira observada no MyProfit não substitui o patrimônio
                líquido consolidado, que exige saldos, obrigações e custódias conciliados.
              </p>
            )}
            {resolvedReasons.length > 0 && (
              <ul className="space-y-1 pt-0.5">
                {resolvedReasons.map((message) => (
                  <li key={message} className="flex items-start gap-1.5">
                    <span
                      aria-hidden="true"
                      className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-muted-foreground/70"
                    />
                    <span>{message}</span>
                  </li>
                ))}
              </ul>
            )}
            {data === null && <p>A consulta patrimonial está indisponível.</p>}
          </div>
        </div>
      </details>
    </section>
  );
}
