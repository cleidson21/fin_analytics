// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
vi.hoisted(()=>vi.stubEnv('NEXT_PUBLIC_API_URL','http://localhost/api/v1'));
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { APIRequestError } from '@/lib/api';
import fixture from './comparisonFixture.json';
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
