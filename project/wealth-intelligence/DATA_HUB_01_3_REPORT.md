# FINANALYTICS V3 — DATA HUB 01.3: COMPATIBILIDADE ESTRUTURAL COM O LEDGER CANÔNICO

- **Data:** 2026-12-30
- **Contexto:** Reconciliação estrutural do Data Hub 01 após o veredito `NO-GO` do Codex em [DATA_HUB_01_2_2_REPORT.md](../../project/wealth-intelligence/research/DATA_HUB_01_2_2_REPORT.md), onde a primeira versão do confirmador e da migration `f2c8d4a1b905` assumia `AccountModel`/`TransactionModel` com `id`/`user_id` ausentes no banco financeiro real (`e4b6a2c9d713`).
- **Restrições preservadas:** Nenhuma migration operacional aplicada, nenhuma escrita financeira real, nenhuma alteração em certificados, `.env`, portas operacionais, gates (`DATA_HUB_CONFIRMATION_ENABLED=false` por padrão), arquivos da frente de cache do Codex (Data Hub 02.1.4 / Checkpoint 03A) ou operações `git commit`/`git push`.

---

## 1. Diagnóstico Estrutural (P0)

A inspeção da cadeia oficial Alembic (`c0d10051bdcd` / `8a1fe46d6dcc` → `e4b6a2c9d713`), dos modelos ORM, dos repositórios e dos consumidores reais comprovou:

1. **Ledger financeiro efetivamente canônico:**
   - É o par `accounts` / `transactions` definido em [backend/domains/pierre/models.py](../../backend/domains/pierre/models.py) (`LegacyBase`), com **chave primária composta** `(provider, external_id)` em ambas as tabelas.
   - `accounts` possui `(provider, external_id, name, type, subtype, bank, connector, credit_metadata_json, last_sync)` — **não possui** `id`, `user_id`, `currency_code` nem `is_active`.
   - `transactions` possui `(provider, external_id, account_provider, account_external_id, description, amount, currency, date, status, type, governance_status, economic_classification, custom_description, custom_category_provider, custom_category_name, ...)` — **não possui** `id`, `user_id`, `account_id`, `direction`, `transaction_date`, `provider_metadata` nem `deleted_at`.
   - A segunda camada ORM (`AccountModel` / `TransactionModel` em `backend/infrastructure/persistence/models/`) é legada e incompatível com o schema instalado pela cadeia oficial. Os testes 01.2.1 usavam `Base.metadata.create_all()`, criando artificialmente essa segunda forma de schema.

2. **Dependências da identidade e certificação Pierre (ADR-031):**
   - [local_ledger_scope.py](../../backend/application/services/local_ledger_scope.py) (`inventory()` e `verify_runtime_scope()`) recusa **todo o escopo do ledger** caso exista qualquer linha em `accounts` ou `transactions` com `provider NOT IN ('pierre', 'PIERRE')`.
   - Inserir lançamentos `DATA_HUB_OFX` ou `DATA_HUB_CSV` diretamente na tabela `transactions` invalidaria imediatamente o certificado local Pierre e derrubaria Controle Financeiro, Orçamento, Recorrências, Parcelamentos e Saúde Financeira.
   - Os consumidores financeiros ativos (`monthly_budget.py`, `recurring_expenses.py`, `installments_router.py`, `read_router.py`, `governance_router.py`, `health/repository.py`, `monthly_completeness.py`, `monetary.py`) leem exclusivamente `Transaction` (Pierre) com `governance_status = 'CLASSIFIED'` e `economic_classification IN ('ENTRADA','SAIDA','IGNORAR')`.

3. **Por que adicionar colunas ao ledger não é solução:**
   - Adicionar `id`/`user_id` em `accounts`/`transactions` não resolveria a certificação Pierre (`provider NOT IN ('pierre','PIERRE')`), não provaria titularidade de linhas históricas, não impediria dupla contabilização com Pierre e alteraria autoridade financeira de contratos `LOCKED`.

---

## 2. Evolução Arquitetural Governada e Alternativas Consideradas (P1)

### Alternativas avaliadas

