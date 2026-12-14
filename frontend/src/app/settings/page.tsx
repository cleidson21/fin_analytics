"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  Bot,
  Building2,
  Database,
  Download,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Plug,
  ShieldCheck,
  Trash2,
  User,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { OperationsDiagnosticsPanel } from "@/components/operations/OperationsDiagnosticsPanel";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input } from "@/components/ui/Field";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDateTime } from "@/lib/formatters";
import {
  formatCertificateHeadline,
  useOperationsStatus,
  type OperationsStatusData,
} from "./OperationsStatus";

type SettingsTab = "security" | "integrations" | "ai" | "operations";

function translateProviderState(raw: string | undefined): {
  label: string;
  tone: StatusTone;
  detail: string;
} {
  const code = (raw ?? "UNKNOWN").toUpperCase();
  switch (code) {
    case "ADMITTED_NOT_PROBED":
      return {
        label: "Admitida · não testada",
        tone: "info",
        detail: "Fonte pública admitida localmente; sem teste de rede nesta tela.",
      };
    case "CONFIGURED":
    case "CONFIGURED_NOT_PROBED":
    case "PRESENT":
    case "PRESENT_NOT_PROBED":
      return {
        label: "Configurada · não testada",
        tone: "info",
        detail: "Credencial detectada no ambiente servidor; disponibilidade externa não testada.",
      };
    case "ABSENT":
    case "NOT_CONFIGURED":
    case "MISSING_CREDENTIAL":
      return {
        label: "Não configurada",
        tone: "warning",
        detail: "Nenhuma credencial configurada no servidor para esta fonte.",
      };
    case "LEGACY_NOT_PROBED":
      return {
        label: "Legada · uso restrito",
        tone: "neutral",
        detail: "Disponível apenas para consultas históricas/compatibilidade; sem teste de rede.",
      };
    case "UNAVAILABLE":
    case "DISABLED":
      return {
        label: "Indisponível",
        tone: "negative",
        detail: "Fonte desabilitada ou indisponível no ambiente atual.",
      };
    default:
      return {
        label: "Disponibilidade desconhecida",
        tone: "neutral",
        detail: "Estado não verificado em tempo real.",
      };
  }
}

