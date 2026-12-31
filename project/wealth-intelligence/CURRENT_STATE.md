# Current Repository State

## 2026-12-31 — Pierre renovado e Checkpoint 03C operacional

O Checkpoint 03C foi publicado em `dd8e36f` e o launcher aprovado executa o
checkout isolado `%LOCALAPPDATA%\FinAnalytics\worktrees\ops-smart-import-03c-dd8e36f`
nesse commit, sem incluir os arquivos de pesquisa pendentes. O frontend de
importação universal em três etapas e o backend responderam nas portas 3000 e
8080. A revisão sintética incluiu 35 testes Python, 14 Vitest, TypeScript,
ESLint e duas jornadas Next.js + FastAPI com SQLite descartável nas revisões
`e4b6a2c9d713` e `f2c8d4a1b905`.

O certificado Pierre foi renovado por 30 dias, com titular e inventário
anteriores preservados e capabilities exatas `read`, `import`, `history` e
`governance.write`. O certificado anterior e a revisão original continuam
guardados fora do Git. O seletor do `.env` privado, compartilhado pelo checkout
operacional, aponta para o novo certificado; sua validade termina em
`2027-01-30T17:14:36Z`. A checagem read-only após o reinício confirmou seleção,
assinatura e capabilities. O banco financeiro permanece em `f2c8d4a1b905`,
com `quick_check=ok` e zero violações de FK. Wealth D3 continuou com
`wealth.read` e `wealth.import`, sem `wealth.write`; a auditoria R5 permaneceu
`ACTIVE` com zero execuções irresolutas. O gate
`DATA_HUB_CONFIRMATION_ENABLED=false` foi mantido no launcher. A verificação
HTTP sem sessão autenticada confirmou 200 em `/login`, na página de importação
e no OpenAPI, e 401 nas rotas financeiras protegidas. A conferência visual
autenticada pelo titular permanece separada.

## 2026-12-30 — Checkpoint Data Hub 03A operacional

O registro 03B foi publicado separadamente em `d8785e7`. O checkpoint seletivo
do cache foi publicado em `3884bb0` (`origin/develop`), preservando o trabalho
Open Finance fora do commit. O launcher aprovado executa o checkout isolado
`%LOCALAPPDATA%\FinAnalytics\worktrees\ops-datahub-03a-3884bb0`, fixado em
`3884bb0`, com Python 3.14.0 e SQLite 3.54.1. O schema financeiro permanece
`f2c8d4a1b905`; `DATA_HUB_CONFIRMATION_ENABLED=false`.

O cache operacional dedicado usa SQLite sob
`%LOCALAPPDATA%\FinAnalytics\cache\market\market-cache.sqlite`, com ACL
protegida para o titular local e SYSTEM, teto físico de 64 MiB (67.108.864
bytes), alerta em 80% e máximo de 512 entradas. A persistência é admitida
somente para `BCB_SGS:SGS_432`; BRAPI, YFINANCE, CVM e as demais séries BCB não
foram habilitadas. A aquisição pública única pelo fluxo R3 resultou em
`SUCCESS`, uma chamada upstream observada e uma entrada persistida. A leitura
posterior da mesma janela foi um hit sem rede, preservando `retrieved_at`.
`PRAGMA integrity_check=ok`, zero violações de FK, journal `DELETE` e 40.960
bytes físicos foram verificados. Wealth D3 manteve `wealth.read` e
`wealth.import` (sem `wealth.write`); a auditoria R5 permaneceu `ACTIVE`, com
cadeia íntegra e zero execuções pendentes. O frontend e backend responderam nas
portas 3000 e 8080.

## 2026-12-30 — Checkpoint Data Hub 03B operacional

O commit `66b61fb` foi publicado em `develop`. A migration protegida avançou o
banco operacional de `e4b6a2c9d713` para `f2c8d4a1b905` com backup e ensaio de
restauração, comparação lógica, integridade `ok` e zero violações de chaves
estrangeiras. As cinco tabelas e 12 triggers Data Hub estão presentes; a tabela
de entradas observadas permanece vazia. A confirmação operacional está fechada
(`DATA_HUB_CONFIRMATION_ENABLED=false`).

Os serviços 3000/8080 foram iniciados pelo launcher aprovado a partir do
checkout isolado `%LOCALAPPDATA%\FinAnalytics\worktrees\ops-datahub-03b-66b61fb`,
fixado em `66b61fb`. Esse checkout usa os arquivos de configuração privados
existentes por hard link e uma cópia local de `frontend/node_modules`; nada
disso é versionado. Esse foi o checkout operacional anterior ao 03A. Para
reiniciar o estado atual, use o checkout 03C e o bloco abaixo. A URL relativa do
`.env` apontaria para o checkout isolado; por isso a URL do banco é definida
explicitamente na sessão.

## Reinício local após desligamento — Wealth D3 e IA LOCAL_ONLY

Em PowerShell, após verificar que as portas 3000/8080 estão livres, execute o
launcher aprovado com as variáveis apenas nesta sessão:

```powershell
$repo = Join-Path $env:USERPROFILE 'Pictures\fin_analytics_v2'
$release = Join-Path $env:LOCALAPPDATA 'FinAnalytics\worktrees\ops-smart-import-03c-dd8e36f'
$financialDb = Join-Path $repo 'database\fin_analytics.db'
$cacheDb = Join-Path $env:LOCALAPPDATA 'FinAnalytics\cache\market\market-cache.sqlite'
if (-not (Test-Path -LiteralPath $financialDb -PathType Leaf) -or
    -not (Test-Path -LiteralPath $cacheDb -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $release '.env') -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $release 'frontend\.env.local') -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $release 'frontend\node_modules') -PathType Container)) {
    throw 'Banco, cache ou checkout operacional privado indisponível'
}
Set-Location -LiteralPath $release
if ((git rev-parse HEAD).Trim() -ne 'dd8e36f9ae8e0d0dd65c7111e28d9d6033147fa6' -or
    (git status --porcelain)) { throw 'Checkout operacional diferente do checkpoint aprovado' }
$ledgerSelector = @(Select-String -LiteralPath (Join-Path $release '.env') -Pattern '^LOCAL_LEDGER_CERTIFICATE_FILE=')
if ($ledgerSelector.Count -ne 1 -or
    -not (Test-Path -LiteralPath $ledgerSelector[0].Line.Split('=', 2)[1] -PathType Leaf)) {
    throw 'Seletor privado Pierre ausente ou certificado indisponível'
}
$env:FINANALYTICS_PYTHON = Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
$env:DATABASE_URL = 'sqlite:///' + ($financialDb -replace '\\', '/')
$private = Join-Path $env:LOCALAPPDATA 'FinAnalytics\wealth_scope'
$installation = Join-Path $private 'installation.json'
$certificate = Join-Path $private 'certificate.json'
$auditRoot = Join-Path $env:LOCALAPPDATA 'FinAnalytics\security\ai-audit'
$auditStore = Join-Path $auditRoot 'store'
$auditConfig = Join-Path $auditRoot 'keys\private-audit.json'
if (-not (Test-Path -LiteralPath $installation -PathType Leaf) -or
    -not (Test-Path -LiteralPath $certificate -PathType Leaf)) { throw 'Certificado Wealth privado indisponível' }
if (-not (Test-Path -LiteralPath (Join-Path $auditStore 'audit.sqlite3') -PathType Leaf) -or
    -not (Test-Path -LiteralPath $auditConfig -PathType Leaf)) { throw 'Auditoria IA privada indisponível' }
if (@(Get-NetTCPConnection -State Listen -ErrorAction Stop |
    Where-Object LocalPort -in @(3000,8080)).Count) { throw 'Porta ocupada: identificar o processo antes de iniciar' }
$env:WEALTH_SCOPE_INSTALLATION_FILE = $installation
$env:WEALTH_SCOPE_CERTIFICATE_FILE = $certificate
$env:WEALTH_SCOPE_ENABLED = 'true'
$env:LOCAL_LEDGER_ENABLED = 'true'
$env:AI_OPERATIONAL_AUDIT_DIR = $auditStore
$env:AI_OPERATIONAL_AUDIT_CONFIG_FILE = $auditConfig
$env:OLLAMA_LOCAL_ENDPOINT = 'http://127.0.0.1:11434'
$env:AI_R4_GATE_OPEN = 'true'
$env:OLLAMA_EXECUTION_ENABLED = 'true'
$env:DATA_HUB_CONFIRMATION_ENABLED = 'false'
$env:MARKET_CACHE_SQLITE_ENABLED = 'true'
$env:MARKET_CACHE_SQLITE_PATH = $cacheDb
$env:MARKET_CACHE_MAX_STORE_BYTES = '67108864'
$env:MARKET_CACHE_MAX_ENTRIES = '512'
& .\scripts\start_dev.ps1 -PreflightOnly
if (-not $?) { throw 'Preflight falhou' }
& .\scripts\start_dev.ps1
```

Mantenha a janela do launcher aberta enquanto usa o produto. Confirme
`http://127.0.0.1:8080/openapi.json` e `http://127.0.0.1:3000/login`.
O certificado expira em 17/01/2027 às 23:50 (UTC−03); após expiração ou
revogação, pare e obtenha nova autorização antes de emitir outro. Nunca copie
os arquivos privados ou seus conteúdos para o repositório. Se o preflight,
ACL ou certificado falhar, não force fallback para Pierre nem altere as
capabilities. O desligamento normal da janela encerra os serviços iniciados
pelo launcher.

O SQLite de auditoria de IA e as chaves ficam sob `%LOCALAPPDATA%`, em
diretórios privados disjuntos do banco financeiro. O reinício acima apenas
reabre o store já provisionado e aplica a autorização R5.6 somente aos
processos iniciados pelo launcher. Para reverter, encerre somente essa
instância identificada, altere as duas flags acima para `false` e reinicie
pelo mesmo launcher; nunca remova o store ou as chaves para desativar IA.

## R5.6 — IA local ativada sob autorização do titular

O Ollama local respondeu no loopback com `qwen3.5:4b-q4_K_M`
(`4.2B/Q4_K_M`, digest iniciado por `d8b0f5e9760c`). A configuração
operacional autorizada fixa contexto 8192, saída 2048, concorrência 1,
timeout de 30 segundos, auditoria durável e validação factual. O launcher
iniciou frontend 3000 e backend 8080 com os dois gates R4/Ollama ativos e
Wealth D3 preservado; ambos responderam 200. A trilha HMAC permaneceu
`ACTIVE` e sem INTENT pendente na verificação de ativação. A rota
`/operations/status` exige autenticação (401 anônimo). Não houve inferência
com dados financeiros reais nem homologação autenticada nesta rodada.

## R5.5 — Auditoria operacional de IA provisionada

O SQLite dedicado foi criado sob o diretório privado de auditoria em
`%LOCALAPPDATA%`, com chaves HMAC independentes, política de 1 GiB, retenção
prevista de 24 meses e alerta em 80%. ACLs protegidas e disjuntas foram
verificadas; a cadeia inicial e um backup consistente com ensaio de
recuperação em destino separado passaram. O contrato de status retornou
`ACTIVE` na verificação local; a rota HTTP exigiu autenticação (401 anônimo).
Frontend e backend responderam 200 após reinício pelo launcher, mantendo
Wealth D3. `AI_R4_GATE_OPEN` e `OLLAMA_EXECUTION_ENABLED` permanecem falsos;
não houve inferência nem homologação autenticada da interface nesta rodada.

## 2026-12-18 — Certificado Wealth D3 emitido e ativado no launcher local

Após confirmação específica do titular, o procedimento existente emitiu
certificado privado Wealth para a conta patrimonial canônica, com validade de
30 dias e apenas `wealth.read`/`wealth.import`. Diretório e arquivos receberam
ACL Windows protegida para o usuário local e SYSTEM, fora do repositório.
Validação em leitura confirmou titularidade, conta, assinatura, independência
de Pierre e recusa de `wealth.write` e de outro titular. Sete testes D3
sintéticos passaram, incluindo revogação/expiração. Com a janela operacional
livre, o launcher aprovado iniciou frontend 3000 e backend 8080 com caminhos
privados e `WEALTH_SCOPE_ENABLED=true` apenas no ambiente dos processos;
ambos responderam HTTP 200. Não houve login autenticado nem confirmação de
runs financeiros nesta rodada. A configuração de ativação deve ser repetida
em eventual novo launcher, pois `.env` não foi alterado. O gate R4 e
`OLLAMA_EXECUTION_ENABLED` continuam fechados. A revisão R5.4 de auditoria IA
aguarda a entrega efetiva do Neon.

## 2026-12-17 — Briefings implantados, serviços locais disponíveis

O procedimento OPS protegido aplicou exclusivamente `d7a4b8c2e610 →
e4b6a2c9d713` no banco operacional e terminou `VERIFIED`, com backup
consistente, SHA-256, ensaio de restauração, comparação lógica e integridade.
Leitura posterior confirmou `integrity_check=ok`, zero violações de chaves
estrangeiras e tabela `deterministic_briefing_runs` presente, ainda sem runs
operacionais. O launcher aprovado iniciou backend em 8080 e frontend em 3000:
OpenAPI e `/login` responderam HTTP 200, as rotas de histórico/recuperação
estão montadas e o histórico anônimo respondeu 401. Quatro testes sintéticos
direcionados de Briefings passaram; nenhuma execução autenticada real foi
criada. Os três runs MyProfit permanecem sem decisão do titular, e Wealth/IA
LIVE seguem desativados.

## 2026-12-16 — D1/D7 implantadas; R3.2 de Briefings validada localmente

O procedimento OPS autorizado aplicou `9f3c7d21a6b4 → c28e7b51d492 →
d7a4b8c2e610` no banco operacional, com backup consistente, checksum,
ensaio em cópia, comparação lógica e status `VERIFIED`. A verificação posterior
em leitura mostrou `integrity_check=ok`, zero violações de chave estrangeira e
OpenAPI 200. Nenhum run financeiro foi retomado ou confirmado; Wealth e IA LIVE
permanecem desativados. Naquele checkpoint, a migration de Briefings
`e4b6a2c9d713` permanecia somente em código e ensaio descartável.

Na revisão direcionada R3.2, sete testes de Briefings passaram. A aquisição de
lock falha fechada, a justificativa de recuperação fica persistida, e a
finalização usa atualização condicional. Ensaio isolado com dois processos no
Windows confirmou contenção e liberação do lock. Uma intercalação controlada
entre desbloqueio e remoção do arquivo não produziu dois locks simultâneos no
Windows, pois a remoção foi recusada enquanto outro handle estava aberto.
Esse resultado não homologa a semântica de unlink em Linux. A revisão R3.2
autoriza um GO técnico para considerar a migration de Briefings na instalação
local Windows, mas sua aplicação operacional exige autorização separada.

## 2026-12-15 — Homologação sintética D7 e diagnóstico OPS

O painel D7 passou em navegador headless com Next.js e FastAPI efetivos,
SQLite descartável na revisão intermediária `d7a4b8c2e610` e fixtures
sintéticas de 52 competências, sete divergentes. Foram exercitados vínculo
documental, nova base observada, recuperação explícita de run, revisão D1
posterior, rejeições de checksum/escopo/moeda/digest obsoleto, preservação
append-only e idempotência. O teste não constitui homologação dos runs reais.
Na revisão D7, o histórico de briefings retorna indisponibilidade estruturada
`BRIEFING_RUNS_SCHEMA_PENDING` (503), sem bloquear startup nem as demais rotas.
Os testes HTTP de briefings na revisão final passaram após correções R3.1 do
Neon. O banco operacional foi consultado apenas em leitura: permanece em
`9f3c7d21a6b4`, com `integrity_check=ok`, sem violações de chave estrangeira;
o diagnóstico OPS não encontrou listener na porta 8080, processo do projeto
ou marker de manutenção. A implantação real exige autorização própria.

## 2026-12-15 — Migration de briefings em isolamento

A migration `e4b6a2c9d713` sucede linearmente `d7a4b8c2e610` e cria
`deterministic_briefing_runs` com titular, unicidade de tentativas e chave de
idempotência, estados consistentes, índices e proteção contra execuções
`RUNNING` simultâneas por período. O ensaio descartável cobre
`9f3c7d21a6b4 → c28e7b51d492 → d7a4b8c2e610 → e4b6a2c9d713`,
preservando as linhas preexistentes. O helper OPS aceita a cadeia linear
inteira; a aplicação real continua sem autorização.

O código R3.1 do Neon corrigiu a chamada de Recorrências e incluiu recuperação
explícita de `RUNNING`; os testes HTTP direcionados passaram. A revisão
independente ainda aponta que a aquisição de lease do sistema operacional
precisa falhar fechada quando o lock não puder ser obtido, e que o motivo
informado na recuperação aparece apenas na resposta, sem persistência durável.
Esses itens não afetam a implantação intermediária D7, que não cria a tabela
de briefings.

## 2026-12-14 — D7 implementada somente em código e SQLite descartável

A regularização de Evolução possui vínculo documental verificável ao run
histórico e transição explícita para nova base `SOURCE_OBSERVED`, com prévia de
efeitos, digest, transação e preservação append-only das versões anteriores.
A migration sucessora `d7a4b8c2e610` foi ensaiada em SQLite descartável;
o schema operacional continua informado como `9f3c7d21a6b4`. Nada foi
aplicado aos três runs reais. A via documental recusa staging afetado por
omissão legada de `op_finalizadas` negativo; esse caso exige avaliação da nova
base integral, sem retificação automática. A interface Neon ainda precisa
integrar a escolha D7; o contrato HTTP está no código e no documento de fonte.
Leitura operacional `mode=ro`/`query_only=ON` confirmou uma conta patrimonial,
52 competências ativas e as mesmas 52 competências únicas em cada um dos dois
runs pendentes de Evolução. Os três runs permanecem `FAILED`, sem fatos gravados
por eles e elegíveis apenas para retomada explícita; hash do arquivo original
e declaração de escopo ainda exigem a prévia D7 do titular.
Na revisão delimitada, `deterministic_intelligence_orchestrator.py` ainda lê
Income, importações MyProfit, Wealth Home e composição observada sob apenas o
escopo Pierre da rota `intelligence.py`. Antes da ativação Wealth, o Neon deve
exigir também `wealth.read` nessas leituras híbridas, preservando o bloqueio
se a autorização Wealth faltar. O drawer de aportes coletivos rotula o total
como soma teórica calculada e não o apresenta como capacidade sustentável.


## 2026-12-14 — diagnóstico operacional MyProfit D1 (somente leitura)

No banco operacional em `9f3c7d21a6b4`, o run recente de Evolução tem 52/52
linhas válidas em staging e recuperação explícita disponível. Sete competências
de junho a dezembro de 2026 divergem da versão ativa; as duas exportações
pendentes de Evolução cobrem as mesmas 52 competências e não têm precedência
financeira automática. O run anterior também tem staging íntegro; o run de
Proventos permanece sujeito ao contrato CONF independente. Nenhum run foi
retomado ou confirmado nesta verificação.

A revisão D1 ainda não é elegível para as divergências reais: a versão ativa
anterior não preserva SHA-256, escopo declarado nem moeda de apresentação
comparável; a exportação recente também não declara escopo. Aplicar
`c28e7b51d492` não supre essa evidência. É necessária decisão governada sobre
como vincular evidência original verificável a essas versões, sem criar hashes,
moedas ou escopos retrospectivos por inferência. Nenhum valor financeiro privado
foi reproduzido neste documento.

No E2E integrado, cinco conflitos sintéticos foram decididos na interface,
recalculados e confirmados contra FastAPI e SQLite migrado em isolamento; cinco
linhas append-only, idempotência e rejeição de revisão obsoleta foram verificadas.
No schema sintético anterior, a API recusou a confirmação com
`EVOLUTION_REVISION_SCHEMA_PENDING`. A interface ainda reduz esse erro
estruturado à mensagem genérica `API request failed with status 409`; o frontend
deve apresentar o motivo de schema pendente ao titular. Esses testes não
homologam a revisão dos runs operacionais.

## 2026-12-14 — consolidação delimitada D1–D4

D1 foi reensaiada no runtime Python 3.14.0/SQLite 3.54.1 contra cópia SQLite
descartável da revisão `9f3c7d21a6b4`: cadeia direta, backup, restauração,
upgrade exato `c28e7b51d492`, comparação lógica de todas as tabelas anteriores,
integrity_check e foreign_key_check. O teste de downgrade vazio e o bloqueio de
downgrade com revisões preservadas continuam no contrato. A revisão operacional
não foi aplicada; a execução de subprocesso OPS que depende do `.env` privado
não foi usada no sandbox de testes.

D3 separa explicitamente consultas de Monitor `?domain=MACRO` (certificado
Wealth quando ativado) de orçamento (`?domain=BUDGET` ou `ALL`, certificado
Pierre também requerido). Criação, edição, avaliação e reconhecimento de
ocorrências BUDGET_PERCENT exigem os dois domínios. A lista de importações
aceita `source_domain=MYPROFIT|PIERRE|ALL`; no modo Wealth, MYPROFIT não depende
do histórico Pierre, enquanto PIERRE/ALL preservam essa capability. A flag
Wealth permanece desligada e nenhum certificado privado foi emitido.

Composição observada expõe `top5_concentration_percent` sobre o subtotal de
posições cobertas da mesma observação e moeda, inclusive quando há menos de
cinco posições; não representa concentração integral se a cobertura é parcial.
Importações aceitam filtros opcionais `status` e `q` antes da paginação, com
pesquisa apenas no nome de arquivo divulgado. `/operations/status` informa
`ai_runtime` como política e estados não sondados, sem ligar inferência.
FIRE já transmite a trajetória mensal no resultado do Engine em
`projection.projection_result.periods`; teste de integração do serviço e
mapper confirmou premissas, horizonte e valor final iguais ao mesmo cálculo.
Planning/FIRE não consomem composição observada parcial.

D5 permanece sem política de retificação: o detalhe de Ativos/Proventos
agrega um inventário de impacto somente leitura por run, conta, fatos diretos,
evidências vinculadas e runs dependentes do mesmo titular. Identidades
persistidas não comprovam custódia de Ativos nem reversibilidade de efeitos;
nenhuma substituição ou invalidação foi ativada.
Validação desta rodada: preflight Python 3.14.0/SQLite 3.54.1, 57 testes Python
direcionados e cinco jornadas Playwright com Next.js/FastAPI efetivos e dados
sintéticos, incluindo login após hidratação sem credenciais na URL. Isso não
equivale a homologação autenticada do banco operacional.


## 2026-12-13 — Revisão de Evolução e escopo Wealth (ensaio sintético)

A regressão Pierre completa passou no Python 3.14.0/SQLite 3.54.1: 246/246.
Os 17 casos antes bloqueados por 403 decorriam da comparação do nome RAW da
conta com o certificado. A chave certificada permanece `(provider, external_id)`;
nomes não ampliam o universo de contas. Não houve importação Pierre real.

D1 tem revisão individual de competências divergentes de Evolução na prévia e
confirmação: `KEEP_EXISTING` ou `ADMIT_SOURCE`, motivo, fingerprint, revisão e
recálculo dentro de `BEGIN IMMEDIATE`. A migration sintética
`c28e7b51d492` acrescenta histórico append-only; uma versão admitida atualiza
todos os campos da competência e a anterior permanece no histórico. Sem essa
migration no banco operacional, a revisão retorna
`EVOLUTION_REVISION_SCHEMA_PENDING`; o schema real reportado permanece
`9f3c7d21a6b4`. A leitura `AS_OF_STRICT` recupera uma versão anterior somente
se o histórico de revisão comprová-la; `LATEST_KNOWN_FOR_MONTH` lê a ativa.

D3 possui certificado Wealth privado, assinado, com titular, instalação, banco,
conta, capabilities, prazo e revogação. `WEALTH_SCOPE_ENABLED` permanece falso
por padrão; a ativação exige provisionamento explícito, sem alterar o certificado
Pierre. Com D3 ativada, Owned Assets, Portfolio Readiness, Observed Composition,
Income, alocação desejada, upload, prévia, confirmação, retomada e leitura por
run MyProfit usam a autorização Wealth. A lista geral de runs mantém seu
filtro de titularidade e requer separação por domínio em etapa posterior.
As leituras legadas de Evolução, Dividendos e detalhe por ticker também exigem
o certificado Wealth quando D3 estiver ativada.
Monitor macro ainda usa a autorização Pierre até a separação segura das regras
híbridas. Em D2, `total_atual` das novas importações permanece no staging
confirmado com SHA e alimenta apenas a composição observada; não há backfill
histórico nem promoção à valoração conciliada 10.5-B.

Validação final dirigida no runtime aprovado: 290 testes Python passaram,
incluindo os 246 cenários Pierre; cinco jornadas de navegador passaram com
Next.js e FastAPI sobre banco e credenciais sintéticos. TypeScript e ESLint dos
arquivos frontend tocados passaram; `git diff --check` passou. O Vitest do
login não iniciou nesta sessão porque o sandbox negou a leitura do diretório
necessária ao carregamento de `vitest.config.ts`. O formulário de login agora
aguarda hidratação antes de habilitar envio e declara `method="post"`, impedindo
que uma submissão nativa precoce coloque credenciais na URL. Não houve teste
autenticado no banco operacional nem ativação do novo certificado Wealth.

Após acrescentar a guarda D3 às seis leituras legadas de Investimentos,
16 testes dirigidos de D1/D3/isolamento SQLite passaram e `git diff --check`
continuou limpo.


## 2026-12-13 — Governança P0 e decisões INV D1–D4

O proprietário aprovou D1–D4; a seção histórica de 12/12 abaixo registra o
estado anterior à aprovação. Nesta execução, recuperação MyProfit compara o
staging com `valid_rows` (rodapés e avisos não invalidam linhas legítimas), e
retentativa de confirmação parcial exige mesma identidade, hash e decisão.
Prévia e listas de importações expõem contadores com ausência preservada,
paginação e nome de arquivo sem caminho privado. Proventos agora reverte a
transação inteira quando um vínculo intermediário falha. Governança Pierre
preserva estado e proveniência no rollback e não cria auditoria para no-op.
Diagnósticos Pierre respeitam `history`; verificações profundas de banco e
backup permanecem sob demanda.

O bootstrap inicial de Evolução foi validado de upload a confirmação em SQLite
descartável sob titular único. A leitura descritiva usa
`LATEST_KNOWN_FOR_MONTH` e expõe o conhecimento da observação; Planning/FIRE
continua estrito. `/investments/observed-composition` calcula subtotal e
concentração de linhas homogêneas do mesmo arquivo confirmado com cobertura e
autoridade `SOURCE_OBSERVED`, sem escrever valores por posição nem liberar
10.5-B. Essa rota ainda exige o certificado Pierre; D3 e revisão auditada de
competências alteradas de D1 não estão operacionais. D5 permanece contrato de
correção durável a preparar. Não houve migration ou alteração financeira real.

Validação sintética desta execução: 15 testes do ciclo MyProfit, 38 de
Governança/prontidão/recuperação, 3 de qualidade/composição, 2 regressões
adicionais de titularidade/bootstrap, 2 testes FastAPI de integração e cinco
jornadas Playwright passaram. O arquivo completo de regressão Pierre teve
229 aprovações e 17 falhas em cenários de importação com `403` de certificação;
essa divergência entre fixture e certificado exige análise delimitada antes de
ser declarada regressão operacional. `git diff --check` passou. O runtime
`.venv` usa SQLite 3.50.4; o runtime aprovado do launcher usa 3.54.1 e
aprovou um teste OPS de upgrade/downgrade exclusivamente sintético. A leitura dos
runs operacionais para elegibilidade de retomada não foi executada porque o
ambiente desta sessão negou acesso à configuração privada; os runs reais
permaneceram intocados.

## 2026-12-12 — revisão delimitada INV-01–14 (backend de Investimentos)

As leituras legadas de Evolução, Dividendos e ativo por ticker agora exigem
escopo MyProfit único, conta canônica e runs concluídos do titular. Dividendos
legados excluem pagamentos futuros e não atribuem moeda ou total comparável
sem evidência; o detalhe separa `reported_current_value` de valoração
certificada. A antiga `/investments/dashboard/allocation` retorna 409
`LEGACY_ALLOCATION_UNCERTIFIED`, pois misturava custo e mercado. O PUT direto
de posição continua bloqueado. O frontend que ainda consome esses contratos
precisa tratar `null` e o 409, sem apresentar zero ou peso fictício.

`owned-assets/{id}` filtra a identidade no SQL e reutiliza o escopo já
verificado por readiness; teste SQL sintético confirmou uma resolução de
histórico por detalhe. `PatrimonialRegister` aceita universos vazios apenas após declaração explícita
de cobertura. Intelligence trata ausência de patrimônio como ausência, e
proveniência inconsistente como 503. O parser MyProfit preserva quantidades e
percentuais Decimal no staging, reconhece rodapé estrito, rejeita mês com ano
de dois dígitos e números ambíguos; upload tem teto de 5 MiB. Income indexa
linhas de evidência por run sem perder detecção de duplicidade. Leituras de
prontidão e Governança evitam carregar JSON de staging quando não usado.
brapi associa lacunas à ordem cronológica, yfinance preserva preço unitário
pequeno e o cache local é limitado. Novas regras Monitor sem avaliador de
preço/RSI retornam 422; regras existentes explicitam `evaluation_state`.

D1–D4 do parecer de Investimentos **não foram aprovadas operacionalmente**:
bootstrap/revisões MyProfit, composição observada, escopo Wealth independente
de Pierre e modo temporal descritivo continuam propostas isoladas. Nenhuma
migration ou escrita financeira real ocorreu. A rota de asset legada e o
registro patrimonial foram verificados em SQLite descartável; homologação
autenticada no banco operacional segue pendente.
Validação delimitada: 110 testes Python passaram, um teste OPS dependente da
versão SQLite 3.54.1 foi excluído por runtime local 3.50.4; cinco jornadas
Playwright integradas passaram com FastAPI/Next e dados sintéticos. O teste
de navegador não constitui homologação autenticada no banco operacional.

## 2026-12-12 — correções delimitadas do backend financeiro

O parecer independente F-01–F-20 foi confrontado com código e testes. As
correções desta rodada cobrem autorização de leituras patrimoniais legadas e
histórico, bloqueio do PUT de posição sem revisão/auditoria, autenticação,
datas-limite, categoria efetiva, recorrências negativas, ausência versus zero
e leituras repetidas. O certificado local continua verificado por chamada;
a verificação runtime evita construir o digest offline descartado, preservando
as contas certificadas, namespaces, órfãos e colisões. Em SQLite sintético com
500 linhas, cinco verificações runtime levaram aproximadamente 0,007 s contra
0,020 s do inventário offline; isso não mede latência operacional.
Em 12 mil transações sintéticas, `EXPLAIN QUERY PLAN` mudou de `SCAN
transactions` para `SEARCH ... USING COVERING INDEX` após índices candidatos
para classificação/data e data. O ganho de latência e o custo de escrita não
foram medidos; nenhuma migration foi criada ou aplicada nesta rodada.

`dashboard/summary-v2` inclui `coverage.current/previous` e retorna `null`
para KPIs sem fatos classificados; `budget/monthly/{month}` retorna
`realized_brl=null` quando a cobertura de despesa é ausente. A interface deve
exibir indisponibilidade, sem converter `null` em zero. A limitação cambial
e a valoração 10.5-B permanecem bloqueadas conforme seus contratos.

Os dois conflitos de Evolução do run pendente foram examinados em leitura:
competências 2026-11 e 2026-12 divergem em conjuntos distintos de campos.
A prévia agora apresenta valores anterior/novo e origens em ambiente privado;
causa e política de revisão mensal não estão comprovadas. Nenhuma confirmação,
retomada, migration ou escrita financeira real foi executada.

Validação: 337 testes Python direcionados passaram antes dos ajustes finais
de nomes de conta e filtro de tipo; 10 testes focados passaram após eles. O
runner isolado de navegador aprovou cinco jornadas Next.js/FastAPI com SQLite
sintético. O seletor E2E da revisão MyProfit foi alinhado ao rótulo atual da
interface, sem alterar seus componentes. Não houve homologação autenticada
no banco operacional.

## 2026-12-11 — retomada explícita de staging MyProfit

Dois runs operacionais recentes (Proventos e Evolução) foram inspecionados
somente em leitura: ambos estão `FAILED`, com staging integral, SHA-256 dos
originais conhecidos conferido, sem erro de parser ou confirmação registrado
e sem fatos financeiros ligados às respectivas execuções. O código anterior
usava `FAILED` também para o botão de descarte e não registrava a causa; a
requisição HTTP histórica de descarte não estava disponível para atribuição.
A reavaliação somente leitura encontrou em Proventos uma divergência
`PAYMENT_AMOUNT_DIFFERS`; em Evolução, duas `MONTHLY_VALUES_DIFFER`.
Retomar o staging não decide essas divergências nem autoriza confirmação.
O código atual oferece `POST /api/v1/governance/imports/{run_id}/resume` somente
após reconhecimento explícito, hash esperado, titularidade, staging íntegro e
ausência de escrita financeira do run. A ação volta à revisão, não confirma
nem reprocessa o arquivo. O descarte agora registra auditoria mínima e rejeita
run concluído. Nenhuma retomada real foi executada; a instância em 8080 ainda
não expõe a rota nova e precisa de reinício controlado fora desta execução.

## 2026-12-11 — ativo público admitido e pendências operacionais

Validação desta rodada: 34 testes Python direcionados e quatro jornadas
Playwright com Next.js/FastAPI/SQLite descartáveis passaram. A suíte integrada
incluiu consulta pública sem posição, detalhe por `asset_id`, fila de pendências,
upload MyProfit sintético, conflito, decisão individual, idempotência e rejeição
de decisão obsoleta. Isso não comprova disponibilidade dos fornecedores nem
homologação autenticada no banco real. Nenhum serviço operacional foi reiniciado.

`GET /api/v1/market/assets/B3/{symbol}` usa exclusivamente os cinco símbolos
admitidos pelo contrato brapi R3-G, sem exigir Watchlist ou posição. O retorno
separa identidade pública, histórico de fechamento ajustado, cotação corrente
não admitida, fundamentos sem vínculo temporal certificado e posição privada
não incluída. `freshness=UNKNOWN` conserva a lacuna de calendário de pregão;
data efetiva e aquisição não são confundidas. Uma lacuna conhecida antes da
última sessão suprime a variação entre as duas observações. KNCR11 permanece
fora da admissão. A rota antiga Radar e `owned-assets` foram preservadas.

`GET /api/v1/governance/pending-actions` lista, por titular e com paginação,
revisões de runs MyProfit com staging presente, falhas de importação e divergências já
excluídas da confirmação. Retorna referências e ações de consulta aos fluxos
existentes, não RAW, motivo livre do titular nem correção financeira. A mesma
divergência documental não é contada duas vezes. O frontend ainda não consome
este contrato; AGG real não foi confirmado ou alterado.

Consulta pública delimitada: o [exemplo PETR4 da brapi](https://brapi.dev/api/v2/stocks/quote?symbols=PETR4)
respondeu com identidade e moeda BRL no endpoint de demonstração; o adapter local de histórico retornou
`PROVIDER_UNAVAILABLE/RESPONSE_OR_NETWORK`, logo não há prova de aquisição
operacional nesta execução. O adapter yfinance retornou indisponível por erro
local de cache ao consultar PETR4.SA; não houve repetição. O [portal oficial FCA
da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca)
respondeu e publicou o conjunto estruturado, mas o adapter de ZIP não
foi acionado nesta rodada. Nenhuma dessas observações libera campo, instrumento
ou valoração adicionais.

## 2026-12-10 — detalhe governado por ativo e E2E patrimonial

`GET /api/v1/investments/owned-assets` e `/{asset_id}` leem a última posição
observada por identidade estável `assets.id` no único escopo MyProfit admitido
pela ADR-023 e com a fronteira local certificada. Retornam quantidade e valores
legados como observações com semântica ainda não certificada. O nome importado
de RDB é rótulo da fonte, não ticker; KNCR11 em classe FII permanece código
reportado, sem vínculo público/temporal automaticamente confirmado. Custódia,
moeda nativa e apresentação permanecem nulas sem evidência. A rota legada
`/investments/asset/{ticker}` continua usada pelo frontend, mas mistura leituras
de posição e mercado e não é autoridade de 10.5-B. O frontend ainda precisa
consumir o novo contrato de identidade por ID.

O cliente Pierre local chama `get-installments` apenas com intervalo de datas.
Não há neste contrato evidência de identidade por compra, campos de conta nem
filtro por conta certificado para o agregado. A documentação pública oficial
localizável não comprovou essa semântica; nenhuma consulta autenticada foi
executada. O 403 da ADR-031 permanece. A menor evidência necessária é uma
especificação oficial ou resposta sanitizada, com identidade original de compra,
conta/cartão verificável contra o certificado, proveniência dos valores pagos e
projetados e cronograma. A autorização anterior de consultas Pierre para
cobertura mensal não se estende a esta consulta de parcelas.

O SQLite operacional lido diretamente segue em `9f3c7d21a6b4`, `quick_check`
`ok` e sem violações de chave estrangeira. O OpenAPI da instância local em 8080
respondeu, mas ainda não contém `portfolio-readiness` ou `owned-assets`; não
foi possível confirmar seu `DATABASE_URL`, e os serviços do outro agente não
foram reiniciados.

O navegador integrado em ambiente descartável passou também por filtros e
paginação de parcelas, prontidão patrimonial, detalhe legado por ticker,
alocação desejada (gravação sintética comprovada), Monitor e Income. A nova
identidade estável foi verificada por API na mesma sessão; sua ligação à página
individual fica para o frontend. Um Playwright passou; 49 testes Python
pertinentes passaram, sem consulta de fornecedor externo.

## 2026-12-10 — filtros de parcelas, migrations verificadas e navegador isolado

`/api/v1/pierre/installments/observed` aceita `q` literal sobre descrição
efetiva e `metadata_status` (`COMPLETE`, `INCOMPLETE`, `INCONSISTENT`).
`filtered_summary` conta metadados completos, ausência de BRL elegível e
cobertura sobre **todas** as linhas após filtros de data, conta, busca e estado,
antes da paginação; denominador zero produz percentual `null`. O catálogo
`/accounts` segue necessário para oferecer todas as contas elegíveis como
filtro. Compras agrupadas e obrigações futuras permanecem indisponíveis.

Leitura do SQLite operacional: revisão `9f3c7d21a6b4`, tabelas
`monitor_rules` e `desired_allocations` presentes, `quick_check=ok`, nenhuma
violação de chave estrangeira. O mock visual em `synthetic-api.mjs` responde
deliberadamente `PENDING_MIGRATION`; isso não descreve o banco real. O backend
que respondia em 8080 tinha rotas de Monitor e alocação, mas ainda não expunha
`portfolio-readiness`: processo desatualizado é provável. A linha de comando
do processo e seu `DATABASE_URL` não puderam ser verificados por acesso negado;
não foi reiniciado nem se afirmou qual banco ele usa.

`tests/e2e/run_financial_browser.mjs` executou Playwright headless contra
Next efetivo em cópia temporária sem `.env` e FastAPI efetivo com SQLite
descartável, migrations oficiais, titular/JWT/certificado sintéticos e portas
separadas. Um teste de navegador passou cobrindo login, detalhe de transação,
criação de categoria própria e leitura visual de orçamento, recorrências e
parcelas. A gravação do orçamento, prontidão, alocação, Monitor e Income foram
verificados por requisições HTTP sintéticas na mesma sessão de teste. A cópia
temporária de Next
usa webpack por incompatibilidade do Turbopack com o link de `node_modules`
fora da raiz. Artefatos ficam no diretório temporário; o segundo ensaio passou
e encerrou a cópia e os listeners de teste sem aviso de limpeza.

`IsolatedBriefingRuns` ensaia briefings determinísticos diários, semanais e
mensais com chave de período, idempotência, bloqueio de sobreposição, falha
minimizada e histórico apenas em memória. Não há scheduler, endpoint,
persistência, entrega externa ou ativação operacional.

## 2026-12-10 — leituras governadas e integração FastAPI sintética

`GET /api/v1/pierre/installments/observed` mantém uma linha por transação
observada e agora expõe nome da conta certificada e categoria efetiva com
proveniência. Em leitura, 204 transações locais tinham metadados de parcela, mas
nenhuma tinha identificador original de compra preservado. `bill_id` identifica
fatura, não compra. Agrupamento de compras e previsão de dívida continuam
indisponíveis; o agregado legado permanece 403 por ADR-031. A consulta Pierre
existente não oferece filtro contratual por conta, portanto sua abertura requer
evidência de escopo certificado ou decisão específica.

`GET /api/v1/investments/portfolio-readiness` expõe apenas inventário de
evidências por titular e motivos estruturados. Valor agregado observado e
contagem de posições com valor legado não certificam 10.5-B, composição nem
concentração. Nova exportação precisa comprovar data efetiva por posição,
instrumento, custódia, moeda de apresentação e nativa, universo da carteira e
reconciliação com Evolução no mesmo escopo/período. Income distingue eventos
realizados de futuros ainda não anunciados oficialmente; o comunicado CVM já
verificado foi estruturado somente em teste documental, sem registro operacional.

Para a próxima exportação, o titular deve gerar Ativos e Evolução da mesma
carteira e mesma data de corte, preservar os arquivos originais e informar no
upload o escopo efetivo e a data de referência somente se conhecidos. Ativos
precisa discriminar quantidade, `Total atual` observado, moeda de apresentação,
corretora/custódia e identidade por instrumento; a evidência complementar deve
esclarecer moeda nativa e significado econômico de `Total atual`. Evolução deve
identificar o patrimônio agregado e seu universo na mesma referência. Se a
plataforma não exportar esses metadados, uma declaração explícita do titular
pode preencher apenas o campo que ele conhece; não certifica automaticamente
completude, reconciliação ou valoração.

`tests/e2e/financial_control_fastapi.py` sobe FastAPI real sobre SQLite
descartável migrado até `9f3c7d21a6b4`, titular/JWT/certificado sintéticos,
sem `.env` privado e com bloqueio de conexões externas. O teste HTTP cobre login,
transações, orçamento, recorrências, parcelas observadas, 403 legado e prontidão
patrimonial. Nenhum runner ou arquivo frontend compartilhado foi alterado nesta
entrega. O schema real não foi migrado nem recebeu escrita.
Validação direcionada: 27 testes Python aprovados, incluindo a jornada HTTP
isolada; `git diff --check` passou. Leitura do banco real:
`9f3c7d21a6b4`, `quick_check=ok`, zero violações de chave estrangeira.

## 2026-12-09 — estabilização financeira e catálogo visual sintético

O endpoint de Evolução preserva `null` para retornos, benchmarks e agregados
sem cobertura; zero explícito continua zero. `useAlphaData` e `useGrowthData`
compartilham o adaptador de leitura e somente requisições simultâneas da mesma
sessão; a série dos gráficos preserva lacunas e percentuais acumulados
reportados pelo MyProfit, sem rebasing que invente retorno. Os cards e a tabela
distinguem ausência de zero. `/wealth/performance` deixou de derivar ganho não
realizado do patrimônio agregado menos compras/vendas; 10.5-B permanece
bloqueado. `usePositionsData`, sem consumidor após o redirecionamento já
pendente de `/wealth/positions`, foi removido.

O catálogo Playwright sintético usa o runner E2E existente, Inter local e
saída ignorada em `frontend/.visual-catalog/<UTC>/index.html`; não usa banco real
nem autenticação do proprietário. `.claude/launch.json` aponta opcionalmente
para o mesmo preview sintético. Schema real lido sem escrita:
`9f3c7d21a6b4`, `quick_check=ok`, zero violações de chave estrangeira;
preflight aprovado. Testes e quantidade final de capturas estão na entrega da
tarefa, sem promoção a homologação real.

## 2026-12-09 — início do refinamento direcionado

HEAD `c1b9f2b39694ea50b7c44331620fbe3622dfe6dd`; árvore versionada inicial
limpa. Schema real `9f3c7d21a6b4` e `quick_check=ok` em leitura. Preflight do
launcher passou com Python 3.14.0/SQLite 3.54.1; `pip check` não encontrou
dependências quebradas e `npm ls --depth=0` encontrou as dependências diretas.
O primeiro arranque do backend dentro do sandbox encerrou antes de abrir a porta,
enquanto o frontend abriu; fora do sandbox, o launcher aprovado iniciou ambos.
Após o smoke, os serviços de teste foram encerrados pelo próprio launcher.

OpenAPI confirmou rotas de transações, orçamento, recorrências, Watchlist,
Monitor, Income, Market, Central, qualidade, alocação desejada, Planning, FIRE
e operações. Chamadas anônimas a Monitor, Income, alocação desejada e inventário
de backups retornaram 401. Market, Explore, Monitor, Income, Central, Qualidade,
Settings e Alocação responderam 200 como páginas Next; isso não comprova
homologação autenticada nem disponibilidade dos fatos privados.

Correção pequena: `/wealth/positions` era uma rota legada que chamava
`GET /investments/positions`, inexistente no router montado, e somava KPIs MTM
no navegador. Agora redireciona para `/wealth/allocation`, superfície vigente
que já inclui a lista de posições e sinaliza indisponibilidade de valoração.
O smoke confirmou 307 para a rota nova. O hook `usePositionsData` ficou sem
consumidor, pendente de remoção pontual.

Pendências direcionadas observadas, sem alteração financeira nesta tarefa:
`/investments/evolution/summary` e `/history` substituem campos de retorno e
benchmark ausentes por zero; `useAlphaData` faz outra conversão para zero e a
página Evolução exibe Alpha/retorno como se presentes. A rota direta legada
`/wealth/performance` deriva ganho não realizado de patrimônio agregado menos
aportes, sem autoridade de posição certificada. `useAlphaData`, `useGrowthData`
e `usePerformanceData` repetem leituras e adaptações da evolução. A correção
prioritária é preservar null/ausência e proveniência da fonte ao longo da API,
DTO, gráfico e cards, sem promover desempenho de carteira 10.5-B.

Validação desta alteração: 19 testes Vitest direcionados (rota legada e
navegação), TypeScript, ESLint `src` sem erros/avisos, build Next de 47 rotas e
`git diff --check` passaram. O smoke anônimo viu 307 em `/wealth/positions`
para `/wealth/allocation`, 200 nas superfícies consultadas e 401 nas quatro APIs
protegidas. `npm ls` retornou sucesso com alguns pacotes nativos marcados
`extraneous`, sem dependência direta ausente. A suíte Vitest completa e testes
backend históricos não foram repetidos porque não houve mudança nesses caminhos.

## 2026-12-09 — Bloco E, protótipos isolados e baseline

HEAD observado `c412475f7b7dec987a4ed7df0300ee24820d13a1`; havia alterações
não commitadas do Bloco D, preservadas. O SQLite real foi consultado somente em
`mode=ro`: Alembic `9f3c7d21a6b4`, `integrity_check=ok` e zero achados em
`foreign_key_check`. Nenhuma migration ou operação financeira foi executada.

`portfolio_math_prototype.py` implementa exclusivamente fixtures sintéticas para
composição/Top N de universo explicitamente completo, retorno simples sem fluxos
externos comprovados, CAGR ACT/365, TWR com valorações em cada fronteira de fluxo,
XIRR ACT/365 com recusa conservadora de múltiplas raízes possíveis, volatilidade
amostral por período sem anualização, drawdown sobre índice comparável e diferença
contra benchmark de mesmas datas, moeda e base de retorno. Não há router, leitura
de carteira ou resultado operacional. `contribution_distribution_prototype.py`
reutiliza `ManualAllocationSimulator` para cenário declarado: alocação proporcional
a déficits elegíveis, maior resto para centavos, sem vendas, e aporte não alocável
explícito. A metodologia requer aprovação antes de qualquer ativação.

Uma tentativa documental delimitada consultou o [comunicado Petrobras de
10/11/2026 na CVM](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1587545&numSequencia=1112251&numVersao=1).
Ele comprova data-base B3 de 21/12/2026, ex-direitos em 22/12/2026, valor
anunciado de BRL 1,18732774 por ON/PN em duas parcelas inicialmente previstas
para 22/02 e 22/03/2027. A forma (dividendo/JCP) estava pendente no próprio
documento e os valores sujeitos a atualização Selic; não há evento realizado,
vínculo instrumental point-in-time nem receita da carteira certificada. A agenda
permanece documental, sem nova aquisição operacional ou scheduler.

Portabilidade financeira real ainda exige autorização explícita de escopo e
período, contrato de privacidade/consentimento, seleção de Read Models elegíveis,
isolamento de titular, destino seguro e validação de formato/retention. Backup
real exige política de armazenamento privado, ACL, manifesto/hash e ensaio de
restauração; restauração real exige procedimento separado com parada de escritores,
compatibilidade de schema e autorização operacional. Agendamento exige política de
frequência, quotas, idempotência, falhas, auditoria e autorização de ativação.
O serializador sintético e o inventário OPS existentes não constituem essas
operações. Portfolio 10.5-B, CAP e gates Health→Planning/FIRE, R4/R7 continuam
fechados nos seus escopos.

Validação consolidada: 37 testes backend afetados, 656 Vitest/62 arquivos,
TypeScript, ESLint de `src` com zero erros/avisos, build normal de 47 rotas,
Playwright sintético (1 teste) e `git diff --check` passaram. O Vitest exigiu
execução fora do sandbox por bloqueio de leitura do `vitest.config.ts` pelo
esbuild; a repetição aprovada passou integralmente. As portas locais 8080 e
3000 não estavam escutando na verificação final. Como o Bloco E acrescenta
somente funções sem API/rota e documentação, não houve reinício; nenhum smoke
autenticado ou aceite funcional do titular foi inferido dos testes.

## 2026-12-08 — Bloco D, fechamento funcional delimitado

HEAD inicial observado `c412475f7b7dec987a4ed7df0300ee24820d13a1`;
árvore inicial limpa, exceto `.pytest_tmp/` preexistente. O inventário OPS agora
distingue `PARTIAL` quando um backup reconhecido falha, `SCHEMA_UNAVAILABLE`,
falha de `quick_check` e hash calculado sem comparação com digest registrado.
Não houve backup, restauração ou exportação real. O contrato OpenAPI mantém
`GET /operations/backups` sob JWT e certificado de leitura.

O simulador transitório em `/wealth/allocation` recebe opcionalmente valores
hipotéticos por classe, deriva o total com Decimal e respeita classes declaradas
como indisponíveis para aporte. Mantém o modo de percentuais e exige distribuição
desejada de 100% e soma exata dos aportes informados. Nenhuma carteira real,
posição ou meta entra no cálculo. A Central ganhou filtro por fonte e descarta
briefing/consulta assíncrona obsoletos ao mudar competência, recorte, intenção
ou sessão. A serialização portátil V1 de alocação desejada e orçamento mensal
aceita somente linhas previamente autorizadas do mesmo titular e campos
explicitamente permitidos, preservando Decimal-string em JSON/CSV. Foi validada
apenas com fixtures sintéticas: não há endpoint de exportação financeira real.

Focus permanece `CONTRACT_READY / IMPLEMENTATION_DEFERRED` no registry R3.
O índice IPE da CVM ainda não prova valor, moeda e datas de distribuição; a
agenda mantém documentos para revisão sem certificar anúncio financeiro.
Rentabilidade, TWR, MWR/XIRR, benchmark e composição patrimonial real seguem
condicionados ao contrato de 10.5-B e às evidências de fluxos/posições. Não
houve migration, reimportação, scheduler, IA LIVE ou mudança de gate.

Validação deste recorte: 39 testes backend diretamente afetados, 656 Vitest em
62 arquivos, TypeScript, ESLint de `src` com zero erros/avisos, build Next de
47 rotas e Playwright sintético passaram. O launcher Windows passou no
preflight Python 3.14/SQLite 3.54.1 e foi reiniciado controladamente; OpenAPI
expõe `/operations/backups`, chamadas anônimas a essa rota e ao simulador
retornaram 401, e Settings retornou 200. A leitura SQLite `mode=ro` confirmou
schema real `9f3c7d21a6b4`, `integrity_check=ok` e zero achados FK. O primeiro
arranque dentro do sandbox falhou ao ler `.env`; o reinício aprovado fora dele
funcionou sem alterar nem mostrar segredos. Smoke anônimo e fixtures sintéticas
não constituem homologação autenticada pelo titular.


## 2026-12-08 — Bloco C, consolidação local em validação

HEAD inicial confirmado `e923600e2cb55ca740855f18f8a14f5f44abfbe1`;
árvore inicial limpa exceto `.pytest_tmp/`. A Central passou a compor metas,
fluxo Health e patrimônio agregado via `WealthHomeReadService`, sem abrir o gate
Health→Planning/FIRE ou certificar valoração por posição. Governança substituiu
as telas legadas de banco e reconciliação por diagnósticos somente leitura,
autenticados e limitados ao escopo certificado; nenhuma ação de VACUUM, ANALYZE
ou confirmação de vínculos permanece nessas telas. O banco expõe revisão,
`quick_check`, chaves estrangeiras, tamanho, WAL e contagem de runs do titular,
sem caminhos privados. Importações exibem estado e divergências documentadas;
correspondência Pierre–MyProfit continua sem metodologia contratada.

SEC-CORS restringe credenciais às origens locais 3000. SEC-SESSION descarta
401 de requisições pertencentes a tokens anteriores. SEC-BOOT impede criar um
novo admin com senha pública padrão, sem alterar a credencial do titular já
existente. Settings deixou de apresentar toggles de notificação sem efeito.
`scripts/start_dev.sh` agora usa loopback, preflight SQLite e a árvore real do
frontend; não foi ativado em outro ambiente. Settings implementa consulta manual
dos arquivos `before.db` sob o diretório OPS privado conhecido: tamanho, hash,
schema e quick_check sem divulgar caminhos. Esse inventário não valida
restauração nem executa backup. Exportação financeira, scheduler, Docker e
operações destrutivas continuam sem ativação. Leitura isolada confirmou schema
real `9f3c7d21a6b4`, `integrity_check=ok` e zero achados FK. O launcher foi
reiniciado antes da inclusão da rota `/operations/backups`; smoke anônimo
observou 200 nas páginas e 401 nas APIs então novas. O endpoint de backups
aguarda novo reinício controlado: a revisão automática de permissões atingiu
o limite antes dessa etapa e dos testes backend finais. Não houve migration
ou escrita financeira nesta implementação.

Validação observada: 88 testes backend direcionados passaram antes da última
rota de backups; depois, 4 testes sintéticos de backup/diagnóstico passaram.
A suíte Vitest completa passou com 656 testes em 62 arquivos antes do último
componente de Settings; esse componente passou no Playwright sintético
posterior. TypeScript, ESLint de `src` sem erros/avisos, build normal de 47
rotas, Playwright sintético e `git diff --check` passaram após a mudança.
A repetição final da suíte backend e do Vitest completo ficou pendente porque
a revisão automática de permissões atingiu seu limite de uso; não é falha
de teste nem aceite autenticado do titular.

## 2026-12-08 — Bloco B, incremento determinístico

HEAD inicial verificado `e6fdeba19bd565a94204dd2516f3709e0204bb41`;
working tree inicial continha somente `.pytest_tmp/` preexistente. Código novo:
simulação manual transitória em `/wealth/allocation` com Decimal e premissas
explícitas; Central em `/wealth-intelligence/insights` com fatos de fluxo
governado, orçamento, recorrências, Monitor, completude, Income e BCB, insights objetivos,
briefings sob demanda e consulta por intenção reconhecida sem LLM; diagnóstico
de sessão/certificado/schema/quick_check/provedores em Configurações. APIs
exigem autenticação e, para fatos privados, escopo financeiro certificado.
Monitor ganhou filtros e último resultado da avaliação desta sessão. Nenhuma
migration, reimportação, IA LIVE, scheduler ou escrita financeira foi feita.

O Bloco A possui registro patrimonial e alocação desejada já existentes; o
primeiro Read Model certificado de valoração MyProfit por posição e comparação
real atual/desejada seguem indisponíveis pelas evidências de 10.5-B. O
simulador é apenas cenário declarado e não promove hipótese a carteira real.
Briefings patrimonial e de metas exibem somente fatos efetivamente elegíveis;
o vazio informa indisponibilidade. Sem histórico persistido ou homologação
autenticada do titular neste incremento. `CLAUDE.md` referencia donos
documentais e limites para continuidade por outro agente.

Validação: 21 testes backend pertinentes, 655 Vitest em 61 arquivos,
TypeScript, ESLint de `src` sem erros/avisos, build Next de 47 rotas,
Playwright sintético e `git diff --check` passaram. Preflight Python/SQLite
aprovado; serviços locais reiniciados pelo launcher. Smoke anônimo 200 nas
superfícies novas e 401 nas APIs protegidas. Leitura isolada confirmou schema
real `9f3c7d21a6b4`, `integrity_check=ok`, zero achados de FK e certificado
de leitura reconhecido. Sem homologação autenticada do titular.

## 2026-12-07 — conflitos MyProfit governados, ensaio privado e agenda oficial

HEAD inicial verificado: `c21236af34aa1f2c173d42fc5008b33d09536797`;
schema real preservado em `9f3c7d21a6b4`. Sem migration ou confirmação do run
real. Proventos permite exclusão individual explícita de `PAYMENT_AMOUNT_DIFFERS`
com motivo, prévia revisada, digest e revisão; a confirmação refaz a análise
atomicamente e registra divergência auditável no run. `/governance/imports/review`
e `GET /governance/imports/{run_id}/divergences` exibem pendente ou excluído da
confirmação sem sugerir correção financeira. Casos estruturais/ambíguos ficam
bloqueados. O código usa somente o schema existente.

Ensaio em cópia SQLite consistente do banco real, com CSV SHA-256
`83f733026cfc35e2e7643529d1cb1f15251bbda29bbb4e0ae44ecedae6d57847`:
639 linhas, 0 novos, 377 vínculos diretos, 261 limitados e conflito AGG linha
11. Confirmação integral foi recusada. Exclusão sintética apenas na cópia
confirmou 638 linhas existentes, 0 inserções financeiras, 1 divergência
auditada; repetição foi idempotente. Fingerprints de `income_events`, ativos,
posições, snapshots e transações não mudaram. 646 eventos Income permaneceram.
Após esse ensaio, a medida de fonte ficou parcial: 629 realizados elegíveis,
12 futuros, 1 conflito excluído e 4 outros sem evidência monetária suficiente;
256 vínculos têm limitações auxiliares. Totais de exemplo na cópia, em BRL de
apresentação: DIVIDENDO 225,98, JCP 65,76, RENDIMENTO 4.792,41 e
REND_TRIBUTADO 1,54 no ano e últimos 12 meses; AMORTIZAÇÃO permanece em grupo
separado. Não são agregados reais ativados antes da decisão do titular.

Market agora oferece consulta manual à agenda documental oficial CVM em
`/wealth/market`, sobre o índice IPE já admitido. Os metadados atuais não
comprovam termos de distribuição; eventos anunciados elegíveis = 0, com
avisos para revisão. Sem scheduler, pagamento presumido ou associação de
instrumento. Portfolio 10.5-B segue aberto: as 30 posições recentes têm só
2 `current_value` legados; Ativos e Evolução não atestam data/escopo/custódia
conciliáveis para composição integral. Comparação atual/desejada permanece
indisponível. Testes e estado operacional finais são registrados na entrega.

Validação: 70 testes backend pertinentes aprovados, 653 Vitest em 61 arquivos,
TypeScript, ESLint de `src` sem erros/avisos, build normal de 46 páginas,
Playwright sintético e `git diff --check` aprovados. Preflight do launcher
aprovado; serviços reiniciados, smoke anônimo 200 em Market e revisão e 401
nas APIs novas sem sessão. Sem homologação autenticada pelo titular.

## 2026-12-07 — Proventos MyProfit multimoeda e conflito AGG

HEAD inicial verificado `7f7ae00a74de61ca79ee0f49ca40f911d1ea1d0e`; schema real
`9f3c7d21a6b4`. O run real pendente `08556034-4331-468c-aca7-6f678fae56b2`
guarda SHA-256 `83f733026cfc35e2e7643529d1cb1f15251bbda29bbb4e0ae44ecedae6d57847`.
O CSV correspondente contém 639 linhas de Proventos; a coluna `Recebido`
exibe `R$` em todas. Isso comprova a moeda de **apresentação** da medida,
sem comprovar a moeda efetiva do pagamento ou a moeda nativa do instrumento.
As declarações globais anteriores de data efetiva e moeda nativa permanecem
registradas para auditoria, mas não certificam os eventos individuais.

Na linha 11, AGG, dividendo com pagamento em 04/12/2026 e data COM em
30/11/2026, o registro anterior tem `0.89` e `1.91` por cota; o arquivo atual
tem `0.91` apresentado em BRL e `1.94` por cota. A diferença numérica de
`0.02` no recebido não tem causa cambial, correção da fonte ou moeda antiga
comprovada. Quantidade permanece `0.681`. O arquivo do hash anterior
`ae558e9d02348245f4befc3039310d04ebbeeae7e00b252020963d965e8b2821`
não foi localizado nos caminhos conhecidos; o staging antigo comprova os
valores anteriores, sem comparação binária dos dois originais.

O importador e a revisão distinguem moeda de apresentação, pagamento e
instrumento; a data de exportação não substitui a data de pagamento nem a
competência. Em cópia privada consistente do banco, o upload do CSV de hash
atual apresentou 0 novos, 377 evidências vinculáveis, 261 limitadas e um
conflito; a confirmação retornou 409 e os 646 eventos financeiros permaneceram
646. No banco real, o run continua pendente e não houve confirmação, remediação
ou migration. Income real segue com zero eventos monetariamente elegíveis e
634 eventos realizados excluídos por evidência insuficiente na data da
avaliação; a medida de apresentação permanece condicional ao vínculo aprovado.
Confirmação parcial não está autorizada. Portfolio 10.5-B não foi liberado.
Validação: 39 testes backend direcionados, 61 arquivos/652 testes Vitest,
TypeScript, ESLint de `src` sem erros ou avisos, build de 46 páginas,
Playwright sintético e `git diff --check` aprovados. O preflight do launcher
passou com Python 3.14.0/SQLite 3.54.1 e os serviços locais iniciaram sem
migration. Smoke anônimo: 200 nas telas de upload, revisão e Income; 401 nas
APIs protegidas de importação e Income. Isso não constitui homologação
autenticada do titular.

## 2026-12-05 — Alocação ativada e MyProfit V2 ensaiado

HEAD inicial `df2aa3e5c0b981c7ce4c51a143261ac73305a77e`. A revisão real
`9f3c7d21a6b4` foi aplicada exclusivamente pelo procedimento OPS, após
suspensão comprovada, backup SQLite consistente, restauração e ensaio. Backup
privado `AppData/Local/FinAnalytics/migration_backups/20261205T232827Z-91515981c7d7407e8eb12550559549ec/before.db`, SHA-256
`db722cbb7f3bb345c225a53fe6bf70ab10d36183195d1b1111da5085c2eabcc1`.
Integridade e chaves estrangeiras verificadas; as tabelas anteriores foram
comparadas logicamente. O cadastro explícito de alocação desejada está apto no
schema real; o agente não criou distribuição.

Em cópia consistente do banco já migrado, os três CSVs originais foram
processados por upload, prévia e confirmação. O resultado foi 0 novos registros
financeiros, 30 posições, 52 competências e 639 eventos preexistentes; três
runs novos documentaram 30, 52 e 639 vínculos de evidência, preservando os
`run_id` financeiros anteriores. Evolução teve 51 linhas com limitação de
precisão/ausência legada; Proventos teve 262 com precisão auxiliar legada.
O ensaio manteve 41 ativos, 523 snapshots de posição, 52 snapshots mensais e
646 eventos Income. A cópia produziu Income PARTIAL: 630 eventos realizados
elegíveis em BRL, quatro excluídos por moeda não comprovada e 12 futuros
excluídos dos realizados. O banco real ainda não tem esses novos runs com
hash; agregados monetários reais seguem indisponíveis até confirmação do
titular pela interface. Não houve reimportação real pelo agente.

Arquivos usados, por SHA-256: `Ativos.csv`
`86366dd7378dfa5733a0ebb44af1e3c868a0e130c06fbad90b6a7c68377f1d0`,
`Evolução.csv` `e89dafe5b15626b2199b1f5bff45085de68abbb9202778ac6228613050fdae4d`
e `Proventos.csv` `ae558e9d02348245f4befc3039310d04ebbeeae7e00b252020963d965e8b2821`.

O `Total atual` está presente no staging das 30 posições, mas data efetiva,
moeda nativa, custódia e escopo/reconciliação continuam insuficientes para
valoração certificada e comparação da alocação atual com a desejada. A análise
Explore distingue histórico contábil da entidade e vínculo instrumental
point-in-time. Gates CAP, Health→Planning/FIRE, Portfolio 10.5-B e IA mantidos.

Validação desta entrega: 52 testes backend pertinentes (20 MyProfit/alocação
e 32 candidatos de receita após completar a fixture de categorias), 61 arquivos/652 testes
Vitest, TypeScript, ESLint `src` sem erros/avisos, build normal de 46 páginas,
Playwright sintético e `git diff --check` aprovados. O launcher foi reiniciado
com preflight Python 3.14/SQLite 3.54.1. Após um cache de desenvolvimento
Next retornar 404 seletivo, desenvolvimento passou a usar `.next-dev-local`,
separado de build `.next` e E2E `.next-e2e`; o launcher foi reiniciado sem
override. O cache antigo `.next/dev` foi preservado como
`.next/dev-preserved-20261205` após conter um arquivo de tipos incompleto;
o build normal voltou a passar com 46 páginas. `/login`, `/wealth/allocation`,
`/governance/imports/review`, `/wealth/explore` e `/wealth/dividends`
responderam 200 em smoke anônimo, e a API de importações respondeu 401 sem JWT.
Isso não constitui homologação autenticada pelo titular.

## 2026-12-04 — MyProfit V2, Income registrado, FCA temporal e distribuição desejada

HEAD verificado no início: `b11545370d50a27f922bea56bfbacb5266c5ef81`.
As 15 alterações rastreadas da estabilização anterior já estavam na working
tree e foram preservadas. Schema real permanece `5a42c9d1e730`.

Para futuras importações MyProfit, o upload agora vincula SHA-256 dos bytes ao
run, retém valores monetários como texto Decimal, marcador de moeda da fonte,
corretora/custódia presentes e declarações separadas do titular. A nova medida
Income exige correspondência única da linha ao run com hash; os 646 eventos
atuais não ganham moeda histórica por presunção. Uma migration aditiva
`9f3c7d21a6b4` fornece distribuição desejada por titular e revisões; foi
ensaiada somente em SQLite sintético. A página Alocação indica pendência de
ativação enquanto o schema real não contiver a tabela, sem habilitar escrita.

Consultas oficiais FCA 2024/25 retornaram PETR3/PETR4 nas referências exatas
01/01/2024 e 01/01/2025 (SHA-256 dos ZIPs registrados em evidência da tarefa),
sem sustentar vínculo em 31/12 para DFP. Nenhuma migration, reimportação,
alteração financeira real ou commit foi executado nesta tarefa.

Validação final deste incremento: 53 testes backend dirigidos e 61 arquivos/652
testes Vitest aprovados; TypeScript, ESLint de `src` sem erros ou avisos, build
normal de 46 páginas e Playwright sintético aprovados; `git diff --check` sem
erros. Após a última alteração no backend, o launcher aprovado foi reiniciado
com preflight Python 3.14/SQLite 3.54.1. Market, Explore, Monitor, Income,
Alocação e importação responderam 200 em smoke anônimo; as APIs protegidas
testadas responderam 401 sem sessão. A disponibilidade autenticada pelo titular
não foi homologada nesta tarefa.

## 2026-12-04 — estabilização após sincronização e nova importação

O proprietário informou push manual de 137 commits. HEAD local verificado:
`b11545370d50a27f922bea56bfbacb5266c5ef81`; paridade remota foi
informada pelo proprietário, sem novo fetch/push nesta execução. A árvore
estava limpa, exceto `.pytest_tmp/` preexistente, antes desta correção.
Schema real permanece `5a42c9d1e730`; leitura SQLite retornou
`integrity_check=ok` e zero violações de FK. A suíte Vitest completa passou
com 60 arquivos e 649 testes após atualizar a expectativa da aba
`/wealth-intelligence/position` e seus testes de seleção exclusiva/sidebar.

Os três runs MyProfit de 04/12 foram `SUCCESS`: Ativos 30 linhas promovidas,
Evolução 52 competências e Proventos 639 linhas (8 inseridas, 631 atualizadas).
O staging dos três runs coincide na ordem e conteúdo parseado com os arquivos
originais conhecidos em `Pictures`; os runs não registram hash do arquivo.
O banco contém 30 posições no último run de Ativos, mas somente duas com
`current_value`; há 52 snapshots agregados e 646 eventos Income no total,
dos quais 639 vinculados ao último run. Não foram encontradas duplicatas
idênticas no staging nem duplicatas de chave nas posições/eventos do último
run. Em 04/12, 12 eventos Income têm pagamento futuro (nove no último run)
e não são realizados. `Corretora` está presente no CSV de Ativos, mas é
descartada no staging;
falta data efetiva da posição, moeda/custódia estáveis e conciliação por
escopo. `Recebido` do CSV Proventos usa marcador R$ nas 639 linhas, mas não
certifica natureza bruta/líquida. Income monetário e 10.5-B permanecem
indisponíveis; nenhuma reimportação ou remediação foi executada pelo agente.

O FCA público 2026 da CVM fornece vínculo documental exato CNPJ–PETR3/PETR4,
mercado B3, referência `2026-01-01`, versão e documento. O novo Read Model
IDT confirma apenas esse marco documental; não certifica estado atual nem
vigência em 2024–2025 para anexar automaticamente os DFP anuais. Explore
mostra a evidência na superfície existente. brapi Free, yfinance legado,
CVM e BCB/SGS são mantidos, sem fallback ou serviço pago.

O preflight do launcher aprovado passou em Python 3.14/SQLite 3.54.1; os
serviços foram iniciados nesta execução e o smoke anônimo das páginas Market,
Explore, Monitor e Income retornou 200, enquanto APIs protegidas retornaram
401. O certificado `read` foi reconhecido, com Health→Planning/FIRE fechado.
Após implementar o recorte FCA, a árvore do launcher anterior foi identificada
por porta, PID e linha de comando, encerrada e iniciada novamente com preflight
aprovado. OpenAPI expõe a nova rota, que retorna 401 sem sessão; as quatro
páginas responderam 200 em smoke anônimo. A consulta pública FCA foi validada
separadamente em leitura, mas não houve homologação autenticada do titular.
Validação final: 60 arquivos/650 testes Vitest, 31 testes backend dirigidos,
TypeScript, ESLint de `src` sem erros/avisos, build normal de 46 páginas e
Playwright com usuário/SQLite sintéticos. Não houve migration.

## Checkpoint anterior de 2026-12-04 — brapi autenticada, fundamentos anuais e IPE

**Estado de entrega:** o primeiro build deste incremento foi reiniciado
localmente e as novas rotas responderam; uma correção posterior separou
`Data_Entrega` da data de publicação no IPE. Essa correção passou por
12 testes backend, TypeScript e novo build de 46 páginas, mas ainda requer
reinício do backend/frontend para ficar operacional. A revisão automática de
permissões atingiu o limite de uso durante a leitura privada seguinte; o
proprietário optou por executar localmente o reinício final e os commits.
Working tree permanece com as alterações deste incremento e `.pytest_tmp/`
preexistente; nenhuma migration real foi executada.

O proprietário configurou `BRAPI_API_KEY` no `.env` privado. O backend a
carregou como `SecretStr`; `.env` está ignorado e não rastreado, e não existe
referência `NEXT_PUBLIC_BRAPI` no frontend. Probe autenticado PETR4 retornou
`VALID`. Uma consulta pública WEGE3 de cotação e outra de histórico foram
bem-sucedidas: identidade inalterada, BRL, 60 fechamentos ajustados diários em
três meses. Os cabeçalhos mostraram cota 1.000 e saldo 999/998 após as duas
consultas; isso é fotografia da conta, não contador persistente do aplicativo.
WEGE3 entra na allowlist delimitada de histórico ajustado para Radar/Explore;
sem token permanece indisponível. yfinance legado não foi alterado. Preço
nominal, volume, retenção durável, valuation e alertas de preço/RSI seguem
fora desta admissão. Três chamadas brapi foram feitas nesta execução.

`Pictures/Ativos.csv`, `Evolução.csv` e `Proventos.csv` foram lidos sem cópia,
reimportação ou exposição de posições. A pasta privada sugerida ainda não
existe. O parser encontra 30 posições válidas em 31 linhas, 52 competências
de Evolução e 639 linhas de Proventos. `Ativos` contém `Corretora`, `Preço
atual`, `Total atual` e `Câmbio compra`, hoje ignorados em parte pelo parser;
`Proventos` marca `Recebido` como `R$` nas 639 linhas, mas não informa bruto
ou líquido nem identifica a versão exata do arquivo que originou cada run
persistido. Por isso os eventos históricos continuam sem agregado monetário
certificado. Ativos segue sem data efetiva, moeda por posição, identidade de
custódia estável ou conciliação suficiente para 10.5-B.

O núcleo IDT resolve somente evidência documental exata com vigência; não há
arquivo B3 admissível disponível nesta entrega nem vínculo CVM–ticker
confirmado. DFP oficial 2024/2025 da mesma companhia alimenta crescimento,
ROE e ROA anuais em Decimal por entidade, com denominadores e bases validados;
quatro métricas estavam elegíveis na consulta pública delimitada. IPE 2026
retornou 122 metadados elegíveis da mesma entidade e até 50 por consulta na
nova seção Market, sem artigos nem ligação automática a ticker. CVM usa cache
de processo e licença ODbL atribuída. Nenhuma migration real foi aplicada;
schema esperado permanece `5a42c9d1e730`.

`@playwright/test` 1.65.2 e Chromium oficial foram instalados. O teste de
navegador usa backend HTTP e SQLite **sintéticos**, sem conta ou banco real;
isso não é homologação autenticada do proprietário nem prova da integração
com o backend de produção. A execução controlada terminou com código zero:
um cenário Playwright cobrindo login sintético e Monitor, Market, Explore,
Income, fundamentos e indisponibilidade. Os testes direcionados passaram:
34 backend e quatro Vitest; TypeScript, ESLint `src` sem erros/avisos,
build normal com 46 páginas e `git diff --check` passaram.

Backend e frontend foram reiniciados após o build. OpenAPI anunciou as duas
novas rotas; ambas recusaram acesso anônimo com 401. Market, Explore, Income
e Monitor responderam 200 em smoke anônimo de página, sem alegar homologação
autenticada. Leitura SQLite somente leitura confirmou schema
`5a42c9d1e730`, `integrity_check=ok`, zero violações de FK, 1.608 transações
e 646 eventos Income antes e depois do reinício. Essas contagens atuais
substituem o baseline numérico anterior; o agente não fez escrita financeira.
O certificado `read` foi reconhecido; o gate Health→Planning permanece falso.
CAP, 10.5-B e gates de IA continuam nos estados anteriores.

## 2026-12-03 — Monitor ativado; Income e CVM em recortes governados

`5a42c9d1e730` é o schema real. O procedimento OPS testou três tentativas de
reinício durante manutenção em instalação descartável e aplicou **somente** essa
revisão ao banco real: backup WAL consistente fora do repositório, SHA-256
`3489acf26bdd0c5c9f7b7205c5ac4206225999a245038f0fe90f9ab37ac1bc24`,
restauração, ensaio, comparação lógica, `integrity_check=ok`, zero violações de
FK. Backend reiniciado; `/api/v1/monitor/rules` recusou acesso anônimo (401).
Nenhuma regra ou ocorrência real foi criada pelo agente. Macro e orçamento
podem ser avaliados manualmente quando o fato for elegível. Preço e RSI seguem
bloqueados por freshness, cobertura e direitos de retenção da evidência.

`BRAPI_API_KEY` foi acrescentada à configuração backend; o adapter usa somente
`Authorization: Bearer` e mantém a allowlist demonstrativa. A verificação de
credencial é manual e retorna apenas estados, não o segredo. O teto local de
12 aquisições/dia e 100/30 dias por processo, mais até três probes/dia,
não representa saldo oficial e é reiniciado com o processo. Consulta de conta
gratuita e concorrência de fornecedor continuam sujeitas aos limites reais.
Nenhum token pessoal foi configurado nesta execução.

Income V1 reutiliza `income_events` sob o escopo MyProfit único de ADR-023 e
verifica todos os runs. Leitura real encontrou 632 eventos até a data corrente,
seis registros futuros excluídos e 49 competências com eventos; moeda,
semântica bruto/líquido, completude e identidade de mercado continuam não
comprovadas. A tela `/wealth/dividends` agora mostra histórico e contagem,
sem projeção ou totais monetários inseguros. Fatos CVM oficiais DFP 2025,
ITR 2026 e FII mensal 2026 foram normalizados em Decimal para uma companhia
e um FII públicos; Explore os apresenta como entidades separadas porque
CNPJ/código CVM/ISIN ainda não estão ligados com segurança ao ticker local.
Arquivos ZIP públicos ficaram em cache privado de investigação fora do repo;
o app usa cache de processo, sem nova migration.

Playwright não está em `frontend/package.json` nem como dependência direta do
lockfile; a referência encontrada é peer opcional do Next. Não houve instalação
ou alegação de E2E. CAP, Health→Planning/FIRE, Portfolio 10.5-B e gates de IA
permanecem nos estados anteriores. Aceite funcional do proprietário pendente.

## 2026-12-03 — brapi, Explore V1 e Monitor V1 em isolamento

O adapter brapi foi conectado ao `MarketDataService` sem trocar o yfinance
legado. Consultas públicas demonstrativas PETR4 confirmaram a moeda BRL da
cotação e 61 fechamentos ajustados diários no histórico de três meses. Radar
agora pode ler essa série para símbolos demonstrativos B3 presentes na
Watchlist; SMA/EMA/RSI usam o núcleo Decimal existente, com calendário de
negociação ainda não certificado e SMA 200 indisponível sem 200 observações.
Uma consulta pública final de VALE3, junto com PETR4, demonstrou 61 datas
comuns em três meses para Explore, ainda com cobertura parcial.
Outros ativos e campos não admitidos continuam indisponíveis. Nenhum dado de
mercado foi promovido a valoração patrimonial.

Explore V1 acrescenta `/wealth/explore` e comparação explícita de 2–5 ativos
do catálogo local, limitada na aquisição real aos símbolos demonstrativos
admitidos. Usa data-base comum e preços ajustados sobre sessões observadas;
não representa retorno total ou conversão cambial. Monitor V1 acrescenta
`/wealth/monitor`, núcleo de avaliação manual, regras/revisões/ocorrências
com auditoria e migration `5a42c9d1e730` validada em SQLite sintético pela
cadeia Alembic. **A migration não foi aplicada ao banco real**; formulário e
escritas mostram pendência de schema e não constituem funcionalidade
persistente ativa. Alertas macro e orçamento reutilizam as leituras R3 e
FIN-01/02; preço e RSI aguardam prova de freshness para ocorrência elegível.

Schema real confirmado por abertura SQLite somente leitura:
`21b6d8a0e4c9`, `integrity_check=ok`, `foreign_key_check=0`, seis contas e
1.607 transações. A diferença de dez frente ao baseline informado de 1.597
corresponde ao recibo `sync_logs` de 03/12/2026 às 03:43, com `inserted=10`,
anterior a esta execução; nenhum lançamento foi criado pelo agente. O
certificado local está presente e `resolve_scope(..., 'read')` o reconheceu
somente em leitura, sem imprimir identidades; o gate
`PLANNING_HEALTH_READ_ONLY_ENABLED` permanece falso. Nenhuma migration ou
escrita financeira real foi autorizada.
CAP continua indisponível por falta
de recibo Pierre de cobertura mensal e o gate Health→Planning/FIRE segue
fechado. Portfolio 10.5-B continua aguardando exportações MyProfit. A
homologação autenticada de Explore/Monitor é distinta dos testes sintéticos.

Validação direcionada desta entrega: 39 testes backend, dois testes Vitest de
interface, TypeScript, ESLint de `src` sem erros/avisos, build normal com 46
páginas e `git diff --check`. Playwright não está instalado neste checkout;
nenhuma dependência foi baixada. Após reinício pelo launcher oficial, as rotas
`/wealth/market`, `/wealth/explore` e `/wealth/monitor` responderam HTTP 200;
OpenAPI respondeu 200, e `/api/v1/market/catalog` e `/api/v1/monitor/rules`
retornaram 401 em smoke anônimo. Esse smoke não substitui homologação
autenticada do proprietário.

## 2026-12-03 — Ensaio OPS, evidências Pierre e Market Radar delimitado

`Invoke-GuardedMigration.ps1` concluiu um ciclo integral **somente em SQLite
sintético** preparado pelas migrations oficiais com a ponte legada já usada
pelos testes: suspensão do backend isolado, exclusão de escritor conhecido,
backup WAL privado, restauração, ensaio, revisão exata `21b6d8a0e4c9` na
cópia, integridade e comparação lógica, aplicação na origem descartável e
reinício com OpenAPI 200. O primeiro ciclo encontrou o filho Python da `.venv`
fora da pasta do runtime e o `conhost` do Windows; a identidade foi restringida
ao pai e à linha de comando correspondentes. O primeiro reinício gerou falso
negativo por janela de prontidão curta; após polling limitado, o segundo ciclo
terminou `VERIFIED`. Nenhuma migration ou dado financeiro real foi alterado.
Backups sintéticos ficam em `%LOCALAPPDATA%/FinAnalytics/migration_backups`;
hash SHA-256 do segundo backup: `b4854cae5316465566951e9a1ed4278833627502407bf832ea985623ab8969c1`.

Pierre: recibos locais ainda não atestam universo da fonte nem das seis contas.
Consultas somente leitura de **30/11** (zero linhas) e **06/11** (sete linhas)
usaram `get-transactions` com data inicial/final iguais; o envelope devolveu
`success`, `count`, `filters` e `data`, sem atestação de universo de contas,
intervalo efetivamente varrido ou cursor/paginação. Nenhum resultado foi
promovido ao ledger. Junho–agosto/2026 seguem `INDETERMINATE` por ausência de
recibo de mês inteiro; setembro–outubro seguem `INDETERMINATE` por falta de
atestado único de escopo; novembro segue `PARTIAL` por provisoriedade e falta
de recibo integral. O detalhamento minimizado está no dono dos dados. CAP real
continua indisponível e Health→Planning/FIRE fechado.

R3/BCB: quatro atualizações públicas delimitadas foram executadas pelo serviço
manual governado: SGS 11 (59 observações), 12 (58), 433 (22) e 1 (59). SGS 432
não foi consultada novamente. O leitor Market agora reutiliza a evidência de
freshness do leitor R3: 432 continua `UNKNOWN/PARTIAL` porque sua cobertura
termina em 02/12; as outras quatro retornam `CURRENT/AVAILABLE` **para o
estado de aquisição**, com data efetiva da última observação sempre distinta
da data de aquisição. O IPCA conhecido mais recente é outubro/2026; não é
apresentado como índice de dezembro.

R3-G foi retomada com revisão pontual dos consumidores legados. A integração
yfinance existente não fornece moeda nativa, base de ajuste, direitos e
proveniência suficientes para promover seus preços ao novo contexto governado;
o histórico legado usa `float` e a cotação é convertida a BRL. A admissão
operacional de campos de ativos permanece fechada, sem consultas novas ao
Yahoo nesta entrega. `/wealth/market` ganhou Radar selecionável da Watchlist:
identidade por mercado/código e indisponibilidade explícita dos preços. O
núcleo `TECHNICAL_DAILY.v1` calcula SMA 20/50/200, EMA 12/26 e RSI 14 com
Decimal, sem aquisição; testes sintéticos passaram. O Read Model factual é
reutilizável pelo Explore, mas não há indicador real publicado sobre fonte não
admitida. Nenhuma nova migration foi criada; schema real permanece
`21b6d8a0e4c9`.

## 2026-12-02 — OPS, completude, score e Market V1

O procedimento OPS reutilizável foi implementado em `scripts/Invoke-GuardedMigration.ps1`
e `guarded_migration_db.py`, com dry-run padrão, trava de arranque,
inventário de listener/PID/processo, backup SQLite WAL, restauração de ensaio,
cadeia Alembic direta, integridade e comparação lógica. Testes descartáveis
de backup, escritor concorrente e trava de startup passaram; dry-run foi
executado em SQLite descartável. **Nenhuma migration real foi aplicada.** O
desvio de suspensão da migration CAT abaixo continua histórico verdadeiro.
O procedimento não prova exclusão contínua de escritores externos que ignorem
a trava; presença de processo não identificável exige aborto operacional.

O Read Model `MONTHLY_COMPLETENESS.v1` avalia intervalo, contas, paginação,
escopo da fonte e lacunas GOV por competência. Importações Pierre existentes
não atestam completude da fonte e universo exato de contas, portanto não
promovem mês real a `COMPLETE`; CAP continua indisponível com o gate
Health→Planning/FIRE fechado. Referência CAP tipada/transitória foi validada
sinteticamente para seleção e descarte, sem uso operacional em Planning/FIRE.

O score `SCORE.EQUAL_RULE_MEAN.v1` está na resposta mensal de qualidade e em
`/governance/quality`, com média Decimal de regras avaliáveis, lacunas e
cobertura separadas; fixture 100/98/94/100/90/90 = 95,33%. No ledger
certificado de 2026-11, a leitura agregada do score retornou
`94,69%` entre nove regras avaliáveis (seis não aplicáveis), sobre 46
transações; esse resultado não certifica a competência como completa.

Market V1 tem `/wealth/market`, APIs autenticadas e Read Model R3 bitemporal, com cinco
séries admitidas e atualização manual governada. Foi executada **uma**
consulta pública BCB/SGS, Meta Selic 432, intervalo 2026-09-04 a 2026-12-02:
`SUCCESS`, 90 observações. A leitura retornou 90 observações, última data
efetiva 2026-12-02, `LAST_KNOWN`, freshness `UNKNOWN`, sem declarar valor
atual. Banco real segue em `21b6d8a0e4c9`, `quick_check=ok`, 1597 transações
e seis contas na conferência de leitura; a única escrita real foi no contexto
externo R3 autorizado. `foreign_key_check` não encontrou violações. Build Next
normal passou com 44 páginas; a regressão dirigida reuniu 198 testes backend,
três Vitest, TypeScript e ESLint de `src` sem erros/avisos. Serviços locais foram
reiniciados com o código final: OpenAPI 200, Market e Qualidade anônimos 401,
as páginas `/wealth/market`, `/governance/quality` e Health responderam 200;
Playwright verificou os gates anônimos de Market/Qualidade. Smoke autenticado
do proprietário e aceite funcional seguem pendentes.

## 2026-12-01 — ativação CAT e núcleo CAP

O banco real avançou exclusivamente de `7c8e2f19a4b6` para
`21b6d8a0e4c9`. **Desvio operacional:** o processo backend na porta 8080
permaneceu ativo durante a migration; a checagem inicial por linha de comando
não o identificou. As verificações antes/depois não detectaram alteração de
dados, mas não demonstram suspensão de escritas. O processo foi identificado
pela porta, interrompido e reiniciado com o código atual.
Backup SQLite com WAL foi criado fora do repositório em
`AppData/Local/FinAnalytics/private-backups/owned-categories-20261201`, com
ACL restrita ao proprietário, SYSTEM e Administradores. SHA-256 do backup:
`450913a95684efebf77ac8b41802ed80bdfc4b6610494fc272f465e38998c22b`.
Restauração e ensaio passaram; `integrity_check=ok`, `foreign_key_check` vazio,
33 tabelas anteriores preservaram contagens e fingerprints, e as tabelas CAT
ficaram vazias. Nenhuma categoria real foi criada pelo agente.

CAP-01–35 têm núcleo Decimal e leitura Health com JWT e certificado pessoal
`read`. A fixture sintética produziu média R$ 1.341,67, mediana R$ 1.450,00,
P25 R$ 900,00, capacidade R$ 720,00 e residual R$ 420,00. No banco real,
completude mensal não é certificada pela autoridade atual; a API retorna
indisponibilidade explícita, sem valor de capacidade. O leitor Health por
Planning/FIRE permanece fechado. Não houve alteração de meta, cenário,
orçamento ou registro financeiro real. Homologação funcional pendente.
OpenAPI local expõe as rotas CAT/CAP, a página Health respondeu 200 e CAP
recusou acesso anônimo com 401. O certificado pessoal `read` continuou
reconhecido após a migration. Testes direcionados CAP/Health: 23 aprovados;
CAT com vínculo sintético sobre Alembic oficial: 1 aprovado; Vitest Health:
8 aprovados; TypeScript, ESLint `src` sem avisos e build Next normal (43 páginas)
aprovados. O smoke autenticado real e a escrita CAT real continuam reservados
ao proprietário.
Playwright headless confirmou redirecionamento anônimo de `/categories` e
`/wealth-intelligence/health` ao login e `401` anônimo na API CAP. Não houve
teste autenticado em navegador contra dados reais.

## Checkpoint anterior de 2026-12-01 — categorias em isolamento, estimativas e build offline

O proprietário aprovou CAT-01–16 e EST-01–12. A chave própria
`finanalytics/own_<uuid>` preserva vínculos FIN-02; tabela do titular guarda
nome, normalização, arquivo, revisão e eventos append-only. A migration
`21b6d8a0e4c9` percorreu a cadeia Alembic em SQLite descartável com
`integrity_check=ok` e `foreign_key_check` vazio; **não foi aplicada ao banco
real**, que permanece em `7c8e2f19a4b6`. Cadastro, renomeação, arquivamento,
reativação e histórico respondem `503` até autorização/ativação da revisão.
Transações, categorias, Dashboard, orçamento, recorrências, Health e qualidade
receberam leitura da identidade/etiqueta própria; nenhuma categoria real foi
criada pelo agente.

As estimativas mensal/anual por recorrência confirmada usam a última cobrança
BRL elegível, fatores EST e Decimal, com referência e cobertura. Elas não
alteram ledger, orçamento ou metas e são compatíveis com o schema real. A
Inter 4.1 oficial e licença foram incorporadas localmente (hashes em
`frontend/src/fonts/SOURCE.md`). `next/font/local` substitui a requisição a
Google Fonts; o build normal, sem mock de fonte, passou e gerou 43 páginas.
10.3.7-A permanece sem fórmula aprovada; 10.5-B e gates de IA inalterados.

Validação dirigida: 23 testes backend passaram sobre fixtures e cadeia
Alembic oficial; TypeScript e ESLint de `src` passaram sem erros/avisos;
build Next normal passou com 43 páginas. Serviços locais reiniciados em
127.0.0.1:8080/3000. OpenAPI contém `/categories/own` e
`/recurring-expenses`; ambas respondem 401 sem JWT. No navegador, o acesso
anônimo a `/categories` redireciona ao login e `/recurring-expenses` oferece
entrada para consultar; não houve homologação autenticada com dados reais.
Leitura do banco real confirmou `7c8e2f19a4b6`, `quick_check=ok` e zero
violações de FK. O certificado local `read` foi reconhecido com expiração
25/12/2026 00:15 UTC. Nenhuma migration real ou escrita financeira foi feita.


## 2026-12-01 — recorrências ativas e qualidade governada

O proprietário autorizou exclusivamente a revisão real `7c8e2f19a4b6`.
Sem serviços escutando nas portas locais, foi criado backup SQLite consistente
com WAL em `AppData/Local/FinAnalytics/private-backups/before-recurring-20261201.db`
(fora da árvore Git), SHA-256
`1fbe29d25160f43c6d4926d84d3d71033a6d6362e2a0b6248e4cfd6e22cc71b6`.
Restauração e ensaio em cópia privada passaram; a cadeia Alembic entre
`63e2a147bf90` e o alvo continha somente a revisão autorizada. Schema real
final `7c8e2f19a4b6`, `integrity_check=ok`, `foreign_key_check` vazio; as 31
tabelas anteriores conservaram contagens e fingerprints de linhas, e as duas
novas tabelas de decisões de recorrência estavam vazias. Nenhuma decisão real
de recorrência ou lançamento financeiro foi criada pelo agente.

O backup anterior `before.db` conservou SHA-256
`261cf83afeb313aeae1b823de5440d08f8afae8c844cd9a8849c36fb8b17bf7e`.
Uma cópia privada com hash idêntico foi criada; o original foi preservado.
O diretório de backup anterior e seus arquivos, bem como o novo diretório
privado, agora concedem acesso somente ao proprietário, SYSTEM e
Administradores. `_temp/` permanece ignorado pelo Git e não integra o build
Next, cujo contexto é `frontend/`. Nenhum backup foi apagado.

GOV-01–16 foram aceitas. O motor `GOV.*.v1` e `/governance/quality` leem
transações certificadas por competência e origem, com evidência por regra,
denominadores e cobertura. A consulta de competências anteriores é recomputação
da governança atual. Não há score global, IA, dataset de treinamento, gravação
de correção, tabela nova nem migration adicional. A fonte Inter legítima não
foi encontrada nas instalações verificadas; o build normal continua bloqueado
pela requisição a Google Fonts, sem download externo autorizado.

O certificado local `read` foi reconhecido em 01/12/2026, com vencimento
registrado em 25/12/2026 00:15 UTC. R4-F, C2, R7, FIN-03/04 e 10.5-B
permanecem em seus estados anteriores. Os registros de 27/11 abaixo são
checkpoint histórico e não substituem este estado.

Regressão dirigida: 42 testes aprovados sobre fixtures sintéticas e migrations
oficiais. TypeScript e ESLint de `src` passaram com zero erros/avisos. O build
normal falhou exclusivamente na requisição externa de Inter; com resposta
local simulada apenas para essa fonte, Next compilou 43 páginas. Esse mock
não é solução de produção. No navegador, `/governance/quality` e
`/recurring-expenses` renderizaram e exigiram login; OpenAPI confirmou as
rotas, e uma requisição anônima de qualidade recebeu 401. Não houve smoke
autenticado com a conta real nem decisão real de recorrência. A comparação
final somente leitura, após reiniciar os serviços, repetiu integridade e
preservação das 31 tabelas anteriores; decisões reais permanecem zero.

## 2026-11-27 — ativações de segurança/orçamento e recorrências

O proprietário aceitou tecnicamente a Watchlist e autorizou exclusivamente
as revisões reais `29ba531c8e74` e `63e2a147bf90`. Os serviços locais foram
suspensos. Um backup SQLite consistente com WAL foi criado em
`_temp/security-budget-activation-20261127/before.db` com SHA-256
`261cf83afeb313aeae1b823de5440d08f8afae8c844cd9a8849c36fb8b17bf7e`.
A restauração e o ensaio conjunto passaram. A cadeia oficial continha
somente essas duas revisões entre `4da15f80c7e2` e o alvo autorizado.
As migrations reais foram aplicadas nessa ordem: schema final
`63e2a147bf90`, `integrity_check=ok`, `foreign_key_check` vazio. As 26
tabelas anteriores, inclusive `users`, dados financeiros e Watchlist,
mantiveram contagens e hashes lógicos. As cinco tabelas novas estavam
vazias após a ativação. O certificado pessoal `read` e `governance.write`
continua reconhecido; gates Health e Gemini Lab permanecem falsos.

O versionamento de JWT está ativo. Tokens anteriores sem `sv` exigem novo
login, conforme SEC-P01–P10. A senha real do proprietário não foi alterada.
Configurações dispõe do formulário condicionado ao backend. `/budget` usa
as tabelas ativas, mas nenhum limite real foi criado pelo agente. API e UI
locais responderam HTTP 200; uma sessão autenticada do proprietário não
foi usada pelo agente para homologar escrita real.

REC-01–REC-14 foram aceitas. `/recurring-expenses` tem detector
determinístico, lista de candidatos e histórico de ocorrências, decisão
humana confirmada/rejeitada/em revisão, fingerprint da evidência, revisões
auditáveis e estados `REVIEW_REQUIRED`/`STALE`. A migration aditiva
`7c8e2f19a4b6` foi ensaiada **somente em SQLite isolado**; a nova superfície
permanece pendente de ativação real. O caso legado `get_subscriptions.py`
não foi remontado por incompatibilidade com a fonte Pierre governada.
Estimativas futuras aguardam método financeiro; 10.5-B permanece sob a
lacuna MyProfit já delimitada. FIN-03/04 aguardam aceite funcional e R4-F,
C2, R7 e IA LIVE mantêm seus gates.

Validação direcionada: 49 testes de regressão aprovados sobre fixtures
sintéticas e migrations oficiais; 14 testes afetados repetidos após o ajuste
final da integridade referencial. TypeScript e ESLint de `src` passaram sem
erros/avisos. O build Next gerou 42 páginas com uma resposta local simulada
apenas para a fonte Inter, pois o build normal tentou acessar Google Fonts e
essa chamada externa não foi autorizada. Playwright sintético verificou lista,
filtros e decisão sem chamadas à API real. Após reinício, OpenAPI contém senha,
orçamento e recorrências, as três páginas responderam HTTP 200 e a API de
recorrências recusou consulta anônima com 401. Conferência final de leitura
confirmou schema real `63e2a147bf90`, 26 tabelas prévias logicamente iguais
ao backup, integridade/FKs válidas e ausência da migration de recorrências.

O registro abaixo descreve o checkpoint anterior a estas ativações.

## 2026-11-27 — Bloco 01 autorizado e orçamento mensal

O proprietário aceitou a emenda de sequenciamento e SEC-P01–P10. A revisão
real `4da15f80c7e2` da Watchlist foi aplicada isoladamente após suspensão das
escritas, backup SQLite consistente com WAL, restauração testada, ensaio da
migration em cópia, comparação lógica das 25 tabelas anteriores e checks de
integridade e FKs. A lista real permanece vazia até cadastro pelo proprietário.
As revisões `29ba531c8e74` (sessões) e `63e2a147bf90` (orçamento) foram
criadas para validação isolada; **não estão autorizadas no banco real**.

Troca de senha: bcrypt e versionamento JWT por titular implementados. A API
recusa tokens legados sem versão após a migration e invalida access/refresh
anteriores atomicamente com a troca. Configurações só habilita o formulário
quando o schema de segurança está presente. Nenhuma senha real foi alterada.

Orçamento mensal: limite por titular/competência/categoria, revisão auditável,
leitura de despesas governadas pelo Read Model Pierre e valores Decimal. A
interface `/budget` e API foram implementadas e ensaiadas em schema isolado;
no schema real, a ativação aguarda autorização da migration de orçamento e da
revisão de segurança que a antecede.

MyProfit: `Ativos.csv`, `Evolução.csv` e `Proventos.csv` originais foram
inspecionados em leitura. `Total atual` tem evidência de valor total de posição
em algumas classes, mas não há data ou moeda explícita por posição e há
divergências de `Qtd × Preço atual` em outras. O parser agora conserva
`total_atual` como texto Decimal exato no staging futuro, incluindo zero.
Não houve reimportação nem promoção para novas classes. O Read Model
certificado de 10.5-B permanece bloqueado pela evidência delimitada no
[contrato](PORTFOLIO_POSITION_VALUATION_CONTRACT.md).

FIN-03/04 seguem aguardando aceite funcional; os outros dez FINs estão
encerrados. R4-F, C2, R7 e IA LIVE permanecem em seus gates.

**Validação e ativação.** 44 testes direcionados passaram, incluindo cadeia
Alembic, JWTs, concorrência, rollback, limite de tentativas, orçamento,
categorias efetivas e MyProfit. TypeScript, ESLint de `src` sem erros/avisos,
build Next de 41 páginas e `git diff --check` passaram. Playwright com API
inteiramente sintética validou salvar limite e redirecionar ao login após
troca de senha; a Watchlist tivera cobertura sintética no Bloco 01. Serviços
locais em 127.0.0.1:8080 e :3000 responderam; OpenAPI inclui Watchlist e
orçamento, rota Watchlist sem JWT respondeu 401. Banco real está em
`4da15f80c7e2`, `integrity_check=ok`, FKs sem erro e lista vazia.
Certificado de leitura reconhecido; gates Health e Gemini Lab continuam
falsos. Nenhuma senha ou transação real foi modificada.

O registro de 26–27/11 abaixo documenta o estado anterior a esta execução.

## 2026-11-26–27 — retomada funcional, Bloco 01

O proprietário aceitou a matriz de 103 itens e o inventário de 39 entradas do
baseline `e5e6d129786d303636b1503501b5c8cd04af5454`. A [emenda ADR-026/027](DECISION_LOG.md#emenda-adr-026027--desenvolvimento-determinístico--26112026)
permite recortes determinísticos independentes. R7 segue aberto e bloqueado.
R4-F, C2 e gates operacionais e financeiros conservam seus escopos.

- Configurações exibe a troca de senha como indisponível. A definição do
  destino dos JWTs existentes é o bloqueio da gravação real.
  [SEC-SESSION](SECURITY_AND_GOVERNANCE.md#sec-session--alteração-de-senha)
- A Watchlist mínima adiciona `/wealth/watchlist` e o recurso autenticado
  `/api/v1/watchlist`. Busca e filtro funcionam sobre a lista do titular.
  A revisão aditiva `4da15f80c7e2` aguarda ativação no banco real.
  [Inventário](UI_SCREEN_INVENTORY.md#wealthwatchlist--lista-de-acompanhamento)
- 10.5-B retomada. O valor de staging de `total_atual` e a promoção legada
  restrita a RDB continuam vigentes. A primeira promoção certificada e o
  read model aguardam evidência de origem e aprovação financeira.
  [Contrato 10.5-B](PORTFOLIO_POSITION_VALUATION_CONTRACT.md)
- FIN-03 e FIN-04 seguem ativos, aguardando aceite funcional. Os demais dez
  FINs seguem encerrados. A próxima entrega a contratar é orçamento mensal
  determinístico. [Roadmap](IMPLEMENTATION_ROADMAP.md#emenda-de-sequenciamento--26112026)

**Validação de 27/11.** A revisão aditiva passou na cadeia Alembic em SQLite
sintético, com caminho até `8f6fa1b2c49e`, upgrade, downgrade vazio e novo
upgrade. A API foi testada com JWT de dois usuários, requisições concorrentes,
duplicata, exclusão, reinício e schema antigo. Seleção de regressões teve
`168 passed, 2 failed`. As duas falhas foram reproduzidas contra o backend
do HEAD anterior. Uma é o mock sem `months` em Investments Evolution. A outra
depende de CSV real ausente no ambiente. TypeScript, ESLint de `src` com zero
avisos e build Next de 40 páginas passaram. Playwright sintético validou
Configurações, Watchlist, schema anterior, dois titulares, reinício,
filtro, busca, desktop e mobile.

Os serviços locais foram iniciados em `127.0.0.1:8080` e `:3000` com o runtime
SQLite 3.54.1. OpenAPI registra a Watchlist, a consulta sem JWT responde 401 e
as duas páginas respondem 200. O banco real permanece em `8f6fa1b2c49e`,
sem tabela Watchlist, com `quick_check=ok` e certificado de leitura reconhecido.
Gates Health de leitura e AI Lab permanecem falsos. A Watchlist mostra
`WATCHLIST_SCHEMA_PENDING` após login até uma migration real autorizada.
Nenhuma senha real, posição, importação ou migration real foi alterada.

## 2026-11-23 — abertura da estabilização funcional

**FUNCTIONAL STABILIZATION AUTHORIZED BY OWNER — 2026-11-23**

O proprietário priorizou FIN-01 a FIN-12 antes da revisão completa de UX/UI
e da expansão funcional. A autorização abrange triagem, diagnóstico
direcionado e preparação de correções, com aprovação separada por
incremento. A revisão geral de UX segue adiada e a homologação integrada
permanece pendente.

**FIN-01** foi selecionado e reproduzido com Pierre simulado, JWT sintético e
SQLite 3.54.1 descartável. A importação e a leitura por transação preservaram
moeda e valor. Os resumos legados agregaram USD e BRL sem câmbio, e a
formatação da interface exibiu o total em reais.
[Triagem e evidência](DEFERRED_ISSUES_AND_UX_REVIEW.md#triagem-da-estabilização).

**FIN-01 — IMPLEMENTED / VALIDATED / REAL ACTIVATION COMPLETED / ACCEPTED BY OWNER / CLOSED**

**Aceite funcional:** 24/11/2026. **Encerramento definitivo:** 24/11/2026,
após a primeira renovação assistida e a validação da continuidade operacional.

Em 24/11/2026, o proprietário aprovou D1–D10 após conferir o principal de
duas operações em fatura. A resolução centralizada usa primeiro o valor
nativo em BRL e, em conta BRL certificada, o principal informado pelo
Pierre, preservando RAW, IOF independente e provisoriedade. O Health
preserva indicadores independentes, distingue lacunas de zeros e bloqueia
derivados que dependem de contribuições indisponíveis.
[Autoridade monetária e procedimento](DATA_AND_SOURCE_OF_TRUTH.md#fin-01--normalização-monetária-do-ledger-pierre).

Em 24/11/2026, a declaração monetária foi ativada por certificado privado
para uma única conta revisada, no mesmo vínculo de titularidade, instalação
e banco. As capacidades preexistentes e o certificado anterior foram
preservados. A reversão consiste em parar a aplicação, restaurar o
apontamento anterior da configuração local, verificar a vigência do
certificado anterior e iniciar a aplicação.

As seis compras internacionais existentes foram normalizadas na leitura.
Os dois principais conferidos em fatura corresponderam, a operação pendente
permaneceu provisória e os seis lançamentos independentes de IOF mantiveram
suas classificações. Os pagamentos de fatura identificados no intervalo
permaneceram excluídos das despesas. A comparação de cinco competências
confirmou os mesmos totais para os recortes equivalentes de Dashboard,
Governança e Health. A sessão autenticada confirmou Dashboard, Transações
com origem e moeda original, Categorias, Governança e Health. Capturas
reais ficaram fora do Git. Os avisos de hidratação do menu de usuário e
de carregamento da fonte local no modo de desenvolvimento não impediram
a homologação.

A inspeção usou SQLite 3.54.1 em `mode=ro` e `query_only=ON`. Os arquivos
financeiros comparados conservaram os mesmos hashes antes e após a
homologação. Em 24/11/2026, o proprietário aprovou o recorte funcional
homologado, incluindo D1–D10, ativação real, consumidores e preservação de
valores originais e IOF independente.

**Verificação anterior à renovação, em 24/11/2026 · situação B.** O certificado
monetário anterior vencia em **30/11/2026 às 19h45 (America/Bahia)**. O prazo
de seis dias preservou o limite de vigência do certificado anterior.
A [ADR-031](DECISION_LOG.md#adr-031-certified-personal-local-pierre-ledger-scope)
e o [contrato de certificação](SECURITY_AND_GOVERNANCE.md#certification-contract-and-trust-boundary)
definem autorização revogável de 1 a 30 dias. A declaração monetária integra
o certificado e não tem prazo próprio. No vencimento, as rotas protegidas
de Dashboard, Transações e Governança recusam acesso, assim como importação
e histórico certificados. No Health, contribuições que dependem da moeda
da conta tornam indisponíveis os resultados dependentes. Leituras BRL
nativas e indicadores independentes válidos permanecem elegíveis.
Os registros financeiros observados permanecem preservados.

A renovação exige intervenção do operador antes de cada vencimento. Com a
aplicação parada e autorização específica, usar `scripts.certify_local_ledger`
com `prepare`, `verify-review` e `certify`. A revisão é nova. As declarações
já aprovadas podem ser reaproveitadas após cotejo privado da identidade da
conta, do proprietário, da instalação, do banco, da conexão e dos escopos.
Isso dispensa repetir a prova das mesmas compras quando a evidência continua
aplicável. Validar o novo certificado em destino privado, manter as capacidades
aprovadas, preservar o anterior para reversão enquanto vigente, trocar o
apontamento e reiniciar. O fluxo atual exige revisão manual e carece de aviso
antecipado identificado. O proprietário ou operador local acompanha o prazo
e cada renovação exige autorização conforme a ADR-031.

A ACL atual do `.env` é adequada ao ambiente pessoal-local. O arquivo
pertence ao operador local e as permissões herdadas de controle total
abrangem apenas o proprietário e `LocalSystem`. A verificação nativa dos
tokens confirmou leitura pelos processos backend e frontend, ambos sob
a identidade do proprietário. A equivalência histórica permanece
indeterminada. Nesta verificação, a ACL e o certificado permaneceram intactos.

**Primeira renovação assistida.** A emissão ocorreu em **24/11/2026 às
21h15min06s** e o vencimento é **24/12/2026 às 21h15min06s**, em America/Bahia.
O procedimento oficial emitiu o novo certificado por 30 dias e preservou
os vínculos, a evidência monetária da conta e as capacidades `read`, `import`,
`governance.write` e `history`. A troca do apontamento no mesmo arquivo
preservou a ACL do `.env`. O certificado anterior e o apontamento de reversão
foram guardados em área privada.

Após o reinício local, a verificação em leitura confirmou o guard real e
os resultados de Dashboard, Transações, Governança e Health, com proveniência
monetária, distinção do valor provisório, IOF independente e proteção contra
valores incompatíveis. A sessão do navegador havia expirado. A validação
das rotas foi feita diretamente no guard e nos handlers, sem novo login.
O banco e o WAL mantiveram seus hashes desde imediatamente antes da renovação.

Recomenda-se iniciar o próximo ciclo em **17/12/2026 às 21h15 (America/Bahia)**,
sete dias antes do vencimento. As renovações continuam manuais. A gestão
do ciclo de vida foi registrada no backlog como melhoria futura.

**FIN-02 — RECORTE A IMPLEMENTED / VALIDATED / ACCEPTED BY OWNER**.
O aceite formal vincula a implementação `029b5023786be376eef7a4a3cddbf9ffc52180df`
e a evidência dos 97 testes direcionados.
Os dois endpoints Pierre preservam metadados de conta omitidos e aplicam
atualizações da conta mesmo quando a transação recebe `SKIP`. O sincronismo
preserva identidade, titularidade, governança e auditoria. O proprietário
esclareceu que as edições diretas no banco se limitaram à conversão já
resolvida no FIN-01. Os atributos RAW continuam sob autoridade do Pierre.

**FIN-02 — CLOSED / ACCEPTED BY OWNER**.
D1–D12 aprovadas em 25/11/2026. Descrição e categoria persistem no ledger
Pierre com revisão, auditoria e resolução efetiva compartilhada. Transações
usa o modal governado em substituição à chamada legada que retornava HTTP 404.
Validação isolada: 315 testes backend em SQLite 3.54.1, 621 frontend, TypeScript,
ESLint direcionado sem erros, build Webpack e Playwright desktop/mobile.
Após o ensaio isolado, o proprietário autorizou a sequência real. Em
25/11/2026, as quatro revisões foram aplicadas de `2d6b4f8a9c1e` a
`19ae237d6c44` sob acesso exclusivo, com backup privado novo e restauração
verificada. Cada etapa teve `integrity_check=ok`, zero violações de FK e
preservação lógica das 18 tabelas preexistentes.
Backend e frontend responderam após a inicialização local. O certificado
vigente e suas quatro capacidades foram confirmados pelo guard. A homologação
real ocorreu em leitura nos handlers. O primeiro teste do proprietário
retornou HTTP 500. A leitura confirmou revisão `0`, sem personalização nem
novo evento. A revisão corretiva `a8c42e0f135d` passou a admitir
`UPDATE_CUSTOMIZATION` no CHECK da auditoria. Ela foi aplicada após backup
restaurado e ensaio privado, com hashes lógicos iguais nas 22 tabelas. O
modal foi padronizado nos dois temas e o fluxo completo passou em navegador
no ambiente isolado. Após reiniciar, o guard reconheceu o certificado
vigente e as duas telas responderam em loopback. O proprietário homologou
o salvamento real e confirmou “Funcionou, aprovado”, com referência ao
commit `f998f4451985871da5592d7f65aa610c3ece4c91` e ao schema `a8c42e0f135d`.
[Correção, evidências e recuperação](DEFERRED_ISSUES_AND_UX_REVIEW.md#correção-do-http-500--2026-11-25).

**FIN-06 e FIN-08 — CLOSED / ACCEPTED BY OWNER — 2026-11-26.** O aceite
preserva a semântica de posição observada, a identidade composta e os
limites de reconstrução registrados no baseline `1a5515dfa4089c7153809eeeb9280c6cc7645967`.

**FIN-03 e FIN-04.** Com D1–D12 aprovadas, o Dashboard exibe a carteira
MyProfit observada em BRL, com competência e fonte, e mantém o resultado
financeiro do período independente. Disponibilidades conciliadas, obrigações,
patrimônio bruto e líquido permanecem indisponíveis por falta de cobertura
governada e conciliação entre contas e custódias. O histórico usa as 51
competências observadas e mantém lacunas explícitas, sem reconstrução.

**FIN-09, FIN-11 e FIN-12 — CLOSED / ACCEPTED BY OWNER — 2026-11-26.**
O Planning preserva o cancelamento e descarta
respostas obsoletas na leitura de metas. Contas usa a identidade composta do
DTO. Gráficos responsivos aguardam dimensões positivas, sem suprimir o console.
[Evidências e limites](DEFERRED_ISSUES_AND_UX_REVIEW.md#conclusão-patrimonial-e-estabilidade-do-frontend--2026-11-26).

O proprietário aceitou as entregas parciais de **FIN-03 e FIN-04** no baseline
`cf607a33c231e689950fdb1c0c52225482689357`. A consolidação ainda exige saldos,
obrigações em aberto e reconciliação com a cobertura MyProfit.

**FIN-05, FIN-07 e FIN-10.** A leitura inicial de investimentos usa a base
local. A consulta de mercado é solicitada separadamente na interface,
com cache compartilhado, concorrência limitada e observações datadas. O
403 de parcelamentos permanece protegido e explicado na tela. O Planning
consulta os gates antes de montar as operações de laboratório.
[Correções e pendência patrimonial](DEFERRED_ISSUES_AND_UX_REVIEW.md#mercado-integrações-e-disponibilidade--2026-11-26).

Em 10/12/2026, `GET /api/v1/pierre/installments/observed` foi implementado
para transações locais certificadas com metadados de parcelas, sem acessar o
agregado remoto ou projetar dívida. Leitura SQLite do schema
`9f3c7d21a6b4` encontrou 204 transações com par completo, em uma conta;
isso não comprova identidade da compra ou cronograma futuro. A página
`/installments` ainda consulta o agregado bloqueado; integração com o novo
read model depende do frontend e não equivale a restauração integral de FIN-07.

**FIN-07 e FIN-10 — CLOSED / ACCEPTED BY OWNER — 2026-11-26.**
**FIN-05 — CLOSED / ACCEPTED BY OWNER WITH EXTERNAL PROVIDER LIMITATION.**
As tentativas anteriores receberam HTTP 429 do Yahoo. O aceite definitivo
abrange a correção técnica. A obtenção de cotações reais segue sem evidência.

**FIN-03 e FIN-04 — Registro Patrimonial Governado.** A revisão real
`8f6fa1b2c49e` está ativa com BRL e valoração patrimonial histórica USD/BRL
conforme D1–D36. A aquisição BCB/SGS 1 foi verificada em uma janela pública
de 14 a 17/11/2024. As leituras confirmaram o certificado, as 51 competências
MyProfit e a cobertura parcial, com patrimônio líquido indisponível.
A primeira gravação real e o aceite funcional ficam com o proprietário.
[Evidências da ativação](DEFERRED_ISSUES_AND_UX_REVIEW.md#ativação-cambial-real-e-encerramento-do-fin-05--2026-11-26).

Validação isolada da normalização: 410 testes backend em SQLite 3.54.1,
26 testes frontend, TypeScript, ESLint direcionado sem erros e build Webpack.
Playwright com JWT sintético e Pierre simulado confirmou os recortes em
798 × 676 e 390 × 844. As compras e os lançamentos independentes de IOF
totalizaram R$ 134,59 no caso sintético. O Health manteve a receita válida
quando uma contribuição de despesa ficou indisponível. O build mantém o
aviso de dimensão inicial de gráfico e o ESLint mantém avisos preexistentes.

O primeiro recorte de 24/11/2026 validou a proteção de Pierre, Transações,
Governança, Dashboard, ritmo de gastos, categorias e mapa de calor. Naquele
recorte, um total só era publicado se todas as contribuições fossem nativas
em BRL. Uma contribuição incompatível tornava o total dependente
indisponível e preservava os indicadores independentes. O campo legado
`patrimonio` permanece indisponível enquanto faltar cobertura para a consolidação.

Passaram 292 testes backend em SQLite 3.54.1 descartável, 15 frontend,
TypeScript, ESLint direcionado e build Webpack isolado. O Playwright com
JWT sintético, backend real e Pierre simulado validou 798 × 676 e
390 × 844. O recorte BRL totalizou R$ 30,75. O recorte misto devolveu
indisponibilidade e exibiu US$ 10,25 e R$ 20,50 nas linhas. A mudança de
conta alternou entre os dois estados. O aceite do recorte está pendente.

A exposição monetária do Health identificada naquele recorte foi tratada
pela normalização compartilhada. Remediação histórica e FIN-03 seguem
pendentes.
[Histórico da proteção legada](DEFERRED_ISSUES_AND_UX_REVIEW.md#fin-01--correção-do-recorte-legado).

O item 4 mantém sua posição na fila. Os gates da R4, do Perfil C, da R7 e
de Portfolio Intelligence seguem vigentes. A R6 continua aberta e os
aceites delimitados anteriores permanecem válidos.

## 2026-11-23 — Goal → FIRE contextual implementado

**10.R6 — GOAL → FIRE — ALTERNATIVE A — IMPLEMENTED / VALIDATED / ACCEPTED BY OWNER — 2026-11-23**

O proprietário autorizou a implementação em 23/11/2026 após a aprovação de
D1–D5 no commit `2b1e25ae3013d512abd9d8a76f283beeba2c33bb`. Metas próprias
`ACTIVE` de Aposentadoria ou Independência Financeira oferecem **Continuar
no FIRE**. A aplicação relê a meta pela API autenticada de Goals ao entrar
e antes de uma execução explícita com contexto ativo. O usuário confirma
ou descarta o vínculo visual. Apenas ID, nome, categoria e estado compõem
o contexto em memória da sessão.

O fluxo conserva as premissas e a origem patrimonial FIRE. O POST de
cálculo fica restrito aos campos financeiros vigentes e exclui `goal_id`
e `GOAL_CURRENT_AMOUNT`. O contexto visual é transitório, sem persistência
adicional. O descarte mantém o estado financeiro, inclusive a sinalização
de um resultado já obsoleto. Uma meta indisponível na releitura permite
retomar o FIRE avulso por nova ação explícita.

Passaram 408 testes frontend (12 direcionados ao incremento), 55 testes
de API Goals/FIRE no runtime SQLite 3.54.1, TypeScript, ESLint direcionado e
build Webpack isolado com a fonte Inter do cache local. O Playwright com
backend real, JWT e SQLite 3.54.1 descartável validou o fluxo em 798×676 e
390×844, com dois POSTs explícitos e idênticos por viewport, resposta
financeira equivalente, descarte com resultado preservado e meta removida
com `404`. A validação preservou os fluxos anteriores, Engines, APIs,
schemas financeiros e migrations. [Roteiro Playwright](../../tests/e2e/goal_fire_context.cjs)
 · [Testes direcionados](../../frontend/src/app/wealth-intelligence/goalFireFlow.test.tsx).

O proprietário aprovou expressamente o commit de implementação
`985cafeec1731849720ddac93dfa44daa5549bbe` em 23/11/2026, após avaliar o
relatório técnico e as sete capturas desktop/mobile. O aceite integral do
recorte cobre D1–D5 e as dez invariantes do FIRE_CONTRACT §24.1. As capturas
`01-goals-elegivel-desktop.png` a `07-fire-meta-removida-desktop.png` são
os artefatos da entrega em
`%LOCALAPPDATA%/Temp/finanalytics-goal-fire-a278ad4fdcad4289848d14f14d695e23/visual`.
As quatro observações visuais são não bloqueantes e ficam adiadas no
[backlog de UX](DEFERRED_ISSUES_AND_UX_REVIEW.md#inventário-futuro-de-ux).

O encerramento cobre a Alternativa A. B e C permanecem fora do escopo.
A R6 continua aberta. A fila, os aceites anteriores e os gates seguem vigentes.
[Decisão ADR-025](DECISION_LOG.md#adr-025-addendum--goal--fire-contextual--2026-11-23)
 · [Contrato FIRE §24.1](FIRE_CONTRACT.md#241-goal--fire).

## 2026-11-22 — suspensão das validações Qwen da R4-D.3

O proprietário suspendeu temporariamente novas validações do Qwen 3.5 4B
no ambiente atual em 22/11/2026. O adaptador permanece implementado e testado
com mocks. Estado técnico: `R4-D.3 — ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`.

- `VALIDATION ATTEMPTS SUSPENDED BY OWNER — 2026-11-22`
- `COMPACT FIDELITY INCONCLUSIVE / RESIDENT PREFILL TIMEOUT`

A avaliação residente expirou sem primeiro token. A R2 anterior completou
a chamada compacta e reprovou a igualdade literal. A decisão de suspensão
preserva os critérios de aceite e os gates operacionais. Retomar exige nova
autorização expressa, um motivo técnico delimitado e os critérios originais
de desempenho e fidelidade. [Registro técnico e evidências](AI_AND_LLM.md#r4-d3--suspensão-das-validações-qwen--2026-11-22).

## 2026-11-21 — Cenários salvos de Planning V1

**CENÁRIOS SALVOS V1 — IMPLEMENTAÇÃO AUTORIZADA EM 21/11/2026.**

**PLANNING — CENÁRIOS SALVOS V1 — IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO EM 21/11/2026.**
Simular salva, lista, retoma, atualiza e exclui premissas declaradas.
O recurso separado de persistência conserva D1–D4. A atualização usa PUT
com revisão e payload completo, como definido no contrato aprovado.
Retomar invalida o resultado e conserva a execução explícita.
ADR-021 e 10.3.8-A conservam as APIs de cálculo transitórias.

Migração Alembic `6fd2e1b4a9c7` validada com upgrade, downgrade e reupgrade
em SQLite 3.54.1 descartável. Passaram 220 testes backend e 445 frontend
na seleção de regressão, mais o Playwright com JWT e backend real em
798×676 e 390×844. O Playwright cobriu reabrir após recarga, calcular
explicitamente, atualizar, preservar edição em conflito, excluir e
transferir uma nova projeção a Comparar. Engines e dados reais foram preservados.

O proprietário aprovou expressamente o commit de implementação
`63a2af5f12ab6963625023d4956c9fccd120058d` em 21/11/2026 após avaliar
D1–D4, as evidências técnicas e as seis capturas de lista, retomada e
conflito em desktop e celular. A condição adicional de proteção
**Simular → FIRE** foi confirmada na verificação dirigida:

- **A — Projeção anterior e retomada.** O resultado visível de A foi
  removido ao retomar B. Revisar no FIRE mostrou somente as premissas
  declaradas de B, sem projeção automática ou execução FIRE.
- **B — Nova execução.** A nova projeção explícita de B respondeu `200`.
  A revisão aplicou as premissas e, somente após **Projetar data**,
  o FIRE recebeu o patrimônio inicial declarado de B e respondeu `200`.
- **C — Edição posterior.** Alterar o aporte após calcular B sinalizou
  o resultado obsoleto. A revisão FIRE leu o aporte editado, sem
  reaproveitar o resultado ou disparar cálculos.

Passaram 68 testes Vitest dirigidos em `ProjectionCapability.test.tsx`,
`planningFireTransfer.test.ts` e `planningFireFlow.test.tsx`. No
Playwright dirigido com backend real, JWT sintético e SQLite 3.54.1
descartável, houve três projeções e uma análise FIRE, todas explícitas,
e zero chamadas externas ou LIVE. O registro `verificacao-fire.json`
e as capturas da revisão FIRE acompanham as evidências da V1. A ação
**Continuar análise no FIRE** utiliza as premissas atuais declaradas.
Resultados projetados e certificações ficam fora da transferência.

O encerramento abrange somente a V1 e conserva as exclusões de
persistência de resultados, Comparar e FIRE. Os dois pontos visuais
não bloqueantes seguem no
[backlog de UX](DEFERRED_ISSUES_AND_UX_REVIEW.md#inventário-futuro-de-ux).
A ordem da fila, C2 bloqueado e os gates de IA, R7 e 10.5-B permanecem.
[Contrato D1–D4 e fronteiras](PLANNING_SAVED_SCENARIOS_V1_PROPOSAL.md).

## 2026-11-21 — Marco C1 do item 4 aprovado pelo proprietário

O proprietário aprovou em 21/11/2026 o contrato lógico operacional do
Perfil C de `0213f2cd0a18f3a0903030c0dd69af5d9f3beb62`, com preferência
por segundo dispositivo local sob administração segregada. A custódia
independente da referência P5 e da chave privada Ed25519, a verificação
independente e a recusa por atualidade inconclusiva são requisitos aprovados.

**PERFIL C — MARCO C2: BLOCKED BY INFRASTRUCTURE AVAILABILITY.**
Em 21/11/2026, o proprietário informou que não dispõe de um segundo
equipamento para custódia independente da referência P5. A retomada de C2
depende de equipamento segregado e de autorização específica. O computador
principal fica fora dessa função.

Marco C1 **CONTRATO APROVADO**. Marco C2 **NÃO AUTORIZADO / NÃO INICIADO**.
Perfil C sem provisionamento. R4-F operacional segue bloqueada, O1–O5
pendentes, R7 bloqueada e Portfolio Intelligence pausada. P3/P4/P5
conservam a validação isolada. A ativação permanece não autorizada.
A indisponibilidade de infraestrutura se aplica ao trabalho que depende
da custódia P5. Tarefas independentes seguem seus contratos e
autorizações, com repriorização expressa para avançar fora da ordem oficial.
[Aceite](SECURITY_AND_GOVERNANCE.md#2026-11-21--aceite-do-marco-c1-do-perfil-c)
 · [Ficha do Marco C2](SECURITY_AND_GOVERNANCE.md#ficha-de-infraestrutura-do-marco-c2).

## 2026-11-20 — Marco C1 do item 4, contrato operacional do Perfil C proposto

O proprietário autorizou a delimitação documental do contrato operacional do
Perfil C e da custódia independente P5 em 20/11/2026. A ADR-030 mantém o
Perfil C como arquitetura-alvo aprovada. R4-C está encerrada em seu escopo
original e os mecanismos P3/P4/P5 permanecem validados em isolamento. O teste
P5 com processos sob o mesmo SID demonstrou separação lógica. A independência
operacional da referência, do assinante e da autoridade de recuperação ainda
precisa ser comprovada.

O estado em 20/11/2026 era **CONTRATO PROPOSTO**. A recomendação era custódia
em dispositivo local distinto, condicionada a recurso disponível e
administração segregada. A decisão do contrato e a confirmação desses
pré-requisitos estavam pendentes. Provisionamento e ativação exigem
autorizações próprias.
Modelo de ameaças, alternativas, responsabilidades, fluxo de aceite,
recuperação e critérios de validação estão no
[contrato proposto do Marco C1](SECURITY_AND_GOVERNANCE.md#2026-11-20--marco-c1--contrato-operacional-proposto-do-perfil-c).

R4-F operacional segue bloqueada, Perfil C sem provisionamento, O1–O5
pendentes, R7 bloqueada e Portfolio Intelligence pausada. O item 4 da fila
oficial conserva sua posição. Esta etapa foi documental. Os contratos aceitos
e o encerramento delimitado da Jornada B permanecem vigentes.

## 2026-11-20 — encerramento funcional delimitado da Jornada B

**FINANALYTICS V3 — R6 / JORNADA B — FLUXOS FUNCIONAIS ACEITOS CONSOLIDADOS E ENCERRADOS EM RECORTE DELIMITADO, POR APROVAÇÃO EXPRESSA DO PROPRIETÁRIO EM 20/11/2026.**

A decisão foi tomada após análise da matriz documental de 15 capacidades,
registrada no commit `16e044d5073c98aeb138ed3a4b3302392c649a0c`. O
encerramento abrange os nove incrementos abaixo, nos limites dos contratos
e aceites anteriores:

- Prévia patrimonial MyProfit, reutilização do aporte planejado de Goals e
  horizonte a partir do mês-alvo da meta.
- Referência Selic opcional e referência IPCA mensal informativa.
- Transferência Simular → Comparar, transferência do aporte calculado pelo
  solver → Simular, transferência de cenário comparado → FIRE e revisão
  integrada de Comparar e FIRE na Visão Geral.

A matriz de 15 capacidades, as evidências e os commits anteriores foram
preservados. Simular → FIRE conserva o aceite do contrato próprio.
A explicação financeira demonstrativa pertence à R4-G / Jornada C.

Health R6.5 conserva a validação em ambiente descartável e a evidência de
indisponibilidade real `INVALID_AMOUNT`. Uma referência operacional
continua condicionada a dados elegíveis, titularidade, competência fechada,
certificação vigente e sessão de leitura autorizada. O último estado
operacional documentado é desligado. O orçamento manual segue disponível.
A capacidade sustentável `10.3.7-A` continua adiada por insuficiência de
contrato e dados. Goal → FIRE requer reconciliação própria da ADR-025.
Persistência de cenários permanece proposta futura, sujeita a contrato de
persistência e ciclo de vida.

R6 / 10.R6 seguem formalmente abertas. O item 4 da fila oficial continua
sendo os pré-requisitos R4-C/F e a especificação do piloto R4-G, sob as
condições vigentes. R4-F operacional segue bloqueada, Perfil C continua sem
provisionamento, R7 permanece bloqueada e Portfolio Intelligence permanece
pausada. As políticas de IA LIVE e os contratos dos Engines e das fontes
certificadas permanecem vigentes. A próxima decisão do proprietário é
delimitar e autorizar, no item 4, o contrato operacional do Perfil C,
incluindo a custódia independente da referência P5.

## 2026-11-20 — revisão integrada de Comparar e FIRE na Visão Geral

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual e
funcional expresso em 20/11/2026 para o commit
`9d4082886585ced9411795027543271397be647a`, após análise do relatório
técnico e das oito capturas apresentadas.

O proprietário autorizou em 20/11/2026 este recorte de recomposição de
10.R6 / Jornada B, sobre TSK-10.3.6-A, 10.3.8-E, ADR-020 e ADR-025.
Uma comparação bem-sucedida fornece o resultado original, a referência,
o ID do cenário escolhido e as premissas canônicas daquele cenário. A
transferência confirmada guarda essa origem em memória, vinculada ao
usuário e token. Cada transferência possui identidade própria.

Na resposta de **Previsão de alcance**, a verificação usa o request
efetivamente submetido e os campos certificados devolvidos pelo FIRE.
Conferem patrimônio declarado e seu instante de observação, data-base,
aporte mensal, retorno e sua natureza, horizonte e inflação quando
compartilhada. Usa equivalência textual Decimal sem tolerância. Gasto
mensal, taxa de retirada e inflação complementada, quando necessária,
são hipóteses próprias do FIRE. Datas e bases de valores permanecem
identificadas por execução. Os horários exibidos registram o envio de
cada cálculo. O vínculo usa a transferência e os snapshots, sem criar
IDs no backend.

**Revisar comparação e FIRE na Visão Geral** é uma ação explícita em
uma resposta FIRE comprovadamente vinculada. O painel reutiliza as
duas apresentações certificadas e identifica cenário, referência,
premissas e proveniência. A seleção avulsa continua disponível. Edição
ou nova execução invalida a revisão correspondente. Respostas antigas
e vínculos com transferências substituídas ficam inelegíveis. Recarga,
logout, troca de usuário/token e expiração descartam a revisão.
Sem novos cálculos, persistência, fontes financeiras ou endpoints.

Playwright em 798 × 676 e 390 × 844 com backend real e SQLite descartável
comprovou A como referência e B como origem FIRE com aporte de
R$ 1.500,00. Comparação em BRL nominal e FIRE em BRL real, com meta de
R$ 240.000,00 e alcance projetado em 29/02/2036. Com aporte alterado para
R$ 2.000,00, apenas a revisão avulsa ficou disponível. FIRE independente,
logout, recarga, exibição avulsa de ambas as análises e zero POST na
abertura da revisão foram verificados. Sem tráfego externo ou overflow.

Validação direcionada em Python 3.14.0 e SQLite 3.54.1, 211 testes
frontend e 143 backend, TypeScript, ESLint e build Webpack isolado
com 38 rotas. R6 segue aberta. O item 4 mantém
os gates de R4-F operacional e Perfil C. R7, Portfolio Intelligence e
o backlog FIN-01–FIN-12 continuam nos estados anteriores.

## 2026-11-20 — avaliação documental da consolidação funcional da Jornada B

A matriz usa as evidências das entregas originais. O aceite se aplica ao
recorte indicado em cada linha. A conferência não reexecutou testes,
consultas operacionais ou validações de certificados.

| Capacidade | Tarefa ou contrato | Implementação | Validação registrada | Aceite do proprietário | Evidência | Pendência contratada | Dependência ou gate |
|---|---|---|---|---|---|---|---|
| Prévia patrimonial MyProfit | ADR-023 e adendo de Planning | Implementada | 127 frontend, 68 backend e Playwright | Recorte aceito em 16/11 | `78c3ede` | — | Escopo, competência e leitura autenticada do resolver ADR-023 |
| Aporte planejado da meta | TSK-R6.1 e contrato UX §§13 e 20 | Implementada | 39 frontend, 114 backend e Playwright | Aceite funcional em 19/11 | `114156f` | — | Meta do usuário e aporte nominal mensal em BRL |
| Horizonte pelo mês-alvo | TSK-R6.1, ADR-020 e contrato UX §§13 e 20 | Implementada | 137 frontend, 213 backend e Playwright | Visual e funcional em 20/11 | `8a25b56` | — | Data-base efetiva, competência civil e horizonte elegível |
| Selic como hipótese opcional | ADR-029 e adendo de Planning | Implementada | 58 frontend, 78 backend e Playwright | Visual e funcional em 19/11 | `80d92d2` | — | SGS 432 elegível, com corte temporal e frescor |
| IPCA mensal informativo | ADR-029, R3-F1 e contrato UX §§20–21 | Implementada | 67 frontend, 76 backend e Playwright | Visual e funcional em 20/11 | `bdd1e2c` | — | SGS 433, leitura autenticada e indicação de frescor |
| Simular → Comparar | TSK-10.3.6-A, 10.3.8-E e contrato UX §14 | Implementada | 94 frontend, 132 backend e Playwright | Visual e funcional em 20/11 | `cb0cce2` | — | Projeção vigente e sessão. O backend revalida a origem MyProfit |
| Solver de aporte → Simular | 10.3.4-B, 10.3.8-C e ADR-020 | Implementada | 148 frontend, 148 backend e Playwright | Visual e funcional em 20/11 | `012dbb1` | — | Estado `SOLVED` ou `ZERO_CONTRIBUTION_REQUIRED`, patrimônio declarado e premissas correspondentes |
| Simular → FIRE | 10.R6 e ADR-025 | Implementada | 62 testes Vitest e E2E sintético | Aceite manual relatado em 13/11 | `6bd4c93` | — | Patrimônio declarado, revisão e execução explícitas |
| Comparar → FIRE | TSK-10.3.6-A, 10.3.8-E e ADR-025 | Implementada | 137 frontend, 150 backend e Playwright | Visual e funcional em 20/11 | `feec56d` | — | Comparação vigente, cenário declarado e confirmação no FIRE |
| Revisão integrada na Visão Geral | 10.R6, TSK-10.3.6-A, 10.3.8-E, ADR-020 e ADR-025 | Implementada | 211 frontend, 143 backend e Playwright com SQLite descartável | Visual e funcional em 20/11 | `9d40828` e oito capturas avaliadas | — | Vínculo entre as duas execuções, equivalência das premissas e sessão ativa |
| Referência mensal Health no orçamento R6.5 | R2 B5/B7, allowlist `GOAL`, contrato de orçamento e cartão da Jornada B | Implementada com condição operacional pendente | Cópia e edição validadas em ambiente descartável. Consulta real retornou `INVALID_AMOUNT` | Relato manual aceito para a apresentação indisponível em 13/11 | Registros de 12 e 13/11 neste documento e [evidência sintética](evidence/HEALTH_GOAL_BUDGET_CONTEXT_2026-11-09.json) | Disponibilidade de valor elegível na operação real ficou sem evidência | Titularidade, período fechado, valor válido, certificado vigente e sessão read-only autorizada. Último estado registrado desligado |
| Capacidade sustentável de aporte | TSK-10.3.7-A | Bloqueada por gate de dados e contrato | Evidência Health cobre fatos realizados | — | [Decisão 10.3.7-A](DECISION_LOG.md#adr-021-planning-scenario-semantics-and-lifecycle) | Política prospectiva e dados suficientes, caso o recorte seja retomado | Continua adiada no roadmap |
| Vinculação financeira Goal → FIRE | ADR-025 e cartão da Jornada B | Bloqueada por gate contratual | — | — | [Contrato FIRE](FIRE_CONTRACT.md) e cartão no roadmap | Reconciliação própria de origem, titularidade e semântica financeira | Autorização e contrato próprios |
| Retomar ou salvar cenários | ADR-021, 10.3.8-A e contrato UX §23 | Proposta futura ainda não autorizada | — | — | [Contrato UX](PLANNING_UX_CONTRACT.md#23-persistence) | Lifecycle, ownership e persistência ainda sem contrato aprovado | Mantém-se fora dos recortes aceitos |
| Explicação financeira demonstrativa | R4-G / Jornada C, TSK-R6-AI-PLANNING-01 | Fora do escopo da Jornada B. Implementada no recorte próprio | Apresentação certificada com dados fictícios e Fake | Visual em 18/11, no escopo demonstrado | `b7b9dac` | Recortes operacionais de R4-G têm gates próprios | R4-F operacional segue bloqueada |

Os fluxos aceitos permitem revisar uma meta e reaproveitar suas premissas,
calcular aporte e simular, comparar cenários, levar um cenário declarado
ao FIRE e revisar a comparação e o FIRE vinculados na Visão Geral.
O orçamento A/B de metas continua utilizável com uma hipótese manual.

O cartão da Jornada B em `IMPLEMENTATION_ROADMAP.md` documenta a
composição e seus critérios. O roadmap não define marco numerado de
encerramento dessa jornada. O conjunto aceito sustenta a consolidação
funcional delimitada dos fluxos entregues. A disponibilidade operacional
da referência Health continua pendente conforme a fronteira acima.
10.3.7-A, Goal → FIRE e persistência têm decisões próprias e ficam
fora do recorte aprovado para encerramento.

O proprietário aprovou a recomendação de encerramento delimitado em
20/11/2026. O registro de encerramento acima mantém a fronteira operacional
Health em aberto e a posição da fila oficial.

## 2026-11-20 — continuar no FIRE com um cenário comparado

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual e
funcional expresso em 20/11/2026 para o commit
`feec56d597de518d01d090fb145fff5c453c09d5`, após análise do relatório
técnico e das oito capturas apresentadas.

O proprietário autorizou em 20/11/2026 a extensão da origem da proposta
**Planning → FIRE** em R6 / Jornada B, sobre TSK-10.3.6-A, 10.3.8-E
e ADR-025. Cada cartão elegível de **Planning → Comparar** oferece
**Continuar no FIRE com este cenário**. A escolha é pelo identificador
do cenário e independe da referência. A proposta exige uma comparação
vigente e confere as premissas e o fato declarado devolvidos pelo
backend contra o request aceito.

A transferência usa o adaptador e o `TransientAnalysisContext` existentes.
A revisão identifica a origem, o cenário e o instante de observação.
Confirmar preenche **Previsão de alcance** com patrimônio inicial
declarado, aporte, retorno, horizonte, data-base e inflação compatível,
preservando os campos exclusivos do FIRE. O instante de observação é
enviado no seletor existente enquanto o patrimônio declarado for
mantido. Cancelar preserva o formulário da sessão. Editar a comparação
invalida a transferência antiga. Troca de sessão ou expiração descarta
a proposta e o rascunho. O cálculo exige clique em **Projetar data**.
Para retorno nominal, inflação ausente exige entrada explícita.

Playwright 798 × 676 e 390 × 844 com backend real e SQLite sintético:
A como referência, B selecionado, R$ 50.000,00 de patrimônio inicial,
R$ 1.500,00 de aporte e retorno nominal de 6% a.a. Cancelamento,
confirmação, inflação pendente, invalidação por edição e logout foram
verificados. Cada viewport enviou um só POST FIRE após clique explícito,
com inflação de 4% a.a. informada na demonstração. O endpoint retornou
alvo de R$ 240.000,00 em valores reais e alcance em fevereiro de 2036.
Sem overflow horizontal da página ou requisições externas. As observações
visuais não bloqueantes ficam no backlog da revisão futura de UX.

Validação direcionada com 137 testes frontend e 150 backend,
Python 3.14.0 e SQLite 3.54.1, TypeScript, ESLint e build Webpack de
38 rotas em cópia isolada. MyProfit e valores de Goals permanecem fora
da transferência. APIs, Engines, fórmulas e inventário OpenAPI preservados.
O recorte preservou autenticação, ownership e precisão Decimal. A validação
usou dados sintéticos, sem chamadas LIVE ou mutações financeiras. R6 segue
aberta e o item 4 da fila oficial mantém seus gates. R4-F operacional
bloqueada, Perfil C não provisionado e gates de R7 e Portfolio Intelligence
preservados. Os relatos FIN-01–FIN-12 continuam pendentes de diagnóstico.

## 2026-11-20 — pendências para estabilização futura

Os relatos do proprietário FIN-01 a FIN-12 e a iniciativa de inventário
completo de UX, começando por Controle Financeiro, estão em
[DEFERRED_ISSUES_AND_UX_REVIEW.md](DEFERRED_ISSUES_AND_UX_REVIEW.md).
Diagnóstico e correções ficam para uma etapa futura. O inventário só começa
após autorização do proprietário.
A fila oficial permanece vigente.

## 2026-11-20 — simular com o aporte calculado

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual e
funcional expresso em 20/11/2026 para o commit
`012dbb1a7a4704816dba5b309fd2038dc114bfe3`, com base no relatório técnico
e nas quatro capturas apresentadas.

O proprietário autorizou **Simular com este aporte** em 20/11/2026 na
R6 / Jornada B, sobre o solver **10.3.4-B**, os endpoints **10.3.8-C** e
a ADR-020. Em **Planning → Objetivo → Quanto aportar?**, a ação exige
patrimônio declarado e um resultado atual e compatível em `SOLVED` ou
`ZERO_CONTRIBUTION_REQUIRED`. Usa o aporte já arredondado pelo solver
e reconcilia as premissas devolvidas com o request aceito.

**Simular** recebe uma cópia em memória com patrimônio declarado, instante
de observação, aporte certificado, data-base, horizonte, retorno, base
de saída e inflação aplicável. O alvo permanece no solver. O formulário
de destino fica editável, começa sem resultado e exige execução explícita.
Voltar a **Objetivo** mantém o resultado de origem durante a jornada.
Premissas obsoletas ou incompatíveis bloqueiam a ação. A sessão delimita o
rascunho e respostas canceladas são descartadas. O escopo desta entrega é
frontend. Os endpoints, os Engines e o inventário OpenAPI foram preservados.

Validação com Python 3.14.0 e SQLite 3.54.1: 148 testes backend e 148 frontend
aprovados. TypeScript, ESLint direcionado e build Webpack isolado com 38 rotas
passaram. Playwright em 798 × 676 e 390 × 844 com backend real e SQLite
descartável confirmou aporte certificado de R$ 1.000,01, projeção explícita
após edição para R$ 1.200,01, preservação do solver, aporte zero, ausência de
overflow ou requisições externas, descarte na saída da conta e HTTP 401 sem
autenticação. Foram registradas capturas locais de solver, transferência,
projeção e aporte zero nos dois tamanhos.

O posicionamento da ação junto ao resultado do solver e o destaque da
origem das premissas em **Simular** ficam como ajustes estéticos não
bloqueantes para a revisão futura de UX. R6 continua aberta. A fila mantém o
item 4, **R4-C/F activation prerequisites + R4-G pilot specification**, com R4-F
operacional bloqueada, Perfil C não provisionado e gates de R7 e Portfolio
Intelligence preservados.

## 2026-11-20 — comparar a partir da última projeção

O proprietário autorizou o recorte R6 / Jornada B em 20/11/2026 no baseline
`713ea25e8b1f9f283d640ac13017836cb3187738`. **Comparar a partir desta
projeção** reutiliza o request da última execução bem-sucedida. A ação
confere as premissas atuais pelos DTOs normalizados, preserva o instante
de observação declarado e bloqueia transferência obsoleta ou incompatível.
O rascunho fica em memória, vinculado à sessão. Somente a intenção é
representada na URL. Voltar a **Simular** preserva o formulário original.

Os dois cenários do comparador existente recebem cópias editáveis
independentes. A referência é escolhida separadamente. O POST certificado
da 10.3.8-E reutiliza TSK-10.3.6-A. Alterar premissas, fontes ou referência
limpa resultados e cancela a resposta anterior. A base de saída
compartilhada requer escolha explícita quando um retorno real for
incompatível com a base nominal.

Patrimônio declarado conserva precisão e data. MyProfit transfere
apenas o seletor que o backend já aceita e revalida por cenário segundo
10.3.10B2. O resultado da projeção e o valor da prévia ficam fora da
transferência. A origem de valor atual de meta permanece fora deste
recorte. Nenhum Engine, endpoint, dado financeiro ou gate foi alterado.

Validação em Python 3.14.0 e SQLite 3.54.1 com 132 testes backend aprovados.
Uma verificação histórica do inventário OpenAPI falhou com a lista de
rotas anterior ao baseline. O inventário vigente e as demais regressões
passaram na reexecução direcionada. Passaram 94 testes frontend,
TypeScript, ESLint direcionado e build Webpack isolado com 38 páginas.
O aviso de dimensões do Recharts é preexistente.

Playwright passou em 798 × 676 e 390 × 844 com API real e SQLite
descartável. Cenários sintéticos partiram de R$ 50.000,00, aporte de
R$ 1.000,00, retorno de 6% ao ano e horizonte de 12 meses. Editar B para
R$ 1.500,00 preservou A e o formulário original. A projeção editada
perdeu a ação de transferência. MyProfit passou de R$ 87.654,32 na projeção
para R$ 98.765,43 em ambos os cenários após revalidação. Fonte ausente
retornou 422 sem fallback. O logout limpou os valores transferidos e a
chamada anônima retornou 401. Foram duas projeções e três comparações
explícitas por viewport, sem tráfego externo ou overflow horizontal.
Capturas e evidência JSON estão em `r6-projection-comparison` nos artefatos
Codex.

**R6 / Jornada B — Comparar a partir desta projeção —
IMPLEMENTADO / VALIDADO / ACEITO PELO PROPRIETÁRIO.**

Aceite visual e funcional expresso em 20/11/2026 para o commit
`cb0cce283ce158300087c49360f5d22d252983fa`, com base no relatório técnico
e nas três capturas avaliadas. Os 94 testes frontend, 132 testes backend,
Playwright, TypeScript, ESLint e build são evidências da entrega original.
O recorte abrange patrimônio declarado e o seletor MyProfit. O aviso
preexistente de dimensões do Recharts segue como pendência não bloqueante.
R6 segue aberta. R4-F operacional continua bloqueada, o Perfil C segue
sem provisionamento e os gates de R7 e Portfolio Intelligence permanecem
vigentes.

### Manutenção do inventário OpenAPI de Planning

Reproduzidas três falhas de inventário OpenAPI e uma falha da lista de rotas
do router em expectativas que ainda registravam dez caminhos. Nove
caminhos adicionados pelos contratos de Health, laboratórios R4-G, explicação
demonstrativa, prévia MyProfit, Selic e IPCA já constavam do inventário
vigente. O histórico das rotas e a comparação com o contrato confirmaram
obsolescência das expectativas.

`tests/unit/planning_openapi_contract.py` concentra a expectativa explícita
de 19 caminhos e 20 operações. O router e os quatro testes OpenAPI
compartilham essa lista. Os asserts de autenticação, métodos e esquema
permanecem. As seis suítes direcionadas passaram com 157 testes, incluindo
as quatro verificações corrigidas. A API e seus gates permanecem vigentes.

## 2026-11-20 — mês-alvo da meta como horizonte no Planning

O proprietário autorizou em 20/11/2026 o recorte da R6 / Jornada B vinculado
à TSK-R6.1 e aos §§13 e 20 do contrato UX. Baseline em `develop`
`2ea783ebe5b86b78f11e1e879e1cc54fa4263bd5`. Em **Planning → Objetivo →
Meta cadastrada**, a data-alvo do GET autenticado de contexto fornece o
mês-alvo. **Usar mês da meta como horizonte** copia de 1 a 1.200 competências
civis para o horizonte editável. O mês da data-base efetiva é o período zero.

A data-base usa o mesmo resolvedor do POST de projeção, com dia civil
local para **Usar hoje**. O dia original do prazo permanece visível.
Prazo ausente, inválido, no mês-base ou anterior, além do limite ou com
data-base inválida preserva a entrada manual. Troca de meta ou data-base
preserva o horizonte e invalida a indicação de origem. A interface distingue
cópia e edição posterior. **Analisar meta** envia as premissas atuais pelo
POST existente, sem gravar em Goals ou alterar o Engine.

Validação em Python 3.14.0 e SQLite 3.54.1 com 213 testes backend aprovados.
Uma verificação antiga do inventário OpenAPI falhou por listar rotas
desatualizadas no baseline; foi excluída da reexecução direcionada, que
incluiu o teste de inventário vigente. Passaram 137 testes frontend,
TypeScript, ESLint direcionado e build Webpack isolado com 38 páginas.
O aviso de dimensões do Recharts é preexistente.

Playwright passou com API real e SQLite descartável em 798 × 676 e
390 × 844. A meta fictícia com data-alvo 10/02/2027 preencheu 3 meses
com base em 20/11/2026. A edição para 6 meses foi preservada na troca
de meta e de data-base. Foram demonstrados prazo inelegível, um único
POST explícito por viewport com 6 meses e resposta `PROJECTED_LATE`.
O contexto da meta permaneceu idêntico, sem overflow ou tráfego externo.
Capturas e evidência JSON estão em `r6-goal-horizon` nos artefatos Codex.

**R6 / Jornada B — Usar mês da meta como horizonte da projeção —
IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.**

O proprietário concedeu aceite visual e funcional em 20/11/2026 ao commit
`8a25b5601eb94dd4dade524f0208888e8bed8d54`, após apresentação do relatório
técnico e avaliação de três capturas da interface. Os 137 testes frontend,
213 backend e a demonstração Playwright são evidências da entrega original.

Pendências não bloqueantes incluem o refinamento visual das ações no cartão
da meta, a maior clareza da origem do horizonte após a cópia, o teste antigo
de inventário OpenAPI e o aviso de dimensões do Recharts. R6 segue aberta.
R4-F operacional continua bloqueada, o Perfil C segue sem provisionamento
e os gates de R7 e Portfolio Intelligence permanecem vigentes.

## 2026-11-19 — IPCA mensal informativo no Planning

O proprietário autorizou a finalidade `PLANNING_IPCA_MONTHLY_REFERENCE`
no complemento da ADR-029. Baseline develop
`cc36c251306f54f4cedc54419e7b4302b4f343aa`. O GET autenticado
`/api/v1/planning/ipca-reference` consulta a SGS 433 no armazenamento
R3-F1, para a data-base civil atual. O corte usa fim da competência até
a data-base e conhecimento até o instante UTC da consulta. O DTO conserva
a variação como string decimal, a proveniência e o estado de frescor.
Última observação elegível com frescor inconclusivo tem esse estado visível.

Em **Planning → Simular → Opções avançadas**, **Consultar IPCA mensal**
está disponível com retorno nominal e saída real. Competência, variação
mensal, fonte e frescor ficam junto da hipótese anual editável. A consulta
preserva o campo e o payload financeiro da projeção. A variação mensal fica
disponível apenas para consulta, sem anualização ou preenchimento automático.
Ausência de observação é indicada no painel. O Engine, Market e a referência
Selic conservam seus contratos.

Validação: 76 testes backend em Python 3.14.0 e SQLite 3.54.1, 67 frontend,
TypeScript, ESLint direcionado, compilação Python e build Webpack isolado
com 38 páginas. Permaneceu o aviso preexistente de dimensões do Recharts.
Playwright passou em 798 × 676 e 390 × 844 com backend real e SQLite
descartável. A competência fictícia 10/2026 passou de 0,35% a −0,05%.
Foram demonstrados frescor confirmado, inconclusivo e ausência de
observação. A hipótese anual foi editada de 4,50% para 5,00% e ficou
independente da referência. Houve quatro GETs de IPCA e um POST de
projeção por viewport, somente após clique, com inflação anual `0.05`.
Sem overflow horizontal ou tráfego externo. Seis capturas e evidência
JSON estão em `r6-ipca-planning` nos artefatos Codex.

**R6 / Jornada B — Referência IPCA Mensal BCB/SGS 433 — IMPLEMENTADA, VALIDADA E ACEITA PELO PROPRIETÁRIO.**

Aceite visual e funcional expresso em 20/11/2026 para o commit
`bdd1e2c3ae561567928178720a3bd083ea4370af`, com base nas quatro capturas
apresentadas na demonstração e no relatório técnico. Os testes automatizados
acima são evidência da entrega original. A distribuição visual no desktop,
a clareza da data-base efetiva e a distinção discreta entre estados de frescor
são pendências estéticas não bloqueantes.

R6 segue aberta. R4-F operacional continua bloqueada, o Perfil C segue
sem provisionamento e os gates de R7 e Portfolio Intelligence permanecem.

## 2026-11-19 — meta Selic como hipótese opcional no Planning

O proprietário aprovou a extensão da ADR-029 para a leitura autenticada da
SGS 432 no Planning. Baseline develop `9cf477e7b7a4c3a12fc3b7414bbcb0d0007ff7d9`.
O GET `/api/v1/planning/selic-reference` usa o serviço R3-F1 e o armazenamento
governado de observações. Exige a data civil atual e usa o instante UTC da
consulta como corte de conhecimento. Retorna a proveniência, a data da
observação, a taxa percentual como string decimal e o frescor. Última
observação conhecida sem frescor confirmado é visível com a condição explícita
e não pode ser copiada. Ausência de tabela ou falha de leitura retorna erro
sanitizado sem consultar o provedor.

Na projeção nominal, **Consultar referência** e **Usar como hipótese** são
ações distintas. A cópia identifica a seleção de uma hipótese editável de
retorno, preserva as outras premissas e deixa o cálculo no botão existente.
Mudança de origem, data, modo ou sessão invalida a referência em tela.
Mercado, fórmulas e DTO de cálculo permanecem no contrato anterior.

Validação: 78 testes backend em Python 3.14.0 e SQLite 3.54.1, 58 frontend,
TypeScript, ESLint direcionado, compilação Python e build Webpack isolado
com 38 páginas geradas. O aviso de dimensões Recharts permaneceu não fatal.
Playwright passou em 798 × 676 e 390 × 844 com backend real e SQLite
descartável. A referência sintética mudou de 12,34% para 13,45%, preservando
o retorno editado de 11,25%. Sem frescor comprovado, a ação foi retirada e
o campo manual permaneceu utilizável. Um POST de projeção por viewport só
ocorreu após clique e levou a fração `0.1125`. Sem overflow ou tráfego
externo observado. Capturas anotadas como demonstração e evidência JSON em
`r6-selic-planning` nos artefatos Codex. Servidores encerrados e raízes
exclusivas verificadas e removidas.

**R6 / Jornada B — Referência Selic BCB/SGS 432 no Planning — IMPLEMENTADA, VALIDADA E ACEITA PELO PROPRIETÁRIO.**

Aceite expresso em 19/11/2026 da interface e do comportamento no commit
`80d92d20d0850426923b4a9fd4b92e670dfa9023`. O aceite considera o relatório
técnico e as três capturas examinadas pelo proprietário e pelo revisor
(referência atualizada, disponível e com frescor não confirmado). Os testes
automatizados são evidência da entrega original. Ajustes estéticos são não
bloqueantes.

A interface preserva a finalidade ADR-029 e apresenta a meta de política
monetária com fonte, data e frescor. A adoção é explícita e editável. Nova
observação preserva a premissa escolhida e a entrada manual continua disponível.
O Engine mantém seu contrato. O aceite encerra este recorte. R6 permanece
aberta e os gates R4-F operacional, Perfil C, R7 e Portfolio Intelligence seguem
vigentes. O recorte seguinte do Caminho B está registrado acima.

## 2026-11-19 — verificação pontual dos tipos Next

O TSC do checkout passou antes e depois da correção. Os erros de sintaxe da
entrega anterior estavam em `.next/dev/types/routes.d.ts`, arquivo gerado e
ignorado. O conteúdo atual é válido e a origem exata da corrupção anterior
não foi reproduzida. O lock do Next estava em uso e os artefatos do checkout
foram preservados. A regeneração por `next typegen` ocorreu na cópia isolada.

Um teste descartável com exportação inválida de página demonstrou que excluir
`.next/types` ocultava o erro do `validator.ts` gerado. A exclusão foi removida.
No build Webpack, os validadores também revelaram exportações auxiliares
inválidas da rota Health. A implementação existente foi movida integralmente
para `FinancialHealthPage.tsx`. A rota reexporta apenas o componente padrão.
Os sete testes de Health e o ESLint direcionado passaram. O build isolado
`npm run build -- --webpack` passou nas 38 páginas geradas, com o aviso já
observado de dimensões do Recharts. Não houve nova demonstração visual.

## 2026-11-19 — aporte planejado da meta integrado ao Planning

O proprietário escolheu e autorizou o recorte de aporte da R6 / Jornada B,
previsto nos presets da meta do contrato UX e entregue sobre o fluxo TSK-R6.1.
Baseline develop `402bceac0536f7a9186bf4a3412b895ed454ea85`. A seleção do Goal
deixou de preencher automaticamente o aporte. A ação **Usar aporte da meta**
transfere apenas o valor mensal nominal confirmado em BRL. A interface anuncia
substituição, retém a referência copiada e identifica edição local. A troca de
meta conserva a premissa e o horizonte. Sem regravar Goals, a análise usa a
premissa atual no POST existente somente após **Analisar meta**.

O GET de contexto continua autenticado e restrito ao proprietário. Seu DTO
acrescenta a base do aporte sem mudar a string decimal nem os campos existentes.
Contrato funcional em `PLANNING_UX_CONTRACT.md` e ajuste do preset em
`PLANNING_GOAL_CONTEXT_READ_MODEL_PROPOSAL.md`. ADR-020 e Engines preservados.

Validação: 114 testes backend de contexto e Goal Planning no Python 3.14.0 com
SQLite 3.54.1, 39 frontend em cinco arquivos, ESLint direcionado, TypeScript na
cópia isolada e compilação Python. O teste OpenAPI foi limitado aos endpoints
deste recorte, pois sua lista global já divergia das rotas no baseline. O
TypeScript do checkout acusou erros em tipos gerados antigos de Next; a mesma
verificação passou com tipos recém-gerados na cópia isolada.

Playwright na página real, API autenticada e SQLite descartável: 798 × 676 e
390 × 844 aprovados. Em cada tamanho, a cópia por teclado de R$ 800,00, a edição
para R$ 900,00, a troca de meta, a ausência de aporte e o cálculo explícito foram
verificados. Um único POST de projeção recebeu `900.00` e 24 meses. O GET da meta
original permaneceu igual após o fluxo. Sem overflow ou tráfego externo. As
capturas sintéticas estão no diretório Codex `r6-goal-contribution-20261119`.
Servidores encerrados e as duas raízes exclusivas desta demonstração removidas.

Estado `IMPLEMENTADO / VALIDADO / ACEITO FUNCIONALMENTE`. Em 19/11/2026, o
proprietário aceitou o recorte de TSK-R6.1 no commit
`114156f4f454a8c53a8401d3fe7187d0c0fa94cd` pelo comportamento demonstrado e
relatado. O registro não atribui ao proprietário inspeção independente de
capturas ou nova execução presencial. A R6 permanece aberta. A fila mantém o
item 4 e os gates de R4-F operacional, R7 e Portfolio Intelligence.

## 2026-11-19 — Caminho B autorizado, contrato do próximo consumidor pendente

Registro anterior à aprovação específica e à entrega descritas acima.

O proprietário autorizou a repriorização limitada de um consumidor elegível da
R6 / Jornada B. Baseline develop c768cc0c45a7f3064863f88b2568a4df313691c6,
com apenas .pytest_tmp/ não versionado. A inspeção confirmou a referência mensal
Health no orçamento de metas com sua fronteira operacional, a transferência
declarada Planning → FIRE aceita e a prévia MyProfit aceita na Projeção.
O aporte planejado da meta já aparece no Planning pela leitura autenticada
`GET /api/v1/planning/goals/{goal_id}/context`, como fato cadastrado.

B5/B7 são fundações de leitura internas. A regra para uso do aporte cadastrado
como premissa editável ainda exige o minicontrato de PLANNING_UX_CONTRACT.md
§§13 e 20. Referências para premissas também exigem contrato do consumidor.
10.3.7-A permanece adiada sem política de capacidade sustentável. Vincular
financeiramente Goal a FIRE requer reconciliação da ADR-025. A fila não define
precedência entre os recortes pendentes com contrato por aprovar.

Estado `BLOQUEADO — CONTRATO DO CONSUMIDOR PENDENTE`. A decisão necessária é
selecionar um recorte e aprovar seu contrato. O registro é documental, sem nova
interface, código, teste ou demonstração. A R6 permanece aberta. R4-F operacional,
R7 e Portfolio Intelligence continuam sujeitos aos seus gates.

## 2026-11-18 — aceite visual R4-G e continuidade condicionada à fila

**R4-G / JORNADA C — INTEGRAÇÃO VISUAL DE `ProjectionExplanation` — ACEITA PELO PROPRIETÁRIO EM 18/11/2026.**

Manifestação expressa nesta conversa, após o proprietário analisar as capturas
desktop/celular da entrega b7b9dacde4c47edb4a776fd2aaca6ca6b947c711.
O aceite cobre apresentação certificada, composição, premissas/datas, limitações,
fontes, identificação fictícia/Fake e responsividade demonstrada. Não houve nova
inspeção visual pelo agente nem repetição dos testes históricos nesta execução.
Pendências estéticas não bloqueantes estão no adendo de PLANNING_UX_CONTRACT.md.

Baseline confirmado: develop, HEAD acima e somente .pytest_tmp/ não versionado.
A fila única de IMPLEMENTATION_ROADMAP.md permanece no item 4, pré-requisitos
R4-C/F e protocolo R4-G. R4-C está encerrada; R4-F operacional continua bloqueada
por custódia/referência/composição concretas ainda não aprovadas/provisionadas.
O alvo Perfil C foi aprovado no adendo ADR-030, sem escolher/provisionar O1–O5.
O aceite sintético não supre essas garantias nem encerra toda a R4-G.

Não foi identificada outra tarefa funcional já autorizada e desbloqueada na
sequência. A alternativa funcional prevista é um novo consumidor delimitado de
contexto na R6 / Jornada B, posterior ao piloto na fila, com contrato específico
e aprovação de repriorização limitada antes da implementação. Os recortes Health,
Planning → FIRE e prévia MyProfit já aceitos não foram reabertos. Não há novo ID.
Próxima decisão: delimitar a composição operacional R4-F sob o Perfil C aprovado,
ou autorizar explicitamente aquele recorte R6 com seu contrato, sem reduzir gates.

Nesta execução houve somente atualização documental e verificações Git/diff;
nenhum teste, serviço, chamada LIVE, permit, leitura de banco ou modificação de
código/infraestrutura. .pytest_tmp/, ambientes e as 29 raízes antigas preservados.
R4-F operacional, R7 e Portfolio Intelligence conservam seus bloqueios.

## 2026-11-18 — R4-G, apresentação certificada integrada ao Planning

Incremento visual expressamente autorizado no mesmo R4-G / Jornada C e
TSK-R6-AI-PLANNING-01, baseline develop
4c56eaee697fcd7a6b7481f0b366fbacaea452ce, somente .pytest_tmp/ preexistente.
Contrato da interface no adendo de PLANNING_UX_CONTRACT.md.

PlanningExplanationResponseDTO acrescenta presentation opcional, preservando
content. O demo HTTP usa diretamente result.presentation após o consumidor
confirmar auditoria e validação. O cliente compartilha PlanningExplanationContent
entre as duas representações. ProjectionExplanation apresenta somente presentation
com APPROVED, factual VALIDATED, estrutura VALID, demonstration e planning.fake.
Ausência/incompletude produz indisponibilidade, sem fallback para content.

A seção existente Entenda sua projeção organiza resultado principal em destaque,
composição, premissas/referência temporal, limitações e fontes. Identifica dados
fictícios, provedor Fake e redação do FinAnalytics. Renderiza as strings do backend,
sem cálculo financeiro ou substituição textual. A sessão da explicação é vinculada
à referência, com cancelamento/recusa de resposta obsoleta. O isolamento por
usuário/token do componente pai permanece ativo. Carregamento, expiração,
indisponibilidade, rejeição e erro mantêm mensagens seguras.

Fixture visual A foi gerada pelo Engine e emissor de certificação existentes,
atravessando o endpoint/consumidor Fake em teste. Patrimônio inicial 50000.00 BRL,
aporte 1000.00 BRL, retorno nominal 0%, 12 ciclos completos e resultado 62000.00
BRL. Data-base 02/11/2026, competência final 11/2027 e period_end 30/11/2027.
Fontes synthetic.planning.inputs e planning.forward-projection. O JSON frontend
é consumido exclusivamente por testes, sem substituir resultados da aplicação.

31 casos backend aprovados, 24 HTTP e sete de apresentação. 33 frontend aprovados,
23 de ProjectionCapability/ProjectionExplanation e dez do cliente. TypeScript
sem emissão/cache e ESLint direcionado passaram. Build webpack em cópia isolada
passou nas 38 rotas, com aviso SSR de dimensões Recharts. Fonte Inter reutilizada
do cache local, sem download. Nenhuma dependência foi instalada.

Na preparação, a venv exclusiva do SDK não continha FastAPI. Os testes HTTP
passaram no runtime de desenvolvimento aprovado, Python 3.14.0 / SQLite 3.54.1.
A fixture HTTP anterior não fornecia diretório e pai privados compatíveis com
P1/P2 no Windows. A preparação da fixture descartável foi corrigida, mantendo
verificações nativas e toda a custódia de produção. Testes offline registraram
zero tentativas externas inesperadas.

Playwright na página real /wealth-intelligence/planning, em cópia isolada do
frontend, passou oito fluxos, disponível/indisponível/rejeitado/erro em 798x676 e
390x844. Também verificou carregamento, ação explícita e invalidação após edição.
Zero overflow horizontal, erros de página ou requisições externas observadas.
As capturas do componente e do contexto foram inspecionadas pelo agente.

A demonstração usou sessão e identidade fictícias do aplicativo ASGI de testes.
O retorno de projeção foi interceptado a partir da fixture certificada. As duas
consultas visuais positivas de explicação atingiram o backend Fake local, com
INTENT/RESULT SUCCEEDED e zero pendências. Casos de rejeição/ausência/erro usaram
respostas controladas. O backend de testes recusa queries financeiras e conexões
SQLite fora das raízes descartáveis. Ajustes do harness de navegador corrigiram
seletor acessível/CORS e renovaram uma sessão sintética após expiração legítima,
sem modificar prazo ou guardas de produção. Nenhum Gemini foi invocado.

Capturas sintéticas locais preservadas nos artefatos gerenciados do Codex,
diretório r4g-planning-20261118-254f645a. available-798x676.png e
available-390x844.png mostram o componente aprovado; context-* mostram a tela
no viewport; unavailable-*, rejected-* e error-* mostram as recusas.
visual-evidence.json registra os oito PASS e as verificações de rede/overflow.
As capturas estão fora do Git. Aceitação visual concedida em 18/11/2026,
conforme registro acima; nenhum novo ensaio visual foi realizado no aceite.
Compilação dos três arquivos Python e git diff --check aprovados. Revisão do
diff sem padrões de credenciais. Comparação com o baseline confirmou preservação
do Engine, consumidor/gerador/validador, adapter Gemini e implementações P3/P5.
Os serviços temporários foram encerrados. As 56 raízes próprias foram verificadas
por manifesto, identidade física e hash do marcador antes da remoção. A junction
de dependências foi removida sem recursão após conferir seu destino, preservando
node_modules original. Cópia frontend e runners próprios removidos, sem pendências
de identificação. .pytest_tmp/, ambientes existentes e as 29 raízes antigas
preservados. Nenhum push/deploy foi executado.

Estado INTEGRAÇÃO VISUAL IMPLEMENTADA / VALIDADA TECNICAMENTE / ACEITA PELO
PROPRIETÁRIO, sem encerramento da R4-G inteira. O aceite deste recorte de
TSK-R6-AI-PLANNING-01 foi registrado acima; a continuidade respeita a fila e
seus gates. IA operacional, R4-F, Perfil C, R7 e Portfolio Intelligence mantêm
gates. Engines, gerador de presentation, validador, P3/P4/P5, bancos financeiros,
credenciais, configurações privadas e variáveis permanentes preservados.

## 2026-11-18 — R4-G, apresentação local da explicação refinada

Incremento expressamente autorizado no mesmo R4-G / Jornada C, baseline develop
c0afade959fa925ce89a1db5b5611e30665a247a, somente .pytest_tmp/ preexistente.
Revisão da resposta real da segunda rodada conserva APPROVED / factual VALIDATED
como resultado histórico. A narrativa usava números no formato de máquina,
fração anual, termos técnicos e repetição de avisos. O patrimônio inicial estava
nos campos estruturados, sem integrar a composição narrada daquela resposta.

PlanningScenarioExplanation.presentation oferece uma apresentação local imutável
após status APPROVED e factual VALIDATED. Mantém o conteúdo original em content
e deriva apenas a redação/formatação dos mesmos campos certificados. Valores,
datas, moeda, fontes e proveniência permanecem no snapshot. Sem novo DTO público,
endpoint, prompt, autorização ou cálculo financeiro. Validador, linguagem finita,
binding de permits e adapter Gemini preservados. O demo existente também mostra
a apresentação com identificação explícita de sua origem local.

A apresentação organiza resultado, composição, premissas e limitações nos campos
já existentes. BRL tem separadores pt-BR, taxa tem unidade percentual anual,
e a natureza nominal/real permanece explícita. A unidade percentual muda somente
a escala de exibição, sem arredondamento, float ou dependência do locale do host.
Precisão monetária original, inclusive além de centavos, é preservada na exibição.
Contexto incompleto continua sem valores financeiros.

ADR-020 confirma as datas. 02/11/2026 é período zero, com novembro/2026 fora dos
ciclos projetados. O primeiro ciclo completo é dezembro/2026 e o décimo segundo
é novembro/2027. O period_end 2027-11-30 vem do fechamento desse mês pelo Engine.
A apresentação distingue data-base 02/11/2026 e competência final 11/2027,
preservando a data completa no snapshot. Não foi encontrada divergência.

Demonstração local pelo consumidor, reutilizando via Fake os campos textuais
da resposta real registrada, com nova fixture certificada dos mesmos fatos.
O teste bloqueia recalcular o Engine depois da certificação e verifica que ler
presentation não provoca outra geração. Zero chamadas LIVE e zero credenciais
reais utilizadas nesta tarefa.

Antes, texto histórico do Gemini.

> Após 12 meses, a projeção indica 62000.00 BRL.

Depois, redação determinística do aplicativo, obtida na demonstração.

> Ao final de 12 meses completos, o patrimônio projetado é de R$ 62.000,00.
>
> Você começa com R$ 50.000,00. Os aportes previstos somam R$ 12.000,00.
> Neste cenário, a rentabilidade não acrescenta valor ao patrimônio.

Premissas exibidas incluem aporte mensal de R$ 1.000,00, rentabilidade nominal
de 0% ao ano, aportes no fim do mês, valores sem desconto da inflação e as duas
referências temporais. Limitações comunicam que o resultado depende das premissas,
pode ser diferente no futuro, não recomenda compra/venda e não converte moedas.
Fontes synthetic.planning.inputs e planning.forward-projection preservadas.
A reformulação é apresentação local, sem nova avaliação da qualidade do Gemini.

41 casos distintos passaram, sendo sete novos, com zero tentativas externas
inesperadas. Cobertura inclui demonstração histórica, precisão com contexto
Decimal restrito, retorno negativo, nominal/real, inflação, incompletude e recusa
de apresentação sem validação. Regressões incluem Fake, três paráfrases Gemini
simuladas com INTENT/RESULT/P5, quinze recusas Gemini, treze recusas Fake, outro
cenário Fake e duas verificações do calendário/horizonte do Engine. O guard final
foi reexecutado isoladamente após simplificação e passou. Nenhuma suíte histórica integral foi
repetida. A interface operacional não foi exercitada nesta tarefa.
Compilação dos quatro arquivos Python aprovada. A comparação de AST com o
baseline confirmou preservação integral do validador, representação aprovada,
paráfrases e composição de execução. Ruff/mypy indisponíveis no runtime, sem
instalações adicionais. Revisão do diff e git diff --check aprovados, sem padrões
de credenciais. As duas raízes descartáveis próprias foram comprovadas por
manifesto, identidade física e hash do marcador antes da remoção. .pytest_tmp/,
venv preexistente e as 29 raízes antigas preservados.

Estado EXPLICAÇÃO REFINADA E VALIDADA LOCALMENTE. A propriedade e o demo estão
disponíveis no backend, com a superfície HTTP/frontend ainda consumindo content.
Próximo incremento mínimo recomendado no mesmo R4-G / Jornada C é conectar a
apresentação local à seção ProjectionExplanation pelo fluxo demonstrativo Fake
já existente, preservando o conteúdo original, referência, sessão e ação explícita.
A integração visual permanece como próximo incremento proposto. Avaliação do
proprietário da redação permanece pendente. IA operacional, R4-F, Perfil C, R7 e Portfolio
Intelligence mantêm seus gates. Engines, P3/P4/P5, dados financeiros e ambientes
operacionais preservados.

## 2026-11-18 — R4-G, segunda rodada Gemini LIVE aprovada

Baseline develop 93d1a760d4b003646e8a73d09299cb34501fc604, somente .pytest_tmp/
preexistente. Segunda rodada independente expressamente autorizada, identificada
como r4g-a-dotenv-20261118-02. O permit da primeira tentativa permaneceu encerrado.
Foram reutilizados carregador exclusivo do .env, ambiente filho filtrado,
fixtures certificadas, consumidor, guardas, novo journal/permit e P3/P4/P5
sintéticas. Nenhum código da aplicação, teste ou infraestrutura foi alterado.

O preflight manual confirmou Python 3.14.0, SQLite 3.54.1, google-genai 2.34.0,
identidade/lock do runtime aprovado, origem da chave e igualdade com a chave
efetiva do SDK apenas em memória. O ambiente iniciador permaneceu idêntico.
O projeto Free Tier e a elegibilidade gratuita seguem a confirmação específica
do proprietário para a chave do .env, USER-REPORTED MANUAL CONFIRMATION.
O catálogo autenticado confirmou modelo/capacidade. Faturamento independente
ou fatura não foram consultados. O teto autorizado permaneceu USD 0.00.

Cenário A confirmado na fixture/Engine existente, com patrimônio inicial
50000.00 BRL, aporte 1000.00 BRL, retorno nominal 0.00, 12 meses, resultado
62000.00 BRL e data-base 2026-11-02. Contrato forward-projection-explanation-v1,
finalidade EXPLAIN_CERTIFIED_PLANNING_SCENARIO. Fingerprint canônico do contexto
e fontes desta rodada, incluindo referência temporal da nova certificação,
ba028361f0e29c3ff8924265f287d5e3777ac31ca970f0fe6c1bc25e75658dea.
O binding existente foi verificado contra o contexto efetivamente despachado.

Um GET autenticado e um POST, HTTP 200, modelo solicitado
models/gemini-3.5-flash-lite e versão retornada gemini-3.5-flash-lite.
Resultado APPROVED / factual VALIDATED / JSON PASS / FinishReason.STOP.
739 tokens de entrada, 599 de saída, 1338 totais, raciocínio não informado.
Latência de geração 2151 ms e duração total do runner filho 9.177 segundos.
Corpo 5196 bytes mais reserva de 256 bytes, dentro do envelope conservador de
entrada. Limites 8192/2048/10240, SDK 20 segundos e deadline 30 segundos
preservados. Uma tentativa, zero retries e zero fallback. Custo medido
indisponível, condição gratuita apoiada na confirmação específica do proprietário.

Resposta integral dos campos textuais recebidos, preservando a redação do modelo.

```json
{
  "summary": "Após 12 meses, a projeção indica 62000.00 BRL.",
  "financial_meaning": "O resultado condicional inclui aportes de 12000.00 BRL e crescimento projetado de 0.00 BRL, com referência em 2026-11-02 e último período em 2027-11-30.",
  "important_assumptions": [
    "Aporte mensal assumido: 1000.00 BRL.",
    "Retorno esperado assumido como fração anual: 0.00.",
    "O aporte e o retorno são premissas do cenário; não são observações ou garantias.",
    "Os valores projetados são nominais.",
    "Aportes considerados ao final de cada mês; taxa na base efetiva anual."
  ],
  "limitations": [
    "Projeção condicionada às premissas; não garante resultado futuro.",
    "Não inclui recomendação de compra ou venda nem conversão monetária."
  ],
  "source_reference_ids": ["synthetic.planning.inputs", "planning.forward-projection"]
}
```

Os campos estruturados do cenário também corresponderam integralmente ao
resultado certificado. O validador existente aprovou a resposta sem alteração.
Nenhuma afirmação financeira adicional foi identificada. Avaliação qualitativa
do agente identifica utilidade pontual ao distinguir aportes e crescimento e
explicitar as limitações, com linguagem ainda técnica e valores em formato de
máquina. Uma única saída aprovada oferece evidência limitada de qualidade geral.

INTENT confirmado antes do dispatch, RESULT SUCCEEDED confirmado antes da
publicação, novo permit consumido, zero INTENTs pendentes. Capacidade NORMAL,
P5 VERIFIED antes/depois, reabertura e contexto financeiro inalterado verificados.
Nenhum teste automatizado ou suíte histórica foi reexecutado nesta tarefa.
A explicação documentada foi comparada integralmente aos campos recebidos.
Diff e relatório conferidos sem ocorrência da credencial selecionada. A raiz
sintética própria foi removida após comprovação por manifesto, identidade física
e hash do marcador, com processos e conexões encerrados. .pytest_tmp/, venv
preexistente e as 29 raízes antigas preservados. git diff --check aprovado.

Estado SEGUNDO PILOTO LIVE EXECUTADO / APROVADO NO CENÁRIO A SINTÉTICO.
IA pessoal, R4-F operacional, Perfil C, R7 e Portfolio Intelligence mantêm gates.
Engines, validador factual, dados pessoais, bancos financeiros, arquivos de
segredos e variáveis permanentes Windows preservados. Próximo passo mínimo
recomendado no mesmo R4-G / Jornada C é a avaliação qualitativa desta saída pelo
proprietário para decidir eventual ampliação delimitada. A rodada está encerrada.

## 2026-11-18 — R4-G, credencial exclusiva do .env e rodada LIVE inconclusiva

Baseline develop 3d36600fc6ab5dad892c99692f799b330fc6585d, somente .pytest_tmp/
preexistente. O proprietário autorizou usar exclusivamente GEMINI_API_KEY do
.env raiz e confirmou especificamente o projeto dessa chave, seu Free Tier e
a elegibilidade gratuita do modelo. Evidência USER-REPORTED MANUAL CONFIRMATION,
sem inspeção direta do painel ou comprovação de faturamento pelo agente.
Essa decisão substitui a exigência anterior de alinhar a variável Windows ao .env.

gemini_lab_credentials.py ancora a leitura no .env raiz, sem interpolação ou
fallback ambiental. Recusa arquivo ausente, origem ambígua, duplicidade,
redirecionamento e alteração da identidade/conteúdo durante a seleção. Os
carregadores configured_lab e catalog_report reutilizam essa seleção. A fábrica
do laboratório revalida a origem antes de criar o cliente. A precedência global
da aplicação e os arquivos de segredos foram preservados.

O runner temporário iniciou processo filho com GOOGLE_* e GEMINI_* filtrados.
O SDK recebeu explicitamente a chave selecionada, vertexai=False,
enterprise=False e endpoint Google fixo. A igualdade entre chave selecionada
e chave efetiva do SDK foi verificada apenas em memória. O ambiente do processo
iniciador permaneceu idêntico; nenhuma variável permanente Windows foi alterada.

Doze testes distintos passaram em duas seleções offline, nove casos de seleção/
preflight e três dos carregadores/ausência do arquivo. Zero tentativas externas
inesperadas. O preflight exercitou cenário A, permit específico, guardas,
INTENT/RESULT, P3/P4/P5 sintéticas, uso único e limites de transporte.
Runtime isolado confirmado Python 3.14.0, SQLite 3.54.1, google-genai 2.34.0.
Quatro arquivos Python compilados e git diff --check aprovado. Ruff e mypy
indisponíveis no runtime, sem instalação adicional. A credencial selecionada
foi comparada em memória ao diff/código, sem ocorrência ou exposição.

Rodada manual r4g-a-dotenv-20261118-01, separada dos testes. Um GET autenticado
encontrou models/gemini-3.5-flash-lite com generateContent. Um POST de geração
foi enviado exclusivamente com o contexto certificado A e recebeu HTTP 503,
PROVIDER_OVERLOADED. Zero retries/fallback. Corpo 5196 bytes, mais reserva de
256 bytes, dentro do limite conservador de entrada. Timeout SDK 20 segundos,
deadline 30 segundos e saída máxima 2048 tokens mantidos. Latência de geração
observada 7590 ms; duração total do runner filho 16.152 segundos. Tokens,
raciocínio e custo medido ficaram indisponíveis. A condição gratuita deriva
da confirmação específica do proprietário, sem inferência de faturamento pelo GET.

Nenhuma explicação foi recebida/publicada. Validação factual e utilidade real
ficaram sem avaliação. Permit consumido, INTENT confirmado e RESULT FAILED
confirmado, com zero INTENTs pendentes. P5 VERIFIED antes/depois, reabertura
verificada e contexto financeiro certificado inalterado. Estado da rodada
LIVE EXECUTADO / INCONCLUSIVO POR HTTP 503. A autorização de uma geração desta
rodada foi utilizada. Outra tentativa depende de autorização específica.

As quatro raízes descartáveis próprias foram verificadas por descriptor,
identidade física e hash do marcador antes da remoção, após encerramento dos
processos/conexões. Nenhuma raiz própria ficou pendente por incerteza. A venv
laboratorial preexistente foi preservada.

R4-G inteira e R4-F operacional mantêm seus gates. Perfil C permanece sem
provisionamento. R7, Portfolio Intelligence, Engines, Health/Pierre, bancos
financeiros, ACLs operacionais, .pytest_tmp/ e as 29 raízes antigas preservados.
Próxima decisão no mesmo R4-G / Jornada C é autorizar ou encerrar uma nova
rodada sintética delimitada diante da indisponibilidade transitória do provedor.

## 2026-11-18 — R4-G, confirmação da conta recebida e conflito de credenciais

Baseline develop 5f59a591c48d25065be6a55c5609feabc0022eaf, somente .pytest_tmp/
preexistente. O proprietário confirmou expressamente no diálogo que verificou
no AI Studio a correspondência da chave ao projeto Free Tier e a elegibilidade
gratuita de Gemini 3.5 Flash-Lite. Evidência USER-REPORTED MANUAL CONFIRMATION,
sem inspeção direta do painel pelo agente. Isso atende à atestação declarativa
do contrato laboratorial existente, incorporável em memória ao permit.

Foi preparada a mínima composição LIVE sintética delimitada, reutilizando binding
canônico, journal de uso único, consumidor, guards e auditoria/P5. O transporte
fixa host/HTTPS/endpoints, até dois GETs de catálogo, um POST de geração e envelope
integral de entrada limitado a 8192 bytes com reserva de 256 bytes. SDK sem retry,
timeout de 20 segundos, limite de saída de 2048 tokens e deadline de aplicação
de 30 segundos conservam os mecanismos existentes. Nenhuma allowlist operacional,
Engine ou validador factual foi alterado. Contrato em AI_AND_LLM.md.

Uma única verificação offline direcionada passou, test_planning_live_preflight.py,
em 7.32 segundos, com transporte de base simulado e chave fictícia. Exerceu o perfil
delimitado, resultado APPROVED / factual VALIDATED, INTENT/RESULT e P5 sintética,
além de bloquear segundo POST, terceiro GET e host divergente. Corpo de geração
5189 bytes, dentro do orçamento. Zero tentativas externas inesperadas. Essas
operações simuladas não contam como chamadas autenticadas reais nem faturamento.

O runner manual real foi interrompido na seleção da credencial, antes de criar
permit, cliente SDK, contexto ou INTENT reais da rodada. Diagnóstico sanitizado
confirmou checkout correto, .env raiz presente, chave presente no .env e na
variável herdada GEMINI_API_KEY, com valores divergentes. O carregador aprovado
configured_lab já recusa essa divergência. As fontes foram preservadas.
GETs autenticados reais 0, POSTs reais 0. Nenhuma retentativa remota ocorreu.
Não houve resposta, tokens/latência de geração, avaliação factual ou qualitativa
real, nem eventos/checkpoints novos fora da verificação sintética offline.

Estado PILOTO LIVE NÃO EXECUTADO / DIVERGÊNCIA ENTRE FONTES DE CREDENCIAL.
O requisito seguinte é alinhar as duas fontes à credencial conferida pelo
proprietário, no ambiente privado. A confirmação da conta permanece atribuída
ao proprietário, sem presumir qual das duas chaves foi conferida. Nenhum segredo
foi impresso, copiado para fixture ou versionado. Perfil C operacional, R4-F,
R7 e Portfolio Intelligence permanecem bloqueados. Bancos financeiros, Health/
Pierre, certificados, ACLs operacionais e as 29 raízes antigas foram preservados.
As duas raízes próprias, uma do preflight e outra reservada à rodada manual,
foram comprovadas por manifesto, descriptor, identidade e hash do marcador,
e removidas. O marcador de início da rodada remota não chegou a ser criado.
Runner temporário removido, processos encerrados e venv preexistente preservada.

## 2026-11-18 — R4-G, piloto LIVE A interrompido no preflight

Rodada r4g-a-20261118-preflight-01, baseline develop
12df6da30c5de8741f68f480ec8408bb36d65867, somente .pytest_tmp/ preexistente.
O proprietário autorizou até dois GETs autenticados de catálogo e um POST de
geração para A, exclusivamente sintético, custo máximo USD 0.00, sem retry.

Uma verificação local read-only confirmou identidade/lock da venv laboratorial,
Python 3.14.0, SQLite 3.54.1 e google-genai 2.34.0. O mecanismo aprovado contém
uma credencial configurada, sem impressão ou divulgação. Contudo,
PLANNING_GEMINI_LAB_PRIVATE_FILE está ausente no ambiente e na configuração
dotenv aprovada, e seu default é None. Assim não existe confirmação privada
configurada e vigente de correspondência chave/projeto, modalidade gratuita,
faturamento inalterado e elegibilidade gratuita do modelo para esta rodada.

A documentação pública foi consultada para modelo/preços/termos/monitoramento.
Ela confirma suporte documentado, mas não o enquadramento da conta autenticada.
A regra de custo zero impediu avançar. GETs autenticados de catálogo 0, POSTs de
geração 0, contexto financeiro transmitido nenhum. Acesso autenticado e métricas
reais de tokens/latência não foram verificados. Nenhum permit LIVE foi emitido
ou consumido, sem INTENT/RESULT ou checkpoint novos. Fixture/fingerprint e P5
não foram novamente exercitados após esse bloqueio. Não foram executados testes.

Estado PILOTO LIVE NÃO EXECUTADO / GRATUIDADE DA CONTA NÃO COMPROVADA.
O próximo requisito é a confirmação específica e vigente do projeto da chave e
de sua elegibilidade gratuita no mecanismo privado existente. Nenhuma alteração
de harness, perfil LIVE, segredo, banco, ACL, Engine, Health/Pierre ou infraestrutura
foi realizada. Nenhum temporário foi criado ou removido. .pytest_tmp/, a venv e
as 29 raízes antigas permanecem preservados. R4-G inteira, R4-F operacional,
Perfil C, R7 e Portfolio Intelligence conservam seus gates.

## 2026-11-18 — R4-G, permit laboratorial do cenário A validado

Baseline develop bf3d9839c471fb07d3bc0dbb6f25b057da6de470, somente .pytest_tmp/
preexistente. O proprietário autorizou vinculação de permit, testes e dry-run
simulado. A causa era o guard Gemini de fixture fixa e a ausência de binding
certificado no permit em memória. O journal durável de uso único já existia.

Somente gemini_provider.py recebeu alteração funcional. GeminiFreeTierLabPermit
ganhou perfil sintético imutável com fingerprint canônico do contexto/fontes,
scope, consentimento, schema, validade e journal. O adapter exige correspondência
ao contexto efetivo e consome GeminiPlanningLab._claim antes do SDK, após INTENT
durável e P5 verificada. A validação factual e os Engines permaneceram intactos.
O contrato detalhado e os limites estão em AI_AND_LLM.md.

O dry-run de A preservou 50000.00 BRL iniciais, 1000.00 mensais, 12 meses, data-base
2026-11-02, retorno nominal zero, resultado certificado 62000.00 e as duas fontes.
Publicou APPROVED / factual VALIDATED, com INTENT/RESULT, HMAC, P5 VERIFIED e
reabertura. A tentativa com modelo incompatível foi recusada sem nova geração.

23 casos distintos passaram, nove novos e 14 regressões diretamente afetadas.
Os oito testes novos iniciais tiveram seis aprovações e duas falhas de construção
dos casos negativos, porque os DTOs já recusavam consentimento negado e fonte
incompatível. Corrigidas as expectativas, a seleção passou com 22 casos, seguida
de um teste adicional aprovado de substituição do journal. Nenhum guard foi
reduzido. Recusas cobrem contexto, identidade, consentimento, fontes/proveniência,
fingerprint, finalidade, provedor/modelo, validade, limites, corrupção após binding,
permit ausente/inválido, LIVE, concorrência, reemissão e falhas de auditoria/P5.
Zero tentativas externas inesperadas em todos os runs.

A venv anterior foi verificada por identidade/lock e reutilizada, sem instalação
ou mudança operacional. Python 3.14.0, SQLite 3.54.1 e google-genai 2.34.0.
Apenas fixtures Windows temporárias com ACLs próprias foram usadas. Perfil C
permanece não provisionado. A composição é portável, sem backend Linux validado
nesta execução. .pytest_tmp/ e as 29 raízes antigas foram preservados.
As três raízes de testes foram comprovadas por manifesto, descriptor, identidade
e hash do marcador antes da remoção. Runner e manifestos próprios removidos,
processos encerrados e venv preexistente preservada. Compilação dos três arquivos
Python, inspeção do diff/segredos e git diff --check passaram. Ruff/mypy estavam
indisponíveis, sem instalações.

Estado PERMIT LABORATORIAL A VALIDADO / SIMULATION ONLY. A próxima decisão
pertence a R4-G / Jornada C, autorização específica da geração LIVE sintética,
incluindo ativação de seu perfil e condições de conta/modelo/custo/dados.
O permit desta execução é recusado em LIVE. R4-G inteira não está concluída.
R4-F operacional, R7 e Portfolio Intelligence continuam bloqueados. Nenhuma
credencial real, permit operacional, dado financeiro pessoal, banco operacional,
Engine, Health/Pierre, certificado, serviço ou ACL real foi acessado ou alterado.

## 2026-11-18 — R4-G, Gemini simulado com Planning certificado e P5

Baseline develop 136b6bc3888cb6b1d803521098078dfc33ec0d26, somente .pytest_tmp/
preexistente. O proprietário autorizou reconciliar as três incompatibilidades
da preparação anterior no mesmo R4-G / Jornada C. O contrato vigente do recorte
TSK-R6-AI-PLANNING-01 foi atualizado pontualmente em AI_AND_LLM.md.

ExplainCertifiedPlanningScenario admite a factory explícita Gemini offline,
com transporte MockTransport verificado, consentimento, recibo sintético e P5.
GeminiAIProvider vincula contexto/schema/fontes/request certificado, sem os valores
fixos antigos. IsolatedAIRuntime conserva o fluxo existente de guard, INTENT,
P5, SDK, validação, RESULT e publicação. O validador factual agora aceita resumo
em linguagem finita derivada dos fatos e permutação das premissas/limitações,
mantendo comparação exata do snapshot e recusa de prosa adicional.

synthetic-planning-A mantém data 2026-11-02, 12 meses, BRL, 50000.00 iniciais,
1000.00 mensais, retorno nominal 0.00 e resultado certificado 62000.00.
As três paráfrases solicitadas foram APPROVED / factual VALIDATED, com fontes
synthetic.planning.inputs e planning.forward-projection, INTENT/RESULT confirmados,
P5 VERIFIED e reabertura verificada. A prosa de 63000.00 foi recusada por
OUTPUT_SOURCE_INVALID, sem publicação e com RESULT FAILED.

132 casos distintos foram aprovados em seleções direcionadas, 37 de integração
Gemini/P5, 43 Gemini anteriores, 36 Planning/Fake, 15 de prontidão e um dry-run
Fake/P5 anterior. A seleção ampliada inicialmente teve 94 aprovações, dois testes
falhos e 34 erros de setup. Todos os 36 bloqueios vinham da fixture antiga de
test_certified_planning_explanation.py, sem DACL privada exigida no Windows.
Somente a factory de teste foi ajustada, aplicando a fixture_dacl existente ao
tmp_path e subdiretório próprios antes de criar a configuração sintética.
Os 36 passaram na repetição, e dois testes finais de segurança também passaram.
Não houve falha funcional remanescente ou redução da custódia P1/P2.

Recusas exercitadas incluem identidade/consentimento, contexto manual, transporte
substituído, P5 ausente/antiga/chave incompatível, rollback íntegro, capacidade,
INTENT/RESULT, prazo, timeout, cancelamento, replay, schema, tokens, números,
fontes, datas, base real/nominal, garantia, conselho e afirmação adicional.
O gate factual obrigatório também recusou a saída quando o callback da aplicação
foi substituído por um callback permissivo. Rótulo malicioso da fonte foi removido
antes do SDK. Todos os runs reportaram zero tentativas de rede inesperadas.

Foi reutilizada a venv isolada anterior, com identidade e lock verificados,
Python 3.14.0, SQLite 3.54.1 e google-genai 2.34.0. Sem instalação ou alteração
do runtime principal. Compilação Python e diff --check passaram. Ruff/mypy
indisponíveis. Apenas fixtures nativas Windows descartáveis foram provisionadas.
A independência P5 foi sintética, em processo separado sob o mesmo SID.
Linux e custódia operacional independente não foram validados nesta execução.
As quatro raízes de pytest foram verificadas por manifesto, descriptor, identidade
e hash do marcador antes da remoção. Runner e manifestos exclusivos também foram
removidos. Processos de teste encerrados. A venv anterior foi preservada, assim
como .pytest_tmp/ e as 29 raízes antigas, sem acesso a estas últimas.

Este recorte está COMPOSIÇÃO GEMINI SIMULADA VALIDADA. R4-G inteira continua
NOT COMPLETE. O caminho LIVE de A ainda requer autorização própria e vinculação
ao permit laboratorial existente, que conserva a fixture compacta anterior.
Isso não exige ampliar P5. Nenhum provedor real, permit operacional, dado pessoal,
Engine, financeiro operacional, Health/Pierre, certificado ou ACL real foi usado
ou alterado. Perfil C operacional, R4-F, R7 e Portfolio Intelligence mantêm gates.

## 2026-11-17 — R4-G, preparação Gemini parcial e Perfil C aprovado

Baseline develop 3a1697d77276fabf559aa5265a26ca11855e5c39, somente .pytest_tmp/
preexistente. O proprietário aprovou Perfil C como alvo arquitetural, registrado
no adendo ADR-030, e preparação offline R4-G. O mecanismo operacional O1–O5
permanece pendente. Não houve autorização LIVE ou provisionamento.

google-genai==2.34.0, conforme requirements.txt, foi instalado somente em venv
temporária exclusiva. Python 3.14.0, SQLite 3.54.1, importação do SDK e pip check
passaram. O runtime principal permaneceu intacto. A venv, lock e runner offline
foram conservados sob TEMP/finanalytics-r4g-gemini-9020138eb3344ccf998eb0f93959a3e1,
com owner.json exclusivo, identidade física e lock de dependências registrados.
As duas raízes de testes foram verificadas por descriptor, identidade e hash do
marcador, e removidas. Processos de teste encerrados, sem serviços iniciados.
Compilação Python, pip check e git diff --check passaram. Ruff/mypy indisponíveis.
Procedimento, candidato e proposta de limites estão em AI_AND_LLM.md.

Foram validados 59 casos distintos, 43 regressões Gemini, 15 testes novos de
prontidão e um dry-run certificado Fake/P5. A primeira seleção teve 57 aprovações
e dois erros de setup causados por colisão entre parâmetro e fixture. Após renomear
o parâmetro guard_boundary, os dois casos passaram. Nenhum guard foi alterado.
O plugin gemini_mock_isolation reportou zero tentativas externas inesperadas.
O SDK real foi exercitado sobre httpx.MockTransport, sem acesso à API Gemini.

A preparação integral está bloqueada por incompatibilidades demonstradas.
ExplainCertifiedPlanningScenario aceita somente DeterministicFakeAIProvider.
IsolatedAIRuntime com P5 também recusa Gemini, inclusive o adapter simulado.
GeminiAIProvider aceita exclusivamente a fixture compacta anterior de 120 meses
e 170000.00 BRL. O alvo certified synthetic-planning-A tem 12 meses e 62000.00 BRL.
PlanningExplanationFactualValidator exige igualdade da representação inteira,
incluindo prosa, e rejeita uma paráfrase fiel. Os novos testes preservam e tornam
observáveis essas fronteiras. Não houve composição Gemini + cenário A + P5.

O dry-run Fake/P5 de A foi aprovado, com resultado certificado, fontes, limitações,
INTENT/RESULT, reabertura e referência sintética. Separadamente, o adapter Gemini
simulado passou com seu contrato compacto e auditoria durável anterior, sem P5.
Isso não avalia qualidade linguística, disponibilidade da conta ou modelo remoto.
O candidato único é models/gemini-3.5-flash-lite, sujeito à revalidação futura.

A próxima ação mínima é reconciliar esses contratos existentes para uma única
explicação A via SDK simulado, com preservação e validação factual que comporte
paráfrases, mediante escopo próprio. A autorização LIVE continua posterior.
R4-G permanece PREPARAÇÃO PARCIAL / NOT COMPLETE. R4-F operacional, R7 e 10.5-B
conservam seus gates. Engines, dados financeiros, credenciais, certificados,
ACLs operacionais, Health/Pierre e as 29 raízes antigas foram preservados.

## 2026-11-17 — R4-F, perfil mínimo de confiança P5 proposto

Baseline develop 155096126e096c7e44b7639f595114dc55f5055d, somente .pytest_tmp
preexistente. O proprietário autorizou modelo de ameaça, comparação dos perfis
A/B/C e validação sintética proporcional. A tarefa permanece em R4-F / Jornada C.
SECURITY_AND_GOVERNANCE.md contém ameaças/risco, AI_AND_LLM.md os perfis e o
contrato de referência. C foi recomendado como alvo compatível com a garantia
P5 vigente para uso pessoal, sem escolher tecnologia ou aprovar operação.
B requer aceitação de risco explícita e reconciliação antes de reduzir a garantia.

Inspeção confirmou ReferencePort, âncora do owner, Ed25519, monotonicidade,
PREPARED, diagnóstico, backup e runtime existentes. Foi acrescentado somente um
teste de checkpoint antigo assinado em test_planning_explanation_preservation.py.
Após INTENT/RESULT nas posições 1/2, apresentar o checkpoint válido da posição 0
produz INCOMPLETE e recusa outro dispatch. Autenticidade e atualidade conservam
significados distintos. Código de produção e contratos de proteção foram preservados.

12 testes passaram nesta execução, um novo e 11 regressões selecionadas. Cobrem
explicação Fake guardada, referência ausente/adulterada/chave incompatível/formato
desconhecido, rollback de banco íntegro/cache, rollback de arquivos da autoridade
com âncora viva preservada, reabertura com âncora correta, falha após commit,
canal inconclusivo e falha de RESULT sem replay. Zero tentativas de rede inesperadas.
Python 3.14.0 e SQLite 3.54.1 confirmados. Compilação Python e diff --check passaram.
Ruff/mypy indisponíveis, sem instalações. Somente fixtures Windows descartáveis,
com processos/chaves sintéticos e ACLs próprias, foram usadas fora do sandbox.
Os processos de teste foram encerrados. A única raiz criada nesta execução foi
comprovada por manifesto, identidade e hash do marcador antes da remoção. Runner
temporário removido. .pytest_tmp, arquivos preexistentes e as 29 raízes antigas
foram preservados.

Esses testes não executam reinicialização física, ataque de administrador ou
processo hostil com o mesmo SID. C não tem custódia/transporte operacional
validado. Atualidade depende de uma âncora confiável preservada e canal atual.
Assinatura válida não revela substituição conjunta de todos os domínios de confiança.
Jornada C mantém a validação Fake anterior. R4-F operacional, R7 e 10.5-B conservam
os gates, O1–O5 propostas e nenhuma política de risco aprovada implicitamente.

Foi confirmado um caminho de laboratório separado em R4-E/R6-AI-PLANNING-03 e
R4-G. Ele usa fixture fixa, guards e auditoria durável anterior, sem composição
P5, e tem autorizações próprias. A referência operacional C continua sendo gate
do consumidor P5 com dados pessoais. A próxima avaliação sintética real pode
ser proposta nesse laboratório, com escopo/modelo/orçamento próprios, preservando
a fila e o bloqueio operacional. Nenhum LIVE foi autorizado ou executado aqui.
O SDK declarado google-genai==2.34.0 está ausente no runtime aprovado, conforme
metadados e localização de módulo. Isso exige preparação laboratorial autorizada
para um futuro piloto Gemini. Nenhuma instalação foi realizada.
Credenciais, permits operacionais, dados financeiros, Engines, Health/Pierre,
certificados, configuração e ACLs operacionais foram preservados. Sem push/deploy.

## 2026-11-17 — R4-F / Jornada C, explicação sintética Planning validada

Baseline develop 5956a37bbe6ca5cc1a6c48dcf02b661ea64b59b5, somente .pytest_tmp
preexistente. O proprietário autorizou uma composição read-only Fake de resultado
certificado sintético. A inspeção confirmou o consumidor existente
ExplainCertifiedPlanningScenario e suas dez etapas funcionais, já implementadas
e testadas no perfil anterior. A lacuna foi a integração do consumidor com a
auditoria P3/P4/P5. Nenhum serviço duplicado ou identificador oficial foi criado.
O incremento permanece em R4-F / Jornada C, reutilizando o contrato de explicação
TSK-R6-AI-PLANNING-01. O exemplo completo fica no documento canônico AI_AND_LLM.md.

Foi adicionado somente test_planning_explanation_preservation.py, compondo
certificador, Engine, representação fechada, serviço explicativo, guards, runtime
Fake, sink e fixtures existentes. Código de produção, APIs, UI, Engines, R6 e
contratos P1–P5 foram preservados. A fonte project_synthetic emite o recibo opaco
após executar o Engine. Durante a explicação, recálculo é explicitamente recusado.

O caso synthetic-planning-A conserva valores/escala, moeda, horizonte, referência,
base nominal, premissas, fontes e limitações. INTENT foi confirmado antes do único
dispatch Fake. RESULT confirmado, HMAC, reabertura e referência P5 verificada
precederam a publicação. SQL de escrita foi limitado ao append de events/header
no banco descartável de auditoria. Texto explicativo e valores financeiros não
foram persistidos nesse banco. Nenhuma sessão financeira foi aberta.

25 testes passaram, 22 da nova integração e três regressões P5 diretamente
utilizadas. Recusas cobrem identidade/recibo, finalidade, privacidade, fonte,
provider, INTENT/RESULT, auditoria indisponível, capacidade, referência ausente,
checkpoint adulterado/chave incompatível, rollback íntegro com e sem troca do
cache local, cancelamento, prazo e resposta Fake inválida. Falha após tentativa
preserva INTENT sem fabricar RESULT ou sucesso. Uma nova execução é recusada,
sem replay. Regressões P5 cobriram autoridade separada, falha após commit e perda
de resposta de confirmação. Zero falhas finais e zero tentativas de rede inesperadas.

Python 3.14.0 / SQLite 3.54.1 confirmados. Compilação Python e diff --check passaram.
Ruff/mypy indisponíveis, sem instalações. As fixtures Windows foram executadas
fora do sandbox com ACLs exclusivamente temporárias próprias. Autoridade, processos,
chaves e armazenamento são sintéticos. O mesmo SID limita a separação de confiança.
O perfil operacional e O1–O5 conservam suas decisões pendentes.
Os processos de referência foram encerrados pelo teardown existente. As duas
raízes desta execução foram comprovadas por manifesto, identidade e hash do
marcador antes da remoção. Runner temporário removido. .pytest_tmp, arquivos
preexistentes e as 29 raízes antigas permaneceram intocados.

R4-F operacional, R7 e Portfolio Intelligence permanecem bloqueados. Nenhum LIVE,
permit operacional, acesso financeiro real, certificado, ACL operacional, serviço
instalado, migração, backup real, Health/Pierre ou Engine foi alterado. Sem push
ou deploy. A próxima dependência oficial permanece a composição operacional de
R4-F, começando pela aprovação de uma referência P5 confiável para esse consumidor.

## 2026-11-17 — R4-F, fronteira portável de capacidade validada

Baseline develop c9ac44d63571fc61e580d3e60481451b8b7afb02, somente .pytest_tmp
preexistente. O proprietário autorizou o primeiro desacoplamento de P4 no item
R4-F / Jornada C, preservando P1–P5 e operação bloqueada. O perfil mínimo
mono-usuário/local continua proposto em AI_AND_LLM.md. O1–O5 não foram aprovadas.

audit_capacity.py conserva classificação, política, retenção e admissão sobre
StorageObservation imutável. assess não executa I/O nem importa APIs Windows.
windows_audit_capacity.py recebe a coleta nativa existente, com os mesmos handles,
lease/mutex P3, journal e verificações. measure mantém sua assinatura e chamadores.
AIAuditSink e ReferencePort foram reutilizados sem alteração. Ausência/falha do
observador impede operação. Dados inconclusivos ou páginas SQLite inválidas são
recusados. HMAC, Ed25519, INTENT/RESULT, reserva, DELETE/FULL/BEGIN IMMEDIATE,
retenção de 24 meses, 1 GiB e alerta de 80% conservam os contratos aprovados.

41 testes finais passaram, sendo 16 da política sintética portável, 15 casos P4
de integração/medição, um P3, oito CF e um F1. Incluem journal transitório real,
reabertura, concorrência com threads e processos, falhas de persistência,
observador ausente/não suportado e zero dispatch Fake diante de falha obrigatória.
Um subprocesso importou/avaliou a política com módulos nativos bloqueados e I/O
proibido. Essa evidência foi produzida no Windows, sem execução real em Linux.
O plugin de isolamento registrou zero tentativas de rede inesperadas.

O primeiro lote no sandbox passou 24 casos e recusou a preparação de 16 fixtures
e um caso F1 por custódia não verificável. A repetição nativa fora do sandbox
passou os 41, mantendo os guards e sem mudança no código de custódia. Python
3.14.0 e SQLite 3.54.1 foram confirmados. Compilação dos quatro arquivos Python
e diff --check passaram. Ruff/mypy indisponíveis, sem instalação de ferramentas.
As duas raízes próprias foram comprovadas pelos manifestos, identidade e hash
do marcador e removidas no contexto que as criou. Runner temporário removido.
.pytest_tmp e as 29 raízes antigas foram preservados.

P3, custódia e evidências/backup P5 ainda requerem adaptações próprias para Linux.
Nenhum adaptador Linux operacional foi criado. O controle continua uma admissão
conservadora, sem quota física ou proteção absoluta contra outros escritores.
R4-F operacional, R7 e Portfolio Intelligence permanecem bloqueados. Docker 10.11
mantém seu lugar. Nenhum serviço, provedor LIVE, permit operacional, raiz real,
ACL operacional, banco financeiro, Engine, Health/Pierre ou certificado foi alterado.
O próximo recorte oficial recomendado está em IMPLEMENTATION_ROADMAP.md.

## 2026-11-16 — diagnóstico e validação do inicializador Windows

Baseline develop 78c3ede68eecfd9f06f82216536d5a0c519fc1c4, somente .pytest_tmp
preexistente. A .venv preservada carrega Python 3.14.0 e SQLite 3.50.4, tanto no
módulo como na conexão em memória. pyvenv.cfg aponta para a base Python314 da
instalação do usuário. O runtime aprovado separado carrega 3.54.1 nos dois testes.
A recusa do override era correta conforme a atualização coordenada de 11/11.
O defeito do launcher era o diagnóstico genérico, que ocultava a versão detectada
e reunia falhas de execução e incompatibilidade numa única mensagem.

start_dev.ps1 conserva a exigência exata 3.54.1 e o runtime padrão aprovado sob
LOCALAPPDATA. Resolve o executável explicitamente selecionado, separa stdout,
stderr e exit code, consulta SQLite em memória e verifica a identidade retornada.
Falhas de execução, importação, consulta, formato e versão impedem a inicialização.
PreflightOnly permite validar sem iniciar serviços. O mesmo executável validado
é passado ao backend. README documenta seleção, inspeção e correção do override.
A .venv, sua base, DLLs, dependências e configurações persistentes foram preservadas.

17 testes direcionados passaram em Windows PowerShell 5.1, com executável de
fixture em caminho com espaços, fallback recusado, seleção padrão, saídas inválidas,
stderr, falhas de importação/processo/consulta, identidade, porta ocupada e captura
do comando de backend. A política de execução foi ajustada somente no processo
de teste com ExecutionPolicy Bypass. Nenhuma política persistente foi alterada.
O preflight real recusou .venv/3.50.4 com exit 1 e aprovou o runtime 3.54.1 com exit 0.

Smoke final executou o launcher com o comando npm real e configuração Python
sintética antes dos imports, desabilitando leitura do .env e aceitando somente
SQLite em memória. Transportes externos foram bloqueados no Python/Node.
Backend 8080/openapi.json e frontend 3000/login responderam HTTP 200. Sem migrations,
fontes financeiras operacionais ou provedores. Árvores criadas no teste foram
encerradas e TCP 3000/8080 recusado ao final. O primeiro wrapper falhou antes da
subida do frontend, e o sandbox negou seu taskkill. A árvore própria foi encerrada
com autorização de execução e o harness corrigido. O smoke final passou completo.
As três raízes pytest próprias foram verificadas pelos manifestos, identidade e
hash do marcador antes da remoção. O runner e os artefatos temporários exclusivos
também foram removidos. .pytest_tmp e as 29 raízes antigas foram preservados.
Compilação do teste Python, parsing PowerShell e git diff --check passaram.

As regressões da Jornada B não foram repetidas. A aceitação expressa está
registrada abaixo. R6 permanece aberta e R4-F, R7 e Portfolio Intelligence
conservam seus gates. Engines, Health/Pierre, certificados e bancos preservados.

## 2026-11-16 — R6 / Jornada B, prévia patrimonial MyProfit entregue

**R6 / JORNADA B — PRÉVIA PATRIMONIAL MYPROFIT — ACEITA PELO PROPRIETÁRIO EM 16/11/2026.**
A aceitação foi expressamente informada nesta conversa, sobre a entrega
78c3ede68eecfd9f06f82216536d5a0c519fc1c4. Não houve nova inspeção visual nesta
execução de registro. A aceitação se limita ao incremento da prévia.

O proprietário autorizou a repriorização limitada deste consumidor sobre develop
07236fb25a079dc390a2e5f59b2ff93abb209fb3. O baseline tinha somente .pytest_tmp
preexistente, preservado. O contrato funcional está na extensão R6 de
PLANNING_UX_CONTRACT.md. Nenhum identificador oficial novo foi criado.

GET /api/v1/planning/portfolio-source-preview reutiliza o resolver ADR-023 com
usuário autenticado e as_of_date. Retorna patrimônio de investimentos, BRL,
competência e proveniência técnica mínima, sem IDs de conta/run. Os códigos
tipados distinguem ausência de dados, cutoff, indisponibilidade, autorização e
falha de leitura. As classes de erro e os POSTs anteriores mantêm compatibilidade.
Não havia API existente que entregasse essa prévia sem executar um cálculo ou
ampliar a fonte. O endpoint novo evita chamar as APIs float de Investments.

ProjectionSession recebe hook e painel locais. A consulta começa somente na
origem MyProfit, segue a data-base do formulário e aceita atualização expressa.
Troca de fonte/data aborta e invalida a leitura. Usuário/token recriam a sessão.
Nenhum valor é persistido no navegador. Fonte manual e Goal mantêm os campos.
O cálculo preserva o seletor somente com source e resolve o patrimônio novamente.
Mudança de valor/competência/versão/data gera aviso no resultado. Falha na
revalidação remove a prévia disponível, sem GET ou cálculo automático adicional.
Zero é apresentado como valor. Precisão fora do formatter centesimal é recusada
visualmente, sem arredondar o payload exato ou substituí-lo por zero.

Validação final desta execução

- 68 testes backend passaram, incluindo 15 novos casos HTTP com SQLite sintético
  e regressões do resolver, API de fontes, cálculos e integração Planning.
- 127 testes frontend passaram em oito arquivos, incluindo 14 casos da prévia,
  cliente HTTP, precisão, formulário e regressões Planning → FIRE.
- Playwright passou em 798×676 e 390×844, também no build final de produção.
  Cada viewport executou quatro GETs de prévia e um POST explícito de projeção,
  contado no backend descartável. Seleção/consulta/troca não calcularam.
  Disponível, sem dados, troca de origem e aviso após mudança do snapshot passaram.
  Sem overflow horizontal ou requisições externas. Somente patrimônio fictício.
- TypeScript, ESLint direcionado, build Next de 38 rotas, compilação de oito
  arquivos Python, node --check do E2E e git diff --check passaram. Ruff/mypy
  estavam ausentes. Python 3.14.0 e SQLite 3.54.1 foram confirmados no runtime.

A seleção ampliada identificou duas listas OpenAPI desatualizadas. Foram
reconciliadas a nova GET e duas rotas Health já existentes no baseline, mantendo
a distinção entre POSTs autenticados Planning e login dedicado. Nenhum handler
Health foi alterado ou exercitado. O seletor acessível do E2E foi corrigido após
o primeiro timeout. As execuções finais passaram. Avisos existentes incluem
depreciações TestClient/AnyIO/Pydantic/dateutil e dimensões Recharts no prerender.

Capturas sintéticas foram inspecionadas pelo agente e exportadas como evidência
local fora do Git. A aceitação então pendente foi concedida conforme registro acima. Serviços
temporários 3006/8092 encerrados e conexões TCP recusadas. Seis raízes desta
execução foram verificadas por descritor, identidade e hash de marcador, depois
removidas. Runner e credenciais sintéticas temporárias também foram removidos.
As 29 raízes antigas e .pytest_tmp permaneceram intocados.

Engines, contratos financeiros, dados operacionais, importadores, Health/Pierre,
FIRE e R4-C/F foram preservados. Zero LIVE ou permits operacionais. R6 inteira
continua aberta. R4-F operacional permanece suspensa/bloqueada. A fila retorna
aos pré-requisitos oficiais R4-F, com escopo portável mínimo sujeito a autorização.
R7 e Portfolio Intelligence conservam os gates. Sem push ou deploy.

## 2026-11-16 — reconciliação de roadmap e portabilidade

Inspeção documental e pontual de código sobre develop em
dd5ff1fb6a1888fccebccf6ccac9d76ac237fdea, com somente .pytest_tmp preexistente.
Esta revisão não executou testes ou serviços, nem acessou dados financeiros ou
raízes temporárias antigas. As evidências de testes abaixo permanecem históricas.

Checkpoints locais existentes foram confirmados no Git

- dcd26dac0308eabdf1fde2555275ab588a803b92 implementa custódia Windows P1/P2.
- 24bdb17e0bdaba203acbf928be81330580ce5b2f encerra as regressões mockadas SDK.
- 99536d2a5bcd97e65135c2c54ec48bd035669770 implementa P3 em isolamento.
- f7c870c6b2c41f59e828b2b4dbee9a5a9a192cab implementa P4 em isolamento.
- dd5ff1fb6a1888fccebccf6ccac9d76ac237fdea implementa P5 em isolamento.
- 04da39a05fc891c3dc3f56eadc954a00f878c4f3 registra aceitação manual sintética
  de Planning → FIRE, implementada em 6bd4c9363a198dc8beb66e744ecb75f14acc658b.

R4-C está encerrada no escopo original. R4-F e sua composição operacional
continuam parciais. P1–P5 são detalhamentos autorizados dos pré-requisitos R4-F.
O1–O5 continuam propostas. Não houve aprovação de serviço Windows dedicado,
DPAPI, named pipe, novos orçamentos ou política operacional de backups.

MASTER_PLAN/ARCHITECTURE reconciliam estados antigos dos adapters e o uso atual
mono-usuário/local. AI_AND_LLM registra as dependências Windows concretas e a
lacuna de substituição por backend Linux. INFRASTRUCTURE distingue propostas
históricas de implementação, com Docker ainda previsto para 10.11. A fila única
foi atualizada em seus estados factuais. A ordem aprovada permanece preservada.
Uma eventual prioridade determinística R6 antes de R4-F exige nova decisão
delimitada. R7 e Portfolio Intelligence mantêm os gates.

## 2026-11-16 — R4-F / P5 validada em isolamento

Autorização do proprietário implementada sobre develop em
f7c870c6b2c41f59e828b2b4dbee9a5a9a192cab. Baseline tinha somente .pytest_tmp
preexistente não versionado, preservado. AI_AND_LLM.md é o proprietário do
contrato P5. O sink e runtime existentes recebem composição preservation=
explícita, com P3/P4 e Fake. R4-C, HMAC, schema e regras P1/P2/P3/P4 foram mantidos.
O conjunto de objetos do schema P4 foi extraído como constante compartilhada
para permitir validação fechada também no backup.

Seleção principal passou 53 casos, com mais três casos adicionais focados.
São 56 casos distintos aprovados, com 40 P5, três P4, um P3, quatro F1
e oito CF. Dois casos já contados foram reforçados e passaram novamente para
chave pública ausente e substituição por outro SQLite íntegro. O primeiro lote
identificou erro P3 atravessando a fronteira pública de restauração. A API P5
foi ajustada para emitir EvidenceUnavailable sanitizado, preservando P3.
Os casos adicionais recusaram journal remanescente em backup e reutilização de
canal sintético após resposta incerta, impedindo tratar resposta antiga como fresca,
e comprovaram nativamente a recusa de junction na fronteira de evidências P5.

Foi comprovado rollback de banco antigo íntegro, inclusive com troca do cache
local, diante da referência independente mais recente. Um fork HMAC válido e
uma referência autenticada com key_id incompatível foram recusados. Rollback
dos arquivos da autoridade também recusou continuidade enquanto a âncora viva
permaneceu em outro processo. Âncora antiga/incompatível foi recusada na reabertura.
O pipe sintético restringe métodos e não entrega a chave privada ao writer.

Dois processos writer foram encerrados abruptamente antes/depois do commit.
O primeiro preservou journal e PREPARED com RECOVERY_REQUIRED, sem abrir SQLite
para repará-lo. O segundo preservou INTENT confirmado e PREPARED com INCOMPLETE.
Falhas antes do commit, entre commit/checkpoint, respostas perdidas e cache
indisponível mantiveram zero Fake dispatch. Falha após o Fake conservou a
incerteza, recusou sucesso e não repetiu a execução.

Backups reais pela API SQLite passaram schema, integrity_check, HMAC, hash de
arquivo e manifesto Ed25519. Backup antigo íntegro permaneceu histórico com
RECOVERY_REQUIRED. Cópias corrompidas, truncadas, de outro armazenamento ou sem
chave histórica foram recusadas. Recuperação ocorreu somente em nova raiz,
preservando a origem e sem promover o binding de runtime. INTENT incompleto
permaneceu incompleto na cópia.

Windows nativo exercitou SID/ACL herdados dos componentes existentes, hashes por
handle, negação de criação, hardlink, substituição de banco e concorrência de
writers e backup. Falhas de espaço, I/O e perda de resposta foram injetadas.
Os testes distinguiram a fronteira lógica de autoridade da segurança do host.
Todos os processos rodaram sob o mesmo SID. Isolamento contra administrador,
processo hostil do mesmo SID e perda física de energia permanecem sem comprovação.

Python 3.14.0, SQLite 3.54.1 e cryptography 50.0.2 já instalado. Compilação de
sete arquivos Python e diff --check passaram. Ruff/mypy ausentes, sem instalação.
Transportes externos e .env foram bloqueados pelo plugin explícito existente.
Zero tentativas inesperadas, LIVE, permits operacionais ou consulta financeira
real. As suítes históricas completas ficaram fora desta seleção proporcional.

Nove manifestos exclusivos identificaram nove raízes desta execução por descritor,
identidade física e hash do marcador. As nove raízes e o runner temporário foram
removidos após encerrar os processos e verificar ausência de reparse points.
As 29 raízes antigas e .pytest_tmp permaneceram intocadas.

O diretório operacional não foi provisionado ou inspecionado. Chaves HMAC,
certificados, ACLs reais, bancos financeiros, Engines e Health/Pierre foram
preservados. P5 está concluída em isolamento, condicionada à referência confiável
definida no contrato. Próxima decisão é a custódia operacional independente,
durabilidade/frescor da âncora, canal e chaves de assinatura. Provisionamento real,
dispatch operacional, R4-F operacional, R7 e Portfolio Intelligence mantêm os gates.

## 2026-11-16 — R4-F / P4 validada em isolamento

O proprietário aprovou 24 meses civis, 1 GiB e alerta de 80%. Implementação
sobre develop em 99536d2a5bcd97e65135c2c54ec48bd035669770, com somente .pytest_tmp
preexistente não versionado. Contrato e limites são de AI_AND_LLM.md.
audit_capacity.py e o sink existente oferecem medição NTFS, diagnóstico local e
admissão sob P3/BEGIN IMMEDIATE, incluindo reserva para RESULTs pendentes.
Configuração privada V2 representa os meses e os valores aprovados. V1 permanece
compatível, sem conversão implícita de retention_days ou aquisição automática P4.

Seleção final passou 59 casos distintos, com 39 P4, dez F1, oito CF e dois P3
diretamente afetados. Cinco casos de fronteira inteira foram conferidos novamente
após a revisão de capacidade totalmente ocupada e volume sem espaço. Dois casos
de retenção foram conferidos novamente com datas próximas ao limite datetime,
evitando overflow para eventos que ainda não completaram dois anos. Python
3.14.0 x64 e SQLite 3.54.1. Compilação dos quatro arquivos Python e diff --check
aprovados. Ruff e mypy ausentes, sem instalação adicional. Avisos LF/CRLF do Git
foram separados de falhas. As suítes históricas completas foram preservadas.

Testes nativos exercitaram EOF/AllocationSize, espaço do volume, journal real,
alerta exatamente em 80%, admissão/commit, HMAC, preservação de VERIFY_ONLY,
troca de processo, reabertura e concorrência entre duas threads e dois processos.
O orçamento sintético de 120 MiB admitiu apenas um INTENT simultâneo e preservou
a reserva após reabertura. Ele não gerou arquivo desse tamanho. O envelope de
páginas produziu SQLITE_FULL real e rollback. Falhas de tamanho/espaço consultado,
I/O e sincronização foram injetadas. Perda de capacidade após INTENT deixou a
evidência pendente, recusou sucesso e manteve ausência de replay. Um subprocesso
encerrado abruptamente após confirmação preservou a reserva derivada da cadeia.

Uma fixture inicialmente restaurou também os mocks do socketpair interno do
asyncio. O audit hook bloqueou essa tentativa local antes da conexão. A correção
limitou a restauração ao monkeypatch.context próprio. Execuções finais registraram
zero tentativas inesperadas, com .env e transportes externos desabilitados.
Zero chamadas LIVE, permits operacionais ou consultas financeiras reais.

Limpeza confirmou identidade e hash dos marcadores de nove raízes próprias,
registradas em nove manifestos exclusivos. Todas foram removidas, junto dos três
runners e bytecodes temporários. A última conferência de rotação usou chaves
aleatórias descartáveis e passou. As 29 raízes antigas e .pytest_tmp permaneceram
intocadas. Nenhum servidor operacional foi iniciado. O token Windows verificado
estava sem elevação administrativa.

Oito casos já contados na seleção foram conferidos após revisão concorrente do
diagnóstico. Um monitor pode atualizar o último snapshot informacional enquanto
outra operação falha. O erro mantém sanitização mesmo com snapshot ausente, e o
método de consulta devolve seu diagnóstico local, sem reutilizar estado de outra
operação. Admissão continua baseada na medição local dentro do mutex.

P4 não exclui eventos ou chaves. O envelope de journal é pessimista e pode bloquear
novos ciclos bem abaixo de 80% de ocupação observada. O limite é admissão da
aplicação com crescimento por transação imposto pelo SQLite. Ausência de quota
física, competição externa por volume, eventos acima do envelope e falhas físicas
permanecem limites explícitos. P1/P2, P3, Engines e Health/Pierre foram preservados.
O diretório operacional não foi provisionado ou inspecionado. P5, provisionamento
real, dispatch operacional, R7 e Portfolio Intelligence continuam bloqueados.

## 2026-11-14 — R4-F / P3 validada em isolamento

Autorização do proprietário implementada sobre develop em
24bdb17e0bdaba203acbf928be81330580ce5b2f. Baseline continha somente .pytest_tmp
não versionado, preservado. O contrato canônico de P3 está em AI_AND_LLM.md.
audit_storage.py valida somente raízes descartáveis Windows, reutiliza P1/P2,
calcula herança nativamente e integra handles fixados ao sink existente mediante
composição explícita storage=. O protótipo CF/F1 anterior conserva seu escopo.
O arquivo é audit.sqlite3, com rollback journal DELETE. Chaves ficam separadas.

Validação final teve 100 testes na seleção conjunta e mais um teste nativo de
coordenação entre processos. São 101 casos distintos aprovados, compostos por
50 P3, 25 F1, 25 CF direcionados e um P1/P2 de leitura read-only.
Python 3.14.0 e SQLite 3.54.1, sem instalação de dependências. O plugin explícito
gemini_mock_isolation desabilitou .env e transportes de rede. Zero tentativas
inesperadas, LIVE ou permits operacionais. As suítes históricas completas e
regressões SDK encerradas anteriormente foram preservadas.

Foram comprovados em NTFS SID/custódia efetiva, herança INHERIT_ONLY e
CREATOR_OWNER, deny, permissões de criação, junction real, hardlinks, recusa de
troca de diretório/banco, journal real, HMAC INTENT/RESULT, reabertura, escritores
concorrentes e bloqueio por outro processo. Dois testes terminaram subprocessos
abruptamente, preservando INTENT confirmado ou inicialização incompleta sem
reparo/replay. Falta de espaço, falha de I/O, owner incompatível, API inconclusiva
e volume não NTFS/remoto foram simulados. Limites de hardware e identidades
privilegiadas permanecem explícitos no contrato.

A primeira execução nativa dentro do sandbox também recusou o teste P1/P2
existente ao abrir ancestrais. Os testes nativos passaram na identidade normal
Windows fora desse sandbox, sem elevação administrativa. Uma corrida reproduzida
entre inspeção e exclusão do journal levou à coordenação por mutex local da raiz.
Handles P3 com READ_DATA/LIST_DIRECTORY demonstraram bloqueio de rename mantendo
share-write para o SQLite. P1/P2 permaneceram intactas.

Limpeza removeu exatamente dez raízes desta tarefa, registradas imediatamente em
dez manifestos exclusivos e verificadas por marcador/identidade antes da remoção.
Três pertenciam ao contexto do sandbox e sete aos testes nativos. As 29 raízes
anteriores sem identificação individual permaneceram intocadas. Nenhum serviço
operacional foi iniciado. Compilação de quatro arquivos Python e diff --check
aprovados. Ruff não estava instalado, sem instalação adicional. Os avisos Git
de normalização LF/CRLF foram separados dos resultados de testes.

O diretório operacional candidato não foi criado ou inspecionado. ACLs, chaves,
certificados, dados financeiros, Engines e configurações operacionais não foram
alterados. P3 está implementada em isolamento. Provisionamento real, P4/P5 e
habilitação operacional exigem decisões e autorizações próprias. R4-F operacional,
dispatch, R7 e Portfolio Intelligence continuam bloqueados.

## 2026-11-14 — regressões mockadas Gemini/F1 concluídas

Baseline develop dcd26dac0308eabdf1fde2555275ab588a803b92. O proprietário autorizou
venv descartável, instalação das dependências necessárias, testes mockados,
correções mínimas de fixture/isolamento, documentação e commit local.
Foi criada uma venv independente em uma raiz finanalytics-gemini-regression-*
sob Temp, fora do checkout e sem system-site-packages. Python 3.14.0 x64 e
google-genai 2.34.0 efetivos, correspondentes ao SDK declarado em requirements.txt.

Dependências diretas do recorte seguiram os pins existentes de pytest 9.0.3,
pytest-asyncio 1.4.0, FastAPI 0.139.2, Starlette 1.3.1, SQLAlchemy 2.0.44,
Pydantic 2.13.4, pydantic-settings 2.14.2, httpx 0.28.1, aiosqlite 0.22.1,
python-jose 3.5.0, bcrypt 4.0.1, python-multipart 0.0.31, pandas 2.3.3,
requests 2.34.2 e python-dateutil 2.8.2. pip check passou. Nenhum pin foi alterado.

O plugin explícito tests/unit/gemini_mock_isolation.py desativa leitura de .env,
usa configuração sintética e bloqueia transportes HTTP reais, DNS e sockets.
Somente o socketpair síncrono de wakeup do asyncio Windows recebe exceção local.
MockTransport e ASGI TestClient conservam seus caminhos. Tentativa inesperada de
rede causa erro e resultado final de falha, mesmo se capturada pelo código testado.

Na primeira execução, 61 testes passaram e dez casos Planning retornaram
AUDIT_UNAVAILABLE. Diagnóstico pontual identificou recusa na avaliação do pai da
fronteira privada. A fixture colocava o arquivo diretamente na raiz descartável,
fazendo o validador examinar o Temp compartilhado como pai. Foi criada uma pasta
custody interna com ACL própria, conservando ambos os níveis sob a fixture.
O validador, P1/P2 e os guards de produção permaneceram intactos. Novo teste
negativo comprova 503 e zero gerações mockadas para custódia inválida.

Resultados finais, sem repetir os 191 testes históricos

- Gemini mockado, 43 aprovados, zero falhas ou bloqueados.
- Planning Gemini mockado, 29 aprovados, zero falhas ou bloqueados.
- F1 adicional, um teste de recusa antes das chaves/dispatch aprovado.
- Zero tentativas inesperadas de rede em ambos os processos de validação.
  Zero chamadas LIVE e zero permits operacionais. Permits/journals das fixtures
  permaneceram exclusivamente sintéticos.
- Compilação dos dois arquivos de teste e git diff --check aprovados.
- Dois avisos de depreciação do stack Starlette/httpx e do alias AnyIO BlockingPortal.

Processos de teste encerrados. A venv e 63 raízes identificadas por manifestos e
hashes foram removidas após validar caminhos absolutos, ausência de reparse e de
processos ativos. O diagnóstico sobrescreveu o primeiro manifesto de limpeza;
as 29 raízes da primeira execução ficaram sem identificação individual comprovada
e foram preservadas. Os runners seguintes geraram manifestos exclusivos.
Nenhuma exclusão foi baseada apenas no nome/data. .pytest_tmp preexistente preservado.

Sem instalação global ou alteração de ambiente operacional, requisitos, ACLs
operacionais, bancos, certificados, Engines ou Health/Pierre. Dispatch operacional
continua bloqueado, P3/P4/P5 pendentes, R7 e Portfolio Intelligence mantêm seus gates.
A pendência de regressão SDK da TSK-R4-F1 está encerrada. Próxima decisão permanece
no escopo operacional P3/P4/P5, sob autorização específica.

## 2026-11-14 — TSK-R4-F1, custódia Windows implementada

Baseline develop 04da39a05fc891c3dc3f56eadc954a00f878c4f3. O proprietário autorizou
P1/P2, validador nativo read-only, integração antes das chaves, ACL somente em
fixtures próprias, regressões e commit local. .pytest_tmp preexistente preservado.

windows_audit_custody.py utiliza token/SID real do processo e AuthzAccessCheck.
O carregador audit_configuration.py integra a verificação antes da leitura das
chaves e em assert_current. Handles mantêm a cadeia aberta, recusam reparse,
bloqueiam rename e escrita do arquivo; leitura ocorre no mesmo handle validado,
com rechecagem de identidade e segurança. AI_AND_LLM.md contém o perfil e limites.
Não foi usada inspeção textual de ACE como substituta da decisão nativa de acesso.

A seleção Windows/F1/CF/R4 passou 191 testes, incluindo 17 testes de custódia e
25 de F1. A seleção adicional Gemini/Planning Gemini foi tentada com MockTransport,
mas o runtime não possui google-genai, requerido pelo manifesto em 2.34.0.
A primeira falha isolada foi ImportError de google.genai, anterior ao SDK.
A bateria adicional foi interrompida. Também foi confirmada ausência do SDK no
.venv e no runtime Python anterior. Nenhum pacote foi instalado. As adaptações
dessas duas fixtures foram compiladas, mas suas regressões SDK permanecem pendentes.

Não foram comprovados tokens reais de outros usuários/SYSTEM/Administrators,
reparse/junction adversarial em teste nativo, contas de domínio, ACEs condicionais,
volumes remotos, não NTFS, ataque por administrador ou processo hostil do mesmo SID.
Perfil não suportado é recusado. Não houve inspeção de ACL operacional real.

Sem mudanças de ACL operacional, certificados, credenciais, ledger, Engines,
Health/Pierre, retenção, recuperação, permits reais, LIVE, push ou deploy.
As únicas ACLs modificadas pertencem às fixtures verificadas como descartáveis.
R4-C mantém o encerramento original. R4-F operacional, P3/P4/P5, R7 e 10.5-B
mantêm seus gates. Próximo passo de validação é disponibilizar o SDK declarado
em ambiente descartável e concluir as duas regressões mockadas pendentes.

## 2026-11-13 — continuidade determinística Planning → FIRE implementada

O proprietário autorizou a repriorização delimitada de 10.R6 e a implementação
neste incremento, sobre develop fce9ae7e5868fa44662f8233f0d9021badedcd55.
A ação Continuar análise no FIRE valida o cenário declarado atual e navega
com uma proposta tipada, mantida apenas no TransientAnalysisContext existente.
Nenhum resultado projetado participa da construção da proposta.

Contrato de transferência deste consumidor

- Origem exclusiva USER_PROVIDED_SCENARIO. Patrimônio inicial e aporte mantêm
  as strings decimais validadas pelos parsers atuais, sem aritmética financeira JS.
- Aporte mensal, END_OF_MONTH; retorno EFFECTIVE_ANNUAL, preservando REAL/NOMINAL;
  horizonte de projeção entre 1 e 1200 meses; data-base explícita ou resolvida
  no instante da proposta. O horizonte conserva significado de projeção.
- Inflação só acompanha retorno nominal quando explicitamente presente na
  combinação NOMINAL/REAL do Planning. Caso ausente, FIRE exige entrada manual.
  A aplicação mantém a saída REAL do FIRE e sua conversão financeira existente.
- Patrimônio final, taxas derivadas, Goal, carteira e Health ficam fora da proposta.
  Gastos de aposentadoria e taxa de retirada continuam entradas exclusivas FIRE.

No FIRE a revisão mostra campos, unidades, ausências e entradas atuais que serão
substituídas. Confirmar aplica uma vez na modalidade Previsão de alcance, preserva
os campos exclusivos e permite edição manual. Cancelar descarta a proposta.
O cálculo exige clique próprio. As três modalidades e seus validadores permanecem.
Identidade/token diferentes, logout e expiração descartam contexto e formulário
FIRE da sessão. Refresh/reinício perde a proposta; sair do FIRE descarta a revisão
pendente. Valores não entram em URL, storage, cookies ou persistência backend.

A extensão reutiliza React Context já instalado no layout comum. Query strings
exporiam dados, variável de ambiente não representa sessão e Zustand/Redux
acrescentariam infraestrutura para um fluxo transitório já atendido pelo Context.
A data-base participa de ProjectionSession, proposta, revisão FIRE e fireForm;
permanece independente do mês do contexto patrimonial. O endpoint reutilizado é
POST /api/v1/fire/analysis. Não houve mudança de endpoints financeiros ou Engine.

Validação final do incremento

- 62 testes Vitest direcionados passaram em oito arquivos, incluindo contrato,
  revisão, cancelamento, substituição, edição, troca de identidade, logout,
  expiração e remount, além das regressões Planning/FIRE afetadas.
- E2E em 798×676 e 390×844 passou contra backend real descartável8082 e frontend3004.
  Cada fluxo recebeu exatamente um POST FIRE após o clique de cálculo. Navegação,
  revisão, confirmação, edição, refresh, proposta inválida e cancelamento não
  acrescentaram cálculo. Substituição de entrada preenchida e ausência de overflow
  foram verificadas. Os serviços exclusivos de teste foram encerrados.
- TypeScript, ESLint direcionado, build Next e git diff --check passaram.
  O aviso Recharts de dimensões no prerender continua não fatal.
- Backend, contratos financeiros e Engines não tiveram alterações. O endpoint
  FIRE real foi exercitado pelo E2E somente com cenário declarado sintético.
  Não foram repetidas suítes backend de Health, SQLite ou certificação.
- Durante a implementação foram corrigidos tipos nullable, mocks dos novos hooks,
  codificação dos textos e seletores de teste; as verificações finais passaram.
A implementação e o E2E usam exclusivamente identidades e valores sintéticos.
### Aceitação visual manual — 2026-11-13

Sobre develop 6bd4c9363a198dc8beb66e744ecb75f14acc658b, o proprietário autorizou
uma demonstração exclusivamente sintética e navegação manual. Foram iniciados o
harness planning_explanation_ui_demo em 127.0.0.1:8082 e frontend em 127.0.0.1:3004,
com configuração de processo. Login, Planning e OpenAPI responderam HTTP 200.
O harness criou identidade e SQLite descartáveis e bloqueou por audit hook toda
conexão SQLite fora da raiz reconhecida. Health/emissão foram definidos como false
antes dos imports, sem uso de certificados ou alteração de configuração persistente.

O proprietário confirmou a revisão recebida do Planning com patrimônio declarado
100.000,00, aporte mensal 1.000,00, retorno nominal anual 8%, inflação anual 4%,
240 meses e data-base 13/11/2026. Após a orientação de confirmação e complementação,
relatou o resultado FIRE com aporte editado para 1.100,00, gastos desejados de
5.000,00 e retirada anual de 4%. A interface mostrou meta de 1.500.000,00,
patrimônio inicial de 100.000,00 e meta não alcançada no horizonte analisado.
Todos esses valores são fictícios. O relato confirma a edição manual prevalente
e a apresentação do resultado após a sequência orientada de cálculo explícito.

Evidência manual relatada pelo proprietário, sem observação direta ou controle
do navegador pelo agente. A demonstração não instrumentou contagem HTTP ou SQL;
a ausência de cálculos automáticos conserva a prova dos testes anteriores.
Nenhuma suíte automatizada foi repetida. O proprietário declarou expressamente
ACEITO COM AJUSTES ESTÉTICOS FUTUROS. A mensagem de meta não alcançada apareceu
repetida no texto transcrito e fica registrada para UX futura. Nenhum defeito
funcional impeditivo foi relatado e nenhuma correção produtiva foi executada.

Frontend e backend temporários foram encerrados por Ctrl+C. Processos conhecidos
terminados e portas 3004/8082/8084 sem listener na conferência final. Engines,
certificados, ledger e configurações persistentes preservados. Sem consulta
financeira operacional, Health, Pierre, LIVE, imports, push ou deploy.
Arquivos preexistentes, inclusive .pytest_tmp, foram preservados. Raízes temporárias
geradas pelo harness não foram excluídas por falta de caminho exclusivo registrado
nesta execução. Não houve exclusão baseada somente em nome ou data de diretório.
Próxima tarefa oficial permanece nos pré-requisitos R4-C/F, com R7 e 10.5-B
mantendo seus gates. A aceitação encerra este incremento funcional delimitado.

## 2026-11-13 — demonstração Health real com consulta única e encerramento

Baseline develop 714be69dd6d0cf26106ad9331840f48dcda44249. O proprietário esclareceu
que não clicou dentro da janela anterior e autorizou expressamente uma nova
ativação imediata. Planning estava disponível, com navegação manual e data-base
12/11/2026. Preflight sem conexão SQLite confirmou Python 3.14.0, SQLite 3.54.1,
certificados V1 Health/Pierre válidos, flags persistentes desligadas e 8084 livre.

O observador existente iniciou uma única janela em 13/11/2026 às
12:32:21.295636 America/Bahia, UTC-03, com socket pronto às 12:32:21.512967.
O proprietário conectou e autenticou manualmente no navegador. O servidor
recebeu um POST 200 e exatamente um GET 200 para as_of_date=2026-11-12.
Os recibos finais contabilizaram 14 HEADs, um OPTIONS, um POST e um GET.
Treze HEADs retornaram 204 e um HEAD de encerramento retornou 503.
As sondagens não produziram GET adicional.

O proprietário transcreveu o cartão apresentado pela interface, sem valores
pessoais. Referência indisponível, competência 11/2026, proveniência
FINANCIAL_HEALTH / DERIVED / CONSOLIDATED_HEALTH, disponibilidade
INCOMPLETE_OR_UNAVAILABLE e motivo INVALID_AMOUNT. A mensagem explicou a falha
de validação, ofereceu preenchimento manual e informou fechamento temporal e
freshness ausentes. O texto transcrito não exibiu valor zero ou ação de cópia.
Essas observações são relato manual do proprietário. A resposta financeira
integral não foi capturada. O contrato da interface exige null em INVALID_AMOUNT.

Após receber a observação, o agente sinalizou parada pelo mecanismo existente.
Janela encerrada às 12:34:21.773746, duração de 120,478110 segundos. Supervisor
terminou às 12:34:22.716310, ciclo total de 123,673749 segundos, código zero e
sem término forçado. Autorização fechada, processo encerrado, 8084 sem listener
e TCP recusado. Não houve segundo GET. Serviços convencionais 3000/8080 preservados.

Hashes anteriores/posteriores de Health, Pierre, instalação e configuração local
coincidiram. O verificador V1 continuou aceitando ambos os certificados. Flags
persistentes PLANNING_HEALTH_READ_ONLY_ENABLED e LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED
false, LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE ausente. Os recibos ficaram fora do Git.

Autenticação e consulta utilizaram o leitor existente mode=ro, query_only e
authorizer, com snapshot por requisição. O caminho read_only_scope não executa
update_last_login e não emite refresh. Não foi acrescentada instrumentação de
total_changes ou comparação operacional de last_login_at. A evidência de ausência
de escrita pelo consumidor combina essas proteções com os testes já aprovados.
Não se afirma imutabilidade física do banco diante de outros escritores.

Nenhum código produtivo foi alterado nesta tentativa, nem Engines, certificados,
geração ou configuração persistente. Não houve cópia, R6.5, gravação financeira
pelo Health, importação, emissão, LIVE, dispatch, permits, push ou deploy.
Preflight, recibos, hashes, recusa TCP e git diff --check foram verificados.
Suítes anteriores não foram repetidas. O proprietário confirmou que o cartão
removeu a referência e voltou ao estado desligado, sem ação de cópia, e aceitou
a apresentação visual observada. Essa confirmação é evidência manual relatada
pelo proprietário, sem observação direta do navegador pelo agente. A aceitação
cobre a demonstração com referência indisponível. O proprietário mencionou
melhorias estéticas como possibilidade futura, com escopo ainda a definir.
Health permanece desligado. Nenhuma nova sessão está programada.

## 2026-11-13 — janela real encerrada automaticamente sem requisições Health

Continuidade autorizada sobre develop af15d08bde7fc55cb8feeb38a91e1d038969cecb.
O frontend apresentou 404 em Planning apesar da rota existente. Reiniciar somente
o processo Next de desenvolvimento restabeleceu HTTP 200. A causa interna desse
404 não foi determinada. O proprietário confirmou a interface funcionando e a
data-base preenchida após a orientação explícita de usar 12/11/2026. A navegação
e a sessão convencional foram informadas pelo proprietário, sem automação do Chrome.

O preflight voltou a confirmar Python 3.14.0, SQLite 3.54.1, assinatura e validade
dos certificados V1 Health e Pierre. O certificado exclusivo Health expira em
19/11/2026 às 11:49:44.984631 America/Bahia. Um audit hook bloqueou qualquer
conexão SQLite durante essa verificação de metadados. Porta 8084 estava livre,
flags persistentes Health/emissão false e seleção Health persistente ausente.

Uma única invocação do observador corrigido delegou ao CLI oficial com ambiente
temporário preparado antes dos imports. O startup operacional foi aceito.
Todos os horários seguintes são de 13/11/2026, America/Bahia, UTC-03.

- Início da janela registrado às 09:49:42.428146, socket pronto às 09:49:42.637226.
- Encerramento às 09:54:35.566608, duração registrada de 293,138462 segundos.
  O supervisor terminou às 09:54:36.478228, com ciclo total de 296,349800 segundos.
- Contagem recebida na camada ASGI permaneceu em zero HEAD, zero POST, zero GET
  e zero OPTIONS nos endpoints observados. Nenhum status HTTP de autenticação
  ou consulta foi produzido. Não houve referência financeira nova para apresentar.
- O prazo do supervisor solicitou a parada automaticamente. Autorização fechada,
  processo encerrado com código zero e sem término forçado. Verificação TCP
  posterior recusada e ausência de listener em 8084 confirmada.

O proprietário recebeu as instruções durante a janela. Os recibos não permitem
determinar por que nenhuma requisição chegou ao servidor. Tratamento visual de
INVALID_AMOUNT, cópia, preenchimento manual e limpeza após autenticação continuam
sem observação nesta tentativa. A avaliação visual humana permanece pendente.
Nenhum token Health ou referência foi emitido por esta sessão. Em retorno manual
posterior, o proprietário transcreveu a mensagem de conexão indisponível ou
desligada durante e após a janela, com preenchimento manual oferecido. Esse relato
não confirma se o clique ocorreu durante a janela nem o endereço efetivo da página.
A confirmação desses dois elementos foi solicitada. Não houve observação direta
do navegador ou aceitação visual expressa.

Hashes anteriores/posteriores de Health, Pierre, instalação e configuração local
coincidiram. Os dois certificados continuaram aceitos pelo verificador V1.
Geração e configuração preservadas, flags persistentes Health/emissão false e
caminho Health ausente. Serviços convencionais 3000/8080 permaneceram disponíveis.
Zero requisições financeiras Health e nenhuma escrita financeira pelo procedimento.
Não houve medição operacional de total_changes ou last_login_at, pois não ocorreu
autenticação Health. Não se afirma imutabilidade física de banco com outros processos.

Fases A/B mantêm os três testes sintéticos aprovados no checkpoint anterior.
Nesta continuidade foram executados preflight, contagem real, encerramento e
comparação de hashes, sem repetir suítes ou alterar código produtivo. Engines,
importações, emissão, LIVE, dispatch, permits, push e deploy ficaram fora da execução.
Recibos técnicos temporários permaneceram fora do Git.

A tentativa operacional autorizada terminou. A demonstração visual está parcial.
O próximo passo é obter o relato manual da interação e da tela após o encerramento.
Uma nova janela real dependerá de autorização específica, sem reativação automática.

## 2026-11-13 — observador corrigido e startup completo validado em ambiente descartável

Baseline develop 11a42baa6ac71b6936ee465d7ff329d2313f53aa. O proprietário autorizou
corrigir o observador, validar um processo sintético com socket real e, somente
após os gates técnico e humano, executar uma única demonstração Health real.
Computer Use e automação do navegador permanecem fora do procedimento.

A causa anterior foi confirmada em backend.core.config, que instancia Settings
ao importar o módulo. O observador em memória havia antecipado essa importação
antes das flags do CLI. scripts/observe_health_read_only.py agora utiliza um
supervisor de biblioteca padrão, sem importar configuração financeira no pai.
O ambiente do filho já recebe Health=true, emissão=false e o caminho Health
selecionado antes da criação do processo Python. O filho delega ao script oficial,
mantendo seus argumentos, guards e verificador V1. Não há limpeza de cache ou
modificação tardia de Settings. O certificado é selecionado pelo ambiente, sem
conteúdo de certificado ou credenciais na linha de comando.

O supervisor externo controla o prazo e o processo criado. Solicita encerramento
gracioso com margem antes do limite. O filho também monitora o prazo da autorização
e o sinal de parada. Existe recurso emergencial, restrito à árvore do processo
criado, caso o encerramento gracioso falhe. Esse recurso não foi necessário nos
testes aprovados. O script oficial e o backend financeiro permaneceram intactos.

Uma camada ASGI transitória conta requisições recebidas antes dos guards, inclusive
GETs recusados. Registra somente métodos, status, ciclo de vida e disponibilidade.
Não inspeciona corpos de autenticação/resposta, JWTs, headers privados ou valores.
O contador recusa um segundo GET ou outra data e encerra o processo. Esse controle
pertence ao procedimento temporário desta demonstração e não altera o ledger.

Validação sintética concluída com três testes direcionados

- Processo independente, banco WAL descartável, usuário e certificado V1 sintéticos.
  Ambiente recebido antes dos imports, guard real e socket loopback efetivamente aberto.
- HEAD 204 sem conexão SQLite; POST 200 sem GET; um GET explícito 200; HEAD posterior
  sem conexão SQLite adicional e contador mantido em um. JWT vinculado à mesma janela,
  sem refresh. Nenhum corpo ou segredo entrou nos recibos.
- Janela sintética de um minuto terminou automaticamente, sem nova interação.
  Processo encerrado, autorização fechada, porta livre e ausência de encerramento
  forçado. O teste completo final terminou com três aprovações em 67,69 segundos.
- Cenário independente GET sem token retornou 401, foi contado e encerrou a janela
  sem consultar fontes. Teste adicional verificou exigência de autorização explícita.
- Compilação Python e git diff --check aprovados. Avisos de depreciação existentes
  permanecem nos testes. Suítes financeiras, frontend e Playwright anteriores não
  foram repetidas, pois não houve mudança nessas funcionalidades.

O preflight real aceitou Python 3.14.0 / SQLite 3.54.1 e o certificado V1 Health
exclusivo, válido até 19/11/2026 às 11:49:44.984631 America/Bahia, sem conexão SQLite
nessa verificação. Flags persistentes Health e emissão false, caminho Health ausente.
Serviços convencionais foram preparados pelos comandos do launcher existente.
Após a continuidade em 13/11, estavam sem listeners e foram restabelecidos em
127.0.0.1:3000 e 127.0.0.1:8080, com login público e OpenAPI HTTP 200.

A prontidão manual anterior foi recebida. Após restabelecer os serviços e a mudança
de data local para 13/11, foi solicitada conferência da seleção explícita 12/11/2026
e da sessão convencional. A fase real permanece aguardando essa confirmação.
Até este registro, Health não foi iniciado e nenhum GET operacional foi enviado.

Estado ao fechar a preparação desta etapa

- Fases A e B aprovadas. Fase C preparada e pendente da conferência manual atualizada.
- Início/término Health não aplicáveis, duração operacional de zero segundos,
  zero POSTs Health e zero GETs financeiros reais. Nenhuma resposta ou referência
  financeira nova foi obtida, copiada ou utilizada em R6.5.
- Serviços convencionais disponíveis em 3000/8080 na última conferência. Porta 8084
  sem listener. Flags persistentes Health/emissão false e caminho Health ausente.
- Nenhum código de Engine, backend financeiro ou script oficial foi modificado.
  Certificados, revisão, geração, configuração persistente e runtime preservados.
- Sem escrita financeira pelo Health, emissão, importação Pierre, LIVE, dispatch,
  permits, push ou deploy. Avaliação visual e limpeza após consulta real pendentes.
- A ativação continua condicionada à confirmação manual da tela restabelecida.
  Nenhuma sessão Health ficou programada ou ativa em segundo plano.

## 2026-11-12 — demonstração manual interrompida antes da ativação Health

Baseline develop f12be0e7df9aaf55543886c46eca736e0a051a89, sem alterações
versionadas iniciais. O proprietário autorizou nova tentativa visual manual,
com uma sessão de até cinco minutos e no máximo um GET Health para 2026-11-12.
Computer Use e automação do Chrome ficaram fora desta execução.

O preflight confirmou Python 3.14.0, SQLite 3.54.1, flags convencionais Health e
emissão false e seleção Health persistente ausente. O verificador V1 aceitou o
certificado autorizado, exclusivo health.goal_budget.read, com validade até
19/11/2026 às 11:49:44.984631 America/Bahia, sem conexão SQLite nesse preflight.
As portas 3000, 8080 e 8084 estavam inicialmente sem listeners.

Foram iniciados frontend 3000 e backend convencional 8080 pelos comandos usados
no launcher existente, com Health desligado, sem reload, migrations ou seeds.
Login público e OpenAPI responderam HTTP 200. A origem preparada foi
http://127.0.0.1:3000, pertencente à allowlist Health.

O proprietário relatou ter realizado login convencional manualmente e confirmou
o orçamento visível. Esse fluxo pode atualizar last_login_at, segundo sua
implementação existente. O relato não foi tratado como prova de ausência dessa
atualização. O agente não enviou login convencional ou coletou credenciais.
O proprietário confirmou depois a data 12/11/2026 e prontidão para autenticar
Health. A visualização relatada era do cartão desligado, antes da janela real.

A invocação única do script existente foi recusada antes de criar a janela ou
abrir o listener Health. A causa foi introduzida no observador temporário em
memória preparado pelo agente. Ele importou backend.core.config.settings antes
de start_health_read_only.main definir as variáveis temporárias. Como Settings
é instanciado no carregamento do módulo, o guard recebeu Health=false em memória
e recusou a inicialização. A validação V1 anterior havia sido aceita. A recusa
não demonstra problema de assinatura, titularidade, banco ou universo.

O observador foi ajustado em memória para carregar settings somente após o CLI
aplicar sua configuração. Dois testes pontuais sintéticos passaram, um de contagem
ASGI e outro de ordem de configuração, com servidor substituído sem socket e
arquivos fictícios. Esses testes não acessaram o SQLite ou certificados reais.
Não houve segunda invocação operacional, alteração de código produtivo ou guard.

Resultado desta tentativa

- Sessão Health não iniciada, início/término não aplicáveis e duração de zero segundos.
- Zero POSTs de autenticação Health e zero GETs recebidos em 8084. Sem HTTP de
  consulta ou nova referência financeira. Nenhuma cópia, edição ou R6.5 Health.
- Não houve JWT ou referência Health para limpar. A limpeza visual posterior
  não foi observada pelo agente. A aceitação visual humana permanece pendente.
- Os dois serviços temporários iniciados nesta tarefa foram encerrados. Portas
  3000, 8080 e 8084 sem listeners ao final. Health permaneceu desligado.
- Sem conexão SQLite ou escrita financeira atribuível ao consumidor Health.
  Não houve comparação SQL de last_login_at nesta tentativa. O login convencional
  manual anterior permanece registrado separadamente, sem auditoria financeira extra.
- Certificados Health/Pierre, revisão, geração, .env e runtimes foram preservados
  pelas operações da tarefa. Sem emissão, importação, Engine, LIVE, dispatch,
  permits, push ou deploy. Apenas documentação versionada alterada.

A tentativa foi encerrada na recusa e sua autorização não foi reutilizada.
Próxima decisão mínima é autorizar nova execução com o observador respeitando a
ordem de configuração do CLI, preflight atualizado e sessão convencional válida.
O procedimento continua usando o script existente e todos os guards aprovados.

## 2026-11-12 — sondagem HEAD e consulta explícita com GET único validadas

Baseline develop c35afa37f6934593fb388fbe6a697b646414cf46. O proprietário autorizou
a remediação do transporte e testes exclusivamente descartáveis. O bloqueio de
contagem da demonstração anterior foi corrigido no código. A demonstração real
continua sem execução nesta etapa e a aceitação visual humana permanece pendente.

O servidor dedicado possui handler próprio HEAD
/api/v1/planning/goals/budget-context. Retorna 204 com X-Health-Session para janela
ativa, 503 para janela ausente, fechada, expirada ou configuração incompatível,
e 403 para cliente externo ao loopback ou Origin fora da allowlist. O corpo é
vazio e as respostas mantêm Cache-Control no-store. OPTIONS de preflight é tratado
pelo CORS existente, agora com HEAD entre os métodos permitidos. As origens continuam
http://127.0.0.1:3000 e http://localhost:3000, com exposição apenas do header de janela.

HealthOperationalSession.require_active reutiliza as condições de validade em
memória e é compartilhado com validate. HEAD não chama validate, GET, leitor,
verificador de certificados, JWT ou SQLite. A verificação completa de certificado,
titularidade, banco e universo continua obrigatória no POST e GET. A disponibilidade
HEAD não concede acesso a fatos nem atesta novamente o escopo financeiro atual.

Conectar Health local, sondagem periódica e conferência anterior à cópia usam HEAD.
O POST de senha deixa o cartão autenticado sem consultar contexto. O novo botão
Consultar referência Health executa o único GET daquela conexão visual. Uma ref
local é consumida sincronamente antes do envio para impedir cliques duplicados.
Render, StrictMode, foco, polling, remontagem e falha não disparam nova consulta.
Nova conexão manual exige nova autenticação e nova ação de consulta. A proteção
é transitória por conexão visual e não cria quota global no ledger ou na API.

Evidência de ingresso HTTP no backend descartável, antes dos guards

- Em cada viewport, o fluxo principal registrou GETs relativos 0 na montagem,
  0 após HEAD desligado, 0 após POST recusado, 0 após POST válido, 1 após consulta
  explícita, 1 após sondagem periódica, 1 após desligamento e 1 após logout.
- O cenário separado de expiração permaneceu em 1 GET por viewport, inclusive
  após HEAD retornar 503. O erro de fonte também produziu apenas um GET, sem retry.
- A bateria completa contou 30 GET, 60 HEAD e 32 POST sintéticos. Esses totais
  incluem os cenários independentes, reconexões explícitas e GETs negativos.
  Um GET recusado continua sendo contado. Não representam uma sessão real.
- O contador existe somente no harness de testes, escreve recibos sem headers,
  credenciais ou respostas financeiras e conta também requisições sem Authorization.

Validações direcionadas concluídas

- 66 testes backend, incluindo spies que recusam SQLite, validate, certificado,
  leitor e emissão JWT caso sejam chamados pelo HEAD. Origem, expiração, CORS,
  janela anterior, negativos antes das fontes, Pierre e ausência de escrita passaram.
- 84 testes frontend, sendo 35 de transporte e 49 do componente de orçamento.
- 34 cenários Playwright, dezessete por viewport 798×676 e 390×844, com backend WAL,
  certificados, identidades e contas descartáveis. Incluem INVALID_AMOUNT/null,
  zero, cópia, USER_OVERRIDE, R6.5, desligamento, expiração, logout e contagem real.
- TypeScript, ESLint, compilação Python, build padrão Next/Turbopack com 38 rotas
  e git diff --check. Permanecem avisos de depreciação no pytest e de dimensões de
  gráfico durante prerender. A janela curta sintética de expiração usa oito segundos.

Os servidores descartáveis foram encerrados, sem listeners em 3000/8083/8084.
A configuração convencional carregada confirmou SQLite 3.54.1,
PLANNING_HEALTH_READ_ONLY_ENABLED=false, LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false
e caminho Health ausente. Nenhum SQLite operacional, certificado ou credencial
real foi utilizado. Pierre, certificado Health, revisão, geração, .env e runtime
operacional foram preservados. Não houve escrita financeira operacional, emissão
operacional, importação, Engine, LIVE, dispatch, permits, push ou deploy.

O atraso de detecção externa continua limitado pela sondagem de cinco segundos,
timeout de dez segundos e agendamento do navegador. Prazo conhecido limpa a sessão
por timer; qualquer negativa limpa token/referência sem GET adicional. O processo
dedicado mantém a responsabilidade pelo encerramento efetivo. Próxima ação mínima
é nova demonstração visual real expressamente autorizada, após preflight dos
serviços locais e do certificado, usando a ação de consulta uma única vez.

## 2026-11-12 — demonstração visual real bloqueada no limite de GETs

Baseline develop c8a4653ba8dd3f3a961b4415e6c19cc865450601, sem alterações
versionadas no início. O proprietário autorizou uma sessão visual local de até
cinco minutos, autenticação manual e no máximo um GET ao endpoint real de contexto,
para 2026-11-12. A regra desta execução conta qualquer GET enviado ao endpoint,
inclusive negativas e erros. A aceitação visual humana permanece pendente.

O preflight está bloqueado antes da ativação. A inspeção do código confirmou que
GoalBudgetReference.connect chama probeHealthBudget, que envia GET sem Authorization
ao próprio /api/v1/planning/goals/budget-context?as_of_date=YYYY-MM-DD e espera 401.
Após autenticação, authenticate chama readHealthBudget e envia outro GET ao mesmo
endpoint com o JWT restrito. Enquanto conectado, o efeito de disponibilidade repete
a sondagem GET a cada cinco segundos. A ação de cópia também usa essa sondagem.

O 401 da sondagem impede acesso às fontes financeiras segundo o contrato existente.
Entretanto, ele consome o limite HTTP expresso desta demonstração. Assim, o fluxo
atual exigiria pelo menos dois GETs antes de renderizar a referência. A separação
anterior entre sondagem sem fontes e leitura financeira efetiva não satisfaz a
contagem mais restrita desta autorização. A demonstração não foi iniciada.

Verificações parciais realizadas sem conexão SQLite operacional

- Branch develop e HEAD correspondentes, estado versionado inicial sem alterações.
- Processo do runtime selecionado confirmou SQLite 3.54.1.
- Verificador V1 aceitou o certificado Health autorizado, com assinatura,
  capacidade exclusiva, validade, revogação e vínculos privados verificados pelas
  verificações documentais do próprio verificador. Expiração em
  19/11/2026 às 11:49:44.984631 America/Bahia. O caminho foi selecionado somente
  no processo de preflight, sem habilitar Health. Banco, titularidade e universo
  atuais não foram consultados ou revalidados por SQL nesta execução.
- Configuração convencional carregada com PLANNING_HEALTH_READ_ONLY_ENABLED=false,
  LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false e caminho Health ausente. O processo
  temporário de verificação do certificado terminou mantendo as flags false.
- A inspeção de listeners não encontrou serviços nas portas 3000, 8080 ou 8084.
  Disponibilidade do frontend e backend convencionais permanece pendente.
  Nenhum serviço foi iniciado, encerrado ou reiniciado nesta entrega.

Resultado da execução

- Sessão Health não iniciada, duração operacional de zero segundos.
- Zero POSTs de autenticação e zero GETs ao endpoint Health real, inclusive sondagens.
- Nenhum HTTP de consulta, referência, cópia, edição ou cálculo R6.5 operacional.
- Sem observação visual real ou teste de limpeza do cartão nesta execução.
- Porta 8084 sem listener, Health e emissão desligados. O encerramento aplicado
  foi do preflight, sem processo Health ativo para interromper.
- Zero abertura do SQLite operacional e zero escrita financeira atribuível à tarefa.
  last_login_at não foi acessado ou atualizado. Certificados Health/Pierre,
  revisão, geração, .env e runtimes foram preservados. Não houve importação,
  Engine, LIVE, dispatch, permits, push ou deploy.
- Apenas documentação alterada e git diff --check executado. As suítes anteriores
  não foram repetidas. Código produtivo e guards permaneceram intactos.

Ajuste mínimo proposto para etapa própria é transportar disponibilidade e
X-Health-Session por método sem GET financeiro, como HEAD dedicado e protegido,
mantendo origens locais, validação da janela e ausência de fontes. O frontend
deverá usar esse mecanismo antes do login, durante liveness e antes de cópia.
Testes descartáveis deverão contar todos os GETs ao endpoint e demonstrar no máximo
um GET no fluxo completo. A proposta não foi implementada. Após essa remediação,
uma execução visual dependerá de autorização própria, certificado válido e
frontend/backend locais disponíveis. A autorização desta entrega não foi usada
para contornar o limite ou habilitar a sessão.

## 2026-11-12 — integração visual Health/Planning validada em ambiente descartável

Baseline develop 0c4cf463ac20c2bc220c855c623850b5699f3101. O proprietário autorizou
o transporte visual, autenticação e estados do orçamento, com validação sintética.
A entrega mantém a operação real desligada. A aceitação visual humana desta
alteração permanece pendente.

GoalBudgetReference agora conecta por ação explícita ao destino fixo
http://127.0.0.1:8084. Reutiliza exclusivamente POST
/api/v1/planning/goals/budget-context/session e GET
/api/v1/planning/goals/budget-context?as_of_date=YYYY-MM-DD. O transporte direto
usa a allowlist existente http://127.0.0.1:3000 e http://localhost:3000, sem proxy.
Somente o identificador público da janela foi acrescentado aos headers expostos
por CORS. Os métodos, origens permitidas e bind loopback permanecem restritos.

A sondagem GET sem Authorization exige HTTP 401 e não consulta as fontes Health.
Quando conectado, compara X-Health-Session com o session_id do JWT. Mudança de
janela, ausência do marcador ou primeira falha limpa a sessão visual. O servidor
dedicado exige scope Health e session_id correspondentes, inclusive quando recebe
um JWT convencional. A compatibilidade da API convencional fora dessa janela
dedicada foi preservada. O JWT Health expira até o menor prazo entre a configuração
JWT, quinze minutos e a janela dedicada, sem refresh ou novo campo no corpo da API.

Senha e JWT Health ficam somente em memória. O formulário é limpo ao enviar,
as referências de credenciais são descartadas, e o token não entra em AuthContext,
localStorage, sessionStorage, cookies ou IndexedDB. O transporte omite cookies,
usa no-store e recusa redirects. A assinatura continua verificada pelo backend.
Titularidade da autenticação Health deve coincidir com a identidade do Planning.

INVALID_AMOUNT mantém null, mensagem de falha de validação da fonte e orientação
de preenchimento manual. Freshness ausente permanece sem fechamento confirmado.
Zero legítimo é apresentado como zero e pode ser copiado quando todo o contrato
for elegível. Cópia exige clique, contexto correto e sondagem da mesma janela.
Orçamento preenchido exige confirmação de substituição. Edição manual conserva
USER_OVERRIDE e R6.5 continua sob comando explícito, pela API convencional.

Troca de identidade/data, logout, pagehide, aba oculta, prazo e negativa descartam
token/referência e abortam respostas antigas. Desconectar limpa o navegador.
O processo dedicado continua responsável pelo desligamento servidor. A sondagem
de disponibilidade ocorre a cada cinco segundos somente enquanto conectado, com
timeout de dez segundos. Detecção de desligamento externo pode levar até cerca de
quinze segundos, acrescida de atrasos de agendamento do navegador. A cópia faz
nova sondagem. Expiração conhecida é aplicada por timer e por validação no clique.
Uma hipótese já copiada voluntariamente continua editável com sua origem explícita.

Validação direcionada, sempre descartável

- 170 testes backend, incluindo JWT convencional, sessão, escopo certificado,
  CORS, ausência de fontes em negativas, read-only e preservação de last_login_at.
- 80 testes frontend, sendo 34 de transporte e 46 do componente de orçamento.
- 30 cenários Playwright, quinze por viewport 798×676 e 390×844. Backend dedicado
  real em 8084, API convencional sintética em 8083, WAL e certificados sintéticos.
  Incluem INVALID_AMOUNT, null, zero, cópia confirmada, edição, R6.5 A/B, expiração,
  troca de janela, desligamento com JWT válido, logout, Pierre e ausência de overflow
  e requisições externas. As capturas sintéticas foram inspecionadas.
- TypeScript, ESLint, compilação Python, build padrão Next/Turbopack com 38 rotas
  e git diff --check. O build mantém um aviso de dimensões de gráfico no prerender.
  Pytest mantém avisos de depreciação de dependências e datetime.utcnow.

Os processos de teste foram encerrados e os listeners 3000/8083/8084 liberados.
A configuração convencional carregada confirmou SQLite 3.54.1,
PLANNING_HEALTH_READ_ONLY_ENABLED=false, LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false
e seleção Health ausente. Nenhum SQLite operacional ou certificado privado foi
aberto nesta entrega. Certificados, revisão, geração, .env e runtime operacional
foram preservados. Houve zero consulta Health real, emissão, escrita financeira
operacional, importação, Engine, LIVE, dispatch, permits, push ou deploy.

Próxima decisão mínima é autorizar separadamente uma demonstração visual real
com janela, período e quantidade de consultas explícitos, após revalidar validade
do certificado existente. A entrega atual não executa essa demonstração.

## 2026-11-12 — primeira consulta Health real concluída com referência indisponível

PILOTO HEALTH REAL APROVADO COM REFERÊNCIA INDISPONÍVEL — SESSÃO ENCERRADA.
Baseline develop ec9d50347d82547ca7a334576eb2ee4dddb2e135. Após esclarecer que
o login solicitado era o da conta local FinAnalytics, o proprietário solicitou
explicitamente uma nova tentativa única e executou o controlador em PowerShell
visível. Essa autorização manteve os limites de cinco minutos, uma autenticação,
uma consulta para 12/11/2026 e encerramento imediato. A tentativa anterior HTTP 401,
com zero consultas financeiras, permanece registrada abaixo como histórico.

O preflight aceitou Python 3.14.0 / SQLite 3.54.1 e o certificado V1 existente,
exclusivo health.goal_budget.read, com assinatura, validade, instalação, geração,
conexão e identidade física correspondentes. A sessão temporária utilizou o comando
existente, em 127.0.0.1:8084, com --minutes 5. Não houve emissão ou alteração de
certificado. As credenciais foram digitadas localmente e permaneceram ocultas.

Horários efetivos, no fuso America/Bahia

- Início em 12/11/2026 19:59:43.151610, UTC 2026-11-12T22:59:43.151610Z.
- Término em 12/11/2026 19:59:46.536239, UTC 2026-11-12T22:59:46.536239Z.
- Duração de 3,384629 segundos, dentro do máximo autorizado de 300 segundos.

O POST read-only retornou HTTP 200 em uma única tentativa. O controlador verificou
assinatura JWT, scope exclusivo, vínculo à sessão, prazo de até 15 minutos e refresh
token vazio. Os guards aceitaram titularidade e universo certificados no snapshot
de cada requisição. Foi enviado exatamente um GET financeiro com
as_of_date=2026-11-12. Houve HTTP 200 e context_reads=1 no observador passivo.

Resultado sanitizado do contrato existente

- reference_type HEALTH_SAVINGS_AMOUNT, finalidade GOAL.
- reference_period 2026-11, source FINANCIAL_HEALTH, semantic_type DERIVED,
  scope CONSOLIDATED_HEALTH.
- availability INCOMPLETE_OR_UNAVAILABLE, value=null e eligible=false.
- ineligibility_reason INVALID_AMOUNT, freshness=null.

O serviço recusou o valor de origem para a referência de orçamento segundo sua
regra existente INVALID_AMOUNT. O valor exato e a condição interna específica
não foram divulgados nem investigados por consultas adicionais. O null foi
preservado. O fechamento temporal não foi informado pela resposta e não fundamenta
afirmação de competência fechada ou conciliação. Nenhuma referência foi copiada,
nenhum orçamento/meta foi alterado e nenhum cálculo R6.5 operacional foi executado.

Duas conexões mode=ro foram observadas. No fechamento, total_changes=[0,0],
write_statements=0 e observer_errors=0. Dois snapshots ORM de usuário coincidiram
em identidade e last_login_at. A evidência demonstra ausência de escrita atribuível
ao piloto, mantendo a Política B e sem afirmar imutabilidade física global de
DB/WAL/SHM perante escritores externos. Certificados Health/Pierre, .env e marcador
de instalação/geração conservaram seus hashes privados.

O lifespan fechou a autorização e o processo nativo terminou. O agente confirmou
zero processos do piloto e zero listeners em 8084. Uma nova conexão TCP local não
foi estabelecida, com TimeoutError acompanhado da ausência de listener/processo.
Settings novo confirmou PLANNING_HEALTH_READ_ONLY_ENABLED=false,
LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false e caminho Health persistente ausente.
Backend convencional e frontend permaneceram sem reinício por esta execução.

O transcript de execução foi fornecido pelo proprietário. Recibos sanitizados e
pós-verificação foram inspecionados diretamente pelo agente. Evidências privadas em
%LOCALAPPDATA%/FinAnalytics/security/personal-ledger/
health-manual-retry-20261112T225627Z-6f25862a, com status.json, activation.json,
observer.json e postflight.json. Não contêm senha, identificadores de contas,
tokens ou valores financeiros pessoais. Auxiliares temporários foram removidos.
Somente os três documentos canônicos foram alterados. git diff --check aprovado,
sem repetir suítes backend/frontend/Playwright já aprovadas. Zero escrita financeira,
Engine, importação, emissão, migração, seed, LIVE, dispatch, permits, push ou deploy.
Esta aprovação técnica do piloto backend mantém a ativação permanente e a
demonstração visual real fora do escopo executado.

## 2026-11-12 — sessão Health real encerrada após autenticação HTTP 401

PILOTO HEALTH REAL BLOQUEADO — AUTENTICAÇÃO RECUSADA HTTP 401 — SESSÃO ENCERRADA.
Baseline develop 0bdb9532035b17c3979871f8e58f9204c14cf07b. Após informar que não via
a janela anterior, o proprietário executou manualmente o controlador temporário
em seu PowerShell visível, com e-mail e senha ocultos. A autorização continuou
restrita a uma sessão local de até cinco minutos e uma consulta para 12/11/2026.
O transcript da execução manual foi fornecido pelo proprietário. Os recibos
sanitizados e o pós-encerramento foram inspecionados diretamente pelo agente.

O preflight do controlador aceitou SQLite 3.54.1, certificado Health exclusivo
válido pelo V1, assinatura/validade/revogação, instalação, geração, conexão e
identidade física do banco. A aplicação temporária foi iniciada pelo comando
existente, em 127.0.0.1:8084 com --minutes 5. O certificado Pierre permaneceu
independente. Nenhuma configuração persistente foi modificada.

Horários efetivos da sessão

- Início em 12/11/2026 19:44:38.654237 America/Bahia,
  equivalente a 2026-11-12T22:44:38.654237Z.
- Término em 12/11/2026 19:44:41.190147 America/Bahia,
  equivalente a 2026-11-12T22:44:41.190147Z.
- Duração de 2,535910 segundos, dentro do máximo autorizado de 300 segundos.

Foi enviada exatamente uma autenticação read-only. O endpoint retornou HTTP 401,
e o controlador encerrou imediatamente. Nenhum JWT foi obtido e nenhuma requisição
GET financeira foi enviada. O observador registrou context_reads=0. Disponibilidade,
competência, valor, proveniência, fechamento e elegibilidade não foram consultados.
Titularidade e universo atuais não chegaram à validação autenticada de resolve_scope.

O router existente agrupa InvalidCredentialsError e UserNotFoundError na mesma
resposta 401. A evidência não desambigua identificador inexistente e senha inválida.
Nenhuma busca adicional de usuário, consulta financeira, teste de senha alternativa
ou nova autenticação foi executado para investigar a causa.

Uma conexão SQLite operacional foi observada, aberta com mode=ro. Seu fechamento
registrou total_changes=[0], zero comandos SQL de escrita e zero erros de observação.
Não houve carregamento ORM de UserModel observado. last_login_snapshots=0 torna
a comparação de last_login_and_owner_match indisponível. O false armazenado nesse
campo não constitui evidência de mudança de titular ou last_login_at. A ausência
de atualização pelo piloto é sustentada pela conexão read-only, total_changes=0
e zero SQL de escrita, sem leitura complementar do banco.

O lifespan fechou a autorização, o processo nativo terminou e a porta foi fechada.
O agente confirmou zero processos do piloto, zero listeners em 8084 e nova conexão
TCP não estabelecida, com TimeoutError acompanhado da ausência de listener/processo.
A evidência se limita ao consumidor, sem afirmar imutabilidade global do banco
na presença de possíveis escritores externos.

Hashes privados de .env, certificados Health/Pierre e marcador de instalação/geração
permaneceram iguais. Flags finais confirmadas em processo novo
PLANNING_HEALTH_READ_ONLY_ENABLED=false, LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false
e caminho Health persistente ausente. Backend convencional e frontend não foram
reiniciados. Código produtivo, CORS e Engines permaneceram sem alterações.

Evidências privadas sanitizadas sob %LOCALAPPDATA%/FinAnalytics/security/personal-ledger/
health-manual-pilot-20261112T223720Z-8747de20, em status.json, activation.json e observer.json.
Nenhuma credencial, JWT ou resposta financeira foi registrada. O controlador de uso
único foi encerrado e seus auxiliares removidos do workspace. Não houve emissão,
renovação, revogação, escrita financeira, importação, R6.5 operacional, migração,
seed, LIVE, dispatch, permits, push ou deploy. As suítes anteriores não foram repetidas.
Próxima ação pertence ao roadmap, mantendo a recusa sem retry automático.

## 2026-11-12 — primeiro piloto real bloqueado antes da ativação

PILOTO HEALTH REAL BLOQUEADO — ENTRADA LOCAL DE CREDENCIAIS NÃO CONCLUÍDA.
Baseline develop 11bcdaa0037ce89b3ba426017a77df8313ec60ee. O proprietário autorizou
uma sessão em 127.0.0.1:8084 por até cinco minutos, uma autenticação read-only e
exatamente uma consulta GOAL/HEALTH_SAVINGS_AMOUNT para 12/11/2026, com encerramento
obrigatório. Essa autorização foi registrada, sem ativação permanente.

O preflight passou. SQLite 3.54.1 efetivo, certificado Health exclusivo existente,
assinatura/validade/revogação verificadas pelo V1, instalação/geração/conexão válidas
e identidade física do banco correspondente. O binding físico foi verificado por
metadados com engine/session sem abrir conexão SQLite. Porta 8084 livre, nenhuma
sessão Health anterior identificada, flags convencionais desligadas e caminho
Health persistente ausente. O comando existente foi preservado com --minutes 5
e --port 8084. Não houve execução de outro período ou endpoint financeiro.

Uma janela local de entrada segura foi aberta antes de iniciar o servidor. O
controlador aguardou as credenciais em memória. A entrada não foi concluída e
nenhuma requisição de autenticação foi enviada. O agente encerrou o controlador
pendente para deixar a instalação sem ativação futura pendente nesta execução.
Ctrl+C não encerrou o input bloqueado. Foram então encerrados exclusivamente os
dois processos identificados desse controlador, ainda sem autenticação, consulta
ou servidor iniciado. Nenhum serviço convencional foi interrompido.

Estado efetivo da tentativa

- Sessão Health não iniciada, sem horário de ativação e com duração ativa de 0 s.
- Zero tentativas de autenticação, zero consultas financeiras e nenhum status HTTP.
- Disponibilidade, valor, competência, proveniência e elegibilidade não consultados.
- Titularidade e universo atuais não revalidados em sessão autenticada nesta etapa.
- last_login_at não lido nem atualizado. Nenhuma conexão SQL operacional criada
  pelo piloto. total_changes operacional não foi medido, pois o servidor não iniciou.
- Encerramento confirmado em 12/11/2026 13:50:44.9467775 America/Bahia,
  equivalente a 2026-11-12T16:50:44.9467775Z.
- Zero processos do piloto e zero listeners em 8084. A nova conexão TCP local não
  foi estabelecida, com TimeoutError. Essa evidência é acompanhada da ausência de
  listener/processo, sem atribuir ao timeout isolado prova de fechamento.

Um smoke exclusivamente descartável validou os observadores passivos de integridade,
com duas conexões read-only, total_changes=[0,0], zero SQL de escrita e igualdade
do last_login sintético entre leituras. Esse smoke não representa consulta real.
As suítes anteriores não foram repetidas. Código produtivo, frontend e CORS
permaneceram sem alterações. Os auxiliares temporários de supervisão foram removidos
do workspace após o encerramento. Evidências sanitizadas sob
%LOCALAPPDATA%/FinAnalytics/security/personal-ledger/
health-first-pilot-20261112T163428Z-c2bfbf90, em status.json e postflight.json.
Não existem recibos de ativação ou leitura do servidor nessa pasta.

Flags finais confirmadas em processo novo
PLANNING_HEALTH_READ_ONLY_ENABLED=false, LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false
e LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE ausente na configuração persistente.
Certificados, seleção Pierre, instalação/geração e .env permaneceram sem intervenção.
Zero escrita financeira, importação, R6.5 operacional, Engine, migração, seed,
LIVE, dispatch, permits, push ou deploy. A entrada local de credenciais é a
dependência concreta para retomar o primeiro piloto ainda não executado.

## 2026-11-12 — guards Health preparados, ativação operacional desligada

GUARDS HEALTH PREPARADOS E VALIDADOS — ATIVAÇÃO OPERACIONAL DESLIGADA.
Baseline develop ee4b2ab259b5d57285dc5eee5486e384f0af89d8. A autorização desta
entrega abrangeu implementação e demonstração exclusivamente descartável dos
guards, seleção privada e sessão temporária. Nenhum endpoint Health operacional
ou leitura financeira real foi executado nesta etapa.

O caminho descartável existente permanece disponível. Um banco operacional exige
agora autorização finita explícita em app.state, própria da aplicação temporária,
além da flag Health. O leitor e resolve_scope recebem a mesma autorização na sessão
da requisição. Flags de development/localhost isoladas continuam insuficientes.
Certificado, runtime corrigido e identidade física são verificados antes de abrir
a conexão. Titularidade, universo e capacidade são validados no mesmo snapshot da
autenticação e das fontes. GOAL e HEALTH_SAVINGS_AMOUNT preservam seus contratos.

HealthOperationalSession limita a janela a 1–15 minutos e à validade do certificado,
com verificações UTC e monotônica. Revalida configuração, assinatura, vínculo físico
e certificado selecionado em cada requisição. close, expiração ou flag desligada
recusam novas consultas. O encerramento do lifespan fecha a autorização. Sessões
restritas recebem session_id no JWT existente, sem refresh e com até 15 minutos.
Uma nova sessão recusa o token restrito anterior. JWTs convencionais conservam a
compatibilidade já existente, sujeitos aos mesmos guards certificados Health.

O comando manual scripts.start_health_read_only exige confirmação operacional
explícita, certificado absoluto e prazo finito. Define somente configuração de
processo, serve em 127.0.0.1:8084 por padrão, com um worker e sem access log.
A aplicação temporária expõe somente os dois endpoints Health existentes. Não há
endpoint administrativo de ativação. O backend normal e seu startup permanecem
independentes. O frontend mantém seu código e sua configuração de API atuais.
O procedimento futuro e a separação de transporte pertencem ao roadmap.

Seleção Health continua exclusiva por LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE, sem
fallback. Caminhos compartilhados, inclusive aliases físicos detectáveis, são
recusados. A expectativa antiga que permitia Health quando Pierre apontava para
o mesmo arquivo foi ajustada à proibição explícita desta tarefa. Pierre conserva
suas capacidades e sua seleção. Nenhum certificado real foi aberto, emitido,
renovado, modificado ou revogado nesta entrega. A inspeção final confirmou apenas
a existência dos dois arquivos e o tamanho de 5692 bytes do Health já emitido.

Validação final no Python 3.14.0 / SQLite 3.54.1

- 176 testes backend direcionados aprovados, zero falhas na seleção final.
- 26 verificações Playwright aprovadas em 798×676 e 390×844, com backend WAL real
  descartável, certificados sintéticos e bloqueio de rede externa do harness.
- Login sem escrita, token restrito, recusa em outras APIs, disponibilidade/null,
  cópia/edição, R6.5 em sessão convencional sintética separada, logout, Pierre,
  desligamento com token válido e recusa em nova sessão foram demonstrados.
- Snapshot WAL operacional simulado preservou a visão anterior ao commit do
  escritor sintético, e nova conexão observou a atualização. Escrita pelo leitor
  foi recusada. O pytest manteve seu audit hook de isolamento SQLite descartável.
- Compilação de 14 arquivos Python, sintaxe do CJS e git diff --check aprovados.
- Frontend sem alterações, com TypeScript/ESLint/build dispensados nesta entrega.

Evidências sintéticas em %LOCALAPPDATA%/Temp/finanalytics-disposable-tcj50c87,
com results.json e capturas. Permanecem avisos preexistentes de depreciação de
datetime, Pydantic e Starlette. As falhas intermediárias de compatibilidade de
fixture e controle E2E foram corrigidas antes das execuções finais aprovadas.

Estado final confirmado em processo novo

- PLANNING_HEALTH_READ_ONLY_ENABLED=false.
- LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false.
- LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE ausente da configuração persistente.
- Zero processos conhecidos dos servidores descartáveis criados nesta entrega.
- .env, certificados reais, geração, revisão privada e runtime operacional intactos.
- Nenhum reinício solicitado do backend operacional, importação real, Engine,
  migração, seed, LIVE, dispatch, permits, push ou deploy.

Os registros abaixo preservam os estados históricos anteriores.

## 2026-11-12 — certificado operacional Health emitido e validado

CERTIFICADO HEALTH EMITIDO E VALIDADO — HEALTH DESABILITADO.
Baseline develop 310de6f14fe66bda3bfce4415d4f77da263465da. O proprietário aprovou
expressamente a revisão health-review-20261112T025305Z-0590bb3f, incluindo conexão,
seis contas e declarações de colisão, e autorizou uma emissão exclusiva Health
por sete dias. A confirmação humana desta conversa foi registrada com atribuição
ao proprietário pelo mecanismo declaratório V1 existente.

Revalidação operacional pelo runtime Python 3.14.0 / SQLite 3.54.1 e
ledger_review_session confirmou igualdade exata entre inventário atual e fatos
da revisão aprovada. Titularidade ativa, instalação, geração, identidade física
do banco, conexão e universo de seis contas corresponderam à âncora V1 vigente.
Contagens e digest V1 corresponderam integralmente. A prova de preparação HMAC
foi verificada. mode=ro, query_only=ON, authorizer limitado ao inventário e BEGIN
mantiveram snapshot consistente e total_changes=0.

O arquivo review.json aprovado permaneceu intacto. Uma cópia de trabalho privada
conservou seus fatos e preparation exatos, completando os campos declaratórios
com a confirmação expressa do proprietário e referência SHA-256 ao original.
As relações de colisão previamente assinadas foram preservadas após correspondência
exata das seis chaves/nomes e chaves de colisão. Esse registro utiliza os campos
V1 existentes. Nenhuma assinatura do proprietário foi criada.

O emissor scripts.certify_local_ledger executou uma única ação certify, com
--days 7, capacidade exclusiva health.goal_budget.read e as três confirmações CLI
exigidas. A configuração de emissão foi habilitada exclusivamente no subprocesso
emissor, já encerrado. As amostras imediatamente anteriores encontraram a aplicação
parada, sem processos FinAnalytics identificados ou listeners nas portas 8080/3000.
Nenhum serviço precisou ser interrompido ou reiniciado.

Destino privado exclusivo sob
%LOCALAPPDATA%/FinAnalytics/security/personal-ledger/
health-issuance-20261112T144941Z-03694f47/health-certificate-v1.json.
A pasta foi criada nova e recebeu ACL protegida para proprietário/SYSTEM antes
de qualquer artefato. As permissões da pasta e de todos os arquivos foram conferidas.
Proveniência, cópia declaratória e recibos de emissão/validação ficam nessa pasta.

Validade efetiva exata de 604800 segundos

- issued_at 2026-11-12T14:49:44.984631+00:00.
- expires_at 2026-11-19T14:49:44.984631+00:00.
- America/Bahia de 12/11/2026 11:49:44.984631 a 19/11/2026 11:49:44.984631, UTC−03:00.

Um processo independente utilizou read_certificate(health.goal_budget.read),
com emissão desabilitada. Confirmou assinatura V1, prazo, capacidade única,
ausência de revogação, todos os vínculos, universo, declarações e digest da revisão.
A identidade física foi novamente conferida por metadados, sem abrir conexão SQL.
O certificado Pierre conservou assinatura válida e read/import/governance.write/history.
Hashes do certificado Pierre, instalação, revisão aprovada, revisões históricas e
.env permaneceram iguais. Hashes do banco principal e WAL também permaneceram iguais
durante a operação isolada. A Política B mantém o tratamento auxiliar legítimo do SHM.

Estado final verificado em processo novo

- LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false.
- PLANNING_HEALTH_READ_ONLY_ENABLED=false.
- LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE=None na configuração persistente.
- Seleção do novo caminho limitada aos processos de emissão e verificação encerrados.
- Geração e seleção Pierre preservadas. Nenhum endpoint Health operacional executado.

Verificações direcionadas de revisão/inventário, emissão única, validação independente,
ACL e preservação foram aprovadas. Sem alterações de código ou frontend nesta entrega,
as suítes backend/frontend/Playwright anteriores foram reutilizadas como histórico.
Nenhum valor Health foi consultado, nem escrita financeira, importação, Engine,
migração, seed, LIVE, dispatch, permits, push ou deploy executado.
Próxima decisão e bloqueios do consumidor pertencem à nova entrada do roadmap.
Os registros abaixo preservam os estados históricos anteriores à emissão.

## 2026-11-12 — revisão Health gerada e emissor V1 preparado

REVISÃO GERADA E VERIFICADA — PENDENTE DE CONFIRMAÇÃO HUMANA.
Baseline develop 965bb3199d09d6a668c4cf6ff6eafce05b634246. O proprietário autorizou
nova revisão privada e remediação do emissor/seleção, preservando a emissão real
e Health desabilitados. Esta entrega resolve a geração da revisão anteriormente
pendente. A revisão histórica permaneceu intacta.

Novo artefato privado sob %LOCALAPPDATA%/FinAnalytics/security/personal-ledger/
health-review-20261112T025305Z-0590bb3f/review.json. Snapshot preparado em
11/11/2026 23:53:09 America/Bahia, equivalente a 12/11/2026 02:53:09 UTC.
Seis contas correspondentes ao escopo certificado. Contagens e digest de identidades
atuais foram capturados pelo inventário V1 original, em um snapshot read-only.
O novo inventário diverge do histórico em transaction_count, audit_count e
legacy_identity_digest. Nenhuma definição de digest foi alterada.

mode=ro, query_only=ON, authorizer limitado ao inventário, BEGIN explícito,
identidade física validada e total_changes=0. Artefato criado exclusivamente em
diretório novo com ACL owner/SYSTEM, verificado após persistência e por processo
independente. Instalação, geração, certificado Pierre e revisões anteriores
mantiveram seus hashes. O certificado existente conserva suas quatro capacidades.

A revisão V1 ganhou preparation opcional, com referência temporal e prova HMAC
dos fatos/proveniência, separada das declarações humanas. Essas declarações foram
geradas como PENDING OWNER REVIEW. O digest V1 base e o formato do certificado
permanecem iguais. Revisões antigas seguem compatíveis com os consumidores legados.

O emissor ganhou via operacional Health por opt-in, exclusiva para
health.goal_budget.read, com confirmação CLI, revisão atual e evidências humanas,
âncora V1 existente, sessão read-only e destino novo. A configuração
LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED permanece false. Health seleciona somente
LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE, sem fallback. Essa configuração permanece
ausente. Pierre conserva LOCAL_LEDGER_CERTIFICATE_FILE e read/import/governance.write/history.
Guards descartáveis do consumidor Health permanecem intactos.

292 testes backend direcionados aprovados e 20 fluxos Playwright com backend
descartável em 798×676 e 390×844. Ausência do certificado Health preservou leitura
Pierre e removeu a referência copiável. Compilação Python e git diff --check aprovados.
Sem alteração frontend. Nenhum serviço operacional foi reiniciado. A nova seleção
será carregada pelo backend na próxima inicialização; o CLI já utiliza a implementação.

Health real continua desligado, sem execução de seu endpoint. Nenhum certificado
operacional foi emitido, renovado, substituído ou revogado. Zero escrita financeira,
rotação de geração, Engine, importação, migração, seed, LIVE, dispatch, permits,
push ou deploy. Próxima decisão é confirmar a revisão privada e autorizar, em
escopo próprio, emissão exclusiva Health com validade definida e destino privado novo.

## 2026-11-11 — preparação da certificação Health com vínculos atuais conferidos

Estado PREPARAÇÃO CONCLUÍDA / EMISSÃO OPERACIONAL BLOQUEADA. Baseline develop
a66c4791e37edd10eb2a963a6b1e3f8a978210ba. O proprietário autorizou leituras operacionais
mínimas de pré-certificação, preservando Health desligado e arquivos privados.
Nenhum certificado foi emitido, renovado, substituído ou revogado.

Inspeção de operador offline com verificações V1, separada do consumidor Health.
Verificador existente confirmou assinatura, validade, geração, instalação e vínculo
criptográfico da conexão do certificado configurado. O binding físico do banco
conferiu antes do primeiro acesso SQL e após a inspeção. SingleTenantUserScopeGuard
confirmou o único usuário armazenado igual ao titular certificado, também ativo.
Essa conclusão combina certificado, revisão declaratória e vínculos atuais do
modelo personal-local. Nenhum login HTTP, senha, hash de senha ou token integrou
a inspeção.

Seis contas correspondem às identidades compostas e nomes previstos pelo certificado
e pela revisão. Zero adições e zero remoções. Namespaces e declarações de colisões
foram preservados. A revisão final confere com o digest assinado e com as declarações
do certificado. A revisão preparatória tem o mesmo digest base, mas declarações
diferentes, e foi distinguida. Conteúdos privados permaneceram iguais por SHA-256.

Revisão classificada B — DESATUALIZADA. A comparação completa pelo reviewed_inventory
V1, somente com identidades, referências e contagens necessárias à revisão,
comprovou divergência em transaction_count, audit_count e legacy_identity_digest.
As contas continuam correspondentes. Uma nova revisão privada será necessária
para nova emissão, sujeita a autorização e confirmação do proprietário. A revisão
existente e o certificado vigente permaneceram preservados.

Certificado V1 configurado está válido de 01/11/2026 16:31 até 01/12/2026 16:31,
America/Bahia, sem revogação segundo flag assinada/geração vigente. Capacidades
read, import, governance.write e history. health.goal_budget.read está ausente.
O emissor reconhece essa capacidade, mas recusa sua emissão para banco operacional
pelo guard de destino descartável. Os guards do consumidor também permanecem.
Nenhuma dessas restrições foi modificada.

SQLite 3.54.1 efetivo no runtime selecionado. Leitura mode=ro/query_only, authorizer
limitado às colunas de identidade do inventário V1 e ao estado ativo do usuário,
snapshot único, total_changes=0 e fechamento seguro. Valores, descrições e payloads
de auditoria ficaram bloqueados. Política B preservada para auxiliares normais
do wal-index. Foram aprovados 52 casos em testes descartáveis direcionados.
Health permaneceu desligado e seu endpoint operacional ficou fora da execução.

Próxima decisão é autorizar a preparação de nova revisão e uma extensão estrita
do emissor para emissão operacional Health, com padrão descartável preservado e
sessão read-only consistente. A emissão exige autorização própria posterior e
revisão comprovadamente atual. Certificados, revisão, geração, configuração, Engines e
serviços permaneceram preservados, com zero escrita financeira, LIVE, dispatch,
permits, importação, migração, seed, push ou deploy.

## 2026-11-11 — atualização coordenada SQLite concluída

Estado COORDINATED UPDATE COMPLETE / FINANALYTICS LIBERADO PARA USO.
O proprietário confirmou a janela desta execução contínua e autorizou resolver
as dependências da proteção antes da troca. Baseline develop
9baab6a59a005b77349ef3eda6d9760c21693e39. Este registro atualiza os gates pendentes
das entregas históricas abaixo.

maintenance_common foi localizado e seu SHA-256 conferiu com a proveniência
arquivada. Suas rotinas de reconciliação antiga ficaram fora da execução.
Os utilitários físicos de evidence_format.py, também conferidos contra o manifesto
histórico, sustentaram um roteiro específico de manutenção. Sete casos descartáveis
passaram antes da proteção operacional. A cópia fria atual DB/WAL/SHM concluiu
COMPLETE / VERIFIED, com hashes/tamanhos iguais, integrity_check ok e foreign_key_check
sem violações exclusivamente na cópia separada. Referência privada e método em
IMPLEMENTATION_ROADMAP.md.

Preflight em 20:17 America/Bahia encontrou zero processos, serviços, tarefas,
listeners e usuários identificados dos recursos DB/WAL/SHM. Handles Windows
FILE_SHARE_READ impediram escritores durante proteção, seleção e smoke. A comparação
final confirmou bytes, identidades e metadados relevantes da origem preservados,
desconsiderando somente tempos de acesso. O guard foi liberado em 20:29 após os gates.

O launcher Windows e a configuração padrão do editor agora apontam para
%LOCALAPPDATA%/FinAnalytics/runtimes/sqlite3541-py314-20261111T221135Z/env/Scripts/python.exe.
Python 3.14.0 x64, SQLite 3.54.1, SQLAlchemy 2.0.44 e aiosqlite 0.22.1 confirmados.
O processo real do backend carregou base/DLLs/sqlite3.dll desse candidato e retornou
3.54.1 em conexões em memória por sqlite3/Core/aiosqlite. O leitor Health também foi
revalidado em banco descartável. O launcher recusa override com SQLite 3.50.4.
Runtimes anteriores e seus hashes centrais permaneceram preservados.

Backend 127.0.0.1:8080 e frontend 127.0.0.1:3000 iniciados. OpenAPI, docs e página
pública de login responderam 200. Health desabilitado respondeu 503. O inventário
pós-inicialização identificou somente o backend e o guard usando a DLL 3.54.1,
além dos processos Next sem DLL SQLite carregada. O guard encerrou ao final.
Serviços anteriores estavam ausentes e nenhuma parada forçada foi necessária.

Health operacional continua desligado. Certificado sem capacidade Health, revisão
financeira vigente, titularidade/universo e guards descartáveis conservam seus gates
próprios. A atualização preservou Engines, certificados e revisão privada. Houve
acesso físico autorizado para proteção, com SQL limitado a memória, dados
descartáveis e verificações estruturais da cópia. Nenhuma consulta de fatos financeiros
na origem, migração, importação, restauração, LIVE, dispatch, permits, push ou deploy.

## 2026-11-11 — precedente de proteção recuperado, execução ainda bloqueada

Nos dois diretórios de backup indicados pelo proprietário foram recuperados
manifestos e, no pacote de 20261101, scripts de criação/verificação. SHA-256 do
manifesto e dos nove artefatos textuais conferiram. Os registros históricos indicam
BACKUP COMPLETE / VERIFIED, integrity_check ok e foreign_key_check sem violações.
A conferência atual abrangeu documentos e metadados, com referências detalhadas em
IMPLEMENTATION_ROADMAP.md. O procedimento tem dependências externas e baselines
financeiros específicos do caso anterior. Sua execução atual permanece bloqueada
até resolver essas dependências e compatibilizar seu escopo. A janela de manutenção
continua pendente de confirmação expressa.

## 2026-11-11 — atualização coordenada, candidato completo preparado

Estado PARTIAL / CANDIDATE PREPARED AND TESTED / MAINTENANCE WINDOW PENDING /
STATE PROTECTION PROCEDURE PENDING. Baseline develop
78de299b650ae7a8b66e73c5e6df6ae7aaccb935. O proprietário autorizou preparação e
atualização operacional coordenada, condicionando a intervenção à confirmação
expressa da janela de manutenção. A confirmação foi solicitada e segue pendente
nesta entrega.

Preflight de processos/serviços/tarefas/seletores e Windows Restart Manager,
observado em 2026-11-11 18:48 America/Bahia, encontrou zero processos relacionados,
zero serviços/tarefas correspondentes aos critérios pesquisados, zero listeners
nas portas do projeto examinadas e zero usuários identificados dos três recursos
DB/WAL/SHM registrados. A API consultada identifica usuários de arquivo e possui
esse limite de cobertura. A amostra temporal demanda nova confirmação na janela.

Runtime completo criado lado a lado em
%LOCALAPPDATA%/FinAnalytics/runtimes/sqlite3541-py314-20261111T221135Z, com base Python
própria e env/Scripts/python.exe. Python 3.14.0 x64, SQLite 3.54.1, SQLAlchemy 2.0.44
e aiosqlite 0.22.1 confirmados no novo processo. DLL efetiva sob base/DLLs do candidato,
com consultas reais por sqlite3/Core/aiosqlite/leitor Health em dados descartáveis.
65 testes passaram, pip check passou e smoke descartável retornou 200 em openapi/docs,
com Health desligado retornando 503. O candidato está PREPARED_NOT_SELECTED.

A proteção do estado depende de localizar o procedimento verificável de backup
aprovado. O registro histórico de backup frio DB/WAL/SHM foi localizado na memória
de continuidade, mas sua referência de execução anterior ficou indisponível e o
repositório examinado oferece somente requisitos gerais. O caminho do procedimento
foi solicitado ao proprietário. Os gates estão detalhados em IMPLEMENTATION_ROADMAP.md.

Seletores ativos e flag Health conservam o estado anterior de preparação. Nesta
execução houve inspeção de metadados/processos e criação do candidato, com testes
descartáveis. Proteção operacional, troca, retomada e reversão têm execução pendente.

## 2026-11-11 — Política B aprovada e atualização SQLite planejada

Decisão expressa do proprietário registrada em SECURITY_AND_GOVERNANCE.md,
seção POLÍTICA B — APROVADA para Health/Planning. Efeitos auxiliares legítimos do
wal-index/SHM são admitidos sob as condições de autenticação, certificado, leitura
restrita e runtime corrigido ali definidas. A medição do byte 104 conserva seu
alcance experimental.

Plano documental de atualização coordenada e reversão em IMPLEMENTATION_ROADMAP.md.
O inventário estático identificou engines sync/async do backend, consumidor Health,
escritas de autenticação convencional/metas/governança/importação, utilitários e
stores AI isolados. APScheduler consta nas dependências. A inicialização examinada
do backend e o launcher Windows configuram um processo Uvicorn. O registro de tarefas
de scheduler nessa composição ficou sem evidência no código examinado. Processos/handles ativos,
tarefas externas e aplicações de terceiros permanecem pendentes de confirmação
na janela futura. O inventário por código possui esse limite.

A última verificação efetiva dos runtimes, no checkpoint 3b0acc0, registrou SQLite
3.50.4 compartilhado pelos dois ambientes Python normais. SQLite 3.54.1 tem validação
experimental aprovada com 260 execuções e 12 fluxos Playwright. Adoção operacional
continua pendente de autorização. Certificado Health, revisão vigente, titularidade/
universo atual, guards descartáveis e flag desligada seguem na lista de gates.

Baseline desta entrega em develop, 3b0acc08956ed1d3a06b49dd7390d4c604d2a74d.
Alterações exclusivamente nos três documentos canônicos, com revisão de consistência
e git diff --check. O trabalho executado consistiu em consultas de código/configuração
versionada e Git. Testes e Playwright anteriores foram reutilizados como evidência.

## 2026-11-11 — SQLite 3.54.1 validado somente em processo experimental

Pacote oficial Windows x64 obtido com aprovação da ferramenta; SHA3-256 do ZIP
calculado e correspondente ao publicado. DLL extraída apenas em raiz descartável.
Python 3.14.0 -I -S carregou essa DLL, com caminho nativo identificado pelo Windows
e SELECT sqlite_version()=3.54.1 em sqlite3, SQLAlchemy, aiosqlite e no leitor Health.
Nenhuma instalação/DLL existente foi substituída; ambientes normais continuam 3.50.4.

65 testes passaram em cada combinação de SQLite 3.50.4/3.54.1 e SQLAlchemy
2.0.44/2.0.51: 260 execuções, 65 casos distintos. SHM conservou o comportamento
observado: read-mark[1] mudou no primeiro SELECT, sem mudança no banco/WAL do ensaio
isolado. Checkpoints/writers foram medidos separadamente. Playwright direcionado
com backend candidato real: 12 fluxos, 798x676 e 390x844, aprovados.

Estado EXPERIMENTAL VALIDATION PASSED / NO OPERATIONAL CUTOVER. A evidência supera
o bloqueio de obtenção registrado em 2026-11-10; não aprova a Política B, que continua
proposta, nem elimina outros gates de certificado/revisão/guard. Não se reproduziu
a corrida rara WAL-reset. Método, hashes, comparação e limitações em
IMPLEMENTATION_ROADMAP.md. Flag Health false; nenhum banco/certificado operacional,
LIVE, permits, importação, Engine, push ou deploy. Processos demonstrativos encerrados.

## 2026-11-10 — runtime SQLite e política SHM: resultado PARCIAL

Inspeção técnica sem conexão ao banco operacional confirmou Python 3.14.0 x64 e
SQLite 3.50.4 tanto no launcher padrão como no .venv. SQLAlchemy difere: 2.0.44 no
launcher, 2.0.51 no .venv; aiosqlite 0.22.1 em ambos. A DLL efetivamente carregada
é a do Python314 base, conferida pelo Windows, não pela versão de um pacote.

SQLite oficial 3.54.1 x64 foi selecionado como candidato com checksum publicado,
mas não foi obtido/carregado: download bloqueado no sandbox e execução autorizada
subsequente recusada. Não há aprovação de compatibilidade com SQLite corrigido.
Nenhuma instalação existente, DLL ou dependência foi substituída.

64 testes de WAL/read-only/SHM passaram em cada ambiente atual. A instrumentação
por fase identificou mudança no read-mark[1] durante SELECT, sem alteração de banco
ou WAL no ensaio isolado. Proposta A/B/C está em SECURITY_AND_GOVERNANCE.md, com
recomendação B condicional, ainda NÃO APROVADA. O runtime corrigido, política SHM e
demais gates operacionais permanecem pendentes. Nenhuma mudança funcional produtiva,
acesso financeiro real, certificado privado, ativação, LIVE, permits, push ou deploy.

## 2026-11-10 — compatibilidade WAL Health somente descartável

Leitor existente estendido para WAL com auxiliares previamente existentes,
legíveis e verificados no diretório descartável. mode=ro, query_only, authorizer,
snapshot por request, autenticação sem last_login e certificado V1 preservados.
Ausência/inacessibilidade/truncamento detectável de auxiliares implica recusa,
sem criação de fallback, immutable, conversão ou checkpoint pelo leitor.

218 testes backend direcionados e 39 frontend passaram. Playwright real: 18 fluxos
em 798x676 e 390x844, com WAL/backend/certificados sintéticos reais, sem overflow
ou requisições externas. Banco e WAL permaneceram iguais na medição isolada;
SHM foi alterado pelo leitor. Não existe garantia de imutabilidade de auxiliares.
Estratégia, reprodução e limitações em IMPLEMENTATION_ROADMAP.md e no owner de
segurança. Nenhuma mudança no frontend de produto ou nos Engines financeiros.

Operacional permanece bloqueado: restrição descartável intacta, flag desligada,
limite de SHM e runtime SQLite 3.50.4 anterior à correção WAL-reset documentados.
Impedimentos privados registrados na pré-ativação não foram reavaliados. Nenhum
arquivo operacional/certificado privado foi acessado nesta implementação.

## 2026-11-10 — pré-ativação Health/Planning, sem leitura financeira

Inspeção autorizada sobre develop em 724483e34157af96daec2a1d9ddada1124bbfef4.
Resultado C — BLOQUEADO POR CONDIÇÃO OPERACIONAL, com impedimento adicional B
de capacidade certificada. O cabeçalho SQLite indica WAL e os auxiliares WAL/SHM
existem. Quiescência não foi comprovada; nenhuma conexão SQLite foi aberta.

O candidato certificate.json na raiz privada tem assinatura V1 válida, mas expirou
em 2026-11-08 e não contém health.goal_budget.read. Diferentemente da observação
anterior, o caminho configurado agora existe: seu certificado distinto passou no
verificador V1, com validade até 2026-12-01, instalação/geração/conexão e identidade
técnica do arquivo compatíveis. Também não contém a capacidade Health. Foi localizada
revisão privada documentalmente correspondente; atualidade do inventário e titularidade
no banco não foram consultadas nem confirmadas. Não se presume autorização Health
a partir das capacidades Pierre ou da correspondência documental.

PLANNING_HEALTH_READ_ONLY_ENABLED permanece false. Guards descartáveis, certificados,
configuração e banco foram preservados. Procedimento, limites da evidência e ações
mínimas estão na seção de pré-ativação em IMPLEMENTATION_ROADMAP.md. Nenhum piloto,
emissão/renovação, manutenção SQLite, parada de processos, LIVE, permits, push ou deploy.

## 2026-11-10 — remediação técnica Health read-only

Implementados conexão SQLite mode=ro/query_only/authorizer e autenticação de
leitura sem update_last_login, com certificado V1 e token restrito de até 15 minutos.
Login convencional preservado. Flag PLANNING_HEALTH_READ_ONLY_ENABLED default false,
development/SQLite descartável obrigatórios. Operacional continua bloqueado.
WAL e auxiliares são recusados antes da abertura; não houve manutenção de banco.

Inspeção somente de metadados identificou certificate.json no diretório privado
previsto, enquanto o caminho configurado continua ausente. Validade, assinatura,
capacidades e conteúdo desse candidato não foram examinados. Nenhuma emissão real.
Regressões e limites estão em IMPLEMENTATION_ROADMAP.md e no owner de segurança.
Interface e Engines financeiros preservados. Nenhum acesso ao SQLite operacional,
LIVE, dispatch, permits, importação Pierre, push ou deploy.

## 2026-11-09 — piloto Health local read-only com pré-requisito ausente

O proprietário autorizou um piloto operacional temporário e limitado ao consumidor
GOAL/HEALTH_SAVINGS_AMOUNT. A preparação partiu de fb5d09105751f6ad96e2c11a798339a30d696d8a.
Estado REAL PILOT BLOCKED / NO OPERATIONAL ACTIVATION. O arquivo de certificado
configurado está ausente; o marcador de instalação existe e é JSON legível.
Assinatura, capacidades, validade, titularidade e universo operacional não puderam
ser confirmados. Foi solicitado somente o caminho do certificado/revisão privada
vigente. Nenhum certificado foi emitido ou substituído.

O bloqueio descartável permanece intacto. Não houve conexão ao SQLite operacional,
consulta Health real, login operacional ou alteração de configuração local.
40 testes descartáveis e sete fluxos Playwright de regressão passaram. Processos
de teste encerrados. Limites da infraestrutura read-only e continuidade mínima
estão em IMPLEMENTATION_ROADMAP.md. A autorização recebida permanece limitada ao
piloto descrito pelo proprietário, sem liberação permanente ou produção.

## 2026-11-09 — Health GOAL certificado em ambiente descartável

O proprietário aprovou expressamente a interface Health → orçamento no escopo
demonstrado, sujeito a revisões futuras. A aprovação é declaração do proprietário.
A integração autorizada nesta tarefa reutiliza o certificado V1 do ledger com
capacidade explícita health.goal_budget.read. O read genérico Pierre permanece
insuficiente. O endpoint existente autoriza antes de B5/B7 e das fontes, com
sessão/snapshot de leitura compartilhados. DTO e cálculo R6.5 preservados.
Emissão, verificação e endpoint continuam limitados a development/SQLite
descartável. Certificados privados e banco operacional não foram consultados.
Testes e demonstração atualizados usam certificados e transações sintéticos.
Detalhes em SECURITY_AND_GOVERNANCE.md e IMPLEMENTATION_ROADMAP.md. Registros
anteriores de bloqueio e aceitação pendente descrevem seus checkpoints.
Ativação operacional, LIVE e produção seguem sem autorização.

## 2026-11-09 — Health no orçamento preparado para aceitação humana

O fluxo descartável foi conferido em desktop/mobile com cópia explícita, aviso de
substituição, edição USER_OVERRIDE e cálculo A/B. A interface esclarece fechamento
temporal, sem atestar conciliação. Aceitação humana desta funcionalidade pendente.
20 testes backend e 38 de componente passaram, com quatro fluxos complementares
Playwright. O roteiro, pendências e limites estão em IMPLEMENTATION_ROADMAP.md.

Leitura operacional permanece bloqueada. Health consolidado/B5 usa o guard de
identidade single-user, sem integração ao certificado do ledger. O contrato
Pierre existente não cobre automaticamente Health/Planning/R2. A futura ponte
exige autorização específica de escopo e implementação testada sobre dados
descartáveis antes de habilitação. Nenhum certificado privado ou SQLite operacional
foi consultado. Engines, permits, cache Gemini e políticas atuais preservados.

## 2026-11-09 — referência mensal Health no orçamento de metas

A entrega foi autorizada e implementada para dados sintéticos/descartáveis.
O endpoint autenticado /planning/goals/budget-context reutiliza GOAL B5/B7 e
retorna somente HEALTH_SAVINGS_AMOUNT com elegibilidade decidida no servidor.
O cartão no orçamento de metas permite cópia explícita e edição manual com origem
preservada. Fonte CLOSED_PERIOD, competência compatível e passada, valor disponível
e proveniência válida são exigidos. Zero legítimo é preservado.
O consumidor aceita somente development com SQLite descartável reconhecido.
Ativação operacional e produção seguem sem autorização.
243 testes backend, 53 frontend, verificações estáticas, Python, build padrão
38 rotas e 12 fluxos Playwright desktop/mobile passaram. A troca de identidade foi
verificada em unitários/backend. E2E usou uma identidade no escopo single-user.
Aceitação humana desta funcionalidade pendente. Contrato e demonstração em
IMPLEMENTATION_ROADMAP.md, evidência em evidence/HEALTH_GOAL_BUDGET_CONTEXT_2026-11-09.json.

## 2026-11-09 — piloto simulado aceito e próximo pacote delimitado

R4-G.1–R4-G.8 e sua consolidação visual foram aprovados expressamente pelo
proprietário no escopo demonstrado do commit c77c0c7da28a7d9a546830077ecf25008c11f2ae,
sujeitos a revisões futuras. Evidência de aceitação humana relatada pelo
proprietário registrada em AI_AND_LLM.md. O ciclo simulado está encerrado.
R4-G completo permanece NOT COMPLETE. LIVE e produção permanecem NOT AUTHORIZED.
Registros anteriores de aceitação pendente descrevem seus respectivos checkpoints.

A próxima entrega proposta é uma referência mensal de poupança realizada do
Health no orçamento de metas existente, via contexto GOAL já permitido por R2.
O contrato mínimo, dependências e critérios estão em IMPLEMENTATION_ROADMAP.md.
Estado PROPOSED / AWAITING SPECIFIC IMPLEMENTATION AUTHORIZATION. Esta tarefa
registrou decisões e preparou esse pacote com validação documental.

## 2026-11-09 — roteiro consolidado R4-G para aceitação humana

O painel existente oferece oito exemplos nomeados e uma legenda de interpretação,
reutilizando as fixtures e os cenários R4-G.1–R4-G.8. Foram aprovados 63 testes do
componente, TypeScript, ESLint, build padrão com 38 rotas e 16 passos Playwright
nos viewports 798x676 e 390x844, com retorno inicial e reload complementares.
Procedimento local descartável e checklist do proprietário em AI_AND_LLM.md.
Aceitação humana aprovada pelo proprietário no escopo demonstrado em 2026-11-09,
sujeita a revisões futuras. Escopo financeiro, guardas e autorização geral R4-G
preservados. Próximo passo proposto detalhado na fila canônica.

## 2026-11-05 — R4-G.8 same-Goal priority transition implemented

The seventh closed synthetic fixture demonstrates the actual R6.5 precedence:
target and current are both absent; supplying only target_amount=100.00 changes
TARGET_MISSING to CURRENT_AMOUNT_MISSING on the same Goal. It stays UNAVAILABLE
with comparison=null; only the unchanged available Goal reaches the Engine.
Budget, allocations, identities, legitimate zero and temporal nulls are preserved.
This is defensive domain fixture coverage; persisted readers still require a
target. Planning shows before/after and the pre-existing lower-priority deficiency,
with structured rejection diagnostics and no complete-recovery claim. Prior G.1–G.7
oracles are unchanged except additive catalogs. 280 backend / 97 frontend tests,
36 desktop/mobile Playwright flows, static/Python checks and standard 38-route
Turbopack build passed. Human acceptance pending. No LIVE, permits, financial
writes, Engine/Pierre/operational SQLite changes, push or deploy. Full R4-G remains
NOT AUTHORIZED / NOT COMPLETE; no R4-G.9. Consolidate the existing visual experience
and obtain human acceptance before considering more fixtures. See AI_AND_LLM.md
and `evidence/R4_G_8_BLOCKER_TRANSITION_2026-11-05.json`.

## 2026-11-05 — R4-G.7 partial recovery implemented

The sixth closed fixture uses three synthetic R6.5 Goals: one remains calculable
with zero results, one recovers after explicit current_amount=10.00, and one stays
UNAVAILABLE/CURRENT_AMOUNT_MISSING with comparison=null. Before/after are actual
service outputs, not persistent states. Budget and allocations remain unchanged.
Planning shows the remaining impediment alongside recovered results. Existing
structured/factual validation rejects complete-recovery claims, omitted reasons,
null replacement, invented comparisons and stale resolved impediments. Unsupported
claims remain unapproved. G.1–G.6 oracles, Gemini cache and Fake explanation are
preserved. 264 backend / 89 frontend tests, 36 desktop/mobile Playwright flows,
TypeScript/ESLint/Python/diff checks and the standard 38-route build passed.
Human acceptance pending; no LIVE, permits, financial writes, Engine/Pierre/
operational SQLite changes, push or deploy. Full R4-G remains NOT AUTHORIZED /
NOT COMPLETE. See AI_AND_LLM.md and `evidence/R4_G_7_PARTIAL_RECOVERY_2026-11-05.json`.

## 2026-11-04 — R4-G.6 availability recovery implemented

The fifth closed comparison fixture reuses G.5 before-state and supplies only
synthetic current_amount=10.00 to the same Goal. The unchanged R6.5 service
returns AVAILABLE, no impediment, wealth 610.00 and target achieved in two months
for A/B. The other Goal retains zero results and null times; budget/allocations
remain unchanged. Planning separates before/after, A/B and simulated adapters.
Premature recovery, invented results, stale impediments, missing fields, invalid
types and unsupported assertions are diagnosed without publishing bad content.
244 backend / 80 frontend tests, 34 desktop/mobile Playwright flows, static/Python
checks and the standard 38-route Turbopack build passed. No cached-font alternative
was required. Human acceptance remains pending. No LIVE, permits, financial writes,
Engine/Pierre/operational SQLite changes, push or deploy. Full R4-G remains
NOT AUTHORIZED / NOT COMPLETE. See AI_AND_LLM.md and
`evidence/R4_G_6_RECOVERY_2026-11-04.json`.

## 2026-11-04 — R4-G.5 unavailable Goal and zero handling implemented

A fourth closed test fixture uses the unchanged R6.5 service: one calculable zero
Goal and one CURRENT_AMOUNT_MISSING Goal with comparison=null. A/B each allocate
50.00 within a 1000.00 budget, retaining the unavailable Goal's planned allocation.
Planning differentiates zero, Indisponível and rejected/unsupported adapter output.
Absent comparison keys, invented amounts/time/comparisons and numeric coercion are
rejected; legitimate null does not reject an adapter. Prior oracles are preserved.
227 backend / 71 frontend tests, TypeScript/ESLint/Python/diff checks and 28 local
HTTP Playwright flows passed. Controlled Webpack production build with real cached
Inter fonts passed 38 routes; default Turbopack remains blocked by Google Fonts
connectivity. No production configuration was changed. Human acceptance pending.
No LIVE, permits, financial write, Engine/Pierre/operational SQLite change or
push/deploy. Full R4-G remains NOT AUTHORIZED / NOT COMPLETE. See AI_AND_LLM.md
and `evidence/R4_G_5_UNAVAILABLE_2026-11-04.json`.

## 2026-11-04 — R4-G.4 simulated redistribution effects implemented

A third closed test fixture reuses the unchanged R6.5 service and existing
redistribution oracle: A=50/100, B=100/50 for two fictional Goals, 1000.00 budget,
150.00 allocated per distribution, no excess. Planning separates financial A/B
service results from simulated offline/online adapters. Per-Goal wealth, growth,
contributions, achievement and Engine deltas preserve signs and nulls. Nested
responses are checked; swapped distributions, changed deltas and invented times
are rejected. This is service-based test evidence, not new formal certification.
R4-G.1/G.2/G.3, Gemini cache and personal Fake explanation are preserved.
191 backend / 66 frontend tests, static/build checks and 52 desktop/mobile
Playwright scenario flows passed. Human acceptance remains pending. No LIVE,
permits, financial write, Engine/Pierre/operational SQLite change or push/deploy.
Full R4-G remains NOT AUTHORIZED / NOT COMPLETE. See AI_AND_LLM.md and
`evidence/R4_G_4_EFFECTS_2026-11-04.json`.

## 2026-11-03 — R4-G.3 second synthetic fixture implemented

The existing comparator now supports closed R6.4/R6.5 selection. The R6.5 budget
fixture uses GoalBudgetPreviewService/ScenarioComparisonEngine and the existing
250-budget / 300-allocation / 50-excess independent oracle. A/B are deliberately
identical and valid; no required-contribution rule is transported from R6.4.
Per-contract fields, sources, invariants and rejections appear in Planning;
unknown support remains distinct from contradiction. R6.4/G.2 behavior and Gemini
recovery are preserved. 162 backend / 62 frontend tests, static/build checks and
30 real-local-contract Playwright scenario flows passed at desktop/mobile sizes.
Human acceptance remains pending. No LIVE, permits, financial write, Engine/Pierre/
operational SQLite change or push. Full R4-G remains NOT AUTHORIZED / NOT COMPLETE.
See AI_AND_LLM.md and `evidence/R4_G_3_R65_2026-11-03.json`.

## 2026-11-03 — R4-G.2 simulated rejection slice implemented

The existing read-only comparison now exposes closed valid/invalid response
scenarios, strict structural and exact factual diagnostics per adapter against
the unchanged R6.4 oracle. Unsupported statements are distinct from contradictions;
rejected/unsupported prose is withheld. The Planning selector/cards were verified
through real local HTTP contracts at 798x676 and 390x844. 63 backend / 51 frontend
tests and static/build checks passed; human acceptance remains pending.
No LIVE, dispatch, permits, financial writes, Engine/Pierre/cache changes or push.
Default-off development gate remains. Full R4-G is NOT AUTHORIZED / NOT COMPLETE.
Contract: AI_AND_LLM.md; evidence: `evidence/R4_G_2_REJECTIONS_2026-11-03.json`.

## 2026-11-03 — R4-G.1 simulated slice implemented

An independently default-off development flag exposes the authenticated, fixed
R6.4 fixture comparison on the existing Planning page. Two pure simulated
adapters display the same certified-oracle facts and a predefined editorial
difference, without network, AI dispatch, permits or operational DB access.
The desktop/mobile E2E and pertinent tests passed. This is not a model quality
ranking or authorization/completion of the full R4-G. See AI_AND_LLM.md and
`evidence/R4_G_1_SIMULATED_2026-11-03.json`. Human acceptance is pending.

## 2026-11-03 — recovery deadline visible behavior

The laboratory no longer leaves an explanation displayed past its indicated
expiry until the next query. A timer and visible-tab check remove it and offer
manual read-only verification. Backend TTL/ownership, permits and personal Fake
explanation are unchanged. The bounded desktop/mobile E2E and component checks
passed; see AI_AND_LLM.md and `evidence/PLANNING_LAB_EXPIRY_UI_2026-11-03.json`.
R4-G execution and human acceptance are not declared approved by this correction.

## 2026-11-03 — R6-AI-PLANNING-04

The synthetic Gemini laboratory now retrieves its latest approved response per
authenticated identity from bounded process memory for ten minutes. Reads require
development/flag/authentication, not an inference permit, and perform zero dispatch
or ledger writes. Restart/eviction/expiry returns explicit unavailability. The old
LIVE output was not reconstructed. Future responses are cached only after final
audit success. Personal Fake explanation and production/default-off policy remain.
See AI_AND_LLM.md and `evidence/R6_AI_PLANNING_04_2026-11-03.json` for checks and limits.

## 2026-11-03 — Planning Gemini laboratory LIVE accepted once

The unchanged `3ff3ee4` application passed 17 simulated Playwright E2E checks and
one owner-authorized real synthetic generation through the existing Planning UI.
Gemini 3.5 Flash-Lite: HTTP 200, 1737 ms provider latency, 218 input/205 output
tokens, exact financial fixture validation PASS. Final durable audit and read-only
HMAC reopen PASS; permit consumed, second execution blocked. Current Free Tier and
key/project matching are owner-reported visual evidence, not agent-observed account
or invoice verification. The initial blocked checkpoint below is historical.
See AI_AND_LLM.md and `evidence/R6_AI_PLANNING_03_LIVE_2026-11-03.json`.
No application code changed, no operational financial data was transmitted and the
normal default-off/LOCAL_ONLY configuration remains. Production AI is disabled.

## 2026-11-03 — R6-AI-PLANNING-03

The existing Planning page now includes a separately gated synthetic Gemini
laboratory, model models/gemini-3.5-flash-lite only, fixed compact R4 fixture,
explicit consent, existing guard and durable audit, strict factual gates and
persistent one-use authorization. The personal projection explanation remains
Fake-only. Default off; production refuses. Simulated HTTP/SDK and visual checks
passed; LIVE is blocked pending current private account/permit provisioning and
billing continuity evidence. No remote generation occurred. The canonical
contract/reproduction is in AI_AND_LLM.md; detailed technical evidence is in
evidence/R6_AI_PLANNING_03_2026-11-03.json. Operational financial AI remains disabled.


**Status:** `VERIFIED CURRENT TRUTH`

**Updated:** 2026-11-01 — R4-D.3-R2 closed; compact generation completed but exact-value validation failed

This document describes what exists now. Future product architecture belongs to
`MASTER_PLAN.md` and `ARCHITECTURE.md`; execution order belongs to
`IMPLEMENTATION_ROADMAP.md`.

TSK-R4-D.3 adds the isolated `OllamaAIProvider`, its executable synthetic demo
and HTTP-mocked tests over unchanged R4 contracts. `LOCAL OLLAMA ADAPTER =
IMPLEMENTED / TESTED`; `AI RUNTIME = PROVIDER ADAPTER AVAILABLE / OPERATIONAL
DISPATCH NOT ACTIVATED`. The later R4-D.3-R2 round is now closed with
`R4-D.3 = ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`. Shared load/generation
options eliminated the R1 runner reload. One compact call completed in 51.085s:
320 input tokens, 45.55993s prefill; 178 output tokens, 5.347156s generation.
JSON/schema/authorized sources passed, but exact fixture values failed
OUTPUT_SOURCE_INVALID / synthetic_values. The result was rejected and the full
call skipped. There was no retry or limit increase. During preparation the
service restarted externally as Ollama 0.40.13; the agent performed no update.
The loaded model was unloaded and the preexisting server/app preserved. No
automatic further Qwen round is planned; latency and strict fidelity are backlog.
The full evidence, command, fixture limitations and resource snapshots belong
to [AI_AND_LLM.md, R4-D.3 execution record](AI_AND_LLM.md#23-r4-d3-local-adapter-execution-record--2026-11-01).
Automated validation: **67 adapter/demo tests + 77 R4-A/B/C regressions = 144
passed**. From the repository root, using the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_ollama_provider.py tests/unit/test_ai_runtime_contracts.py tests/unit/test_ai_runtime_tools.py tests/unit/test_ai_runtime_audit_telemetry.py -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m py_compile backend/integrations/ai/ollama_provider.py backend/integrations/ai/ollama_synthetic_demo.py tests/unit/test_ollama_provider.py
git diff --check
```

Compilation and diff checks pass; no type checker is installed/configured for
this boundary. No full financial suite was run. Operational SQLite, private
sidecars, accounts, transactions and governance were not accessed or changed;
the operational state/counts/certification supplied in the request remain
user-reported evidence. R4-F guard/durable-audit integration is the next bounded
operational concern, subject to its existing gates and separate authorization.

TSK-SEC-LEDGER-A-ACCOUNT-IDENTITY-COLLISIONS now has state
`SEC-LEDGER-OWNERSHIP-A = COLLISION FIX COMMITTED LOCALLY / OPERATIONAL CERTIFICATION PENDING`.
`PIERRE IMPORT = SYNTHETICALLY VALIDATED / REAL ACCEPTANCE PENDING`.
The base was confirmed as clean `develop`, empty index, HEAD
`684f2532c4208194330edea8a409b321483c58a4`. The owner authorized exactly one local
commit of the nine paths in TSK-SEC-LEDGER-A-COLLISION-CHECKPOINT, with that HEAD
as its direct parent and message `fix(security): support composite Pierre account identities`.
No push or deploy was performed. The operational database and private sidecars were not
opened or modified. Operational counts and relationships supplied by the owner
are user-reported evidence only; they are not independently verified or certified
by this task.

Confirmed cause: `inventory()` incorrectly required globally unique account
external IDs despite the existing `(provider, external_id)` primary key. Removing
that check alone would expose the importer's last-wins map by ID. The fix keeps
every exact key, requires individual account evidence plus an explicit signed
same/distinct decision for every colliding pair, and requires a separate exact
namespace binding for import. Equivalence never merges keys or moves historical
transactions. Unknown accounts, incomplete decisions, tampering, revocation,
transaction-ID ambiguity, orphan references and foreign category namespaces
remain denied. Both mounted imports use the corrected pipeline; governance
filters reject ambiguous ID-only account selection, and read DTOs expose the
account namespace. The existing name/classification/audit lookups already use
composite keys. No schema, migration, Engine, JWT, runtime or launcher change was
needed. The complete contract, offline procedure and residual limits are owned
by `SECURITY_AND_GOVERNANCE.md`, account identity collision compatibility section.

Final synthetic validation: **226 passed, 331 deprecation warnings, no failures,
errors or skips**, including **134 local-ledger cases (45 added cases)** plus
legacy financial-route security, Pierre client, historical import service and
recurring-income ledger-reader regressions. All financial fixtures are disposable
SQLite; provider/HTTP boundaries are simulated. Seven identities, two equivalent
pairs, one distinct pair, an additional unrelated-by-contract account, lowercase
history, empty uppercase accounts, linked audits, RAW/governance preservation,
idempotence and complete rollback are covered. Offline prepare/certify tests
verify unchanged synthetic database bytes; CLI actions were never run against
the operational environment. `git diff --check` passed. No general audit or
frontend suite was repeated for this backend-only change.

The collision checkpoint reuses those 226 passing tests, including 45 new cases;
the complete nine-file diff and identity/certification gates were reviewed without
a concrete discrepancy requiring another test run. Only the two canonical
documents were adjusted for checkpoint status and exact offline resumption
instructions; the validated implementation and tests are unchanged. The remote
develop SHA was directly confirmed as
`3fb97d3f9f033764b1b2d477650de6fea888f32d` before committing. The checkpoint does
not execute init, prepare, certify or revoke and does not activate import.

Validation command, from the repository root with the existing approved Python
3.14 runtime:

```powershell
& "$env:LOCALAPPDATA/FinAnalytics/runtimes/sec-dep-c-py314-0803511/Scripts/python.exe" -m pytest tests/unit/test_local_ledger_restore.py tests/unit/test_legacy_financial_route_security.py tests/unit/test_pierre_client.py tests/unit/test_pierre_import_service.py tests/unit/test_recurring_income_ledger_reader.py -q -p no:cacheprovider --basetemp=.pytest_tmp/account_identity_final
```

Next operational step remains pending: with the application stopped, retain the
existing installation marker and prepare a **new** private review file; do not
run init again. The owner must review all seven keys and all three collisions,
confirm the connection's import namespace independently for each repeated ID,
and leave the seventh account's broader relationship uncertified. If connection
routing cannot be established, import remains unavailable. No real certificate
or real financial import has been validated.

TSK-SEC-LEDGER-OWNERSHIP-A-RESTORE implements the owner's explicitly approved
Alternative A without a financial schema migration. Before the identity fix,
the checkpoint state was
`SEC-LEDGER-OWNERSHIP-A = INDEPENDENTLY REVIEWED / MINOR-01 REMEDIATED / COMMITTED LOCALLY / LOCAL CERTIFICATION PENDING`;
`SEC-AUTH-LEGACY-ROUTES = CONDITIONAL ACCESS ONLY / OWNERSHIP REQUIRED`.
The versioned offline-reviewed certificate binds user, installation/database file,
connection and exact account keys; absent/inconsistent certification fails closed.
Both mounted Pierre import routes now share authorization, complete-set validation
and one atomic RAW/governance-preserving ledger + provenance-run transaction.
Read/Governance paths are conditional; installments remain denied pending a
scoped provider contract, and Pierre run rollback cannot pretend to undo imports.
The frontend import button propagates authorization/failure and only records a
successful sync after success. No real certificate, import, login, migration,
runtime/launcher/JWT change, push or deploy occurred. The local checkpoint was
separately authorized by TSK-SEC-LEDGER-A-MINOR01-CHECKPOINT. Operator procedure,
limits and route ownership are in `SECURITY_AND_GOVERNANCE.md`; ADR-031 records
the architectural approval only. Synthetic validation and operational acceptance
are separate; the latter remains pending.

The owner reported the independent review as APPROVED WITH CONDITIONS (0 blocking,
0 material, 2 minor, 2 informational); that review was not rerun here. MINOR-01
now treats explicit null like omission for account_name, account_type, category
and original_description, preserving existing values and reviewed account
fallbacks without inventing new ownership. MINOR-02 remains deferred and is
nonblocking for operational certification by the owner's decision.
Checkpoint validation: **22 new regression cases passed**; **171 passed,
1 deselected, 194 deprecation warnings** across test_local_ledger_restore,
test_legacy_financial_route_security, test_pierre_client and
test_pierre_import_service. The offline CLI procedure test was deliberately
deselected: no init/prepare/certify/revoke action was executed in this checkpoint.
Tests used disposable synthetic SQLite and fake providers, with the real mounted
FastAPI authorization boundary. No frontend change was made in this checkpoint;
the earlier frontend evidence below is retained, not reexecuted.
`PIERRE IMPORT = IMPLEMENTED / REAL OPERATIONAL ACCEPTANCE PENDING`.

Validation on 2026-10-31 used the existing approved Python 3.14 runtime:
**242 passed, 181 warnings, 0 failed/errors/skipped** across 10 selected backend
files, including 67 new local-certification/restore cases. The actual mounted
FastAPI application retained real JWT and certification dependencies; only
disposable database boundaries and provider transports were replaced. Selection:
`test_local_ledger_restore`, `test_legacy_financial_route_security`,
`test_pierre_import_service`, `test_pierre_client`, `test_smart_context_ownership`,
`test_jwt_service`, `test_jwt_auth_boundary`, `test_database_bootstrap_safety`,
`test_recurring_income_ledger_reader`, and `test_wealth_home_api` under
`tests/unit/`, with `python -m pytest -q -x -p no:cacheprovider` and dedicated
workspace-local `--basetemp=.pytest_tmp/ledger_restore_verified`.
Warnings remain visible (Pydantic Config, datetime/dateutil and
Starlette/HTTPX/AnyIO deprecations); this is not a full-backend-suite claim.
The complete frontend suite passed **301 tests / 36 files**, including nine new
rendered-button/catalog/history cases. The final focused frontend rerun passed
all nine. TypeScript and the webpack production build passed with 38 generated
pages; the preexisting Recharts SSR size warning remains. Affected-file ESLint
passed with **0 errors / 22 warnings** (existing unused symbols/effect dependencies).
No dependency installation or historical 1339-test rerun occurred.

Real `.env` files were not edited and the operational database was not queried
or imported by this implementation task. An attempted read-only SHA-256 check of
`database/fin_analytics.db` was blocked by an existing file-in-use condition; no
process was stopped and no SQLite access was attempted to work around it. Thus
there is no claim of a complete before/after byte-hash verification of the active
database. Financial-preservation evidence here is synthetic transaction rollback,
idempotence, RAW/Decimal/governance/audit assertions and isolated test configuration,
not an operational import or a live-data certification.

The following publication paragraph is historical evidence predating runtime
history reconciliation and this local implementation:

When remote `develop` confirms the isolated publication commit containing this
reconciliation, SEC-AUTH-LEGACY-ROUTES is
`PARTIALLY MITIGATED / INDEPENDENTLY REVIEWED / COMMITTED / PUSHED / OWNERSHIP PENDING`;
until then publication remains pending. The isolated line reapplies the security
commits, excludes launcher commit `b754e6e`, and leaves original local checkpoint
`8578307` intact. The histories require separate future reconciliation; local
`develop` is not thereby synchronized. The five operations remain blocked,
ownership is not certified, `INF-SEC-LEGACY-01` remains open, and no deploy or
global security approval follows. See `SECURITY_AND_GOVERNANCE.md` for details.

The following paragraph records the prior local checkpoint state:

TSK-SEC-AUTH-LEGACY-ROUTES is **PARTIALLY MITIGATED / OWNERSHIP PENDING**.
When both authorized local checkpoint commits exist, its state is
`PARTIALLY MITIGATED / INDEPENDENTLY REVIEWED / COMMITTED LOCALLY / PUBLICATION PENDING / OWNERSHIP PENDING`;
until then, the checkpoint is incomplete. At the original implementation
preflight, the changes were local and uncommitted on `develop` at
`b754e6e3665bb0a644d7c06edd1cb79473633468`.
The five actually mounted legacy operations (GET accounts, transactions,
categories, dashboard; POST pierre/import) reproduced unauthenticated and
invalid-Bearer HTTP 200 on synthetic fixtures. Both routers now reuse
`get_current_user` and deny authenticated access with 403 because their raw
ledger/import scope has no certified ownership contract. Missing/invalid/
refresh credentials return 401; inactive users retain existing 400 behavior.
No ownership or schema was invented. These capabilities are intentionally
unavailable pending an explicit scope decision; existing frontend consumers
are affected. New HTTP coverage: 54 tests; with JWT: 120 passed; expanded
56-file regression: 1339 passed, 218 warnings, zero failures/errors/skips.
OpenAPI changes only five OAuth2 security requirements; 61 paths / 65 operations
and financial schemas are preserved. The prior launcher line-ending deviation
and bytes remained intact at implementation validation. No real provider/import/
database, Engine, frontend, runtime, push or deploy change occurred in that task.
The owner reports independent approval with three informational findings:
`INF-SEC-LEGACY-01`, `INF-SEC-LEGACY-02`, and `INF-SEC-LEGACY-03`.
Ownership, review details, consumer impact, reproducible evidence and limits are owned by
`SECURITY_AND_GOVERNANCE.md`; global security is not approved and
SEC-JWT-LEGACY remains independent.

TSK-SEC-JWT-01 is `REPRODUCED / IMPLEMENTED / VALIDATED / COMMITTED / PUSHED`;
functional commit `79c7280ce6eb6a8ab362759ac4d884264b4be8ff`, documentary
commit `1684ecc57dd66ff0280a31bb6d5688645b26c503`. The pre-fix baseline accepted refresh JWTs as
access Bearers (HTTP 200) and returned 500 for malformed textual UUID subjects.
New access tokens explicitly declare their purpose; the shared HTTP boundary
rejects refresh/invalid types and malformed subjects with 401, retaining valid
legacy access sessions and the existing inactive-user policy. Focused coverage
passed 66 tests (11 warnings); expanded regressions passed 1,156 (121 warnings)
with five temporary-directory setup errors, then those five passed on isolated
retry. The checkpoint reran the same 43-file selection in one process:
`1161 passed, 121 warnings, 0 failed, 0 errors, 0 skipped`; no full-suite or
global-security approval is claimed. `SEC-JWT-LEGACY — REMOVAL PENDING` tracks
the compatibility branch without an automatic cutoff. Reproduction,
commands, limitations and legacy sunset policy are owned by
`SECURITY_AND_GOVERNANCE.md`. The Journey A publication below predates this
published security checkpoint; operational R4 remains separately gated, `LOCAL_ONLY`
remains the default and R7 is not started.

SEC-DEP-C is `VALIDATED / CHECKPOINT PENDING`, with local uncommitted manifest
changes. The owner's runtime decision retains ordinary CPython 3.14.0 Windows
AMD64. Selected pins: FastAPI 0.139.2, Starlette 1.3.1, Pydantic 2.13.4,
settings 2.14.2, pandas 2.3.3, SQLAlchemy 2.0.44, multipart 0.0.31,
pytest 9.0.3 (separately authorized) and pytest-asyncio 1.4.0. All other direct
pins are retained. A newly created outside-repo venv installed the complete
manifest without copying main packages: 77 wheel distributions plus bootstrap
pip, `pip check` clean. Runtime/app/TestClient imports and lifespan passed.
Focused validation returned `133 passed, 26 warnings`; the exact 51-file
regression returned `1243 passed, 125 warnings` in one process. Both have
0 failed/errors/skipped. The unchanged nine Starlette tests pass, including
urlencoded rejection; four new canaries preserve pandas provider behavior and
sync/async SQLite Decimal/transaction behavior. Complete OpenAPI JSON matches
the fresh baseline (61 paths / 65 operations), not only its counts.

The main venv remains unchanged at the same 117 distribution versions; its
Starlette 1.1.0 remains vulnerable pending separately authorized rollout.
Candidate OSV queried 78 distributions: 16 alias records / 8 GHSA records across
the already-known ecdsa, python-jose and bootstrap pip findings; no matches for
the altered families. Existing applicability qualifications and A's 122-match
inventory remain preserved. SEC-DEP overall remains `PARTIALLY REMEDIATED /
LOCAL CHANGES`, not global security approval. No stage, commit, push, deploy,
financial code/schema, frontend, JWT or main-env change occurred. Details and
commands are in `SECURITY_AND_GOVERNANCE.md`.

At SEC-DEP-B's historical checkpoint the state was `BLOCKED / REQUIRES DECISION`.
Both proposed framework combinations
resolve their framework-only subsets, but full clean Python 3.14 installations
fail building the unchanged pandas 2.1.1 pin (no matching wheel; Meson cannot
find Visual Studio's vswhere.exe). The unchanged SQLAlchemy 2.0.21 pin also
fails a standalone import under Python 3.14. No framework/Pydantic/scientific
pin was promoted into requirements.txt; the prior multipart 0.0.31 edit and
multipart test remain byte-identical to SEC-DEP-A's preflight snapshot.
The new nine-case Starlette regression reproduces two failures on main 1.1.0
and passes all nine on a fresh framework-only 1.3.1 probe. This is component
evidence, not application/OpenAPI/51-file validation. Those gates were not run
because the clean full-manifest gate failed. The main venv remains unchanged;
the dependency/runtime decision matrix is in `SECURITY_AND_GOVERNANCE.md`.

At SEC-DEP-A's historical checkpoint, SEC-DEP was `PARTIALLY REMEDIATED /
LOCAL UNCOMMITTED CHANGE`: only the declared
multipart pin changes from vulnerable `0.0.6` to `0.0.31`, the lowest version
outside all nine current maintainer/GHSA advisory ranges. The main virtualenv
already contains `0.0.32` and remains unchanged. A disposable Python 3.14 clone
preserved all 117 installed distribution versions except multipart, and passed
`pip check`, 80 focused tests (12 warnings), and 1,243 selected regressions in
51 files (122 warnings; 0 failures/errors/skips), including the prior 43-file
JWT selection and Health. OpenAPI is identical: 61 paths / 65 operations.
This validates the installed-stack replica, not a clean requirements install:
the declared Pydantic/settings pins remain unsatisfiable. A bounded probe also
confirmed Starlette 1.1.0 ignores urlencoded field/part limits. Neither that
framework finding nor the other OSV version matches is remediated here.
Evidence, sources, distribution-only inventory, applicability and next approval
boundary are owned by `SECURITY_AND_GOVERNANCE.md`; SEC-DEP is not closed.

## Current milestone

| Phase | Current status |
|---|---|
| 10.4 FIRE | `VALIDATED / CLOSED` |
| 10.5-A Portfolio Intelligence audit | `AUDIT COMPLETE / USER DECISIONS RESOLVED` |
| 10.5-B Portfolio Intelligence contract lock | `PAUSED / PENDING WEALTH OS REALIGNMENT` |
| 10.R0 realignment audit | `AUDIT COMPLETE` |
| 10.R1 architecture/docs | `ARCHITECTURE / DOCUMENTATION LOCKED` |
| 10.R2-A Smart Financial Context contract | `CONTRACT LOCKED / IMPLEMENTATION READY` |
| 10.R2 Smart Financial Context | `IMPLEMENTED / VALIDATED / CLOSED` |
| 10.R2-B1 persistence/ownership | `IMPLEMENTED / VALIDATED` |
| 10.R2-B2 declared Profile API | `IMPLEMENTED / VALIDATED` |
| 10.R2-B3 recurring income evidence engine | `IMPLEMENTED / VALIDATED` |
| 10.R2-B4 income decision state/API | `IMPLEMENTED / VALIDATED` |
| 10.R2-B5 feature-specific Smart Context composition | `IMPLEMENTED / VALIDATED` |
| 10.R2-B6 Profile context experience/browser transition | `IMPLEMENTED / VALIDATED / INDEPENDENTLY APPROVED` |
| 10.R2-B7 consumer integration foundations | `IMPLEMENTED / VALIDATED` |
| 10.R2-B8 stabilization and independent validation | `INDEPENDENTLY APPROVED` |
| 10.R2-MR1 migration reconciliation audit | `ROOT CAUSE DIAGNOSED` |
| 10.R2-MR2 runtime bootstrap/test isolation remediation | `IMPLEMENTED / INDEPENDENTLY APPROVED` |
| 10.R2-MR3 active-database Alembic reconciliation | `COMPLETED / VALIDATED` |
| 10.R3-A External Context audit | `AUDIT COMPLETE / APPROVED` |
| 10.R3-B External Context contract/registry | `CONTRACT APPROVED / LOCKED` |
| 10.R3-B.1 contract remediation | `REMEDIATED / INDEPENDENTLY APPROVED` |
| 10.R3-B.2 content fingerprint V1 amendment | `APPROVED / LOCKED / VERSIONED` |
| 10.R3-C domain/normalization/executable registry | `CLOSED / LOCKED` |
| 10.R3-D.1 registry version and UTC knowledge-time amendment | `APPROVED / LOCKED / VERSIONED` |
| 10.R3-D observation store/cache/freshness | `CLOSED / PUSHED` |
| 10.R3-E.0 historical revision windows/acquisition finalization amendment | `CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / VERSIONED / PUSHED` |
| 10.R3-E1 store compatibility adapter | `CLOSED / PUSHED` |
| 10.R3-E2 BCB/SGS provider | `CLOSED / PUSHED` |
| 10.R3-E3 governed ingestion | `CLOSED / PUSHED` |
| 10.R3-E4 manual refresh | `IMPLEMENTED / TESTED / INDEPENDENTLY APPROVED / IMPLEMENTATION CHECKPOINT` |
| Structural FK Remediation (`position_snapshots`) | `IMPLEMENTED / FINDINGS REMEDIATED / TESTED / AWAITING INDEPENDENT DELTA REVIEW / NO DEPLOYMENT` |
| 10.R3-F.0 External Reference Context purpose contract | `CONTRACT APPROVED / DOCUMENTED` |
| 10.R3-F1 Point-in-time External Reference Read Boundary | `CLOSED / PUSHED` |
| 10.R3-G existing market boundary remediation | `SEPARATELY GATED / NOT STARTED` |
| 10.R3-H Focus expectations | `FOCUS DEFERRED / NOT IMPLEMENTED` |
| 10.R3-I independent stabilization | `INDEPENDENTLY APPROVED / DOCUMENTATION RECONCILED` |
| 10.R3 External Context | `R3-C CLOSED / R3-D.1 LOCKED / R3-D CLOSED / R3-E.0 PUSHED / R3-E1 CLOSED / R3-E2 CLOSED / R3-E3 CLOSED / R3-E4 INDEPENDENTLY APPROVED / R3-F.0 APPROVED / R3-F1 CLOSED / R3-I INDEPENDENTLY APPROVED` |
| 10.R4.0 Hybrid AI Runtime contract | `CONTRACT APPROVED / DOCUMENTATION IN PROGRESS` |
| 10.R4-A Provider-Neutral Contracts | `CLOSED / PUSHED` |
| 10.R4-B Authorization, Tools & Minimal Context | `CLOSED / PUSHED` |
| 10.R4-C Audit & Telemetry Boundary | `CLOSED / PUSHED` |
| 10.R4-D Ollama Local Adapter | `ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED / VALIDATION ATTEMPTS SUSPENDED BY OWNER — 2026-11-22`. R2: `COMPACT EXACT-VALUE FAIL`. Rodada residente: `COMPACT FIDELITY INCONCLUSIVE / RESIDENT PREFILL TIMEOUT`. Despacho operacional bloqueado. |
| 10.R5 technical implementation/checkpoint | `IMPLEMENTED / AUTOMATED GATES PASSED / COMMITTED / PUSHED` |
| 10.R5 visual acceptance / closure | `USER VISUAL ACCEPTANCE APPROVED FOR CURRENT BASELINE / CLOSED` |
| 10.R6 general gate | `SATISFIED / READY FOR EXPLICITLY CONTRACTED INCREMENTS` |
| 10.R6.1 Goals → Planning | `IMPLEMENTED / AUTOMATED GATES PASSED / USER MANUAL ACCEPTANCE REPORTED / COMMITTED / PUSHED` |
| 10.R6.2 Goal Progress | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` |
| 10.R6.3 Goal Monitoring Overview | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` |
| 10.R6.4 Goal Batch Contribution Preview | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` |
| 10.R6.5-A budget contract | `CONTRACT APPROVED` |
| 10.R6.5-B budget backend | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` |
| 10.R6.5-C product integration | `IMPLEMENTED / AUTOMATED GATES PASSED / USER ACCEPTED / COMMITTED / PUSHED` |
| Later R6 increments | `NOT AUTHORIZED` |
| Wealth OS Realignment | R2 and R5 closed; R3 foundation independently approved; R4-A/B/C closed, operational R4 gated; R6.1–R6.5-B published; R6.5-A approved; C user accepted/committed/pushed; Journey A functionally accepted/published; R7 not started |

R3-B now has an approved and locked contract, official five-series BCB/SGS
registry, implementation decomposition, and accepted ADR-029. R3-B.1 replaced
the unsafe assumption that SQLite
`NUMERIC(38,18)` guarantees exact persistence with canonical fixed-scale text
and explicit `Decimal` conversion; preserves `A -> B -> A` as three knowledge
events; and separates refresh age, economic freshness, and acquisition health.
Independent review reported 0 blocking, 0 material, and 0 minor findings; the
user explicitly approved all ten material decisions on 2026-10-09. Independent
delta review of R3-B.2 on 2026-10-10 returned 0 blocking, 0 material, 0 minor,
and 2 informational findings; it reproduced all three normative hashes and the
V1 binary prefix. R3-B.2 normatively closes
`content_fingerprint_v1` with a versioned eleven-field payload, registry-first
validation and normalization, deterministic JSON, a V1 domain prefix, SHA-256,
three independently verified vectors, and version-aware comparison. The
amendment preserves all ten prior decisions and is independently verified and
locked. R3-C now implements the pure immutable Python domain, the exact
five-series executable registry, strict Decimal and civil-period normalization,
economic identity, structured errors, orthogonal status enums, canonical V1
JSON, and the locked SHA-256 fingerprint boundary. It adds no migration,
provider/network path, dependency, API, frontend, database, scheduler, or
engine behavior. Independent implementation review approved R3-C with 0
blocking, 0 material, 0 minor, and 2 informational findings. It confirmed
`127` focused R3-C tests, `160` R2 regressions, `497` Planning tests, `67` FIRE
tests, all three normative SHA-256 vectors, and OpenAPI compatibility at 55
paths and 59 HTTP operations with no External Context endpoint. The two
informational findings record that direct value-object construction is not a
substitute for certified registry-validation paths in future R3-D services,
and that OpenAPI paths and operations must remain distinct counts. Complete
units still expose the two unchanged historical Investments/MagicMock timeline
failures. R3-C is closed. The user explicitly approved the R3-D.1
registry-version and UTC logical knowledge-time decisions on 2026-10-10. The
controlled amendment now defines `EXTERNAL_SERIES_REGISTRY_VERSION = 1`,
dual-structure registry-version persistence, mismatch behavior, canonical
27-character UTC text, injected per-attempt logical transaction time,
`BEGIN IMMEDIATE` ordering, and the explicit limitation that `known_from` is
not a physical commit timestamp. Gemini 3.8 Flash High independently approved
the eight-document delta (0 blocking, 0 material, 0 minor, 2 informational);
no runtime test was executed in that documentary review. R3-D.1 is `CONTRACT
APPROVED / INDEPENDENTLY VERIFIED / LOCKED / VERSIONED`. R3-D now implements
the governed registry version, canonical UTC codec, two-table observation/sync
store, explicit SQLite `BEGIN IMMEDIATE` unit of work, immutable version
history, head-only deduplication, bitemporal reads, and independent operational
state evaluation. Gemini 3.8 Flash High independently approved the
implementation with 0 blocking, 0 material, 0 minor, and 2 informational
findings; SQLAlchemy 2.0.21 and 2.0.51 both passed the approved gates. R3-D is
closed and pushed at Git baseline
`d62012413f7ec956b070c0fe21420be1f29403ff`.

The user explicitly approved the R3-E.0 decisions on 2026-10-11 and the
Deferred Ingestion & Acquisition Finalization V1 remediation on 2026-10-12.
The documentation-only amendment now fixes the DAILY inclusive 90-day and
MONTHLY 24-civil-month revisit windows, manual bounded deep reconciliation, no
automatic first-acquisition backfill, an explicit default-compatible
`immediate`/`deferred` store adapter, read-only `get_sync_state(...)` returning
`None` for an absent row, governed `finalize_acquisition(...)`, counter/LKG
separation, and conservative requested/queried/observed coverage semantics.
It remediates `MAT-R3E0-01`, `MIN-R3E0-01`, `MIN-R3E0-02`, and
`INF-R3E0-01` at the contract level. Gemini 3.8 Flash High subsequently approved the
targeted remediation review with 0 blocking, 0 material, 0 minor, and 2
informational findings: the four findings are resolved, with `INF-R3E0-01`
governed by the contract; `INF-R3E0-02` (scalar discontinuous coverage) and
`INF-R3E0-03` (no persistent acquisition journal) remain visible V1 risks. It
implements no provider, ingestion, migration, scheduler, endpoint, deployment,
or BCB acquisition. R3-E1 now implements and tests only the store compatibility
adapter: default immediate behavior, opt-in deferred event persistence,
read-only sync-state lookup, and evidence-backed global finalization. It uses
the existing two-table R3-D schema and a documented conservative replacement
policy for newly certified continuous coverage. Gemini 3.8 Flash High approved
the independent adversarial code review with 0 blocking, 0 material, 0 minor,
and 3 informational findings: `INF-R3E1-01` scalar durable coverage,
`INF-R3E1-02` no persistent journal/distributed idempotency, and
`INF-R3E1-03` the unchanged Investments/MagicMock baseline. `INF-R3D-01` and
`INF-R3D-02` also remain preserved. R3-E1 is `CLOSED / PUSHED`. R3-E2 now
implements a persistence-free typed provider port, a fixed official BCB/SGS
HTTP client, deterministic provider-owned DAILY partitioning, sequential
bounded multichunk execution, strict response certification through R3-C, and
external-only `SUCCESS`, `EMPTY`, `PARTIAL`, and `FAILED` evidence. The five
series and their metadata remain registry-owned. No real HTTP request, SQLite
operation, scheduler, endpoint, or startup acquisition was introduced. Gemini
3.8 Flash High approved the independent adversarial R3-E2 review with 0
blocking, 0 material, 0 minor, 2 new informational findings, and 5 preserved
findings. `INF-R3E2-01` records aggregate in-memory observation accumulation;
`INF-R3E2-02` records the future-test dependence on `MockTransport` or an
equivalent injected transport. R3-E2 is `IMPLEMENTED / TESTED / INDEPENDENTLY
APPROVED / CHECKPOINT AUTHORIZED` and is closed/pushed at baseline `2ae5114`.
R3-E3 now composes that provider with the
existing R3-E1 store through an application-layer governed ingestion service.
It implements explicit ordinary and historical acquisition intents, the locked
DAILY and MONTHLY revisit windows, provider-complete-before-persistence
ordering, deferred per-observation writes, evidence-backed global
finalization, and typed separation between external provider status and the
committed global sync result. Its `34` focused tests use `httpx.MockTransport`
and disposable SQLite only. No live HTTP, active-database access, scheduler,
endpoint, frontend, migration, dependency, or financial-engine change was
introduced. Gemini 3.8 Flash High independently approved R3-E3 with 0
blocking, 0 material, 0 minor, no new informational findings, and the seven
preserved R3-D/R3-E1/R3-E2 informational findings. Its controlled checkpoint
was published as commit `686d64b49731a44a56e0d7fd8b44752ee1b663d8`; R3-E3
is `CLOSED / PUSHED`. R3-E4 now implements only the locked internal manual
trigger. It resolves a Registry V1 key, reads certified sync state through a
short-lived R3-E1 `get_sync_state(...)` boundary, evaluates the existing DAILY
six-hour or MONTHLY twenty-four-hour call-suppression policy, and delegates an
eligible request once to R3-E3. Ordinary and explicit bounded historical
intents remain distinct; no endpoint, scheduler, startup acquisition, automatic
backfill, or force bypass exists. The typed outcome keeps `NOT_ELIGIBLE`
separate from finalized `SUCCESS`, `EMPTY`, `PARTIAL`, and `FAILED`.

R3-E4 has `30` focused passing tests with fake providers and disposable migrated
SQLite. Combined R3-E4/R3-E3/store/policy validation is `120 passed`; R3-E2 is
`70`, R3-C `127`, R3-D/R3-E1 `61`, bootstrap `8`, FIRE/Goals/Planning `629`,
and selected R2 Smart Context `153`. Complete units report `1165 passed, 2
failed`, limited to the unchanged Investments/MagicMock baseline. OpenAPI
remains 55 paths and 59 operations with no External Context refresh route.
Gemini 3.8 Flash High independently approved the adversarial R3-E4 review with
0 blocking, 0 material, 0 minor, 1 new informational finding, and 7 preserved
informational findings. `INF-R3E4-01` is open: the internal typed
`HISTORICAL_RECONCILIATION` intent requires future caller-boundary
authentication and specific administrative authorization if it is ever exposed;
no endpoint or RBAC mechanism is introduced by R3-E4. The preserved findings
are `INF-R3D-01/02`, `INF-R3E1-01/02/03`, and `INF-R3E2-01/02`. R3-E4 is
`IMPLEMENTED / TESTED / INDEPENDENTLY APPROVED / IMPLEMENTATION CHECKPOINT`.

## Implemented and validated capabilities

| Capability | Current reality | Primary evidence |
|---|---|---|
| Pierre / cashflow | Operational import and governed transaction flows | `backend/domains/pierre/`, dashboard and transaction routers |
| Governance | Operational classification, import, reconciliation, and audit surfaces | governance routers and frontend routes |
| Investments / Wealth | Existing operational portfolio, position, allocation, dividend, evolution, and asset-detail surfaces | `backend/api/routers/investments.py`, `frontend/src/app/wealth/` |
| Goals | Authenticated CRUD and validated objective lifecycle | Goals router/use cases/UI |
| Financial Health | Certified cashflow, history, categories, anomaly, and trend services/API/UI | Health domain, router, and UI |
| Planning | Five authenticated transient capabilities using certified Decimal engines and explicit sources | ADRs 019–024, Planning domain/API/UI |
| FIRE | One authenticated deterministic analysis capability composed over Planning | ADR-025, FIRE contract/domain/API/UI |
| Wealth Intelligence W2–W4.2 / R5 checkpoint | Authenticated Wealth Home v2 composition for monthly Health, current Goals, and governed monthly investment wealth; month-aware navigation; five Planning flows; three FIRE modes; one in-memory selected result | `GET /api/v1/wealth-home`, Wealth Intelligence frontend/tests, reconciliation audit, checkpoint `1fae590fb316b4f9d9584aad23cdde4fe8f3af9b` |
| Smart Context B1-B7 foundation | Declared-context and recurring-decision persistence, exact Decimal constraints, fail-closed ownership, authenticated declared Profile context GET/PATCH, deterministic recurring-income evidence, authenticated review/confirm/reject/reset decision API, internal feature-specific composition, the Profile declared/observed review experience, and typed read-only future-consumer boundaries | migration `2d6b4f8a9c1e`, Smart Context backend tests, B6 frontend tests/typecheck/build |
| Market data | yfinance adapter/service with provider-specific cache behavior | market-data protocol and yfinance integration |

The existing Investments product surfaces are real, but their mixed valuation,
performance-like, score, and browser-calculation paths are not certified
Portfolio Intelligence authority. Phase 10.5-A remains the governing audit for
that distinction.

## Present UI and navigation

The current top-level product is organized around Controle Financeiro,
Investimentos, Inteligência Patrimonial, Governança, and Configurações. In the
current worktree, `/wealth-intelligence` is a composed Home rather than a module
directory. It presents independently governed monthly Health, current Goals,
and ADR-023 investment-wealth facts; keeps demonstration content explicit;
links to the canonical nested Goals, Health, Planning, and FIRE routes; and can
show one user-selected Planning/FIRE response in navigation-scoped memory only.
The selected result is not persisted and disappears on refresh, logout, token
change, or identity change.

The user explicitly authorized the bounded R5 contract on 2026-10-24. The
existing W2–W4.2 implementation is reused as its product baseline. R5 automated
acceptance gates passed, and its technical checkpoint is committed and pushed
at `1fae590fb316b4f9d9584aad23cdde4fe8f3af9b`. On 2026-10-27 the project owner
expressly accepted the current visual baseline and deferred additional UI/UX
improvements to backlog. That acceptance does not claim that every browser,
viewport, state combination, or manual accessibility scenario was individually
tested. R5 is closed and the general R6 sequencing gate is satisfied. The
project owner had expressly amended the sequencing rule on 2026-10-25 only for
R6.1 Goals → Planning; that exception remains preserved historically. R6.1 now
implements the approved authenticated Goal-context read model, deep link,
presets, safe Goal switching, navigation, and tests. Its minimalist refinement
removes duplicate page chrome and local journey navigation, keeps the global
navigation authoritative, and preserves accessible semantic headings, the
segmented Objective selector, and compact nominal/real option summaries. The
automated gates pass, and the user reported the tested experience satisfactory
for the current scope. Its two-commit checkpoint is published at
`1b0a1c6fa538ad69c415c29f77c8f91b68f4dd0b`. This report does not assert every
viewport, browser, calculation, or manual accessibility scenario and does not
independently classify all of R6 as closed. R6.2 was subsequently defined and
explicitly authorized as a bounded Goal Progress read model. It exposes
authenticated cadastral progress from `target_amount` and `current_amount`
through the existing owned Planning Goal reader, with signed Decimal gap and an
uncapped two-decimal completion percentage. It performs no writes, projection,
engine execution, portfolio/MyProfit read, or automatic investment-to-Goal
linkage. Focused validation passed and its checkpoint is published at
`7828f64a2d8d0a25605bcb2c459775e176f99292`. R6.3 provides the explicitly
authorized authenticated Goal Monitoring overview over the owned batch reader
and is published at `1f743b297449d17064d68376891edab88432e1d2`. R6.4 now
provides an authenticated, transient preview of the required monthly
contribution for each explicitly selected owned Goal. It performs one batch
read, uses only each Goal's cadastral target/current amount, and delegates every
calculable item to the certified Required Contribution solver. Missing or
invalid facts remain unavailable rather than becoming invented zeroes. Focused
validation passed. R6.4's functional commit is
`7827f8a3820b23dbe42ab93040cccf1161af192d` and its documentary commit is
`40a23566b3b068e26cb8bd3ae94bc7ed060ec4b0`. Publication was confirmed in the
preceding controlled push; this documentary task verified local HEAD and the
local `origin/develop` reference at that SHA without a new remote query.
R6.2–R6.4 remain backend capabilities, not an implemented multi-Goal UI.
R6.5-A now records the owner's D1–D3 approval in
`GOAL_BUDGET_PREVIEW_CONTRACT.md`: exactly A/B with equal allocated totals,
common nominal premises and permitted explicit excess. The contract defines
the additive authenticated budget preview and direct reuse of the certified
scenario comparator per owned Goal, not an inverse required-contribution solve.
R6.5-B is `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` under the
explicit TSK-R6.5-B authorization. `POST /api/v1/planning/goals/budget-preview`
performs one owned batch read, exact local-Decimal budget accounting, and one
certified `ScenarioComparisonEngine.compare` call per available Goal. A/B have
equal allocated totals and common nominal premises; excess is permitted and
shown. Missing facts preserve null comparisons. No inverse solve, write,
external/AI call, Engine change or simulation persistence is introduced.
Final validation on 2026-10-29: new domain/API suites `192 passed, 3 warnings`;
Planning/Goals/FIRE/Profile regression selection `946 passed, 113 warnings`,
including those 192 tests. Warnings originate in existing Pierre/Goals code.
Commands and scope are recorded in the microcontract implementation evidence.
R6.5-B's functional commit is `754a9dedf3fe57590c0af3f524573a14b6dfe961`;
the documentary commit is `b59e2af63fbc6a093bafa4a50a375571a1877ab6`.
The preceding controlled push confirmed the latter as the real remote
`develop` SHA with `git ls-remote`; this frontend task did not repeat that push.
Earlier checkpoint-pending/uncommitted statements in dated phase evidence
describe the pre-publication state and do not override this current record.

R6.5-C now integrates `Objetivo → Meta cadastrada → Distribuir orçamento` in
the existing Planning route, without a fourth intention or additional tab bar.
Users explicitly select 1–20 owned Goals, enter a monthly budget, horizon,
hypothetical annual return and independent A/B allocations, then request the
comparison. Existing lexical pt-BR adapters retain financial strings; the
backend alone validates equal totals, accounts for budget/excess and calculates
projections/deltas. Selection uses only Goal identity/name/status; legacy
numeric Goal amounts are not Planning facts or automatic presets.

Responsive cards show returned budget summaries and A/B results per Goal,
including unavailable projections, target states, signed certified deltas and
source/update context. Inputs/results remain memory-only. Edits, Goal refresh,
401, logout, identity/token changes and unmount invalidate old requests/results.
The shared cancellable HTTP path rejects obsolete responses before an old 401
can clear a replacement session. A missing/foreign Goal requires explicit list
refresh; missing selections are never silently removed from the simulation.

R6.5-C automated validation on 2026-10-29: focused form/component/client/page
tests `69 passed`; complete frontend Vitest `292 passed` in 34 files;
TypeScript `--noEmit`, affected-file ESLint and Next.js build passed (38 routes).
The existing Recharts prerender width/height warning remains. Two synthetic
JSON fixtures were generated through the existing certified backend services;
no backend suite, active database, provider or LLM was executed for this task.
On 2026-10-29 the responsible owner formally accepted R6.5-C and Journey A's
functional scope. **USER-REPORTED MANUAL PASS — NOT DIRECTLY OBSERVED BY AGENT.**
The owner reported C1 (1,200 allocated, 300 available), C2 (300 excess, no
redistribution), C3 (unequal totals rejected and prior result invalidated), and
C4 (explicit zero budget and contributions accepted). Reported checks also
covered per-Goal results against the API, navigation/deep links, responsive
layouts, Light/Dark/System, keyboard and safe session cases including delayed
401. No screenshots are claimed. This acceptance covers Goal selection, context,
progress, individual and joint planning, required contributions, monthly budget,
A/B comparisons and certified results. R6.5-C is now `USER ACCEPTED / COMMITTED /
PUSHED` at `0ac08c11ba4a05342641c0c9365977c9d2c727e6` (functional parent
`342c83ced47419269d4ae850345e5cd5a368a4c7`); at this task's preflight local
`develop` and the existing `origin/develop` ref matched that checkpoint. Publication is confirmed by the
owner's current task; no network refresh was performed. Journey A is
`FUNCTIONALLY ACCEPTED / PUBLISHED`. Publication does not imply deployment,
operational AI, Health-derived assumptions, automatic Goal wealth linkage,
Portfolio Intelligence or R7 closure.
No Health-derived future capacity or automatic Goal–FIRE/portfolio link exists.

R1 locks a target information architecture but changes no route. Existing deep
links remain operational until R5/R6 explicitly implement migration.

## Profile

`GET` and `PATCH /api/v1/profile/context` expose the approved declared monthly
gross income for the authenticated exact-single-user owner. The `/profile`
experience now reads, explicitly saves, and explicitly clears that fact using
exact Decimal strings and displays its declared/monthly/gross/BRL provenance.
The same page separately presents bounded recurring-income evidence and the
authenticated confirm/reject/reset actions without treating detection or a
confirmed recurring source as salary. Only these presentation/professional
fields persist in the browser key
`fin_profile_extended`:

- `display_name`;
- `occupation`;
- `company`;
- `tax_regime`.

No persisted legacy declared-income value exists in that browser record, so B6
does not invent a migration prompt or issue an automatic upload. Initial load
performs GET requests only. Old unapproved fields are removed from the local
record while the four approved local-only fields remain local; no local object
is sent through the declared-context API. Goals, Health, Planning, and FIRE do
not consume these local Profile fields today.

After the first independent review, B6 now also prevents overlapping candidate
mutations and candidate retries, preserves confirmed-versus-rejected decision
meaning when evidence is stale, keeps action feedback visible after an empty
canonical refresh, reports refresh failure without false success, and treats
offset-less repository timestamps as UTC without changing civil-date handling.
Rendered Profile tests cover these behaviors. The independent delta re-review
approved M1–M5 with no blocking or material findings.

## Settings

`/settings` is the existing canonical configuration surface. Security,
Notifications, Appearance, and Data/System sections exist, but current behavior
is limited:

- password change is a client-only success simulation;
- 2FA, notifications, weekly reports, anomaly alerts, theme, and locale are
  marked `Em breve` or remain component-local;
- export/clear operate only on the browser profile record;
- there is no settings backend, provider configuration workflow, or secret
  storage UI.

## AI current state

TSK-R6-AI-PLANNING-02 adds the authenticated projection explanation endpoint and
contextual action in the existing Planning UI. It is disabled by default and
requires both development environment and the explicit demo flag. Manual-only
projections receive a user-bound, digest-checked, five-minute process-local
reference; the explanation accepts no financial result JSON. Fake-only LOCAL_ONLY
execution traverses existing R4 audit/validation. The reference and explanation
are invalidated/cleared on input or session changes. Direct browser observation
confirmed the valid result, edit invalidation and safe audit failure on disposable
auth/audit stores; no operational database, Engine, Pierre or certificate change.
HTTP contract, reproducible isolated launcher and scoped evidence are owned by
`AI_AND_LLM.md`. Final checks passed: 237 backend + 181 frontend tests (418 total),
TypeScript, affected ESLint and 38-route build. Demo processes were stopped.
Real providers and operational financial AI remain disabled.

TSK-R6-AI-PLANNING-01 now implements an internal read-only certified Planning
explanation, with an opaque backend projection receipt, exact deterministic
Portuguese factual gate, fake-only LOCAL_ONLY runtime and disposable durable
INTENT/RESULT audit. The valid/adulterated demo passed; 36 new tests, 149 affected
R4 regressions and 116 Planning regressions passed (301 total). No new remote
generation, financial database access, Engine/Pierre/certificate change or public
endpoint/frontend activation occurred. Details and accepted source boundaries
are in `AI_AND_LLM.md`; operational AI and R4-F closure remain gated.

The local chain `2938486 -> b61a0bb4 -> 4f80dea8` and separate timestamps,
round markers and disposable audit locations establish two distinct Gemini
rounds, three attempts each. Originals are unchanged: 3.5 and 2.5 WORKING in
both; 3.8 unavailable with 503 then 504. This is synthetic evidence only.

**Evidence reconciliation (2026-10-28):** the historical local laboratory is
present under ignored `experiments/llm-benchmarks/` and the four historical
`benchmark/finanalytics_benchmark*` directories (not a blanket benchmark ignore).
Its `reports/consolidated.md` records synthetic local experiments, not official
R4-G completion. Qwen 3.5 4B remains the initial evaluation baseline, not a
production selection. The later lab records Ollama 0.40.6; the 0.40.5 setup
record below remains dated evidence, not today's environment inventory.
`stage_q1_hr_corrected_consolidation_v2.md` preserves 20 completed assisted
human reviews without converting textual quality into objective correctness.
`stage_q1_thinking_t0_final.md` records 5/8 calls and an interrupted,
methodologically failed battery, with no T1 eligibility. No experiment was
rerun and no installed-model/service state was probed in this task.

For local AI: `LAB TESTED` with limitations; operational `RUNTIME IMPLEMENTED`,
end-to-end `SECURITY GATES PASSED`, `APPROVED FOR REAL DATA`, and
`PRODUCT INTEGRATED` are not established. For Gemini: no equivalent online
fixture evidence was found in the inspected lab reports; adapter and product
integration are absent, and real-data approval is absent. R4-A/B/C tests prove
their internal boundaries only. The governed comparison plan lives in
`AI_AND_LLM.md`; its order and gates live in `IMPLEMENTATION_ROADMAP.md`.

There is **no production AI runtime**.

- no Advisor service;
- no Insights generator/runtime;
- no Copilot;
- no OpenAI client/runtime;
- isolated Ollama provider adapter and synthetic demo; no operational dispatch;
- no AI scheduler;
- R4-A provider-neutral contracts, immutable registries, strict validator,
  internal proof service, and deterministic fake provider exist;
- R4-B adds an internal authenticated-scope resolver, an immutable exact
  five-tool read-only registry, a deny-by-default executor, and a minimized
  certified context builder over R2 readers;
- R4-C adds immutable versioned audit events, pseudonymous technical scope,
  allowlisted metadata construction, typed optional telemetry, replaceable sink
  ports, deterministic volatile in-memory sinks, and fail-closed audit-guarantee
  enforcement;
- the R4-D.3 local Ollama adapter exists; TSK-R4-CF adds a fake-only internal
  pre-dispatch guard and dedicated disposable SQLite durable audit prototype;
  no operational router, retry/fallback executor or operational audit/telemetry
  persistence;
- the three `backend/integrations/gemini/*.py` files are empty;
- TSK-R4-E adds the single official `google-genai==2.34.0` asynchronous adapter
  under `backend/integrations/ai/gemini_provider.py`, integrated into the existing
  guarded isolated runtime. Real catalog discovery observed 46 generateContent
  entries, with 17 text-name candidates. After the owner's local visual key/project
  match and Free Tier confirmation, TSK-R4-E-LIVE-U1 executed exactly three bounded
  synthetic generations: 3.5 Flash-Lite and 2.5 Flash WORKING under strict existing
  fixture validation, 3.8 Flash HTTP 503 without retry. Provenance is user-reported
  project matching, not direct agent UI observation or independent billing audit.
  A short-lived credential-bound laboratory permit is required; defaults remain
  LOCAL_ONLY with no automatic LIVE enablement. Forty affected tests passed;
  the 209-test suite was not repeated. Full evidence/comparison is owned by
  `AI_AND_LLM.md`. An explicitly authorized repeat on 2026-11-02 made three more
  synthetic attempts: 3.5 and 2.5 again passed; 3.8 returned HTTP 504/TIMEOUT.
  All three new audit pairs verified after reopening. No code changes, repeated
  tests, retries or fallback; original results are preserved. Operational AI and
  financial data access remain disabled;
- AI-related database tables and environment settings are scaffolding only;
- `google-generativeai` being installed does not constitute a runtime.

Any UI copy suggesting that local Ollama or a Wealth Advisor is already active
is placeholder/future-facing copy, not implemented capability.

The R4.0 Hybrid AI Runtime contract is approved and R4-A is closed/pushed at
`bea92edb18872bd3e3603dc10ebc62bed8de8100`. R4-B is closed/pushed at
`8149e3d27a75c76ed6cc7f46fab60aabebd96396` and implements only the
internal server-scope, read-only registry/executor, and minimal R2 context
boundary. Its exact tools are
Home, Planning, Goal, FIRE context, and one owned-Goal read. Independent review
reports `84 passed` with `0 BLOCKING / 0 MATERIAL / 0 MINOR` new findings. The R2
single-tenant guard remains fail-closed and is not a universal multi-tenant
claim. No R3 External Reference consumer or Planning/FIRE engine tool is
activated. R4-C implements the logical audit and telemetry boundary and is
`CLOSED / PUSHED` at checkpoint
`14cb65db1cddd5466523eefdca54c78affb3eca7`: `21` focused tests plus `56`
direct R4-A/R4-B regressions pass (`77 passed`), with `0 BLOCKING` and `0
MATERIAL` active findings. Historical `MAT-R4C-01` is adjudicated
`INFORMATIONAL / FUTURE ACTIVATION BLOCKER`: no pre-execution guard is
integrated into R4-A/R4-B, so the emitter alone does not guarantee fail-closed
behavior before execution; a `VOLATILE` sink never substitutes for `DURABLE`.
TSK-R4-CF (2026-11-02) subsequently implements and tests that guard with a
fake-only orchestrator, confirmed INTENT/RESULT commits, chained HMAC and
reopen/recovery verification in dedicated disposable storage. The implementation
contract and reproduction commands are in `AI_AND_LLM.md`. TSK-R4-F1 now integrates
that same orchestrator with the shared provider-neutral service/validator, exact
fake-provider selection, private-file key rings/rotation/revocation, configurable
non-purging retention and read-only verified metadata inspection. Its fictional
financial E2E demo passes both success and deliberate audit-write failure;
24 integration tests and 149 CF/R4-A/B/C regressions pass (`173 passed`). No
financial reader, real provider, app endpoint or frontend is activated. This does not complete
R4-F or authorize operational dispatch. `INF-R4C-01` now has isolated key-ID and
rotation mechanics, while operational key custody, access, retention and recovery
approval remain pending. There is still no production AI runtime. Operational
audit persistence and definitive retention are `NOT AUTHORIZED`; historical `ai_runs` remains
untouched. Ollama `0.40.5` is installed through the exact user-scoped WinGet
package. User-observed evidence records user-scoped `LOCAL_ONLY` operation,
Qwen 3.5 4B `Q4_K_M` with Ollama model ID `d8b0f5e9760c`, context `4096`, and
concurrency `1`. No provider is activated in FinAnalytics. Gemini was `NOT
CALLED`; operational provider integration, formal benchmarking, provider SDKs,
database access, migration, endpoint, frontend, scheduler, and subsequent R4
work remain separately gated.

The user-approved R4-D evaluation order is Qwen 3.5 4B `Q4_K_M` first and Qwen
3.5 9B `Q4_K_M` second. PrismML Bonsai 8B GGUF `Q1_0` is a third,
experimental candidate and does not alter that priority. It is based on
Qwen3-8B, not Qwen 3.5, and published as approximately 8.19B parameters, a
1.16 GB GGUF file, and Apache 2.0. Compatibility with Ollama `0.40.5` and total
VRAM are `NOT VERIFIED`; a compatible llama.cpp may be required under a
separate gate. Published unfavorable comparative tool-calling evidence must be
retested locally. These are candidates only: no winner exists without
equivalent, entirely offline synthetic-financial-task evidence for Portuguese,
financial interpretation, structured JSON, Decimal/provenance preservation,
tool selection, abstention, grounding/hallucination, quality, latency, tokens/s,
context use, RAM, VRAM, and GPU/CPU layer placement. The host has 32 GB across
four declared DDR4-2400 8 GB modules in a declared quad-channel configuration;
the resulting theoretical 76.8 GB/s ceiling remains subject to verification.
Ollama is the initial runtime and direct llama.cpp remains a future comparison.

The user-observed R4-D.2 validation ran Qwen 3.5 4B on the RTX 5060 through
CUDA with `33/33` layers on GPU. With thinking off, synthetic tests completed,
JSON was syntactically valid, warmed generation was approximately `80-84
tokens/s`, and tested warmed responses took approximately `3.5-4.9 seconds`.
Source fidelity still requires stricter testing: this is a technical candidate,
not a production-certified model. With thinking on, JSON plus `1800` tokens
produced no final answer, and no JSON plus `3000` tokens produced a partial final
answer; both ended with `done_reason=length`, at generation near `81 tokens/s`.
That mode is `NOT APPROVED IN TESTED CONFIGURATION`; no automatic budget
increase or universal model-defect conclusion follows. Initial loads showed
intermittent GPU-discovery timeouts before successful initialization. Empty or
partial answers, sources, grounding, and financial conclusions require strict
future validation. No operational integration is authorized, and R4-F remains
blocked on its pre-execution guard and `DURABLE` audit requirement.

## External context current state

| Source | Current state | Boundary |
|---|---|---|
| Pierre Finance | Active import/API | Governed after ingestion under existing rules |
| MyProfit CSV | Active import for positions, portfolio history, and income events | Provider facts with grain/provenance limitations |
| yfinance | Active quote/history/fundamental adapter with memory cache | Provider-specific reference; not a shared external-context layer |
| BCB/SGS | R3-C and R3-D closed. Governed R3-E acquisition and the patrimonial USD/BRL read model verified on `8f6fa1b2c49e` with one bounded public SGS 1 window and receipt-backed cache | Internal acquisition for explicit intervals. Public refresh API, scheduler, and automatic refresh remain out of scope |
| News | Absent | No provider, provenance, or relevance contract |

The R3-C foundation and R3-D persistence implementation now exist. R3-D adds
the executable registry-version constant, canonical UTC codec, Alembic revision
`4f9c2d7e1a6b`, the two approved tables, caller-session repositories, explicit
writer serialization, immutable event history, sync state, as-of reads, and
state evaluators. No provider, scheduler, endpoint, or consumer context was
added. Gemini 3.8 Flash High independently approved R3-D with 0 blocking, 0
material, 0 minor, and 2 informational findings. SQLAlchemy 2.0.21 and 2.0.51
both passed the R3-D/R3-C gates; every migration and persistence test used a
disposable SQLite database and the active database was untouched. R3-E1 is
closed and pushed. R3-E2 adds only the external provider foundation: one
bounded request per client call, deterministic multichunk planning in the
adapter, strict JSON/date/Decimal validation, R3-C normalization, and typed
per-chunk and aggregate evidence without persistence claims. Its `70` focused
tests used only `httpx.MockTransport`; R3-C `127`, R3-D/R3-E1 `61`, and
bootstrap `8` regressions pass. Gemini 3.8
Flash High approved the independent R3-E2 review with 0 blocking, 0 material,
0 minor, 2 new informational findings, and 5 preserved findings. R3-E2 is at
closed and pushed baseline. R3-E3 adds the internal application
orchestrator without a public trigger: all provider work completes before any
SQLite write; successful observations use R3-E1 deferred ingestion; empty,
failed, and incomplete chunks become typed finalization evidence; and the
service returns only after R3-E1 commits the derived global result. R3-E3
focused tests report `34 passed`; current complete units report `1135 passed, 2
failed`, limited to the unchanged Investments/MagicMock baseline. The same
R3-E3 plus R3-D/R3-E1 selection reports `95 passed` on SQLAlchemy 2.0.21.
The independent review reproduced the R3-E3 `34`, R3-E2 `70`, R3-C `127`,
R3-D/R3-E1 `61`, combined `95`, bootstrap `8`, FIRE/Goals/Planning `629`, R2
`153`, and complete-unit `1135 passed, 2 failed` evidence on Python 3.14.0,
SQLite 3.50.4, and SQLAlchemy 2.0.51. R3-E3 is closed and pushed at
`686d64b49731a44a56e0d7fd8b44752ee1b663d8`. R3-E4 adds the internal explicit
trigger and is implemented/tested and independently approved. Concurrent
eligible triggers may duplicate external calls because V1 has no persistent
attempt journal or distributed single-flight; store serialization preserves
history and operational state, and no exactly-once guarantee is claimed. No
live BCB observation has been acquired.

R3-F.0 is `CONTRACT APPROVED / DOCUMENTED`. Its closed purpose enum contains
only `MARKET_INTEREST_RATE_REFERENCE`, `MARKET_INFLATION_REFERENCE`, and
`MARKET_FX_REFERENCE`. The additional immutable service allowlist maps them,
respectively, to the three SELIC/CDI series, IPCA monthly, and USD sell from
Registry V1, for the future internal Market context composer only; no runtime
consumer is active. R3-F1 is `CLOSED / PUSHED` at checkpoint
`30c4df058fd80923c37243252f4ee8fc6fa76dce`; its independent audit reported
0 blocking, 0 material, and 0 minor findings.

The approved R3-F1 boundary is a read-only point lookup with explicit economic
date and UTC knowledge-time cuts. It separates deterministic bitemporal
`reference_replay` from current `operational_state_snapshot`, which makes no
historical-state claim. Economic freshness is policy-derived and conservative:
insufficient evidence is `UNKNOWN`. The selected observation retains its
original economic period across weekends, holidays, or unpublished months.
No history window, interpolation, carry-forward, implicit financial default,
write, endpoint, frontend, scheduler, migration, engine calculation, or change
to the canonical wealth source is implemented or authorized. The implementation
adds only a closed immutable purpose matrix, immutable request/result envelopes,
and a read-only service that delegates to `get_latest_series_as_of(...)` and
`get_sync_state(...)`. It preserves the certified event unchanged, reports
explicit absence, keeps operational state separate with no invented
`state_observed_at`, and derives `CURRENT` only from complete positive coverage
and selected-head evidence; otherwise freshness is `UNKNOWN`. R3-F1 focused
tests report `28 passed`, and its combined Registry/Store regression gate
reports `100 passed`.

R3-I Independent Stabilization is `INDEPENDENTLY APPROVED / DOCUMENTATION
RECONCILED`. Its fresh-context transversal audit passed `234` tests,
found no new code finding, and preserved eight historical informational
findings. R3-G remains separately gated, R3-H remains deferred, and no R3-F2
exists in the current roadmap.

## Theme and design current state

The live shell now supports System, Light, and Dark through semantic surface,
text, border, status, financial, chart, focus, spacing, and interaction tokens.
Only the `fin_theme` appearance preference is persisted; financial data,
scenarios, and transient Planning/FIRE results remain outside browser storage.
The inline bootstrap and provider keep first paint and hydration aligned with
the stored or operating-system preference. Wealth Intelligence shared cards,
tables, charts, inputs, dialogs, loading/error/empty states, and the Goals CRUD
surface consume the semantic theme boundary. Reduced-motion and visible-focus
rules are global. The Planning route now exposes ADR-024's three top-level
intentions with the three Objective tasks nested under `Objetivo`, while all
five deterministic capabilities and their endpoints remain unchanged.

## Smart Context current state

The internal `SmartFinancialContextService` now composes purpose-limited context
for `PROFILE`, `HOME`, `PLANNING`, `GOAL`, and `FIRE`. It resolves the
authenticated exact-single-user guard before reading approved sources, applies
an explicit allowlist per feature, and returns immutable provenance-aware Smart
Values. It has no public route, write path, internal HTTP, provider/AI call, or
financial formula. B1 provides two empty-by-migration, user-owned persistence
owners:

- `user_declared_financial_context`, with nullable positive cent-scale
  `NUMERIC(18,2)` declared monthly gross income and explicit BRL/monthly/gross
  semantics;
- `recurring_income_decisions`, with versioned opaque signature identity and
  only `CONFIRMED_AS_INCOME` or `REJECTED` persisted decisions.

The B1 repositories and B2 Profile API are scoped by a reusable fail-closed guard that requires
the authenticated user to equal the exact single application user. They leave
transaction commit/rollback to the caller. Candidate evidence, raw transaction
descriptions, amounts, and account numbers are not stored.

B3 now reads only bounded eligible `CLASSIFIED`/`ENTRADA`/`CREDIT` rows after
the B1 ownership guard and computes versioned candidates on read. Description
normalization is limited to NFKC, case-folding, trim, and whitespace collapse;
candidate evidence requires three distinct calendar months in the six-month
window and uses exact Decimal median/MAD without amount-similarity or confidence
scores. Explicit same-titularity and investment evidence is ineligible; generic
structured transfer categories remain eligible with an ambiguity flag.

Candidates remain computed on read and are never persisted or copied into
Profile. B4 now exposes authenticated review plus explicit confirm/reject/reset
actions. Every confirm/reject recomputes the current candidate and validates an
opaque evidence fingerprint; changed evidence returns `409`. Durable decisions
overlay only the exact signature version, while incompatible or disappeared
evidence is reported as `STALE` without changing the stored decision. The API
returns exact Decimal strings and bounded evidence without raw descriptions,
transaction IDs, account scope, signatures, or internal user identity.

Only `recurring_income_decisions` is written by B4. B5 is read-only and delegates
to Profile, B3/B4 recurring evidence, certified Health facts, the Decimal-safe
owned Goal reader, and `PlanningPortfolioSourceResolver`. Planning and FIRE
receive certified investment wealth plus explicit assumption-required states;
income, savings, expenses, returns, inflation, contribution, retirement
spending, and withdrawal rate are not silently substituted. Transactions,
governance, Health, declared Profile context, candidate evidence, and financial
engines are unchanged. B6 adds only the Profile presentation and explicit
human actions over the existing B2/B4 APIs; it does not automatically mutate
declared or observed income, and it adds no generic Smart Context route.
B7 adds typed, read-only internal boundaries for future Home, Planning, Goal,
and FIRE consumers. Each boundary delegates once to B5 with an explicit feature,
authenticated owner, and `as_of_date`; it does not query source domains, create
effective engine inputs, resolve assumptions, change public APIs, or implement
R6 smart-prefill behavior.

MR1 diagnosed the migration drift: runtime `create_all` had created the physical
Smart Context tables without advancing Alembic bookkeeping. MR2 removes that
recurring cause: application import/startup is DDL-inert, both database engines
honor the canonical configured URL, Alembic is the schema authority, and pytest
defaults to a disposable database while refusing the active SQLite file. MR2
was independently approved with no blocking or material findings. MR3 then
reconciled the already-equivalent active schema to revision `2d6b4f8a9c1e` by
bookkeeping stamp and verified `upgrade head` as a no-op. The schema and
financial data were preserved, SQLite integrity remained `ok`, and pre/post
backups were retained.

ADR-028 and `SMART_FINANCIAL_CONTEXT_CONTRACT.md` now lock the future R2
semantics: Profile-owned declared monthly gross income; deterministic
three-distinct-months-in-six recurring candidates without an amount-similarity
score; explicit confirm/reject/reset decisions; and feature-specific context
composition. `SMART_FINANCIAL_CONTEXT_IMPLEMENTATION_PLAN.md` decomposes the
work. B1 implements persistence/ownership, B2 the declared Profile context API,
B3 deterministic recurring evidence, B4 decision state/API, B5 internal
feature-specific composition, and B6 the Profile context experience with a
safe no-upload browser transition. B6 is independently approved; B7 implements
and validates the consumer-integration foundations; B8 independently approved
the complete R2 foundation. R2 is closed. External Context is
`10.R3-B = CONTRACT APPROVED / LOCKED`; R3-B.2 is approved, locked, and
versioned. R3-C is
`IMPLEMENTED / VALIDATED / INDEPENDENTLY APPROVED / CLOSED`; R3-D.1 is
`APPROVED / LOCKED / VERSIONED`; R3-D is `CLOSED / PUSHED`; R3-E.0 is
`CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / VERSIONED / PUSHED`;
R3-E1 is `CLOSED / PUSHED`; R3-E2 is `CLOSED / PUSHED`; R3-E3 is `CLOSED /
PUSHED`; R3-E4 is `IMPLEMENTED / TESTED / INDEPENDENTLY APPROVED / IMPLEMENTATION CHECKPOINT`.
Product
recomposition and smart-prefill behavior remain reserved for R6.

## Portfolio Intelligence state

10.5-A established:

- guarded monthly `portfolio_snapshots.patrimonio` is aggregate investment
  wealth, not net worth or live position valuation;
- MyProfit `total_atual` is the selected future position-valuation direction;
- aggregate wealth and position-valued totals remain distinct until reconciled;
- performance and benchmark presentation are outside the MVP;
- monthly snapshots support wealth evolution, not performance.

No Portfolio Intelligence service, endpoint, engine, or page has been created.
10.5-B remains paused until R7 closes the realignment.

## Known debt and limitations

- JWT access token and user JSON persist in `localStorage`.
- CORS remains broad for local development.
- ADR-014 records the historical `accounts` primary-key/model mismatch.
- Two Investments asset-detail unit tests have historical MagicMock/timeline
  sorting failures.
- Repository-wide mobile and lint debt outside the bounded R5 surfaces remains.
  The production build also preserves a Recharts SSR dimension warning from
  the legacy `/wealth/asset/[ticker]` route; the R5 Health chart declares
  minimum and initial dimensions.
- The public Goals API still represents money and progress with `float`; the
  Decimal-safe Planning reader deliberately bypasses that legacy path.
- R5 is user-accepted and closed for the current visual baseline. Automated
  component, accessibility, type, lint, build, route, and backend contract gates
  passed; the project-owner acceptance does not claim an exhaustive browser,
  viewport, state, or manual-accessibility matrix. Further UI/UX work is backlog.
- The general R6 sequencing gate is satisfied. R6.1 Goals → Planning is
  `IMPLEMENTED / AUTOMATED GATES PASSED / USER MANUAL ACCEPTANCE REPORTED /
  COMMITTED / PUSHED`. R6.2 Goal Progress is `IMPLEMENTED / FOCUSED TESTS
  PASSED / COMMITTED / PUSHED`. R6.3 Goal Monitoring Overview is `IMPLEMENTED /
  FOCUSED TESTS PASSED / COMMITTED / PUSHED`. R6.4 Goal Batch Contribution
  Preview is `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED`.
  R6.5-A's contract is approved; R6.5-B is committed/pushed; R6.5-C is user accepted/committed/pushed, and Journey A is functionally accepted/published;
  R7, Advisor, Portfolio Intelligence, and later increments remain gated.
- `PLANNING_GOAL_CONTEXT_READ_MODEL_PROPOSAL.md` records the approved R6.1
  contract and implementation evidence and is included in the published
  checkpoint. The new GET is authenticated, owned, Decimal-safe,
  and read-only; the legacy Goals DTO, Planning POST contracts, engines,
  persistence, and locked ADRs are unchanged.
- `GOAL_PROGRESS_READ_MODEL_CONTRACT.md` governs R6.2. The read model uses only
  owned cadastral Goal amounts, preserves signed gap, null versus explicit zero,
  and completion above 100%, and does not claim automatic portfolio progress.
- `GOAL_MONITORING_OVERVIEW_READ_MODEL_CONTRACT.md` governs R6.3. Its
  authenticated batch read reuses R6.2 per Goal, classifies mutually exclusive
  progress states, exposes factual data flags, and summarizes counts only. It
  performs no monetary aggregation, MyProfit/portfolio read, engine call, write,
  migration, or frontend change.
- `GOAL_BATCH_CONTRIBUTION_PREVIEW_CONTRACT.md` governs R6.4. Its bounded,
  ordered request loads selected Goals once under ownership, uses only
  `GOAL_CURRENT_AMOUNT`, and delegates each calculable item to the certified
  Required Contribution solver. It does not infer a horizon from Goal dates,
  aggregate Goal wealth, persist a simulation, or read MyProfit/portfolio data.
- `INF-R3D-01`: global SQLite foreign-key enablement passed tested
  environments. A conditional structural remediation for a reported invalid
  `position_snapshots.account_id -> accounts.id` physical constraint was
  implemented in migration `b7e2d1a4c9f3`. Its preflight now rejects inbound
  FKs and semantically divergent secondary indexes before batch DDL. Targeted
  evidence is `22 passed` for remediation and `27 passed` with pertinent
  External Context migration coverage. Historical complete units remain `1175
  passed, 2 failed` and were not rerun in this targeted task.
  Canonical Alembic history never declared that FK; the exact origin of the
  reported physical drift remains unproven. The backend traceback confirmed the
  invalid FK failure, and the user confirmed MyProfit import after the separate
  operational hotfix.
  Operational Alembic remains at `2d6b4f8a9c1e`; this reconciliation did not
  access or modify the operational database.
  Active-database deployment remains blocked pending legacy referential-integrity
  assessment, backup/rollback, intermediate migration alignment, and explicit authorization.
- Fresh `alembic upgrade head` from an empty disposable database remains blocked
  by pre-existing dual-root bootstrap debt: both historical roots attempt to
  create `categories`. The FK remediation neither reaches nor changes that path.
- `INF-R3D-02`: declared Pydantic pins are not clean-install reproducible and
  existing tests require undeclared `pytest-asyncio`; dependency remediation
  remains a separate unauthorized task.
- There is no certified sustainable contribution-capacity engine, portfolio
  performance engine, rebalancing engine, watchlist, news integration, or
  Docker deployment.
- **Local AI Runtime (`R5.9` — 2026-12-20, verified operational in `LOCAL_ONLY`):**
  - **HOMOLOGADO:** `qwen3.5:4b-q4_K_M` via Ollama loopback (`127.0.0.1:11434`, `100% GPU`, `8192` context / `2048` max output / `max_concurrency=1` / `60 s` hard total timeout ceiling) with mandatory factual validation, deterministic context compaction (`R1..Rn` bijective server mapping), and dedicated Windows-ACL SQLite HMAC durable audit (`ACTIVE`, `0` verification errors, `0` unresolved intents across `52` records). All 9 authenticated read-only surfaces verified `llm_used=true` + `VALIDATED`: Advisor (`ALL`, `BANKING`, `WEALTH`), Copilot R4-B (`HOME`, `PLANNING`, `GOAL`, `FIRE`), Planning Projection Explainer, and FIRE Projection Explainer.
  - **FALLBACK:** Honest deterministic fallback (`llm_used=false`, `fallback_used=true`, `ai_narration=None`) whenever Ollama is unavailable, exceeds `60 s`, or fails schema/factual validation; fail-closed (`503 REQUIRED_AUDIT_UNAVAILABLE`) on durable audit unavailability/tamper.
  - **BLOQUEADO:** Remote LLM providers (Gemini / cloud), experimental `9B` execution beyond server allowlist, autonomous financial writes/import confirmations, and background AI automations remain strictly blocked.
  - Operational Alembic schema is at `e4b6a2c9d713` (Briefings + D1/D7 operationalized separately via Codex OPS); Wealth D3 scope (`wealth.read`, `wealth.import`) is active. See `AI_AND_LLM.md` for full R5.1–R5.9 evidence.

Historical phase-by-phase execution evidence remains in `CHANGELOG.md`,
`TESTING_STRATEGY.md`, accepted ADRs, and locked contracts. It is intentionally
not duplicated in this current-state summary.
