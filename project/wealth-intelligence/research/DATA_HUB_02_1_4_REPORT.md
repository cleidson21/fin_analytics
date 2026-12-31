# Data Hub 02.1.4 — revisão independente do cache de mercado

**Data:** 2026-12-22. **Baseline:** `develop` em `f9ba782`; working tree concorrente preservada. **Veredito:** **NO-GO para o piloto operacional e para publicar o Checkpoint 03A como aprovado**. O consumidor R3 está integrado, mas o teto físico não é respeitado enquanto o journal de rollback existe.

## Evidência focalizada

| Requisito | Resultado observado |
| --- | --- |
| Refresh R3 real | `POST /api/v1/market/indicators/BCB_SGS_SELIC_TARGET/refresh` chama `MarketDataService.open_bcb_sgs_client`; `BCBSGSClient` usa o cache governado apenas em SGS_432. Teste FastAPI com SQLite R3 descartável e HTTP simulado passou. |
| Proveniência e idempotência | O segundo refresh em outro banco R3 reutilizou o mesmo chunk sem nova chamada upstream e preservou **exatamente** `retrieved_at`. Os testes do store R3 para retransmissão e finalização repetida passaram. Não se altera o fato R3 para transformá-lo em fato do cache. |
| Hit e 304 | Hit fresco dispensa HTTP. Após TTL, 304 foi aceito apenas após `If-None-Match` correspondente; `retrieved_at` original permaneceu. Corrupção e revogação falharam fechadas, sem bypass. |
| Escopo de retenção | Composição descartável habilitada: BCB_SGS:SGS_432 persistiu; SGS_433, CVM, brapi e yfinance não persistiram. Flag desabilitada produziu `cache_store=None`. `BRAPI.persist_allowed=False` e `YFINANCE.persist_allowed=False` permanecem. |
| Concorrência, reinício, interrupção e retenção | Testes direcionados de lease/fencing após crash, revogação, relógio, caminho disjunto, expurgo sem consultas e payload corrompido passaram. Eles não demonstram o teto *durante* todas as transações. |
| Teto físico | **Falha reproduzida**: com limite de 131.072 bytes, após uma gravação o `db` tinha 98.304 bytes e o journal ainda aberto tinha 90.800 bytes: **189.104 bytes durante a transação**. Após `COMMIT` o journal desaparece e o teste anterior vê apenas 98.304 bytes. O `PRAGMA max_page_count` limita páginas do banco, não `db + journal + WAL + SHM`. A checagem física atual ocorre depois do commit. Em execução concorrente, o teste preexistente também observou 262.700 bytes contra limite de 262.144. |

O novo teste `tests/unit/test_data_hub_02_1_4_independent_review.py::test_physical_ceiling_includes_live_rollback_journal` falha sem `xfail`. O teste de composição e reversão no mesmo arquivo passa. Não foi alterado o limite nem enfraquecida qualquer asserção. A correção exige reserva preventiva comprovada para o journal e teste que amostre o pico *antes do COMMIT*, inclusive com substituição/evicção e dois processos; uma checagem posterior não prova esse requisito. A solução não deve trocar para journal em memória, pois isso reduziria a recuperação após interrupção.

### Comandos e resultados

Runtime usado: Python 3.14.0, SQLite 3.54.1, no ambiente aprovado `...\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe`.

```powershell
$Py = Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
& $Py -m pytest tests/unit/test_data_hub_02_market_cache.py -q -k 'real_r3_fastapi_refresh_and_read_with_sgs_432_cache or r3_sgs_432_cache_fail_closed_and_conditional_304' -p no:cacheprovider --disable-warnings
& $Py -m pytest tests/unit/test_data_hub_02_1_4_independent_review.py -q -p no:cacheprovider --disable-warnings
```

Resultados: R3 **2 passed**; teste novo **1 passed, 1 failed** (teto); testes direcionados de crash/revogação/retention/corrupção **4 passed**; retransmissão e idempotência R3 **2 passed**. A execução focalizada ampliada dos quatro arquivos de cache/BCB teve **98 passed, 1 failed** no teste de teto concorrente preexistente. `git diff --check` saiu com código 0. Os 428/428 relatados pelo Neon são uma baseline informada, não substituem a reprodução adversarial deste parecer.

