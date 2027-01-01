# FinAnalytics V4 — V4-02B.1: Reavaliação Arquitetural, Otimização e Integração `LIVE_READ`

**Data:** 2027-01-01  
**Worktree:** `C:\Users\Cleidson\Pictures\fin_analytics_v4` (`develop-v4`)  
**Baseline publicado:** `a3c1fb1ee54cca6f5aa9b58c1e211ec81a93ebc7`  
**Schema Alembic V4:** `v4_002` (upgrade preservando `v4_001` intacto)  
**Execução real Pluggy:** **0 chamadas reais** (`PLUGGY_LIVE_READ_ENABLED=false` por padrão, fail-closed)

---

## 1. Revalidação da Documentação Oficial da Pluggy (P0)

Foram revalidados na documentação oficial (`docs.pluggy.ai`) os contratos efetivamente usados pela V4:

| Recurso / Fluxo | Contrato Oficial Verificado | Aplicação na V4-02B.1 |
|---|---|---|
| Autenticação | `POST /auth` com `clientId` + `clientSecret` retorna `apiKey` com TTL de **2 horas**; renovação proativa antes da expiração. | Mantido em `PluggyHttpReadTransport` com renovação preventiva (120 s de margem) e bloqueio de redirects (`follow_redirects=False`). |
| Transações V2 | `GET /v2/transactions` com `accountId`, `dateFrom` (sem `dateTo`, para incluir parcelas futuras `PENDING`) e paginação por cursor opaco `next`. | **Corrigido:** `v4_sync_cursors.window_from_date` congela o `dateFrom` da janela em curso para que retomadas em dias seguintes preservem exatamente o seletor da paginação iniciada. |
| Parcelamentos | `creditCardMetadata` (`installmentNumber`, `totalInstallments`, `purchaseDate`, `billForecastDate`); no Nubank, faturas fechadas (`bills`) podem vir ausentes e transações futuras chegam como `PENDING`. | Preservada a separação entre compra parcelada, parcela do período (`provisional_card_spending`) e parcela futura (`OBSERVED_FUTURE_INSTALLMENT`), sem fabricar vencimento oficial. |
| Investimentos V2 | `GET /v2/investments` é escopado por **`itemId`** (não garante `accountId` por posição). | **Corrigido:** sincronização bancária `LIVE_READ` não assume `accountId` em investimentos; a cobertura de investimentos é avaliada via sonda sanitizada dedicada (`v4_investment_probes`), sem bloquear contas/saldos/transações bancárias. |
| Recursos do Item | `GET /items/{id}/resources` lista recursos/produtos (incluindo `VARIABLE_INCOME`), mas em proxy MeuPluggy pode retornar HTTP 200 indicando indisponibilidade do endpoint. | Mantida detecção explícita de indisponibilidade no proxy (sem confundir com ausência de ativos) e verificação COMPE `260` para Nubank. |

---

## 2. Decisões Arquiteturais Reavaliadas: Preservadas vs. Substituídas (P1–P3)

### Soluções preservadas (endurecimentos válidos da revisão independente V4-02B)
1. **Custódia nativa Windows DPAPI com DACL por SID** (`pluggy_credentials.py`): mantida integralmente a verificação estrita por SID do usuário atual (sem depender de nomes localizados de grupos) e permissões restritivas no diretório e arquivo do cofre.
2. **Orçamento rígido de piloto** (`PluggyTransportPolicy`): mantidos **40 chamadas HTTP**, **90 s** de janela total, timeout de **15 s**, máximo de **2 retries** (respeitando `Retry-After` sem encurtar silenciosamente) e janela de **90 dias** — sem afrouxamento silencioso.
3. **Semântica financeira aprovada** (`service.py` + `classifier.py`): mantida a projeção por período e moeda (`observed_spending`, `provisional_card_spending`, `observed_refunds`, `settled_inflows`, `settled_outflows`, `settled_bill_payments`), o uso de `operationType` (`ESTORNO`, `CASHBACK`, `PAGAMENTO_FATURA`) e a proteção de `USER_OVERRIDE`.
4. **Integridade relacional e isolamento por titular**: mantidos os triggers imutáveis de `v4_observations`, as FKs compostas `(owner_id, ...)` e a recusa de bancos mistos V3/V4.
5. **Complementaridade MyProfit** (`wealth_complement.py`): mantido o contrato explícito que impede zerar `average_price` ausente ou somar automaticamente posições entre Pluggy e MyProfit.

