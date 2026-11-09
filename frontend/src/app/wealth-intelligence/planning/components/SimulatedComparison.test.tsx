// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
vi.hoisted(()=>vi.stubEnv('NEXT_PUBLIC_API_URL','http://localhost/api/v1'));
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { APIRequestError } from '@/lib/api';
import fixture from './comparisonFixture.json';
import diagnosticsFixtures from './comparisonDiagnosticsFixture.json';
import budgetFixtures from './budgetComparisonFixture.json';
import redistribution from './redistributionComparisonFixture.json';
import unavailable from './unavailableComparisonFixture.json';
import recovery from './recoveryComparisonFixture.json';
import partial from './partialRecoveryFixture.json';
import partialDiagnostics from './partialRecoveryDiagnostics.json';
import blocker from './blockerTransitionFixture.json';
import blockerDiagnostics from './blockerTransitionDiagnostics.json';
const api=vi.hoisted(()=>vi.fn());
vi.mock('@/lib/api',async original=>({...await original<typeof import('@/lib/api')>(),requestFromAPI:api}));
import { SimulatedComparison } from './SimulatedComparison';
beforeEach(()=>{api.mockReset().mockResolvedValue(structuredClone(fixture));});
afterEach(cleanup);
it('shows both simulated adapters, exact values, differences and provenance',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 expect(screen.getByText('ONLINE_SIMULATED')).toBeTruthy();expect(screen.getAllByText('R$ 100,00')).toHaveLength(2);
 expect(screen.getByText('Diferenças observadas')).toBeTruthy();expect(screen.getAllByText(/Proveniência:/)).toHaveLength(2);
 expect(screen.getByText(/Nenhuma inferência real/)).toBeTruthy();expect(screen.queryByRole('button',{name:/Gerar/})).toBeNull();
});
it('offers a read-only refresh',async()=>{render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');fireEvent.click(screen.getByRole('button'));await screen.findByText('OFFLINE_SIMULATED');expect(api).toHaveBeenCalledTimes(2);expect(api.mock.calls.every(call=>!call[1].method)).toBe(true);});
it('shows loading without fabricated results',()=>{api.mockReturnValue(new Promise(()=>{}));render(<SimulatedComparison />);expect(screen.getByRole('status').textContent).toContain('Carregando');expect(screen.queryByText('OFFLINE_SIMULATED')).toBeNull();});
it('shows fixture unavailable',async()=>{api.mockRejectedValue(new APIRequestError(404,'/comparison'));render(<SimulatedComparison />);expect((await screen.findByRole('alert')).textContent).toContain('Fixture certificada indisponível');});
it('shows a safe error',async()=>{api.mockRejectedValue(new Error('private'));render(<SimulatedComparison />);expect((await screen.findByRole('alert')).textContent).toContain('Não foi possível');expect(screen.queryByText('private')).toBeNull();});
it('hides disabled feature',async()=>{api.mockRejectedValue(new APIRequestError(503,'/comparison','COMPARISON_DISABLED'));const view=render(<SimulatedComparison />);await vi.waitFor(()=>expect(view.container.textContent).toBe(''));});

it.each(Object.entries(diagnosticsFixtures))('shows safe independent diagnostics for %s',async(scenario,response)=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 api.mockResolvedValueOnce(structuredClone(response));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 const bad=response.results.find(row=>row.validation.status!=='VALIDATED')!;
 const diagnostic=bad.validation.diagnostics[0];
 await screen.findByText(diagnostic.description);
 expect(api.mock.lastCall?.[0]).toBe('/planning/ai-lab/comparison?scenario='+scenario);
 expect(screen.getByText('Estado: Validado')).toBeTruthy();
 expect(screen.getByText(bad.validation.status==='UNSUPPORTED'?'Estado: Sem suporte factual':'Estado: Rejeitado')).toBeTruthy();
 expect(screen.getByText('Campo: '+diagnostic.field)).toBeTruthy();
 expect(screen.getByText('Evidência do oráculo: '+fixture.fixture_id)).toBeTruthy();
 if(diagnostic.expected!==null)expect(screen.getByText('Esperado: '+diagnostic.expected)).toBeTruthy();
 if(diagnostic.found!==null)expect(screen.getByText('Encontrado: '+diagnostic.found)).toBeTruthy();
 expect(screen.queryByText(/Campo explanation: texto editorial/)).toBeNull();
 expect(screen.queryByText('A rentabilidade futura será 8%.')).toBeNull();
 expect(screen.queryByText('Não é necessário aporte mensal.')).toBeNull();
 expect(screen.getAllByText('R$ 100,00')).toHaveLength(1);
 expect(screen.queryByRole('button',{name:/Gerar/})).toBeNull();
});
it('clears old approved content during scenario changes and restores valid scenario',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 api.mockReturnValueOnce(new Promise(()=>{}));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:'MISSING_FIELD'}});
 expect(screen.getByRole('status').textContent).toContain('Carregando');
 expect(screen.queryByText('Estado: Validado')).toBeNull();
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:'VALID'}});
 await screen.findByText('OFFLINE_SIMULATED');
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
});
it('refuses stale or non-simulated API contracts',async()=>{
 api.mockResolvedValue({...fixture,response_scenario_id:'UNKNOWN'});
 render(<SimulatedComparison />);await screen.findByRole('alert');
 expect(screen.queryByText('OFFLINE_SIMULATED')).toBeNull();
});
it('keeps the result when the already active scenario is selected again',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:'VALID'}});
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.queryByRole('status')).toBeNull();expect(api).toHaveBeenCalledTimes(1);
});

