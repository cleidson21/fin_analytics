# FINANALYTICS V3 — DATA HUB 02.1.3: RESOLUÇÃO FINAL DOS BLOQUEIOS DO CACHE DE MERCADO

- **Data:** 2026-12-22
- **Escopo:** Resolução dos dois impedimentos operacionais restantes apontados em [DATA_HUB_02_1_2_REPORT.md](research/DATA_HUB_02_1_2_REPORT.md) (integração real BCB SGS 432/R3 e teto físico de armazenamento SQLite), preservação integral das correções 02.1.2 do Codex e homologação final sintética.
- **Restrições preservadas:** Sem provisionamento de cache operacional (`MARKET_CACHE_SQLITE_ENABLED=false` por padrão), sem alterações em Data Hub 01, sem alterações no banco financeiro operacional (`database/fin_analytics.db`), certificados, `.env`, portas operacionais `3000`/`8080`, gates R5 ou `git commit`/`git push`.

---

## 1. Resumo Executivo e Veredito

Os dois impedimentos operacionais restantes do Data Hub 02.1.2 foram integralmente resolvidos e comprovados em ambiente sintético e FastAPI efetivo:

1. **P0 — Integração real BCB SGS 432/R3 (sem serviço, rota ou motor paralelo):**
   - A rota operacional existente `POST /api/v1/market/indicators/{key}/refresh` ([market.py](../../backend/api/routers/market.py)) passou a abrir o cliente R3 canônico via `market_data_service.open_bcb_sgs_client(utc_clock=now)` ([market_data_service.py](../../backend/application/services/market_data_service.py)).
   - Em [bcb_sgs_client.py](../../backend/infrastructure/external/bcb_sgs_client.py), `BCBSGSClient` roteia **exclusivamente a série `SGS_432`** (`RegistryKey.BCB_SGS_SELIC_TARGET`, licença `ODbL`) pelo `GovernedMarketCacheStore` quando anexado, preservando `body` JSON bruto, `http_status` e **`retrieved_at` UTC original** sem fabricar timestamps novos em cache hits.
   - `BCBSGSAdapter`, `GovernedExternalIngestionService`, `ManualExternalRefreshService`, `ExternalObservationStoreService` e `GET /api/v1/market/indicators/{key}` (`read_market_series`) permanecem com 100% de sua autoridade R3, validação decimal/temporal, reconciliação e replay determinístico intactos.
   - Todas as demais séries BCB (`11`, `12`, `433`, `1`) permanecem fora da persistência em disco no piloto.
   - `GET /api/v1/market/integrations/health` reflete a composição efetiva com `pending_consumers: []` e o consumidor real `POST /api/v1/market/indicators/BCB_SGS_SELIC_TARGET/refresh -> open_bcb_sgs_client -> GovernedMarketCacheStore (SGS_432)`.

2. **P1 — Controle efetivo de capacidade física SQLite (`db + wal + shm + journal <= max_store_bytes`):**
   - Investigação empírica em SQLite 3.54.1 / Windows provou que `journal_mode=WAL` inviabiliza um teto físico rígido de `128 KiB`: mesmo com `PRAGMA max_page_count=32`, o arquivo `-shm` consome `32.768 B` fixos e leitores concorrentes impedem `wal_checkpoint(TRUNCATE)` (`busy=1`), elevando a pegada física para `160.496 B` a `213.504 B`.
   - Adotamos em [market_cache_store.py](../../backend/application/services/market_cache_store.py):
     - `PRAGMA journal_mode=DELETE` (com migração automática limpa de bancos legados em WAL e eliminação definitiva de `-wal`, `-shm` e conflitos NTFS do modo `TRUNCATE` com conexões externas no Windows);
     - `PRAGMA page_size=4096` (ou `1024` para limites `< 64 KiB`) + `PRAGMA auto_vacuum=FULL` (devolução imediata de páginas ao SO no `COMMIT`);
     - `PRAGMA max_page_count = max(12, max_store_bytes // page_size)` aplicado pelo próprio motor SQLite;
     - `PRAGMA journal_size_limit=0`, `PRAGMA busy_timeout=5000` e retry `_run_read` / `_run_write_tx` em `SQLITE_BUSY`;
     - medição física integral de **todos os arquivos auxiliares** (`db_bytes + wal_bytes + shm_bytes + journal_bytes`) em `measure_storage_bytes()`;
     - reserva preventiva de páginas antes da gravação, despejo LRU com devolução física de páginas em `SQLITE_FULL` e verificação física pós-commit com rollback limpo (`STORAGE_CAPACITY_EXCEEDED`, `CacheReadState.UNAVAILABLE`) caso um registro isolado não caiba no teto configurado.
   - O teste adversarial do Codex (`test_physical_storage_never_exceeds_configured_ceiling`, limite `131.072 B` com payload de `60.000` caracteres) atingiu `[XPASS(strict)]` com **`98.304 B`** físicos (`db=98.304`, `wal=0`, `shm=0`, `journal=0`) e foi promovido a `PASSED` sem alterar nenhuma asserção.

