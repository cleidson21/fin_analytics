# FINANALYTICS V3 — DATA HUB 02 REPORT
## Cache Persistente Governado, Inteligência de Fontes e Resiliência de Mercado

**Data:** 21/12/2026
**Baseline Git:** `develop` / `origin/develop` (`f9ba7827a7f4ab83fb5f2b2d71e78264e1e9071b`)
**Schema operacional preservado:** `e4b6a2c9d713` (zero migrations Alembic criadas/aplicadas; zero alteração em Data Hub 01, R5 ou banco operacional)
**Estado:** `DATA HUB 02 IMPLEMENTADO E VALIDADO EM SQLITE DESCARTÁVEL E AMBIENTE SINTÉTICO`

---

## 1. Arquitetura e evolução sobre `MarketDataService`

O **Data Hub 02** evolui a prova de conceito `lab_rnd02_cache.py` em uma camada dedicada e plugável atrás do `MarketDataService` existente, preservando integralmente os Engines financeiros, a revisão `e4b6a2c9d713`, os arquivos do **Data Hub 01** sob revisão do Codex e os gates da fase **R5**.

```
Chamador / Rota Market V1
  -> MarketDataService (existente; compatível 100% com cache_store=None)
       -> GovernedMarketCacheStore (SQLite WAL dedicado, testado em arquivo descartável)
            1. Validação semântica (8 categorias P2; RECEIVED_PAYMENT e CERTIFIED_WEALTH -> BLOCKED)
            2. Chave composta canônica (source, contract_version, instrument, field, period, adjustment, category)
            3. Direitos de retenção por provedor (BCB/CVM -> persistência autorizada; BRAPI -> memória; YFINANCE -> proibida)
            4. Single-flight por chave (deduplicação concorrente)
            5. Orçamento atômico BEGIN IMMEDIATE + circuit breaker + Retry-After + backoff com jitter + 304 incremental
  -> GET /api/v1/market/integrations/health (somente leitura, zero I/O externo)
  -> IntegrationHealthSummary (detalhado em Configurações; compacto expansível em Investimentos, Alocação, Monitor e Central)
```

### Módulos criados e integrados

| Camada | Arquivo | Responsabilidade |
|---|---|---|
| Cache persistente governado | `backend/application/services/market_cache_store.py` | `GovernedMarketCacheStore`, `MarketCacheKey`, `MarketSemanticCategory`, `AdjustmentMode`, `CacheReadState`, `RetentionRightsState`, `CATEGORY_FRESHNESS_POLICIES`, `DEFAULT_SOURCE_RETENTION_POLICIES`, `ProviderObservation` (validação estrita de `Decimal`), `parse_retry_after_seconds`, invalidação por `contract_version`, 304 incremental, single-flight e circuit breaker. |
| Coordenação de mercado | `backend/application/services/market_data_service.py` | Aceita `cache_store: GovernedMarketCacheStore \| None = None`, adiciona `fetch_governed_public_observation(...)` e `get_integration_health(bcb_series=...)` distinguindo contadores locais vs. franquia oficial. |
| Endpoint somente leitura | `backend/api/routers/market.py` | `GET /api/v1/market/integrations/health` autenticado via JWT + `SingleTenantUserScopeGuard`, lendo apenas snapshots locais BCB e diagnósticos em processo (zero chamadas externas). |
| Componente de UI | `frontend/src/components/ui/IntegrationHealthSummary.tsx` | Variantes `detailed` (Configurações) e `compact` expansível (Investimentos, Alocação, Monitor e Central de Inteligência), com `ContextualHelp`, microcopy pt-BR e separação clara entre quota local e franquia do fornecedor. |
| Integração frontend | `frontend/src/app/settings/page.tsx`, `wealth/page.tsx`, `wealth/allocation/page.tsx`, `wealth/monitor/page.tsx`, `wealth-intelligence/insights/page.tsx` | Exposição discreta e coerente da recência, disponibilidade, cobertura, política de retenção, impedimentos e ação manual permitida. |
| Testes e E2E | `tests/unit/test_data_hub_02_market_cache.py`, `IntegrationHealthSummary.test.tsx`, `frontend/e2e/data-hub-02.spec.ts` | Cobertura completa de separação semântica, direitos, concorrência, resiliência, endpoint FastAPI e validação visual light/dark/mobile. |

---

## 2. Política de cache, frescor e direitos por fonte (P1 & P2)

### Separação semântica obrigatória (`MarketSemanticCategory`)