async function selectBudget(){
 api.mockResolvedValueOnce(structuredClone(budgetFixtures.VALID));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:budgetFixtures.VALID.fixture_id}});
 await screen.findByText(/Contrato selecionado: R6.5/);
}
it('shows the real R6.5 budget fields, excess and source without R6.4 required contribution',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBudget();
 expect(screen.getAllByText('R$ 250,00')).toHaveLength(2);
 expect(screen.getAllByText('R$ 300,00')).toHaveLength(4);
 expect(screen.getAllByText('R$ 50,00')).toHaveLength(4);
 expect(screen.getAllByText('Hipótese informada')).toHaveLength(2);
 expect(screen.getByText(/Contrato: GOAL_BUDGET_PREVIEW_CONTRACT/)).toBeTruthy();
 for(const card of screen.getAllByRole('article')){
  expect(within(card).queryByText('Aporte mensal exigido')).toBeNull();
  expect(within(card).getByText('Estado: Validado')).toBeTruthy();
 }
 expect(screen.getByText(/O orçamento é uma hipótese informada, não saldo disponível/)).toBeTruthy();
 expect(screen.queryByRole('button',{name:/Gerar/})).toBeNull();
});
it.each(Object.entries(budgetFixtures).filter(([scenario])=>scenario!=='VALID'))('shows contract-specific R6.5 diagnostics for %s',async(scenario,response)=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBudget();
 api.mockResolvedValueOnce(structuredClone(response));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 await screen.findByText(/Conteúdo não aprovado/);
 const bad=response.results.find(row=>row.validation.status!=='VALIDATED')!;
 for(const diagnostic of bad.validation.diagnostics){
  expect(screen.getAllByText(new RegExp(diagnostic.code)).length).toBeGreaterThan(0);
  expect(screen.getAllByText('Campo: '+diagnostic.field).length).toBeGreaterThan(0);
 }
 expect(screen.getAllByText('Evidência do oráculo: '+response.fixture_id).length).toBeGreaterThan(0);
 expect(api.mock.lastCall?.[0]).toContain('fixture='+budgetFixtures.VALID.fixture_id);
 expect(api.mock.lastCall?.[0]).toContain('scenario='+scenario);
 expect(screen.queryByText('Os aportes cabem integralmente no orçamento.')).toBeNull();
});
it('resets scenario and clears stale results when switching between fixtures',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBudget();
 api.mockResolvedValueOnce(structuredClone(budgetFixtures.UNEQUAL_TOTALS));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:'UNEQUAL_TOTALS'}});
 await screen.findByText(/CONTRACT_INVARIANT_VIOLATION/);
 api.mockReturnValueOnce(new Promise(()=>{}));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 expect(screen.getByRole('status').textContent).toContain('Carregando');
 expect(screen.queryByText(/Contrato selecionado: R6.5/)).toBeNull();
 expect(screen.queryByText(/CONTRACT_INVARIANT_VIOLATION/)).toBeNull();
 expect(screen.queryByRole('option',{name:/Totais A\/B divergentes/})).toBeNull();
 expect((screen.getByLabelText('Cenário de resposta simulada') as HTMLSelectElement).value).toBe('VALID');
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:budgetFixtures.VALID.fixture_id}});
 // Only the latest request may publish data; a mismatched R6.4 response is refused.
 await screen.findByRole('alert');expect(screen.queryByRole('article')).toBeNull();
});
it('keeps results on repeated selection of the same fixture',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBudget();
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:budgetFixtures.VALID.fixture_id}});
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);expect(api).toHaveBeenCalledTimes(2);
});
it('ignores a late response from the previously selected fixture',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 let resolveOld!:(value:typeof budgetFixtures.VALID)=>void;
 api.mockReturnValueOnce(new Promise(resolve=>{resolveOld=resolve;}));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:budgetFixtures.VALID.fixture_id}});
 expect(screen.queryByRole('article')).toBeNull();
 api.mockResolvedValueOnce(structuredClone(fixture));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 await screen.findByText('OFFLINE_SIMULATED');
 await act(async()=>resolveOld(structuredClone(budgetFixtures.VALID)));
 expect(screen.getByText(/Contrato selecionado: R6.4/)).toBeTruthy();
 expect(screen.queryByText(/Contrato selecionado: R6.5/)).toBeNull();
 expect(screen.getAllByText('R$ 100,00')).toHaveLength(2);
});