function PasswordInputWithToggle({
  id,
  label,
  value,
  onChange,
  autoComplete,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
}) {
  const [visible, setVisible] = useState(false);

  return (
    <div>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <div className="relative">
        <Input
          id={id}
          type={visible ? "text" : "password"}
          autoComplete={autoComplete}
          required
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="pr-10"
        />
        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-label={visible ? `Ocultar ${label.toLowerCase()}` : `Mostrar ${label.toLowerCase()}`}
          aria-pressed={visible}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {visible ? (
            <EyeOff className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Eye className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </div>
    </div>
  );
}

function PasswordSection() {
  const { user, logout } = useAuth();
  const [available, setAvailable] = useState<boolean | null>(null);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    requestFromAPI<{ available: boolean }>("/auth/password-change/availability", {
      signal: controller.signal,
    }).then(
      (result) => {
        if (!controller.signal.aborted) setAvailable(result.available);
      },
      () => {
        if (!controller.signal.aborted) setAvailable(false);
      },
    );
    return () => controller.abort();
  }, [user]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setMessage("");
    if (next !== confirmation) {
      setMessage("A confirmação não corresponde à nova senha.");
      return;
    }
    setBusy(true);
    try {
      await requestFromAPI<void>("/auth/password-change", {
        method: "POST",
        body: JSON.stringify({
          current_password: current,
          new_password: next,
          confirmation,
        }),
      });
      setCurrent("");
      setNext("");
      setConfirmation("");
      logout();
      window.location.assign("/login?password_changed=1");
    } catch (error) {
      if (error instanceof APIRequestError && error.status === 400) {
        setMessage("Senha atual incorreta.");
      } else if (error instanceof APIRequestError && error.status === 429) {
        setMessage("Muitas tentativas. Tente novamente mais tarde.");
      } else if (error instanceof APIRequestError && error.status === 422) {
        setMessage("Confira a nova senha. Use de 12 a 72 caracteres e confirme-a.");
      } else {
        setMessage("Não foi possível alterar a senha. Tente novamente.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <SurfaceCard as="section" aria-label="Alterar senha">
      <SurfaceCardHeader>
        <div className="flex items-center gap-2">
          <Lock className="h-4 w-4 text-brand" aria-hidden="true" />
          <SurfaceCardEyebrow>Alterar senha</SurfaceCardEyebrow>
        </div>
        {available === false && <StatusBadge tone="neutral">Indisponível</StatusBadge>}
      </SurfaceCardHeader>
      <SurfaceCardContent>
        {available === null ? (
          <p role="status" className="text-xs text-muted-foreground">
            Verificando disponibilidade da troca de senha…
          </p>
        ) : !available ? (
          <p className="text-xs text-muted-foreground">
            A alteração de senha não está habilitada nesta instalação no momento.
          </p>
        ) : (
          <form onSubmit={submit} className="max-w-md space-y-3.5">
            <p className="text-xs text-muted-foreground">
              Após salvar, sua sessão atual será encerrada para novo login com a nova senha.
            </p>
            <PasswordInputWithToggle
              id="settings-current-password"
              label="Senha atual"
              value={current}
              onChange={setCurrent}
              autoComplete="current-password"
            />
            <PasswordInputWithToggle
              id="settings-new-password"
              label="Nova senha"
              value={next}
              onChange={setNext}
              autoComplete="new-password"
            />
            <PasswordInputWithToggle
              id="settings-confirm-password"
              label="Confirmar nova senha"
              value={confirmation}
              onChange={setConfirmation}
              autoComplete="new-password"
            />
            {message && (
              <p role="alert" className="text-xs font-medium text-destructive">
                {message}
              </p>
            )}
            <Button type="submit" size="sm" disabled={busy}>
              {busy ? "Salvando…" : "Salvar nova senha"}
            </Button>
          </form>
        )}
      </SurfaceCardContent>
    </SurfaceCard>
  );
}

function SecurityTab({
  status,
  loading,
  error,
}: {
  status: OperationsStatusData | null;
  loading: boolean;
  error: string;
}) {
  const { user } = useAuth();
  const certInfo = status ? formatCertificateHeadline(status.certificate) : null;
  const wealthCertInfo = status?.wealth_certificate
    ? formatCertificateHeadline(status.wealth_certificate)
    : null;

  return (
    <div className="space-y-5">
      {/* Access Authorization & Session */}
      <SurfaceCard as="section" aria-label="Autorização e sessão">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
            <SurfaceCardEyebrow>Acesso e autorização</SurfaceCardEyebrow>
          </div>
          {certInfo && <StatusBadge tone={certInfo.tone}>{certInfo.badge}</StatusBadge>}
        </SurfaceCardHeader>
        <SurfaceCardContent className="divide-y divide-border-subtle">
          <div className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
            <div className="space-y-0.5">
              <div className="flex items-center gap-1.5">
                <p className="text-sm font-medium text-foreground">
                  {loading
                    ? "Verificando autorização de acesso…"
                    : certInfo
                      ? certInfo.headline
                      : error || "Autorização indisponível"}
                </p>
                {status && (
                  <ContextualHelp
                    label="Detalhes técnicos da autorização"
                    variant="popover"
                    icon="info"
                    title="Certificado de escopo local"
                    technicalNote={`state=${status.certificate.state} · expires_at=${status.certificate.expires_at ?? "null"} · days_remaining=${status.certificate.days_remaining ?? "null"}`}
                  >
                    <p>
                      A leitura financeira local é autorizada por um certificado de escopo
                      assinado no servidor, sem exposição de chaves privadas ao navegador.
                    </p>
                    {status.certificate.expires_at && (
                      <p>
                        Validade registrada:{" "}
                        <strong className="text-foreground">
                          {formatBrDate(status.certificate.expires_at)}
                        </strong>
                        .
                      </p>
                    )}
                  </ContextualHelp>
                )}
              </div>
              <p className="text-xs text-muted-foreground">
                Autorização local para consulta às suas contas e registros financeiros.
              </p>
            </div>
          </div>

          {wealthCertInfo && status?.wealth_certificate && (
            <div className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="space-y-0.5">
                <p className="text-sm font-medium text-foreground">
                  Investimentos · {wealthCertInfo.headline}
                </p>
                <p className="text-xs text-muted-foreground">
                  Autorização independente do escopo patrimonial (carteira, posições e importações
                  MyProfit).
                </p>
              </div>
              <StatusBadge tone={wealthCertInfo.tone}>{wealthCertInfo.badge}</StatusBadge>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 py-3 last:pb-0">
            <div className="space-y-0.5">
              <p className="text-sm font-medium text-foreground">Sessão atual</p>
              <p className="text-xs text-muted-foreground">
                Autenticado como <strong className="text-foreground">{user?.email}</strong>. Esta
                tela confirma apenas a sessão corrente e não gerencia outros dispositivos.
              </p>
            </div>
            <StatusBadge tone="positive" dot>
              Ativa
            </StatusBadge>
          </div>
        </SurfaceCardContent>
      </SurfaceCard>

      <PasswordSection />

      {/* Direct links to Profile & Accounts without duplicating their forms */}
      <SurfaceCard as="section" aria-label="Atalhos de perfil e contas">
        <SurfaceCardHeader>
          <SurfaceCardEyebrow>Perfil e contas vinculadas</SurfaceCardEyebrow>
        </SurfaceCardHeader>
        <SurfaceCardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Link
            href="/profile"
            className="group flex items-center justify-between gap-3 rounded-xl border border-border-subtle bg-surface/50 px-4 py-3 transition-colors hover:border-border hover:bg-accent/50"
          >
            <div className="flex items-center gap-3">
              <User className="h-4 w-4 text-brand" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-foreground">Perfil e contexto declarado</p>
                <p className="text-xs text-muted-foreground">
                  Renda declarada, fontes recorrentes e dados locais
                </p>
              </div>
            </div>
            <ArrowUpRight className="h-4 w-4 text-muted-foreground group-hover:text-foreground" />
          </Link>

          <Link
            href="/accounts"
            className="group flex items-center justify-between gap-3 rounded-xl border border-border-subtle bg-surface/50 px-4 py-3 transition-colors hover:border-border hover:bg-accent/50"
          >
            <div className="flex items-center gap-3">
              <Building2 className="h-4 w-4 text-info-foreground" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-foreground">Contas conectadas</p>
                <p className="text-xs text-muted-foreground">
                  Instituições bancárias e cartões sincronizados
                </p>
              </div>
            </div>
            <ArrowUpRight className="h-4 w-4 text-muted-foreground group-hover:text-foreground" />
          </Link>
        </SurfaceCardContent>
      </SurfaceCard>
    </div>
  );
}

function IntegrationsTab({
  status,
  loading,
  error,
}: {
  status: OperationsStatusData | null;
  loading: boolean;
  error: string;
}) {
  const providers = status?.providers ?? {};

  const externalSources: Array<{
    key: string;
    name: string;
    scope: string;
    rawState: string | undefined;
    note: string;
  }> = [
    {
      key: "BCB_SGS",
      name: "Banco Central (BCB / SGS)",
      scope: "Indicadores macroeconômicos (Selic, CDI, IPCA, PTAX)",
      rawState: providers.BCB_SGS,
      note: "Séries públicas sob demanda ou sincronização controlada.",
    },
    {
      key: "CVM",
      name: "CVM (Documentos oficiais)",
      scope: "Anúncios e comunicados oficiais de proventos e eventos",
      rawState: providers.CVM,
      note: "Cobertura limitada a documentos publicados e admitidos.",
    },
    {
      key: "brapi",
      name: "brapi (Mercado brasileiro)",
      scope: "Cotações e fundamentos públicos da B3",
      rawState: providers.brapi,
      note: "Requer token configurado no servidor; sujeito a limites de quota do plano.",
    },
    {
      key: "yfinance",
      name: "yfinance",
      scope: "Séries históricas legadas e referências auxiliares",
      rawState: providers.yfinance,
      note: "Uso restrito para compatibilidade; não substitui fonte oficial.",
    },
  ];

  return (
    <div className="space-y-5">
      {error && (
        <StatePanel
          kind="unavailable"
          compact
          title="Estado das integrações indisponível"
          description={error}
        />
      )}

      {/* Primary Owned Data Sources */}
      <SurfaceCard as="section" aria-label="Fontes da sua conta">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <Plug className="h-4 w-4 text-brand" aria-hidden="true" />
            <SurfaceCardEyebrow>Fontes financeiras da conta</SurfaceCardEyebrow>
            <ContextualHelp
              label="Sobre o estado das integrações"
              variant="popover"
              icon="info"
              title="Configuração vs. disponibilidade comprovada"
            >
              <p>
                Esta tela exibe apenas a situação conhecida localmente no servidor. Nenhuma
                consulta externa autenticada é disparada automaticamente ao abrir Configurações,
                evitando consumo de quotas reais.
              </p>
              <p>Nenhuma chave de API, token ou segredo é enviado ao navegador.</p>
            </ContextualHelp>
          </div>
          {status && (
            <span className="financial-figure text-[11px] text-muted-foreground">
              Lido em {formatBrDateTime(status.evaluated_at)}
            </span>
          )}
        </SurfaceCardHeader>
        <SurfaceCardContent className="divide-y divide-border-subtle">
          <div className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
            <div className="space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-medium text-foreground">Pierre Finance (Open Finance)</p>
                <StatusBadge tone="info">Sincronização controlada</StatusBadge>
              </div>
              <p className="text-xs text-muted-foreground">
                Transações bancárias, cartões, categorias e histórico de parcelas observadas.
              </p>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link href="/accounts">
                Ver contas
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-3 last:pb-0">
            <div className="space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-medium text-foreground">MyProfit</p>
                <StatusBadge tone="neutral">Importação manual auditada</StatusBadge>
              </div>
              <p className="text-xs text-muted-foreground">
                Posições de investimentos, evolução mensal e histórico de proventos via arquivos
                revisados em Governança.
              </p>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link href="/governance/imports">
                Ir para Importações
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        </SurfaceCardContent>
      </SurfaceCard>

      {/* External Market & Reference Providers */}
      <SurfaceCard as="section" aria-label="Provedores externos de mercado">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-info-foreground" aria-hidden="true" />
            <SurfaceCardEyebrow>Provedores públicos e de mercado</SurfaceCardEyebrow>
          </div>
          <StatusBadge tone="neutral">Sem teste de rede ativo</StatusBadge>
        </SurfaceCardHeader>
        <SurfaceCardContent>
          {loading && !status ? (
            <div className="h-32 animate-pulse rounded-lg bg-surface motion-reduce:animate-none" />
          ) : (
            <div className="divide-y divide-border-subtle">
              {externalSources.map((src) => {
                const stateInfo = translateProviderState(src.rawState);
                return (
                  <div
                    key={src.key}
                    className="flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex items-center gap-1.5">
                        <p className="text-sm font-medium text-foreground">{src.name}</p>
                        <ContextualHelp
                          label={`Detalhes de cobertura de ${src.name}`}
                          variant="tooltip"
                          icon="info"
                        >
                          <p>{src.note}</p>
                        </ContextualHelp>
                      </div>
                      <p className="text-xs text-muted-foreground">{src.scope}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <StatusBadge tone={stateInfo.tone}>{stateInfo.label}</StatusBadge>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </SurfaceCardContent>
      </SurfaceCard>
    </div>
  );
}

function AiGovernanceTab({ status }: { status: OperationsStatusData | null }) {
  const aiRuntime = status?.ai_runtime ?? null;
  const policyLabel = aiRuntime?.execution_policy
    ? `Política ${aiRuntime.execution_policy}`
    : "Política LOCAL_ONLY";
  const deterministicActive =
    !aiRuntime?.deterministic_state ||
    aiRuntime.deterministic_state.toUpperCase() === "ACTIVE" ||
    aiRuntime.deterministic_state.toUpperCase() === "AVAILABLE";
  const ollamaBadge =
    aiRuntime?.ollama_state?.toUpperCase() === "AVAILABLE"
      ? { label: "Disponível (local)", tone: "info" as StatusTone }
      : { label: "Suspensa", tone: "warning" as StatusTone };
  const remoteBadge =
    aiRuntime?.remote_consent_state?.toUpperCase() === "CONSENTED"
      ? { label: "Consentimento registrado", tone: "info" as StatusTone }
      : { label: "Desativado · requer consentimento", tone: "neutral" as StatusTone };

  return (
    <div className="space-y-5">
      <SurfaceCard as="section" aria-label="Política de Inteligência Artificial">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-brand" aria-hidden="true" />
            <SurfaceCardEyebrow>Governança de Inteligência Artificial</SurfaceCardEyebrow>
            <ContextualHelp
              label="Sobre a política LOCAL_ONLY e gates de IA"
              variant="popover"
              icon="info"
              title="Limites de privacidade e execução de IA"
              technicalNote={
                aiRuntime
                  ? `execution_policy=${aiRuntime.execution_policy ?? "LOCAL_ONLY"} · deterministic=${aiRuntime.deterministic_state ?? "ACTIVE"} · ollama=${aiRuntime.ollama_state ?? "SUSPENDED"} · remote=${aiRuntime.remote_consent_state ?? "DISABLED"}`
                  : "execution_policy=LOCAL_ONLY · remote_llm=DISABLED · local_llm=SUSPENDED"
              }
            >
              <p>
                A plataforma separa estritamente cálculos financeiros (determinísticos no servidor)
                de recursos de IA generativa. Nenhum modelo pode alterar transações, categorias ou
                cálculos financeiros de forma autônoma.
              </p>
              <p>
                A política atual exige execução local (<code>LOCAL_ONLY</code>) e consentimento
                explícito antes de qualquer integração externa futura.
              </p>
            </ContextualHelp>
          </div>
          <StatusBadge tone="neutral">{policyLabel}</StatusBadge>
        </SurfaceCardHeader>
        <SurfaceCardContent className="divide-y divide-border-subtle">
          <div className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
            <div className="space-y-0.5">
              <p className="text-sm font-medium text-foreground">
                Inteligência determinística (local)
              </p>
              <p className="text-xs text-muted-foreground">
                Insights, briefings estruturados e consultas guiadas baseadas exclusivamente em
                fatos governados, sem modelos generativos.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge tone={deterministicActive ? "positive" : "warning"} dot>
                {deterministicActive ? "Ativa" : "Indisponível"}
              </StatusBadge>
              <Button asChild variant="outline" size="sm">
                <Link href="/intelligence">
                  Abrir Central
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="space-y-0.5">
              <p className="text-sm font-medium text-foreground">Execução local (Ollama)</p>
              <p className="text-xs text-muted-foreground">
                Runtime local previsto para resumos privados no próprio equipamento. Atualmente
                suspenso para priorizar os módulos determinísticos.
              </p>
            </div>
            <StatusBadge tone={ollamaBadge.tone}>{ollamaBadge.label}</StatusBadge>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-3 last:pb-0">
            <div className="space-y-0.5">
              <p className="text-sm font-medium text-foreground">
                Provedores remotos (Gemini / APIs externas)
              </p>
              <p className="text-xs text-muted-foreground">
                Bloqueados por padrão pela política de privacidade. Requerem habilitação explícita e
                consentimento de envio mínimo de contexto antes de qualquer uso.
              </p>
            </div>
            <StatusBadge tone={remoteBadge.tone}>{remoteBadge.label}</StatusBadge>
          </div>
        </SurfaceCardContent>
      </SurfaceCard>
    </div>
  );
}

function DataAndOperationsTab() {
  const [clearModalOpen, setClearModalOpen] = useState(false);
  const [localNotice, setLocalNotice] = useState("");

  function handleExportLocalProfile() {
    const data = {
      profile: window.localStorage.getItem("fin_profile_extended"),
      exported_at: new Date().toISOString(),
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "finanalytics_perfil_local.json";
    anchor.click();
    URL.revokeObjectURL(url);
    setLocalNotice("Arquivo JSON do perfil local gerado para download.");
  }

  function handleConfirmClearLocal() {
    window.localStorage.removeItem("fin_profile_extended");
    setClearModalOpen(false);
    setLocalNotice("Dados locais do perfil removidos deste navegador.");
  }

  return (
    <div className="space-y-6">
      {/* Shared Read-Only Database & Backup Diagnostics (same component as /governance/database) */}
      <OperationsDiagnosticsPanel compactHeader />

      {/* Local Browser Preferences & Export */}
      <SurfaceCard as="section" aria-label="Dados locais do navegador">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <SurfaceCardEyebrow>Dados locais deste navegador</SurfaceCardEyebrow>
          </div>
          <Link
            href="/governance/database"
            className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <span>Rota de Governança</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </SurfaceCardHeader>
        <SurfaceCardContent className="divide-y divide-border-subtle">
          <div className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
            <div className="space-y-0.5">
              <p className="text-sm font-medium text-foreground">Exportar perfil local (JSON)</p>
              <p className="text-xs text-muted-foreground">
                Baixa apenas as preferências de perfil salvas neste navegador; não exporta o ledger
                do servidor.
              </p>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={handleExportLocalProfile}>
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Exportar JSON
            </Button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-3 last:pb-0">
            <div className="space-y-0.5">
              <p className="text-sm font-medium text-foreground">Limpar perfil salvo localmente</p>
              <p className="text-xs text-muted-foreground">
                Remove nome de exibição, cargo e empresa salvos apenas no navegador. Nenhum dado do
                banco de dados é afetado.
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="border-destructive/40 text-destructive hover:bg-destructive/10"
              onClick={() => setClearModalOpen(true)}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Limpar dados locais
            </Button>
          </div>

          {localNotice && (
            <p role="status" className="pt-3 text-xs font-medium text-financial-positive">
              {localNotice}
            </p>
          )}
        </SurfaceCardContent>
      </SurfaceCard>

      <ModalDialog
        open={clearModalOpen}
        onOpenChange={setClearModalOpen}
        title="Limpar dados locais do perfil?"
        description="Esta ação remove apenas o perfil estendido salvo neste navegador (nome de exibição, ocupação, empresa e regime tributário). Seus dados financeiros no servidor permanecem intactos."
      >
        <div className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Você poderá preencher essas informações novamente a qualquer momento em{" "}
            <strong className="text-foreground">Perfil</strong>.
          </p>
          <div className="flex justify-end gap-2 border-t border-border-subtle pt-4">
            <Button type="button" variant="outline" size="sm" onClick={() => setClearModalOpen(false)}>
              Cancelar
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              onClick={handleConfirmClearLocal}
            >
              Confirmar limpeza local
            </Button>
          </div>
        </div>
      </ModalDialog>
    </div>
  );
}

export default function SettingsPage() {
  const { user, isLoading: authLoading } = useAuth();
  const [activeTab, setActiveTab] = useState<SettingsTab>("security");
  const { status, loading, error } = useOperationsStatus();

  useEffect(() => {
    if (typeof window === "undefined") return;
    const requested = new URLSearchParams(window.location.search).get("tab");
    if (
      requested === "security" ||
      requested === "integrations" ||
      requested === "ai" ||
      requested === "operations"
    ) {
      setActiveTab(requested);
    }
  }, []);

  if (!authLoading && !user) {
    return <AuthRequiredCard title="Configurações" />;
  }

  return (
    <PageLayout title="Configurações" hideTitle>
      <h1 className="sr-only">Configurações</h1>

      <div className="mx-auto max-w-4xl space-y-5 pb-12">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SegmentedTabs
            activeId={activeTab}
            onChange={(id) => setActiveTab(id as SettingsTab)}
            ariaLabel="Seções de Configurações"
            items={[
              { id: "security", label: "Segurança" },
              { id: "integrations", label: "Integrações" },
              { id: "ai", label: "Inteligência Artificial" },
              { id: "operations", label: "Dados e operações" },
            ]}
          />
        </div>

        {activeTab === "security" && (
          <SecurityTab status={status} loading={loading} error={error} />
        )}
        {activeTab === "integrations" && (
          <IntegrationsTab status={status} loading={loading} error={error} />
        )}
        {activeTab === "ai" && <AiGovernanceTab status={status} />}
        {activeTab === "operations" && <DataAndOperationsTab />}
      </div>
    </PageLayout>
  );
}
