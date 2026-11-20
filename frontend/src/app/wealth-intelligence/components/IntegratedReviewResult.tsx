import { formatBRDate, formatBRLDecimalString, formatRateDecimalString } from "@/lib/planningLocale";
import type { IntegratedReview } from "../integratedReview";
import { FireResults } from "../fire/components/FireResults";
import { ScenarioComparisonResult } from "../planning/components/PlanningResults";

function annual(value: string) {
  const scale = value.split(".")[1]?.length ?? 0;
  return formatRateDecimalString(value, Math.max(2, scale - 2), " a.a.");
}

function Instant({ value }: { value: string }) {
  return <time dateTime={value}>{new Date(value).toLocaleString("pt-BR")}</time>;
}

export function IntegratedReviewResult({ origin, result, executedAt }: IntegratedReview) {
  const { comparison, assumptions } = origin;
  const referenceIndex = comparison.entries.findIndex(entry => entry.scenario_id === comparison.reference_scenario_id);
  const referenceName = comparison.entries[referenceIndex]?.label?.trim() || `Cenário ${referenceIndex + 1}`;
  const comparisonBasis = comparison.output_mode === "NOMINAL" ? "valores nominais" : "valores reais";
  const shared = [
    ["Patrimônio inicial declarado", formatBRLDecimalString(origin.wealth.amount)],
    ["Aporte mensal no fim do mês", formatBRLDecimalString(assumptions.scenario_monthly_contribution)],
    ["Retorno anual", `${annual(assumptions.expected_return_rate)} · ${assumptions.return_type === "NOMINAL" ? "nominal" : "real"}`],
    ["Horizonte", `${comparison.horizon_months} meses`],
    ["Data-base", formatBRDate(comparison.as_of_date)],
    ...(assumptions.inflation_rate === null ? [] : [["Inflação anual compartilhada", annual(assumptions.inflation_rate)]]),
  ];
  const fireOnly = [
    ["Gasto mensal desejado", formatBRLDecimalString(result.assumptions.monthly_retirement_spending)],
    ["Taxa anual de retirada", annual(result.assumptions.assumed_annual_withdrawal_rate)],
    ...(assumptions.inflation_rate === null && result.assumptions.inflation_rate !== null
      ? [["Inflação anual complementada no FIRE", annual(result.assumptions.inflation_rate)]]
      : []),
  ];

  return (
    <div className="min-w-0 space-y-5">
      <div className="space-y-1">
        <p className="text-sm text-muted-foreground">Origem · Planning → Comparar</p>
        <p className="break-words font-semibold [overflow-wrap:anywhere]">FIRE executado a partir de {origin.name}</p>
        <p className="break-words text-sm [overflow-wrap:anywhere]">Referência da comparação · {referenceName}</p>
        <p className="text-sm text-muted-foreground">
          Aporte compartilhado de {formatBRLDecimalString(assumptions.scenario_monthly_contribution)} por mês. As premissas compartilhadas conferem nas duas execuções.
        </p>
      </div>

      <details className="rounded-xl border border-border bg-background p-3 sm:p-4">
        <summary className="min-h-10 cursor-pointer break-words font-semibold">
          Comparação certificada · BRL em {comparisonBasis}
        </summary>
        <p className="mt-2 text-xs text-muted-foreground">
          Engine de comparação do Planning · data-base {formatBRDate(comparison.as_of_date)} · {comparison.horizon_months} meses
        </p>
        <ScenarioComparisonResult result={comparison} />
      </details>

      <section aria-label="Previsão de alcance FIRE" className="min-w-0 space-y-3">
        <div>
          <h3 className="font-semibold">Previsão de alcance FIRE · BRL em valores reais</h3>
          <p className="text-xs text-muted-foreground">
            Engine FIRE · data-base {formatBRDate(result.as_of_date)} · {result.assumptions.horizon_months} meses
          </p>
        </div>
        <FireResults result={result} />
      </section>

      <details className="rounded-xl border border-border bg-background p-3 sm:p-4">
        <summary className="min-h-10 cursor-pointer font-semibold">Premissas compartilhadas e proveniência</summary>
        <div className="grid gap-4 pt-2 sm:grid-cols-2">
          {[{ title: "Confirmadas nas duas execuções", fields: shared }, { title: "Próprias do FIRE", fields: fireOnly }].map(({ title, fields }) => (
            <div key={title} className="min-w-0 space-y-2">
              <h4 className="text-sm font-semibold">{title}</h4>
              <dl className="space-y-2 text-sm">
                {fields.map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="break-words tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </div>
        <div className="mt-4 space-y-1 border-t border-border pt-3 text-xs text-muted-foreground">
          <p>Fonte patrimonial · valor informado por você em <Instant value={origin.wealth.observed_at} /></p>
          <p>Comparação enviada em <Instant value={origin.comparedAt} /></p>
          <p>FIRE enviado em <Instant value={executedAt} /></p>
        </div>
      </details>
    </div>
  );
}
