"use client";

import { type FormEvent, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { GoalBudgetContext } from "@/lib/planning";
import { canCopyHealthBudget, HealthBudgetError, openHealthBudgetSession, probeHealthBudget,
  readHealthBudget, type HealthBudgetSession } from "@/lib/healthBudget";
import { formatBRLDecimalString, formatLocalISODate, parseBRDateInput } from "@/lib/planningLocale";

const control = "min-h-11 rounded-xl border border-border px-3 text-sm focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";
const reasons: Record<string, string> = {
  PERIOD_OPEN: "Competência aberta ou leitura parcial. A cópia exige período fechado.",
  REFERENCE_ABSENT: "Nenhuma referência contextual foi fornecida para esta competência.",
  SOURCE_UNAVAILABLE: "Referência indisponível para esta competência.",
  INVALID_PROVENANCE: "A proveniência da referência não foi validada.",
  PERIOD_MISMATCH: "A referência recebida pertence a outra competência.",
  STALE_EVIDENCE: "A referência está obsoleta.",
  INVALID_AMOUNT: "A referência de economia mensal não pôde ser utilizada porque o valor retornado pela fonte não passou na validação.",
  REFERENCE_INELIGIBLE: "A referência não está elegível para cópia.",
};

interface Props {
  dateInput: string;
  ownerId: string;
  budgetValue: string;
  onCopy: (reference: GoalBudgetContext) => void;
}

export function GoalBudgetReference(props: Props) {
  const parsed = props.dateInput.trim() === ""
    ? { ok: true as const, value: formatLocalISODate(new Date()) } : parseBRDateInput(props.dateInput);
  return <HealthReferenceSession key={`${props.ownerId}:${parsed.ok ? parsed.value : "invalid"}`}
    {...props} asOfDate={parsed.ok ? parsed.value : null} />;
}

function HealthReferenceSession({ asOfDate, ownerId, budgetValue, onCopy }: Props & { asOfDate: string | null }) {
  const [state, setState] = useState("disconnected");
  const [reference, setReference] = useState<GoalBudgetContext | null>(null);
  const [pendingBudget, setPendingBudget] = useState<string | null>(null);
  const [copying, setCopying] = useState(false);
  const session = useRef<HealthBudgetSession | null>(null);
  const queryStarted = useRef(false);
  const sequence = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const mounted = useRef(false);
  const form = useRef<HTMLFormElement>(null);
  const latest = useRef({ budgetValue, onCopy });

  useLayoutEffect(() => { latest.current = { budgetValue, onCopy }; }, [budgetValue, onCopy]);
  useLayoutEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      sequence.current += 1;
      controller.current?.abort();
      session.current = null;
    };
  }, []);

  const disconnect = useCallback((next = "disconnected") => {
    sequence.current += 1;
    controller.current?.abort();
    session.current = null;
    queryStarted.current = false;
    form.current?.reset();
    setReference(null);
    setPendingBudget(null);
    setCopying(false);
    setState(next);
  }, []);

  const fail = useCallback((error: unknown) => {
    disconnect(error instanceof HealthBudgetError ? error.kind : "error");
  }, [disconnect]);

  useEffect(() => {
    const hide = () => { if (document.visibilityState === "hidden") disconnect(); };
    const leave = () => disconnect();
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("pagehide", leave);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("pagehide", leave);
    };
  }, [disconnect]);

  useEffect(() => {
    if (!["connected", "loading", "ready"].includes(state) || !asOfDate || !session.current) return;
    const current = session.current;
    const signal = new AbortController();
    const expired = setTimeout(() => disconnect("expired"), Math.max(0, current.expiresAt - Date.now()));
    let checking = false;
    const interval = setInterval(() => {
      if (checking) return;
      checking = true;
      void probeHealthBudget(asOfDate, signal.signal, current).catch(error => {
        if (!signal.signal.aborted && mounted.current && session.current === current) fail(error);
      }).finally(() => { checking = false; });
    }, 5000);
    return () => { clearTimeout(expired); clearInterval(interval); signal.abort(); };
  }, [state, asOfDate, disconnect, fail]);

  async function connect() {
    if (!asOfDate) return;
    disconnect();
    const request = ++sequence.current;
    const abort = new AbortController();
    controller.current = abort;
    setState("checking");
    try {
      await probeHealthBudget(asOfDate, abort.signal);
      if (mounted.current && request === sequence.current) setState("authenticate");
    } catch (error) { if (mounted.current && request === sequence.current) fail(error); }
  }

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!asOfDate) return;
    const data = new FormData(event.currentTarget);
    let identifier = String(data.get("healthIdentifier") ?? "").trim();
    let password = String(data.get("healthPassword") ?? "");
    data.delete("healthIdentifier");
    data.delete("healthPassword");
    event.currentTarget.reset();
    if (!identifier || !password) return;
    const request = ++sequence.current;
    const abort = new AbortController();
    controller.current?.abort();
    controller.current = abort;
    setState("authenticating");
    try {
      const authenticating = openHealthBudgetSession(identifier, password, ownerId, abort.signal);
      identifier = "";
      password = "";
      const current = await authenticating;
      if (!mounted.current || request !== sequence.current) return;
      session.current = current;
      setState("connected");
    } catch (error) { if (mounted.current && request === sequence.current) fail(error); }
  }

  async function query() {
    const current = session.current;
    if (!current || !asOfDate || state !== "connected" || queryStarted.current) return;
    queryStarted.current = true;
    const request = ++sequence.current;
    const abort = new AbortController();
    controller.current?.abort();
    controller.current = abort;
    setState("loading");
    try {
      const result = await readHealthBudget(current, asOfDate, abort.signal);
      if (!mounted.current || request !== sequence.current) return;
      if (Date.now() >= current.expiresAt) throw new HealthBudgetError("expired");
      setReference(result);
      setState("ready");
    } catch (error) { if (mounted.current && request === sequence.current) fail(error); }
  }

  async function copy(confirm = false) {
    const current = session.current;
    if (!current || !asOfDate || !reference || !canCopyHealthBudget(reference, asOfDate)) return;
    if (!confirm && latest.current.budgetValue.trim() !== "") {
      setPendingBudget(latest.current.budgetValue);
      return;
    }
    const budget = latest.current.budgetValue;
    if (confirm && pendingBudget !== budget) { setPendingBudget(budget); return; }
    const request = sequence.current;
    setCopying(true);
    try {
      await probeHealthBudget(asOfDate, controller.current!.signal, current);
      if (!mounted.current || request !== sequence.current || session.current !== current) return;
      if (Date.now() >= current.expiresAt) throw new HealthBudgetError("expired");
      if (latest.current.budgetValue !== budget) { setPendingBudget(latest.current.budgetValue); return; }
      latest.current.onCopy(reference);
      setPendingBudget(null);
    } catch (error) { if (mounted.current && request === sequence.current) fail(error); }
    finally { if (mounted.current && request === sequence.current) setCopying(false); }
  }

  const copyAllowed = state === "ready" && reference && asOfDate && canCopyHealthBudget(reference, asOfDate);
  const busy = ["checking", "authenticating", "loading"].includes(state);
  return <section aria-label="Referência de poupança mensal" className="rounded-xl border border-border bg-card p-4 space-y-3 min-w-0">
    <h3 className="font-semibold">Referência de poupança mensal</h3>
    <p className="text-sm">Este valor representa uma referência histórica de poupança. Ele não garante que o mesmo montante estará disponível nos próximos meses.</p>
    {!asOfDate && <p>Informe uma data-base válida para consultar a referência.</p>}
    {state === "disconnected" && <p>Health local não conectado. A conexão depende de uma sessão temporária autorizada já iniciada neste computador.</p>}
    {state === "disabled" && <p role="status">Conexão Health local indisponível ou desligada. Você pode continuar preenchendo o orçamento manualmente.</p>}
    {state === "denied" && <p role="alert">Acesso à referência não autorizado. Confira o identificador e a senha da sua conta local FinAnalytics e a autorização Health.</p>}
    {state === "expired" && <p role="status">Sessão Health expirada ou encerrada. A referência foi descartada.</p>}
    {["invalid", "error"].includes(state) && <p role="alert">Não foi possível validar a referência Health. Você pode continuar preenchendo o orçamento manualmente.</p>}
    {busy && <p role="status">{state === "checking" ? "Verificando conexão Health local…" : state === "authenticating" ? "Autenticando sessão Health…" : "Carregando referência mensal…"}</p>}
    {asOfDate && !busy && !["ready", "authenticate", "connected"].includes(state) && <button type="button" className={control} onClick={() => void connect()}>Conectar Health local</button>}
    {state === "authenticate" && <form ref={form} onSubmit={authenticate} autoComplete="off" className="space-y-3">
      <p>Use o mesmo identificador e a mesma senha da tela de login do FinAnalytics. Esta conexão Health é independente da sessão convencional.</p>
      <label className="block text-sm">Identificador do login FinAnalytics<input name="healthIdentifier" autoComplete="off" required className={`${control} mt-1 w-full bg-background`} /></label>
      <label className="block text-sm">Senha da conta local FinAnalytics<input name="healthPassword" type="password" autoComplete="off" required className={`${control} mt-1 w-full bg-background`} /></label>
      <button type="submit" className={control}>Autenticar Health</button>
    </form>}
    {state === "connected" && <>
      <p>Sessão Health autenticada. Consulte a referência para a data-base selecionada.</p>
      <button type="button" className={control} onClick={() => void query()}>Consultar referência Health</button>
    </>}
    {state === "ready" && reference && <>
      <p className="font-medium">{reference.value === null ? "Indisponível" : formatBRLDecimalString(reference.value)}</p>
      <p>Competência {reference.reference_period.split("-").reverse().join("/")} · Origem Financial Health · Poupança realizada (DERIVED).</p>
      <p>{copyAllowed ? "Referência disponível — mês encerrado no calendário, elegível para cópia." : reasons[reference.ineligibility_reason ?? ""] ?? "Referência indisponível para cópia."}</p>
      {!copyAllowed && <p>Você pode continuar preenchendo o orçamento manualmente.</p>}
      <p className="text-sm text-muted-foreground">{reference.freshness === "CLOSED_PERIOD" ? "O fechamento é temporal e considera o fim do mês no calendário. A conciliação dos registros não é atestada por esta referência." : reference.freshness ? "A condição temporal informada pela fonte não confirma competência fechada." : "Fechamento temporal não informado pela fonte."}</p>
      <details className="text-xs text-muted-foreground"><summary>Proveniência e disponibilidade</summary><p>{reference.source} / {reference.semantic_type} / {reference.scope}</p><p>{reference.availability} · {reference.ineligibility_reason ?? "Elegível"} · {reference.freshness ?? "Freshness não informada"}</p></details>
      {copyAllowed && <button type="button" disabled={copying} className={control} onClick={() => void copy()}>Usar como referência no orçamento</button>}
      {pendingBudget !== null && copyAllowed && <div role="group" aria-label="Confirmar substituição" className="space-y-2">
        <p>A cópia substituirá o orçamento preenchido pelo valor histórico exibido.</p>
        <button type="button" className={control} disabled={copying} onClick={() => void copy(true)}>Confirmar substituição do orçamento</button>
        <button type="button" className={control} onClick={() => setPendingBudget(null)}>Cancelar substituição</button>
      </div>}
    </>}
    {(["authenticate", "connected", "ready"].includes(state) || busy) && <button type="button" className={control} onClick={() => disconnect()}>Desconectar Health</button>}
  </section>;
}