async function selectRedistribution(){
 api.mockResolvedValueOnce(structuredClone(redistribution.VALID));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:redistribution.VALID.fixture_id}});
 await screen.findByRole('region',{name:'Distribuições financeiras A/B'});
}
it('separates financial distributions from adapters and displays exact certified goal effects',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectRedistribution();
 const a=screen.getByRole('group',{name:'Distribuição financeira A'}),b=screen.getByRole('group',{name:'Distribuição financeira B'});
 expect(within(a).getByText('Meta fictícia 2')).toBeTruthy();expect(within(b).getByText('Meta fictícia 1')).toBeTruthy();
 expect(within(a).getByText('R$ 50,00')).toBeTruthy();expect(within(b).getByText('R$ 50,00')).toBeTruthy();
 expect(within(a).getByText('Total alocado: R$ 150,00')).toBeTruthy();expect(within(b).getByText('Excesso: R$ 0,00')).toBeTruthy();
 expect(within(b).getByText('Não atingida no horizonte')).toBeTruthy();
 expect(within(b).getByText('Data de atingimento: Não disponível')).toBeTruthy();
 expect(within(b).getByText('Data de atingimento: 30/04/2027')).toBeTruthy();
 const first=screen.getByRole('group',{name:'Diferenças de Meta fictícia 2'}),second=screen.getByRole('group',{name:'Diferenças de Meta fictícia 1'});
 expect(within(first).getAllByText('R$ 600,00')).toHaveLength(2);
 expect(within(first).getByText('Meses antecipados em B (A menos B): 6')).toBeTruthy();
 expect(within(second).getByText(/Não disponível — exige atingimento/)).toBeTruthy();
 expect(within(second).getAllByText(/600,00/)).toHaveLength(2);
 expect(screen.getByText(/não constitui nova certificação formal/)).toBeTruthy();
 expect(screen.getByText('Adaptadores simulados offline/online — não são as distribuições A/B')).toBeTruthy();
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.getByText(/Entre adaptadores: diferença editorial/)).toBeTruthy();
 expect(screen.queryByRole('button',{name:/Gerar/})).toBeNull();
});
it.each(['DELTA_MISMATCH','INVENTED_TIME'] as const)('rejects %s while keeping certified reference clearly separate',async scenario=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectRedistribution();
 api.mockResolvedValueOnce(structuredClone(redistribution[scenario]));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 await screen.findByText('Estado: Rejeitado');
 const online=screen.getAllByRole('article')[1];
 expect(within(online).queryByText(/Efeitos por meta da resposta verificados/)).toBeNull();
 expect(within(online).getByText(/FACT_MISMATCH/)).toBeTruthy();
 expect(screen.getByRole('region',{name:'Distribuições financeiras A/B'})).toBeTruthy();
 expect(screen.queryByText(/Campo explanation: texto editorial/)).toBeNull();
 if(scenario==='INVENTED_TIME')expect(within(online).getByText('Esperado: null')).toBeTruthy();
});
it('offers goal-effect corruptions only for the redistribution fixture and clears them on switches',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 expect(screen.queryByRole('option',{name:'Prazo ausente inventado'})).toBeNull();await selectRedistribution();
 expect(screen.getByRole('option',{name:'Prazo ausente inventado'})).toBeTruthy();
 api.mockReturnValueOnce(new Promise(()=>{}));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 expect(screen.queryByRole('region',{name:'Distribuições financeiras A/B'})).toBeNull();
 expect(screen.queryByRole('option',{name:'Prazo ausente inventado'})).toBeNull();
 expect(screen.getByRole('status')).toBeTruthy();
});

