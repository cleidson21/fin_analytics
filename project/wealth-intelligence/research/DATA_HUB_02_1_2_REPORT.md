# Data Hub 02.1.2 — revisão final do cache e preparação OPS

**Data da revisão:** 22/12/2026 UTC. **Escopo:** código de mercado, cache governado, rotas BCB/R3 e testes sintéticos. Nenhum cache operacional, banco financeiro, auditoria R5, certificado, serviço ou configuração privada foi alterado. Este registro é evidência de revisão; a autoridade de dados e os contratos R3 permanecem nos documentos canônicos.

## Veredito

| Frente | Veredito | Evidência |
| --- | --- | --- |
| Correções delimitadas de segurança e retenção | **GO sintético** | 104 testes passaram; revogação durante aquisição, 304 sem prova de pedido condicional e expurgo sem consultas têm regressões próprias. |
| Código para piloto BCB SGS 432 | **NO-GO operacional** | `get_bcb_series_observation` continua sem chamador de produção. `GET /market/indicators/{key}` lê R3; `POST /market/indicators/{key}/refresh` usa `BCBSGSAdapter`/`GovernedExternalIngestionService`. Um resultado do cache não pode ser tratado como nova aquisição R3 sem preservar `retrieved_at`, payload, validação de intervalo, proveniência e semântica bitemporal. |
| Provisionamento de SQLite | **NO-GO** | O teto de bytes soma `.sqlite`, `-wal` e `-shm` no diagnóstico, mas a escrita limita apenas `SUM(payload_bytes)`. Em SQLite descartável com teto de 131.072 bytes e payload sintético de 60.000 caracteres, o resultado foi `FRESH/persisted=True` com **181.096 bytes físicos**. O teste adversarial permanece `xfail(strict=True)`; não é aprovação. |

**Consumidor real existente:** `GET /api/v1/market/fundamentals/cvm/{dataset}` já chamava `MarketDataService.get_cvm_public_facts` no HEAD anterior. Com o store composto, ele usa sua fronteira; na configuração restrita do primeiro piloto, CVM permanece **somente em memória**, sem persistência. A saúde agora distingue esse consumidor real do método BCB ainda sem rota R3 conectada. A composição disponível em classe e teste não comprova ganho operacional para SGS 432.

## Correções realizadas

1. **Revogação em voo:** `revoke_source` e a finalização de aquisição agora se encontram sob verificação de `revoked_at` na transação que grava a observação. Uma revogação por outra instância entre reserva e resposta do fornecedor retorna `BLOCKED/SOURCE_RIGHTS_REVOKED`, sem persistir. A finalização de sucesso não apaga o estado de bloqueio. O mesmo cuidado vale para cache somente em memória e renovação 304.
2. **304 condicionado:** a presença de ETag armazenado e oferecido ao adaptador não prova envio HTTP. `ProviderFetchError` exige `conditional_request_sent=True` informado pelo transporte; sem essa prova, `UNGROUNDED_304_NOT_MODIFIED` mantém indisponibilidade e não renova freshness.
3. **Retenção sem consultas:** expurgo na abertura e manutenção periódica do store composto, com checkpoint WAL após remoção. O processo o executa sem depender de GET; uma parada prolongada é tratada na próxima abertura. Falha de manutenção é exposta no diagnóstico.
4. **Piloto restrito:** a composição operacional permite persistência apenas para `BCB_SGS:SGS_432`. Outras séries BCB, CVM, BRAPI e YFINANCE permanecem sem retenção em disco nessa configuração. `BRAPI.persist_allowed=False` e `YFINANCE.persist_allowed=False` não foram alterados.
5. **Caminho:** o validador passou a rejeitar também junctions/reparse points reconhecidos pelo Python e a proibir todo o repositório, o arquivo financeiro resolvido da configuração SQLAlchemy e o diretório de auditoria R5, mesmo quando o chamador fornece raízes adicionais. A inspeção da URL do engine não abre o banco financeiro.

**Single-flight e fencing:** os testes existentes de duas instâncias, dois processos, queda abrupta, takeover e finalização tardia passaram. A transação SQLite termina antes da chamada simulada ao provedor. Retry budget, 429, corrupção, reinício e relógio regressivo permaneceram cobertos pela seleção dirigida. Nada disso elimina os dois impedimentos de GO acima.

## Fonte e limites do piloto

