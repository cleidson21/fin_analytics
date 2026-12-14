"use client";

import Link from "next/link";
import {
  ArrowUpRight,
  Building2,
  CircleDollarSign,
  CreditCard,
  HandCoins,
  RefreshCw,
  TrendingUp,
  Wallet,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAccounts } from "@/hooks/useAccounts";
import { AccountDTO } from "@/types/entities";

const ACCOUNT_TYPE_CONFIG: Record<
  string,
  { label: string; icon: React.ElementType; tone: StatusTone; iconClass: string }
> = {
  BANK: {
    label: "Conta Bancária",
    icon: Building2,
    tone: "info",
    iconClass: "border-info/25 bg-info/12 text-info-foreground",
  },
  CREDIT: {
    label: "Cartão de Crédito",
    icon: CreditCard,
    tone: "warning",
    iconClass: "border-warning/30 bg-warning/12 text-warning-foreground",
  },
  INVESTMENT: {
    label: "Investimento",
    icon: TrendingUp,
    tone: "positive",
    iconClass: "border-financial-positive/25 bg-financial-positive/10 text-financial-positive",
  },
  LOAN: {
    label: "Empréstimo",
    icon: HandCoins,
    tone: "negative",
    iconClass: "border-financial-negative/25 bg-financial-negative/10 text-financial-negative",
  },
  WALLET: {
    label: "Carteira Digital",
    icon: Wallet,
    tone: "neutral",
    iconClass: "border-border bg-surface text-foreground",
  },
};

const DEFAULT_CONFIG = {
  label: "Conta",
  icon: CircleDollarSign,
  tone: "neutral" as StatusTone,
  iconClass: "border-border bg-surface text-muted-foreground",
};

function AccountCard({ account }: { account: AccountDTO }) {
  const config = ACCOUNT_TYPE_CONFIG[account.type] ?? DEFAULT_CONFIG;
  const Icon = config.icon;

  return (
    <SurfaceCard className="group flex flex-col gap-3.5 p-5 transition-colors hover:border-border">
      <div className="flex items-start justify-between gap-2">
        <div
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${config.iconClass}`}
        >
          <Icon className="h-4.5 w-4.5" aria-hidden="true" />
        </div>
        <StatusBadge tone={config.tone}>{config.label}</StatusBadge>
      </div>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-foreground">{account.name}</p>
        {account.bank && (
          <p className="mt-0.5 truncate text-xs text-muted-foreground">{account.bank}</p>
        )}
        {account.provider && (
          <p className="mt-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
            {account.provider}
          </p>
        )}
      </div>
    </SurfaceCard>
  );
}

function SkeletonCard() {
  return (
    <SurfaceCard className="space-y-4 p-5 animate-pulse motion-reduce:animate-none">
      <div className="flex justify-between">
        <div className="h-10 w-10 rounded-xl bg-muted" />
        <div className="h-5 w-20 rounded-full bg-muted" />
      </div>
      <div className="space-y-2">
        <div className="h-4 w-3/4 rounded bg-muted" />
        <div className="h-3 w-1/2 rounded bg-muted" />
      </div>
    </SurfaceCard>
  );
}

export default function AccountsPage() {
  const { data: accounts, isLoading, error } = useAccounts();

  return (
    <PageLayout title="Contas" hideTitle>
      <h1 className="sr-only">Contas</h1>

      <div className="space-y-5 pb-12">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Contas e cartões sincronizados para leitura de transações
            </span>
            <ContextualHelp
              label="Sobre saldos bancários conciliados"
              variant="popover"
              icon="info"
              title="Saldos de disponibilidades"
            >
              <p>
                Esta lista exibe as contas e cartões vinculados ao histórico de movimentações.
                Saldos bancários consolidados só são exibidos quando conciliados pela fonte.
              </p>
            </ContextualHelp>
          </div>
          <Link
            href="/settings?tab=integrations"
            className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <span>Ver integrações</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>

        {/* Summary KPIs */}
        {!isLoading && !error && accounts.length > 0 && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FinancialKpiCard
              label="Contas"
              value={`${accounts.length} cadastradas`}
              note="Vinculadas ao histórico de transações"
              icon={Building2}
            />
            <FinancialKpiCard
              label="Disponibilidades bancárias"
              value="Sem saldo conciliado"
              note="Aguardando fonte de saldos conciliada"
              unavailable
              icon={CircleDollarSign}
            />
          </div>
        )}

        {/* Loading */}
        {isLoading && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        )}

        {/* Error */}
        {error && (
          <StatePanel kind="error" title="Contas indisponíveis" description={error} />
        )}

        {/* Empty */}
        {!isLoading && !error && accounts.length === 0 && (
          <StatePanel
            kind="empty"
            title="Nenhuma conta encontrada"
            description="Conecte um provedor autorizado para sincronizar suas contas financeiras."
          />
        )}

        {/* Grid */}
        {!isLoading && !error && accounts.length > 0 && (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {accounts.map((account) => (
                <AccountCard
                  key={JSON.stringify([account.provider, account.external_id])}
                  account={account}
                />
              ))}
            </div>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              {accounts.length} conta{accounts.length !== 1 ? "s" : ""} sincronizada
              {accounts.length !== 1 ? "s" : ""} via Open Finance
            </p>
          </>
        )}
      </div>
    </PageLayout>
  );
}