### Veredito

- **GO PARA REVISÃO FINAL DO CODEX E PROVISIONAMENTO OPERACIONAL AUTORIZADO DO PILOTO `SGS_432`**, condicionado exclusivamente à verificação independente do Codex (02.1.4) e à autorização explícita do titular para a janela OPS.

---

## 2. Investigação Empírica da Capacidade Física SQLite (P1)

Ensaio controlado em SQLite 3.54.1 / Python 3.14.0 no Windows (`max_store_bytes = 131.072 B`, `page_size = 4096`, `max_page_count = 32`, `auto_vacuum = FULL`, payload `60.000` bytes):

| Modo de Journal | Inicial (`total`) | Após 1ª escrita `60 KiB` | Após `wal_checkpoint(TRUNCATE)` | Com leitor concorrente aberto | Comportamento c/ 2ª conexão Windows |
| --- | ---: | ---: | ---: | ---: | --- |
| `WAL` | `78.096 B` (`wal=41.232`, `shm=32.768`) | **`160.496 B` (EXCEDE)** | `131.072 B` (`0 B` de margem) | **`213.504 B` (`busy=1`, +63% EXCEDE)** | OK |
| `TRUNCATE` | `40.960 B` | `98.304 B` (`journal=0`) | `98.304 B` | `98.304 B` (fail-closed `locked`) | **`OperationalError: disk I/O error`** ao abrir 2ª conexão default |
| **`DELETE` (adotado)** | **`40.960 B`** | **`98.304 B`** (`wal=0, shm=0, journal=0`) | **`98.304 B`** (`32 KiB` margem) | **`98.304 B`** (espera até `busy_timeout=5000`, fail-closed) | **OK (`0` erros, sem `-journal` residual)** |

**Justificativa técnica:** Como o `GovernedMarketCacheStore` nunca mantém transações SQLite abertas durante I/O de rede (comprovado por `test_no_sqlite_write_transaction_during_provider_call`), cada transação dura `< 2 ms`. Em `journal_mode=DELETE` com `busy_timeout=5000`, `_run_read`/`_run_write_tx`, `auto_vacuum=FULL` e `max_page_count`, múltiplos threads e processos compartilham o single-flight distribuído sem falhas (`test_two_instances_share_single_flight` e `test_two_processes_share_single_flight` aprovados), mantendo garantia física estrita em `128 KiB`, `256 KiB` e `512 KiB`.

---

## 3. Arquitetura Final da Integração R3 BCB/SGS (P0)

```text
POST /api/v1/market/indicators/{key}/refresh
  └─> market_data_service.open_bcb_sgs_client(utc_clock=now)
        └─> BCBSGSClient(governed_cache_store=self.cache_store)
              ├─ series_id == "432" e cache_store != None:
              │    └─> GovernedMarketCacheStore.read_or_fetch(
              │          source="BCB_SGS", contract_version="r3.bcb_sgs.v1",
              │          instrument="SGS_432", field="sgs_json_chunk",
              │          period="{start}_{end}", adjustment="NA", category="MACRO_INDICATOR"
              │        )
              │          ├─ HIT (FRESH) -> retorna BCBSGSHTTPResponse com body e retrieved_at ORIGINAIS
              │          ├─ MISS / 304 (conditional_request_sent=True) -> _fetch_http() limitado R3
              │          └─ CORRUPT / BLOCKED / REVOKED / CAPACITY -> fail-closed (ExternalObservationProviderError)
              └─ series_id != "432" ou cache_store == None:
                   └─> _fetch_http() direto (zero persistência em disco)
  └─> BCBSGSAdapter._parse_and_certify(response)   [inalterado]
  └─> GovernedExternalIngestionService             [inalterado]
  └─> ManualExternalRefreshService                 [inalterado]
  └─> ExternalObservationStoreService (R3 DB)      [inalterado]

GET /api/v1/market/indicators/{key}
  └─> read_market_series(db, key, days=days)       [leitura R3 bitemporal pura, zero rede]
```