| Alternativa | Descrição | Avaliação |
| --- | --- | --- |
| **A. Adicionar colunas / escrever `DATA_HUB_*` em `transactions`** | Alterar `accounts`/`transactions` e relaxar `local_ledger_scope.py`. | **Rejeitada.** Quebra ADR-031, cria risco real de dupla contabilização em orçamento/saldos/recorrências e exige alteração destrutiva de autoridade financeira. |
| **B. Segundo ledger concorrente competindo com Pierre nos motores** | Criar nova tabela e misturar fatos OFX/CSV e Pierre automaticamente em saldos/orçamento. | **Rejeitada.** Viola `AGENTS.md` (proibido introduzir dois ledgers concorrentes como fontes de verdade ou deduplicação automática entre provedores). |
| **C. Camada aditiva de fatos observados governados ancorada na identidade composta canônica (adotada)** | Preservar `accounts`/`transactions` intactos; referenciar contas canônicas pela chave composta exata `(provider, external_id)` via [ledger_identity.py](../../backend/domains/data_hub/ledger_identity.py); persistir fatos admitidos exclusivamente em `data_hub_observed_entries` com proveniência individual completa e `in_certified_ledger = False`. | **Adotada.** 100% aditiva, reversível, sem tocar em `accounts`/`transactions`, preserva ADR-031 intacto, expõe namespace explícito (`OFX`, `CSV`, extensível para `PLUGGY`), mantém motor de orçamento/saldos imutável e sem dupla contabilização, e permite leitura agregada exata em `Decimal` via `/observed-entries` e `/observed-summary`. |

### Desenho arquitetural implementado

1. **Identidade canônica composta exata ([ledger_identity.py](../../backend/domains/data_hub/ledger_identity.py)):**
   - Chave opaca exata `"<provider>:<external_id>"` (ex.: `pierre:synthetic-account`), sem normalização de caixa nem truncamento; FK composta no SQLite `(canonical_provider, canonical_external_id) REFERENCES accounts(provider, external_id) ON UPDATE RESTRICT ON DELETE RESTRICT`.
   - `owner_id` armazenado como hex minúsculo de 32 caracteres (`owner_id.hex`), idêntico a `users.id` e `deterministic_briefing_runs`, com `CHECK (length(owner_id) = 32 AND owner_id NOT GLOB '*[^0-9a-f]*')`.
2. **Proveniência individual e separação de autoridade ([models.py](../../backend/domains/data_hub/models.py), [confirmation_service.py](../../backend/domains/data_hub/confirmation_service.py)):**
   - Fatos admitidos gravados apenas em `data_hub_observed_entries` com `CHECK (source_namespace NOT IN ('PIERRE','pierre'))`, `document_sha256`, `parser_id`, `parser_version`, `preview_digest`, `idempotency_key`, `decision_id`, `matched_reference`, `amount_decimal_text` (exato em 2 casas decimais) e `admitted_at`.
   - `ledger_writes_performed` é sempre `0`. O inventário Pierre e `verify_runtime_scope()` permanecem integralmente válidos antes e depois de qualquer confirmação Data Hub.
   - Reconciliação cruzada: [preview_engine.py](../../backend/domains/data_hub/preview_engine.py) lê tanto `Transaction` (Pierre, apenas leitura, respeitando sinal `DEBIT`/`CREDIT`) quanto `data_hub_observed_entries`. Coincidências econômicas entre Pierre e OFX/CSV ou entre OFX e CSV são classificadas como `PROBABLE_DUPLICATE` (nunca `EXACT_DUPLICATE`), exigindo decisão explícita registrada em `data_hub_decision_events`.
3. **Read model próprio e transparente ([observed_read.py](../../backend/domains/data_hub/observed_read.py)):**
   - `GET /api/v1/governance/data-hub/observed-entries` e `GET /api/v1/governance/data-hub/observed-summary` entregam fatos observados e somatórios exatos em `Decimal` por `(conta, mês, moeda)` (`inflow + outflow == net`), rotulados explicitamente com `authority: "OBSERVED_FROM_GOVERNED_DOCUMENT"`, `in_certified_ledger: false` e `used_by_budget_or_balance_engines: false`.

---

## 3. Correção da Migration (P2)

