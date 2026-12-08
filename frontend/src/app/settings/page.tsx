"use client";

import { useState } from "react";
import { useEffect } from "react";
import { requestFromAPI, APIRequestError } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { PageLayout } from "@/components/layout/PageLayout";
import { ThemeSwitcher } from "@/components/ui/ThemeSwitcher";
import { OperationsStatus } from "./OperationsStatus";
import {
  ShieldCheck,
  Lock,
  Monitor,
  Globe,
  Sun,
  Download,
  Trash2,
  AlertTriangle,
  ChevronRight,
  Smartphone,
} from "lucide-react";

function SectionCard({
  title,
  subtitle,
  icon: Icon,
  iconColor,
  children,
}: {
  title: string;
  subtitle: string;
  icon: React.ElementType;
  iconColor: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-2xl border border-border bg-muted/30 overflow-hidden">
      <div className="flex items-center gap-3 border-b border-border px-6 py-4">
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${iconColor}`}>
          <Icon className="w-4 h-4" />
        </div>
        <div>
          <p className="text-sm font-semibold text-foreground">{title}</p>
          <p className="text-xs text-muted-foreground">{subtitle}</p>
        </div>
      </div>
      <div className="divide-y divide-border">{children}</div>
    </div>
  );
}

function SettingsRow({
  icon: Icon,
  label,
  description,
  badge,
  action,
  danger = false,
}: {
  icon: React.ElementType;
  label: string;
  description?: string;
  badge?: string;
  action?: React.ReactNode;
  danger?: boolean;
}) {
  return (
    <div className={`flex items-center gap-4 px-6 py-4 transition-colors hover:bg-muted/30 ${danger ? "hover:bg-red-500/[0.03]" : ""}`}>
      <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${danger ? "bg-red-500/10 text-red-400" : "bg-muted/40 text-muted-foreground"}`}>
        <Icon className="w-4 h-4" />
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <p className={`text-sm font-medium ${danger ? "text-red-400" : "text-foreground"}`}>{label}</p>
          {badge && (
            <span className="rounded-full bg-muted/50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground ring-1 ring-inset ring-border">
              {badge}
            </span>
          )}
        </div>
        {description && <p className="text-xs text-muted-foreground mt-0.5">{description}</p>}
      </div>
      {action ?? (
        <ChevronRight className={`w-4 h-4 shrink-0 ${danger ? "text-red-400/50" : "text-muted-foreground"}`} />
      )}
    </div>
  );
}

function ToggleSwitch({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full transition-colors duration-200 focus:outline-none
        ${checked ? "bg-emerald-500" : "bg-muted/70"}`}
    >
      <span
        className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow transition-transform duration-200
          ${checked ? "translate-x-4" : "translate-x-1"}`}
      />
    </button>
  );
}

function PasswordSection() {
  const { user, logout } = useAuth();
  const [available, setAvailable] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    requestFromAPI<{ available: boolean }>("/auth/password-change/availability", { signal: controller.signal })
      .then((result) => setAvailable(result.available), () => setAvailable(false));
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
        body: JSON.stringify({ current_password: current, new_password: next, confirmation }),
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
        setMessage("Confira a nova senha. Use de 12 a 72 bytes e confirme-a.");
      } else {
        setMessage("Não foi possível alterar a senha. Tente novamente.");
      }
    } finally {
      setBusy(false);
    }
  }

  if (!available) return <SettingsRow icon={Lock} label="Alterar senha" description="Aguardando atualização de segurança desta instalação" action={<span className="text-xs text-muted-foreground">Indisponível</span>} />;
  return (
    <form onSubmit={submit} className="space-y-3 px-6 py-4">
      <p className="text-sm font-medium">Alterar senha</p>
      <p className="text-xs text-muted-foreground">Após salvar, entre novamente em todos os dispositivos.</p>
      {[
        { label: "Senha atual", value: current, change: setCurrent },
        { label: "Nova senha", value: next, change: setNext },
        { label: "Confirmar nova senha", value: confirmation, change: setConfirmation },
      ].map((field) => (
        <label key={field.label} className="block space-y-1 text-sm">
          <span>{field.label}</span>
          <input type="password" autoComplete="off" required value={field.value} onChange={(event) => field.change(event.target.value)} className="block w-full rounded-lg border border-input bg-background px-3 py-2" />
        </label>
      ))}
      {message && <p role="alert" className="text-sm text-destructive">{message}</p>}
      <button type="submit" disabled={busy} className="rounded-lg bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50">{busy ? "Salvando…" : "Salvar nova senha"}</button>
    </form>
  );
}

