# FINANALYTICS V3 — DATA HUB 01.2.1 REPORT
## Conclusão Full-Stack da Importação Universal Governada (Homologação Sintética)

**Data:** 21/12/2026
**Baseline Git:** `develop` / `origin/develop` (`f9ba7827a7f4ab83fb5f2b2d71e78264e1e9071b`)
**Schema operacional preservado:** `e4b6a2c9d713` (a nova migration linear `f2c8d4a1b905` foi validada exclusivamente em **SQLite descartável** e **não foi aplicada** ao banco operacional)
**Gate operacional de confirmação:** `DATA_HUB_CONFIRMATION_ENABLED=false` (padrão fechado — `403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED` no ambiente operacional)
**Arquivos concorrentes do Codex (Data Hub 02 — cache de mercado):** 100% preservados sem modificação.

---

## 1. Matriz GO / NO-GO

| Frente / Decisão | Veredito | Fundamento e pré-requisitos |
|---|---|---|
| **Parser e prévia (OFX XML, OFX SGML, CSV versionado)** | **GO (sintético e prévia)** | Correção P0 do Codex (`STMTTRN` fora de `BANKTRANLIST` / lista destacada de `STMTRS`) integralmente preservada; **31/31** testes originais + independentes aprovados; zero gravações financeiras na prévia. |
| **Persistência governada, decisões e confirmação (SQLite descartável)** | **GO (homologação sintética)** | Vínculo revogável dedicado, staging imutável, decisões append-only, confirmação atômica `BEGIN IMMEDIATE`, idempotência sob concorrência/perda HTTP, detecção de ledger obsoleto (`409`), revogação imediata (`403`), rollback integral em falha intermediária e bloqueio de escrita por outro titular (`403`) comprovados. |
| **Ativação da confirmação no ambiente operacional real** | **NO-GO até janela OPS autorizada** | Requer revisão final independente do Codex, aplicação controlada da migration linear `f2c8d4a1b905` em janela OPS com backup prévio do banco financeiro e ativação explícita de `DATA_HUB_CONFIRMATION_ENABLED=true` apenas após decisão do titular. |

---

## 2. Arquitetura Implementada (P0, P1 e P2)

### Backend — Persistência, Autorização Dedicada e Confirmação Atômica

1. **Migration linear descartável (`e4b6a2c9d713` → `f2c8d4a1b905`):** [f2c8d4a1b905_data_hub_governed_confirmation.py](../../backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py) — único head Alembic confirmado (`f2c8d4a1b905 (head)`), testada com `upgrade()` + `downgrade()` em SQLite descartável e guarda contra perda de dados em `downgrade()`.
2. **Modelos persistentes isolados:** [models.py](../../backend/domains/data_hub/models.py) — 5 tabelas dedicadas sem alterar `transactions` nem políticas Pierre/MyProfit:
   - `data_hub_account_links`: vínculo revogável `(owner_id, installation_id, canonical_account_id, source_namespace, institution_code, external_account_id, currency_code, capabilities_json, ownership_evidence_kind, valid_until, state, revision)` com índice parcial único de vínculo ativo por conta externa. Independente de certificados Pierre e Wealth D3.
   - `data_hub_staging_runs` + `data_hub_staged_entries`: staging imutável separado de `transactions`, com checksum documental SHA-256, `revision`, snapshot de autorização, `confirmation_idempotency_key` único por titular e `confirmation_result_json` para replay idempotente após perda de resposta HTTP.
   - `data_hub_decision_events`: trilha append-only (`run_revision`, `preview_digest`, `row_fingerprint`, `action`, `reason`, `actor_id`, `decided_at`).
   - `data_hub_confirmation_evidence`: ponte de evidência ligando cada linha admitida em `transactions` à sua identidade composta `(owner_id, source_namespace, institution_code, external_account_id, fitid)` e valor `Decimal` exato em texto.
