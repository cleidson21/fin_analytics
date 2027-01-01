// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";

const pushMock = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
  return vi.fn();
});
const loginMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));
vi.mock("next/image", () => ({
  default: (props: React.ImgHTMLAttributes<HTMLImageElement>) => (
    // eslint-disable-next-line @next/next/no-img-element
    <img alt={props.alt ?? ""} src={String(props.src ?? "")} />
  ),
}));
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({ login: loginMock }),
}));

import { ThemeProvider } from "@/contexts/ThemeContext";
import LoginPage from "./page";

beforeEach(() => {
  pushMock.mockReset();
  loginMock.mockReset();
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
  window.history.replaceState({}, "", "/login");
  vi.unstubAllGlobals();
});

describe("LoginPage", () => {
  it("starts with password hidden and toggles visibility without submitting the form", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(
      <ThemeProvider>
        <LoginPage />
      </ThemeProvider>,
    );

    const passwordInput = screen.getByLabelText("Senha") as HTMLInputElement;
    expect(passwordInput.type).toBe("password");
    expect(passwordInput.getAttribute("autocomplete")).toBe("current-password");

    const toggleBtn = screen.getByRole("button", { name: "Mostrar senha" });
    expect(toggleBtn.getAttribute("type")).toBe("button");
    expect(toggleBtn.getAttribute("aria-pressed")).toBe("false");

    fireEvent.click(toggleBtn);
    expect(passwordInput.type).toBe("text");
    expect(screen.getByRole("button", { name: "Ocultar senha" }).getAttribute("aria-pressed")).toBe("true");
    expect(fetchMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Ocultar senha" }));
    expect(passwordInput.type).toBe("password");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("uses POST form method and never leaks credentials into the URL on submit or Enter", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        access_token: "tok-safe",
        user: { id: "u1", name: "Titular", email: "titular@example.test", role: "USER" },
      }),
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/login");

    const { container } = render(
      <ThemeProvider>
        <LoginPage />
      </ThemeProvider>,
    );

    const form = container.querySelector("form");
    expect(form?.getAttribute("method")?.toLowerCase()).toBe("post");

    fireEvent.change(screen.getByLabelText("E-mail"), {
      target: { value: "titular@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Senha"), {
      target: { value: "Segredo-Super-Seguro-2026!" },
    });
    fireEvent.submit(form!);

    await vi.waitFor(() =>
      expect(loginMock).toHaveBeenCalledWith(
        "tok-safe",
        expect.objectContaining({ email: "titular@example.test" }),
      ),
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(window.location.search).toBe("");
    expect(window.location.href).not.toContain("Segredo-Super-Seguro-2026!");
    expect(window.location.href).not.toContain("titular@example.test");
  });

  it.each([
    ["/v4/ledger", "/v4/ledger"],
    ["//example.test/", "/"],
    ["/\\\\example.test/", "/"],
    ["/v4/..//example.test", "/"],
  ])("handles the next parameter %s with a local destination", async (next, expected) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: "synthetic-token", user: { id: "u1" } }),
    }));
    window.history.replaceState({}, "", "/login?" + new URLSearchParams({ next }));

    const { container } = render(
      <ThemeProvider>
        <LoginPage />
      </ThemeProvider>,
    );
    fireEvent.submit(container.querySelector("form")!);
    await vi.waitFor(() => expect(pushMock).toHaveBeenCalledWith(expected));
  });

  it("displays authentication error feedback without leaking password", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      json: async () => ({ detail: "Credenciais inválidas" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <ThemeProvider>
        <LoginPage />
      </ThemeProvider>,
    );

    fireEvent.change(screen.getByLabelText("E-mail"), {
      target: { value: "titular@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Senha"), {
      target: { value: "SenhaErrada123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));

    expect(await screen.findByText("Credenciais inválidas")).toBeTruthy();
    expect(window.location.search).toBe("");
    expect(loginMock).not.toHaveBeenCalled();
  });
});
