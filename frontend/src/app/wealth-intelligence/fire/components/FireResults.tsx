import type { ReactNode } from "react";
import { CalendarClock, CircleDollarSign, Flame, Gauge, Target, Wallet } from "lucide-react";

import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { FireTrajectoryChart } from "@/components/wealth-intelligence/FireTrajectoryChart";
import { ProjectionExplainerCard } from "@/components/wealth-intelligence/ProjectionExplainerCard";
import type { FireAnalysisResponse, FireSummaryStatus } from "@/lib/fire";
import type {
  InitialWealthFact,
  RequiredContributionResponse,
  RequiredContributionStatus,
  TargetAchievementResponse,
  TargetAchievementStatus,
} from "@/lib/planning";
import {
  formatAnnualRateDecimalString,
  formatBRDate,
  formatBRLDecimalString,
  formatRateDecimalString,
  formatReferenceMonth,
} from "@/lib/planningLocale";

export type FireResultState = {
  result: FireAnalysisResponse | null;
  submittedSnapshot: string | null;
  pending: boolean;
  error: string | null;
};

export function createFireResultState(): FireResultState {
  return { result: null, submittedSnapshot: null, pending: false, error: null };
}
export function beginFireSubmission(state: FireResultState): FireResultState {
  return { ...state, pending: true, error: null };
}
export function completeFireSubmission(
  state: FireResultState,
  result: FireAnalysisResponse,
  submittedSnapshot: string,
): FireResultState {
  return { ...state, result, submittedSnapshot, pending: false, error: null };
}
export function failFireSubmission(state: FireResultState, error: string): FireResultState {
  return { ...state, pending: false, error };
}
export function isFireResultDirty(state: FireResultState, currentSnapshot: string): boolean {
  return state.result !== null && state.submittedSnapshot !== currentSnapshot;
}
export function formatFireProgressRatio(value: string): string {
  return formatRateDecimalString(value, 2, "");
}

export function fireSummaryStatusCopy(status: FireSummaryStatus): string {
  return status === "ALREADY_FINANCIALLY_INDEPENDENT"
    ? "Meta alcançada pelas premissas informadas"
    : "Em construção";
}

export function projectedDateStatusCopy(status: TargetAchievementStatus): string {
  return {
    ALREADY_ACHIEVED: "Meta já alcançada na data-base.",
    ACHIEVED: "Meta alcançada no período projetado.",
    NOT_REACHED_WITHIN_HORIZON: "Meta não alcançada dentro do horizonte analisado.",
    UNREACHABLE: "Com estas premissas, a meta não é alcançada no cenário calculado.",
  }[status];
}

export function requiredContributionStatusCopy(status: RequiredContributionStatus): string {
  return {
    ALREADY_ACHIEVED: "Meta já alcançada na data-base.",
    ZERO_CONTRIBUTION_REQUIRED: "Nenhum aporte adicional é necessário pelas premissas informadas.",
    SOLVED: "Para a data e premissas informadas.",
    IMPOSSIBLE_HORIZON:
      "A data informada não permite calcular um aporte dentro do horizonte suportado.",
    OUT_OF_SUPPORTED_RANGE:
      "Com estas premissas, o aporte necessário fica fora do intervalo suportado.",
  }[status];
}

export type FireModeResult =
  | { kind: "SUMMARY" }
  | { kind: "PROJECTED_DATE"; result: TargetAchievementResponse }
  | { kind: "REQUIRED_CONTRIBUTION"; result: RequiredContributionResponse };

export function selectFireModeResult(result: FireAnalysisResponse): FireModeResult {
  if (result.analysis_type === "PROJECTED_DATE" && result.projection) {
    return { kind: "PROJECTED_DATE", result: result.projection };
  }
  if (result.analysis_type === "REQUIRED_CONTRIBUTION" && result.required_contribution) {
    return { kind: "REQUIRED_CONTRIBUTION", result: result.required_contribution };
  }
  return { kind: "SUMMARY" };
}

