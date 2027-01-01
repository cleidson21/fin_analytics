"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, Loader2, Lock } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { ThemeSwitcher } from "@/components/ui/ThemeSwitcher";
import { useAuth } from "@/contexts/AuthContext";

const API_BASE = process.env.NEXT_PUBLIC_API_URL!;

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => setHydrated(true), []);

  const { login } = useAuth();
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);

    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        const detail =
          typeof body?.detail === "string"
            ? body.detail
            : typeof body?.detail?.message === "string"
              ? body.detail.message
              : "Credenciais inválidas";
        throw new Error(detail);
      }

      const data = await res.json();

      login(data.access_token, data.user);
      const nextParam =
        typeof window !== "undefined"
          ? new URLSearchParams(window.location.search).get("next")
          : null;
      const destination = nextParam?.startsWith("/") && !nextParam.includes("\\")
        ? new URL(nextParam, window.location.origin)
        : null;
      const safeNext =
        destination?.origin === window.location.origin &&
        !destination.pathname.startsWith("//")
          ? destination.pathname + destination.search + destination.hash
          : "/";
      router.push(safeNext);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erro de autenticação");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center bg-background px-4 py-10 text-foreground">
      <div className="absolute right-4 top-4 sm:right-6 sm:top-6">
        <ThemeSwitcher compact />
      </div>

      <div className="w-full max-w-sm space-y-6">
        {/* Brand Header */}
        <div className="flex flex-col items-center text-center">
          <Image
            src="/logo.jpg"
            alt="FinAnalytics"
            width={48}
            height={48}
            priority
            className="mb-3 rounded-xl ring-1 ring-border shadow-xs"
          />
          <h1 className="text-xl font-semibold tracking-tight text-foreground">FinAnalytics</h1>
          <p className="mt-1 text-xs font-medium uppercase tracking-[0.16em] text-brand">
            Wealth OS
          </p>
          <p className="mt-2 text-sm text-muted-foreground">
            Acesse sua plataforma privada de inteligência financeira
          </p>
        </div>

        {/* Auth Card */}
        <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
          {error && (
            <div className="mb-4">
              <StatePanel kind="error" compact description={error} />
            </div>
          )}

          <form method="post" onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="login-email"
                className="block text-xs font-medium text-foreground"
              >
                E-mail
              </label>
              <Input
                id="login-email"
                name="email"
                type="text"
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nome@exemplo.com"
                required
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="login-password"
                className="block text-xs font-medium text-foreground"
              >
                Senha
              </label>
              <div className="relative">
                <Input
                  id="login-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="pr-10"
                  required
                />
                <button
                  type="button"
                  disabled={!hydrated}
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                  aria-pressed={showPassword}
                  className="absolute right-1 top-1/2 inline-flex h-7 w-7 -translate-y-1/2 cursor-pointer items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {showPassword ? (
                    <EyeOff aria-hidden="true" className="h-4 w-4" />
                  ) : (
                    <Eye aria-hidden="true" className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              size="lg"
              disabled={!hydrated || isLoading}
              className="mt-2 w-full bg-brand text-brand-foreground hover:bg-brand/90"
            >
              {isLoading ? (
                <>
                  <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
                  Entrando…
                </>
              ) : (
                "Entrar"
              )}
            </Button>
          </form>
        </div>

        <p className="flex items-center justify-center gap-1.5 text-center text-xs text-muted-foreground">
          <Lock aria-hidden="true" className="h-3.5 w-3.5" />
          Motor financeiro privado · Sessão autenticada localmente
        </p>
      </div>
    </div>
  );
}
