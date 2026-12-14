"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, ClipboardList, Plus, RefreshCw, ShieldCheck } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  displayWealthAmount,
  PatrimonialComposition,
  patrimonialFXReasons,
  type PatrimonialCompositionData,
} from "@/components/wealth/PatrimonialComposition";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBRDate } from "@/lib/planningLocale";

type Kind = "CASH" | "INVESTMENT" | "LIABILITY";
type Reconciliation = "UNKNOWN" | "OUTSIDE" | "INCLUDED" | "LIABILITY";
type Subject = {
  id: string;
  label: string;
  kind: Kind;
  starts_on: string;
  account_provider: string | null;
};
type Account = { provider: string; external_id: string; name: string; type: string };
type FXEvidence = {
  amount_brl: string | null;
  fx_date: string | null;
  fx_rate: string | null;
  fx_status: "EXACT" | "PREVIOUS" | "UNAVAILABLE" | "NATIVE_BRL" | "VOID";
  fx_reason: string | null;
  fx_version: number | null;
};
type Observation = {
  subject_id: string;
  label: string;
  kind: Kind;
  reference_date: string;
  revision: number;
  current: boolean;
  amount: string | null;
  currency: string | null;
  reconciliation: Reconciliation | null;
  source: "MANUAL";
  evidence_reference: string | null;
  recorded_at: string;
} & FXEvidence;
type Declaration = {
  reference_date: string;
  revision: number;
  assets_declared: boolean;
  liabilities_declared: boolean;
  portfolio_evidence_reference: string | null;
  recorded_at: string;
  fx_evidence: Array<FXEvidence & { subject_id: string; revision: number }>;
};
type Register =
  | { available: false }
  | {
      available: true;
      subjects: Subject[];
      certified_accounts: Account[];
      observations: Observation[];
      declarations: Declaration[];
      composition: PatrimonialCompositionData;
    };

type PositionTab = "history" | "observe" | "component" | "coverage";

const KINDS: Record<Kind, string> = {
  CASH: "Disponibilidade bancária",
  INVESTMENT: "Ativo ou custódia",
  LIABILITY: "Obrigação em aberto",
};
const ACCOUNT_KINDS: Record<string, Kind> = {
  BANK: "CASH",
  INVESTMENT: "INVESTMENT",
  CREDIT: "LIABILITY",
  LOAN: "LIABILITY",
};
const LINKS: Record<Reconciliation, string> = {
  UNKNOWN: "Conciliação pendente",
  OUTSIDE: "Fora da carteira MyProfit",
  INCLUDED: "Já incluído na carteira MyProfit",
  LIABILITY: "Obrigação reconhecida em aberto",
};
const OPAQUE_REFERENCE = "[A-Za-z0-9_-]{1,80}";

function localDate() {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Bahia" }).format(new Date());
}

function messageFor(error: unknown) {
  if (!(error instanceof APIRequestError)) {
    return "Não foi possível comunicar com o registro patrimonial.";
  }
  if (error.code === "PATRIMONIAL_REVISION_CONFLICT") {
    return "O registro foi revisado em outra sessão. Atualize e selecione a revisão vigente antes de tentar novamente.";
  }
  if (error.code === "PATRIMONIAL_COVERAGE_INCOMPLETE") {
    return "Confira a data-base, a conversão elegível e a conciliação dos componentes antes de confirmar a cobertura.";
  }
  if (error.code === "MYPROFIT_MONTH_NOT_AVAILABLE") {
    return "A competência não tem carteira MyProfit admissível. Registre a observação com conciliação pendente.";
  }
  if (error.code === "BEFORE_COMPONENT_START") {
    return "A data é anterior ao início de cobertura do componente.";
  }
  if (error.status === 409) {
    return "O componente já existe ou houve um conflito. Atualize o registro antes de tentar novamente.";
  }
  if (error.status === 403) return "A sessão atual não tem autorização para esta operação.";
  if (error.status === 422) {
    return "Confira o valor, a moeda, a data-base e a referência informada.";
  }
  return "O registro patrimonial está temporariamente indisponível.";
}

