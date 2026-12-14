"use client";

import { cloneElement, type InputHTMLAttributes, type ReactElement } from "react";
import { CalendarClock, CircleDollarSign, Gauge } from "lucide-react";

import type { FireAnalysisType } from "@/lib/fire";
import { cn } from "@/lib/utils";
import type { FireFormState } from "./fireForm";

type Props = {
  value: FireFormState;
  errors: Partial<Record<string, string>>;
  onChange: (patch: Partial<FireFormState>) => void;
  onMode: (mode: FireAnalysisType) => void;
};

const modes = [
  {
    value: "SUMMARY" as const,
    label: "Diagnóstico atual",
    hint: "Capital necessário e renda suportada hoje",
    icon: Gauge,
  },
  {
    value: "PROJECTED_DATE" as const,
    label: "Previsão de alcance",
    hint: "Quando atingir a meta com aporte mensal",
    icon: CalendarClock,
  },
  {
    value: "REQUIRED_CONTRIBUTION" as const,
    label: "Aporte necessário",
    hint: "Quanto poupar por mês para uma data-alvo",
    icon: CircleDollarSign,
  },
];

const inputClassName =
  "min-h-10 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground transition-colors focus:border-ring focus:outline-none focus:ring-2 focus:ring-ring/25";

function Field({
  id,
  label,
  error,
  children,
}: {
  id: string;
  label: string;
  error?: string;
  children: ReactElement<InputHTMLAttributes<HTMLInputElement>>;
}) {
  const errorId = error ? `${id}-error` : undefined;
  return (
    <label className="grid gap-1.5 text-xs font-medium text-muted-foreground">
      <span className="text-foreground">{label}</span>
      {cloneElement(children, { id, "aria-describedby": errorId })}
      {error ? (
        <span id={errorId} role="alert" className="text-xs font-medium text-destructive">
          {error}
        </span>
      ) : null}
    </label>
  );
}

