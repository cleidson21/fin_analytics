# FinAnalytics V3 — Data Hub 04.1: Motor Governado de Propostas de Reconciliação

**Data:** 2026-12-31

**Baseline:** `develop` em `413dddb` (`Checkpoint 03C VERIFIED`, `Certificação Pierre VERIFIED`, schema operacional `f2c8d4a1b905`, `DATA_HUB_CONFIRMATION_ENABLED=false`).

**Preservação:** Todas as melhorias do Smart Import 01 (incluindo as correções independentes do Codex no Checkpoint 03C) foram preservadas integralmente. Nenhuma frente do Codex (Open Finance 03), migration, gate operacional, certificado, `.env` ou serviço (`3000`/`8080`) foi alterado.

---

## 1. Resumo da Entrega

O **Data Hub 04.1** implementa o motor governado, determinístico e **estritamente somente leitura** de propostas de reconciliação multiorigem (`Pierre × OFX/CSV`), com endpoint FastAPI dedicado e interface de revisão automatizada por padrão integrada ao Smart Import (`/governance/imports/universal`).

### Garantias de Governança e Isolamento
- **Zero escrita financeira:** `financial_writes = 0`, `financial_effects = null`, `certified_balance_delta = null`, `budget_delta = null`, `health_delta = null`.
- **Ledger certificado intocado:** nenhuma proposta altera `transactions`/`accounts` do Pierre nem os motores de saldo, orçamento, Health ou IA.
- **Identidade composta e proveniência preservadas:** namespaces separados (`PIERRE`, `OFX`, `CSV`, `PLUGGY`); mesmo `FITID` em contas distintas nunca colide; coincidências entre provedores distintos nunca são promovidas a duplicatas exatas automáticas.
- **Semântica de relacionamentos:** transferências (`TRANSFER_PAIR_CANDIDATE`), pagamentos de fatura de cartão (`CARD_SETTLEMENT_CANDIDATE`) e estornos (`REVERSAL_PAIR_CANDIDATE`) são modelados como propostas de relacionamento, **nunca** como deduplicação.
- **Precisão `Decimal`:** todos os cálculos e comparações monetárias preservam `Decimal` exato.

---

## 2. Arquitetura Implementada

### 2.1 Motor Determinístico (`backend/domains/data_hub/reconciliation_engine.py`)
- **`generate_reconciliation_proposals(observations, coverages)`:**
  - Agrupamento por identidade composta na mesma fonte: `SAME_SOURCE_REPEAT`, `SOURCE_STATUS_TRANSITION_REVIEW` (`PENDING → POSTED`) e `IDENTITY_DIVERGENCE`.
  - Bloqueio determinístico por `(owner_id, canonical_account_id, currency, occurred_on)` evitando produto cartesiano: `PROBABLE_DUPLICATE` e `AMOUNT_DIVERGENCE_CANDIDATE`.
  - Índice relacional por `(owner_id, currency, occurred_on, -amount)` entre contas distintas: `TRANSFER_PAIR_CANDIDATE` e `CARD_SETTLEMENT_CANDIDATE`.
  - Detecção de estornos na mesma conta em janela de 0 a 14 dias: `REVERSAL_PAIR_CANDIDATE` (mantendo operação e estorno distintos).
  - Cobertura honesta por fonte e período: `SOURCE_GAP_CANDIDATE` somente quando outra fonte possui cobertura completa comprovada no recorte; caso contrário, `UNMATCHED_COVERAGE_UNVERIFIED`.
  - Sinalização explícita de ambiguidade 1:N (`MULTIPLE_CANDIDATES`, sem escolha automática de par).
  - **Triagem automatizada por padrão:** cada proposta recebe `requires_human_review`, `review_priority` (`HIGH` | `MEDIUM` | `INFO`) e `automation_state`.
- **`build_owner_reconciliation_proposals(db, ...)`:**
  - Leitura isolada por titular combinando ledger certificado Pierre (`accounts`/`transactions`), `data_hub_observed_entries` e, opcionalmente, uma execução em staging (`run_id`) pertencente ao mesmo titular (permitindo comparar arquivos OFX/CSV contra o Pierre mesmo com `DATA_HUB_CONFIRMATION_ENABLED=false`).
  - Calcula `source_coverage` por `(source_namespace, canonical_account_id, currency)` com intervalo efetivo e contagem de lançamentos.