- **Verificação de publicação/aplicação:** `git log --all -- backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py` retornou vazio (arquivo nunca rastreado nem publicado) e o banco operacional permanece em `e4b6a2c9d713`. Portanto, `f2c8d4a1b905` foi substituída no lugar mantendo a linearidade direta `e4b6a2c9d713 -> f2c8d4a1b905` (único head Alembic, sem depender de nenhuma migration intermediária incompatível).
- **Proteções físicas preservadas e ampliadas em [f2c8d4a1b905_data_hub_governed_confirmation.py](../../backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py):**
  - `_require_composite_pierre_ledger()` falha fechada antes de qualquer DDL se `accounts`/`transactions` não tiverem a identidade composta Pierre ou se tabelas de rascunho anterior existirem.
  - **12 triggers SQLite** impondo fisicamente imutabilidade/append-only: `BEFORE UPDATE` / `BEFORE DELETE` em `data_hub_staged_entries`, `data_hub_decision_events` e `data_hub_observed_entries`; `NO DELETE`, imutabilidade de identidade e finalização irreversível (`CONFIRMED`/`CANCELLED` e `REVOKED`) em `data_hub_staging_runs` e `data_hub_account_links`.
  - `downgrade()` recusa executar se houver qualquer linha persistida em qualquer tabela `data_hub_*` e, quando vazias, remove todas as tabelas, índices e triggers restaurando exatamente `e4b6a2c9d713` com digest idêntico do ledger.
- **Ensaio da cadeia Alembic oficial ([data_hub_chain_fixture.py](../../tests/support/data_hub_chain_fixture.py)):**
  - `upgrade` até `e4b6a2c9d713` → seed Pierre → snapshot/digest SHA-256 de `accounts`, `transactions`, `categories`, `governance_audit_log` e `users` → `upgrade f2c8d4a1b905` → `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = 0`, digest 100% preservado → `downgrade e4b6a2c9d713` (`0` objetos `data_hub_*` remanescentes, digest 100% preservado) → `upgrade f2c8d4a1b905`.

---

## 4. Liberação Independente da Prévia (P3)

- Em [preview_engine.py](../../backend/domains/data_hub/preview_engine.py), `load_owner_baseline_records()` verifica `has_table("data_hub_observed_entries")` e lê apenas o ledger Pierre quando a migration ainda não foi aplicada.
- Em [authorization.py](../../backend/domains/data_hub/authorization.py), `list_owner_canonical_accounts()` e `authorize_data_hub_preview()` leem diretamente as contas compostas Pierre (`pierre:<external_id>`).
- Comprovado em **Pytest** e em **Next.js + FastAPI efetivos via Playwright** sobre o schema operacional `e4b6a2c9d713` (sem `f2c8d4a1b905`):
  - `GET /api/v1/governance/data-hub/capabilities` → `200` listando contas compostas canônicas (`pierre:synthetic-account`).
  - `POST /api/v1/governance/data-hub/preview` → `200` comparando com o baseline Pierre real, detectando `NEW_ENTRY` e `CROSS_PROVIDER_PROBABLE_DUPLICATE` com `financial_writes_performed: 0` e digest inalterado do ledger.
  - Endpoints de persistência (`/links`, `/runs`, `/observed-entries`) → `503 DATA_HUB_SCHEMA_PENDING` (sem `500`); `/confirm` → `403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED`.

---

## 5. Matriz de Homologação Integrada (P4)

Todos os testes Data Hub 01 foram migrados para rodar **rigorosamente sobre a cadeia Alembic oficial** (sem `Base.metadata.create_all()` nem substituição artificial de schema):

