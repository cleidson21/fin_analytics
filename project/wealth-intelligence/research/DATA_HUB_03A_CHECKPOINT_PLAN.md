# Data Hub 03A — plano seletivo do cache de mercado

Registro de revisão independente em 2026-12-30. Este plano não autoriza staging,
publicação, provisionamento ou reinício. O estado operacional vigente está em
[`CURRENT_STATE.md`](../CURRENT_STATE.md); a implementação permanece desligada
no checkout operacional 03B.

## Evidência e veredito

- O consumidor R3 `POST /api/v1/market/indicators/BCB_SGS_SELIC_TARGET/refresh`
  usa `MarketDataService.open_bcb_sgs_client`, que compõe o cache para `SGS_432`.
  O teste FastAPI com HTTP BCB simulado comprova hit sem nova chamada upstream,
  preservação de `retrieved_at` e ingestão R3 em banco descartável.
- A persistência do piloto admite apenas `BCB_SGS:SGS_432`. CVM, BRAPI,
  YFINANCE e outras séries BCB não recebem persistência por esse gate.
- O ensaio direcionado de 35 testes Python passou no runtime aprovado, incluindo
  regressão de journal ativo, processos concorrentes, interrupção, revogação,
  304 condicional, corrupção e contratos R3. A revisão corrigiu a aceitação de
  fluxo zlib truncado/concatenado e a elevação silenciosa de teto menor que
  32 KiB; adicionou três testes para esses casos e para o orçamento de 64 MiB.
- A 64 MiB (`67.108.864` bytes), o orçamento é de 8.182 páginas de 4 KiB:
  banco até `33.513.472` bytes e reserva de `33.595.392` bytes. O limite
  calculado de banco mais rollback journal é `67.092.912` bytes. Os testes
  físicos usam dados sintéticos incompressíveis e medem antes do commit.
- **GO para checkpoint seletivo 03A do código corrigido.** Provisionamento e
  ativação operacional exigem autorização separada. Nenhum fornecedor real foi
  consultado nesta revisão.

## Manifesto 03A proposto

Conferir diffs e inexistência de alterações concorrentes antes de usar esta
lista. Não usar `git add -A` e não incluir Data Hub 01, migrations ou Open
Finance 02.

### Backend (4)

- `backend/api/routers/market.py`
- `backend/application/services/market_cache_store.py`
- `backend/application/services/market_data_service.py`
- `backend/infrastructure/external/bcb_sgs_client.py`

### Frontend e E2E (10)

- `frontend/e2e/data-hub-02.spec.ts`
- `frontend/src/components/ui/IntegrationHealthSummary.tsx`
- `frontend/src/components/ui/IntegrationHealthSummary.test.tsx`
- `frontend/src/app/settings/page.tsx`
- `frontend/src/app/settings/page.test.tsx`
- `frontend/src/app/wealth-intelligence/insights/page.tsx`
- `frontend/src/app/wealth/allocation/page.tsx`
- `frontend/src/app/wealth/allocation/page.test.tsx`
- `frontend/src/app/wealth/monitor/page.tsx`
- `frontend/src/app/wealth/page.tsx`

### Testes Python (3)

- `tests/unit/test_data_hub_02_market_cache.py`
- `tests/unit/test_data_hub_02_independent_review.py`
- `tests/unit/test_data_hub_02_1_4_independent_review.py`

### Evidência documental (8, incluindo este plano)

- `project/wealth-intelligence/DATA_HUB_02_REPORT.md`
- `project/wealth-intelligence/DATA_HUB_02_1_1_REPORT.md`
- `project/wealth-intelligence/DATA_HUB_02_1_3_REPORT.md`
- `project/wealth-intelligence/DATA_HUB_02_1_5_REPORT.md`
- `project/wealth-intelligence/research/DATA_HUB_02_1_INDEPENDENT_REVIEW.md`
- `project/wealth-intelligence/research/DATA_HUB_02_1_2_REPORT.md`
- `project/wealth-intelligence/research/DATA_HUB_02_1_4_REPORT.md`
- `project/wealth-intelligence/research/DATA_HUB_03A_CHECKPOINT_PLAN.md`

`CURRENT_STATE.md` contém o registro operacional 03B ainda não publicado;
revisá-lo em um commit documental separado, sem misturá-lo à frente de cache.

## Piloto operacional futuro, sujeito a autorização

Provisionar apenas `%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`
com ACL Windows restritiva, separado do banco financeiro, auditoria de IA e
repositório. Configurar no processo do launcher, sem editar `.env`:

- `MARKET_CACHE_SQLITE_ENABLED=true`
- `MARKET_CACHE_SQLITE_PATH` para o caminho dedicado acima
- `MARKET_CACHE_MAX_STORE_BYTES=67108864` (64 MiB)
- `MARKET_CACHE_MAX_ENTRIES=512`

Manter a política de `SGS_432`: freshness de 6h, stale máximo de 72h,
retenção máxima de 30 dias, alerta físico em 80% e expurgo periódico. Validar
o endpoint de saúde autenticado, o refresh R3 com fonte simulada no ensaio,
integridade SQLite, orçamento físico e recuperação após reinício. O rollback
é desabilitar explicitamente `MARKET_CACHE_SQLITE_ENABLED`; o cache é
reconstruível e nunca promove observações públicas a fatos financeiros.

Para impedir que o runtime carregue alterações não aprovadas, publicar 03A
primeiro e reiniciar a partir de checkout fixado no commit aprovado. O Next.js
Turbopack recusou uma junction de `node_modules` fora do checkout no ensaio
03B; usar dependências locais copiadas para o release isolado. A URL SQLite do
banco financeiro deve ser absoluta nesse checkout. Preservar os caminhos
privados e gates Wealth/R5 ao reiniciar.
