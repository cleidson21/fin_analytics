import { formatBRLDecimalString } from "@/lib/planningLocale";
import type { RecoveryReference } from "./AvailabilityRecovery";

/** Fixed laboratory reference only; no calculation or recovery inference. */
export function BlockerPriorityTransition({transition}:{transition:RecoveryReference}) {
  const before=transition.before.find(goal=>goal.goal_id===transition.supplied_fact.goal_id)!;
  const after=transition.after.find(goal=>goal.goal_id===transition.supplied_fact.goal_id)!;
  const money=(value:string|null)=>value===null?"Indisponível":formatBRLDecimalString(value);
  return <section aria-label="Transição do impedimento prioritário" className="rounded border p-3 space-y-3 min-w-0">
    <h3 className="font-semibold">Transição do impedimento prioritário</h3>
    <p>Mesma meta sintética: {after.name}. O valor atual já estava ausente antes; não surgiu um novo impedimento após o preenchimento da meta-alvo.</p>
    <p>Fato sintético fornecido: <code>{transition.supplied_fact.field}</code> = {money(transition.supplied_fact.value)}. Origem: {transition.supplied_fact.origin}. Nenhuma meta real foi modificada.</p>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {([['Antes',before],['Depois',after]] as const).map(([label,goal])=><div key={label} role="group" aria-label={label+" do impedimento prioritário"} className="rounded border p-3 min-w-0 space-y-2">
        <h4 className="font-semibold">{label} — Indisponível</h4>
        <p>Estado do serviço: {goal.availability}</p>
        <p>Motivo prioritário: {goal.impediment_code}</p>
        <dl>
          <dt>Meta-alvo fictícia</dt><dd>{money(goal.target_amount)}</dd>
          <dt>Valor atual fictício</dt><dd>{money(goal.initial_amount)}</dd>
          <dt>Comparação A/B e resultados financeiros</dt><dd>Indisponível</dd>
          <dt>Prazos e efeitos por meta</dt><dd>Indisponível</dd>
        </dl>
        <p className="break-words">ID sintético: {goal.goal_id} · Fonte: {goal.source_reference}</p>
      </div>)}
    </div>
    <p>A meta-alvo ausente tinha prioridade sobre o valor atual ausente. Informar a meta-alvo apenas revelou o próximo motivo aplicável. A meta continua UNAVAILABLE, com comparação nula; não houve recuperação financeira.</p>
    <p>O serviço informa um único motivo por meta. Não é uma lista de impedimentos simultâneos nem um novo status.</p>
    <p>Identidades, orçamento, aportes e resultados da outra meta foram preservados. A/B são distribuições financeiras; offline/online são adaptadores simulados. Não existe delta monetário entre resultados nulos.</p>
    <p>Proveniência: GoalBudgetPreviewService / ScenarioComparisonEngine. Fixture defensiva de domínio, sem nova certificação formal e sem alterar o cadastro de metas.</p>
  </section>;
}
