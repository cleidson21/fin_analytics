"use client";
import { useEffect, useRef, useState } from "react";
import { APIRequestError } from "@/lib/api";
import { getGeminiLab, generateGeminiLab, getLatestGeminiLab, type GeminiLabResult } from "@/lib/planning";
import { formatBRLDecimalString as formatBRL } from "@/lib/planningLocale";
const errors: Record<string, string> = {
  LAB_DISABLED: "O laboratório está desabilitado.", LAB_UNAVAILABLE: "O laboratório está indisponível.",
  LAB_ALREADY_USED: "A autorização de uso único já foi consumida. Não haverá nova geração.",
  AUTHORIZATION_DENIED: "Execução não autorizada.", CONSENT_REQUIRED: "É necessário consentimento explícito.",
  AUDIT_UNAVAILABLE: "A auditoria está indisponível. Nenhuma explicação foi publicada.",
  EXPLANATION_REJECTED: "Resposta rejeitada pela validação financeira. Nenhuma explicação foi publicada.",
  TIMEOUT: "O prazo da geração terminou. A tentativa foi consumida.", RATE_LIMITED: "A cota do provedor foi excedida.",
  QUOTA_EXHAUSTED: "A cota do provedor foi excedida.", MODEL_UNAVAILABLE: "O modelo está indisponível.",
  PROVIDER_OVERLOADED: "O modelo está temporariamente indisponível.", PROVIDER_UNAVAILABLE: "O provedor está indisponível.",
};
export function GeminiPlanningLab() {
  const [enabled, setEnabled] = useState(false);
  const [generationEnabled, setGenerationEnabled] = useState(false);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [used, setUsed] = useState(false);
  const [error, setError] = useState("");
  const [statusError, setStatusError] = useState("");
  const [result, setResult] = useState<GeminiLabResult | null>(null);
  const [retrieved, setRetrieved] = useState(false);
  const [reading, setReading] = useState(false);
  const sequence = useRef(0);
  const active = useRef(true);
  const pending = useRef(false);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => {
    if (!result?.expires_at) return;
    const expires = Date.parse(result.expires_at);
    const expire = () => {
      if (!Number.isFinite(expires) || Date.now() >= expires) {
        setResult(null);
        setRetrieved(false);
        setError("O prazo indicado para esta explicação terminou. Consulte novamente para verificar a disponibilidade. Nenhuma geração foi realizada.");
      }
    };
    const timer = window.setTimeout(expire, Math.max(0, Math.min(expires - Date.now(), 600000)));
    const onVisibility = () => { if (document.visibilityState === "visible") expire(); };
    document.addEventListener("visibilitychange", onVisibility);
    return () => { window.clearTimeout(timer); document.removeEventListener("visibilitychange", onVisibility); };
  }, [result]);
  useEffect(() => {
    active.current = true;
    const status = new AbortController();
    void getGeminiLab(status.signal).then(info => {
      if (!status.signal.aborted) {
        const supported = info.enabled && info.model_id === "models/gemini-3.5-flash-lite";
        if (supported) setEnabled(true);
        setGenerationEnabled(supported);
        if (info.used) setUsed(true);
      }
    }).catch(caught => {
      if (!status.signal.aborted) {
        setStatusError(caught instanceof APIRequestError && caught.code
          ? errors[caught.code] ?? "Não foi possível consultar a autorização do laboratório."
          : "Não foi possível consultar a autorização do laboratório.");
      }
    });
    void retrieve();
    return () => { active.current = false; status.abort(); controller.current?.abort(); };
  }, []);
  async function retrieve() {
    const version = ++sequence.current;
    controller.current?.abort();
    controller.current = new AbortController();
    setReading(true);
    try {
      const response = await getLatestGeminiLab(controller.current.signal);
      if (response.status !== "APPROVED" || response.validation !== "VALIDATED" || response.provider_id !== "gemini" || response.model_id !== "models/gemini-3.5-flash-lite") throw new Error();
      if (active.current && version === sequence.current) {
        setResult(response); setRetrieved(true); setEnabled(true); setUsed(true); setError("");
      }
    } catch (caught) {
      if (active.current && version === sequence.current) {
        if (caught instanceof APIRequestError && [404, 410].includes(caught.status)) setEnabled(true);
        setResult(null);
        setError(caught instanceof APIRequestError && caught.code === "LAB_DISABLED"
          ? errors.LAB_DISABLED
          : caught instanceof APIRequestError && caught.status === 410
            ? "A explicação expirou. Nenhuma geração foi realizada."
            : "A explicação está indisponível. Nenhuma geração foi realizada.");
      }
    } finally { if (active.current && version === sequence.current) setReading(false); }
  }
  if (!enabled) return statusError ? <p role="alert" className="rounded-xl border border-border bg-card p-4 text-sm">{statusError}</p> : null;
  async function generate() {
    if (!consent || pending.current || used) return;
    const version = ++sequence.current;
    controller.current?.abort();
    setReading(false); setRetrieved(false);
    pending.current = true; setUsed(true); setBusy(true); setError(""); setResult(null);
    const generation = new AbortController();
    controller.current = generation;
    try {
      const response = await generateGeminiLab(generation.signal);
      if (response.status !== "APPROVED" || response.validation !== "VALIDATED" || response.provider_id !== "gemini" || response.model_id !== "models/gemini-3.5-flash-lite") throw new Error();
      if (!generation.signal.aborted && active.current && version === sequence.current) setResult(response);
    } catch (caught) {
      if (active.current && version === sequence.current) setError(caught instanceof APIRequestError
        ? errors[caught.code ?? ""] ?? "A geração falhou. Nenhuma resposta foi publicada."
        : "A geração falhou. Consulte a última explicação para verificar a disponibilidade.");
    } finally { if (active.current && version === sequence.current) setBusy(false); }
  }
  function stopWaiting() {
    ++sequence.current;
    controller.current?.abort();
    setBusy(false);
    setError("Você parou de aguardar. A tentativa não será repetida.");
  }
  return <section className="rounded-xl border border-border bg-card p-5 space-y-4" aria-label="Laboratório Gemini">
    <h2 className="text-lg font-semibold">Laboratório Gemini — Cenário Fictício</h2>
    <p>Teste uma explicação produzida pelo Gemini usando exclusivamente informações financeiras fictícias. Nenhuma informação da sua carteira ou do seu planejamento pessoal será enviada.</p>
    <p>Gemini 3.5 Flash-Lite · API online · uma tentativa · sem ferramentas externas.</p>
    <p>Exemplo financeiro fictício de laboratório, independente da projeção selecionada. Não é uma projeção certificada pelo Engine.</p>
    <p>Dados enviados: R$ 50.000,00 iniciais, R$ 1.000,00 por mês, 120 meses e resultado hipotético fornecido de R$ 170.000,00, sem rendimentos.</p>
    <label className="flex gap-2"><input type="checkbox" checked={consent} disabled={used} onChange={event => setConsent(event.target.checked)} />Autorizo o envio deste exemplo fictício à API Gemini.</label>
    <button className="rounded border px-4 py-2 disabled:opacity-50" disabled={!generationEnabled || !consent || busy || used} onClick={() => void generate()}>Gerar explicação com Gemini</button>
    <button className="rounded border px-4 py-2 disabled:opacity-50" disabled={busy || reading} onClick={() => void retrieve()}>Consultar última explicação</button>
    {reading && <p role="status">Consultando explicação…</p>}
    {busy && <><p role="status">Gerando explicação…</p><button className="underline" onClick={stopWaiting}>Parar de aguardar</button><p>A geração já iniciada pode continuar no servidor. A autorização permanece consumida.</p></>}
    {(error || (statusError && !result)) && <p role="alert">{error || statusError}</p>}
    {used && !busy && <p>A tentativa desta sessão foi consumida. Sem repetição automática.</p>}
    {result && <div className="space-y-3" role="status">
      <p className="font-semibold">{result.simulation ? "Simulação do transporte Gemini — nenhuma geração real — validação aprovada." : "Explicação gerada por Gemini — dados fictícios — validação aprovada."}</p>
      {retrieved && <p>Explicação Gemini recuperada — dados fictícios — nenhuma nova geração realizada.</p>}
      {result.expires_at && <p>Disponível até {new Date(result.expires_at).toLocaleString("pt-BR")}</p>}
      {result.output.explanation.map(text => <p key={text}>{text}</p>)}
      <p>Inicial: {formatBRL(result.output.initial_wealth)} · Aporte: {formatBRL(result.output.monthly_contribution)} · Final fictício: {formatBRL(result.output.hypothetical_final_wealth)}</p>
      <p>Fontes: {result.sources.join(", ")}</p><p>Modelo: {result.model_id}</p>
      <p>Latência do provedor: {result.metrics.provider_latency_ms ?? "não informada"} ms · Tokens de entrada: {result.metrics.input_tokens ?? "não informados"} · saída: {result.metrics.output_tokens ?? "não informados"} · raciocínio: {result.metrics.thinking_tokens ?? "não informados"}</p>
      <p>Limitação: cenário condicionado a premissas fictícias; não representa rendimento garantido nem recomendação de investimento. Modalidade gratuita declarada pelo proprietário; fatura não verificada.</p>
    </div>}
  </section>;
}
