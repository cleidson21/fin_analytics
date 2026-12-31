# FinAnalytics V3 — Data Hub Smart Import 01: Relatório de Entrega

**Data:** 2026-12-31
**Escopo:** Simplificação inteligente e governada da experiência de importação universal (`/governance/imports/universal`), com detecção determinística local, presets e memória de layout governada, encaminhamento automático para MyProfit e validação completa em ambiente isolado.
**Estado operacional preservado:** Schema `f2c8d4a1b905`, `DATA_HUB_CONFIRMATION_ENABLED=false`, cache `SGS_432`, Wealth D3, R5 `LOCAL_ONLY`, auditoria durável, serviços operacionais nas portas `3000`/`8080` intocados e separação total em relação às frentes do Codex (`authorization.py`, `confirmation_service.py`, `models.py`, migrations e pesquisa Data Hub 04).

---

## 1. P0 — Redesenho do Fluxo e Métricas de Simplificação

A tela `/governance/imports/universal` foi reestruturada de um formulário técnico de **8 seções numeradas** para uma jornada limpa de **3 etapas principais** com barra de progresso visual:

1. **1. Selecionar arquivo** — dropzone única e espaçosa (`.ofx`, `.xml`, `.csv`, `.txt`), sem expor formato, codificação, delimitador ou nomes de colunas antes da seleção.
2. **2. Conferir reconhecimento automático** — resumo em badges do tipo documental, formato, instituição/conta/moeda ou preset/layout salvo; solicita confirmação **somente** quando há ambiguidade real; preserva todos os controles técnicos em um painel expansível **Configurações avançadas** (recolhido por padrão).
3. **3. Revisar prévia e divergências** — mantém o resumo observado do arquivo (`observed_totals`, separado do ledger certificado), os 5 KPIs de classificação, tabela filtrável com badges de origem e comparação legível contra registros existentes, resolução explícita de conflitos (quando em staging) e limites de autorização.

### Comparativo Quantitativo (Antes vs. Depois)

| Métrica de Experiência | Antes (Data Hub 01 / 01.4) | Depois (Smart Import 01) | Redução / Ganho |
| --- | --- | --- | --- |
| Etapas / seções principais | 8 seções numeradas | **3 etapas claras** com stepper | **-62,5% de seções** |
| Campos técnicos visíveis inicialmente | 15+ campos (formato, layout, delimitador, decimal, milhar, data, encoding, 6 colunas, escopo) | **0 campos técnicos** (apenas dropzone na Etapa 1) | **-100% de carga inicial** |
| Passos manuais para prévia de OFX padrão | Selecionar formato → anexar → conferir/preencher 4 campos → marcar termo → gerar prévia (7+ ações) | Anexar OFX (preenche formato/instituição/conta/moeda) → marcar termo → gerar prévia (**3 ações**) | **-57% de interações** |
| Passos manuais para CSV conhecido / layout salvo | Selecionar CSV → escolher layout → ajustar delimitador/decimal/milhar/data/encoding → inspecionar → mapear colunas → preencher origem → gerar prévia (10+ ações) | Anexar CSV (auto-detecta ou aplica layout salvo) → preencher origem/termo → gerar prévia (**4 ações**) | **-60% de interações** |
| Exposição de controles avançados | Sempre abertos na tela principal | Recolhidos em **Configurações avançadas** (abre automaticamente só se faltarem colunas obrigatórias ou delimitador ambíguo) | Foco total no fluxo principal |

---

## 2. P1 — Detecção Determinística Local e Tratamento de Ambiguidade

Implementado em `frontend/src/lib/smartImportDetector.ts` (execução 100% local no navegador, leitura limitada aos primeiros 64 KiB, zero chamadas de rede, zero IA generativa):