### Soluções simplificadas, integradas ou corrigidas
1. **Fim do caminho paralelo `LIVE_READ` vs. `SIMULATED`** (`pluggy_adapter.py` + `v4_ledger.py`): o adaptador foi unificado (`register_pluggy_connection`, `sync_pluggy_connection`, `revoke_owner_connection`). Antes da V4-02B.1, `PluggyHttpReadTransport` não estava ligado às rotas FastAPI nem ao schema (`v4_001` bloqueava `transport_mode='LIVE_READ'` por `CHECK`). Agora `SIMULATED` e `LIVE_READ` compartilham o mesmo pipeline de ingestão, classificação e cursor, mantendo a separação estrita de autorização (`sync_live_read` ≠ `sync_simulated` ≠ `ingest_synthetic`).
2. **Migration incremental `v4_002` preservando `v4_001`** (`v4_002_live_read_and_probe.py` + `migrations/env.py` + `schema.py`): em vez de reescrever `v4_001`, foi adicionada a revisão `v4_002` usando o procedimento oficial de 12 etapas do SQLite (`PRAGMA foreign_keys=OFF` fora da transação + `CREATE _new -> COPY -> DROP old -> RENAME _new` + `PRAGMA foreign_key_check`), evitando que o SQLite 3.26+ reescrevesse as FKs das tabelas filhas. Bancos `v4_001` populados são atualizados com preservação de dados, FKs compostas e triggers.
3. **Eliminação de inspeções redundantes de schema por requisição** (`schema.py`): `ensure_v4_schema_ready(db)` passa a registrar `db.info["v4_schema_verified"]` após a primeira verificação íntegra na sessão SQLAlchemy, preservando a validação completa por sessão sem repetir ~18 `PRAGMA`/`sqlite_master` em cada subchamada interna.
4. **Eliminação de N+1 na ingestão e classificação** (`service.py` + `classifier.py`): pré-carregamento em lote por página (`ClassificationContext`, hashes de observações existentes, transações por `(account_id, external_record_id)` e pares de reconciliação por `(occurred_on, currency_code)`), sentinela `_UNSET_OP` evitando consulta per-row em `v4_observations`, e flag `is_new_tx=True` evitando `db.get()` duplo por nova transação.
5. **Eliminação de revisões espúrias** (`service.py`): atualizações que alteram apenas `source_updated_at`/`source_version` (sem mudança em campos financeiros/metadados materiais) não gravam linhas desnecessárias em `v4_transaction_revisions`.
6. **Reuso de sessão verificada na sonda de investimentos** (`pluggy_http_transport.py`): quando `include_investment_probe=true` acompanha a sincronização bancária, `run_investment_coverage_probe(..., reuse_verified_session=True)` reaproveita o `apiKey` e o item já validado na mesma janela, economizando ~3–4 chamadas HTTP dentro do orçamento de 40 chamadas.

---

## 3. Otimizações Medidas (P4)

Medição objetiva em SQLite descartável (`v4_002`) com página de **150 transações** (`tests/unit/test_v4_02b_1_live_read_e2e.py` e benchmark reproduzível):

| Cenário Medido | Antes (V4-02B) | Depois (V4-02B.1) | Ganho |
|---|---:|---:|---|
| Ingestão inicial de 150 transações (SQL) | ~1.650–1.800+ queries (~11–12/tx) | **633 queries** (**292,6 ms**) | **~64% menos queries** (0 `SELECT` N+1/tx) |
| Replay idempotente de 150 transações (SQL) | ~315+ queries | **15 queries** (**27,9 ms**) | **~95% menos queries** (`O(1)` por página) |
| 10 chamadas `ensure_v4_schema_ready(db)` na mesma sessão | ~180 `PRAGMA`/`sqlite_master` | **0 queries** adicionais | **100% eliminado** dentro da sessão |
| Bump apenas de `updatedAt` sem mudança material | +1 linha `v4_transaction_revisions` | **0 revisões** (`transactions_replayed=1`) | Histórico limpo |
| Sonda de investimentos junto ao sync bancário | Reautentica + revalida `/items/{id}` + `/accounts` | Reutiliza sessão/item verificados | **-3 a -4 chamadas HTTP** no orçamento de 40 |

