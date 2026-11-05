import { formatBRLDecimalString, formatBRDate } from "@/lib/planningLocale";
import type { GoalEffect } from "./DistributionEffects";

export interface RecoveryReference {
  before_fixture:string; after_fixture:string;
  supplied_fact:{goal_id:string;field:string;previous:null;value:string;origin:string};
  before:GoalEffect[]; after:GoalEffect[];
}

/** Display only: all amounts, periods and states come from the R6.5 response. */
export function AvailabilityRecovery({recovery,partial=false}:{recovery:RecoveryReference;partial?:boolean}) {
  const before=recovery.before.find(goal=>goal.goal_id===recovery.supplied_fact.goal_id)!;
  const after=recovery.after.find(goal=>goal.goal_id===recovery.supplied_fact.goal_id)!;
  return <section aria-label="Recuperação de disponibilidade" className="rounded border p-3 space-y-3 min-w-0">
    <h3 className="font-semibold">{partial?"Recuperação parcial — antes e depois":"Recuperação de disponibilidade — antes e depois"}</h3>
    {partial && <p>Alguns resultados continuam indisponíveis. Os estados oficiais continuam AVAILABLE ou UNAVAILABLE por meta; não existe um estado do Engine chamado parcialmente disponível.</p>}
    <p>Mesma meta sintética: {after.name}. Completar informação não representa ganho patrimonial nem mudança de aportes.</p>
    <p>Fato sintético acrescentado: <code>{recovery.supplied_fact.field}</code> = {formatBRLDecimalString(recovery.supplied_fact.value)}. Origem: {recovery.supplied_fact.origin}. Nenhuma meta real foi atualizada.</p>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div role="group" aria-label="Antes da informação" className="rounded border p-3 min-w-0 space-y-2">
        <h4 className="font-semibold">Antes — Indisponível</h4>
        <p>Estado do serviço: {before.availability}</p>
        <p>Motivo: {before.impediment_code}</p>
        <p>Valor atual: Indisponível</p>
        <p>Comparação A/B, resultados e prazos: Indisponível</p>
        <p className="break-words">Fonte anterior: {recovery.before_fixture}</p>
      </div>
      <div role="group" aria-label="Depois da informação" className="rounded border p-3 min-w-0 space-y-2">
        <h4 className="font-semibold">Depois — Disponível</h4>
        <p>Estado do serviço: {after.availability}</p>
        <p>Motivo anterior resolvido; nenhum impedimento.</p>
        {(["A","B"] as const).map(id=>{
          const result=after.distributions![id];
          return <dl key={id} className="border-t pt-2">
            <dt className="font-semibold">Distribuição financeira {id} — resultado após informação</dt>
            <dt>Patrimônio no horizonte</dt><dd>{formatBRLDecimalString(result.final_wealth)}</dd>
            <dt>Total de aportes no horizonte</dt><dd>{formatBRLDecimalString(result.total_contributions)}</dd>
            <dt>Crescimento projetado</dt><dd>{formatBRLDecimalString(result.total_projected_growth)}</dd>
            <dt>Prazo até a meta</dt><dd>{result.months_required===null?"Indisponível":`${result.months_required} meses`}</dd>
            <dt>Data de atingimento</dt><dd>{result.achievement_date===null?"Indisponível":formatBRDate(result.achievement_date)}</dd>
          </dl>;
        })}
        <p className="break-words">Fonte posterior: {recovery.after_fixture}</p>
      </div>
    </div>
    {partial && recovery.after.filter(goal=>goal.availability==="UNAVAILABLE").map(goal=><div key={goal.goal_id} role="group" aria-label="Impedimento remanescente" className="rounded border p-3 space-y-2 min-w-0">
      <h4 className="font-semibold">{goal.name} — resultados ainda indisponíveis</h4>
      <p>Antes: {recovery.before.find(item=>item.goal_id===goal.goal_id)?.availability} · Depois: {goal.availability}</p>
      <p>Motivo remanescente: {goal.impediment_code}</p>
      <p>Valor atual, comparação A/B, efeitos e prazos: Indisponível. Nenhum valor foi preenchido.</p>
      <p className="break-words">ID sintético: {goal.goal_id} · Fonte: {goal.source_reference}</p>
    </div>)}
    <h4 className="font-semibold">Transição verificada contra os resultados do serviço</h4>
    <ul className="list-disc pl-5">
      <li>Recuperados: comparação A/B, resultados no horizonte, prazo e data da meta informada.</li>
      <li>Preservados: identidades, orçamento, alocações e premissas. Os detalhes A/B abaixo pertencem ao estado posterior.</li>
      {recovery.after.filter(goal=>goal.goal_id!==after.goal_id && goal.availability!=="UNAVAILABLE").map(goal=><li key={goal.goal_id}>{goal.name}: zero calculado preservado; prazo e data continuam Indisponíveis. Não houve recuperação desses campos.</li>)}
      <li>Não existe diferença monetária entre null e número. Offline/online são adaptadores simulados, separados desta transição.</li>
    </ul>
    <p>Proveniência: GoalBudgetPreviewService / ScenarioComparisonEngine. Fixture de teste; nenhuma nova certificação formal.</p>
  </section>;
}