- **Formatos:** `OFX_XML`, `OFX_SGML` (incluindo detecção de `CHARSET:1252` e `<BANKACCTFROM>` vs `<CCACCTFROM>`) e `CSV_VERSIONED`.
- **Codificação:** detecção determinística `UTF-8` (com e sem BOM) → fallback seguro `Windows-1252 (cp1252)` → `ISO-8859-1 (latin-1)`.
- **CSV:** detecção de delimitador (`;`, `,`, `TAB`), mapeamento de colunas por sinônimos (`data`/`date`, `valor`/`amount`, `descricao`/`historico`/`title`, `fitid`/`identificador`, `tipo`, `moeda`), padrão de data e separadores decimal/milhar.
- **Instituição e conta (OFX):** extração de `FID`/`ORG`, `ACCTID`, `CURDEF`, `DTSTART`/`DTEND` e nome amigável de bancos brasileiros conhecidos (ex.: `0341` → Itaú Unibanco, `0260` → Nubank, `0001` → Banco do Brasil).
- **Ambiguidades explícitas (nunca adivinhadas silenciosamente):**
  - `DATE_FORMAT_AMBIGUOUS`: quando todas as datas com barra na amostra possuem dia e mês `<= 12`, solicita confirmação explícita inline (`DD/MM/AAAA` vs `AAAA-MM-DD`).
  - `AMOUNT_DECIMAL_AMBIGUOUS`: quando a amostra apresenta apenas valores como `1,234` ou `1.234`, solicita confirmação explícita de separador decimal e milhar.
  - `MULTI_ACCOUNT_OFX_DETECTED`: alerta imediatamente sobre arquivos OFX multi-conta.
  - `DELIMITER_AMBIGUOUS` / `MISSING_REQUIRED_COLUMNS` / `DOCUMENT_KIND_UNKNOWN`: abre automaticamente o ajuste manual ou seletor explícito.
- **Autoridade final:** o servidor (`/governance/data-hub/preview` e `/governance/data-hub/runs`) permanece como autoridade exclusiva de validação, digest e governança. Qualquer alteração em parâmetros (incluindo em Configurações avançadas) continua invalidando imediatamente a prévia anterior e descartando respostas assíncronas obsoletas.

---

## 3. P2 — Presets Versionados e Memória Local Governada de Layout

Implementado em `frontend/src/lib/smartImportLayoutMemory.ts` (chave `localStorage`: `finanalytics.smart_import.layouts.v1`, limite de 20 layouts):

- **Presets versionados:** `preset.nubank.csv.v1` (ISO `date,title,amount`), `preset.br.semicolon.v1` (`br.bank.semicolon_br.v1`, ponto e vírgula, `DD/MM/AAAA`, vírgula decimal) e `preset.generic.v1`.
- **Minimização de dados e privacidade:** persiste **exclusivamente metadados estruturais do cabeçalho** (`headerFingerprint`, `label`, `layoutId`, `delimiter`, `decimalSeparator`, `thousandsSeparator`, `dateFormat`, `encoding`, nomes das colunas). **Nunca** armazena extratos, saldos, valores, descrições, FITIDs, números de conta, CPF ou credenciais.
- **Fronteira de autorização preservada:** reutilizar um layout salvo exibe badge explícito (`Layout salvo reutilizado`), opção `Esquecer layout` e aviso claro de que a memória de layout **não comprova titularidade, não vincula conta canônica e não autoriza confirmação financeira**.

---

## 4. P3 — Central Inteligente de Importação (Encaminhamento Automático)

O detector classifica cada documento em `BANK_STATEMENT`, `CREDIT_CARD_BILL`, `MYPROFIT_EVOLUCAO`, `MYPROFIT_PROVENTOS`, `MYPROFIT_ATIVOS` ou `UNKNOWN`:

- **Planilhas MyProfit (`Evolução`, `Proventos`, `Ativos`):** reconhecidas automaticamente pelo cabeçalho e apresentadas em um card dedicado de encaminhamento para `/governance/imports` (fluxo patrimonial governado D1/D7), ocultando o formulário genérico de receitas/despesas para evitar interpretações incorretas.
- **Documentos desconhecidos (`UNKNOWN`):** solicita escolha explícita do titular (`Extrato bancário`, `Fatura de cartão` ou `MyProfit`) antes de exibir qualquer configuração.

---

## 5. P4 — Validação e Evidências Visuais

### Suítes Executadas

