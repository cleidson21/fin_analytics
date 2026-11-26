"use client";

import { useEffect, useState, type FormEvent } from "react";
import { PageLayout } from "@/components/layout/PageLayout";
import { displayWealthAmount, PatrimonialComposition, patrimonialFXReasons, type PatrimonialCompositionData } from "@/components/wealth/PatrimonialComposition";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBRDate } from "@/lib/planningLocale";

type Kind = "CASH" | "INVESTMENT" | "LIABILITY";
type Reconciliation = "UNKNOWN" | "OUTSIDE" | "INCLUDED" | "LIABILITY";
type Subject = { id: string; label: string; kind: Kind; starts_on: string; account_provider: string | null };
type Account = { provider: string; external_id: string; name: string; type: string };
type FXEvidence = {
  amount_brl: string | null; fx_date: string | null; fx_rate: string | null;
  fx_status: "EXACT" | "PREVIOUS" | "UNAVAILABLE" | "NATIVE_BRL" | "VOID";
  fx_reason: string | null; fx_version: number | null;
};
type Observation = {
  subject_id: string; label: string; kind: Kind; reference_date: string; revision: number; current: boolean;
  amount: string | null; currency: string | null; reconciliation: Reconciliation | null;
  source: "MANUAL"; evidence_reference: string | null; recorded_at: string;
} & FXEvidence;
type Declaration = {
  reference_date: string; revision: number; assets_declared: boolean; liabilities_declared: boolean;
  portfolio_evidence_reference: string | null; recorded_at: string;
  fx_evidence: Array<FXEvidence & { subject_id: string; revision: number }>;
};
type Register = { available: false } | {
  available: true; subjects: Subject[]; certified_accounts: Account[]; observations: Observation[];
  declarations: Declaration[]; composition: PatrimonialCompositionData;
};

const kinds: Record<Kind, string> = {
  CASH: "Disponibilidade bancária", INVESTMENT: "Ativo ou custódia", LIABILITY: "Obrigação em aberto",
};
const accountKinds: Record<string, Kind> = { BANK: "CASH", INVESTMENT: "INVESTMENT", CREDIT: "LIABILITY", LOAN: "LIABILITY" };
const links: Record<Reconciliation, string> = {
  UNKNOWN: "Conciliação pendente", OUTSIDE: "Fora da carteira MyProfit",
  INCLUDED: "Já incluído na carteira MyProfit", LIABILITY: "Obrigação reconhecida em aberto",
};
const panel = "space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5";
const field = "min-h-10 w-full min-w-0 rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground";
const label = "grid min-w-0 gap-1 text-sm font-medium";
const action = "w-fit rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50";
const alternate = "rounded-md border border-border px-3 py-2 text-sm hover:bg-muted disabled:opacity-50";
const opaqueReference = "[A-Za-z0-9_-]{1,80}";

function localDate() {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Bahia" }).format(new Date());
}

function messageFor(error: unknown) {
  if (!(error instanceof APIRequestError)) return "Não foi possível comunicar com o registro patrimonial.";
  if (error.code === "PATRIMONIAL_REVISION_CONFLICT") return "O registro foi revisado em outra sessão. Atualize e selecione a revisão vigente antes de tentar novamente.";
  if (error.code === "PATRIMONIAL_COVERAGE_INCOMPLETE") return "Confira a data-base, a conversão elegível e a conciliação dos componentes antes de confirmar a cobertura.";
  if (error.code === "MYPROFIT_MONTH_NOT_AVAILABLE") return "A competência não tem carteira MyProfit admissível. Registre a observação com conciliação pendente.";
  if (error.code === "BEFORE_COMPONENT_START") return "A data é anterior ao início de cobertura do componente.";
  if (error.status === 409) return "O componente já existe ou houve um conflito. Atualize o registro antes de tentar novamente.";
  if (error.status === 403) return "A sessão atual não tem autorização para esta operação.";
  if (error.status === 422) return "Confira o valor, a moeda, a data-base e a referência informada.";
  return "O registro patrimonial está temporariamente indisponível.";
}