### 2.2 Endpoint FastAPI (`backend/api/routers/data_hub.py`)
- `GET /api/v1/governance/data-hub/reconciliation/proposals`
  - Parâmetros: `canonical_account_id`, `month` (`YYYY-MM`), `run_id`, `only_ambiguous` (boolean), `kind`, `limit` (`1..500`), `offset` (`>= 0`).
  - Isolamento por titular via `resolve_data_hub_owner` (`404` para `run_id` ou conta de terceiros, `422` para competência ou paginação inválida).
  - Contrato de resposta: `DATA_HUB_04_RECONCILIATION_PROPOSALS.v1`.

### 2.3 Interface de Revisão Integrada ao Smart Import
- Novo componente [DataHubReconciliationPanel.tsx](../../frontend/src/app/governance/imports/universal/DataHubReconciliationPanel.tsx) integrado à nova aba **Reconciliação** em [page.tsx](../../frontend/src/app/governance/imports/universal/page.tsx) (e atalho direto `"Ver propostas de reconciliação"` ao carregar uma execução em staging).
- **Automatizada por padrão:** abre filtrada em **Apenas ambiguidades** (`only_ambiguous=true`), com alternância imediata para **Todas as propostas**, KPIs executivos (`Requerem revisão`, `Triadas automaticamente`, `Fontes comparadas`, `Impacto no ledger: 0 escritas`), faixa de cobertura por fonte/período e cards comparativos lado a lado (Pierre × OFX/CSV).

---

## 3. Validação Executada

| Suíte / Ferramenta | Alvo | Resultado |
| --- | --- | --- |
| Pytest (motor + FastAPI em cadeia Alembic oficial `f2c8d4a1b905` + regressão 01.3) | `tests/unit/test_data_hub_04_1_reconciliation.py` + `tests/unit/test_data_hub_01_3_official_chain.py` | **15/15 aprovados** |
| Vitest (Smart Import 01 + página universal) | `src/lib/smartImportDetector.test.ts` + `src/app/governance/imports/universal/page.test.tsx` | **14/14 aprovados** |
| ESLint + TypeScript (`npx tsc --noEmit`) | `page.tsx`, `DataHubReconciliationPanel.tsx` | **0 erros / 0 warnings** |
| Playwright E2E isolado (`synthetic-api.mjs` + porta 3100) | `node e2e/run.mjs data-hub-01.spec.ts` (4 jornadas, incluindo aba Reconciliação) | **4/4 aprovados** (0 page/hydration errors, 0 horizontal overflow em 1366×768 e 390×844) |
| Higiene Git | `git diff --check` | **0 problemas** (sem commit/push) |

### Capturas Visuais (Artefatos da Sessão)
- Desktop claro (`1366×768`): `captures/data-hub-04-1/data-hub-04-1-reconciliation-light-1366x768.png`
- Desktop escuro (`1366×768`): `captures/data-hub-04-1/data-hub-04-1-reconciliation-dark-1366x768.png`
- Mobile escuro (`390×844`): `captures/data-hub-04-1/data-hub-04-1-reconciliation-dark-390x844.png`

---

## 4. Arquivos Criados / Alterados

- `backend/domains/data_hub/reconciliation_engine.py` (novo — motor governado somente leitura)
- `backend/api/routers/data_hub.py` (novo endpoint `GET /reconciliation/proposals`)
- `tests/unit/test_data_hub_04_1_reconciliation.py` (novo — testes unitários adversariais e integração FastAPI na cadeia oficial `f2c8d4a1b905`)
- `frontend/src/app/governance/imports/universal/DataHubReconciliationPanel.tsx` (novo — painel de revisão automatizado por padrão)
- `frontend/src/app/governance/imports/universal/page.tsx` (integração da aba `Reconciliação` e atalho a partir do staging)
- `frontend/e2e/data-hub-01.spec.ts` e `frontend/e2e/synthetic-api.mjs` (4ª jornada E2E + mock sintético do contrato 04.1)
- `project/wealth-intelligence/DATA_HUB_04_1_REPORT.md` (este relatório)
