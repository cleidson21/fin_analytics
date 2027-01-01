# FinAnalytics V4 — Revisão independente V4-02B

**Branch** `develop-v4` · **Checkpoint** `a3c1fb1ee54cca6f5aa9b58c1e211ec81a93ebc7` · **Data** 01/01/2027

| Entrega | Veredito | Evidência |
| --- | --- | --- |
| V4-02B de ponta a ponta | **NO-GO** | O backend ainda expõe sincronização simulada. O modo `LIVE_READ` é recusado no serviço e no schema. |
| Custódia DPAPI no Windows | **GO técnico** | Roundtrip nativo em cofre descartável, recusa de credencial expirada e de ACL ampliada. A entrada operacional do titular fica para a entrega LIVE. |
| Checkpoint seletivo V4-02B | **NO-GO** | A jornada LIVE e sua migração ainda precisam ser implementadas e testadas. |
| Piloto real Nubank | **PENDENTE** | Falta a ligação entre titular, consentimento, transporte e armazenamento V4 persistente, seguida de autorização operacional separada. |

## Baseline e bloqueio operacional

`HEAD` e a referência local de `origin/develop-v4` apontam para o checkpoint informado. `c66667eb` é o pai desse commit. A implementação V4-02B está no worktree sobre `a3c1fb1`. As regressões financeiras anteriores passaram. O índice estava vazio. As 22 exclusões preexistentes, os relatórios históricos e os arquivos paralelos foram preservados.

A rota de prontidão era a única rota nova. O endpoint de sincronização usa a capacidade `sync_simulated`, o adaptador exige `SIMULATED` e as restrições físicas nas tabelas de conexão e execução não admitem `LIVE_READ`. O mock de HTTP se identifica como `SIMULATED`, portanto seu teste cobre transporte e ingestão sintética. A prontidão agora declara `live_sync_available=false` e informa a modalidade de custódia sem abrir o cofre. [Router V4](../../backend/api/routers/v4_ledger.py), [Adaptador V4](../../backend/domains/v4_ledger/pluggy_adapter.py), [Modelos V4](../../backend/domains/v4_ledger/models.py).

## Correções e evidência

