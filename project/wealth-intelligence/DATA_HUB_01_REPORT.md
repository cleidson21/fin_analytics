# FINANALYTICS V3 — DATA HUB 01 REPORT
## Importação Universal Governada (OFX XML, OFX SGML Legado e CSV Versionado)

**Data:** 20/12/2026
**Baseline Git:** `develop` / `origin/develop` (`f9ba7827a7f4ab83fb5f2b2d71e78264e1e9071b`)
**Schema operacional preservado:** `e4b6a2c9d713` (zero migrations aplicadas; zero gravações financeiras)
**Estado:** `DATA HUB 01 IMPLEMENTADO E VALIDADO EM MODO PRÉVIA / PRONTO PARA REVISÃO INDEPENDENTE DO CODEX`

---

## 1. Arquitetura

O **Data Hub 01** estende a Governança de Importações sem modificar nem herdar as políticas financeiras específicas de MyProfit (D1/D7/CONF-01–18) ou Pierre Finance. O fluxo completo opera sob o pipeline determinístico:

```
Arquivo consentido -> Validação binária/tamanho/SHA-256 -> Adaptador versionado (OFX XML / OFX SGML / CSV)
  -> Normalização Decimal & Data Civil -> Fronteira de autorização Data Hub 01 (independente de Pierre/Wealth D3)
  -> Motor de prévia governada (leitura somente leitura do baseline do titular)
  -> Classificação explícita (10 estados) + preview_digest SHA-256 -> Revisão humana (confirmação bloqueada nesta rodada)
```

### Módulos criados e integrados

| Camada | Arquivo | Responsabilidade |
|---|---|---|
| Contratos | `backend/domains/data_hub/contracts.py` | Enums imutáveis (`UniversalFileFormat`, `PreviewEffectKind`, `DataHubErrorCode`), `CSV_LAYOUT_REGISTRY`, `StagedUniversalEntry`, `ParseResult`. |
| Adaptadores | `backend/domains/data_hub/adapters.py` | Parsers endurecidos `parse_ofx_xml`, `parse_ofx_sgml`, `inspect_csv_structure`, `parse_csv_versioned`, `parse_strict_decimal` e detecção de fórmulas CSV. |
| Autorização | `backend/domains/data_hub/authorization.py` | Fronteira independente (`DATA_HUB_FILE_PREVIEW_V1`): valida titular via `SingleTenantUserScopeGuard`, exige `ownership_declaration_acknowledged=True`, isola vínculo de conta canônica por `user_id` e bloqueia confirmação (`403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED`). |
| Motor de prévia | `backend/domains/data_hub/preview_engine.py` | Comparação somente leitura intra-arquivo e contra transações do titular (`load_owner_baseline_records`), todas as 10 classificações P2, `preview_digest` determinístico e `idempotency_key`. |
| API FastAPI | `backend/api/routers/data_hub.py` + `backend/main.py` | Rotas `/api/v1/governance/data-hub/{capabilities,inspect-csv,preview,confirm}`. |
| Frontend | `frontend/src/app/governance/imports/universal/page.tsx` + `page.tsx` + `lib/api.ts` | Fluxo progressivo em 8 passos integrado à Governança de Importações, sem botão de confirmação operacional. |

---

## 2. Formatos suportados e limites de segurança

