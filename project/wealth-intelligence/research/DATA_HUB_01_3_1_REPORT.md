# Data Hub 01.3.1 — revisão independente e preparação do Checkpoint 03B

**Data:** 2026-12-30. **Baseline Git:** `develop` em `f9ba782`, com trabalho concorrente não versionado preservado. **Runtime de validação:** Python 3.14.0 / SQLite 3.54.1 aprovado. Nenhuma operação foi realizada no banco operacional.

## Veredito por etapa

| Etapa | Veredito | Condição |
| --- | --- | --- |
| A. Prévia OFX/CSV em `e4b6a2c9d713` | **GO para disponibilizar a prévia em modo somente leitura** | Homologação de documento real pelo titular ainda é separada. Sem vínculo persistente nem confirmação nesse schema. |
| B. Migration `f2c8d4a1b905`, confirmação fechada | **GO técnico, condicionado a Checkpoint 03B seletivo e autorização OPS** | Origem real precisa ser verificada novamente como `e4b6a2c9d713`; usar `Invoke-GuardedMigration.ps1`, backup, ensaio de restauração, comparação lógica e janela exclusiva. `DATA_HUB_CONFIRMATION_ENABLED=false`. |
| C. Admissão observacional operacional | **NO-GO nesta rodada** | Requer homologação de um documento voluntário, vínculo de conta e autorização dedicada, revisão humana de prováveis duplicatas e autorização específica para abrir o gate e confirmar. |
| D. Integração multiorigem ao ledger certificado | **NO-GO** | Não há política aprovada de promoção ou deduplicação automática. `data_hub_observed_entries` permanece fora de orçamento, saldo, recorrências e ledger Pierre. |

## Revisão arquitetural focalizada

- A migration é sucessora **direta** de `e4b6a2c9d713`; Alembic tem um único head `f2c8d4a1b905`. A prévia e a confirmação sintéticas usaram a cadeia oficial, sem criar tabelas ORM artificiais.
- As FKs compostas usam `(provider, external_id)` da conta Pierre real. A migration recusa o schema paralelo de `AccountModel`/`TransactionModel`, mantém `accounts` e `transactions` sem alterações e adiciona cinco tabelas Data Hub. Doze triggers protegem staging/decisões/observações append-only e estados finais.
- O guard de um único titular autentica o ator; os Read Models filtram `owner_id`. O vínculo dedicado é revogável, expira e possui `data_hub.confirm` explícito. A confirmação revalida vínculo, capability, revisão, digest e baseline **dentro de `BEGIN IMMEDIATE`**, inclusive no replay. Duas chamadas concorrentes não duplicam fatos. Evidência de documento e declaração do titular não certificam automaticamente titularidade bancária: isto permanece requisito de homologação da etapa C.
- `GET /observed-entries` e `/observed-summary` preservam `authority=OBSERVED_FROM_GOVERNED_DOCUMENT`, `in_certified_ledger=false`; o resumo declara `used_by_budget_or_balance_engines=false`. Teste independente confirmou 403 para ator fora do escopo e 422 para paginação inválida. A listagem limita a página a 500, embora carregue o recorte integral em memória para contar; otimização de paginação SQL é posterior e não autoriza ampliar autoridade.
- Verificação sintética de `accounts`, `transactions`, `categories` e `governance_audit_log` antes/depois da admissão manteve o digest do ledger e o escopo certificado Pierre. Duplicatas entre provedores exigem decisão humana; diferenças de valor/data não substituem fatos existentes.

## Cinco falhas reportadas e regressão

| Grupo | Classificação | Resultado neste runtime |
| --- | --- | --- |
| Três falhas de `test_local_ledger_health_issuance.py` | Dependência do runtime antigo, sem defeito Data Hub demonstrado | **39/39 passaram** com Python 3.14.0 / SQLite 3.54.1; não houve alteração nas asserções. |
| `test_briefing_runs_migration.py`: head fixo em `e4b6a2c9d713` | Asserção histórica obsoleta | Teste agora exige **um único head**, ancestralidade de Briefings e pai `d7a4b8c2e610`, sem fixar o head futuro. Passou. |
| `test_local_ledger_restore.py`: run MyProfit genérico retornava 403 | Regressão de escopo na leitura de histórico legado | `_require_import_read_scope` inclui o tipo legado `MYPROFIT`. O teste comprova 200 para run do titular com Wealth desligado, 403 sem certificado Wealth quando ligado, e 404 para run de outro titular. Passou. |