function ResultHero({ result }: { result: FireAnalysisResponse }) {
  const achieved = result.summary.summary_status === "ALREADY_FINANCIALLY_INDEPENDENT";
  const isHypothetical = result.provenance.initial_wealth_fact.source !== "INVESTMENT_PORTFOLIO_SNAPSHOT";
  const ratioNum = Number(result.summary.progress_ratio);
  const clampedBarPct = Number.isFinite(ratioNum)
    ? Math.max(0, Math.min(100, ratioNum * 100))
    : 0;
  const spendingNum = Number(result.summary.monthly_retirement_spending);
  const supportedNum = Number(result.summary.supported_monthly_withdrawal);
  const incomeCoverageBarPct =
    Number.isFinite(spendingNum) && spendingNum > 0 && Number.isFinite(supportedNum)
      ? Math.max(0, Math.min(100, (supportedNum / spendingNum) * 100))
      : 0;

  return (
    <SurfaceCard as="section" className="space-y-5 p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Flame className="h-4 w-4 text-brand" aria-hidden="true" />
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Meta de independência financeira
            </p>
          </div>
          <p className="financial-figure mt-2 break-words text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            {formatBRLDecimalString(result.summary.fire_target)}
          </p>
          <p className="text-xs text-muted-foreground">
            Estimativa em valores reais, com base nas premissas informadas.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={isHypothetical ? "info" : "neutral"}>
            {isHypothetical ? "Simulação hipotética" : "Carteira elegível"}
          </StatusBadge>
          <StatusBadge tone={achieved ? "positive" : "warning"}>
            {fireSummaryStatusCopy(result.summary.summary_status)}
          </StatusBadge>
        </div>
      </div>

      {/* Visual comparison bars strictly backed by Engine response values */}
      <div className="grid gap-4 border-t border-border-subtle pt-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="text-muted-foreground">Capital acumulado vs. meta</span>
            <span className="financial-figure font-semibold text-foreground">
              {formatFireProgressRatio(result.summary.progress_ratio)}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-brand transition-[width] motion-reduce:transition-none"
              style={{ width: `${clampedBarPct}%` }}
            />
          </div>
          <div className="flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
            <span className="financial-figure">
              Atual: {formatBRLDecimalString(result.summary.eligible_investment_wealth)}
            </span>
            <span className="financial-figure">
              Meta: {formatBRLDecimalString(result.summary.fire_target)}
            </span>
          </div>
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="text-muted-foreground">Renda mensal suportada vs. desejada</span>
            <span className="financial-figure font-semibold text-foreground">
              {formatBRLDecimalString(result.summary.supported_monthly_withdrawal)}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-info transition-[width] motion-reduce:transition-none"
              style={{ width: `${incomeCoverageBarPct}%` }}
            />
          </div>
          <div className="flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
            <span className="financial-figure">
              Suportada: {formatBRLDecimalString(result.summary.supported_monthly_withdrawal)}/mês
            </span>
            <span className="financial-figure">
              Desejada: {formatBRLDecimalString(result.summary.monthly_retirement_spending)}/mês
            </span>
          </div>
        </div>
      </div>
    </SurfaceCard>
  );
}

function SummaryMetrics({ result }: { result: FireAnalysisResponse }) {
  const achieved = result.summary.summary_status === "ALREADY_FINANCIALLY_INDEPENDENT";
  return (
    <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
      <FinancialKpiCard
        label="Patrimônio elegível"
        value={formatBRLDecimalString(result.summary.eligible_investment_wealth)}
        icon={Wallet}
      />
      <FinancialKpiCard
        label="Progresso"
        value={formatFireProgressRatio(result.summary.progress_ratio)}
        valueClassName={achieved ? "text-financial-positive" : undefined}
        icon={Gauge}
      />
      <FinancialKpiCard
        label={achieved ? "Situação da meta" : "Quanto falta"}
        value={achieved ? "Meta alcançada" : formatBRLDecimalString(result.summary.gap_to_fire)}
        valueClassName={achieved ? "text-financial-positive" : undefined}
        note={
          achieved
            ? `Valor restante: ${formatBRLDecimalString(result.summary.gap_to_fire)}`
            : "Diferença em valores reais"
        }
        icon={Target}
      />
      <FinancialKpiCard
        label="Capacidade mensal sob a taxa informada"
        value={formatBRLDecimalString(result.summary.supported_monthly_withdrawal)}
        note={`Capacidade anual: ${formatBRLDecimalString(result.summary.supported_annual_withdrawal)}`}
        icon={CircleDollarSign}
      />
    </div>
  );
}

function ProjectedDateResult({ result }: { result: TargetAchievementResponse }) {
  const achieved = result.status === "ALREADY_ACHIEVED" || result.status === "ACHIEVED";
  return (
    <SurfaceCard
      as="section"
      className={`p-5 ${achieved ? "border-brand/35 bg-brand-subtle/40" : "border-warning/35 bg-warning/5"}`}
    >
      <div className="flex items-center gap-2">
        <CalendarClock
          className={`h-4 w-4 ${achieved ? "text-brand" : "text-warning-foreground"}`}
          aria-hidden="true"
        />
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          Quando atinjo?
        </p>
      </div>
      <p className="financial-figure mt-2 break-words text-2xl font-semibold text-foreground">
        {result.achievement_date
          ? formatBRDate(result.achievement_date)
          : projectedDateStatusCopy(result.status)}
      </p>
      <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
        {projectedDateStatusCopy(result.status)}
      </p>
    </SurfaceCard>
  );
}

