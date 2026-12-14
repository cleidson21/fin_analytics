// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";

let mockPathname = "/";
vi.mock("next/navigation", () => ({
  usePathname: () => mockPathname,
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/image", () => ({
  default: (props: React.ImgHTMLAttributes<HTMLImageElement>) => (
    // eslint-disable-next-line @next/next/no-img-element
    <img alt={props.alt ?? ""} src={String(props.src ?? "")} />
  ),
}));
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: "u1",
      name: "Titular Sintético",
      email: "owner@example.test",
      role: "OWNER",
      is_active: true,
      is_verified: true,
    },
    logout: vi.fn(),
  }),
}));

import { ThemeProvider } from "@/contexts/ThemeContext";
import { AppShell } from "./AppShell";
import { PageLayout } from "./PageLayout";

beforeEach(() => {
  mockPathname = "/wealth/evolution";
  window.localStorage.clear();
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: vi.fn(() => ({
      matches: false,
      media: "(prefers-color-scheme: dark)",
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

afterEach(() => {
  cleanup();
});

describe("AppShell and TopNav mobile navigation", () => {
  it("opens and closes the mobile navigation drawer with access to all primary areas", () => {
    render(
      <ThemeProvider>
        <AppShell>
          <PageLayout title="Evolução">
            <div>Conteúdo sintético</div>
          </PageLayout>
        </AppShell>
      </ThemeProvider>,
    );

    const openBtn = screen.getByRole("button", { name: "Abrir menu de navegação" });
    expect(openBtn.getAttribute("aria-expanded")).toBe("false");

    fireEvent.click(openBtn);
    expect(openBtn.getAttribute("aria-expanded")).toBe("true");

    const dialog = screen.getByRole("dialog", { name: "Navegação principal" });
    expect(dialog).toBeTruthy();
    expect(dialog.textContent).toContain("Controle Financeiro");
    expect(dialog.textContent).toContain("Investimentos");
    expect(dialog.textContent).toContain("Inteligência Patrimonial");
    expect(dialog.textContent).toContain("Governança");
    expect(dialog.textContent).toContain("Configurações");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Navegação principal" })).toBeNull();
  });

  it("renders login route without product navigation chrome", () => {
    mockPathname = "/login";
    render(
      <ThemeProvider>
        <AppShell>
          <div>Tela de login</div>
        </AppShell>
      </ThemeProvider>,
    );

    expect(screen.getByText("Tela de login")).toBeTruthy();
    expect(screen.queryByRole("navigation", { name: "Navegação principal" })).toBeNull();
  });
});