- **Custódia.** Uma DACL protegida com o SID do usuário do processo substitui a regra baseada no nome de usuário. A ACL é verificada antes de ler ou publicar o blob cifrado. A escrita usa arquivo temporário exclusivo no próprio cofre, seguido de substituição atômica. O teste nativo confirmou que Client ID e Client Secret sintéticos ficam fora do conteúdo em claro e que a leitura recusa uma permissão adicional. O teste DPAPI exigiu a sessão normal do Windows. A execução em sandbox falhou ao proteger os bytes. [DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).
- **HTTP de leitura.** Gate fechado por padrão e antes da abertura do cliente HTTPS ou leitura do cofre. Host fixo `api.pluggy.ai`, `POST /auth` e `GET` de consulta, recusa de `3xx` e corpo limitado a 2 MiB. A seleção real exige um UUID explícito. O escopo local é reduzido pelos produtos do item quando informados. O proxy 200 exige COMPE 260 nas contas BANK do item antes de consultar transações ou patrimônio. A conta da transação deve corresponder à conta previamente verificada. Token em memória com margem de 120 s, renovação única em 401 e retry de GET limitado por prazo e orçamento. Se `Retry-After` excede a espera permitida, devolve condição de retomada. [Recuperação de item](https://docs.pluggy.ai/en/reference/items/items-retrieve).
- **Janela e cursor.** `GET /v2/transactions` usa `accountId` e `dateFrom`, calculado 90 dias antes da data de referência. `from` é parâmetro antigo e `pageSize` não pertence às rotas V2 por cursor. A consulta não envia `dateTo`, para preservar movimentos futuros oferecidos segundo o campo `date`. Isso não comprova que o proxy disponibilize todas as parcelas. O cursor precisa manter item ou conta e filtros originais. A regressão comprovou retomada da página seguinte após HTTP 503 e após o teto de páginas, com a mesma data de referência. [Paginação V2](https://docs.pluggy.ai/en/reference/basic-concepts), [Lista de transações por cursor](https://docs.pluggy.ai/en/reference/transaction/transactions-list-by-cursor).
- **Semântica financeira.** No teste HTTP foi usada a convenção documentada de compras a débito positivas no cartão e créditos negativos. A compra `PENDING` entrou em consumo observado, com subtotal provisório. O caixa liquidado bancário ficou separado. O pagamento de fatura não duplicou consumo, o estorno manteve sua natureza e a parcela futura apareceu em compromissos. `billForecastDate` foi testado como mês previsto opcional. A amostra autorizada anterior trouxe 313 transações de cartão, 125 com metadados de parcela e nenhuma fatura fechada, sem confirmação de presença de `billForecastDate`. [Transações](https://docs.pluggy.ai/en/docs/products/transactions), [Metadados do cartão](https://docs.pluggy.ai/pt/reference/transaction/transactions-retrieve).
- **Patrimônio.** A sonda exige escopo, consentimento e identidade antes dos produtos, inclusive a prova COMPE no proxy. Diferencia autorização local da declaração de recursos da instituição e dos registros efetivamente retornados. `AVAILABLE`, `PENDING_AUTHORISATION`, recursos indisponíveis, falha da coleta e cobertura parcial têm tratamento distinto. `403/404` e resposta vazia não autorizam concluir saldo zero. A sonda não entrega nomes, valores ou mensagens do provedor. Nas fixtures de renda fixa sem renda variável, emitiu cobertura parcial. O MyProfit segue complementar. A reconciliação não soma automaticamente posições coincidentes nem zera posições ausentes. [Recursos do item](https://docs.pluggy.ai/en/docs/connections/resources), [Investimentos](https://docs.pluggy.ai/en/docs/products/investments).
- **Login.** Redirecionamento interno com origem conferida, descarte de caminhos ambíguos e botão de visibilidade disponível após a hidratação. Vitest cobre destinos internos e externos. No Playwright, o formulário real exibiu erro de senha incorreta e aceitou a senha sintética. O navegador seguiu para o ledger, registrou conexão simulada, sincronizou, exibiu saldos, classificou, repetiu a carga e exibiu parcelas futuras. Foram usados `3101/8101` e SQLite descartável. As portas estavam livres ao término.

**Execução independente** · 29 testes Python aprovados, incluindo DPAPI nativo, HTTP simulado, FastAPI e regressões V4-02A. O Pytest emitiu dois avisos de depreciação do TestClient. Oito testes Vitest, ESLint dos arquivos de login e um cenário Playwright aprovados.

## Menor escopo para o piloto real

1. Criar a migração V4 que admite `LIVE_READ` e a capacidade exclusiva de sincronização real. Associar a conexão Nubank escolhida privadamente ao titular autenticado. Exigir consentimento e escopo nas consultas e revalidá-los sob lock antes de persistir. O modo simulado continua isolado. Reutilizar o importador e o read model do ledger.
2. Entregar um assistente PowerShell com Client ID e seleção do item no terminal privado, e Client Secret por `Read-Host -AsSecureString`. Converter apenas em memória para entregar ao gravador DPAPI pelo stdin do subprocesso. O cofre fica fora do repositório. Não usar segredo em argumentos, `.env`, histórico ou saída. O runtime usa um SQLite V4 persistente e privativo, selecionado explicitamente por `V4_DATABASE_URL`, com API e frontend ligados a loopback.
3. Executar o diagnóstico patrimonial opcional como etapa separada da ingestão bancária e salvar apenas agregados sanitizados da sonda. Para contas e cartões, persistir contas, saldos, transações, categorias externas como sugestões, parcelas observadas e metadados de cobertura. Não exigir faturas, novas sincronizações na instituição ou dados de investimento para liberar essa leitura. O investimento V2 é vinculado por `itemId` e pode vir sem `accountId`. Por isso, o piloto bancário deve evitar a ingestão patrimonial da rotina simulada, que pressupõe `accountId`. [Contrato de posições](https://docs.pluggy.ai/en/reference/investment/investments-retrieve).
4. Usar **40 chamadas/90 s para a invocação**, incluindo autenticação, verificações, páginas e retry. A amostra anterior indica cerca de seis chamadas no trecho bancário básico, se 750 registros BANK ocuparem duas páginas e 313 CREDIT ocuparem uma, somadas a autenticação, item e contas. Uma sonda mínima para o proxy pode agregar cinco chamadas contando autenticação própria, identidade, contas, recursos e primeira página de investimentos. São estimativas sem retries, páginas extras ou revalidação adicional. Reservar parte do orçamento para o banco, interromper a sonda no seu subtotal e respeitar o teto global. O timeout de socket e a checagem de prazo entre chamadas não equivalem a um corte rígido em todas as fases de I/O. O comando operacional precisa de supervisão do prazo, sem repor o orçamento após a sonda.
5. Retomar de cursor e janela congelados no checkpoint após falha transitória ou teto. Se o cursor não servir mais, iniciar nova varredura idempotente com janela explícita. Interromper sem novas consultas em identidade divergente, revogação, autorização rejeitada ou HTTP 423. O frontend deve identificar fonte LIVE, parcelas, cobertura parcial e frescor observado. A sessão de teste de autorização deve cobrir a recusa de persistência durante revogação.

### Proposta para autorização posterior

> Após a homologação do caminho LIVE, autorizar uma única invocação de leitura local do item Nubank selecionado em privado. O escopo inclui o diagnóstico patrimonial agregado e a ingestão de contas, saldos, transações e parcelas observadas no SQLite persistente V4. A janela inicial parte de 90 dias antes da referência e inclui parcelas futuras retornadas. O teto combinado é de 40 chamadas e 90 segundos. Uma retomada real será uma nova invocação com autorização própria.

## Manifesto candidato, pendente de homologação

- `backend/api/routers/v4_ledger.py`
- `backend/domains/v4_ledger/pluggy_adapter.py`
- `backend/domains/v4_ledger/pluggy_credentials.py`
- `backend/domains/v4_ledger/pluggy_http_transport.py`
- `backend/domains/v4_ledger/wealth_complement.py`
- `frontend/src/app/login/page.tsx` e `frontend/src/app/login/page.test.tsx`
- `frontend/e2e/v4-01-ledger.spec.ts` e `frontend/playwright.config.ts`
- `tests/unit/test_v4_02b_pluggy_http_and_wealth.py`
- `project/wealth-intelligence/V4_02B_REPORT.md` e `project/wealth-intelligence/V4_02B_INDEPENDENT_REVIEW.md`

A integração LIVE, sua migração e sua regressão de ponta a ponta deverão constar no manifesto revisado. Avenue e a aprendizagem histórica estão fora do piloto. Nenhuma chamada real, abertura do cofre privado, operação em banco V3, staging, commit ou push foi executada.

### Repetir os testes sem credenciais

```powershell
pwsh -NoProfile -Command {
    Set-Location 'C:\Users\Cleidson\Pictures\fin_analytics_v4'
    $env:ENVIRONMENT = 'development'
    $env:PLUGGY_LIVE_READ_ENABLED = 'false'
    Remove-Item Env:TEST_DATABASE_URL,Env:V4_DATABASE_URL -ErrorAction SilentlyContinue
    .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/unit/test_v4_02b_pluggy_http_and_wealth.py tests/unit/test_v4_02a_pluggy_simulated_sync.py
}
```

O comando real será executável após a integração LIVE acima e a autorização separada. O comando de teste exercita a custódia com dados sintéticos em diretório descartável.
