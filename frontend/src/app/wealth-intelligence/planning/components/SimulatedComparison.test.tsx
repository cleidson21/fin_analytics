// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
vi.hoisted(()=>vi.stubEnv('NEXT_PUBLIC_API_URL','http://localhost/api/v1'));
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { APIRequestError } from '@/lib/api';
import fixture from './comparisonFixture.json';
import diagnosticsFixtures from './comparisonDiagnosticsFixture.json';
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
 fireEvent.change(screen.getByRole('combobox'),{target:{value:scenario}});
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
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'MISSING_FIELD'}});
 expect(screen.getByRole('status').textContent).toContain('Carregando');
 expect(screen.queryByText('Estado: Validado')).toBeNull();
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'VALID'}});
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
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'VALID'}});
 expect(screen.getAllByText('Estado: Validado')).toHaveLength(2);
 expect(screen.queryByRole('status')).toBeNull();expect(api).toHaveBeenCalledTimes(1);
});