**Invariantes preservados:**
- **Zero fabricação de `retrieved_at`:** Em cache hit ou revalidação condicional HTTP 304, `BCBSGSHTTPResponse.retrieved_at` preserva o instante UTC original retornado na aquisição oficial do BCB.
- **Zero cache de payload malformado:** Se o BCB responder HTTP 200 com corpo inválido (não-JSON ou não-lista), o cache recusa persistir e entrega o `BCBSGSHTTPResponse` bruto ao `BCBSGSAdapter` para certificação do erro R3 (`ProviderErrorCode.INVALID_JSON`).
- **Isolamento estrito do piloto:** Apenas `SGS_432` persiste em disco; `SGS_11`, `SGS_12`, `SGS_433` e `SGS_1` seguem aquisição direta. `BRAPI.persist_allowed=False` e `YFINANCE.persist_allowed=False` permanecem invioláveis.

---

## 4. Preservação das Correções do Codex (P2)

Todas as proteções introduzidas ou verificadas pelo Codex em 02.1.2 foram mantidas e revalidadas:

- Fencing de revogação durante fetch em andamento (`test_revocation_during_provider_call_prevents_late_persistence`).
- Exigência de prova `conditional_request_sent=True` para HTTP 304 (`test_304_requires_proof_that_conditional_request_was_sent` + teste R3 com `If-None-Match` real).
- Manutenção periódica de retenção em processo ocioso (`start_retention_maintenance()` / `test_retention_is_purged_without_market_requests`).
- Escopo piloto restrito a `SGS_432` (`compose_market_data_service`).
- Validação de caminhos disjuntos, symlinks/junctions Windows e inspeção da URL do engine financeiro sem abrir o banco operacional.
- Fail-closed contra corrupção de payload/checksum, isolamento por titular e zero chamadas externas em `GET /api/v1/market/integrations/health`.

---

## 5. Medições Sintéticas e Evidências de Validação (P3)

### 5.1 Medições Sintéticas (Dados e Transporte Simulados — Não Constituem SLA Operacional)

| Cenário Sintético | Medição Observada |
| --- | --- |
| Teto `128 KiB` (`131.072 B`) com payload `60.000` chars | `total = 98.304 B` (`db=98.304`, `wal=0`, `shm=0`, `journal=0`, `ratio=0.75`, redução de `-45,7%` vs `181.096 B` em WAL) |
| Teto `256 KiB` (`262.144 B`) com payload `60.000` chars | `total = 98.304 B` (`ratio=0.375`, 18 escritas + 4 threads concorrentes sempre `<= 262.144 B`) |
| Teto `512 KiB` (`524.288 B`) com payload `60.000` chars | `total = 98.304 B` (`ratio=0.1875`) |
| `BCBSGSClient` (`SGS_432`, 30 dias, 10 requisições, upstream simulado `25 ms`) | Chamadas upstream: `10 -> 1` (`-90,0%`); miss: `38,63 ms`; média de 9 hits: `0,75 ms`; disco: `40.960 B` (`wal=0, shm=0, journal=0`) |

### 5.2 Resultados das Suítes Executadas