function ObservationFX({ value }: { value: FXEvidence }) {
  if (value.fx_status === "VOID" || value.fx_status === "NATIVE_BRL") return null;
  if (!value.fx_date) return <p className="text-xs text-muted-foreground">
    Equivalente em BRL indisponível. {patrimonialFXReasons[value.fx_reason ?? ""]}
  </p>;
  return <p className="text-xs text-muted-foreground">
    {displayWealthAmount(value.amount_brl)} · BCB/SGS 1, venda · taxa {value.fx_rate?.replace(".", ",")} de {formatBRDate(value.fx_date)}
    {value.fx_status === "PREVIOUS" && " · observação anterior"}
    {value.fx_version != null && " · versão " + value.fx_version}
  </p>;
}

export default function PatrimonialRegisterPage() {
  const { user } = useAuth();
  return <RegisterSession key={user?.id ?? "local"} />;
}

function RegisterSession() {
  const [day, setDay] = useState(localDate);
  const month = day.slice(0, 7);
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
  const [assets, setAssets] = useState(false);
  const [liabilities, setLiabilities] = useState(false);
  const [portfolioEvidence, setPortfolioEvidence] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    const params = new URLSearchParams({ month, reference_date: day });
    void requestFromAPI<Register>("/patrimonial/register?" + params, { signal: abort.signal })
      .then(data => { if (!abort.signal.aborted) setLoaded({ day, data }); })
      .catch(caught => { if (!abort.signal.aborted) setError(messageFor(caught)); });
    return () => abort.abort();
  }, [day, month, refresh]);

  const register = loaded?.day === day ? loaded.data : null;
  const data = register?.available ? register : null;
  const subject = data?.subjects.find(row => row.id === subjectId);
  const existing = data?.observations.find(row => row.current && row.reference_date === day && row.subject_id === subjectId);
  const declaration = data?.declarations.find(row => row.reference_date === day);

  async function save(path: string, body: object, onSuccess: () => void, success: string) {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice("");
    try {
      await requestFromAPI(path, { method: "POST", signal: new AbortController().signal, body: JSON.stringify(body) });
      onSuccess();
      setNotice(success);
      setRefresh(value => value + 1);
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
    const account = data?.certified_accounts.find(row => JSON.stringify([row.provider, row.external_id]) === accountKey);
    void save("/patrimonial/subjects", {
      kind, label: name, starts_on: day,
      account: account ? { provider: account.provider, external_id: account.external_id } : null,
    }, () => { setName(""); setAccountKey(""); }, "Componente cadastrado.");
  }

  function beginRevision(observation: Observation) {
    selectDay(observation.reference_date);
    setSubjectId(observation.subject_id);
    setRevision(observation.revision);
    setAmount(observation.amount?.replace(".", ",") ?? "");
    setCurrency(observation.currency ?? "BRL");
    setReconciliation(observation.reconciliation ?? "UNKNOWN");
    setEvidence("");
  }

  function saveObservation(invalidate: boolean) {
    void save("/patrimonial/observations", {
      subject_id: subjectId, reference_date: day, expected_revision: revision,
      amount: invalidate ? null : amount.trim().replace(",", "."),
      currency: invalidate ? null : currency,
      reconciliation: invalidate ? null : subject?.kind === "LIABILITY" ? "LIABILITY" : reconciliation,
      evidence_reference: evidence || null,
    }, () => { setAmount(""); setEvidence(""); setRevision(0); }, invalidate ? "Observação invalidada. A trilha anterior foi preservada." : "Observação registrada.");
  }

  function saveCoverage(event: FormEvent) {
    event.preventDefault();
    void save("/patrimonial/coverage", {
      reference_date: day, expected_revision: declaration?.revision ?? 0,
      assets_complete: assets, liabilities_complete: liabilities,
      portfolio_evidence_reference: assets ? portfolioEvidence : null,
    }, () => { setAssets(false); setLiabilities(false); setPortfolioEvidence(""); }, "Revisão de cobertura registrada.");
  }

  return (
    <PageLayout title="Posição patrimonial">
      <div className="space-y-5">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <label className={label}>Data-base e início de cobertura para novos componentes
            <input className={field} type="date" value={day} max={localDate()} disabled={busy} onChange={event => selectDay(event.target.value)} />
          </label>
          <button className={alternate} type="button" disabled={busy} onClick={() => { setError(null); setRevision(0); setRefresh(value => value + 1); }}>Atualizar registros</button>
        </header>
        {error && <p role="alert" className="rounded-md border border-destructive/40 bg-card p-3 text-sm">{error}</p>}
        {notice && <p role="status" className="rounded-md border border-border bg-card p-3 text-sm">{notice}</p>}
        {register?.available === false && <p role="status" className={panel}>Registro patrimonial indisponível até a aplicação autorizada da migration.</p>}
        {!register && !error && <p role="status" className={panel}>Carregando registro patrimonial…</p>}
        {data && <>
          <PatrimonialComposition data={data.composition} />
          <div className="grid items-start gap-4 lg:grid-cols-2">
            <form className={panel} onSubmit={createSubject}>
              <h2 className="font-semibold">Cadastrar componente</h2>
              <label className={label}>Tipo de componente
                <select className={field} value={kind} onChange={e => { setKind(e.target.value as Kind); setAccountKey(""); }}>
                  {Object.entries(kinds).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
                </select>
              </label>
              <label className={label}>Conta certificada
                <select className={field} value={accountKey} onChange={e => setAccountKey(e.target.value)}>
                  <option value="">Componente declarado pelo titular</option>
                  {data.certified_accounts.filter(row => accountKinds[row.type] === kind).map(row => {
                    const key = JSON.stringify([row.provider, row.external_id]);
                    return <option key={key} value={key}>{row.name} · {row.provider} · {row.external_id.slice(-6)}</option>;
                  })}
                </select>
              </label>
              <label className={label}>Nome do componente
                <input className={field} required maxLength={100} value={name} onChange={e => setName(e.target.value)} />
              </label>
              <button className={action} disabled={busy}>Cadastrar componente</button>
            </form>
            <form className={panel} onSubmit={event => { event.preventDefault(); saveObservation(false); }}>
              <h2 className="font-semibold">{revision ? "Corrigir observação" : "Registrar observação"}</h2>
              <label className={label}>Componente da observação
                <select className={field} value={subjectId} onChange={e => { setSubjectId(e.target.value); setRevision(0); setReconciliation("UNKNOWN"); }} required>
                  <option value="">Selecione um componente</option>
                  {data.subjects.map(row => <option key={row.id} value={row.id}>{row.label} · {kinds[row.kind]}</option>)}
                </select>
              </label>
              {existing && revision === 0 && <p className="text-sm text-muted-foreground">Selecione Corrigir no histórico para revisar a observação da data.</p>}
              <div className="grid grid-cols-2 gap-3">
                <label className={label}>Valor observado
                  <input className={field} inputMode="decimal" required placeholder="0,00" value={amount} onChange={e => setAmount(e.target.value)} />
                </label>
                <label className={label}>Moeda
                  <select className={field} value={currency} onChange={e => setCurrency(e.target.value)}>
                    {["BRL", "USD", "EUR", "GBP", "JPY"].map(code => <option key={code}>{code}</option>)}
                  </select>
                </label>
              </div>
              {subject?.kind !== "LIABILITY" && <label className={label}>Conciliação com a carteira
                <select className={field} value={reconciliation} onChange={e => setReconciliation(e.target.value as Reconciliation)}>
                  {(["UNKNOWN", "OUTSIDE", "INCLUDED"] as const).map(key => <option key={key} value={key}>{links[key]}</option>)}
                </select>
              </label>}
              {subject?.kind === "LIABILITY" && <p className="text-sm text-muted-foreground">Informe o saldo efetivamente em aberto na data. Para quitação integral comprovada, informe zero.</p>}
              <label className={label}>Referência privada opcional
                <input className={field} maxLength={80} pattern={opaqueReference} value={evidence} onChange={e => setEvidence(e.target.value)} />
              </label>
              <div className="flex flex-wrap gap-2">
                <button className={action} disabled={busy || !subject || (!!existing && revision === 0)}>Salvar observação</button>
                {revision > 0 && existing?.amount != null && <button className={alternate} type="button" disabled={busy}
                  onClick={() => { if (window.confirm("Invalidar esta observação e preservar as revisões anteriores?")) saveObservation(true); }}>Invalidar observação</button>}
              </div>
            </form>
          </div>
          <form className={panel} onSubmit={saveCoverage}>
            <h2 className="font-semibold">Confirmar cobertura da data-base</h2>
            <p className="text-sm text-muted-foreground">Confirme somente se os registros abrangem todos os componentes aplicáveis. Para ativos, confirme a data efetiva da carteira MyProfit em evidência privada. Para obrigações quitadas, registre o zero observado.</p>
            <label className="flex gap-2 text-sm"><input type="checkbox" checked={assets} onChange={e => setAssets(e.target.checked)} /> Ativos completos e conciliados, com a carteira na mesma data-base</label>
            {assets && <label className={label}>Referência privada da data efetiva da carteira
              <input className={field} required maxLength={80} pattern={opaqueReference} value={portfolioEvidence} onChange={e => setPortfolioEvidence(e.target.value)} />
            </label>}
            <label className="flex gap-2 text-sm"><input type="checkbox" checked={liabilities} onChange={e => setLiabilities(e.target.checked)} /> Obrigações em aberto com cobertura completa</label>
            <button className={action} disabled={busy || (!assets && !liabilities && !declaration)}>Salvar revisão de cobertura</button>
            {declaration && <p className="text-sm text-muted-foreground">Revisão vigente {declaration.revision}. Envie sem marcar opções para retirar as confirmações.</p>}
          </form>
          <section className={panel}>
            <h2 className="font-semibold">Histórico de observações</h2>
            {!data.observations.length && <p className="text-sm text-muted-foreground">Sem observações manuais na competência.</p>}
            <ul className="divide-y divide-border">
              {data.observations.map(row => (
                <li className="grid min-w-0 gap-1 py-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center" key={[row.subject_id, row.reference_date, row.revision].join(":")}>
                  <div className="min-w-0 break-words">
                    <p className="text-sm font-medium">{row.label} · {row.amount == null ? "Invalidada" : row.currency + " " + row.amount}</p>
                    <p className="text-xs text-muted-foreground">{formatBRDate(row.reference_date)} · Manual · revisão {row.revision} · {row.current ? "Vigente" : "Anterior"}</p>
                    {row.fx_status && <ObservationFX value={row} />}
                    {(row.reconciliation || row.evidence_reference) && (
                      <p className="text-xs text-muted-foreground">
                        {row.reconciliation && links[row.reconciliation]}{row.evidence_reference && ` · Evidência ${row.evidence_reference}`}
                      </p>
                    )}
                  </div>
                  {row.current && <button className={alternate} type="button" disabled={busy} onClick={() => beginRevision(row)}>Corrigir</button>}
                </li>
              ))}
            </ul>
            {data.declarations.length > 0 && <details className="text-sm">
              <summary className="cursor-pointer font-medium">Revisões de cobertura</summary>
              <ul className="mt-2 space-y-1 text-muted-foreground">
                {data.declarations.map(row => <li className="break-words" key={row.reference_date + ":" + row.revision}>
                  {formatBRDate(row.reference_date)} · revisão {row.revision} · ativos {row.assets_declared ? "declarados" : "pendentes"} · obrigações {row.liabilities_declared ? "declaradas" : "pendentes"}
                  {row.portfolio_evidence_reference && " · Evidência " + row.portfolio_evidence_reference}
                  {row.fx_evidence?.map(value => <ObservationFX key={value.subject_id + ":" + value.revision} value={value} />)}
                </li>)}
              </ul>
            </details>}
          </section>
        </>}
      </div>
    </PageLayout>
  );
}