| Formato | Parser / Versão | Características e proteções |
|---|---|---|
| **OFX XML (2.x)** | `data_hub.ofx_xml` `v1.0.0` | UTF-8 estrito, `ET.iterparse` com limite de profundidade (`<= 32`) e nós (`<= 100.000`), rejeição prévia de `<!DOCTYPE`, `<!ENTITY`, `<!ELEMENT`, `<?xml-stylesheet`, detecção de truncamento, validação de escopo (`FI/FID`, `ACCTID`, `CURDEF`), preservação de `DTSTART`/`DTEND` e `Decimal`. |
| **OFX SGML legado (1.x)** | `data_hub.ofx_sgml` `v1.0.0` | Valida explicitamente `OFXHEADER:100` e `DATA:OFXSGML`, resolve encoding apenas pelo cabeçalho (`UTF-8`, `CP1252`, `ISO-8859-1`), extrai blocos `<STMTTRN>...</STMTTRN>`, `<BANKACCTFROM>`, `<CCACCTFROM>` e `<FI>` via parser estrutural limitado (sem reescrita genérica SGML→XML), rejeita truncamento e entidades inseguras. |
| **CSV versionado** | `data_hub.csv_versioned` `v1.0.0` | Exige layout versionado (`finanalytics.csv.generic.v1`, `br.bank.semicolon_br.v1`, `br.card.comma_iso.v1`) + mapeamento explícito de colunas, delimitador, separador decimal, separador de milhar opcional, formato de data e encoding. Rejeita layouts ambíguos (`delimitador == decimal`), detecta/neutraliza prefixos de fórmula (`=`, `+`, `-` não numérico, `@`, `\t`, `\r`) e isola linhas inválidas com códigos sanitizados sem vazar valores financeiros. |

**Limites rígidos globais:** tamanho máximo `2 MiB` (`413 DATA_HUB_FILE_TOO_LARGE`), máximo `5.000` linhas (`422 DATA_HUB_TOO_MANY_ROWS`), rejeição de assinaturas binárias (`%PDF-`, `PK\x03\x04`, PNG/JPEG/GIF/MZ/ELF/SQLite e bytes nulos `\x00`), zero uso de IA generativa e zero inferência de compras parceladas.

---

## 3. Contratos implementados

| Endpoint | Método | Finalidade | Fronteira de segurança |
|---|---|---|---|
| `/api/v1/governance/data-hub/capabilities` | `GET` | Formatos admitidos, layouts CSV versionados, limites, fronteira de autorização e contas canônicas do titular. | JWT + `SingleTenantUserScopeGuard` (sem reutilizar Pierre/Wealth D3). |
| `/api/v1/governance/data-hub/inspect-csv` | `POST` | Inspeciona cabeçalhos, contagem de linhas, SHA-256 e contagem de células com prefixo de fórmula. | Multipart limitado a `2 MiB`; nunca retorna conteúdo de linhas em erro. |
| `/api/v1/governance/data-hub/preview` | `POST` | Executa análise completa e retorna `DATA_HUB_UNIVERSAL_PREVIEW.v1` com as 10 classificações, `coverage`, `preview_digest` e `confirmation_contract.enabled=false`. | Exige `ownership_declaration_acknowledged=true`; valida posse de `canonical_account_id`; 0 escritas financeiras. |
| `/api/v1/governance/data-hub/confirm` | `POST` | Fronteira preparada para Data Hub 02; falha fechada em Data Hub 01. | Sempre retorna `403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED` com 0 escritas. |

### Classificações governadas da prévia (`PreviewEffectKind`)

1. `NEW_ENTRY` — novo lançamento elegível com conta canônica vinculada, moeda compatível e identidade composta `(instituição, conta externa, FITID)` sem conflito.
2. `EXACT_DUPLICATE` — mesma identidade composta e mesmos `(data, valor Decimal, moeda)` intra-arquivo ou no ledger.
3. `PROBABLE_DUPLICATE` — ausência de `FITID` ou `FITID` distinto com coincidência de `(data, valor, moeda, descrição normalizada)` — **nunca deduplicado automaticamente**.
4. `IDENTITY_DIVERGENCE` — ausência de `FITID` em conta vinculada, colisão de `FITID` entre contas distintas do titular ou conflito multi-campo/instituição.
5. `AMOUNT_DIVERGENCE` — mesma identidade composta com divergência de valor `Decimal`.
6. `DATE_DIVERGENCE` — mesma identidade composta com divergência de data civil.
7. `UNLINKED_ACCOUNT` — conta externa não vinculada a uma conta canônica FinAnalytics.
8. `INCOMPATIBLE_CURRENCY` — moeda da linha incompatível com a moeda declarada ou da conta canônica vinculada.
9. `INVALID_ROW` — linha rejeitada por data inválida, decimal ambíguo, moeda inválida ou contagem incorreta de colunas (somente código técnico sanitizado).
10. `INCOMPLETE_COVERAGE` — sinalização explícita de lacunas (`UNLINKED_CANONICAL_ACCOUNT`, `STATEMENT_PERIOD_BOUNDS_MISSING`, `MISSING_FITID_IN_ROWS`, `INVALID_ROWS_PRESENT`, `CSV_NO_STATEMENT_HEADER_PERIOD`, `CROSS_ACCOUNT_FITID_COLLISION`).

