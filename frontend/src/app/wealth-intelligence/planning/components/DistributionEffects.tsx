import { formatBRLDecimalString, formatBRDate } from "@/lib/planningLocale";

interface Distribution {
  contribution:string; final_wealth:string; total_contributions:string; total_projected_growth:string;
  target_status:string; months_required:string|null; achievement_date:string|null;
}
export interface GoalEffect {
  goal_id:string; name:string; target_amount:string|null; initial_amount:string|null; source_reference:string;
  availability?:"AVAILABLE"|"UNAVAILABLE"; impediment_code?:string|null; comparison?:null;
  allocations?:Record<"A"|"B",string>;
  distributions:Record<"A"|"B",Distribution>|null;
  difference:{final_wealth_delta:string;total_contributions_delta:string;total_projected_growth_delta:string;months_saved_or_lost:string|null}|null;
}
const statuses:Record<string,string>={ACHIEVED:"Meta atingida",ALREADY_ACHIEVED:"Meta já atingida",UNREACHABLE:"Inatingível com estas premissas",NOT_REACHED_WITHIN_HORIZON:"Não atingida no horizonte"};
export function DistributionEffects({goals,facts}:{goals:GoalEffect[];facts:Record<string,string>}) {
  return <section aria-label="Distribuições financeiras A/B" className="space-y-4 rounded border p-3 min-w-0">
    <h3 className="font-semibold">Distribuições financeiras A/B — referência do serviço R6.5</h3>
    <p>Dados fictícios calculados pelo serviço certificado, independentes dos adaptadores simulados. Não há recomendação de escolha nem soma de patrimônio entre metas.</p>
    <p>Horizonte: {facts.horizon_months} meses · Data-base: {formatBRDate(facts.as_of_date)} · Valores nominais.</p>
    <p>Orçamento mensal: {formatBRLDecimalString(facts.monthly_budget)}. Hipótese informada, sem comprovação de capacidade de pagamento.</p>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {(["A","B"] as const).map(id=><div role="group" aria-label={"Distribuição financeira "+id} key={id} className="min-w-0 rounded border p-3 space-y-3">
        <h4 className="font-semibold">Distribuição {id}{id==="A"?" — referência":" — alternativa"}</h4>
        <p>Total alocado: {formatBRLDecimalString(facts[id.toLowerCase()+"_allocated_total"])}</p>
        <p>Não alocado: {formatBRLDecimalString(facts[id.toLowerCase()+"_unallocated_amount"])}</p>
        <p>Excesso: {formatBRLDecimalString(facts[id.toLowerCase()+"_exceeded_amount"])}</p>
        {goals.map(goal=>{
          const result=goal.distributions?.[id];
          const missingLabel=goal.availability?"Indisponível":"Não disponível";
          return <div key={goal.goal_id} role="group" aria-label={goal.name+" — distribuição "+id} className="rounded border p-2 space-y-1 min-w-0">
            <h5 className="font-semibold">{goal.name}</h5>
            <p>Meta: {goal.target_amount===null?"Indisponível":formatBRLDecimalString(goal.target_amount)} · Inicial: {goal.initial_amount===null?"Indisponível":formatBRLDecimalString(goal.initial_amount)}</p>
            {goal.availability==="UNAVAILABLE" ? <>
              <p>Aporte mensal informado: {goal.allocations?formatBRLDecimalString(goal.allocations[id]):"Indisponível"}</p>
              <p className="font-semibold">Comparação e efeitos: Indisponível</p>
              <p>Valor atual não informado ({goal.impediment_code}). As alocações continuam no orçamento; nenhum resultado foi preenchido.</p>
            </> : result ? <>
            {goal.availability==="AVAILABLE" && <p>Resultado calculado disponível. Zero é um valor, não ausência de informação.</p>}
            <dl>{[["Aporte mensal",result.contribution],["Patrimônio projetado no horizonte",result.final_wealth],["Aportes acumulados",result.total_contributions],["Crescimento projetado",result.total_projected_growth]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{formatBRLDecimalString(value)}</dd></div>)}</dl>
            <p>{statuses[result.target_status]??result.target_status}</p>
            <p>Meses até a meta: {result.months_required??missingLabel}</p>
            <p>Data de atingimento: {result.achievement_date===null?missingLabel:formatBRDate(result.achievement_date)}</p>
            </> : <p>Indisponível</p>}
            <p className="break-words">ID sintético: {goal.goal_id}</p>
          </div>;
        })}
      </div>)}
    </div>
    <h4 className="font-semibold">Efeitos por meta — diferenças B menos A calculadas pelo Engine</h4>
    {goals.map(goal=><div key={goal.goal_id} role="group" aria-label={"Diferenças de "+goal.name} className="rounded border p-3 space-y-1 min-w-0">
      <h5 className="font-semibold">{goal.name}</h5>
      {goal.difference===null ? <p>Efeitos por meta: Indisponível — comparação não calculada ({goal.impediment_code}). Não há deltas nem prazos para preencher.</p> : <>
      <dl>{[["Diferença de patrimônio no horizonte",goal.difference.final_wealth_delta],["Diferença de aportes acumulados",goal.difference.total_contributions_delta],["Diferença de crescimento projetado",goal.difference.total_projected_growth_delta]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{formatBRLDecimalString(value)}</dd></div>)}</dl>
      <p>Meses antecipados em B (A menos B): {goal.difference.months_saved_or_lost??(goal.availability?"Indisponível — exige atingimento em ambas as distribuições":"Não disponível — exige atingimento em ambas as distribuições")}</p>
      </>}
      <p className="break-words">Fonte: {goal.source_reference} · GoalBudgetPreviewService / ScenarioComparisonEngine</p>
    </div>)}
    <p>O patrimônio mostrado corresponde ao horizonte completo, não ao primeiro atingimento da meta. Prazos ausentes não foram extrapolados. Projeções condicionadas às premissas, sem rendimento garantido.</p>
  </section>;
}