function RequiredContributionResult({ result }: { result: RequiredContributionResponse }) {
  const solved = result.status === "SOLVED";
  return (
    <SurfaceCard
      as="section"
      className={`p-5 ${solved ? "border-brand/35 bg-brand-subtle/40" : "border-warning/35 bg-warning/5"}`}
    >
      <div className="flex items-center gap-2">
        <CircleDollarSign
          className={`h-4 w-4 ${solved ? "text-brand" : "text-warning-foreground"}`}
          aria-hidden="true"
        />
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          {solved ? "Aporte mensal necessário" : "Resultado do aporte"}
        </p>
      </div>
      {solved ? (
        <p className="financial-figure mt-2 break-words text-2xl font-semibold text-foreground">
          {formatBRLDecimalString(result.required_monthly_contribution)}
        </p>
      ) : null}
      <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
        {requiredContributionStatusCopy(result.status)}
      </p>
    </SurfaceCard>
  );
}

function Assumption({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="financial-figure mt-0.5 font-medium text-foreground">{value}</dd>
    </div>
  );
}

function Assumptions({ result }: { result: FireAnalysisResponse }) {
  const item = result.assumptions;
  return (
    <details className="rounded-xl border border-border bg-card p-4">
      <summary className="cursor-pointer text-xs font-semibold text-foreground">
        Premissas utilizadas
      </summary>
      <dl className="mt-3.5 grid gap-x-6 gap-y-3 border-t border-border-subtle pt-3.5 text-xs sm:grid-cols-2">
        <Assumption
          label="Gasto mensal desejado"
          value={formatBRLDecimalString(item.monthly_retirement_spending)}
        />
        <Assumption
          label="Taxa anual de retirada assumida"
          value={formatAnnualRateDecimalString(item.assumed_annual_withdrawal_rate)}
        />
        {item.scenario_monthly_contribution !== null ? (
          <Assumption
            label="Aporte do cenário"
            value={formatBRLDecimalString(item.scenario_monthly_contribution)}
          />
        ) : null}
        {item.expected_return_rate !== null ? (
          <Assumption
            label="Retorno anual esperado"
            value={formatAnnualRateDecimalString(item.expected_return_rate)}
          />
        ) : null}
        {item.return_type !== null ? (
          <Assumption
            label="Tipo do retorno"
            value={item.return_type === "REAL" ? "Real" : "Nominal"}
          />
        ) : null}
        {item.inflation_rate !== null ? (
          <Assumption
            label="Inflação anual"
            value={formatAnnualRateDecimalString(item.inflation_rate)}
          />
        ) : null}
        {item.horizon_months !== null ? (
          <Assumption
            label="Horizonte"
            value={`${item.horizon_months}${item.horizon_months === 1 ? " mês" : " meses"}`}
          />
        ) : null}
        {item.desired_fire_date !== null ? (
          <Assumption label="Data desejada" value={formatBRDate(item.desired_fire_date)} />
        ) : null}
      </dl>
    </details>
  );
}

function observedAt(value: string | null): string | null {
  if (!value) return null;
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/.exec(value);
  return match ? `${formatBRDate(match[1])} às ${match[2]}` : null;
}

function Provenance({ fact, asOfDate }: { fact: InitialWealthFact; asOfDate: string }) {
  const portfolio = fact.source === "INVESTMENT_PORTFOLIO_SNAPSHOT";
  const referenceMonth = fact.as_of.reference_month ?? fact.provenance.reference_month;
  const timestamp = observedAt(fact.as_of.observed_at);
  return (
    <details className="rounded-xl border border-border-subtle bg-surface/40 px-4 py-3 text-xs leading-5 text-muted-foreground">
      <summary className="cursor-pointer font-medium text-foreground">Fonte e data-base</summary>
      <div className="mt-2 grid gap-1 sm:grid-cols-2 sm:gap-x-6">
        <p>{portfolio ? "Carteira de investimentos utilizada nesta análise." : "Valor informado por você."}</p>
        <p>Data-base da análise: {formatBRDate(asOfDate)}</p>
        {portfolio && referenceMonth ? (
          <p>Mês de referência: {formatReferenceMonth(referenceMonth)}</p>
        ) : null}
        {!portfolio && timestamp ? <p>Observado em: {timestamp}</p> : null}
      </div>
    </details>
  );
}