---

## 4. Schemas e migrations propostas (P5)

- **Data Hub 01 (atual):** **nenhuma migration operacional foi necessária nem criada.** A revisão operacional do Alembic permanece intacta em `e4b6a2c9d713`, com zero alterações em tabelas reais e zero escrita financeira na prévia.
- **Proposta linear para Data Hub 02 (sucessora de `e4b6a2c9d713`, apenas após autorização do contrato de confirmação):**
  1. `data_hub_account_links`: vínculo auditável e revogável `(owner_id, institution_code, external_account_id)` → `canonical_account_id`, com estado (`DECLARED` / `VERIFIED_BY_HOLDER` / `REVOKED`), moeda esperada e carimbo temporal.
  2. `data_hub_staging_runs`: persistência imutável do run universal (`id`, `owner_id`, `file_format`, `parser_version`, `layout_id`, `document_sha256`, `preview_digest`, `idempotency_key`, `state`, `coverage_json`, `authorization_snapshot_json`), com índice único `(owner_id, idempotency_key)`.
  3. `data_hub_staged_entries`: linhas normalizadas (`run_id`, `row_number`, `institution_code`, `external_account_id`, `fitid`, `effective_date`, `amount_decimal_text`, `currency`, `entry_type`, `description_sanitized`, `effect_kind`, `row_fingerprint`, `resolution_decision`), garantindo confirmação atômica sob `BEGIN IMMEDIATE`, revisão explícita de conflitos e rollback auditável.

---

## 5. Validação executada (P6)

| Verificação | Escopo | Resultado |
|---|---|---|
| **Pytest Data Hub 01 + regressões** | `test_data_hub_01_universal_import.py` (17 testes: OFX XML, OFX SGML CP1252, CSV versionado, todas as 10 classificações P2, 10 vetores hostis XXE/DTD/depth/PDF/ZIP/null/2MiB/truncado/encoding, ambiguidade decimal, >5000 linhas, FastAPI + SQLite descartável, isolamento cross-owner e `/confirm` → `403`) + `test_evolution_regularization_d7.py` + `test_r5_8`, `test_r5_9`, `test_r5_9_1`, `test_bloco_c_diagnostics` | **37/37 aprovados** (`15,92 s`) |
| **TypeScript (`tsc --noEmit`)** | Todo o projeto `frontend/` | **0 erros** |
| **ESLint** | `api.ts`, `governance/imports/page.tsx`, `universal/page.tsx`, `universal/page.test.tsx`, `e2e/data-hub-01.spec.ts` | **0 erros / 0 avisos** |
| **Vitest** | `universal/page.test.tsx` + `imports/page.test.tsx` + `imports/review/page.test.tsx` (MyProfit D1/D7) | **7/7 aprovados** (3 suítes) |
| **Playwright integrado** | `e2e/data-hub-01.spec.ts` + regressão `e2e/r5-2-local-ai-readiness.spec.ts` em portas isoladas `3100`/`38080` (desktop `1366x768` light/dark + mobile `390x844` dark, `0` erros de hidratação/página, `0` overflow horizontal) | **4/4 aprovados** (`13,8 s`) |
| **Next.js production build** | `npm run build` (Turbopack, `.next` isolado do `.next-dev-local` operacional) | **Aprovado** (49 rotas compiladas incluindo `/governance/imports/universal`) |

### Capturas geradas (ambiente sintético isolado)

