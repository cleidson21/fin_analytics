import { cn } from "@/lib/utils";
import { AlertCircle, RefreshCw } from "lucide-react";
import { ReactNode } from "react";

interface WealthChartCardProps {
  title: string | React.ReactNode;
  children: ReactNode;
  isLoading?: boolean;
  isError?: boolean;
  onRetry?: () => void;
  className?: string;
  action?: ReactNode;
  /** Modo tabela: desativa altura mínima e posicionamento absoluto do conteúdo */
  tableMode?: boolean;
  /** Modo flex: renderiza filhos em flex (sem absolute), para painéis laterais dinâmicos */
  flexMode?: boolean;
}

export function WealthChartCard({
  title,
  children,
  isLoading,
  isError,
  onRetry,
  className,
  action,
  tableMode = false,
  flexMode = false,
}: WealthChartCardProps) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-col rounded-xl border border-border bg-card p-4 text-card-foreground shadow-xs transition-colors duration-150 motion-reduce:transition-none sm:p-5",
        flexMode ? "overflow-visible" : "",
        className,
      )}
    >
      {/* Header */}
      <div className="mb-4 flex shrink-0 items-center justify-between gap-3">
        <h3 className="text-sm font-semibold tracking-tight text-foreground">
          {title}
        </h3>
        {action && <div className="shrink-0">{action}</div>}
      </div>

      {/* Content */}
      {tableMode ? (
        <div className="w-full min-w-0">
          {isLoading ? (
            <div className="h-32 w-full animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
          ) : isError ? (
            <div className="flex flex-col items-center justify-center gap-3 py-10 text-muted-foreground">
              <AlertCircle size={24} className="opacity-60" />
              <p className="text-sm">Dados indisponíveis no momento.</p>
              {onRetry && (
                <button
                  type="button"
                  onClick={onRetry}
                  className="flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <RefreshCw size={12} />
                  Tentar novamente
                </button>
              )}
            </div>
          ) : (
            <div className="animate-in fade-in duration-200">{children}</div>
          )}
        </div>
      ) : flexMode ? (
        <div className="flex w-full min-w-0 flex-1 flex-col overflow-visible" style={{ minHeight: 200 }}>
          {isLoading ? (
            <div className="h-full min-h-[200px] w-full animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
          ) : isError ? (
            <div className="flex flex-col items-center justify-center gap-3 py-10 text-muted-foreground">
              <AlertCircle size={24} className="opacity-60" />
              <p className="text-sm">Dados indisponíveis no momento.</p>
            </div>
          ) : (
            <div className="flex flex-1 flex-col overflow-visible animate-in fade-in duration-200">{children}</div>
          )}
        </div>
      ) : (
        <div className="relative flex h-full min-h-[200px] w-full flex-1 flex-col">
          {isLoading ? (
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="h-full w-full animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
            </div>
          ) : isError ? (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-muted-foreground">
              <AlertCircle size={24} className="opacity-60" />
              <p className="text-sm">Dados indisponíveis no momento.</p>
              {onRetry && (
                <button
                  type="button"
                  onClick={onRetry}
                  className="flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <RefreshCw size={12} />
                  Tentar novamente
                </button>
              )}
            </div>
          ) : (
            <div className="absolute inset-0 h-full w-full animate-in fade-in duration-200">{children}</div>
          )}
        </div>
      )}
    </div>
  );
}
