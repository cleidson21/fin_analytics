# FINANALYTICS V3 — DATA HUB 02.1.1 REPORT
## Integração Efetiva do Cache Governado, Correções Adversariais e Preparação OPS

**Data:** 21/12/2026
**Baseline Git:** `develop` / `origin/develop` (`f9ba7827a7f4ab83fb5f2b2d71e78264e1e9071b`)
**Schema financeiro preservado:** `e4b6a2c9d713` (zero migrations Alembic no banco financeiro; zero provisionamento operacional; zero alteração nos arquivos do Data Hub 01 sob revisão do Codex)
**Veredito proposto para nova revisão independente do Codex:** **`PRONTO PARA REVISÃO FOCALIZADA DO CODEX (AMBIENTE SINTÉTICO / PRÉ-PROVISIONAMENTO OPS)`** — todos os **5/5** testes `xfail(strict=True)` de [test_data_hub_02_independent_review.py](../../tests/unit/test_data_hub_02_independent_review.py) viraram **`5/5 [XPASS(strict)]`** após as correções e agora passam integralmente (**7/7 PASSED** no arquivo independente; **66/66 PASSED** na suíte combinada mercado + R5) sem enfraquecer asserções. O cache SQLite operacional permanece **desativado por padrão** até autorização OPS explícita.

---

## 1. Integração Efetiva no `MarketDataService` (P0)

Sem criar serviço paralelo, o `MarketDataService` existente ([market_data_service.py](../../backend/application/services/market_data_service.py)) passou a integrar diretamente o `GovernedMarketCacheStore`:

```
MarketDataService (instância composta via compose_market_data_service)
  ├─ Operacional padrão (MARKET_CACHE_SQLITE_ENABLED=false):
  │    cache_store = None -> PROCESS_MEMORY_BOUNDED (cache SQLite inativo por padrão)
  └─ Composição habilitada em ensaio / futuro OPS (MARKET_CACHE_SQLITE_ENABLED=true + path disjunto):
       cache_store = GovernedMarketCacheStore(validated_path)
         ├─ get_bcb_series_observation("SGS_432") -> aquisição simulada -> cache SQLite -> validação Decimal/SHA-256 -> resposta -> 2ª consulta cache HIT (persisted=True, 0 chamadas extras)
         ├─ get_bcb_series_observation("SGS_433") -> série não verificada -> somente memória (persisted=False, 0 linhas no SQLite)
         └─ get_cvm_public_facts("PETROBRAS_DFP_2025") -> dataset ODbL verificado -> cache SQLite -> 2ª consulta cache HIT
```

- **Saúde efetiva (`GET /api/v1/market/integrations/health`):** agora expõe `effective_composition` (`cache_store_attached`, `active_consumers`, `first_eligible_dataset`, `verified_persistent_datasets`, `storage` real em bytes `.sqlite`/`-wal`/`-shm` e `store_stats` reais de `hits`/`misses`/`corruption_detected`/`retention_purged`). Quando desativado por padrão, relata honestamente `persistent_cache_mode="PROCESS_MEMORY_BOUNDED"`, `cache_store_attached=False`, `active_consumers=[]`, `storage=None`.

---

## 2. Matriz de Correções dos Achados Adversariais (P1)