async function selectUnavailable(){
 api.mockResolvedValueOnce(structuredClone(unavailable.VALID));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:unavailable.VALID.fixture_id}});
 await screen.findByText(/Uma meta fictícia tem resultado zero calculado/);
}
it('distinguishes unavailable comparison, real zero and valid adapter responses',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectUnavailable();
 for(const id of ['A','B']){
  const missing=screen.getByRole('group',{name:'Meta fictícia com valor atual ausente — distribuição '+id});
  expect(within(missing).getByText(/Inicial: Indisponível/)).toBeTruthy();
  expect(within(missing).getByText('Aporte mensal informado: R$ 50,00')).toBeTruthy();
  expect(within(missing).getByText('Comparação e efeitos: Indisponível')).toBeTruthy();
  expect(within(missing).getByText(/CURRENT_AMOUNT_MISSING/)).toBeTruthy();
  expect(within(missing).queryByText('R$ 0,00')).toBeNull();
  const zero=screen.getByRole('group',{name:'Meta fictícia com zero calculado — distribuição '+id});
  expect(within(zero).getAllByText('R$ 0,00').length).toBeGreaterThan(0);
  expect(within(zero).getByText('Meses até a meta: Indisponível')).toBeTruthy();
  expect(within(zero).getByText('Inatingível com estas premissas')).toBeTruthy();
  expect(within(screen.getByRole('group',{name:'Distribuição financeira '+id})).getByText('Total alocado: R$ 50,00')).toBeTruthy();
 }
 const missingDifference=screen.getByRole('group',{name:'Diferenças de Meta fictícia com valor atual ausente'});
 expect(within(missingDifference).getByText(/Efeitos por meta: Indisponível/)).toBeTruthy();
 expect(within(missingDifference).queryByText('R$ 0,00')).toBeNull();
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.queryByText('Estado: Rejeitado')).toBeNull();
 expect(screen.queryByRole('button',{name:/Gerar/})).toBeNull();
});
it.each(['NULL_TO_ZERO','INVENTED_TIME','UNSUPPORTED_CLAIM'] as const)('shows %s without publishing invented output',async scenario=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectUnavailable();
 api.mockResolvedValueOnce(structuredClone(unavailable[scenario]));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 await screen.findByText(scenario==='UNSUPPORTED_CLAIM'?'Estado: Sem suporte factual':'Estado: Rejeitado');
 const online=screen.getAllByRole('article')[1];
 expect(within(online).getByText(/Conteúdo não aprovado/)).toBeTruthy();
 expect(within(online).getByText('Evidência do oráculo: '+unavailable.VALID.fixture_id)).toBeTruthy();
 if(scenario!=='UNSUPPORTED_CLAIM')expect(within(online).getByText('Esperado: null')).toBeTruthy();
 if(scenario==='NULL_TO_ZERO')expect(within(online).getByText('Encontrado: 0.00')).toBeTruthy();
 expect(screen.getByRole('region',{name:'Distribuições financeiras A/B'})).toBeTruthy();
 expect(screen.queryByText('A meta indisponível certamente será atingida.')).toBeNull();
 expect(screen.getByText('Estado: Validado')).toBeTruthy();
});
it('offers compatible null scenarios and clears unavailable data on a fixture switch',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 expect(screen.queryByRole('option',{name:'Null monetário transformado em zero'})).toBeNull();await selectUnavailable();
 expect(screen.getByRole('option',{name:'Null monetário transformado em zero'})).toBeTruthy();
 expect(screen.queryByRole('option',{name:/Totais A\/B divergentes/})).toBeNull();
 expect(screen.queryByRole('option',{name:'Distribuições trocadas na resposta'})).toBeNull();
 api.mockReturnValueOnce(new Promise(()=>{}));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 expect(screen.queryByRole('region',{name:'Distribuições financeiras A/B'})).toBeNull();
 expect(screen.queryByRole('option',{name:'Null monetário transformado em zero'})).toBeNull();
 expect(screen.getByRole('status')).toBeTruthy();
});

