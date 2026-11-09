"use client";

import { useEffect, useState } from "react";
import { APIRequestError, AuthError } from "@/lib/api";
import { getGoalBudgetContext, type GoalBudgetContext } from "@/lib/planning";
import { formatBRLDecimalString, formatLocalISODate, parseBRDateInput } from "@/lib/planningLocale";

const reasons:Record<string,string> = {
  PERIOD_OPEN:"Competência aberta ou leitura parcial. A cópia exige período fechado.",
  REFERENCE_ABSENT:"Nenhuma referência contextual foi fornecida para esta competência.",
  SOURCE_UNAVAILABLE:"Referência indisponível para esta competência.",
  INVALID_PROVENANCE:"A proveniência da referência não foi validada.",
  PERIOD_MISMATCH:"A referência recebida pertence a outra competência.",
  STALE_EVIDENCE:"A referência está obsoleta.",
  INVALID_AMOUNT:"O valor da referência está indisponível.",
  REFERENCE_INELIGIBLE:"A referência não está elegível para cópia.",
};

export function GoalBudgetReference({dateInput,budgetFilled,onCopy}:{
  dateInput:string; budgetFilled:boolean; onCopy:(reference:GoalBudgetContext)=>void;
}) {
  const [reference,setReference]=useState<GoalBudgetContext|null>(null);
  const [state,setState]=useState("loading");
  const [attempt,setAttempt]=useState(0);
  const parsed=dateInput.trim()===""?{ok:true as const,value:formatLocalISODate(new Date())}:parseBRDateInput(dateInput);
  const asOfDate=parsed.ok?parsed.value:null;
  useEffect(()=>{
    setReference(null);
    if (!asOfDate) {setState("date");return;}
    let active=true;
    const controller=new AbortController();
    setState("loading");
    void getGoalBudgetContext(asOfDate,controller.signal).then(result=>{
      if (!active) return;
      if (result.as_of_date!==asOfDate || result.reference_period!==asOfDate.slice(0,7)
          || result.reference_type!=="HEALTH_SAVINGS_AMOUNT" || result.source!=="FINANCIAL_HEALTH"
          || (result.value!==null && !/^\d+\.\d{2}$/.test(result.value))) throw new Error("Invalid context");
      setReference(result);setState("ready");
    }).catch(error=>{
      if (!active) return;
      setState(error instanceof AuthError || (error instanceof APIRequestError && [401,403].includes(error.status))?"denied":error instanceof APIRequestError && error.status===503 && error.code==="BUDGET_CONTEXT_DISABLED"?"disabled":"error");
    });
    return ()=>{active=false;controller.abort();};
  },[asOfDate,attempt]);
  return <section aria-label="Referência de poupança mensal" className="rounded-xl border border-border bg-card p-4 space-y-3 min-w-0">
    <h3 className="font-semibold">Referência de poupança mensal</h3>
    <p className="text-sm">Este valor representa uma referência histórica de poupança. Ele não garante que o mesmo montante estará disponível nos próximos meses.</p>
    {state==="loading" && <p role="status">Carregando referência mensal…</p>}
    {state==="date" && <p>Informe uma data-base válida para consultar a referência.</p>}
    {state==="denied" && <p role="alert">Acesso à referência não autorizado. Verifique sua sessão e titularidade.</p>}
    {state==="disabled" && <p>Referência contextual indisponível neste ambiente. O orçamento pode ser informado manualmente.</p>}
    {state==="error" && <p role="alert">Não foi possível consultar a referência mensal. Revise a data-base e tente novamente.</p>}
    {state==="error" && <button type="button" onClick={()=>setAttempt(value=>value+1)}>Consultar referência novamente</button>}
    {state==="ready" && reference && <>
      <p className="font-medium">{reference.value===null?"Indisponível":formatBRLDecimalString(reference.value)}</p>
      <p>Competência {reference.reference_period.split("-").reverse().join("/")} · Origem Financial Health · Poupança realizada (DERIVED).</p>
      <p>{reference.eligible?"Referência disponível — mês encerrado no calendário, elegível para cópia.":reasons[reference.ineligibility_reason??""]??"Referência indisponível para cópia."}</p>
      <p className="text-sm text-muted-foreground">O fechamento é temporal e considera o fim do mês no calendário. A conciliação dos registros não é atestada por esta referência.</p>
      {reference.eligible && reference.value!==null && <>
        {budgetFilled && <p>A cópia substituirá o orçamento preenchido pelo valor histórico exibido.</p>}
        <button type="button" className="min-h-11 rounded-xl border border-border px-3 text-sm focus-visible:ring-2 focus-visible:ring-ring" onClick={()=>onCopy(reference)}>Usar como referência no orçamento</button>
      </>}
    </>}
  </section>;
}