- Desktop claro (`1366x768`): `captures/data-hub-01/data-hub-01-csv-preview-light-1366x768.png`
- Desktop escuro (`1366x768`): `captures/data-hub-01/data-hub-01-csv-preview-dark-1366x768.png`
- Mobile escuro (`390x844`): `captures/data-hub-01/data-hub-01-csv-preview-dark-390x844.png`

---

## 6. Limitações conhecidas

1. **Somente prévia (sem gravação):** a confirmação financeira e a persistência de staging universal ficam intencionalmente bloqueadas (`403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED`) até aprovação do contrato Data Hub 02.
2. **OFX SGML 1.x heterogêneo:** o parser estrutural cobre o padrão `OFXHEADER:100` / `DATA:OFXSGML` com blocos `<STMTTRN>...</STMTTRN>` fechados; variantes bancárias proprietárias fora da gramática exigem fixture voluntária redigida por emissor antes de admissão.
3. **Sem agrupamento de parcelas:** lançamentos individuais (mesmo com texto `"2/10"`) não geram compras parceladas nem obrigações futuras.
4. **Identidade documental não prova titularidade:** vínculos conta externa → conta canônica permanecem `USER_DECLARED_LINK_UNVERIFIED` até política específica de certificação/confirmação.

---

## 7. Documentos necessários para homologação real (fornecimento voluntário e redigido)

Para validar adaptadores contra emissores reais antes do Data Hub 02 (sem enviar senhas ou dados pessoais no chat; com redação local preservando estrutura):

1. Amostra **OFX XML 2.x** de cada banco/cartão prioritário (mantendo cabeçalho `<?OFX?>`, `<FI>`, `<BANKACCTFROM>`/`<CCACCTFROM>`, `<CURDEF>`, `<DTSTART>`/`<DTEND>` e exemplos de `<STMTTRN>` com `FITID` normal, repetido e negativo).
2. Amostra **OFX SGML 1.x** real de banco brasileiro (mantendo bloco `OFXHEADER:100`, `ENCODING`/`CHARSET` reais e acentuação).
3. Amostra **CSV oficial** por instituição/emissor (cabeçalho real, formato de data, separador decimal/milhar, coluna de identificador quando existir e sinal de débito/crédito).

---

## 8. Decisões dependentes do titular

1. **Contrato de confirmação Data Hub 02:** aprovar a criação da migration linear sucessora de `e4b6a2c9d713` (`data_hub_account_links`, `data_hub_staging_runs`, `data_hub_staged_entries`) e o escopo de autorização dedicado (ex.: certificado ou escopo específico para escrita de arquivos universais, distinto de Pierre/Wealth D3).
2. **Política de resolução de conflitos em confirmação:** definir quais divergências (`AMOUNT_DIVERGENCE`, `DATE_DIVERGENCE`, `PROBABLE_DUPLICATE`, `IDENTITY_DIVERGENCE`) admitirão decisão explícita `KEEP_EXISTING` / `ADMIT_SOURCE` / `SKIP` e se `PROBABLE_DUPLICATE` exigirá justificativa obrigatória.
3. **Emissores prioritários:** listar os 2–3 bancos/cartões prioritários para receber presets versionados dedicados no `CSV_LAYOUT_REGISTRY` e fixtures OFX reais redigidas.

---

## 9. Escopo sugerido para revisão independente do Codex

1. Revisão de segurança de parsers em `backend/domains/data_hub/adapters.py` (limites de profundidade/nós XML, estado truncado em OFX SGML, sanitização de fórmulas CSV, ausência de vazamento financeiro em exceções e logs).
2. Revisão da fronteira de autorização em `backend/domains/data_hub/authorization.py` e `backend/api/routers/data_hub.py` (independência de Pierre e Wealth D3, isolamento `SingleTenantUserScopeGuard`, bloqueio fail-closed de `/confirm`).
3. Revisão semântica de deduplicação/identidade composta `(instituição, conta externa, FITID)` e das 10 classificações em `backend/domains/data_hub/preview_engine.py`.
4. Validação da proposta de schema linear pós-`e4b6a2c9d713` para Data Hub 02 antes de qualquer migration.