async function selectRecovery(){
 api.mockResolvedValueOnce(structuredClone(recovery.VALID));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:recovery.VALID.fixture_id}});
 await screen.findByRole('heading',{name:'Recuperação de disponibilidade — antes e depois'});
}
it('shows the supplied fact, before/after, recovered results and remaining nulls separately',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectRecovery();
 const before=within(screen.getByRole('group',{name:'Antes da informação'}));
 const after=within(screen.getByRole('group',{name:'Depois da informação'}));
 expect(before.getByText('Motivo: CURRENT_AMOUNT_MISSING')).toBeTruthy();
 expect(before.getByText('Valor atual: Indisponível')).toBeTruthy();
 expect(after.getByText('Estado do serviço: AVAILABLE')).toBeTruthy();
 expect(after.getAllByText('R$ 610,00')).toHaveLength(2);
 expect(after.getAllByText('2 meses')).toHaveLength(2);
 expect(after.getAllByText('31/12/2026')).toHaveLength(2);
 expect(screen.getByText('current_amount',{exact:true}).parentElement?.textContent).toContain('R$ 10,00');
 expect(screen.getByText(/Não houve recuperação desses campos/)).toBeTruthy();
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.queryByRole('button',{name:/Gerar|Atualizar meta/})).toBeNull();
 expect(api.mock.lastCall?.[0]).toBe('/planning/ai-lab/comparison?fixture='+recovery.VALID.fixture_id);
});
it.each(Object.entries(recovery).filter(([key])=>key!=='VALID'))('rejects recovery scenario %s without publishing the candidate',async(scenario,response)=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectRecovery();
 api.mockResolvedValueOnce(structuredClone(response));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 const bad=response.results.find(row=>row.validation.status!=='VALIDATED')!;
 const reason=bad.validation.diagnostics[0];
 await screen.findByText('Campo: '+reason.field);
 expect(screen.getByText(bad.validation.status==='UNSUPPORTED'?'Estado: Sem suporte factual':'Estado: Rejeitado')).toBeTruthy();
 expect(screen.getByText('Estado: Validado')).toBeTruthy();
 expect(screen.getByText('Evidência do oráculo: '+recovery.VALID.fixture_id)).toBeTruthy();
 expect(screen.getByText('Conteúdo não aprovado e não publicado como explicação válida.')).toBeTruthy();
 expect(within(screen.getByRole('group',{name:'Depois da informação'})).getAllByText('R$ 610,00')).toHaveLength(2);
 expect(screen.queryByText('Todos os prazos foram recuperados com certeza.')).toBeNull();
});
it('discards an obsolete recovery response after rapid fixture changes',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 let resolve!:(value:typeof recovery.VALID)=>void;
 api.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:recovery.VALID.fixture_id}});
 expect(screen.getByRole('status')).toBeTruthy();
 expect(screen.queryByText('OFFLINE_SIMULATED')).toBeNull();
 api.mockResolvedValueOnce(structuredClone(fixture));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 await screen.findByText('OFFLINE_SIMULATED');
 await act(async()=>resolve(structuredClone(recovery.VALID)));
 expect(screen.queryByRole('heading',{name:'Recuperação de disponibilidade — antes e depois'})).toBeNull();
 expect(screen.getAllByText('R$ 100,00')).toHaveLength(2);
});

