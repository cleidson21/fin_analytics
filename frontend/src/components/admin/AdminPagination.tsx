import React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";

interface AdminPaginationProps {
  total: number;
  limit: number;
  offset: number;
  onPageChange: (newOffset: number) => void;
}

export function AdminPagination({
  total,
  limit,
  offset,
  onPageChange,
}: AdminPaginationProps) {
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total / limit));

  const handlePrev = () => {
    if (offset >= limit) {
      onPageChange(offset - limit);
    }
  };

  const handleNext = () => {
    if (offset + limit < total) {
      onPageChange(offset + limit);
    }
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-1 py-3 text-xs">
      <div className="text-muted-foreground">
        Mostrando{" "}
        <span className="financial-figure font-medium text-foreground">
          {total === 0 ? 0 : offset + 1}
        </span>{" "}
        a{" "}
        <span className="financial-figure font-medium text-foreground">
          {Math.min(offset + limit, total)}
        </span>{" "}
        de <span className="financial-figure font-medium text-foreground">{total}</span> registros
      </div>
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-8 w-8 p-0"
          onClick={handlePrev}
          disabled={currentPage === 1}
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          <span className="sr-only">Página anterior</span>
        </Button>
        <div className="financial-figure text-xs font-medium text-foreground">
          Página {currentPage} de {totalPages || 1}
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-8 w-8 p-0"
          onClick={handleNext}
          disabled={currentPage >= totalPages}
        >
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
          <span className="sr-only">Próxima página</span>
        </Button>
      </div>
    </div>
  );
}