3. **Motor de confirmação governada:** [confirmation_service.py](../../backend/domains/data_hub/confirmation_service.py):
   - Regras de decisão: `EXACT_DUPLICATE` (mesmo namespace) é no-op/ignorável; `PROBABLE_DUPLICATE` exige decisão explícita (`ADMIT_NEW`, `KEEP_EXISTING` ou `SKIP_SOURCE`); divergências (`AMOUNT`/`DATE`/`IDENTITY`) exigem `KEEP_EXISTING` ou `SKIP_SOURCE` e bloqueiam sobrescrita (`422 DATA_HUB_DIVERGENCE_OVERWRITE_FORBIDDEN`); linhas inválidas, moeda incompatível, conta não vinculada ou precisão além de `Numeric(12,2)` bloqueiam admissão (`422`).
   - Execução atômica sob `BEGIN IMMEDIATE`: revalida gate operacional (`403`), titularidade (`403`), idempotência (`200 replay` / `409`), revisão (`409`), vínculo ativo/validade/revogação/capability `data_hub.confirm` (`403`), `preview_digest` recomputado contra o baseline atual do ledger (`409 DATA_HUB_PREVIEW_STALE`) e grava todas as transações + evidências atomicamente (rollback integral em erro intermediário).
   - Isolamento em `transactions`: `provider = "DATA_HUB_OFX"` / `"DATA_HUB_CSV"` e `external_id = "{inst}|{acct}|{fitid}"` (com `fitid` bruto em `provider_metadata`), impedindo colisões com Pierre/MyProfit ou entre contas distintas com mesmo FITID.
4. **API FastAPI:** [data_hub.py](../../backend/api/routers/data_hub.py) — preserva 100% das rotas de prévia stateless (`/capabilities`, `/inspect-csv`, `/preview`, `/confirm` → `403`) e adiciona `/links`, `/links/{id}/revoke`, `/runs`, `/runs/{id}/preview`, `/runs/{id}/decisions` e `/runs/{id}/confirm` (protegidas por `DataHubMultipartLimitMiddleware`, `ensure_data_hub_schema` → `503 DATA_HUB_SCHEMA_PENDING` quando sem migration, e `get_data_hub_confirmation_enabled` → `False` / `403` no ambiente operacional).

### Frontend — Experiência Completa em `/governance/imports/universal`

- [DataHubGovernancePanels.tsx](../../frontend/src/app/governance/imports/universal/DataHubGovernancePanels.tsx) e [universal/page.tsx](../../frontend/src/app/governance/imports/universal/page.tsx):
  - Três abas claras: **Prévia e revisão**, **Vínculos autorizados** e **Histórico de execuções**.
  - Filtros para **Todos**, **Divergências / Revisão**, **Duplicidades** e **Novos**, mais listagem explícita de **Linhas inválidas**.
  - Comparação lado a lado **Anterior × Importado** em cada conflito, resolução explícita por linha com motivo auditável obrigatório (nunca oferecendo `Admitir novo` em divergências), histórico append-only de decisões, resumo de efeitos antes da confirmação, indicação `Confirmado no ledger` nos lançamentos admitidos e botão de confirmação estritamente bloqueado quando o gate de servidor está fechado (`Confirmação bloqueada pelo servidor`).

---

## 3. Arquivos Criados e Alterados