| Categoria semântica | Ajustes admitidos | TTL padrão | Max Stale | Cache público permitido? | Regra estrita |
|---|---|---|---|---|---|
| `NOMINAL_QUOTE` | `NOMINAL` | 15 min | 60 min | Sim (conforme fonte) | Nunca colide nem cai em fallback para `ADJUSTED_QUOTE`. |
| `ADJUSTED_QUOTE` | `ADJUSTED`, `TOTAL_RETURN` | 60 min | 24 h | Sim (conforme fonte) | Nunca colide nem cai em fallback para `NOMINAL_QUOTE`. |
| `CORPORATE_EVENT` | `NA` | 6 h | 48 h | Sim | Evento corporativo oficial (ex.: CVM IPE/FCA). |
| `ANNOUNCED_DIVIDEND` | `NA` | 6 h | 48 h | Sim | Provento anunciado — **nunca** equivale a pagamento recebido. |
| `MACRO_INDICATOR` | `NA` | 6 h | 72 h | Sim | Séries oficiais BCB/SGS (REST/JSON preservado; sem migração OData). |
| `MARKET_OBSERVATION` | `NOMINAL`, `ADJUSTED`, `NA` | 30 min | 6 h | Sim (conforme fonte) | Observação pública — nunca promove valor a patrimônio certificado. |
| `RECEIVED_PAYMENT` | `NA` | — | — | **BLOQUEADO (`BLOCKED`)** | Proventos recebidos dependem de evidência patrimonial governada. |
| `CERTIFIED_WEALTH` | `NA` | — | — | **BLOQUEADO (`BLOCKED`)** | Valor patrimonial certificado nunca pode vir de observação pública. |

### Direitos de retenção por fonte (`DEFAULT_SOURCE_RETENTION_POLICIES`)

| Fonte | Estado de direitos | Persistência em SQLite | Limite local preventivo | Limitações e transparência |
|---|---|---|---|---|
| **Banco Central (SGS)** | `AUTHORIZED_PUBLIC_OFFICIAL` | **Autorizada** (até 30 dias) | 60 req / 1h | API pública REST/JSON sem cabeçalho de franquia; atribuição obrigatória; sem migração para OData nesta etapa. |
| **CVM Dados Abertos** | `AUTHORIZED_PUBLIC_OFFICIAL` | **Autorizada** (até 30 dias) | 30 req / 1h | Datasets oficiais DFP/IPE/FCA sob demanda; atribuição obrigatória. |
| **brapi.dev (B3)** | `PENDING_TERMS_VERIFICATION` | **Bloqueada (somente memória)** | 12 req / 24h | Termos vedam espelhamento/redistribuição; retenção persistente permanece desativada até confirmação formal do plano vigente; saldo oficial exibido somente quando retornado nos cabeçalhos do fornecedor. |
| **Yahoo Finance** | `PROHIBITED_BY_POLICY` | **Proibida (somente memória)** | 20 req / 1h | Uso estritamente auxiliar/legado; nunca utilizado como autoridade financeira nem fallback automático entre categorias. |

---

## 3. Resultados dos benchmarks sintéticos (P4)

> **Aviso metodológico obrigatório:** Os números abaixo foram obtidos em **SQLite descartável** com **provedores simulados** (latência artificial de ~25 ms por chamada upstream, zero credenciais ou requisições reais). **Estes resultados comprovam comportamento determinístico de cache, concorrência e resiliência, mas não devem ser extrapolados como SLA operacional.**

| Cenário sintético | Resultado mensurado | Verificação de invariante |
|---|---|---|
| **Redução de chamadas e latência** (100 leituras sobre 5 séries) | **100 → 5 chamadas (-95,0%)** · Hit rate **95,0%** · `p50` **25,546 ms → 0,062 ms** · `p95` **26,026 ms → 0,601 ms** | Preservação exata de `Decimal("14.75001234")` confirmada em 100/100 leituras. |
| **Persistência entre reinícios** (fechamento e reabertura do SQLite) | **5/5 chaves `FRESH`** após reabertura · **0 chamadas upstream** | Somente fontes com `persist_allowed=True` (`BCB_SGS`, `CVM_OPEN_DATA`) gravadas em disco; `BRAPI`/`YFINANCE` = **0 linhas** em SQLite. |
| **Concorrência single-flight** (32 threads simultâneas na mesma chave) | **1 chamada upstream** · **31 cache hits** · **0 atualizações duplicadas** | `Decimal("10.654321")` preservado em todas as 32 respostas. |
| **Timeout + retry budget + backoff com jitter** | Recuperação `FRESH` na **3ª tentativa** (`retries_used=2`) · atrasos `[0,0662s, 0,1075s]` | Quota local contabilizou exatamente as 3 tentativas executadas. |
| **HTTP 429 + `Retry-After` + circuit breaker + `STALE`** | Leitura estrita (`allow_stale=False`) → `UNAVAILABLE`; leitura tolerante (`allow_stale=True`) → `STALE` (`"14.75"`) · `circuit=OPEN` · **1 chamada upstream** | Zero retry imediato sob 429; `provider_reported_remaining=0` preservado sem misturar com contador local; após `max_stale_seconds` retorna `UNAVAILABLE`. |
| **Falha de autorização HTTP 403** | Estado `BLOCKED` (`FORBIDDEN`) · **1 chamada upstream** · **0 vazamento de `STALE`** · **0 linhas persistidas** | Zero retry, zero fallback para dado antigo e zero fallback entre provedores. |