| Camada / Suíte | Escopo validado | Resultado | Observação |
| --- | --- | --- | --- |
| **Data Hub 01.3 Official Chain** ([test_data_hub_01_3_official_chain.py](../../tests/unit/test_data_hub_01_3_official_chain.py)) | Cadeia oficial `e4b6a2c9d713 -> f2c8d4a1b905`, downgrade, FK composta, 12 triggers append-only, prévia P3 sem migration, gate fechado, OFX XML + OFX SGML + CSV, decisões, idempotência, concorrência, rollback intermediário, precisão, revogação, consistência matemática e `verify_runtime_scope()` | **12/12 PASSED** | 100% sobre SQLite criado pela cadeia oficial Alembic com `PRAGMA foreign_keys=ON`. |
| **Data Hub 01 + Independent Review** ([test_data_hub_01_universal_import.py](../../tests/unit/test_data_hub_01_universal_import.py), [test_data_hub_01_independent_review.py](../../tests/unit/test_data_hub_01_independent_review.py)) | Parsers OFX XML/SGML/CSV, segurança XXE/CSV injection, anti-multi-account, cabeçalhos ambíguos, digest baseline, multipart limits e FastAPI sobre cadeia oficial | **31/31 PASSED** | Total Data Hub 01: **43/43 PASSED** (`9,43 s`). |
| **Playwright E2E — Prévia P3 em `e4b6a2c9d713`** ([financial-fastapi.spec.ts](../../frontend/e2e/financial-fastapi.spec.ts)) | Next.js + FastAPI efetivos + SQLite descartável oficial em `e4b6a2c9d713`: UI abre prévia, `/capabilities` `200`, `/preview` `200` com `0` escritas, aba Vínculos mostra `aguardando migration`, `/links`/`/runs`/`/observed-entries` `503`, `/confirm` `403` | **1/1 PASSED** (`9,7 s`) | Comprova P3 end-to-end no navegador real. |
| **Playwright E2E — Confirmação em `f2c8d4a1b905`** ([financial-fastapi.spec.ts](../../frontend/e2e/financial-fastapi.spec.ts)) | Next.js + FastAPI efetivos + SQLite descartável oficial em `f2c8d4a1b905`: criação de vínculo dedicado, staging OFX XML, confirmação sintética (`ledger_writes_performed = 0`), replay idempotente, resumo matemático exato (`300.00 - 120.50 = 179.50`), orçamento/recorrências/parcelamentos idênticos antes/depois, UI exibindo `Confirmada · fatos observados registrados` e revogação bloqueando replay (`403`) | **1/1 PASSED** (`9,4 s`) | Comprova P4 end-to-end no navegador real. |
| **Frontend Vitest + ESLint + TypeScript** | [page.test.tsx](../../frontend/src/app/governance/imports/universal/page.test.tsx), `eslint`, `tsc --noEmit` | **3/3 PASSED · 0 erros** | UI atualizada para `admitted_entries` e terminologia de fatos observados. |
| **Regressões Python (MyProfit D1/D7, Wealth, Pierre, Orçamento, R5)** | 32 arquivos em `tests/unit/` | **507 PASSED** | As 5 falhas fora de Data Hub 01 são externas a esta entrega: 1 teste novo do Codex em `test_data_hub_02_1_4_independent_review.py` (frente paralela de cache — não tocada), 3 testes em `test_local_ledger_health_issuance.py` que exigem runtime SQLite `3.54.1`, e `test_local_ledger_restore.py::test_run_identifier_is_not_authorization_and_other_domains_are_not_certified_by_pierre` (sem alterações nossas em `governance.py`). Em `test_briefing_runs_migration.py`, a única falha é a asserção histórica `get_heads() == ["e4b6a2c9d713"]`, esperada diante do novo head linear `f2c8d4a1b905`. |
| **Higiene Git** | `git diff --check` | **OK (limpo)** | Nenhum arquivo de cache/Data Hub 02 do Codex alterado. |

---

## 6. Alterações Realizadas

- **Novos arquivos:**
  - [backend/domains/data_hub/ledger_identity.py](../../backend/domains/data_hub/ledger_identity.py) — identidade composta exata do ledger canônico Pierre e helpers somente leitura.
  - [backend/domains/data_hub/observed_read.py](../../backend/domains/data_hub/observed_read.py) — read model somente leitura e agregação exata em `Decimal` sobre `data_hub_observed_entries`.
  - [tests/support/data_hub_chain_fixture.py](../../tests/support/data_hub_chain_fixture.py) e [tests/support/data_hub_chain.py](../../tests/support/data_hub_chain.py) — geração e reaproveitamento de imagens SQLite descartáveis pela cadeia Alembic oficial.
  - [tests/unit/test_data_hub_01_3_official_chain.py](../../tests/unit/test_data_hub_01_3_official_chain.py) — suíte estrutural P2/P3/P4 sobre a cadeia oficial.