O [recurso JSON SGS 432 do BCB](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom/resource/2cb57a62-49de-405d-938b-482051a6e166) identifica formato JSON e licença ODbL; o [conjunto de dados](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) identifica a série 432 como Meta Selic definida pelo Copom, diária e em percentual anual. **Elegível para retenção local com atribuição**, sujeito à integração R3 correta. A página do BCB limita consultas diárias históricas JSON/CSV por período e distingue a desativação WSDL do recurso REST. Nenhuma outra série herda automaticamente essa elegibilidade.

Observações públicas do cache seguem informativas. Nenhum resultado é promovido a patrimônio, pagamento recebido, preço de posição certificado, Planning/FIRE ou fato R3 governado por simples cache hit.

## Ensaio e comandos reproduzíveis

No Python 3.14/SQLite 3.54.1 aprovado, sem rede externa nem banco real:

```powershell
$python = Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
& $python -m pytest tests/unit/test_data_hub_02_market_cache.py tests/unit/test_data_hub_02_independent_review.py tests/unit/test_market_api.py tests/unit/test_market_read.py tests/unit/test_bcb_sgs_adapter.py tests/unit/test_bcb_sgs_client.py -q -p no:cacheprovider --disable-warnings
```

**Resultado:** `104 passed, 1 xfailed, 3 warnings`. O `xfail` é exclusivamente o teto físico ainda não atendido. O teste de reconstrução cria cache e uma fixture financeira em diretório descartável, remove somente o cache descartável após fechamento, recria o store vazio e comprova SHA-256 inalterado da fixture financeira. Nenhuma chamada autenticada real foi feita. `git diff --check` passou.

## Procedimento OPS preparado, ainda não autorizado para execução

**Pré-condições para reavaliar GO:** integrar a aquisição `SGS_432` ao consumidor R3 existente sem alterar o contrato de certificação ou fabricar uma nova observação a partir de cache; impor e testar o teto físico sobre SQLite + WAL + SHM após concorrência, checkpoint e reinício; repetir o ensaio com dois processos e com o launcher aprovado. Até lá, não configurar a flag nem criar o arquivo no destino operacional.

Após esses testes e autorização OPS separada, a sequência mínima é:

1. Em janela exclusiva, resolver `%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`; conferir que não existe store prévio, que caminho/ancestrais não são junctions e que ele é disjunto do repositório, do banco financeiro efetivo e de `%LOCALAPPDATA%\FinAnalytics\security\ai-audit`. Conferir identidade do processo, ausência de escritores desconhecidos e ACL antes de criar qualquer diretório.
2. Criar somente o diretório dedicado. Restringir ACL ao titular do processo backend e `SYSTEM`; verificar herança removida e resultado com `Get-Acl`. Não guardar o caminho/segredos em arquivo versionado.
3. No mecanismo privado do launcher, definir `MARKET_CACHE_SQLITE_ENABLED=true`, `MARKET_CACHE_SQLITE_PATH=<caminho absoluto validado>`, `MARKET_CACHE_MAX_STORE_BYTES=268435456` e `MARKET_CACHE_MAX_ENTRIES=512`. O código mantém payload ≤1 MiB, frescor de 6 h, stale ≤72 h e retenção ≤30 dias para a categoria macro. Preservar Wealth, IA LOCAL_ONLY e demais variáveis existentes.
4. Usar `scripts/start_dev.ps1 -PreflightOnly`, depois reinício controlado pelo mesmo launcher. Conferir `/api/v1/market/integrations/health` autenticado: store anexado, política persistente apenas `SGS_432`, métricas físicas ≤256 MiB, alerta a partir de 80%, ausência de erro de manutenção. Confirmar que a rota R3 integrada preserva valores, licença, datas e proveniência; um hit de cache reduz chamada externa sem criar fato financeiro novo.
5. Em falha, desligar **somente** `MARKET_CACHE_SQLITE_ENABLED` no mecanismo privado e reiniciar em janela exclusiva. Validar `PROCESS_MEMORY_BOUNDED`, rotas R3 e sistema financeiro. Preservar o arquivo de cache para diagnóstico/descartar apenas após encerrar handles e respeitar a retenção/licença. O cache é reconstruível e não precisa entrar no backup financeiro ou da auditoria HMAC.

**Não solicito autorização operacional nesta rodada**, pois o piloto BCB ainda não usa o cache no fluxo R3 e o limite físico permanece reprovado. Não houve provisionamento, reinício, migration, commit ou push.
