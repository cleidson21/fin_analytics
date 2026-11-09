"use client";
import { useEffect, useState } from "react";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBRLDecimalString, formatBRDate } from "@/lib/planningLocale";
import { DistributionEffects, type GoalEffect } from "./DistributionEffects";
import { AvailabilityRecovery, type RecoveryReference } from "./AvailabilityRecovery";
import { BlockerPriorityTransition } from "./BlockerPriorityTransition";
export interface SimulatedComparisonResult {
  certified_recovery?:RecoveryReference;
  pilot: string; simulation: boolean; fixture_id: string; fixture_version: string; scenario_id: string;
  response_scenario_id: string;
  fixture_contract: string; input_summary: string; oracle_evidence: string; invariants: string[];
  available_scenarios: string[];
  certified_goal_effects:GoalEffect[]; certified_budget_facts:Record<string,string>; fixture_assurance:string;
  field_definitions: {field:string;label:string;format:"money"|"date"|"text"}[];
  certification: string; source_contract: string; comparable_fields: string[];
  results: { adapter: string; facts: Record<string,string>; explanation: string|null; source: string; provenance: string; real_inference: boolean;
    validation: {status: "VALIDATED"|"REJECTED"|"UNSUPPORTED"; scenario_id: string; diagnostics: {
      failure_class: "STRUCTURAL"|"FACTUAL"|"UNSUPPORTED"; code: string; field: string; expected: string|null; found: string|null;
      evidence_reference: string; description: string;
    }[]} }[];
  differences: { field: string; kind: string; offline: string; online: string }[]; limitations: string[];
}
const fixtures = [
  {id:"r4g1.r6_4.required-contribution.v1",label:"R6.4 — Aporte mensal exigido"},
  {id:"r4g3.r6_5.budget-excess.v1",label:"R6.5 — Orçamento e excesso de aportes"},
  {id:"r4g4.r6_5.redistribution-effects.v1",label:"R6.5 — Redistribuição A/B por meta (fixture de teste)"},
  {id:"r4g5.r6_5.unavailable-goal.v1",label:"R6.5 — Meta indisponível e zero legítimo (fixture de teste)"},
  {id:"r4g6.r6_5.availability-recovery.v1",label:"R6.5 — Recuperação de disponibilidade (fixture de teste)"},
  {id:"r4g7.r6_5.partial-recovery.v1",label:"R6.5 — Recuperação parcial com impedimento remanescente"},
  {id:"r4g8.r6_5.blocker-priority-transition.v1",label:"R6.5 — Transição do impedimento prioritário"},
];
const walkthrough = [
  { label:"1. Comparação simulada válida", fixture:fixtures[0].id, scenario:"VALID" },
  { label:"2. Rejeição de valor financeiro incorreto", fixture:fixtures[0].id, scenario:"FINANCIAL_MISMATCH" },
  { label:"3. Orçamento com excesso divulgado", fixture:fixtures[1].id, scenario:"VALID" },
  { label:"4. Redistribuição de aportes e efeitos por meta", fixture:fixtures[2].id, scenario:"VALID" },
  { label:"5. Informação indisponível e zero legítimo", fixture:fixtures[3].id, scenario:"VALID" },
  { label:"6. Recuperação de disponibilidade de uma meta", fixture:fixtures[4].id, scenario:"VALID" },
  { label:"7. Recuperação parcial entre metas", fixture:fixtures[5].id, scenario:"VALID" },
  { label:"8. Mudança do impedimento prioritário", fixture:fixtures[6].id, scenario:"VALID" },
];
const blockerScenarios:Record<string,string>={VALID:"Válido — motivo prioritário reavaliado",COMPLETE_RECOVERY_INVENTED:"Recuperação completa inventada",INCORRECT_PRIORITY:"Motivo prioritário inicial incorreto",STALE_IMPEDIMENT:"Motivo antigo mantido",INVENTED_MONEY:"Resultado financeiro inventado",MISSING_FIELD:"Campo obrigatório omitido",UNSUPPORTED_CLAIM:"Alegação sem suporte"};
const partialScenarios:Record<string,string>={VALID:"Válido — alguns resultados continuam indisponíveis",COMPLETE_RECOVERY_INVENTED:"Recuperação completa inventada",REMAINING_IMPEDIMENT_OMITTED:"Impedimento remanescente omitido",NULL_TO_ZERO:"Resultado indisponível transformado em zero",INVENTED_TIME:"Prazo sem comparação inventado",INVENTED_MONEY:"Valor sem comparação inventado",STALE_IMPEDIMENT:"Impedimento resolvido mantido",UNSUPPORTED_CLAIM:"Afirmação sem suporte"};
const recoveryScenarios:Record<string,string>={VALID:"Válido — recuperação pelo serviço",PREMATURE_RECOVERY:"Recuperação declarada prematuramente",RECOVERED_VALUE_MISMATCH:"Valor recuperado inventado",STALE_IMPEDIMENT:"Motivo antigo mantido incorretamente",INVENTED_REMAINING_TIME:"Prazo ainda indisponível inventado",UNSUPPORTED_CLAIM:"Transição sem suporte",MISSING_FIELD:"Campo anterior obrigatório ausente",INVALID_TYPE:"Tipo inválido no valor informado"};
const scenarios: Record<string,string> = {VALID:"Válido",FINANCIAL_MISMATCH:"Divergência financeira",MISSING_FIELD:"Campo obrigatório ausente",INVALID_TYPE:"Tipo inválido",UNSUPPORTED_CLAIM:"Afirmação sem suporte",CONTRADICTORY_CLAIM:"Afirmação contraditória",SEMANTIC_CHANGE:"Alteração semântica",UNEQUAL_TOTALS:"Totais A/B divergentes (R6.5)",DISTRIBUTION_SWAP:"Distribuições trocadas na resposta",DELTA_MISMATCH:"Sinal do delta por meta alterado",INVENTED_TIME:"Prazo ausente inventado"};
const effectScenarios=["DISTRIBUTION_SWAP","DELTA_MISMATCH","INVENTED_TIME"];
const unavailableScenarios:Record<string,string>={VALID:"Válido — null e zero preservados",NULL_TO_ZERO:"Null monetário transformado em zero",INVENTED_TIME:"Prazo indisponível inventado",INVENTED_MONEY:"Valor atual ausente inventado",INVENTED_COMPARISON:"Comparação indisponível inventada",MISSING_FIELD:"Campo obrigatório ausente",INVALID_TYPE:"Zero numérico sem contrato",UNSUPPORTED_CLAIM:"Afirmação sem suporte"};
const statuses = {VALIDATED:"Validado",REJECTED:"Rejeitado",UNSUPPORTED:"Sem suporte factual"};
const classes = {STRUCTURAL:"Rejeição estrutural",FACTUAL:"Rejeição factual",UNSUPPORTED:"Ausência de suporte factual"};
function display(field:string,value:string,format:string) {
  if (format === "money") return formatBRLDecimalString(value);
  if (format === "date") return formatBRDate(value);
  if (field === "expected_annual_return" && value === "0") return "0%";
  if (value === "NOMINAL") return "Nominal";
  if (value === "ASSUMPTION") return "Hipótese informada";
  return value;
}
export function SimulatedComparison() {
  const [version,setVersion]=useState(0);
  const [scenario,setScenario]=useState("VALID");
  const [fixture,setFixture]=useState(fixtures[0].id);
  const [data,setData]=useState<SimulatedComparisonResult|null>(null);
  const [state,setState]=useState("loading");
  useEffect(()=>{
    const controller=new AbortController(); let active=true;
    setState("loading");setData(null);
    const query=new URLSearchParams();
    if(fixture!==fixtures[0].id)query.set("fixture",fixture);
    if(scenario!=="VALID")query.set("scenario",scenario);
    const path="/planning/ai-lab/comparison"+(query.size?"?"+query.toString():"");
    void requestFromAPI<SimulatedComparisonResult>(path,{signal:controller.signal}).then(result=>{
      if (!active) return;
      if (!result.simulation || result.fixture_id!==fixture || result.response_scenario_id!==scenario || result.results.length!==2 || result.results.some(row=>row.real_inference || !row.validation || !(row.validation.status in statuses))) throw new Error();
      setData(result);setState("ready");
    }).catch(error=>{if(active)setState(error instanceof APIRequestError && error.code==="COMPARISON_DISABLED"?"disabled":error instanceof APIRequestError && error.status===404?"missing":"error");});
    return ()=>{active=false;controller.abort();};
  },[version,scenario,fixture]);
  if(state==="disabled")return null;
  return <section aria-label="Piloto comparativo simulado" className="rounded-xl border border-border bg-card p-5 space-y-4 min-w-0">
    <h2 className="text-lg font-semibold">R4-G — Comparação e validação simuladas</h2>
    <p>Somente leitura. Dois adaptadores simulados recebem a mesma fixture fictícia. Nenhuma inferência real é executada.</p>
    <label className="block">Roteiro da demonstração
      <select className="block w-full rounded border bg-background p-2 mt-1" value={walkthrough.findIndex(step=>step.fixture===fixture && step.scenario===scenario)} onChange={event=>{
        const step=walkthrough[Number(event.target.value)];
        if(step && (step.fixture!==fixture || step.scenario!==scenario)){
          setData(null);setState("loading");setFixture(step.fixture);setScenario(step.scenario);
        }
      }}>
        <option value={-1} disabled>Exploração livre pelos seletores abaixo</option>
        {walkthrough.map((step,index)=><option key={step.label} value={index}>{step.label}</option>)}
      </select>
    </label>
    <p>Escolha os exemplos de 1 a 8 para avaliar o piloto. Volte ao exemplo 1 para reiniciar o roteiro.</p>
    <details className="rounded border p-3">
      <summary className="cursor-pointer font-semibold">Como interpretar a comparação</summary>
      <ul className="list-disc pl-5 mt-2 space-y-2">
        <li>As fixtures são exemplos fictícios. A referência financeira vem dos serviços determinísticos certificados.</li>
        <li>A/B identificam distribuições de aportes. Offline/online identificam dois adaptadores simulados.</li>
        <li>Validado indica aderência à referência. Rejeitado aponta uma violação estrutural ou factual. Sem suporte factual indica evidência insuficiente para a alegação.</li>
        <li>R$ 0,00 representa zero calculado. Indisponível representa um resultado ou fato ausente.</li>
        <li>O orçamento é uma hipótese informada. Total alocado, não alocado e excesso descrevem a distribuição. Um excesso divulgado corretamente é permitido pelo contrato.</li>
      </ul>
    </details>
    <label className="block">Fixture de comparação
      <select className="block w-full rounded border bg-background p-2 mt-1" value={fixture} onChange={event=>{if(event.target.value!==fixture){setData(null);setState("loading");setScenario("VALID");setFixture(event.target.value);}}}>
        {fixtures.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
      </select>
    </label>
    <label className="block">Cenário de resposta simulada
      <select className="block w-full rounded border bg-background p-2 mt-1" value={scenario} onChange={event=>{if(event.target.value!==scenario){setData(null);setState("loading");setScenario(event.target.value);}}}>
        {(fixture===fixtures[6].id?Object.entries(blockerScenarios):fixture===fixtures[5].id?Object.entries(partialScenarios):fixture===fixtures[4].id?Object.entries(recoveryScenarios):fixture===fixtures[3].id?Object.entries(unavailableScenarios):Object.entries(scenarios).filter(([id])=>(id!=="UNEQUAL_TOTALS"||fixture!==fixtures[0].id)&&(!effectScenarios.includes(id)||fixture===fixtures[2].id))).map(([id,label])=><option key={id} value={id}>{label}</option>)}
      </select>
    </label>
    {state==="loading" && <p role="status">Carregando comparação…</p>}
    {state==="missing" && <p role="alert">Fixture certificada indisponível. Nenhum resultado foi inventado.</p>}
    {state==="error" && <p role="alert">Não foi possível consultar a comparação. Nenhuma inferência foi realizada.</p>}
    <button className="rounded border px-4 py-2 disabled:opacity-50" disabled={state==="loading"} onClick={()=>setVersion(value=>value+1)}>Atualizar comparação</button>
    {data && <>
      <p className="break-words">Fixture: {data.fixture_id} · Versão: {data.fixture_version} · Cenário: {data.scenario_id}</p>
      <p>Contrato selecionado: {data.fixture_contract}. {data.input_summary}</p>
      <p>{data.fixture_assurance}</p>
      {data.certified_recovery && (data.fixture_id===fixtures[6].id?<BlockerPriorityTransition transition={data.certified_recovery} />:<AvailabilityRecovery recovery={data.certified_recovery} partial={data.fixture_id===fixtures[5].id} />)}
      {data.certified_goal_effects.length>0 && <DistributionEffects goals={data.certified_goal_effects} facts={data.certified_budget_facts} />}
      <h3 className="font-semibold">Adaptadores simulados offline/online — não são as distribuições A/B</h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {data.results.map(row=><article key={row.adapter} className="rounded border p-4 min-w-0 space-y-3">
          <h3 className="font-semibold break-words">{row.adapter}</h3>
          <p className="font-semibold">Estado: {statuses[row.validation.status]}</p>
          {row.validation.status==="VALIDATED" ? <>
            <dl>{data.field_definitions.map(({field,label,format})=><div key={field} className="mb-2"><dt>{label}</dt><dd className="font-medium">{display(field,row.facts[field],format)}</dd></div>)}</dl>
            <p>{row.explanation}</p>
            {data.certified_goal_effects.length>0 && <p>Efeitos por meta da resposta verificados integralmente contra a referência R6.5 acima.</p>}
          </> : <>
            <p>Conteúdo não aprovado e não publicado como explicação válida.</p>
            <ul className="space-y-3">{row.validation.diagnostics.map((diagnostic,index)=><li key={index} className="rounded border border-dashed p-2 break-words">
              <p className="font-semibold">{classes[diagnostic.failure_class]} · {diagnostic.code}</p>
              <p>{diagnostic.description}</p><p>Campo: {diagnostic.field}</p>
              {diagnostic.expected!==null && <p>Esperado: {diagnostic.expected}</p>}
              {diagnostic.found!==null && <p>Encontrado: {diagnostic.found}</p>}
              <p>Evidência do oráculo: {diagnostic.evidence_reference}</p>
            </li>)}</ul>
          </>}
          <p className="break-words">Fonte: {row.source} · Proveniência: {row.provenance}</p>
        </article>)}
      </div>
      <h3 className="font-semibold">Diferenças observadas</h3>
      {data.differences.map(diff=><p key={diff.field}>{diff.kind==="FIXED_EDITORIAL_SIMULATION" ? data.certified_goal_effects.length>0 ? "Entre adaptadores: diferença editorial predefinida; ambos preservam os mesmos fatos. As diferenças financeiras A/B estão na referência do serviço, sem ranking." : "Campo explanation: texto editorial fixo diferente; os valores financeiros são iguais. Não representa qualidade de modelos." : "Diagnósticos de validação por adaptador. Consulte os motivos; a diferença não é exclusivamente editorial."}</p>)}
      <p className="break-words">Origem do cálculo: {data.certification} · Contrato: {data.source_contract}</p>
      <p className="break-words">Evidência certificada: {data.oracle_evidence}</p>
      <ul className="list-disc pl-5">{data.invariants.map(text=><li key={text}>{text}</li>)}</ul>
      <ul className="list-disc pl-5">{data.limitations.map(text=><li key={text}>{text}</li>)}</ul>
    </>}
  </section>;
}
