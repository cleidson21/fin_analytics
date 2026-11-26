"use client";

import React, { useState } from "react";
import { AdminTable, ColumnDef } from "@/components/admin/AdminTable";
import { AdminPagination } from "@/components/admin/AdminPagination";
import { AdminFilters } from "@/components/admin/AdminFilters";
import { PositionEditDialog } from "@/components/admin/PositionEditDialog";
import { Position } from "@/types/entities";
import { usePositionsAdmin } from "@/hooks/usePositionsAdmin";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { Button } from "@/components/ui/button";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";

const quantityFormat = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 8 });
const brlFormat = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

function formatPositionValue(value: string | number | null | undefined, format: Intl.NumberFormat) {
  return value === null || value === undefined || value === "" || !Number.isFinite(Number(value))
    ? "—"
    : format.format(Number(value));
}

export function PositionsTab() {
  const { user, isAdmin, isViewer, isLoading: isAuthLoading } = useCurrentUser();
  
  const [limit] = useState(50);
  const [offset, setOffset] = useState(0);
  const [tickerSearch, setTickerSearch] = useState("");
  const [classeAtivoSearch, setClasseAtivoSearch] = useState("");
  const [dateSearch, setDateSearch] = useState("");
  
  const [activeTicker, setActiveTicker] = useState("");
  const [activeClasseAtivo, setActiveClasseAtivo] = useState("");
  const [activeDate, setActiveDate] = useState("");

  const { data, total, isLoading, refetch } = usePositionsAdmin({
    limit,
    offset,
    ticker: activeTicker,
    classe_ativo: activeClasseAtivo,
    snapshot_date: activeDate,
  });

  const [editingPos, setEditingPos] = useState<Position | null>(null);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setOffset(0);
    setActiveTicker(tickerSearch);
    setActiveClasseAtivo(classeAtivoSearch);
    setActiveDate(dateSearch);
  };

  const columns: ColumnDef<Position>[] = [
    { key: "ticker", header: "Ticker" },
    { 
      key: "classe_ativo", 
      header: "Classe de Ativo",
      renderCell: (row) => <span>{row.classe_ativo || "-"}</span> 
    },
    { 
      key: "data_snapshot", 
      header: "Data de referência",
      renderCell: (row) => {
        if (!row.data_snapshot) return <span>-</span>;
        const parts = String(row.data_snapshot).split("-");
        if (parts.length === 3) return <span>{`${parts[2]}/${parts[1]}/${parts[0]}`}</span>;
        return <span>{row.data_snapshot}</span>;
      }
    },
    { key: "account_id", header: "Escopo da posição", renderCell: (row) => <span>{row.account_id ?? "—"}</span> },
    { key: "source_type", header: "Fonte", renderCell: (row) => <span>{row.source_type ?? "—"}</span> },
    {
      key: "quantidade",
      header: "Quantidade",
      renderCell: (row) => <span>{formatPositionValue(row.quantidade, quantityFormat)}</span>,
    },
    {
      key: "preco_medio",
      header: "Preço Médio",
      renderCell: (row) => <span>{formatPositionValue(row.preco_medio, brlFormat)}</span>,
    },
    {
      key: "valor_investido",
      header: "Total Investido",
      renderCell: (row) => <span>{formatPositionValue(row.valor_investido, brlFormat)}</span>,
    },
    { key: "observacao", header: "Observação" },
  ];

  if (isAdmin) {
    columns.push({
      key: "actions",
      header: "Ações",
      renderCell: (row) => (
        <Button
          variant="admin-outline"
          size="sm"
          onClick={() => setEditingPos(row)}
        >
          Editar
        </Button>
      ),
    });
  }

  // --- Auth Checks ---
  if (isAuthLoading) {
    return <div className="text-zinc-400 p-8">Carregando permissões...</div>;
  }

  if (!user || (!isAdmin && !isViewer)) {
    return (
      <div className="mt-4">
        <AuthRequiredCard title="Administração de Posições" />
      </div>
    );
  }

  return (
    <div className="space-y-6 mt-4">
      <p className="text-sm text-muted-foreground">
        Cada linha registra um ativo, um escopo e uma data de referência. Use o filtro de data para consultar um recorte do histórico.
      </p>
      <AdminFilters>
        <form onSubmit={handleSearch} className="flex w-full flex-wrap items-center gap-2">
          <input
            type="text"
            placeholder="Buscar por Ticker..."
            value={tickerSearch}
            onChange={(e) => setTickerSearch(e.target.value)}
            className="flex-1 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 placeholder-zinc-500 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500"
          />
          <label className="flex items-center gap-2 text-sm text-muted-foreground">
            Data de referência
            <input type="date" value={dateSearch} onChange={(event) => setDateSearch(event.target.value)}
              className="rounded-md border border-input bg-background px-2 py-2 text-foreground" />
          </label>
          <input
            type="text"
            placeholder="Classe de Ativo..."
            value={classeAtivoSearch}
            onChange={(e) => setClasseAtivoSearch(e.target.value)}
            className="flex-1 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 placeholder-zinc-500 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500"
          />
          <Button type="submit" variant="admin-outline">
            Filtrar
          </Button>
        </form>
      </AdminFilters>

      <AdminTable
        columns={columns}
        data={data}
        isLoading={isLoading}
        keyExtractor={(row) => row.id ?? JSON.stringify([row.account_id, row.ticker, row.data_snapshot || row.snapshot_date])}
      />

      <AdminPagination
        total={total}
        limit={limit}
        offset={offset}
        onPageChange={setOffset}
      />

      {isAdmin && editingPos && (
        <PositionEditDialog
          isOpen={true}
          onClose={() => setEditingPos(null)}
          position={editingPos}
          onSuccess={() => refetch()}
        />
      )}
    </div>
  );
}