| Prioridade | Achado (DATA_HUB_02_1_INDEPENDENT_REVIEW.md) | Correção implementada | Evidência de teste |
|---|---|---|---|
| **P0** | **Composição inativa** (`MarketDataService` sem consumidor ligado ao `cache_store`) | `compose_market_data_service(...)` com guard de caminho disjunto + consumidores reais `get_bcb_series_observation("SGS_432")` e `get_cvm_public_facts("PETROBRAS_DFP_2025")` roteando pelo `cache_store` + `effective_composition` em `/market/integrations/health`. | `test_dh02_1_1_p0_effective_market_data_service_journey_and_health` (**PASSED**). |
| **P0** | **Retenção física não expurgada** (registro permanecia em disco após 31 dias) | Separação explícita de 3 relógios (`expires_at` freshness, `max_stale_until` tolerância stale, `retain_until` retenção física) + `purge_expired_retention(source=..., checkpoint_wal=...)` transacional chamado automaticamente em `get_source_diagnostics` e `read_or_fetch`. | `test_retention_limit_removes_expired_persisted_observation` (**PASSED** — anteriormente `xfail(strict=True)`). |
| **P1** | **Deduplicação entre instâncias e processos** (2 instâncias e 2 processos executavam 2 chamadas upstream) | Tabela `market_acquisition_leases` com aquisição atômica em transação `BEGIN IMMEDIATE` curta (fechada **antes** da chamada de rede!), espera em polling para seguidores, recuperação automática após expiração de lease (queda abrupta `os._exit(1)`) e **fencing por `lease_token`** contra finalização tardia. | `test_two_instances_share_single_flight` (**PASSED**), `test_two_processes_share_single_flight` (**PASSED**), `test_no_sqlite_write_transaction_during_provider_call` (**PASSED**) e `test_dh02_1_1_p1_abrupt_process_crash_lease_takeover_and_late_completion_fencing` (**PASSED**). |
| **P1** | **Payload corrompido lançava exceção** (`payload_json='{'`) | Verificação fail-closed em `_load_entry`: JSON dict, identidade `(source, contract_version, category, adjustment)`, `Decimal` finito e checksum `integrity_sha256` da linha. Em corrupção ou adulteração, isola/apaga a linha e retorna `CacheReadState.UNAVAILABLE` (`CACHE_ENTRY_CORRUPTED`) sem entregar dado adulterado e sem chamar o provedor. | `test_corrupt_persistent_payload_fails_closed` (**PASSED**) + `test_dh02_1_1_p1_revocation_tamper_clock_regression_capacity_and_disjoint_path` (**PASSED** — adulteração de `value_decimal`). |
| **P1** | **HTTP 304 renovava freshness sem validador** | `NOT_MODIFIED` só estende freshness quando há `ETag` ou `Last-Modified` validado na entrada armazenada, o validador retornado (se presente) coincide e `retain_until > now`. Sem base verificável, falha fechado com `UNAVAILABLE` (`UNGROUNDED_304_NOT_MODIFIED`). | `test_304_without_validator_does_not_extend_freshness` (**PASSED**). |
| **P1** | **Revogação em runtime, capacidade em bytes e recuo de relógio** | `revoke_source(src)` apaga todas as entradas persistidas/memória e bloqueia imediatamente (`BLOCKED`, `SOURCE_RIGHTS_REVOKED`). Limites `max_payload_bytes=1 MiB` e `max_store_bytes=256 MiB` (alerta 80%, `measure_storage_bytes()` sobre `.sqlite`/`-wal`/`-shm`, despejo LRU). Proteção contra recuo abrupto do relógio (`max_clock_backward_skew_seconds`). | `test_dh02_1_1_p1_revocation_tamper_clock_regression_capacity_and_disjoint_path` (**PASSED**). |

---

## 3. Licenciamento, Primeira Fonte Elegível e Limites (P2)

Incorporadas integralmente as conclusões documentais de [DATA_HUB_02_1_INDEPENDENT_REVIEW.md](research/DATA_HUB_02_1_INDEPENDENT_REVIEW.md):

| Fonte / Conjunto | Política aplicada | Limites e observações |
|---|---|---|
| **Primeira fonte elegível para ativação futura: `BCB_SGS:SGS_432`** (Meta Selic definida pelo Copom — recurso JSON) | `AUTHORIZED_PUBLIC_OFFICIAL` (`persist_allowed=True`, conjunto individualmente verificado com licença ODbL em 22/12/2026) | TTL de freshness: `6h`; tolerância `max_stale`: `72h`; retenção física máxima com expurgo obrigatório: `30 dias`; atribuição obrigatória; uso estritamente informativo (nunca altera gates patrimoniais, proventos, preço certificado ou Planning/FIRE). |
| **Demais séries BCB/SGS** (ex.: `SGS_433` IPCA, `SGS_1` PTAX, `SGS_12` CDI) | `PENDING_TERMS_VERIFICATION` no nível do conjunto (**somente memória**) | Permanecem com `persisted=False` (0 linhas no SQLite) até conferência individual da licença/recurso de cada série. |
| **CVM Dados Abertos verificados (`FCA`, `DFP`, `IPE`)** | `AUTHORIZED_PUBLIC_OFFICIAL` apenas para os datasets ODbL verificados | Atribuição obrigatória por dataset; retenção física máxima `30 dias`; documentos individuais de outras superfícies CVM não herdam persistência automática. |
| **brapi.dev (`BRAPI`)** | **`persist_allowed=False` (`HOLD` / `PENDING_TERMS_VERIFICATION`)** | Apenas cache limitado em memória por processo; quota local separada da franquia oficial. |
| **Yahoo Finance (`YFINANCE`)** | **`persist_allowed=False` (`HOLD` / `PROHIBITED_BY_POLICY`)** | Uso estritamente auxiliar/legado em memória; nunca autoridade financeira nem fallback automático. |