| Suíte | Comando / Escopo | Resultado |
| --- | --- | --- |
| Revisão Independente Codex (02.1.2) | `tests/unit/test_data_hub_02_independent_review.py` (com `xfail` removido em `test_physical_storage_never_exceeds_configured_ceiling`) | **12/12 PASSED** (0 xfail) |
| Cache Governado + Integração R3 FastAPI + Capacidade Física | `tests/unit/test_data_hub_02_market_cache.py` | **17/17 PASSED** |
| Regressão Ampliada Python (Mercado + R3 BCB/SGS + External Context + Data Hub 02 + R5 Preservação) | 21 arquivos em `tests/unit/` | **428/428 PASSED** (`24.64s`) |
| Frontend Indicadores de Saúde | `vitest run src/components/ui/IntegrationHealthSummary.test.tsx` | **3/3 PASSED** |
| Frontend Tipagem e Lint | `eslint IntegrationHealthSummary.{tsx,test.tsx}` + `npx tsc --noEmit` | **0 erros / 0 warnings** |
| Higiene Git | `git diff --check` | **OK (limpo)** |

---

## 6. Arquivos Alterados em Data Hub 02.1.3

- [market_cache_store.py](../../backend/application/services/market_cache_store.py) — `journal_mode=DELETE`, `auto_vacuum=FULL`, `max_page_count`, `_run_read`, medição integral (`db+wal+shm+journal`), reserva preventiva, despejo físico em `SQLITE_FULL` e verificação física pós-commit.
- [bcb_sgs_client.py](../../backend/infrastructure/external/bcb_sgs_client.py) — integração opcional `governed_cache_store` restrita a `series_id == "432"`, preservação exata de `body`/`retrieved_at`, suporte condicional HTTP 304 comprovado e fail-closed.
- [market_data_service.py](../../backend/application/services/market_data_service.py) — `open_bcb_sgs_client()`, suporte a `bcb_http_client_factory`, atualização de `get_integration_health()` (`pending_consumers: []`, consumidor R3 ativo e `semantic_policy_version = "data-hub-02.1.3.v1"`).
- [market.py](../../backend/api/routers/market.py) — `POST /api/v1/market/indicators/{key}/refresh` usando `market_data_service.open_bcb_sgs_client(utc_clock=now)`.
- [test_data_hub_02_independent_review.py](../../tests/unit/test_data_hub_02_independent_review.py) — remoção exclusiva do decorador `@pytest.mark.xfail` em `test_physical_storage_never_exceeds_configured_ceiling` (asserções 100% intactas).
- [test_data_hub_02_market_cache.py](../../tests/unit/test_data_hub_02_market_cache.py) — novos testes integrados FastAPI R3 (`POST /indicators/{key}/refresh` + `GET /indicators/{key}` + `GET /integrations/health`), fail-closed/304/malformed-JSON R3 e capacidade física multi-tamanho (`128 KiB`, `256 KiB`, `512 KiB`) com concorrência e migração de WAL legado.

---

## 7. Procedimento OPS Proposto (NÃO Executado — Aguarda Revisão Codex e Autorização Explícita)

1. **Diretório dedicado e disjunto (fora do repositório, do banco financeiro e da auditoria de IA):**
   - `%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`
   - Aplicar ACL Windows restritiva ao usuário proprietário (herdando padrão já utilizado na auditoria operacional R5).
2. **Variáveis de ambiente privadas (somente após aprovação OPS):**
   - `MARKET_CACHE_SQLITE_ENABLED=true`
   - `MARKET_CACHE_SQLITE_PATH=%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`
   - `MARKET_CACHE_MAX_STORE_BYTES=67108864` (64 MiB sugerido para o piloto `SGS_432`; alerta em 80%)
   - `MARKET_CACHE_MAX_ENTRIES=512`
3. **Verificações pós-ativação:**
   - `GET /api/v1/market/integrations/health` deve retornar `persistent_cache_mode="GOVERNED_SQLITE_ACTIVE"`, `pending_consumers=[]`, `verified_persistent_datasets.BCB_SGS=["SGS_432"]`, `BRAPI=[]`, `YFINANCE=[]`, `storage.journal_mode="delete"`, `storage.total_bytes <= max_store_bytes`.
   - Confirmar preservação de `database/fin_analytics.db`, Wealth D3, schema `e4b6a2c9d713` e auditoria R5 `ACTIVE`.
4. **Reversão imediata (rollback OPS):**
   - Definir `MARKET_CACHE_SQLITE_ENABLED=false` e reiniciar pelo launcher aprovado; o sistema retorna instantaneamente a `PROCESS_MEMORY_BOUNDED` sem perda de dados financeiros (cache público é 100% descartável e reconstruível).