O teste de capacidade do cache da frente concorrente, citado em relatórios anteriores, passou na execução atual (**2/2** no arquivo independente), sem alterações minhas no cache. Não pertence às cinco falhas Data Hub 01.

**Resultados:** seleção dirigida de Briefings, Health, Pierre e Data Hub 01: **332 passed** após as duas correções; dois testes independentes adicionais Data Hub 01.3.1: **2 passed**. Playwright com Next.js e FastAPI efetivos, rede externa bloqueada, banco descartável e migrations oficiais: prévia no schema `e4b6a2c9d713` **1 passed**; confirmação observacional e revogação no schema `f2c8d4a1b905` **1 passed**. `git diff --check`: código 0. O E2E de confirmação usa gate aberto **somente na fixture descartável**; não demonstra autorização operacional do titular.

## Migration, backup e recuperação

O ensaio oficial preservou o digest lógico de `accounts`, `transactions`, `categories`, `governance_audit_log` e `users` no upgrade e no downgrade vazio; `integrity_check=ok`, zero violações de FK, 12 triggers. Um teste independente usou `guarded_migration_db.backup()` para criar backup consistente e restauração em outro destino; os snapshots lógicos ficaram idênticos. Com um fato observado admitido, `alembic downgrade e4b6a2c9d713` foi recusado **antes de descartar tabelas**; banco original e cópia restaurada permaneceram idênticos. Assim, rollback pós-admissão exige recuperação controlada a partir de backup, jamais downgrade destrutivo.

Para a etapa B, o procedimento protegido existente é o único autorizado. Antes de qualquer `-Apply`, conferir banco efetivo, origem, ausência de escritores desconhecidos, identidade do serviço, backup e recuperação. Comando de diagnóstico (não aplica migration):

```powershell
$Db = '<caminho absoluto privado do banco financeiro autorizado>'
& .\scripts\Invoke-GuardedMigration.ps1 -DatabasePath $Db -Revision f2c8d4a1b905
```

O `-Apply` e o reinício **não** foram executados. O launcher deve manter o gate fechado; posterior habilitação da etapa C depende de outra autorização.

## Checkpoint 03B seletivo

Incluir apenas a frente Data Hub 01 e as correções de regressão desta revisão: `backend/api/routers/data_hub.py`, `backend/domains/data_hub/`, `backend/database/migrations/versions/f2c8d4a1b905_data_hub_governed_confirmation.py`, o hunk de registro do router/middleware Data Hub em `backend/main.py`, `tests/support/data_hub_chain.py`, `tests/support/data_hub_chain_fixture.py`, `tests/unit/test_data_hub_01_universal_import.py`, `test_data_hub_01_independent_review.py`, `test_data_hub_01_3_official_chain.py`, `test_data_hub_01_3_1_independent.py`, `tests/e2e/financial_control_fastapi.py`, o hunk Data Hub 01 de `frontend/e2e/financial-fastapi.spec.ts`, `frontend/src/app/governance/imports/universal/`, o hunk da navegação em `frontend/src/app/governance/imports/page.tsx`, os códigos Data Hub em `frontend/src/lib/api.ts`, os relatórios Data Hub 01 pertinentes e as correções em `backend/api/routers/governance.py`, `tests/unit/test_briefing_runs_migration.py` e `tests/unit/test_local_ledger_restore.py`. Seleção de **hunks** é necessária em arquivos mistos.

Excluir explicitamente `market_cache_store.py`, alterações de `market.py`, `market_data_service.py`, `bcb_sgs_client.py`, UI/Playwright Data Hub 02 e demais arquivos da frente de cache do Neon. Não usar `git add -A`. Não houve staging, commit ou push nesta revisão.

**Autorização operacional a solicitar após checkpoint revisado:** publicar o Checkpoint 03B seletivo e, em janela exclusiva, executar o procedimento protegido para aplicar **somente** `f2c8d4a1b905` no banco confirmado, mantendo `DATA_HUB_CONFIRMATION_ENABLED=false` e validando rotas de prévia e indisponibilidade da confirmação. A abertura do gate e qualquer confirmação real permanecem fora dessa autorização.
