import React from "react";
import { Loader2 } from "lucide-react";

export interface ColumnDef<T> {
  key: string;
  header: string;
  renderCell?: (row: T) => React.ReactNode;
}

interface AdminTableProps<T> {
  columns: ColumnDef<T>[];
  data: T[];
  isLoading: boolean;
  emptyMessage?: string;
  keyExtractor: (row: T) => string;
}

export function AdminTable<T>({
  columns,
  data,
  isLoading,
  emptyMessage = "Nenhum registro encontrado.",
  keyExtractor,
}: AdminTableProps<T>) {
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-card text-card-foreground shadow-xs">
      <div className="relative w-full overflow-x-auto">
        <table className="w-full caption-bottom text-xs">
          <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
            <tr>
              {columns.map((col) => (
                <th key={col.key} className="px-4 py-3 text-left font-semibold">
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {isLoading ? (
              <tr>
                <td colSpan={columns.length} className="h-24 text-center align-middle">
                  <div className="flex items-center justify-center gap-2 text-muted-foreground">
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    <span>Carregando dados…</span>
                  </div>
                </td>
              </tr>
            ) : data.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="h-24 text-center align-middle text-muted-foreground"
                >
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              data.map((row) => (
                <tr
                  key={keyExtractor(row)}
                  className="transition-colors hover:bg-surface/60"
                >
                  {columns.map((col) => (
                    <td key={col.key} className="px-4 py-3 align-middle text-foreground">
                      {col.renderCell
                        ? col.renderCell(row)
                        : ((row as Record<string, unknown>)[col.key] as React.ReactNode)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
