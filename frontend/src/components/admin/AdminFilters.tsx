import React from "react";

interface AdminFiltersProps {
  children: React.ReactNode;
}

export function AdminFilters({ children }: AdminFiltersProps) {
  return (
    <div className="mb-5 flex flex-col gap-3 rounded-xl border border-border bg-card p-4 shadow-xs md:flex-row md:items-center md:justify-between">
      {children}
    </div>
  );
}