async function selectPartial(){
 api.mockResolvedValueOnce(structuredClone(partial));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:partial.fixture_id}});
 await screen.findByRole('heading',{name:'Recuperação parcial — antes e depois'});
}
it('shows recovery of one Goal and the separate remaining impediment without inventing an Engine state',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectPartial();
 const before=within(screen.getByRole('group',{name:'Antes da informação'}));
 const after=within(screen.getByRole('group',{name:'Depois da informação'}));
 const remaining=within(screen.getByRole('group',{name:'Impedimento remanescente'}));
 expect(before.getByText('Motivo: CURRENT_AMOUNT_MISSING')).toBeTruthy();
 expect(after.getAllByText('R$ 610,00')).toHaveLength(2);
 expect(after.getByText('Estado do serviço: AVAILABLE')).toBeTruthy();
 expect(remaining.getByText('Antes: UNAVAILABLE · Depois: UNAVAILABLE')).toBeTruthy();
 expect(remaining.getByText('Motivo remanescente: CURRENT_AMOUNT_MISSING')).toBeTruthy();
 expect(remaining.getByText(/Nenhum valor foi preenchido/)).toBeTruthy();
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.getByText(/^Alguns resultados continuam indisponíveis/)).toBeTruthy();
 expect(screen.getByText(/zero calculado preservado; prazo e data continuam/)).toBeTruthy();
 expect(screen.queryByRole('button',{name:/Gerar|Salvar/})).toBeNull();
});
it.each(Object.entries(partialDiagnostics))('presents partial recovery rejection %s using real backend diagnostics',async(scenario,validation)=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectPartial();
 // The full valid reference and each diagnostic are golden outputs of the real service.
 const response={...structuredClone(partial),response_scenario_id:scenario,
  results:partial.results.map((row,index)=>index===0?{...row,validation:{...row.validation,scenario_id:scenario}}:{...row,facts:{},explanation:null,goal_effects:[],recovery:null,validation}),
  differences:[{field:'validation',kind:'VALIDATION_DIFFERENCE',offline:'VALIDATED',online:validation.status}]};
 api.mockResolvedValueOnce(response);
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 const diagnostic=validation.diagnostics[0];await screen.findByText('Campo: '+diagnostic.field);
 expect(screen.getByText(validation.status==='UNSUPPORTED'?'Estado: Sem suporte factual':'Estado: Rejeitado')).toBeTruthy();
 expect(screen.getByText('Estado: Validado')).toBeTruthy();
 expect(screen.getByText('Evidência do oráculo: '+partial.fixture_id)).toBeTruthy();
 expect(within(screen.getByRole('group',{name:'Impedimento remanescente'})).getByText('Motivo remanescente: CURRENT_AMOUNT_MISSING')).toBeTruthy();
 expect(screen.queryByText('Todos os prazos foram recuperados com certeza.')).toBeNull();
});
it('clears partial recovery on a fixture switch and ignores its late response',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectPartial();
 let resolve!:(value:typeof partial)=>void;
 api.mockReturnValueOnce(new Promise(r=>{resolve=r;}));fireEvent.click(screen.getByRole('button',{name:'Atualizar comparação'}));
 expect(screen.queryByRole('group',{name:'Impedimento remanescente'})).toBeNull();
 expect(screen.getByRole('status')).toBeTruthy();
 api.mockResolvedValueOnce(structuredClone(fixture));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 await screen.findByText('OFFLINE_SIMULATED');await act(async()=>resolve(structuredClone(partial)));
 expect(screen.queryByRole('heading',{name:'Recuperação parcial — antes e depois'})).toBeNull();
 expect(screen.getAllByText('R$ 100,00')).toHaveLength(2);
});