---

## 4. Superfícies frontend integradas (P3)

1. **Configurações (`/settings?tab=integrations`)** — card detalhado `Saúde, frescor e retenção das integrações de mercado`: resumo por estado (`Atualizadas`, `Defasadas`, `Sob demanda`, `Indisp. / Bloq.`), última atualização real ou `Sem aquisição registrada`, quota local vs. `Não informada pelo fornecedor`, badges de direitos de retenção, categorias semânticas, impedimentos explícitos e ações manuais permitidas (com botão de recarga somente local).
2. **Investimentos (`/wealth`)** — faixa compacta expansível (`BCB`, `CVM`, `brapi`) no rodapé da visão geral.
3. **Alocação (`/wealth/allocation`)** — faixa compacta expansível `Recência das fontes de mercado` mantendo a separação entre composição informada e cenários declarados.
4. **Monitor (`/wealth/monitor`)** — faixa compacta expansível `Saúde das fontes monitoradas` (`BCB`, `brapi`).
5. **Central de Inteligência (`/wealth-intelligence/insights`)** — faixa compacta expansível `Saúde das fontes públicas` alinhada aos metadados determinísticos.

---

## 5. Validação executada (P5)

| Camada | Comando / Escopo | Resultado |
|---|---|---|
| **Python — Market + Data Hub 02** | `pytest tests/unit/*market*.py` (incl. 11 novos testes Data Hub 02) | **49 passed**, 0 failed |
| **Python — Preservação R5** | `pytest test_r5_9_1_operational_timeout.py test_r5_8_context_compaction.py test_data_hub_02_market_cache.py` | **18 passed**, 0 failed |
| **Python — Sintaxe** | `py_compile` nos 4 arquivos Python criados/editados | **OK (exit 0)** |
| **TypeScript** | `npx tsc --noEmit` | **0 erros** |
| **ESLint** | `npx eslint` nos 8 arquivos TS/TSX alterados/criados | **0 erros / 0 warnings** |
| **Vitest** | 5 suítes afetadas (`IntegrationHealthSummary`, `settings`, `allocation`, `monitor`, `insights`) | **5 arquivos, 15/15 testes aprovados** |
| **Playwright E2E (isolado 3100/38080)** | `e2e/data-hub-02.spec.ts` + `e2e/r5-2-local-ai-readiness.spec.ts` (desktop claro/escuro 1366×768 e mobile 390×844) | **5/5 aprovados**, 0 erros de hidratação/console, overflow ≤ 2px |
| **Next.js Build** | `npm run build` (em `.next`, sem afetar `.next-dev-local` na porta 3000) | **OK (exit 0 · 48/48 rotas geradas em 2,3s)** |
| **Higiene Git** | `git diff --check` + conferência de working tree | **Limpo**; arquivos Data Hub 01 e Codex preservados intactos; sem commit/push |

---

## 6. Requisitos para provisionamento futuro em produção (pendente de autorização)

1. **Armazenamento SQLite dedicado e separado do banco financeiro:** provisionar diretório privado próprio (fora do banco financeiro principal e do SQLite de auditoria de IA R5) somente mediante autorização explícita e coordenação operacional com o Codex.
2. **Ligação do `GovernedMarketCacheStore` no bootstrap operacional:** manter `market_data_service` em modo `PROCESS_MEMORY_BOUNDED` até o provisionamento autorizado do caminho dedicado, backup/rotação e revisão de ACL Windows.
3. **Verificação formal de termos da `brapi.dev`:** antes de alterar `BRAPI.persist_allowed` de `False` para `True`, confirmar formalmente a cláusula de cache/retenção do plano contratado; `YFINANCE` deve permanecer `PROHIBITED_BY_POLICY`.
4. **Cabeçalhos de franquia oficiais:** propagar `X-RateLimit-Remaining`/`Reset` (quando efetivamente fornecidos pela API upstream) para `ProviderObservation.provider_remaining/limit/reset_at` sem jamais sintetizar saldo oficial a partir de contadores locais.
