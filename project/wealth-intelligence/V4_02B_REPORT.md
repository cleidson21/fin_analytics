# FinAnalytics V4 — V4-02B: Transporte Real Pluggy, Custódia DPAPI e Cobertura de Investimentos

**Data:** 2027-01-01  
**Worktree:** `C:\Users\Cleidson\Pictures\fin_analytics_v4`  
**Branch:** `develop-v4` · **Baseline SHA:** `c66667eb98d9d47397b76a69a7f80149c0ef35c7` (sobre o checkpoint aprovado V4-01.3 + V4-02A.1)  
**Estado de ativação real:** `PLUGGY_LIVE_READ_ENABLED=false` (falha fechada por padrão; zero chamadas reais executadas nesta rodada; zero alteração na V3; sem staging/commit/push).

---

## 1. Funcionalidades Implementadas (P0–P3)

- **P0 — Custódia privada de credenciais (`backend/domains/v4_ledger/pluggy_credentials.py`):**
  - `WindowsDpapiCredentialStore`: criptografia nativa do Windows via **DPAPI (`CryptProtectData` / `CryptUnprotectData`, escopo do usuário, `CRYPTPROTECT_UI_FORBIDDEN`, entropia de aplicação)** gravada em `%LOCALAPPDATA%\FinAnalytics\v4\credentials\pluggy_credentials.dpapi.json` com ACL restritiva por usuário (`icacls /inheritance:r`).
  - Nenhum segredo em Git, `.env`, frontend, logs, `__repr__` ou relatórios; validação de UUID e expiração de `client_secret`; `describe_metadata()` expõe apenas metadados não sensíveis.
- **P0 & P1 — Transporte HTTP real de leitura Pluggy V2 (`backend/domains/v4_ledger/pluggy_http_transport.py`):**
  - `PluggyHttpReadTransport` implementa `PluggyTransportProtocol` sobre `https://api.pluggy.ai` com allowlist estrita de rotas somente leitura (`POST /auth`, `GET /items/{uuid}`, `GET /items/{uuid}/resources`, `GET /accounts`, `GET /bills`, `GET /categories`, `GET /v2/transactions`, `GET /v2/investments`, `GET /v2/investments/{uuid}/transactions`).
  - Gate fail-closed: sem `PLUGGY_LIVE_READ_ENABLED=true` (ou `http_requester` injetado em teste), toda operação falha com `V4PluggyLiveDisabledError` antes de ler credenciais ou abrir socket.
  - Gestão de token `apiKey` em memória (TTL de 2 h, margem preventiva de 120 s e reautenticação única em HTTP `401`), timeout por chamada (`12 s`), teto de chamadas (`40`), prazo total (`90 s`), limite de corpo (`2 MiB`), zero redirecionamentos (`3xx` recusado), retry controlado apenas em `429`/`5xx`/timeout (sem retry em `423` institucional) e paginação por **cursor opaco `next`** com validação de seletores e prevenção de loop, integrada ao `v4_sync_cursors` em `pluggy_adapter.py`.
  - Validação de identidade de item e conector: suporta Nubank Open Finance (`connector.id=612, isOpenFinance=true`) e proxy MeuPluggy (`connector.id=200, isOpenFinance=false` + verificação COMPE `260` nas contas `BANK`).
  - Preservação integral da semântica financeira V4-01.3/V4-02A.1 (compras `PENDING` no consumo observado + subtotal provisório, parcelas futuras em compromissos, pagamento de fatura sem duplicar consumo, estornos/cancelamentos separados e caixa bancário realizado distinto).
- **P2 — Sonda somente leitura de cobertura de investimentos (`run_investment_coverage_probe`):**
  - Inspeciona `GET /items/{id}` (`statusDetail.investments`, `resourcesCollectedAt`, `hasResourcesPendingAuthorization`, conector/proxy), `GET /items/{id}/resources` (recursos `VARIABLE_INCOME`, tratando explicitamente HTTP `403`/`404` no proxy MeuPluggy como `UNAVAILABLE_ON_MEUPLUGGY_PROXY`) e `GET /v2/investments` com paginação completa por cursor, devolvendo apenas contagens agregadas por `type`, `subtype` e `status` (sem valores privados).
  - Nunca interpreta lista vazia como prova de ausência de investimentos ou consentimento (`COVERAGE_UNKNOWN_EMPTY_NOT_PROOF`), distingue posições ativas, históricas, indisponíveis e parciais (`PARTIAL_VARIABLE_INCOME_MISSING`) e nunca bloqueia a sincronização bancária.
- **P3 — Contratos de patrimônio complementar (`backend/domains/v4_ledger/wealth_complement.py`):**
  - `ComplementaryPositionContract` + `reconcile_complementary_positions()` preparando a V4-04: preserva **MyProfit** como fonte complementar para ações/FIIs ausentes na Pluggy, Binance, ativos internacionais, preço médio, histórico e proventos.
  - Nunca substitui posição conhecida por zero quando ausente na coleta mais recente (`MISSING_IN_LATEST_SOURCE_NOT_ZEROED`) e nunca soma automaticamente ativos potencialmente duplicados entre Pluggy e MyProfit (`POTENTIAL_DUPLICATE_REQUIRES_SELECTION`, `auto_summed=False`).