function ObservationFX({ value }: { value: FXEvidence }) {
  if (value.fx_status === "VOID" || value.fx_status === "NATIVE_BRL") return null;
  if (!value.fx_date) {
    return (
      <p className="text-xs text-muted-foreground">
        Equivalente em BRL indisponível. {patrimonialFXReasons[value.fx_reason ?? ""]}
      </p>
    );
  }
  return (
    <p className="text-xs text-muted-foreground">
      {displayWealthAmount(value.amount_brl)} · BCB/SGS 1, venda · taxa{" "}
      {value.fx_rate?.replace(".", ",")} de {formatBRDate(value.fx_date)}
      {value.fx_status === "PREVIOUS" && " · observação anterior"}
      {value.fx_version != null && ` · versão ${value.fx_version}`}
    </p>
  );
}

export default function PatrimonialRegisterPage() {
  const { user } = useAuth();
  return <RegisterSession key={user?.id ?? "local"} />;
}

function RegisterSession() {
  const [day, setDay] = useState(localDate);
  const month = day.slice(0, 7);
  const [activeTab, setActiveTab] = useState<PositionTab>("history");
  const [loaded, setLoaded] = useState<{ day: string; data: Register } | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const [kind, setKind] = useState<Kind>("CASH");
  const [accountKey, setAccountKey] = useState("");
  const [name, setName] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [revision, setRevision] = useState(0);
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("BRL");
  const [reconciliation, setReconciliation] = useState<Reconciliation>("UNKNOWN");
  const [evidence, setEvidence] = useState("");
  const [confirmInvalidateOpen, setConfirmInvalidateOpen] = useState(false);

  const [assets, setAssets] = useState(false);
  const [liabilities, setLiabilities] = useState(false);
  const [portfolioEvidence, setPortfolioEvidence] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    const params = new URLSearchParams({ month, reference_date: day });
    void requestFromAPI<Register>(`/patrimonial/register?${params}`, { signal: abort.signal })
      .then((data) => {
        if (!abort.signal.aborted) setLoaded({ day, data });
      })
      .catch((caught) => {
        if (!abort.signal.aborted) setError(messageFor(caught));
      });
    return () => abort.abort();
  }, [day, month, refresh]);

  const register = loaded?.day === day ? loaded.data : null;
  const data = register?.available ? register : null;
  const subject = data?.subjects.find((row) => row.id === subjectId);
  const existing = data?.observations.find(
    (row) => row.current && row.reference_date === day && row.subject_id === subjectId,
  );
  const declaration = data?.declarations.find((row) => row.reference_date === day);

  async function save(path: string, body: object, onSuccess: () => void, success: string) {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice("");
    try {
      await requestFromAPI(path, {
        method: "POST",
        signal: new AbortController().signal,
        body: JSON.stringify(body),
      });
      onSuccess();
      setNotice(success);
      setRefresh((value) => value + 1);
    } catch (caught) {
      setError(messageFor(caught));
    } finally {
      setBusy(false);
    }
  }

  function selectDay(value: string) {
    if (!value) return;
    setDay(value);
    setRevision(0);
    setAssets(false);
    setLiabilities(false);
    setPortfolioEvidence("");
    setError(null);
  }

  function createSubject(event: FormEvent) {
    event.preventDefault();
    const account = data?.certified_accounts.find(
      (row) => JSON.stringify([row.provider, row.external_id]) === accountKey,
    );
    void save(
      "/patrimonial/subjects",
      {
        kind,
        label: name,
        starts_on: day,
        account: account ? { provider: account.provider, external_id: account.external_id } : null,
      },
      () => {
        setName("");
        setAccountKey("");
        setActiveTab("observe");
      },
      "Componente cadastrado.",
    );
  }

  function beginRevision(observation: Observation) {
    selectDay(observation.reference_date);
    setSubjectId(observation.subject_id);
    setRevision(observation.revision);
    setAmount(observation.amount?.replace(".", ",") ?? "");
    setCurrency(observation.currency ?? "BRL");
    setReconciliation(observation.reconciliation ?? "UNKNOWN");
    setEvidence("");
    setActiveTab("observe");
  }

  function saveObservation(invalidate: boolean) {
    void save(
      "/patrimonial/observations",
      {
        subject_id: subjectId,
        reference_date: day,
        expected_revision: revision,
        amount: invalidate ? null : amount.trim().replace(",", "."),
        currency: invalidate ? null : currency,
        reconciliation: invalidate
          ? null
          : subject?.kind === "LIABILITY"
            ? "LIABILITY"
            : reconciliation,
        evidence_reference: evidence || null,
      },
      () => {
        setAmount("");
        setEvidence("");
        setRevision(0);
        setConfirmInvalidateOpen(false);
        setActiveTab("history");
      },
      invalidate
        ? "Observação invalidada. A trilha anterior foi preservada."
        : "Observação registrada.",
    );
  }

  function saveCoverage(event: FormEvent) {
    event.preventDefault();
    void save(
      "/patrimonial/coverage",
      {
        reference_date: day,
        expected_revision: declaration?.revision ?? 0,
        assets_complete: assets,
        liabilities_complete: liabilities,
        portfolio_evidence_reference: assets ? portfolioEvidence : null,
      },
      () => {
        setAssets(false);
        setLiabilities(false);
        setPortfolioEvidence("");
      },
      "Revisão de cobertura registrada.",
    );
  }

  return (
    <PageLayout title="Posição patrimonial" hideTitle>
      <div className="space-y-5">
        <h1 className="sr-only">Posição patrimonial</h1>

        {/* Compact executive toolbar */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Registro auditável de disponibilidades, ativos fora da carteira e obrigações
            </span>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a posição patrimonial"
              title="Composição patrimonial auditável"
            >
              <p>
                Cada componente (caixa, custódia externa ou passivo) recebe observações datadas e
                versionadas. A consolidação do patrimônio líquido só fecha quando ativos e
                obrigações da data-base possuem cobertura confirmada.
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
              <span>Data-base</span>
              <Input
                aria-label="Data-base e início de cobertura para novos componentes"
                type="date"
                value={day}
                max={localDate()}
                disabled={busy}
                onChange={(event) => selectDay(event.target.value)}
                className="h-9 w-40"
              />
            </label>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => {
                setError(null);
                setRevision(0);
                setRefresh((value) => value + 1);
              }}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Atualizar
            </Button>
          </div>
        </header>

        {error && (
          <StatePanel kind="error" compact title="Operação não concluída" description={error} />
        )}
        {notice && (
          <div
            role="status"
            className="flex items-center gap-2 rounded-xl border border-brand/30 bg-brand-subtle/60 px-4 py-2.5 text-xs font-medium text-foreground"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
            <span>{notice}</span>
          </div>
        )}

        {register?.available === false && (
          <StatePanel
            kind="unavailable"
            title="Registro patrimonial aguardando ativação"
            description="O registro patrimonial fica disponível após a aplicação autorizada da migration correspondente."
          />
        )}

        {!register && !error && (
          <div role="status" className="space-y-4 animate-pulse motion-reduce:animate-none">
            <span className="sr-only">Carregando registro patrimonial…</span>
            <div className="h-40 rounded-xl border border-border bg-card" />
            <div className="h-56 rounded-xl border border-border bg-card" />
          </div>
        )}

        {data && (
          <>
            <PatrimonialComposition variant="compact" data={data.composition} />

            {/* Progressive workspace tabs */}
            <SegmentedTabs
              activeId={activeTab}
              onChange={(id) => setActiveTab(id as PositionTab)}
              ariaLabel="Áreas do registro patrimonial"
              items={[
                {
                  id: "history",
                  label: "Histórico",
                  count: data.observations.length,
                  icon: ClipboardList,
                },
                {
                  id: "observe",
                  label: revision ? "Corrigir observação" : "Registrar observação",
                  icon: Plus,
                },
                {
                  id: "component",
                  label: "Componentes",
                  count: data.subjects.length,
                },
                {
                  id: "coverage",
                  label: "Cobertura",
                  icon: ShieldCheck,
                },
              ]}
            />

            {activeTab === "history" && (
              <SurfaceCard as="section" aria-label="Histórico de observações" className="space-y-4 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-foreground">
                    Observações na competência
                  </h2>
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => {
                      setRevision(0);
                      setActiveTab("observe");
                    }}
                  >
                    <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                    Nova observação
                  </Button>
                </div>

                {!data.observations.length ? (
                  <StatePanel
                    kind="empty"
                    compact
                    title="Sem observações manuais nesta competência"
                    description="Cadastre seus componentes patrimoniais e registre os saldos observados na data-base."
                  />
                ) : (
                  <ul className="divide-y divide-border-subtle">
                    {data.observations.map((row) => (
                      <li
                        key={[row.subject_id, row.reference_date, row.revision].join(":")}
                        className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-medium text-foreground">
                              {row.label}
                            </span>
                            <StatusBadge tone={row.amount == null ? "warning" : "neutral"}>
                              {row.amount == null
                                ? "Invalidada"
                                : `${row.currency} ${row.amount}`}
                            </StatusBadge>
                            <StatusBadge tone={row.current ? "positive" : "neutral"}>
                              {row.current ? `Vigente · rev. ${row.revision}` : `Anterior · rev. ${row.revision}`}
                            </StatusBadge>
                          </div>
                          <p className="text-xs text-muted-foreground">
                            {formatBRDate(row.reference_date)} · {KINDS[row.kind]}
                            {row.reconciliation ? ` · ${LINKS[row.reconciliation]}` : ""}
                            {row.evidence_reference ? ` · Ref. ${row.evidence_reference}` : ""}
                          </p>
                          {row.fx_status && <ObservationFX value={row} />}
                        </div>
                        {row.current && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            disabled={busy}
                            onClick={() => beginRevision(row)}
                          >
                            Corrigir
                          </Button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}

                {data.declarations.length > 0 && (
                  <CollapsibleSection title={`Revisões de cobertura (${data.declarations.length})`}>
                    <ul className="space-y-2 text-xs text-muted-foreground">
                      {data.declarations.map((row) => (
                        <li key={`${row.reference_date}:${row.revision}`} className="break-words">
                          <strong className="text-foreground">
                            {formatBRDate(row.reference_date)}
                          </strong>{" "}
                          · revisão {row.revision} · ativos{" "}
                          {row.assets_declared ? "confirmados" : "pendentes"} · obrigações{" "}
                          {row.liabilities_declared ? "confirmadas" : "pendentes"}
                          {row.portfolio_evidence_reference
                            ? ` · Ref. ${row.portfolio_evidence_reference}`
                            : ""}
                          {row.fx_evidence?.map((value) => (
                            <ObservationFX
                              key={`${value.subject_id}:${value.revision}`}
                              value={value}
                            />
                          ))}
                        </li>
                      ))}
                    </ul>
                  </CollapsibleSection>
                )}
              </SurfaceCard>
            )}

            {activeTab === "observe" && (
              <SurfaceCard as="section" className="p-5">
                <form
                  className="max-w-2xl space-y-4"
                  onSubmit={(event) => {
                    event.preventDefault();
                    saveObservation(false);
                  }}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-foreground">
                      {revision ? "Corrigir observação vigente" : "Registrar observação"}
                    </h2>
                    {revision > 0 && <StatusBadge tone="info">Revisão {revision}</StatusBadge>}
                  </div>

                  <div>
                    <FieldLabel htmlFor="pos-obs-subject">Componente</FieldLabel>
                    <Select
                      id="pos-obs-subject"
                      value={subjectId}
                      onChange={(e) => {
                        setSubjectId(e.target.value);
                        setRevision(0);
                        setReconciliation("UNKNOWN");
                      }}
                      required
                    >
                      <option value="">Selecione um componente</option>
                      {data.subjects.map((row) => (
                        <option key={row.id} value={row.id}>
                          {row.label} · {KINDS[row.kind]}
                        </option>
                      ))}
                    </Select>
                  </div>

                  {existing && revision === 0 && (
                    <p className="text-xs text-warning-foreground">
                      Já existe observação vigente nesta data-base. Selecione Corrigir na aba
                      Histórico para abrir uma nova revisão.
                    </p>
                  )}

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <FieldLabel htmlFor="pos-obs-amount">Valor observado</FieldLabel>
                      <Input
                        id="pos-obs-amount"
                        inputMode="decimal"
                        required
                        placeholder="0,00"
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                      />
                    </div>
                    <div>
                      <FieldLabel htmlFor="pos-obs-currency">Moeda</FieldLabel>
                      <Select
                        id="pos-obs-currency"
                        value={currency}
                        onChange={(e) => setCurrency(e.target.value)}
                      >
                        {["BRL", "USD", "EUR", "GBP", "JPY"].map((code) => (
                          <option key={code}>{code}</option>
                        ))}
                      </Select>
                    </div>
                  </div>

                  {subject?.kind !== "LIABILITY" ? (
                    <div>
                      <FieldLabel htmlFor="pos-obs-reconciliation">
                        Conciliação com a carteira
                      </FieldLabel>
                      <Select
                        id="pos-obs-reconciliation"
                        value={reconciliation}
                        onChange={(e) => setReconciliation(e.target.value as Reconciliation)}
                      >
                        {(["UNKNOWN", "OUTSIDE", "INCLUDED"] as const).map((key) => (
                          <option key={key} value={key}>
                            {LINKS[key]}
                          </option>
                        ))}
                      </Select>
                    </div>
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      Informe o saldo efetivamente em aberto na data. Para quitação integral
                      comprovada, informe zero.
                    </p>
                  )}

                  <div>
                    <FieldLabel htmlFor="pos-obs-evidence">
                      Referência privada opcional
                    </FieldLabel>
                    <Input
                      id="pos-obs-evidence"
                      maxLength={80}
                      pattern={OPAQUE_REFERENCE}
                      placeholder="Ex.: extrato-2026-10"
                      value={evidence}
                      onChange={(e) => setEvidence(e.target.value)}
                    />
                  </div>

                  <div className="flex flex-wrap gap-2 pt-2">
                    <Button
                      type="submit"
                      size="sm"
                      disabled={busy || !subject || (Boolean(existing) && revision === 0)}
                    >
                      Salvar observação
                    </Button>
                    {revision > 0 && existing?.amount != null && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={busy}
                        onClick={() => setConfirmInvalidateOpen(true)}
                      >
                        Invalidar observação
                      </Button>
                    )}
                  </div>
                </form>
              </SurfaceCard>
            )}

            {activeTab === "component" && (
              <div className="grid gap-5 lg:grid-cols-2">
                <SurfaceCard as="section" className="p-5">
                  <form className="space-y-4" onSubmit={createSubject}>
                    <h2 className="text-sm font-semibold text-foreground">Cadastrar componente</h2>
                    <div>
                      <FieldLabel htmlFor="pos-sub-kind">Tipo de componente</FieldLabel>
                      <Select
                        id="pos-sub-kind"
                        value={kind}
                        onChange={(e) => {
                          setKind(e.target.value as Kind);
                          setAccountKey("");
                        }}
                      >
                        {Object.entries(KINDS).map(([key, value]) => (
                          <option key={key} value={key}>
                            {value}
                          </option>
                        ))}
                      </Select>
                    </div>
                    <div>
                      <FieldLabel htmlFor="pos-sub-account">Vínculo com conta</FieldLabel>
                      <Select
                        id="pos-sub-account"
                        value={accountKey}
                        onChange={(e) => setAccountKey(e.target.value)}
                      >
                        <option value="">Componente declarado pelo titular</option>
                        {data.certified_accounts
                          .filter((row) => ACCOUNT_KINDS[row.type] === kind)
                          .map((row) => {
                            const key = JSON.stringify([row.provider, row.external_id]);
                            return (
                              <option key={key} value={key}>
                                {row.name} · {row.provider} · {row.external_id.slice(-6)}
                              </option>
                            );
                          })}
                      </Select>
                    </div>
                    <div>
                      <FieldLabel htmlFor="pos-sub-name">Nome do componente</FieldLabel>
                      <Input
                        id="pos-sub-name"
                        required
                        maxLength={100}
                        placeholder="Ex.: Conta corrente principal"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                      />
                    </div>
                    <Button type="submit" size="sm" disabled={busy}>
                      Cadastrar componente
                    </Button>
                  </form>
                </SurfaceCard>

                <SurfaceCard as="section" className="p-5">
                  <h2 className="mb-3 text-sm font-semibold text-foreground">
                    Componentes cadastrados ({data.subjects.length})
                  </h2>
                  {data.subjects.length === 0 ? (
                    <StatePanel
                      kind="empty"
                      compact
                      title="Nenhum componente cadastrado"
                      description="Adicione disponibilidades, custódias externas ou obrigações ao lado."
                    />
                  ) : (
                    <ul className="divide-y divide-border-subtle text-xs">
                      {data.subjects.map((row) => (
                        <li
                          key={row.id}
                          className="flex items-center justify-between gap-2 py-2.5"
                        >
                          <div>
                            <p className="font-medium text-foreground">{row.label}</p>
                            <p className="text-muted-foreground">
                              Desde {formatBRDate(row.starts_on)}
                            </p>
                          </div>
                          <StatusBadge tone="neutral">{KINDS[row.kind]}</StatusBadge>
                        </li>
                      ))}
                    </ul>
                  )}
                </SurfaceCard>
              </div>
            )}

            {activeTab === "coverage" && (
              <SurfaceCard as="section" className="p-5">
                <form className="max-w-2xl space-y-4" onSubmit={saveCoverage}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-foreground">
                      Confirmar cobertura da data-base
                    </h2>
                    {declaration && (
                      <StatusBadge tone="info">Revisão vigente {declaration.revision}</StatusBadge>
                    )}
                  </div>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    Confirme somente se os registros abrangem todos os componentes aplicáveis na
                    data-base selecionada. Para obrigações quitadas, registre o zero observado.
                  </p>
                  <label className="flex items-start gap-2.5 text-xs text-foreground">
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 rounded border-border accent-brand"
                      checked={assets}
                      onChange={(e) => setAssets(e.target.checked)}
                    />
                    <span>Ativos completos e conciliados, com a carteira na mesma data-base</span>
                  </label>
                  {assets && (
                    <div>
                      <FieldLabel htmlFor="pos-cov-ref">
                        Referência privada da data efetiva da carteira
                      </FieldLabel>
                      <Input
                        id="pos-cov-ref"
                        required
                        maxLength={80}
                        pattern={OPAQUE_REFERENCE}
                        value={portfolioEvidence}
                        onChange={(e) => setPortfolioEvidence(e.target.value)}
                      />
                    </div>
                  )}
                  <label className="flex items-start gap-2.5 text-xs text-foreground">
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 rounded border-border accent-brand"
                      checked={liabilities}
                      onChange={(e) => setLiabilities(e.target.checked)}
                    />
                    <span>Obrigações em aberto com cobertura completa</span>
                  </label>
                  <Button
                    type="submit"
                    size="sm"
                    disabled={busy || (!assets && !liabilities && !declaration)}
                  >
                    Salvar revisão de cobertura
                  </Button>
                </form>
              </SurfaceCard>
            )}
          </>
        )}
      </div>

      <ModalDialog
        open={confirmInvalidateOpen}
        onOpenChange={setConfirmInvalidateOpen}
        title="Invalidar observação vigente"
        description="A observação desta data-base será invalidada para leitura ativa, preservando as revisões anteriores na trilha de auditoria."
      >
        <div className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Componente: <strong className="text-foreground">{subject?.label ?? "—"}</strong> ·
            Data-base: <strong className="text-foreground">{formatBRDate(day)}</strong>.
          </p>
          <div className="flex justify-end gap-2 border-t border-border-subtle pt-3">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => setConfirmInvalidateOpen(false)}
            >
              Cancelar
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              disabled={busy}
              onClick={() => saveObservation(true)}
            >
              Confirmar invalidação
            </Button>
          </div>
        </div>
      </ModalDialog>
    </PageLayout>
  );
}
