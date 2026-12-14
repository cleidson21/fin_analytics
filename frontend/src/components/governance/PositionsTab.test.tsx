// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({
    user: { id: "u1", name: "Admin", email: "admin@example.test", role: "ADMIN" },
    isAdmin: true,
    isViewer: false,
    isLoading: false,
  }),
}));

vi.mock("@/hooks/usePositionsAdmin", () => ({
  usePositionsAdmin: () => ({
    data: [
      {
        id: "pos-1",
        ticker: "KNCR11",
        classe_ativo: "FII",
        data_snapshot: "2026-12-02",
        account_id: "carteira-principal",
        source_type: "MYPROFIT_ATIVOS",
        quantidade: 100,
        preco_medio: 102.5,
        valor_investido: 10250,
        observacao: "",
      },
    ],
    total: 1,
    isLoading: false,
    refetch: vi.fn(),
  }),
}));

import { PositionsTab } from "./PositionsTab";

afterEach(cleanup);

describe("PositionsTab read-only governance boundary", () => {
  it("never renders unauthorized inline Edit actions even for admin users", () => {
    render(<PositionsTab />);
    expect(screen.getByText("KNCR11")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Editar/i })).toBeNull();
    expect(screen.queryByText("Ações")).toBeNull();
  });
});
