# FINANALYTICS V3 — DATA HUB 02.1.5: CORREÇÃO DEFINITIVA DA CAPACIDADE FÍSICA DO CACHE

- **Data:** 2026-12-30
- **Escopo:** Correção definitiva do único bloqueio restante apontado em [DATA_HUB_02_1_4_REPORT.md](research/DATA_HUB_02_1_4_REPORT.md) — pico físico `db + journal` durante transações SQLite (`189.104 B > 131.072 B`) reproduzido em [test_data_hub_02_1_4_independent_review.py](../../tests/unit/test_data_hub_02_1_4_independent_review.py).
- **Restrições preservadas:** Nenhuma alteração em Data Hub 01, banco operacional, serviços, certificados, gates (`MARKET_CACHE_SQLITE_ENABLED=false`), `.env`, frontend/Playwright ou `git commit`/`git push`. As asserções de [test_data_hub_02_1_4_independent_review.py](../../tests/unit/test_data_hub_02_1_4_independent_review.py) permaneceram 100% intocadas.

---

## 1. Causa-Raiz

1. `PRAGMA max_page_count` limita apenas o arquivo `.sqlite`, não a soma física `.sqlite + -journal + -wal + -shm`. Em modo `DELETE` com atomicidade em disco, modificar/evictar $N$ páginas exige gravar no rollback journal até $512 + N \cdot (\text{page\_size} + 8)$ bytes **antes do `COMMIT`**.
2. Como `max_page_count` era calculado sobre `max_store_bytes // page_size` (100% do teto) e a evicção LRU ocorria dentro da mesma transação do `INSERT`, um banco próximo do teto duplicava sua pegada durante o `DELETE + INSERT` (`98.304 B` de `.sqlite` + `90.800 B` de `-journal` = `189.104 B > 131.072 B`).
3. A verificação física existia apenas após o `COMMIT`, quando o `-journal` já havia sido removido.

---

## 2. Solução Implementada ([market_cache_store.py](../../backend/application/services/market_cache_store.py))

Mantidos intactos `PRAGMA journal_mode=DELETE` (recuperação após crash em disco, sem journal em memória), `PRAGMA auto_vacuum=FULL`, integridade SHA-256, leases multiprocesso, revogação, HTTP 304 condicional e escopo piloto restrito a `SGS_432`:

1. **Orçamento preventivo de páginas com reserva formal de rollback journal (`_compute_safe_max_page_count`):**
   - `page_size = 1024` para limites `< 256 KiB` (schema inicial `~10 KiB`) e `4096` para `>= 256 KiB`.
   - `journal_fixed_reserve = 512 + 4096 + page_size` (cabeçalho SQLite + alinhamento de setor + 1 página de margem).
   - `max_page_count = max(12, (max_store_bytes - journal_fixed_reserve) // (2 * page_size + 8))`, aplicado no kernel SQLite via `PRAGMA max_page_count`.
   - Garante matematicamente que, mesmo no pior caso (100% das páginas do banco modificadas na mesma transação), `db_bytes + journal_bytes <= max_store_bytes`.
   - `measure_storage_bytes()` continua medindo integralmente `.sqlite + -wal + -shm + -journal` e agora expõe também `max_db_bytes` e `journal_reserve_bytes`.
2. **Separação da evicção LRU preventiva antes do `INSERT`:**
   - Antes de iniciar o `INSERT`, páginas excedentes são liberadas em transações pequenas e separadas (`auto_vacuum=FULL` encolhe o arquivo no `COMMIT`), evitando que `DELETE` e `INSERT` acumulem um rollback journal combinado.
3. **Guarda física ao vivo antes do `COMMIT` (`_LiveCeilingExceededError`):**
   - Dentro de `_tx()` (antes do `COMMIT`, com `-journal` ativo em disco), verifica `measure_storage_bytes()["total_bytes"] <= max_store_bytes`; se exceder, executa `ROLLBACK` limpo, tenta evicção LRU e recusa com `CacheReadState.UNAVAILABLE` (`STORAGE_CAPACITY_EXCEEDED`) caso não haja espaço.