---

## 4. Experiência do Usuário e Assistente Privado de Credenciais (P7)

- **Interface `/v4/ledger`** ([page.tsx](file:///C:/Users/Cleidson/Pictures/fin_analytics_v4/frontend/src/app/v4/ledger/page.tsx)):
  - Distinção visual inequívoca entre **`Dados reais · Pluggy LIVE`** e **`Conexão simulada · sem efeito em saldo/orçamento`** (nunca mistura ou apresenta dados simulados como reais).
  - Painel expansível **`Configurar Pluggy`** (recolhido por padrão, zero poluição visual) guiando o fluxo em 4 passos: *1. Credenciais no cofre local (Windows DPAPI)* → *2. Conectar Nubank (Item ID)* → *3. Sincronizar* → *4. Acompanhar finanças*.
  - Campo de `Client Secret` com alternância `Eye`/`EyeOff`, limpeza imediata do estado em memória após salvar e zero persistência em `localStorage`/`sessionStorage`.
  - Quando `PLUGGY_LIVE_READ_ENABLED=false`, o painel informa o bloqueio seguro e orienta sobre o assistente privado.
  - Aba **Posições observadas** exibe o diagnóstico sanitizado `v4_investment_probes` (veredito em pt-BR, tipos observados, data e chamadas usadas) com aviso explícito da complementaridade com o **MyProfit**.
- **Assistente privado PowerShell** ([v4_setup_pluggy_credentials.ps1](file:///C:/Users/Cleidson/Pictures/fin_analytics_v4/scripts/v4_setup_pluggy_credentials.ps1)):
  - Lê `Client ID` e `Client Secret` via `Read-Host -AsSecureString` e envia via `stdin` para `python -m backend.domains.v4_ledger.pluggy_credentials --stdin` (nunca passa segredos em argumentos de linha de comando, `.env`, Git ou stdout).

---

## 5. Resultados de Validação (P8)

| Suíte / Verificação | Resultado | Escopo Coberto |
|---|---|---|
| **Pytest V4 Completo** (`7` arquivos) | **51/51 PASSED** (`34,57 s`) | `test_v4_02b_1_live_read_e2e.py` (4/4), `test_v4_02b_pluggy_http_and_wealth.py` (19/19), `test_v4_02a_pluggy_simulated_sync.py` (10/10), `test_v4_01_2_regressions.py` (5/5), `test_v4_01_1_regressions.py` (7/7), `test_v4_01_core_ledger.py` (3/3), `test_data_hub_04_1_reconciliation.py` (3/3). |
| **Vitest Frontend** (`3` arquivos) | **18/18 PASSED** (`5,12 s`) | `v4/ledger/page.test.tsx` (2/2: fluxo simulado + fluxo `LIVE_READ`/DPAPI/probe), `login/page.test.tsx` (7/7), `smartImportDetector.test.ts` (9/9). |
| **ESLint + TypeScript** | **0 erros / 0 warnings** | `eslint` nos arquivos modificados + `npx tsc --noEmit` no workspace frontend. |
| **Playwright E2E isolado** (`3101`/`8101`) | **1/1 PASSED** (`7,7 s`) | `_temp/v4-dev/run_v4_e2e.py` contra `backend.v4_main:app` + Next.js + SQLite `v4_002` limpo (`/login` + `/v4/ledger`). Portas `3101`/`8101` encerradas após o teste. |
| **Higiene Git & Isolamento V3** | **OK** | `git diff --check` limpo; zero processos pendentes em `3101`/`8101`; checkout V3 (`fin_analytics_v2`) inalterado; nenhum staging/commit/push executado. |

---

## 6. Limitações Reais Conhecidas da Pluggy (Preservadas Transparentemente)

1. **Nubank — faturas fechadas (`bills`):** podem retornar ausentes; o sistema nunca sintetiza vencimento oficial nem marca como fatura fechada.
2. **Nubank — transações `PENDING` e parcelas futuras:** compras do período entram em `observed_spending` com parcela `provisional_card_spending` explicitada; parcelas futuras ficam segregadas em `OBSERVED_FUTURE_INSTALLMENT`.
3. **Nubank — `providerId` ausente e preço médio ausente:** reconexões são sinalizadas como candidatas sem sobrescrever histórico; custo/preço médio ausente é mantido `null` (nunca convertido para `0`).
4. **Investimentos via MeuPluggy / Nubank:** cobertura de renda variável pode ser parcial ou indisponível no proxy (`/items/{id}/resources` retornando indisponibilidade em HTTP 200). O **MyProfit** permanece como fonte complementar canônica para renda variável, preço médio, proventos e posição consolidada.

---

## 7. Manifesto Seletivo de Arquivos Alterados/Criados na V4-02B.1

### Criados
- `backend/domains/v4_ledger/migrations/versions/v4_002_live_read_and_probe.py`
- `scripts/v4_setup_pluggy_credentials.ps1`
- `tests/unit/test_v4_02b_1_live_read_e2e.py`
- `project/wealth-intelligence/V4_02B_1_REPORT.md`

### Modificados
- `backend/domains/v4_ledger/migrations/env.py`
- `backend/domains/v4_ledger/models.py`
- `backend/domains/v4_ledger/schema.py`
- `backend/domains/v4_ledger/authorization.py`
- `backend/domains/v4_ledger/classifier.py`
- `backend/domains/v4_ledger/service.py`
- `backend/domains/v4_ledger/pluggy_credentials.py`
- `backend/domains/v4_ledger/pluggy_http_transport.py`
- `backend/domains/v4_ledger/pluggy_adapter.py`
- `backend/api/routers/v4_ledger.py`
- `frontend/src/app/v4/ledger/page.tsx`
- `frontend/src/app/v4/ledger/page.test.tsx`
- `tests/unit/test_v4_01_1_regressions.py`
- `tests/unit/test_v4_01_core_ledger.py`

*(Demais arquivos pendentes no worktree pertencem ao baseline V4-01.3/V4-02A/V4-02B preservado integralmente.)*

---

## 8. Procedimento Exato para o Primeiro Piloto Real Nubank (Somente Após Autorização)

> **Pré-condição obrigatória:** autorização expressa do titular. Nenhuma etapa abaixo foi executada nesta rodada.

1. **Preparar banco SQLite isolado da V4** (nunca apontar para o banco operacional V3):
   ```powershell
   $env:V4_DATABASE_URL = "sqlite:///C:/Users/Cleidson/AppData/Local/FinAnalytics/v4/v4_pilot.sqlite"
   .\.venv\Scripts\python.exe -c "from pathlib import Path; from backend.domains.v4_ledger.schema import init_v4_database; print(init_v4_database(Path(r'C:\Users\Cleidson\AppData\Local\FinAnalytics\v4\v4_pilot.sqlite')))"
   ```
2. **Conceder autorização explícita `sync_live_read` ao titular** no banco V4 isolado (separada de `sync_simulated`).
3. **Armazenar credenciais Pluggy no cofre Windows DPAPI** (privado, fora do repositório e fora do `.env`):
   ```powershell
   .\scripts\v4_setup_pluggy_credentials.ps1
   ```
4. **Iniciar o runtime V4 isolado** (porta `8101` + frontend `3101`) com o gate habilitado apenas na sessão do piloto:
   ```powershell
   $env:PLUGGY_LIVE_READ_ENABLED = "true"
   ```
5. **Executar pela interface `/v4/ledger` (ou API autenticada):**
   - Abrir **Configurar Pluggy** e confirmar `Transporte LIVE habilitado` + `Cofre DPAPI configurado`.
   - Informar o `Item ID` Nubank (COMPE `260`) e clicar em **Registrar conexão real**.
   - Clicar em **Sincronizar Pluggy** (executa sincronização bancária + sonda sanitizada de investimentos dentro do teto de 40 chamadas / 90 s / 90 dias).
   - Conferir: badge **`Dados reais · Pluggy LIVE`**, contas/saldos observados, gastos observados vs. fluxo de caixa realizado, aba **Parcelas futuras**, aba **Contas e cobertura** e veredito da sonda na aba **Posições observadas**.
6. **Reversão imediata (se desejado):** clicar em revogar consentimento (`POST /api/v1/v4/ledger/connections/{id}/revoke`), remover credenciais (`DELETE /api/v1/v4/ledger/pluggy/credentials`) e retornar `PLUGGY_LIVE_READ_ENABLED=false`.