export function FireInputs({ value, errors, onChange, onMode }: Props) {
  const needsProjection = value.mode !== "SUMMARY";

  return (
    <div className="grid gap-6">
      <fieldset className="grid gap-3">
        <legend className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
          1. Escolha a análise
        </legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {modes.map((mode) => {
            const Icon = mode.icon;
            const selected = value.mode === mode.value;
            return (
              <button
                key={mode.value}
                type="button"
                aria-pressed={selected}
                onClick={() => onMode(mode.value)}
                className={cn(
                  "rounded-xl border p-3.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  selected
                    ? "border-brand/40 bg-brand-subtle/70 text-foreground"
                    : "border-border bg-surface/40 text-muted-foreground hover:bg-accent hover:text-foreground",
                )}
              >
                <span className="flex items-center gap-2 text-sm font-semibold text-foreground">
                  <Icon
                    aria-hidden="true"
                    className={cn("h-4 w-4", selected ? "text-brand" : "text-muted-foreground")}
                  />
                  {mode.label}
                </span>
                <span className="mt-1 block text-xs leading-relaxed text-muted-foreground">
                  {mode.hint}
                </span>
              </button>
            );
          })}
        </div>
      </fieldset>

      <fieldset className="grid gap-3 border-t border-border-subtle pt-5">
        <legend className="px-1 text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
          2. Defina o ponto de partida
        </legend>
        <div className="grid gap-2.5 sm:grid-cols-2">
          <button
            type="button"
            aria-pressed={value.source === "INVESTMENT_PORTFOLIO_SNAPSHOT"}
            onClick={() => onChange({ source: "INVESTMENT_PORTFOLIO_SNAPSHOT" })}
            className={cn(
              "rounded-xl border p-3.5 text-left text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              value.source === "INVESTMENT_PORTFOLIO_SNAPSHOT"
                ? "border-brand/40 bg-brand-subtle/70 text-foreground"
                : "border-border bg-surface/40 text-foreground hover:bg-accent",
            )}
          >
            Carteira de investimentos
            <span className="mt-1 block text-xs font-normal leading-relaxed text-muted-foreground">
              Patrimônio elegível disponível no sistema.
            </span>
          </button>
          <button
            type="button"
            aria-pressed={value.source === "USER_PROVIDED_SCENARIO"}
            onClick={() => onChange({ source: "USER_PROVIDED_SCENARIO" })}
            className={cn(
              "rounded-xl border p-3.5 text-left text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              value.source === "USER_PROVIDED_SCENARIO"
                ? "border-info/40 bg-info/10 text-foreground"
                : "border-border bg-surface/40 text-foreground hover:bg-accent",
            )}
          >
            Valor informado por mim
            <span className="mt-1 block text-xs font-normal leading-relaxed text-muted-foreground">
              Cenário transitório; não altera sua carteira.
            </span>
          </button>
        </div>
        {value.source === "USER_PROVIDED_SCENARIO" ? (
          <div className="max-w-sm">
            <Field id="fire-wealth" label="Patrimônio inicial (BRL)" error={errors.wealth}>
              <input
                value={value.wealth}
                onChange={(event) => onChange({ wealth: event.target.value })}
                placeholder="R$ 250.000,00"
                className={inputClassName}
              />
            </Field>
          </div>
        ) : null}
      </fieldset>

      <fieldset className="grid gap-4 border-t border-border-subtle pt-5">
        <legend className="px-1 text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
          3. Informe as premissas
        </legend>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="fire-spending" label="Gasto mensal desejado (BRL)" error={errors.spending}>
            <input
              value={value.spending}
              onChange={(event) => onChange({ spending: event.target.value })}
              placeholder="R$ 5.000,00"
              className={inputClassName}
            />
          </Field>
          <Field
            id="fire-withdrawal-rate"
            label="Taxa anual de retirada (% a.a.)"
            error={errors.withdrawalRate}
          >
            <input
              value={value.withdrawalRate}
              onChange={(event) => onChange({ withdrawalRate: event.target.value })}
              placeholder="4"
              className={inputClassName}
            />
          </Field>
          {value.mode === "PROJECTED_DATE" ? (
            <>
              <Field
                id="fire-contribution"
                label="Aporte mensal do cenário (BRL)"
                error={errors.contribution}
              >
                <input
                  value={value.contribution}
                  onChange={(event) => onChange({ contribution: event.target.value })}
                  placeholder="R$ 1.000,00"
                  className={inputClassName}
                />
              </Field>
              <Field id="fire-horizon" label="Horizonte (meses)" error={errors.horizon}>
                <input
                  inputMode="numeric"
                  value={value.horizon}
                  onChange={(event) => onChange({ horizon: event.target.value })}
                  placeholder="120"
                  className={inputClassName}
                />
              </Field>
            </>
          ) : null}
          {value.mode === "REQUIRED_CONTRIBUTION" ? (
            <Field
              id="fire-desired-date"
              label="Data desejada para independência"
              error={errors.desiredDate}
            >
              <input
                value={value.desiredDate}
                onChange={(event) => onChange({ desiredDate: event.target.value })}
                placeholder="30/09/2036"
                className={inputClassName}
              />
            </Field>
          ) : null}
          {needsProjection ? (
            <Field
              id="fire-expected-return"
              label="Retorno anual esperado (% a.a.)"
              error={errors.expectedReturn}
            >
              <input
                value={value.expectedReturn}
                onChange={(event) => onChange({ expectedReturn: event.target.value })}
                placeholder="5"
                className={inputClassName}
              />
            </Field>
          ) : null}
        </div>

        {needsProjection ? (
          <details className="rounded-xl border border-border-subtle bg-surface/50 p-4">
            <summary className="cursor-pointer text-xs font-semibold text-foreground">
              Premissas avançadas
            </summary>
            <label className="mt-3 flex items-center gap-2 text-xs text-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-border accent-brand"
                checked={value.returnType === "NOMINAL"}
                onChange={(event) =>
                  onChange({
                    returnType: event.target.checked ? "NOMINAL" : "REAL",
                    inflation: event.target.checked ? value.inflation : "",
                  })
                }
              />
              Minha premissa de retorno é nominal
            </label>
            {value.returnType === "NOMINAL" ? (
              <div className="mt-3 max-w-sm">
                <Field
                  id="fire-inflation"
                  label="Inflação anual esperada (% a.a.)"
                  error={errors.inflation}
                >
                  <input
                    value={value.inflation}
                    onChange={(event) => onChange({ inflation: event.target.value })}
                    placeholder="4"
                    className={inputClassName}
                  />
                </Field>
              </div>
            ) : null}
          </details>
        ) : null}
      </fieldset>
    </div>
  );
}
