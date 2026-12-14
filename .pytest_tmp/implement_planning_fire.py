from pathlib import Path
p=Path('frontend/src/app/wealth-intelligence/TransientAnalysisContext.tsx')
s=p.read_text();s=s.replace('type OwnedSelection =', 'import type { PlanningFireProposal } from "./planningFireTransfer";\n\ntype OwnedSelection =')
s=s.replace('  selection: TransientAnalysisSelection | null;', '  fireProposal: PlanningFireProposal | null;\n  proposeFire: (proposal: PlanningFireProposal) => boolean;\n  clearFireProposal: () => void;\n  selection: TransientAnalysisSelection | null;')
s=s.replace('  const userId = user?.id ?? null;', '''  const [pendingFire, setPendingFire] = useState<{ userId: string; token: string; proposal: PlanningFireProposal } | null>(null);
  const userId = user?.id ?? null;
  const fireProposal = !isLoading && pendingFire?.userId === userId && pendingFire?.token === token ? pendingFire.proposal : null;
  const clearFireProposal = useCallback(() => setPendingFire(null), []);
  const proposeFire = useCallback((proposal: PlanningFireProposal) => {
    if (isLoading || !userId || !token) return false;
    setPendingFire({ userId, token, proposal: { ...proposal } });
    return true;
  }, [isLoading, userId, token]);
  useEffect(() => {
    if (pendingFire && (isLoading || pendingFire.userId !== userId || pendingFire.token !== token)) setPendingFire(null);
  }, [isLoading, pendingFire, userId, token]);''')
s=s.replace('() => ({ selection, selectAnalysis, clearSelection }),','() => ({ selection, selectAnalysis, clearSelection, fireProposal, proposeFire, clearFireProposal }),').replace('[clearSelection, selectAnalysis, selection],','[clearSelection, selectAnalysis, selection, fireProposal, proposeFire, clearFireProposal],')
p.write_text(s)
p=Path('frontend/src/app/wealth-intelligence/planning/components/ProjectionCapability.tsx');s=p.read_text().replace('import type { Goal }', 'import { useRouter } from "next/navigation";\nimport { useTransientAnalysis } from "../../TransientAnalysisContext";\nimport { proposePlanningFire } from "../../planningFireTransfer";\n\nimport type { Goal }');s=s.replace('  const [input, setInput]', '  const router = useRouter();\n  const { proposeFire } = useTransientAnalysis();\n  const [input, setInput]');s=s.replace('      {error ? <CapabilityError', '''      <button type="button" disabled={input.source !== "USER_PROVIDED_SCENARIO" || loading}
        className="my-3 min-h-11 rounded-xl border border-border px-4 text-sm disabled:opacity-50"
        onClick={() => {
          try {
            if (proposeFire(proposePlanningFire(input))) router.push("/wealth-intelligence/fire");
          } catch (caught) { setError(caught instanceof Error ? caught.message : "Revise as premissas."); }
        }}>Continuar análise no FIRE</button>
      {error ? <CapabilityError''');p.write_text(s)
p=Path('frontend/src/app/wealth-intelligence/fire/page.tsx');s=p.read_text().replace('import { useState }','import { useState }');s=s.replace('import { PageLayout }', 'import { useAuth } from "@/contexts/AuthContext";\nimport { useTransientAnalysis } from "../TransientAnalysisContext";\nimport { transferLabels } from "../planningFireTransfer";\n\nimport { PageLayout }');s=s.replace('  const [form, setForm]', '''  const { user, token, isLoading } = useAuth();
  if (isLoading || !user || !token) return <p>Entre na sua conta para analisar FIRE.</p>;
  return <FireSession key={`${user.id}:${token}`} />;
}

function FireSession() {
  const { fireProposal, clearFireProposal } = useTransientAnalysis();
  const [form, setForm]''');s=s.replace('        <form onSubmit={submit}', '''        {fireProposal && <section aria-label="Revisar premissas do Planning" className="mb-4 rounded-2xl border border-border p-4 space-y-3">
          <h2 className="font-semibold">Revisar premissas do Planning</h2>
          <p>Cenário declarado · USER_PROVIDED_SCENARIO. Aplicação na modalidade Previsão de alcance.</p>
          <dl className="grid gap-2 sm:grid-cols-2">
            {(Object.keys(transferLabels) as Array<keyof typeof transferLabels>).map(field => <div key={field}>
              <dt className="text-sm text-muted-foreground">{transferLabels[field]}</dt>
              <dd className="break-words">{fireProposal[field] || "Preenchimento manual pendente"}</dd>
              {form[field] !== "" && form[field] !== fireProposal[field] && <p className="text-sm">Substituirá a entrada atual {form[field]}.</p>}
            </div>)}
          </dl>
          <p>Informe gastos de aposentadoria e taxa de retirada. Inflação é obrigatória para retorno nominal. O horizonte representa meses de projeção.</p>
          <button type="button" className="min-h-11 rounded-xl border border-border px-4" onClick={() => {
            setForm(current => ({ ...current, ...fireProposal, source: "USER_PROVIDED_SCENARIO", mode: "PROJECTED_DATE" }));
            setErrors({}); setResultState(createFireResultState()); clearFireProposal();
          }}>Confirmar e aplicar premissas</button>
          <button type="button" className="ml-2 min-h-11 px-4" onClick={clearFireProposal}>Cancelar transferência</button>
        </section>}
        <form onSubmit={submit}''');p.write_text(s)