4. **Codificação `zlib` sem perdas e transparente para payloads `>= 512 B` (`_encode_stored_payload` / `_decode_stored_payload`):**
   - Aplicada somente quando reduz estritamente os bytes armazenados; SHA-256 cobre exatamente o payload armazenado (adulteração em disco continua falhando fechada) e a descompressão impõe limite estrito `<= max_payload_bytes` (proteção contra zip-bomb).

---

## 3. Maiores Picos Físicos Observados (Medidos Antes do `COMMIT`, com `-journal` Ativo)

| Cenário | Limite (`max_store_bytes`) | Orçamento DB (`max_db_bytes`) | Reserva Journal | Maior Pico Vivo (`db + journal + wal + shm`) | Uso do Teto |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Teste adversarial Codex 02.1.4** (`60k "A"` → `60k "B"`) | `131.072 B` (128 KiB) | `62.464 B` | `68.608 B` | **`21.040 B`** (`db=14.336`, `j=6.704`; antes: `189.104 B`) | **16,1%** |
| **Stress incompressível** (base64 randômico: 6 inserts + evicção + update pós-TTL + expurgo) | `131.072 B` (128 KiB) | `62.464 B` | `68.608 B` | **`66.224 B`** (`db=43.008`, `j=23.216`) | **50,5%** |
| **Stress incompressível** (base64 randômico: 6 inserts + evicção + update pós-TTL + expurgo) | `262.144 B` (256 KiB) | `122.880 B` | `139.264 B` | **`123.456 B`** (`db=90.112`, `j=33.344`) | **47,1%** |
| **Stress incompressível** (base64 randômico: 6 inserts + evicção + update pós-TTL + expurgo) | `524.288 B` (512 KiB) | `253.952 B` | `270.336 B` | **`279.216 B`** (`db=188.416`, `j=90.800`) | **53,3%** |

Em todos os cenários (incluindo escrita concorrente multiprocesso em `256 KiB` com 2 processos filhos amostrando `db + journal` antes do `COMMIT`), `wal_bytes == 0`, `shm_bytes == 0` e o pico físico permaneceu estritamente abaixo do teto configurado.

---

## 4. Testes Aprovados

| Suíte | Arquivos / Escopo | Resultado |
| --- | --- | --- |
| **Direcionada Data Hub 02** | [test_data_hub_02_1_4_independent_review.py](../../tests/unit/test_data_hub_02_1_4_independent_review.py) (2/2, sem alterações), [test_data_hub_02_independent_review.py](../../tests/unit/test_data_hub_02_independent_review.py) (12/12), [test_data_hub_02_market_cache.py](../../tests/unit/test_data_hub_02_market_cache.py) (18/18, incluindo novo `test_dh02_1_5_p1_live_journal_ceiling_across_sizes_updates_purge_multiprocess_and_crash`) | **32/32 PASSED** (`7,67 s`) |
| **Regressão ampliada pertinente** | 22 arquivos Python em `tests/unit/` (Data Hub 02, Mercado, R3 BCB/SGS, External Context e Preservação R5) | **431/431 PASSED** (`22,25 s`) |
| **Higiene Git** | `git diff --check` | **OK (exit 0)** |

---

## 5. Arquivos Alterados em Data Hub 02.1.5

- [backend/application/services/market_cache_store.py](../../backend/application/services/market_cache_store.py)
- [tests/unit/test_data_hub_02_market_cache.py](../../tests/unit/test_data_hub_02_market_cache.py)
- [project/wealth-intelligence/DATA_HUB_02_1_5_REPORT.md](../../project/wealth-intelligence/DATA_HUB_02_1_5_REPORT.md)

---

## 6. Veredito

- **GO** para revisão final do Codex, Checkpoint seletivo 03A e subsequente autorização OPS do piloto `SGS_432` (64 MiB com reserva de journal de ~30,5 MiB e orçamento DB de ~33,5 MiB, garantindo teto físico durante toda a transação).
