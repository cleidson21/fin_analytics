# FINANALYTICS V3 — DATA HUB 01.4: HOMOLOGAÇÃO FUNCIONAL DA IMPORTAÇÃO UNIVERSAL

- **Data:** 2026-12-30
- **Baseline:** Checkpoints 03A (`7a734c5`) e 03B (`d8785e7`) `VERIFIED`. Schema operacional `f2c8d4a1b905`, cache `SGS_432` ativo, Wealth D3, R5 `LOCAL_ONLY`, auditoria durável e `DATA_HUB_CONFIRMATION_ENABLED=false`.
- **Restrições preservadas:** Gate Data Hub mantido fechado (`false`), nenhum arquivo financeiro pessoal acessado, nenhuma confirmação real, nenhuma alteração na pesquisa paralela do Codex (`lab_data_hub_04_reconciliation.py`), no banco operacional, certificados, `.env`, serviços ou `git commit`/`git push`.

---

## 1. Resultado da Homologação (P0 e P3)

| Camada / Verificação | Resultado | Evidência / Limite |
| --- | --- | --- |
| **Python Data Hub 01 (cadeia Alembic oficial `f2c8d4a1b905` + `e4b6a2c9d713`)** | **43/43 PASSED** (`8,46 s`) | Inclui [test_data_hub_01_3_official_chain.py](../../tests/unit/test_data_hub_01_3_official_chain.py) (**12/12 PASSED** com validação exata de `observed_totals`), [test_data_hub_01_universal_import.py](../../tests/unit/test_data_hub_01_universal_import.py) e [test_data_hub_01_independent_review.py](../../tests/unit/test_data_hub_01_independent_review.py). |
| **Frontend Vitest + ESLint + TypeScript** | **3/3 PASSED · 0 erros** | [page.test.tsx](../../frontend/src/app/governance/imports/universal/page.test.tsx), `eslint` em `page.tsx`, `DataHubGovernancePanels.tsx` e `page.test.tsx`, `npx tsc --noEmit` limpo. |
| **Playwright isolado (Next.js + FastAPI efetivos sobre `f2c8d4a1b905`)** | **1/1 PASSED** (`10,1 s`) | Jornada `Data Hub confirms synthetic facts on the official chain without touching the certified ledger` aprovada. |
| **Conferência ao vivo em `http://localhost:3000/governance/imports/universal` (P0)** | **Aguardando permissão Chrome DevTools / abertura pelo titular** | O subagente `browser` atingiu timeout de 60 s aguardando o diálogo *"Allow remote debugging?"* no Chrome local. A rota está validada via Next.js + FastAPI no Playwright isolado e pronta para abertura direta pelo titular em `http://localhost:3000/governance/imports/universal`. |
| **Higiene Git** | **OK (`git diff --check`)** | Apenas 3 arquivos alterados em Data Hub 01 (`preview_engine.py`, `page.tsx`, `test_data_hub_01_3_official_chain.py`). |

---

## 2. Melhorias Implementadas (P1)

1. **Resumo observado do arquivo em `Decimal` exato ([preview_engine.py](../../backend/domains/data_hub/preview_engine.py) e [page.tsx](../../frontend/src/app/governance/imports/universal/page.tsx)):**
   - Novo bloco aditivo `observed_totals` na prévia (`authority: "OBSERVED_FILE_ONLY"`, `in_certified_ledger: false`, `used_by_budget_or_balance_engines: false`): período real dos lançamentos (`earliest_entry_date` a `latest_entry_date`), contagem e total de **entradas observadas**, contagem e total de **saídas observadas** e **saldo líquido do arquivo** em `Decimal` exato (recusa somar moedas mistas, exibindo `"Moedas mistas"`).
   - Exibido em destaque no passo 6 com selo explícito **`Somente arquivo · não altera saldos nem orçamento certificados`** e período declarado do extrato (`DTSTART`/`DTEND`) quando presente.
2. **Detecção local automática de formato, instituição, conta e moeda ([page.tsx](../../frontend/src/app/governance/imports/universal/page.tsx)):**
   - Ao anexar um arquivo (leitura local de apenas 4 KiB no navegador, sem envio ou gravação), detecta automaticamente `OFX_SGML` (`OFXHEADER:100` / `DATA:OFXSGML`), `OFX_XML` ou `CSV_VERSIONED`, e extrai `<FID>`/`<ORG>`, `<ACCTID>` e `<CURDEF>` para pré-preencher os campos vazios, exibindo aviso de que os campos são editáveis e que o cabeçalho do arquivo não comprova titularidade.
3. **Origem de cada fato e comparação lado a lado legível ([page.tsx](../../frontend/src/app/governance/imports/universal/page.tsx)):**
   - Cada linha da tabela exibe selo explícito de origem (`OFX · observado`, `CSV · observado`) e motivo em português simples para cada classificação (`REASON_LABELS`).
   - Comparações anteriores deixaram de exibir códigos crus (`EXISTING_LEDGER` / `IN_FILE`) e passaram a distinguir claramente **`Ledger certificado (Pierre)`**, **`Registro observado (OFX)`**, **`Registro observado (CSV)`** e **`Mesmo arquivo (linha #N)`**.
   - Selo de item admitido corrigido de `"Confirmado no ledger"` para **`"Registrado (observado)"`**; selo do topo agora reflete dinamicamente o estado real do gate (`Somente prévia · gravação desativada` quando `confirmation_enabled = false`).
