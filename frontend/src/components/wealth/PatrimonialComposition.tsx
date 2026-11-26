import { formatBRDate, formatBRLDecimalString, formatReferenceMonth } from "@/lib/planningLocale";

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
  FX_NOT_ADMITTED: "Há valores em moeda estrangeira sem conversão patrimonial autorizada.",
};

export function displayWealthAmount(amount: string | null | undefined) {
  return amount == null ? "Indisponível" : formatBRLDecimalString(amount);
}

export function PatrimonialComposition({ data }: { data: PatrimonialCompositionData | null | undefined }) {
  const portfolio = data?.investment_portfolio;
  return (
    <section aria-label="Composição patrimonial" className="rounded-xl border border-border bg-card p-4 sm:p-5">
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_2fr]">
        <div>
          <h2 className="text-xs font-medium uppercase tracking-wider text-muted-foreground">Carteira de investimentos</h2>
          <p className="mt-2 text-xl font-semibold text-foreground">
            {data === undefined ? "Carregando…" : displayWealthAmount(portfolio?.amount)}
          </p>
          {portfolio && <p className="mt-1 text-sm text-muted-foreground">MyProfit · Competência {formatReferenceMonth(portfolio.reference_month)}</p>}
          {data?.reference_date && <p className="mt-1 text-sm text-muted-foreground">Data-base dos registros manuais {formatBRDate(data.reference_date)}</p>}
          {data?.coverage === "COMPLETE" && <p className="mt-2 text-sm text-muted-foreground">Cobertura confirmada para a data-base.</p>}
          {data?.coverage === "PARTIAL" && <p className="mt-2 text-sm text-muted-foreground">Cobertura parcial. A consolidação exige saldos, obrigações e custódias conciliados.</p>}
          {data?.reasons && data.reasons.length > 0 && (
            <ul className="mt-1 space-y-1 text-xs text-muted-foreground">
              {data.reasons.filter(code => reasons[code]).map(code => <li key={code}>{reasons[code]}</li>)}
            </ul>
          )}
          {data === null && <p className="mt-2 text-sm text-muted-foreground">A consulta patrimonial está indisponível.</p>}
        </div>
        <dl className="grid grid-cols-2 gap-3 text-sm">
          <div><dt className="text-muted-foreground">Disponibilidades bancárias</dt><dd>{displayWealthAmount(data?.bank_availability)}</dd></div>
          <div><dt className="text-muted-foreground">Obrigações reconhecidas</dt><dd>{displayWealthAmount(data?.recognized_liabilities)}</dd></div>
          <div><dt className="text-muted-foreground">Patrimônio bruto</dt><dd>{displayWealthAmount(data?.gross_wealth)}</dd></div>
          <div><dt className="text-muted-foreground">Patrimônio líquido consolidado</dt><dd>{displayWealthAmount(data?.net_wealth)}</dd></div>
        </dl>
      </div>
    </section>
  );
}
