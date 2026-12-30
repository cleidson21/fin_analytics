# DATA HUB 01.2.2 — revisão independente da confirmação

**Veredito em 22/12/2026:** **NO-GO para a etapa A (migration operacional)** e **NO-GO para a etapa B (primeira confirmação real)**. O gate `DATA_HUB_CONFIRMATION_ENABLED=false` permanece fechado. Nenhuma migration, confirmação ou escrita financeira operacional foi executada.

## Impedimento P0 comprovado

O banco operacional foi inspecionado exclusivamente com `mode=ro` e `PRAGMA query_only=ON`. Sua revisão é `e4b6a2c9d713`. `accounts` possui identidade composta `(provider, external_id)` e não possui `id`, `user_id`, `currency_code` ou `is_active`. `transactions` possui identidade composta `(provider, external_id)` e não possui `id`, `user_id`, `account_id`, `direction` ou `transaction_date`. O código de confirmação e prévia persistente usa `AccountModel` e `TransactionModel` da outra camada ORM, que exigem precisamente essas colunas. Os testes 01.2.1 criaram essa segunda forma de schema com `Base.metadata.create_all()`, logo seus sucessos não demonstravam compatibilidade com a cadeia Alembic efetivamente instalada.

A migration `f2c8d4a1b905` criava vínculos com FK para `accounts.id` e evidências para transações do modelo alternativo sem adaptar o ledger existente. A migração poderia parecer concluída em SQLite, enquanto o primeiro vínculo/lançamento falharia. A confirmação de `DATA_HUB_OFX` ou `DATA_HUB_CSV` no ledger legado também violaria o invariante da certificação Pierre em `local_ledger_scope.py`: o inventário runtime recusa `transactions.provider` fora de `pierre`/`PIERRE`. Uma simples adição de colunas não resolve identidade, titularidade, saldos ou orçamento. O orçamento lê `Transaction` legado classificado; o confirmador atual escreve `TransactionModel` alternativo e não define a classificação governada legada. Não há prova de ausência de dupla contabilização com Pierre nem de tratamento correto de transferências e pagamentos de cartão no ledger operacional.

**Correção fail-closed aplicada:** a migration agora verifica as colunas do ledger antes de qualquer DDL e recusa o schema incompatível. `/governance/data-hub/capabilities` responde `503 DATA_HUB_SCHEMA_PENDING` em vez de `500` na forma legada. O replay idempotente agora revalida vínculo, revogação, validade e capability antes de devolver o resultado financeiro anterior; após revogação retorna `403`.

## Evidência de validação

| Ensaio | Resultado | Limite |
|---|---|---|
| Python 3.14.0 / SQLite 3.54.1; três arquivos de testes Data Hub | **37 passed** | Os testes de confirmação positiva usam schema alternativo sintético. |
| Migration com ledger sintético compatível | Upgrade e downgrade vazios; downgrade com vínculo existente recusado; dados anteriores preservados | Não representa a estrutura operacional. |
| Cadeia oficial Alembic sintética até `e4b6a2c9d713`, backup SQLite e tentativa de `f2c8d4a1b905` | Recusa antes de criar tabelas; revisão, contagem de transações, backup, `integrity_check` e `foreign_key_check` preservados | É ensaio descartável, sem dados reais. |
| FastAPI efetivo com cadeia oficial sintética | Startup/OpenAPI e login `200`; capacidades Data Hub `503` estruturado; confirmação com gate fechado `403` | Não houve confirmação financeira. |
| Next.js + FastAPI + SQLite descartável, Playwright headless | **1 passed**: a interface mostra indisponibilidade governada e a API recusa confirmação | A jornada positiva solicitada fica bloqueada pelo P0; não foi apresentada como aprovada. |
| Alembic | Único head `f2c8d4a1b905`, predecessor `e4b6a2c9d713` | Linearidade não comprova compatibilidade de schema. |
| `git diff --check` | Sem erros de whitespace nos arquivos rastreados | Arquivos Data Hub de Neon continuam não rastreados no working tree; não foram staged. |