| Arquivo | Ação | Finalidade |
|---|---|---|
| `backend/domains/data_hub/contracts.py` | Alterado | Novos códigos de erro sanitizados 01.2.1 e enum `DecisionAction`. |
| `backend/domains/data_hub/models.py` | Criado | Modelos SQLAlchemy das 5 tabelas Data Hub. |
| `backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py` | Criado | Migration Alembic linear posterior a `e4b6a2c9d713` (somente SQLite descartável). |
| `backend/domains/data_hub/authorization.py` | Alterado | Gate operacional default-closed `is_data_hub_confirmation_runtime_enabled()`. |
| `backend/domains/data_hub/preview_engine.py` | Alterado | Normalização `DATA_HUB_OFX`/`DATA_HUB_CSV`, leitura de `fitid` em `provider_metadata` e vínculo de `link_snapshot` no `preview_digest`. |
| `backend/domains/data_hub/confirmation_service.py` | Criado | Vínculos revogáveis, staging imutável, decisões append-only e confirmação atômica idempotente. |
| `backend/api/routers/data_hub.py` | Alterado | Rotas `/links`, `/runs`, `/preview`, `/decisions` e `/confirm` com gate fechado por padrão. |
| `tests/unit/test_data_hub_01_2_1_governed_confirmation.py` | Criado | Homologação integrada completa em SQLite descartável (migration, OFX XML/SGML/CSV, concorrência, rollback, revogação, stale, cross-owner, precisão). |
| `frontend/src/lib/api.ts` | Alterado | Allowlist dos códigos de erro sanitizados do Data Hub 01.2.1. |
| `frontend/src/app/governance/imports/universal/DataHubGovernancePanels.tsx` | Criado | Painéis de vínculos revogáveis, histórico, resolução de conflitos e confirmação governada. |
| `frontend/src/app/governance/imports/universal/page.tsx` | Alterado | Integração completa com preservação de invalidação de prévia e guards assíncronos. |
| `frontend/src/app/governance/imports/universal/page.test.tsx` | Alterado | Testes Vitest cobrindo invalidação, race condition, conflitos e bloqueio operacional. |
| `frontend/e2e/synthetic-api.mjs` + `frontend/e2e/data-hub-01.spec.ts` | Alterado | Jornada E2E completa de vínculos, staging, conflitos, confirmação e histórico (claro/escuro/mobile). |

---

## 4. Homologação Integrada (P3)

| Camada | Escopo / Comando | Resultado |
|---|---|---|
| **Python — Data Hub 01 + 01.1 + 01.2 + 01.2.1** | `pytest test_data_hub_01_universal_import.py test_data_hub_01_independent_review.py test_data_hub_01_2_1_governed_confirmation.py` | **36 passed, 0 failed** (incl. 31 P0/independentes + 5 suítes completas 01.2.1) |
| **Python — Regressões MyProfit D1/D7, Wealth D3 e R5** | `pytest` combinado com `test_evolution_revision_d1.py`, `test_evolution_regularization_d7.py`, `test_wealth_scope_d3.py`, `test_r5_9_1_operational_timeout.py`, `test_r5_8_context_compaction.py` | **64 passed, 0 failed** em 25,64s |
| **Alembic** | `alembic heads` + teste `upgrade()`/`downgrade()` em SQLite descartável | Único head linear **`f2c8d4a1b905 (head)`** após `e4b6a2c9d713` |
| **Frontend — Vitest** | `npx vitest run src/app/governance/imports/universal/page.test.tsx` | **3/3 aprovados** |
| **Frontend — ESLint, TypeScript, Playwright e Build** | `eslint`, `tsc --noEmit`, `e2e/data-hub-01.spec.ts` e `npm run build` | **ESLint `0`**, **`tsc --noEmit` `0`**, **Playwright `2/2` aprovados (`9,9s`, zero erros de hidratação, overflow ≤ 2px em `390×844`)**, **`npm run build` `OK` (`48/48` páginas estáticas geradas em 1,17s)**. |

---

## 5. Requisitos Operacionais para Futura Ativação (Não Executados)

1. Revisão independente do Codex sobre `confirmation_service.py`, `models.py`, migration `f2c8d4a1b905` e endpoints `/runs` + `/links`.
2. Backup verificado do banco operacional (`database/fin_analytics.db`) antes de qualquer janela OPS.
3. Aplicação controlada da migration `f2c8d4a1b905` exclusivamente em janela OPS autorizada.
4. Manter `DATA_HUB_CONFIRMATION_ENABLED=false` até autorização explícita do titular para habilitar confirmações reais, com política definida de validade dos vínculos (`data_hub_account_links`) e revisão de cada instituição homologada.