| Validação | Comando / Alvo | Resultado |
| --- | --- | --- |
| Vitest (detector + memória de layout + página) | `npx vitest run src/lib/smartImportDetector.test.ts src/app/governance/imports/universal/page.test.tsx` | **14/14 aprovados** (2 arquivos) |
| ESLint | `npx eslint src/lib/smartImportDetector.ts src/lib/smartImportLayoutMemory.ts src/lib/smartImportDetector.test.ts src/app/governance/imports/universal/page.tsx src/app/governance/imports/universal/page.test.tsx` | **0 erros / 0 warnings** |
| TypeScript | `npx tsc --noEmit` (com `.next-e2e` limpo) | **0 erros** |
| Playwright E2E isolado (`synthetic-api.mjs` + porta 3100) | `node e2e/run.mjs data-hub-01.spec.ts` | **3/3 aprovados** (0 page errors, 0 hydration errors, 0 horizontal overflow em 1366×768 e 390×844) |

### Capturas Comparativas (Artefatos da Sessão)

- **Antes (Data Hub 01 — 8 seções / 15+ campos upfront):**
  - Desktop claro (`1366×768`): `captures/data-hub-01/data-hub-01-csv-preview-light-1366x768.png`
  - Desktop escuro (`1366×768`): `captures/data-hub-01/data-hub-01-csv-preview-dark-1366x768.png`
  - Mobile escuro (`390×844`): `captures/data-hub-01/data-hub-01-csv-preview-dark-390x844.png`
- **Depois (Smart Import 01 — 3 etapas + Configurações avançadas recolhidas):**
  - Desktop claro (`1366×768`): `captures/smart-import-01/smart-import-01-preview-light-1366x768.png`
  - Desktop escuro (`1366×768`): `captures/smart-import-01/smart-import-01-preview-dark-1366x768.png`
  - Mobile escuro (`390×844`): `captures/smart-import-01/smart-import-01-preview-dark-390x844.png`

---

## 6. Arquivos Criados / Alterados no Smart Import 01

### Revisão independente para Checkpoint 03C (31/12/2026)

- A memória de layouts agora usa uma chave local por UUID autenticado; a chave
  global V1 não é reutilizada entre titulares. A exclusão permanece disponível.
- Datas `MM/DD/AAAA` passaram a exigir escolha explícita na interface e são
  validadas pelo parser do servidor em todas as linhas. Uma linha incompatível
  permanece inválida; a amostra local nunca constitui aprovação financeira.
- Regressões no runtime aprovado: 35 testes Python e 14 Vitest; TypeScript e
  ESLint direcionado aprovados. Duas jornadas com Next.js, FastAPI efetivo e
  SQLite descartável passaram em `e4b6a2c9d713` (prévia, gate fechado) e
  `f2c8d4a1b905` (admissão observacional sintética, ledger Pierre preservado).
- A seleção de instituição, conta e moeda continua declaração do titular,
  sujeita ao contrato e à prévia do servidor. Layout salvo não prova
  titularidade nem autoriza confirmação. A homologação de arquivos reais
  permanece separada.

- `frontend/src/lib/smartImportDetector.ts` (novo — detector determinístico local e roteador documental)
- `frontend/src/lib/smartImportLayoutMemory.ts` (novo — memória local governada de layout estrutural)
- `frontend/src/lib/smartImportDetector.test.ts` (novo — 9 testes unitários)
- `frontend/src/app/governance/imports/universal/page.tsx` (redesenho completo em 3 etapas + Configurações avançadas + roteamento MyProfit)
- `frontend/src/app/governance/imports/universal/page.test.tsx` (atualizado — 5 testes cobrindo 3 etapas, invalidação P2, resposta assíncrona obsoleta, roteamento MyProfit, ambiguidade e reuso de layout)
- `frontend/e2e/data-hub-01.spec.ts` (atualizado — 3 jornadas E2E Smart Import 01 + Data Hub 01.2.1)
- `frontend/e2e/synthetic-api.mjs` (alinhamento do mock sintético `admitted_transactions` → `admitted_entries` ao contrato Data Hub 01.3)
- `project/wealth-intelligence/SMART_IMPORT_01_REPORT.md` (este relatório)