- **Endpoint seguro de prontidão e validação de login:**
  - `GET /api/v1/v4/ledger/pluggy/readiness` em `backend/api/routers/v4_ledger.py` (somente metadados não sensíveis, `live_read_enabled=false`).
  - `frontend/src/app/login/page.tsx` ajustado para tratar erros estruturados `{detail: {message}}` e redirecionamento relativo seguro `?next=/v4/ledger`, agora homologado via Playwright no formulário real `/login`.

---

## 2. Testes e Evidências de Validação (P4)

- **Backend Pytest — 35/35 PASSED:**
  - `tests/unit/test_v4_02b_pluggy_http_and_wealth.py` (**7/7 PASSED**): roundtrip DPAPI real em `tmp_path` sem segredo em disco, expiração e redação; gate fail-closed; transporte HTTP com `POST /auth`, TTL de 2 h + refresh, retry `429`, falha recuperável `503` com retomada por cursor opaco e zero duplicidades, validação semântica de gastos/cartão/caixa/estorno/parcelas futuras; bloqueio de item divergente, COMPE proxy incompatível, limite de chamadas e HTTP `423` sem retry; sonda de investimentos em proxy MeuPluggy (404 em `/resources` + 2 páginas de renda fixa sem ações) e lista vazia não probatória; reconciliação complementar Pluggy × MyProfit sem zeragem e sem dupla contagem; endpoint `/pluggy/readiness`.
  - Suítes preservadas: `test_v4_02a_pluggy_simulated_sync.py` (**10/10**), `test_v4_01_2_regressions.py` (**5/5**), `test_v4_01_1_regressions.py` (**7/7**), `test_v4_01_core_ledger.py` (**3/3**) e `test_data_hub_04_1_reconciliation.py` (**3/3**).
- **Frontend — Vitest, ESLint e TypeScript:** **13/13 Vitest PASSED** (`login/page.test.tsx`, `v4/ledger/page.test.tsx`, `smartImportDetector.test.ts`), **0 erros ESLint**, **0 erros TypeScript (`tsc --noEmit`)**.
- **Playwright E2E isolado (`3101`/`8101`, `backend.v4_main:app` + `V4_DATABASE_URL`):** **1/1 PASSED (`7,8 s`, `EXIT v4_e2e=0`)**, homologando o formulário real `/login` (alternância de visibilidade de senha sem submit, erro de credencial inválida, autenticação válida com redirecionamento para `/v4/ledger`) + conexão simulada Nubank + sincronização + saldos + parcelas futuras + classificação inline + replay idempotente, com `0` listeners remanescentes nas portas `3101`/`8101`.

---

## 3. Manifesto de Alterações (V4-02B)

- **Criados:**
  - `backend/domains/v4_ledger/pluggy_credentials.py`
  - `backend/domains/v4_ledger/pluggy_http_transport.py`
  - `backend/domains/v4_ledger/wealth_complement.py`
  - `tests/unit/test_v4_02b_pluggy_http_and_wealth.py`
  - `project/wealth-intelligence/V4_02B_REPORT.md`
- **Modificados:**
  - `backend/domains/v4_ledger/pluggy_adapter.py` (suporte a `cursor_token` opaco e `reset_budget()` por execução de sync)
  - `backend/api/routers/v4_ledger.py` (rota read-only não sensível `GET /api/v1/v4/ledger/pluggy/readiness`)
  - `frontend/src/app/login/page.tsx` (tratamento de erro estruturado e redirect relativo seguro `?next=`)
  - `frontend/e2e/v4-01-ledger.spec.ts` (homologação do formulário `/login` + jornada simulada completa)

---

## 4. Procedimento para o Primeiro Piloto Real Nubank (Aguardando Autorização)

| Parâmetro | Política padrão aprovada |
|---|---|
| **Ativação** | `PLUGGY_LIVE_READ_ENABLED=false` por padrão; ativar somente após revisão independente do Codex e autorização expressa do titular. |
| **Custódia** | Salvar `clientId` e `clientSecret` localmente via `WindowsDpapiCredentialStore.save()` em `%LOCALAPPDATA%\FinAnalytics\v4\credentials\pluggy_credentials.dpapi.json` (DPAPI + ACL do usuário). Nunca inserir em `.env`, Git ou frontend. |
| **Escopo e janela** | Item Nubank autorizado único (`connector.id=612` ou proxy `200` com prova COMPE `260`); recursos `ACCOUNTS`, `BALANCES`, `TRANSACTIONS`, `BILLS`, `INVESTMENTS`; janela inicial de **90 dias** (`tx_window_days=90`). |
| **Limites operacionais** | `timeout_seconds=12`, `max_calls=40` por execução, `max_wall_seconds=90`, `page_size=200`, `max_pages_per_account=10`, `max_retries=2` (somente `429`/`5xx`/timeout; `423` interrompe imediatamente). |
| **Diagnóstico patrimonial** | Executar primeiro `run_investment_coverage_probe()` em modo somente leitura para auditar `statusDetail.investments`, `/resources` (ou indisponibilidade no proxy MeuPluggy) e contagens agregadas de `/v2/investments`. Independentemente de renda variável incompleta, prosseguir normalmente com a sincronização bancária/cartões e manter MyProfit como fonte complementar até a V4-04. |
