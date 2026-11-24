import { APIRequestError } from "./api";
import { formatCurrency } from "./utils";

export const INCOMPATIBLE_MONEY_NOTICE =
  "O recorte contém transações sem valor confiável em BRL.";

export const PROVISIONAL_MONEY_NOTICE = "Inclui valores provisórios.";

export interface LedgerMoney {
  original_amount: string;
  original_currency: string | null;
  brl_amount: string | null;
  source: "ORIGINAL_BRL" | "PIERRE_ACCOUNT_AMOUNT" | null;
  status: "REPORTED" | "PROVISIONAL" | "UNAVAILABLE";
}

export function isIncompatibleCurrency(error: unknown) {
  return error instanceof APIRequestError && error.status === 422
    && error.code === "INCOMPATIBLE_CURRENCY";
}

export interface GovernanceMoneySummary {
  total_entrada: number | null;
  total_saida: number | null;
  resultado: number | null;
  currency_status?: "BRL" | "INCOMPATIBLE_CURRENCY";
  provisional?: boolean;
  pending_count: number;
  classified_count: number;
  ignored_count: number;
}

export function formatBrlTotal(value: number | null) {
  return value === null ? "Indisponível" : formatCurrency(value);
}

const currencies = new Set(Intl.supportedValuesOf("currency"));
const decimalDisplay = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nativeFormatters = new Map<string, Intl.NumberFormat>();

export function formatNativeTransaction(amount: number | string | null | undefined, currency: string | null | undefined) {
  if (amount == null || (typeof amount === "string" && !/^-?\d+(?:\.\d{1,2})?$/.test(amount))) return "Indisponível";
  // The ledger wire value has a maximum of 12 decimal digits, including cents.
  const value = Number(amount);
  if (!Number.isFinite(value)) return "Indisponível";
  if (!currency || !currencies.has(currency)) return `${decimalDisplay.format(value)} · moeda indeterminada`;

  let formatter = nativeFormatters.get(currency);
  if (!formatter) {
    formatter = new Intl.NumberFormat("pt-BR", {
      style: "currency", currency, minimumFractionDigits: 2, maximumFractionDigits: 2,
    });
    nativeFormatters.set(currency, formatter);
  }
  return formatter.format(value);
}

export function formatLedgerTransaction(
  amount: number | string | null,
  currency: string | null,
  money?: LedgerMoney,
) {
  const display = money?.brl_amount == null
    ? formatNativeTransaction(amount, currency)
    : formatNativeTransaction(money.brl_amount, "BRL");
  return money?.status === "PROVISIONAL" ? `${display} · Provisório` : display;
}