export default function SettingsPage() {
  const [emailNotif, setEmailNotif] = useState(true);
  const [weeklyReport, setWeeklyReport] = useState(false);
  const [anomalyAlert, setAnomalyAlert] = useState(true);

  function handleExport() {
    const data = {
      profile: localStorage.getItem("fin_profile_extended"),
      exported_at: new Date().toISOString(),
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "finanalytics_dados.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  function handleClearCache() {
    if (confirm("Isso vai limpar os dados de perfil salvos localmente. Continuar?")) {
      localStorage.removeItem("fin_profile_extended");
      window.location.reload();
    }
  }

  return (
    <PageLayout title="Configurações">
      <div className="max-w-3xl mx-auto space-y-6 pb-12">
        <OperationsStatus />

        {/* Segurança */}
        <SectionCard
          title="Segurança"
          subtitle="Senha e controle de acesso"
          icon={ShieldCheck}
          iconColor="bg-emerald-500/15 text-emerald-400"
        >
          <PasswordSection />
          <SettingsRow
            icon={Smartphone}
            label="Autenticação de dois fatores"
            description="Adicione uma camada extra de proteção"
            badge="Em breve"
            action={<span className="text-xs text-muted-foreground">Indisponível</span>}
          />
          <SettingsRow
            icon={Monitor}
            label="Sessões ativas"
            description="Gerencie onde você está conectado"
            action={
              <span className="rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-400 ring-1 ring-inset ring-emerald-400/20">
                Esta sessão
              </span>
            }
          />
        </SectionCard>

        {/* Notificações */}
        <SectionCard
          title="Notificações"
          subtitle="Controle os alertas que deseja receber"
          icon={Monitor}
          iconColor="bg-sky-500/15 text-sky-400"
        >
          <SettingsRow
            icon={Monitor}
            label="Notificações por e-mail"
            description="Receba resumos e alertas no seu e-mail"
            badge="Em breve"
            action={<ToggleSwitch checked={emailNotif} onChange={setEmailNotif} />}
          />
          <SettingsRow
            icon={Monitor}
            label="Relatório semanal"
            description="Resumo de gastos toda segunda-feira"
            badge="Em breve"
            action={<ToggleSwitch checked={weeklyReport} onChange={setWeeklyReport} />}
          />
          <SettingsRow
            icon={AlertTriangle}
            label="Alertas de anomalias"
            description="Gastos incomuns ou acima da média histórica"
            badge="Em breve"
            action={<ToggleSwitch checked={anomalyAlert} onChange={setAnomalyAlert} />}
          />
        </SectionCard>

        {/* Aparência */}
        <SectionCard
          title="Aparência"
          subtitle="Tema e idioma do sistema"
          icon={Sun}
          iconColor="bg-amber-500/15 text-amber-400"
        >
          <SettingsRow
            icon={Sun}
            label="Tema"
            description="Siga o sistema ou escolha um tema"
            action={<ThemeSwitcher />}
          />
          <SettingsRow
            icon={Globe}
            label="Idioma"
            description="Português (Brasil)"
            badge="Em breve"
            action={
              <span className="rounded-xl bg-muted/45 px-3 py-1 text-xs text-muted-foreground ring-1 ring-inset ring-border">
                🇧🇷 PT-BR
              </span>
            }
          />
        </SectionCard>

        {/* Dados & Sistema */}
        <SectionCard
          title="Dados e Sistema"
          subtitle="Exportar ou limpar dados locais"
          icon={Download}
          iconColor="bg-violet-500/15 text-violet-400"
        >
          <div className="flex items-center gap-4 px-6 py-4 transition-colors hover:bg-muted/30 cursor-pointer" onClick={handleExport}>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted/40 text-muted-foreground">
              <Download className="w-4 h-4" />
            </div>
            <div className="flex-1">
              <p className="text-sm font-medium text-foreground">Exportar meus dados</p>
              <p className="text-xs text-muted-foreground mt-0.5">Baixar perfil e configurações em JSON</p>
            </div>
            <ChevronRight className="w-4 h-4 shrink-0 text-muted-foreground" />
          </div>
          <div className="flex items-center gap-4 px-6 py-4 transition-colors hover:bg-red-500/[0.03] cursor-pointer" onClick={handleClearCache}>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-red-500/10 text-red-400">
              <Trash2 className="w-4 h-4" />
            </div>
            <div className="flex-1">
              <p className="text-sm font-medium text-red-400">Limpar dados locais</p>
              <p className="text-xs text-muted-foreground mt-0.5">Remove o perfil estendido salvo neste navegador</p>
            </div>
            <ChevronRight className="w-4 h-4 shrink-0 text-red-400/50" />
          </div>
        </SectionCard>

      </div>
    </PageLayout>
  );
}