## Piloto proposto após correção

O store operacional deverá ficar em `%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`, separado do repositório, banco financeiro e auditoria R5. Teto **64 MiB para a soma física** de `db`, `-wal`, `-shm` e `-journal`, alerta em 80%, 512 registros, payload máximo de 1 MiB, freshness de 6 h, stale de até 72 h e retenção de até 30 dias. Persistência somente de `BCB_SGS:SGS_432`. A política do código já contempla esses parâmetros e o expurgo ocioso, mas o limite físico durante a transação impede ativação.

Procedimento condicionado: em janela exclusiva, confirmar identidade de processos e caminhos reais, verificar que não há arquivo prévio, junction/symlink nem sobreposição com os três domínios; criar apenas o diretório privado com ACL restrita ao usuário do launcher e `SYSTEM`; configurar no mecanismo **privado** do launcher `MARKET_CACHE_SQLITE_ENABLED=true`, `MARKET_CACHE_SQLITE_PATH=<caminho absoluto>`, `MARKET_CACHE_MAX_STORE_BYTES=67108864`, `MARKET_CACHE_MAX_ENTRIES=512`; reiniciar pelo launcher aprovado; conferir `/api/v1/market/integrations/health`, refresh/read de SGS_432, ausência de persistência de outras fontes, tamanho físico em operação e semântica R3. Em falha, definir `MARKET_CACHE_SQLITE_ENABLED=false`, reiniciar em janela exclusiva e conferir `PROCESS_MEMORY_BOUNDED`. O cache é reconstruível; não integrar ao backup financeiro ou à cadeia HMAC. **Nenhum passo operacional foi executado nesta rodada.**

## Checkpoint 03A isolado

Arquivos candidatos, **após a correção do teto**:

- Backend: `backend/application/services/market_cache_store.py` (novo), `backend/application/services/market_data_service.py`, `backend/infrastructure/external/bcb_sgs_client.py`, `backend/api/routers/market.py`.
- Testes: `tests/unit/test_data_hub_02_market_cache.py`, `tests/unit/test_data_hub_02_independent_review.py`, `tests/unit/test_data_hub_02_1_4_independent_review.py` (novo).
- UI opcional de saúde: `frontend/src/components/ui/IntegrationHealthSummary.tsx`, seu teste, `frontend/src/app/settings/page.tsx` e seu teste, `frontend/e2e/data-hub-02.spec.ts`.
- Evidência: `project/wealth-intelligence/DATA_HUB_02_REPORT.md`, `DATA_HUB_02_1_1_REPORT.md`, `DATA_HUB_02_1_3_REPORT.md`, `project/wealth-intelligence/research/DATA_HUB_02_1_INDEPENDENT_REVIEW.md`, `DATA_HUB_02_1_2_REPORT.md` e este parecer.

`backend/main.py` contém **somente** registro/middleware Data Hub 01 no diff atual; `frontend/src/lib/api.ts` contém somente códigos Data Hub 01. Excluir ambos deste checkpoint. Excluir `backend/domains/data_hub/`, `backend/api/routers/data_hub.py`, migration `f2c8d4a1b905` e demais arquivos concorrentes de importação. A baseline `f9ba782` já contém o registro da rota Market. Uma worktree isolada a partir dessa baseline, com cópia seletiva apenas dos caminhos listados, permite compilar e testar o cache sem a migration Data Hub 01; isso **ainda precisa ser executado e aprovado** antes de qualquer checkpoint ou implantação. Não fazer staging amplo da working tree atual.

**Próxima condição objetiva:** corrigir e aprovar o limite físico com journal ativo, executar os testes de concorrência e recuperação, e homologar o conjunto seletivo em worktree isolada. Depois disso, solicitar em uma única decisão autorização para (1) checkpoint seletivo 03A, (2) provisionamento privado do cache e (3) reinício em janela exclusiva. Nenhuma dessas ações foi autorizada ou realizada nesta tarefa.
