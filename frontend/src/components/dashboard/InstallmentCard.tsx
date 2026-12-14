"use client";

import { ChevronRight } from "lucide-react";

import { StatusBadge } from "@/components/ui/StatusBadge";
import { getCategoryColor } from "@/lib/colors";
import { formatCurrency } from "@/lib/utils";

export interface InstallmentItem {
  purchase_id: string;
  base_name: string;
  original_name: string;
  date: string;
  installment_amount: number;
  current_installment: number;
  first_installment_found: number;
  total_installments: number;
  total_estimated: number;
  already_paid: number;
  remaining: number;
  projected_end_date: string | null;
  is_active: boolean;
}

interface InstallmentCardProps {
  item: InstallmentItem;
  index: number;
  onSelect: () => void;
}

export function InstallmentCard({ item, index, onSelect }: InstallmentCardProps) {
  const isFinished = item.current_installment >= item.total_installments;
  const progress =
    item.total_installments > 0
      ? Math.min((item.current_installment / item.total_installments) * 100, 100)
      : 0;

  const hexColor = getCategoryColor("", index);
  const initial = item.base_name.charAt(0).toUpperCase();

  return (
    <li className="transition-colors hover:bg-surface/65">
      <button
        type="button"
        onClick={onSelect}
        id={`installment-card-${item.purchase_id}`}
        className="group flex w-full cursor-pointer flex-col gap-2.5 px-4 py-3.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:px-5"
      >
        <div className="flex items-center gap-3">
          <div
            aria-hidden="true"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border-subtle text-sm font-semibold"
            style={{ backgroundColor: `${hexColor}1F`, color: hexColor }}
          >
            {initial}
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="truncate text-sm font-semibold text-foreground group-hover:text-brand">
                {item.base_name}
              </span>
              {!isFinished ? (
                <StatusBadge tone="positive">Ativo</StatusBadge>
              ) : (
                <StatusBadge tone="neutral">Finalizado</StatusBadge>
              )}
              {item.first_installment_found > 1 && (
                <StatusBadge tone="warning">Histórico parcial</StatusBadge>
              )}
            </div>
            <p className="financial-figure mt-0.5 text-xs text-muted-foreground">
              {item.current_installment}/{item.total_installments}x ·{" "}
              {formatCurrency(item.installment_amount)}/mês
              {item.projected_end_date ? ` · Término ${item.projected_end_date}` : ""}
            </p>
          </div>

          <div className="shrink-0 text-right">
            <p className="financial-figure whitespace-nowrap text-sm font-semibold text-warning-foreground">
              {formatCurrency(item.remaining)}
            </p>
            <p className="text-[11px] text-muted-foreground">restante</p>
          </div>

          <ChevronRight
            aria-hidden="true"
            className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground motion-reduce:transition-none"
          />
        </div>

        <div className="h-1 w-full overflow-hidden rounded-full bg-muted">
          <div
            className="h-full rounded-full bg-brand transition-all duration-300 motion-reduce:transition-none"
            style={{ width: `${progress}%` }}
          />
        </div>
      </button>
    </li>
  );
}