export function FireResults({
  result,
  inferenceAuthorized,
}: {
  result: FireAnalysisResponse;
  inferenceAuthorized?: boolean;
}) {
  const modeResult = selectFireModeResult(result);
  const isHypothetical =
    result.provenance.initial_wealth_fact.source !== "INVESTMENT_PORTFOLIO_SNAPSHOT";
  const engineProjection =
    modeResult.kind === "PROJECTED_DATE"
      ? modeResult.result.projection_result
      : modeResult.kind === "REQUIRED_CONTRIBUTION"
        ? modeResult.result.target_achievement_result.projection_result
        : null;
  const achievementPeriod =
    modeResult.kind === "PROJECTED_DATE"
      ? modeResult.result.achievement_period
      : modeResult.kind === "REQUIRED_CONTRIBUTION"
        ? modeResult.result.target_achievement_result.achievement_period
        : null;
  const achievementDate =
    modeResult.kind === "PROJECTED_DATE"
      ? modeResult.result.achievement_date
      : modeResult.kind === "REQUIRED_CONTRIBUTION"
        ? modeResult.result.target_achievement_result.achievement_date
        : null;

  return (
    <div className="space-y-4">
      <ResultHero result={result} />
      <SummaryMetrics result={result} />
      {modeResult.kind === "PROJECTED_DATE" ? (
        <ProjectedDateResult result={modeResult.result} />
      ) : null}
      {modeResult.kind === "REQUIRED_CONTRIBUTION" ? (
        <RequiredContributionResult result={modeResult.result} />
      ) : null}
      {engineProjection && engineProjection.periods.length > 0 ? (
        <FireTrajectoryChart
          projection={engineProjection}
          fireTarget={result.summary.fire_target}
          achievementPeriod={achievementPeriod}
          achievementDate={achievementDate}
          isHypothetical={isHypothetical}
          scenarioLabel={
            modeResult.kind === "REQUIRED_CONTRIBUTION" ? "Aporte necessário" : "Quando atinjo"
          }
        />
      ) : null}
      {engineProjection &&
      result.provenance.initial_wealth_fact.source === "USER_PROVIDED_SCENARIO" &&
      result.provenance.initial_wealth_fact.as_of.observed_at ? (
        <ProjectionExplainerCard
          key={`fire-explainer:${result.as_of_date}:${engineProjection.final_wealth}`}
          scenarioId={`fire-${result.analysis_type.toLowerCase()}`}
          initialWealth={{
            source: "USER_PROVIDED_SCENARIO",
            amount: result.provenance.initial_wealth_fact.amount,
            observed_at: result.provenance.initial_wealth_fact.as_of.observed_at,
          }}
          assumptions={engineProjection.assumptions}
          contextLabel="cenário FIRE"
          inferenceAuthorized={inferenceAuthorized}
        />
      ) : null}
      <Assumptions result={result} />
      <Provenance fact={result.provenance.initial_wealth_fact} asOfDate={result.as_of_date} />
    </div>
  );
}

function ResultSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="space-y-4 rounded-xl border border-border bg-card p-5 motion-safe:animate-pulse motion-reduce:animate-none"
    >
      <div className="h-3 w-44 rounded bg-muted" />
      <div className="h-10 w-3/5 rounded bg-muted" />
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="h-16 rounded bg-muted" />
        <div className="h-16 rounded bg-muted" />
      </div>
    </div>
  );
}

export function FireResultRegion({
  state,
  currentSnapshot,
  action,
  inferenceAuthorized,
}: {
  state: FireResultState;
  currentSnapshot: string;
  action?: ReactNode;
  inferenceAuthorized?: boolean;
}) {
  const dirty = isFireResultDirty(state, currentSnapshot);
  if (!state.result && state.pending) {
    return (
      <section className="mt-6" aria-label="Resultado da análise">
        <p role="status" className="sr-only">
          Calculando análise…
        </p>
        <ResultSkeleton />
      </section>
    );
  }
  if (!state.result && state.error) {
    return (
      <section className="mt-6" aria-label="Resultado da análise">
        <StatePanel
          kind="error"
          compact
          title="Análise indisponível"
          description={state.error}
        />
      </section>
    );
  }
  if (!state.result) return null;

  return (
    <section className="mt-6" aria-label="Resultado da análise">
      {state.pending ? (
        <p role="status" className="mb-3 text-xs text-muted-foreground">
          Atualizando análise…
        </p>
      ) : null}
      {!state.pending && dirty ? (
        <p className="mb-3 text-xs font-medium text-warning-foreground">
          Premissas alteradas · analise novamente.
        </p>
      ) : null}
      {state.error ? (
        <p
          role="alert"
          className="mb-3 rounded-xl border border-destructive/30 bg-destructive/10 p-3.5 text-xs text-destructive"
        >
          {state.error} O resultado exibido é da análise anterior.
        </p>
      ) : null}
      <div
        className={[
          "transition-[opacity,transform] duration-200 ease-out motion-reduce:transform-none motion-reduce:transition-none",
          state.pending || dirty ? "opacity-60" : "opacity-100",
        ].join(" ")}
      >
        <FireResults result={state.result} inferenceAuthorized={inferenceAuthorized} />
      </div>
      {!state.pending && !dirty && !state.error && action ? (
        <div className="mt-4 flex justify-end border-t border-border-subtle pt-4">{action}</div>
      ) : null}
    </section>
  );
}