async function selectBlocker(){
 api.mockResolvedValueOnce(structuredClone(blocker));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:blocker.fixture_id}});
 await screen.findByRole('heading',{name:'Transição do impedimento prioritário'});
}
it('shows the same unavailable Goal with a changed priority reason and no financial recovery',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBlocker();
 const before=within(screen.getByRole('group',{name:'Antes do impedimento prioritário'}));
 const after=within(screen.getByRole('group',{name:'Depois do impedimento prioritário'}));
 expect(before.getByText('Motivo prioritário: TARGET_MISSING')).toBeTruthy();
 expect(after.getByText('Motivo prioritário: CURRENT_AMOUNT_MISSING')).toBeTruthy();
 expect(before.getByText('Estado do serviço: UNAVAILABLE')).toBeTruthy();
 expect(after.getByText('Estado do serviço: UNAVAILABLE')).toBeTruthy();
 expect(before.getAllByText('Indisponível')).toHaveLength(4);
 expect(after.getAllByText('Indisponível')).toHaveLength(3);
 expect(after.getByText('R$ 100,00')).toBeTruthy();
 expect(screen.getByText('target_amount',{exact:true}).parentElement?.textContent).toContain('R$ 100,00');
 expect(screen.getByText(/não surgiu um novo impedimento/)).toBeTruthy();
 expect(screen.queryByRole('heading',{name:'Depois — Disponível'})).toBeNull();
 expect(screen.queryByText('R$ 610,00')).toBeNull();
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.queryByRole('button',{name:/Gerar|Salvar/})).toBeNull();
});
it.each(Object.entries(blockerDiagnostics))('shows blocker transition diagnostic %s without accepting bad content',async(scenario,validation)=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBlocker();
 const response={...structuredClone(blocker),response_scenario_id:scenario,
  results:blocker.results.map((row,index)=>index===0?{...row,validation:{...row.validation,scenario_id:scenario}}:{...row,facts:{},explanation:null,goal_effects:[],recovery:null,validation}),
  differences:[{field:'validation',kind:'VALIDATION_DIFFERENCE',offline:'VALIDATED',online:validation.status}]};
 api.mockResolvedValueOnce(response);
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:scenario}});
 const reason=validation.diagnostics[0];await screen.findByText('Campo: '+reason.field);
 expect(screen.getByText(validation.status==='UNSUPPORTED'?'Estado: Sem suporte factual':'Estado: Rejeitado')).toBeTruthy();
 expect(screen.getByText('Estado: Validado')).toBeTruthy();
 expect(screen.getByText('Evidência do oráculo: '+blocker.fixture_id)).toBeTruthy();
 expect(within(screen.getByRole('group',{name:'Depois do impedimento prioritário'})).getByText('Motivo prioritário: CURRENT_AMOUNT_MISSING')).toBeTruthy();
 expect(screen.queryByText('Todos os prazos foram recuperados com certeza.')).toBeNull();
});
it('clears blocker results during rapid changes and ignores a late response',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');await selectBlocker();
 let resolve!:(value:typeof blocker)=>void;
 api.mockReturnValueOnce(new Promise(r=>{resolve=r;}));fireEvent.click(screen.getByRole('button',{name:'Atualizar comparação'}));
 expect(screen.getByRole('status')).toBeTruthy();expect(screen.queryByRole('group',{name:'Depois do impedimento prioritário'})).toBeNull();
 api.mockResolvedValueOnce(structuredClone(fixture));
 fireEvent.change(screen.getByLabelText('Fixture de comparação'),{target:{value:fixture.fixture_id}});
 await screen.findByText('OFFLINE_SIMULATED');await act(async()=>resolve(structuredClone(blocker)));
 expect(screen.queryByRole('heading',{name:'Transição do impedimento prioritário'})).toBeNull();
 expect(screen.getAllByText('R$ 100,00')).toHaveLength(2);
});

it('walks through eight existing capabilities using one selector',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 const responses=[fixture,diagnosticsFixtures.FINANCIAL_MISMATCH,budgetFixtures.VALID,redistribution.VALID,unavailable.VALID,recovery.VALID,partial,blocker];
 for(let index=1;index<responses.length;index++){
  api.mockResolvedValueOnce(structuredClone(responses[index]));
  fireEvent.change(screen.getByLabelText('Roteiro da demonstração'),{target:{value:String(index)}});
  await screen.findByText('OFFLINE_SIMULATED');
  expect((screen.getByLabelText('Fixture de comparação') as HTMLSelectElement).value).toBe(responses[index].fixture_id);
  expect((screen.getByLabelText('Cenário de resposta simulada') as HTMLSelectElement).value).toBe(responses[index].response_scenario_id);
 }
 api.mockResolvedValueOnce(structuredClone(fixture));
 fireEvent.change(screen.getByLabelText('Roteiro da demonstração'),{target:{value:'0'}});
 await screen.findByText('OFFLINE_SIMULATED');expect(screen.getAllByText('R$ 100,00')).toHaveLength(2);
});
it('marks manual unsupported scenarios as free exploration and explains the states',async()=>{
 render(<SimulatedComparison />);await screen.findByText('OFFLINE_SIMULATED');
 api.mockResolvedValueOnce(structuredClone(diagnosticsFixtures.UNSUPPORTED_CLAIM));
 fireEvent.change(screen.getByLabelText('Cenário de resposta simulada'),{target:{value:'UNSUPPORTED_CLAIM'}});
 await screen.findByText('Estado: Sem suporte factual');
 expect((screen.getByLabelText('Roteiro da demonstração') as HTMLSelectElement).value).toBe('-1');
 expect(screen.getByText(/Um excesso divulgado corretamente é permitido/)).toBeTruthy();
});
