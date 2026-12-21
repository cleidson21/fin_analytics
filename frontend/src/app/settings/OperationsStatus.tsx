"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";

import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDateTime } from "@/lib/formatters";

export type WealthAuthorizationStatus = {
  enabled: boolean;
  state: string;
  expires_at: string | null;
  days_remaining: number | null;
  expiry_attention?: boolean;
  capabilities?: string[];
};

export type OperationsStatusData = {
  session: string;
  certificate: {
    state: string;
    expires_at: string | null;
    days_remaining: number | null;
    expiry_attention?: boolean;
  };
  wealth_authorization?: WealthAuthorizationStatus | null;
  wealth_certificate?: {
    state: string;
    expires_at: string | null;
    days_remaining: number | null;
    expiry_attention?: boolean;
    enabled?: boolean;
  } | null;
  ai_runtime?: {
    execution_policy?: string | null;
    deterministic_state?: string | null;
    ollama_state?: string | null;
    remote_consent_state?: string | null;
  } | null;
  ai_governance?: {
    execution_policy: string;
    runtime_availability: string;
    priority_model: { id: string; label: string };
    recommended_model_id?: string;
    homologated_models?: Array<{
      id: string;
      label: string;
      recommended: boolean;
      homologation_status: string;
      vram_profile: string;
      summary: string;
    }>;
    inference_authorized: boolean;
    audit_state: string;
    r4_gate_open: boolean;
    controlled_activation_ready: boolean;
    controlled_activation_steps: string[];
    limitations: string[];
  } | null;
  database: {
    schema_version: string | null;
    quick_check: string | null;
    check_kind: string;
  };
  services: Record<string, string>;
  providers: Record<string, string>;
  backups: { state: string };
  evaluated_at: string;
};

export function useOperationsStatus() {
  const { user, token } = useAuth();
  const [status, setStatus] = useState<OperationsStatusData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user || !token) {
      setStatus(null);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    requestFromAPI<OperationsStatusData>("/operations/status", { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) {
          setStatus(data);
          setError("");
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setStatus(null);
          setError("Estado operacional indisponível nesta sessão.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [user, token]);

  return { status, loading, error };
}

export function formatCertificateHeadline(
  certificate: OperationsStatusData["certificate"],
): { headline: string; badge: string; tone: StatusTone } {
  const state = certificate.state.toUpperCase();
  const formattedDate = certificate.expires_at ? formatBrDate(certificate.expires_at) : null;
  if (state === "VALID" || state === "ACTIVE" || state === "CERTIFIED") {
    if (certificate.expiry_attention) {
      return {
        headline: formattedDate
          ? `Acesso autorizado até ${formattedDate}`
          : "Acesso autorizado (vencimento próximo)",
        badge:
          certificate.days_remaining !== null
            ? `Vence em ${certificate.days_remaining} dia${certificate.days_remaining === 1 ? "" : "s"}`
            : "Vencimento próximo",
        tone: "warning",
      };
    }
    return {
      headline: formattedDate ? `Acesso autorizado até ${formattedDate}` : "Acesso autorizado",
      badge:
        certificate.days_remaining !== null
          ? `${certificate.days_remaining} dias restantes`
          : "Ativo",
      tone: "positive",
    };
  }
  if (state === "DISABLED_LEGACY_FALLBACK") {
    return {
      headline: "Escopo independente desativado (usando autorização local principal)",
      badge: "Modo padrão",
      tone: "neutral",
    };
  }
  if (state === "EXPIRED") {
    return {
      headline: formattedDate
        ? `Autorização expirada em ${formattedDate}`
        : "Autorização expirada",
      badge: "Expirado",
      tone: "negative",
    };
  }
  return {
    headline: "Autorização de acesso não confirmada",
    badge: "Indisponível",
    tone: "warning",
  };
}

export function OperationsStatus() {
  const { user } = useAuth();
  const { status, loading, error } = useOperationsStatus();

  if (!user) return null;

  return (
    <SurfaceCard as="section" aria-label="Resumo operacional" className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">Resumo operacional</h2>
          {status && (
            <ContextualHelp
              label="Detalhes técnicos do resumo operacional"
              variant="popover"
              icon="info"
              title="Diagnóstico operacional leve"
              technicalNote={`cert=${status.certificate.state} · db=${status.database.check_kind}`}
            >
              <p>
                Estado consultado localmente sem varredura profunda do banco nem chamadas a
                provedores externos.
              </p>
            </ContextualHelp>
          )}
        </div>
        {status && (
          <span className="financial-figure text-[11px] text-muted-foreground">
            Avaliado em {formatBrDateTime(status.evaluated_at)}
          </span>
        )}
      </div>

      {loading && !status && (
        <p role="status" className="mt-2 text-xs text-muted-foreground">
          Verificando estado operacional…
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-xs text-destructive">
          {error}
        </p>
      )}
      {status && (
        <p className="mt-2 text-xs text-muted-foreground">
          {formatCertificateHeadline(status.certificate).headline} · Schema{" "}
          <span className="font-mono text-foreground">
            {status.database.schema_version ?? "indisponível"}
          </span>{" "}
          · Integridade:{" "}
          <span className="text-foreground">
            {status.database.quick_check ?? "não executada (diagnóstico leve)"}
          </span>
          .
        </p>
      )}
    </SurfaceCard>
  );
}
