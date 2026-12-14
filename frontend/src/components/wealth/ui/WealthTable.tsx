import { cn } from "@/lib/utils";
import { ReactNode, useState } from "react";

interface Column<T> {
  header: string;
  accessorKey?: keyof T;
  cell?: (item: T) => ReactNode;
  align?: "left" | "center" | "right";
  className?: string | ((item: T) => string);
  headerClassName?: string;
}

interface WealthTableProps<T> {
  data: T[];
  columns: Column<T>[];
  className?: string;
  emptyMessage?: string;
  pageSize?: number;
  rowClassName?: string | ((item: T, index: number) => string);
  isLoading?: boolean;
}

export function WealthTable<T>({
  data,
  columns,
  className,
  emptyMessage = "Nenhum dado encontrado.",
  pageSize,
  rowClassName,
  isLoading,
}: WealthTableProps<T>) {
  const [currentPage, setCurrentPage] = useState(1);

  const totalPages = pageSize ? Math.ceil(data.length / pageSize) : 1;
  const displayData = pageSize ? data.slice((currentPage - 1) * pageSize, currentPage * pageSize) : data;
  return (
    <div className={cn("w-full overflow-x-auto rounded-lg border border-border", className)}>
      <table className="w-full text-left">
        <thead className="bg-surface/80">
          <tr>
            {columns.map((col, i) => (
              <th
                key={i}
                className={cn(
                  "border-b border-border px-3 py-2.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground",
                  col.align === "right" && "text-right",
                  col.align === "center" && "text-center",
                  typeof col.className === "string" ? col.className : undefined,
                  col.headerClassName,
                )}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {isLoading ? (
            <tr>
              <td colSpan={columns.length} className="px-4 py-8 text-center">
                <div className="flex flex-col items-center justify-center space-y-2.5">
                  <div className="h-5 w-5 animate-spin rounded-full border-2 border-border border-t-foreground" />
                  <span className="text-xs text-muted-foreground">Carregando dados…</span>
                </div>
              </td>
            </tr>
          ) : displayData.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="px-4 py-8 text-center text-sm text-muted-foreground">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            displayData.map((row, rowIndex) => (
              <tr
                key={rowIndex}
                className={cn(
                  "border-b border-border-subtle transition-colors last:border-0 hover:bg-surface/70",
                  typeof rowClassName === "function" ? rowClassName(row, rowIndex) : rowClassName,
                )}
              >
                {columns.map((col, colIndex) => (
                  <td
                    key={colIndex}
                    className={cn(
                      "financial-figure whitespace-nowrap px-3 py-2.5 text-[13px] text-foreground/90",
                      col.align === "right" && "text-right",
                      col.align === "center" && "text-center",
                      typeof col.className === "function" ? col.className(row) : col.className,
                    )}
                  >
                    {col.cell
                      ? col.cell(row)
                      : col.accessorKey
                        ? (row[col.accessorKey] as ReactNode)
                        : null}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-border bg-surface/50 px-4 py-2.5">
          <span className="text-xs text-muted-foreground">
            Página {currentPage} de {totalPages}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="rounded-lg border border-border bg-card px-3 py-1 text-xs font-medium text-foreground transition-colors hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              Anterior
            </button>
            <button
              type="button"
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="rounded-lg border border-border bg-card px-3 py-1 text-xs font-medium text-foreground transition-colors hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              Próxima
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