Comandos reproduzíveis, sem banco operacional:

```powershell
$py = "$env:LOCALAPPDATA\FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe"
& $py -m pytest tests/unit/test_data_hub_01_2_1_governed_confirmation.py tests/unit/test_data_hub_01_universal_import.py tests/unit/test_data_hub_01_independent_review.py -q -p no:cacheprovider
& $py -m tests.e2e.probe_data_hub_0122_migration
$env:FIN_E2E_SCHEMA_REVISION = 'e4b6a2c9d713'
$env:FIN_E2E_GREP = 'Data Hub browser fails closed'
$env:FIN_E2E_PYTHON = $py
node tests/e2e/run_financial_browser.mjs
```

## Revisão P0/P1 e pendências de prova

- A suíte sintética demonstra isolamento entre titulares no modelo alternativo, decisão por digest/revisão, baseline obsoleto, rollback intermediário, concorrência e idempotência. O replay após revogação tinha desvio real e foi corrigido. Essas garantias ainda não foram demonstradas na estrutura operacional.
- A migration não cria triggers para impedir `UPDATE`/`DELETE` de `data_hub_staged_entries` ou `data_hub_decision_events`. A API não oferece mutação dessas linhas, porém a alegação de imutabilidade física/append-only no SQLite ainda carece de enforcement e ensaio adversarial.
- `create_account_link` baseia o vínculo no `AccountModel.user_id` ausente no ledger operacional. A declaração do titular e um identificador de conta do documento não certificam por si a titularidade. É necessário um contrato Data Hub independente que vincule a conta externa à identidade composta canônica com evidência verificável, revogação e validade, preservando as fronteiras Pierre e Wealth.
- A política de direção, `Numeric(12,2)`, moeda, FITID, duplicatas e decisões é testada com `TransactionModel` alternativo. Antes de ativação, deve ser portada e testada no ledger efetivamente consumido por orçamento, saldos e governança, incluindo receitas/despesas, transferências, cartões, duplicatas Pierre e contas distintas. A detecção de provável duplicidade não autoriza substituição ou deduplicação automática.

## Próximo checkpoint e implantação

**Checkpoint 03 mínimo:** definir o destino de fatos Data Hub sem violar o inventário Pierre; resolver identidade composta e autorização independente da conta; implementar a ponte de leitura/escrita para o ledger usado pelo produto com staging e decisões fisicamente protegidos; demonstrar FastAPI e navegador sobre a cadeia oficial sintética, inclusive confirmação positiva, replay, revogação, baseline, transferências/cartões, orçamento e saldos. Reensaiar a migration sucessora linear em cópia descartável, com backup/restauração, comparação lógica, integridade, FK e downgrade com dados. Nenhum ajuste deve fabricar titularidade ou mudar silenciosamente fatos Pierre/MyProfit.

**Etapa A:** permanece NO-GO para aplicar `f2c8d4a1b905` ao banco operacional. O procedimento `Invoke-GuardedMigration.ps1` aceita revisão exata e backup/ensaio, mas agora encerrará antes da DDL diante da incompatibilidade comprovada. Nenhuma autorização operacional é solicitada nesta rodada.

**Etapa B:** permanece NO-GO para abrir `DATA_HUB_CONFIRMATION_ENABLED` ou admitir arquivo real. Após Checkpoint 03 e nova revisão independente, a etapa A exigirá autorização específica para migration com gate fechado. Homologação de um arquivo escolhido pelo titular começará em prévia. A primeira confirmação financeira exigirá decisão e autorização separadas do titular, com análise de efeitos.

## Arquivos desta revisão

`backend/domains/data_hub/authorization.py`; `backend/domains/data_hub/confirmation_service.py`; `backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py`; `tests/unit/test_data_hub_01_2_1_governed_confirmation.py`; `tests/e2e/probe_data_hub_0122_migration.py`; `frontend/e2e/financial-fastapi.spec.ts`; este relatório. Os arquivos de mercado/cache e demais alterações concorrentes permaneceram intactos. Sem staging, commit ou push.