4. **Mensagens de erro e linhas inválidas em linguagem clara para usuários não técnicos:**
   - Reescritos todos os códigos `DATA_HUB_*` e `INVALID_ROW_ERROR_LABELS`, removendo jargões internos (como `tabela transactions`, `recomputar o digest`, `chave de idempotência`) e oferecendo orientação prática do próximo passo.

---

## 3. Pendências Conhecidas por Instituição (Pré-teste Real)

| Instituição / Perfil | Formato típico | Pontos de atenção a conferir na homologação |
| --- | --- | --- |
| **Bancos tradicionais BR (Itaú, Bradesco, BB, Santander)** | OFX SGML legado (`OFXHEADER:100`, `cp1252`/`latin-1`) | Confirmar se a auto-detecção seleciona `OFX SGML legado (1.x)`, se acentos nas descrições aparecem corretos e se o `FITID` é estável entre exportações de períodos sobrepostos. |
| **Bancos digitais (Nubank, Inter, C6, BTG)** | OFX XML (`2.x`) ou CSV (`;` ou `,`, UTF-8 com ou sem BOM) | Em CSV, conferir delimitador (`;` vs `,`), separador decimal (`,` vs `.`), formato de data (`DD/MM/AAAA` vs `AAAA-MM-DD`) e presença ou ausência de coluna de identificador (`FITID`). |
| **Cartões de crédito (faturas OFX/CSV)** | OFX `<CCACCTFROM>` ou CSV com sinal invertido | Conferir se compras aparecem negativas (`saídas`) e pagamentos/estornos positivos (`entradas`), e se parcelas individuais são preservadas sem agrupamento inventado. |
| **Arquivos multi-conta** | OFX com múltiplos `<STMTRS>` / `<CCSTMTRS>` | Comportamento esperado: recusa explícita com orientação para exportar um arquivo por conta. |

---

## 4. Roteiro Simplificado para o Titular (Homologação Voluntária em Modo Prévia)

> **Segurança:** Com `DATA_HUB_CONFIRMATION_ENABLED=false`, nenhuma gravação financeira ocorre no ledger Pierre nem no Data Hub. Você pode testar livremente seus extratos reais localmente.

### Passo a passo
1. Acesse **`http://localhost:3000/governance/imports/universal`** autenticado na sua sessão local.
2. Confirme no topo o selo **`Somente prévia · gravação desativada`** e que as abas **`Vínculos autorizados`** e **`Histórico de execuções`** abrem sem erro de schema.
3. Na aba **`Prévia e revisão`**, selecione um extrato OFX ou CSV de uma única conta/cartão:
   - Confira se o formato (`OFX XML`, `OFX SGML` ou `CSV`) e os campos de instituição, conta externa e moeda foram preenchidos corretamente (ajuste manualmente se necessário).
   - Para **CSV**, clique em **`Inspecionar colunas do CSV`** e confirme se as colunas de data, valor e descrição foram mapeadas corretamente.
4. Em **Conta canônica FinAnalytics**, selecione a conta correspondente do Pierre (para testar comparação de duplicidades) e marque a declaração de exportação voluntária.
5. Clique em **`Gerar prévia de efeitos (somente leitura)`**.

### O que conferir na prévia
- [ ] **Período dos lançamentos** bate com o intervalo exportado no banco?
- [ ] **Quantidade de lançamentos**, **Entradas observadas** e **Saídas observadas** batem com o resumo do extrato da instituição?
- [ ] **Sinais (entrada vs saída)** estão corretos (principalmente em faturas de cartão e CSV)?
- [ ] **Acentos e descrições** estão legíveis (sem caracteres quebrados)?
- [ ] **Duplicidades com Pierre** aparecem como **`Provável duplicidade`** com referência a **`Ledger certificado (Pierre)`** (nunca mescladas automaticamente)?
- [ ] **Reexportar ou testar o mesmo arquivo** produz resultados determinísticos?
- [ ] **Rodapé (passo 8)** confirma `0` lançamentos gravados no ledger certificado?

### Como relatar divergências sem expor dados privados
Nunca envie o extrato completo, números reais de conta, saldos reais ou descrições pessoais. Relate apenas:
1. **Instituição e tipo de conta** (ex.: `Banco X — Conta corrente` ou `Cartão Y`).
2. **Formato e encoding** (ex.: `OFX SGML cp1252` ou `CSV vírgula UTF-8`).
3. **Sintoma objetivo** (ex.: *"sinal invertido nas compras do cartão"*, *"erro de data DD/MM/AA"*, *"sem FITID — 15 linhas ficaram como divergência de identidade"*, *"acentos quebrados"*).
4. **Trecho sintético mascarado** de 1 ou 2 linhas (trocando nomes, valores e `ACCTID`/`FITID` por valores fictícios mantendo a mesma estrutura).

---

## 5. Critérios para Futura Admissão Observacional (`DATA_HUB_CONFIRMATION_ENABLED=true`)

A abertura futura do gate de registro observacional (gravando exclusivamente em `data_hub_observed_entries`, mantendo `ledger_writes_performed = 0` no ledger Pierre) deve exigir:
1. **Homologação voluntária do titular** com ao menos 1 arquivo real por instituição prioritária em modo prévia, sem erros de parser, encoding, sinal ou período.
2. **Ajuste de eventuais layouts CSV ou nuances OFX** identificados na homologação real, cobertos por fixtures sintéticas equivalentes.
3. **Alinhamento com a arquitetura multiorigem** em pesquisa pelo Codex (`lab_data_hub_04_reconciliation.py`), mantendo explícito que registros observados não alteram saldos nem orçamento do ledger certificado Pierre.
4. **Autorização explícita e separada do titular** para abertura controlada do gate e criação de vínculo dedicado com `data_hub.confirm`.