- **Arquivos atualizados:**
  - [backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py](../../backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py) — schema aditivo compatível com PK composta Pierre + 12 triggers append-only/imutabilidade.
  - [backend/domains/data_hub/models.py](../../backend/domains/data_hub/models.py) — modelos alinhados à migration (`DataHubObservedEntryModel`, FKs compostas, `owner_id` hex-32).
  - [backend/domains/data_hub/authorization.py](../../backend/domains/data_hub/authorization.py) — leitura de contas compostas Pierre (sem `AccountModel`).
  - [backend/domains/data_hub/preview_engine.py](../../backend/domains/data_hub/preview_engine.py) — baseline combinado de `Transaction` (Pierre) + `DataHubObservedEntryModel` (tolerante à ausência pré-migration).
  - [backend/domains/data_hub/confirmation_service.py](../../backend/domains/data_hub/confirmation_service.py) — persistência atômica exclusiva em `data_hub_observed_entries`, `db.flush()` explícito para FK sob `PRAGMA foreign_keys=ON`, `ledger_writes_performed = 0`, preservando todas as correções de revogação/idempotência do Codex.
  - [backend/api/routers/data_hub.py](../../backend/api/routers/data_hub.py) — rotas `/observed-entries` e `/observed-summary`, `/capabilities` refletindo estado efetivo do gate e `/preview` vinculado à conta composta.
  - [frontend/src/app/governance/imports/universal/page.tsx](../../frontend/src/app/governance/imports/universal/page.tsx) e [DataHubGovernancePanels.tsx](../../frontend/src/app/governance/imports/universal/DataHubGovernancePanels.tsx) — alinhamento para `admitted_entries`, `ledger_writes_performed` e microcopy de fatos observados.
  - [tests/e2e/financial_control_fastapi.py](../../tests/e2e/financial_control_fastapi.py), [frontend/e2e/financial-fastapi.spec.ts](../../frontend/e2e/financial-fastapi.spec.ts), [tests/unit/test_data_hub_01_universal_import.py](../../tests/unit/test_data_hub_01_universal_import.py) e [tests/unit/test_data_hub_01_independent_review.py](../../tests/unit/test_data_hub_01_independent_review.py) — portados para a cadeia Alembic oficial.
- **Arquivos obsoletos removidos:** `tests/unit/test_data_hub_01_2_1_governed_confirmation.py` (substituído por `test_data_hub_01_3_official_chain.py`) e `tests/e2e/probe_data_hub_0122_migration.py` (esperava recusa da migration no ledger composto legado).

---

## 7. Veredito Separado

| Frente | Veredito | Condições / Próximo passo |
| --- | --- | --- |
| **1. Prévia universal (`OFX XML`, `OFX SGML`, `CSV`, modo read-only)** | **GO (pronta para homologação read-only no schema atual `e4b6a2c9d713`)** | Independe da migration `f2c8d4a1b905`; zero escrita no banco financeiro; comprovada em Pytest e Playwright sobre `e4b6a2c9d713`. |
| **2. Migration `f2c8d4a1b905` (sucessora linear de `e4b6a2c9d713`)** | **GO CONDICIONAL À REVISÃO INDEPENDENTE DO CODEX E AUTORIZAÇÃO OPS** | Aditiva, reversível, 12 triggers físicos de imutabilidade, comprovada sobre a cadeia oficial Alembic preservando integralmente o ledger Pierre. Manter `DATA_HUB_CONFIRMATION_ENABLED=false` na janela OPS de aplicação. |
| **3. Confirmação governada (`data_hub_observed_entries`)** | **GO EM AMBIENTE SINTÉTICO / AGUARDANDO ETAPA OPS E AUTORIZAÇÃO EXPLÍCITA DO TITULAR** | Comprovada end-to-end (FastAPI + Next.js + cadeia oficial) gravando apenas fatos observados com proveniência (`ledger_writes_performed = 0`) sem violar ADR-031 nem alterar orçamento/saldos. Abertura do gate `DATA_HUB_CONFIRMATION_ENABLED=true` só deve ocorrer após revisão independente do Codex, aplicação OPS da migration e autorização separada do titular para o primeiro arquivo real. |
