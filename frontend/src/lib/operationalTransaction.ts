import type { GovernedTransaction } from "@/components/governance/TransactionGovernanceModal";
import type { LedgerMoney } from "@/lib/ledgerMoney";

/**
 * Compact operational contract returned by:
 * GET /api/v1/governance/transactions?view=operational
 */
export interface OperationalTransaction {
  provider: string;
  external_id: string;
  account_provider: string;
  account_external_id: string;
  account_name: string | null;
  date: string;
  description: string;
  description_source: "OBSERVED" | "USER_OVERRIDE";
  category_provider: string | null;
  category_name: string | null;
  category_display_name: string | null;
  category_source: "OBSERVED" | "USER_OVERRIDE";
  governance_status: string;
  economic_classification: string | null;
  transaction_status: string;
  transaction_type: string;
  original_amount: string;
  original_currency: string | null;
  brl_amount: string | null;
  money_status: "REPORTED" | "PROVISIONAL" | "UNAVAILABLE";
  money_source: string | null;
  money_reason: string | null;
}

export type TransactionListWireItem = OperationalTransaction | GovernedTransaction;

export interface MappedTransactionRow {
  id: string;
  provider: string;
  externalId: string;
  date: string;
  description: string;
  category: string;
  categoryDisplayName: string;
  natureza: string;
  subnatureza: string;
  account: string;
  amount: number | string | null;
  currency: string | null;
  monetary?: LedgerMoney;
  economic_classification: string;
  governance_status: string;
  descriptionSource?: "OBSERVED" | "USER_OVERRIDE";
  categorySource?: "OBSERVED" | "USER_OVERRIDE";
}

function isOperationalItem(item: TransactionListWireItem): item is OperationalTransaction {
  return !("raw" in item);
}

function toLedgerMoneySource(
  source: string | null,
): "ORIGINAL_BRL" | "PIERRE_ACCOUNT_AMOUNT" | null {
  if (source === "ORIGINAL_BRL" || source === "PIERRE_ACCOUNT_AMOUNT") {
    return source;
  }
  return null;
}

export function mapTransactionWireItem(item: TransactionListWireItem): MappedTransactionRow {
  if (isOperationalItem(item)) {
    const monetary: LedgerMoney = {
      original_amount: item.original_amount,
      original_currency: item.original_currency,
      brl_amount: item.brl_amount,
      source: toLedgerMoneySource(item.money_source),
      status: item.money_status,
    };

    const fallbackCat = item.category_name ?? "";
    return {
      id: `${item.provider}::${item.external_id}`,
      provider: item.provider,
      externalId: item.external_id,
      date: (item.date ?? "").slice(0, 10),
      description: item.description,
      category: fallbackCat,
      categoryDisplayName: item.category_display_name ?? fallbackCat,
      natureza: item.economic_classification ?? "",
      subnatureza: item.transaction_type ?? "",
      account: item.account_name || item.account_external_id || "—",
      amount: item.original_amount,
      currency: item.original_currency,
      monetary,
      economic_classification: item.economic_classification ?? "",
      governance_status: item.governance_status || "PENDING",
      descriptionSource: item.description_source,
      categorySource: item.category_source,
    };
  }

  const category = item.customization
    ? (item.customization.effective_category ?? "")
    : (item.raw.category ?? "");

  return {
    id: `${item.raw?.provider}::${item.raw?.external_id}`,
    provider: item.raw.provider,
    externalId: item.raw.external_id,
    date: (item.raw?.date ?? "").slice(0, 10),
    description: item.customization?.effective_description ?? item.raw.description,
    category,
    categoryDisplayName: category,
    natureza: item.governance?.economic_classification ?? "",
    subnatureza: item.raw?.type ?? "",
    account: item.raw?.account_name || item.raw?.account_external_id || "—",
    amount: item.raw?.amount ?? null,
    currency: item.raw?.currency ?? null,
    monetary: item.raw?.monetary,
    economic_classification: item.governance?.economic_classification ?? "",
    governance_status: item.governance?.governance_status ?? "PENDING",
  };
}