---

## 4. Preparação OPS e Configuração Segura (P4 — Sem Provisionamento)

Nenhuma alteração operacional foi executada; o guia abaixo consolida a configuração segura para autorização OPS futura coordenada com o Codex:

1. **Caminho dedicado e disjunção obrigatória:**
   - Destino proposto: `%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`.
   - `validate_disjoint_market_cache_path(...)` recusa caminhos relativos, symlinks/reparse points e qualquer sobreposição com `database\` (banco financeiro `fin_analytics.db`) ou `%LOCALAPPDATA%\FinAnalytics\security\ai-audit\` (auditoria HMAC R5).
   - **Zero migration Alembic** no banco financeiro (`e4b6a2c9d713` intocado); o store cria seu próprio schema reconstruível.
2. **Capacidade, retenção e expurgo:**
   - Teto padrão: `MARKET_CACHE_MAX_STORE_BYTES=268435456` (**256 MiB** incluindo `.sqlite`, `-wal` e `-shm`, alerta em **80%**), teto secundário `MARKET_CACHE_MAX_ENTRIES=512`, limite por observação `1 MiB`.
   - Retenção física máxima de **30 dias** com expurgo transacional (`purge_expired_retention`) e `PRAGMA wal_checkpoint(TRUNCATE)` fora de janelas de rede (no fechamento/rotina de limpeza).
3. **Recuperação de falha e corrupção:**
   - Queda abrupta durante aquisição: lease expira em `lease_ttl_seconds` (`15s` padrão), outro processo assume atomicamente sem corrupção e qualquer finalização tardia é descartada por `lease_token`.
   - Corrupção de entrada: isolada/removida com resposta `UNAVAILABLE` (`CACHE_ENTRY_CORRUPTED`). Corrupção de arquivo SQLite: suspender apenas `MARKET_CACHE_SQLITE_ENABLED=false`, preservar diagnóstico técnico mínimo e recriar arquivo limpo — zero impacto no banco financeiro.
4. **Configuração pelo launcher privado e rollback imediato:**
   - Ativação futura (somente após autorização): definir `MARKET_CACHE_SQLITE_ENABLED=true` e `MARKET_CACHE_SQLITE_PATH=%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite` exclusivamente no launcher privado (com ACL restrita ao titular e `SYSTEM`).
   - **Rollback:** definir `MARKET_CACHE_SQLITE_ENABLED=false` (ou remover a variável) no launcher privado e reiniciar na janela OPS autorizada → retorno imediato a `PROCESS_MEMORY_BOUNDED`, sem tocar no banco financeiro, auditoria R5 ou séries R3.

---

## 5. Validação Executada (P3)

| Camada | Escopo / Comando | Resultado |
|---|---|---|
| **Baseline antes da correção** | `pytest test_data_hub_02_market_cache.py test_data_hub_02_independent_review.py -q -p no:cacheprovider` | `13 passed, 5 xfailed` |
| **Prova pré-remoção xfail** | `pytest test_data_hub_02_independent_review.py -v -p no:cacheprovider` (com `@pytest.mark.xfail(strict=True)`) | **`5/5 [XPASS(strict)]` + `2/2 PASSED`** |
| **Suíte completa mercado + Codex + R5** | `pytest test_data_hub_02_independent_review.py tests/unit/*market*.py test_r5_9_1_operational_timeout.py test_r5_8_context_compaction.py -v -p no:cacheprovider` | **`66 passed, 0 failed, 0 xfailed`** (incl. multiprocesso real, queda abrupta `os._exit(1)`, fencing, corrupção, 304 sem validador, revogação, caminho disjunto e R5) |
| **Python — Sintaxe & Git** | `py_compile` + `git diff --check` | **OK (exit 0)**; arquivos Data Hub 01 100% preservados |
| **Frontend — ESLint, TS, Vitest e Playwright** | `IntegrationHealthSummary` + Configurações, Investimentos, Alocação, Monitor e Central de Inteligência (`e2e/data-hub-02.spec.ts`) | **ESLint `0`**, **`tsc --noEmit` `0`**, **Vitest `5/5` arquivos (`15/15` testes)**, **Playwright `2/2` aprovados (`13,0s`)**, zero erros de hidratação e overflow ≤ 2px em `390×844`. |
