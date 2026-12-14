# Inventário de interfaces — FinAnalytics V3

## Baseline visual sintética para refinamento — 09/12/2026

`cd frontend; npm run visual:capture` percorre as rotas concretas de
`SECTION_TABS`, a tela de login anônima, rotas diretas de performance,
diagnóstico e importação e dois detalhes com identificadores sintéticos.
O índice local ignorado pelo Git é `frontend/.visual-catalog/<UTC>/index.html`
(`index.json` permite seleção por módulo, rota, tema, viewport, estado,
componente e fixture). As imagens ficam em
`<módulo>/<rota>/<tema>/<viewport>/<estado>/<componente>.png`. A execução usa
apenas `frontend/e2e/synthetic-api.mjs`, titular sintético, Chromium headless e
fontes Inter locais; não comprova a homologação autenticada do proprietário.
Cada rota principal é capturada em 1920×1080 e 390×844, nos temas claro e
escuro. Home, Evolução, nova importação e Central recebem também 1366×768 e
768×1024. Evolução tem fixtures explícitas preenchida, vazia, parcial e erro;
alocação documenta o estado bloqueado da migration na fixture. O catálogo inclui
formulário, modal, tabela e gráfico quando renderizados. Rotas cujo backend
sintético não oferece dados exibem suas indisponibilidades, não dados reais.

**Base visual vigente.** [globals.css](../../frontend/src/app/globals.css)
define tokens semânticos em `:root`/`.dark` (`background`, `surface`,
`foreground`, `primary`, `border`, `success`, `warning`, `unavailable`,
`financial-positive/negative/neutral`, cinco cores de gráfico, grid/eixo e
raios). Inter 4.1 variável local é aplicada em
[RootLayout](../../frontend/src/app/layout.tsx); `ThemeProvider` guarda
Sistema/Claro/Escuro em `fin_theme`. Tailwind controla espaçamentos (`gap-3/4/6`,
`p-3/5/6`, grades responsivas); cards, botões, tabelas, `MeasuredChart` e
gráficos Recharts são compartilhados. `AppShell` reserva sidebar `w-72` a
partir de `lg`, enquanto `TopNav` quebra o trilho de abas no mobile. A
[navegação](../../frontend/src/config/navigation.ts) é a autoridade das abas.

**Pontos visuais para o redesign posterior.** A captura móvel de Evolução mostra
abas da seção em três linhas sem acesso equivalente à sidebar primária. Tabelas
analíticas exigem rolagem horizontal localizada. Telas Wealth ainda misturam
cores fixas com tokens de tema; no tema claro, os links de Acesso Rápido de
`/wealth` têm contraste baixo sobre o card. O catálogo facilita verificar
esses pontos sem alterar agora a
arquitetura visual. A rota legada `/wealth/performance` não calcula mais ganho
por patrimônio menos aportes; oferece apenas fatos observados e informa o
bloqueio de performance certificada 10.5-B. Evolução distingue zero observado,
ausência, série parcial e erro da fonte; percentuais continuam reportados pelo
MyProfit, sem certificação de retorno por posição.

**Bloco E, 09/12/2026:** nenhuma rota, botão, gráfico ou formulário foi criado.
Os protótipos patrimoniais e de distribuição de aporte são exclusivamente
backend sintético; `/wealth/allocation` continua oferecendo somente a simulação
manual aprovada. A agenda em Market/Income permanece lista documental, sem
valores anunciados certificados. As superfícies do Bloco D e seus estados
descritos abaixo seguem como inventário para o refinamento UI/UX posterior.

## Bloco D — índice vigente e superfícies recentes (08/12/2026)

O App Router contém **47** entradas `page.tsx` nesta árvore. Índice completo
por área, incluindo rotas diretas, alias e redirecionamento:

- Controle Financeiro e conta: `/`, `/accounts`, `/budget`, `/cashflow`,
  `/categories`, `/installments`, `/login`, `/profile`, `/recurring-expenses`,
  `/settings`, `/transactions`.
- Investimentos e Market: `/wealth`, `/wealth/allocation`,
  `/wealth/asset/[ticker]`, `/wealth/dividends`, `/wealth/evolution`,
  `/wealth/explore`, `/wealth/market`, `/wealth/monitor`, `/wealth/patrimonio`,
  `/wealth/performance`, `/wealth/positions`, `/wealth/watchlist`.
- Inteligência Patrimonial: `/wealth-intelligence`,
  `/wealth-intelligence/fire`, `/wealth-intelligence/goals`,
  `/wealth-intelligence/health`, `/wealth-intelligence/insights`,
  `/wealth-intelligence/planning`, `/wealth-intelligence/position`, `/goals`.
- Governança: `/governance`, `/governance/audit`, `/governance/classify`,
  `/governance/data`, `/governance/data/categories`,
  `/governance/data/dividends`, `/governance/data/evolucao`,
  `/governance/data/positions`, `/governance/database`,
  `/governance/imports`, `/governance/imports/[id]`,
  `/governance/imports/new`, `/governance/imports/review`,
  `/governance/learning`, `/governance/quality`,
  `/governance/reconciliation`.

As seções abaixo preservam o detalhamento de todas as rotas históricas. As
quatro superfícies posteriores ao índice de 39 entradas têm os seguintes
controles e autoridades; a presença da página não equivale à homologação de
dados financeiros. Todos usam `PageLayout`, tokens e temas atuais, cards que
empilham no mobile e rolagem local para tabelas/gráficos largos.

- **`/wealth/market` — Market e agenda.** `MarketPage` usa `Button`,
  `MeasuredChart`/Recharts `LineChart`, seletores de série e período, pesquisa e
  seleção de ativo da Watchlist, ações de atualizar BCB/ativo, abrir Watchlist e
  Explore, consultar índice CVM e avisos. APIs `/market/indicators`,
  `/market/indicators/{key}`, `/market/indicators/{key}/refresh`,
  `/market/radar/{market}/{symbol}`, `/market/news/cvm`,
  `/market/announced-distributions/cvm` e `/watchlist`. Estados: login,
  carregamento, ausência, cobertura parcial, freshness desconhecida, falha do
  fornecedor e documento para revisão. Gráfico tem tooltip/eixos; anúncios
  sem termos oficiais não viram pagamento ou obrigação. JWT, titularidade e
  admissibilidade R3-G governam cada leitura/atualização.
- **`/wealth/explore` — comparação factual.** `ExplorePage` usa botões de
  seleção de dois a cinco ativos, pesquisa local, período, gráfico `LineChart`
  base 100 e tabela rolável de moeda, base de preço, variação e cobertura.
  Botões CVM consultam DFP/ITR/FII, comparação anual e FCA por ano; tabelas
  distinguem entidade contábil de instrumento temporal. APIs
  `/market/catalog`, `/market/explore/compare`,
  `/market/fundamentals/cvm/{dataset}`, `/market/fundamentals/cvm-annual-comparison`
  e `/market/instruments/cvm-fca`. Estados: login, seleção insuficiente,
  histórico incompatível/indisponível, fonte parcial e documento sem vínculo.
  Sem ranking, retorno total ou identidade histórica presumida.
- **`/wealth/monitor` — regras e ocorrências.** `MonitorPage` usa seletores de
  tipo/entidade/operador, competência e categoria para orçamento, limite,
  filtros de regra/ocorrência e botões criar, revisar, habilitar, desabilitar,
  arquivar, avaliar e reconhecer. APIs `/monitor/rules`,
  `/monitor/rules/{id}`, `/monitor/rules/{id}/evaluate`,
  `/monitor/occurrences`, `/monitor/occurrences/{id}/ack`, mais catálogos
  `/market/indicators`, `/market/catalog` e `/budget/monthly/categories`.
  Estados: migração pendente, erro, dado inelegível, regra inativa e ocorrência
  reconhecida. Não há scheduler nem notificação externa; preço/RSI preservam
  gates. JWT, titularidade e revisão controlam mutações.
- **`/wealth-intelligence/insights` — Central.** `IntelligencePage` usa filtros
  de competência, gravidade e fonte, links de origem, seletor de briefing,
  ações gerar/copiar e consulta por intenção. APIs `/intelligence/insights`,
  `/intelligence/briefings/{kind}` e `/intelligence/ask`. Fontes: Read Models
  autorizados de fluxo, orçamento, recorrências, Monitor, completude, Income,
  BCB e Wealth Home. Estados: login, carregamento, parcial, sem evidência,
  erro e resultado disponível. Respostas obsoletas são descartadas ao mudar
  competência, recorte, intenção ou sessão. Não usa LLM e exige JWT/certificado
  para fatos privados.

`/wealth/allocation` acrescenta ao `ManualAllocationSimulator` seletor de base
atual: percentuais e patrimônio declarado ou valores hipotéticos por classe;
checkbox **Não aportar** por classe, campos de aporte e resultado matemático.
`POST /investments/allocation/manual-simulation` calcula com Decimal, sem
posição real nem recomendação. Settings distingue backup `PARTIAL`, schema
ausente, `quick_check` falho e hash calculado sem comparação com manifesto;
nenhum botão exporta ledger real. A serialização portátil V1 só existe em
serviço/testes sintéticos, sem rota ou controle ativo. Inventário visual de
desktop/mobile permanece documental; nenhuma captura ou aceite novo foi
presumido.
Após preflight e reinício local, `/operations/backups` consta do OpenAPI e
recusa acesso anônimo (401); a ação em Settings ainda requer homologação
autenticada do proprietário.


**Bloco C, 08/12/2026 — alterações pontuais, sem redesign.** A Central
`/wealth-intelligence/insights` acrescenta fatos do Wealth Home (metas,
Saúde e investimento agregado) e links para as telas de origem, quando o
Read Model autoriza o valor. Briefings Metas/Patrimonial selecionam essas
fontes; indisponibilidade permanece explícita. Mesmos componentes, ícones,
tokens, temas, filtros, JWT/certificado, estados e empilhamento mobile.

`/governance/reconciliation` (`ReconciliationPage`, `PageLayout`, seletor de
origem e links) consulta `GET /governance/reconciliation/diagnostics` e mostra
run, origem, status, linhas, avisos, hash presente/ausente e divergências
documentadas ou não avaliadas. Link para revisão governada da importação.
Carregamento, sem dados, recusa de certificado e erro são distintos. Não há
botão de confirmar vínculo; a correspondência Pierre–MyProfit é não contratada.
No mobile, cards empilham; estilos e tema existentes permanecem.

`/governance/database` (`DatabaseAdminPage`, ícones `Database` e `ShieldCheck`)
consulta `GET /operations/database`: schema, revisões Alembic conhecidas,
tamanho, WAL, journal mode, `quick_check`, FK e runs do titular. Mostra
carregamento, recusa/erro, disponível e ausência de arquivo/WAL; nenhum caminho
privado nem botão de VACUUM/ANALYZE. JWT e certificado de leitura exigidos;
cards em grade responsiva, tokens e temas existentes. `/governance` ganhou
links contextuais para ambos os diagnósticos sem reorganizar abas.

`/settings` removeu controles de e-mail/relatório/anomalia que só alteravam
estado local. Agora os três itens dizem indisponível; a sessão exibida se
restringe à requisição atual e a exportação é rotulada perfil local, sem ledger.
`OperationsStatus` ganhou botão **Verificar backups OPS** que chama
`GET /operations/backups` sob JWT e certificado, lista data inferida do nome
OPS, tamanho, SHA-256, schema e quick_check; estado vazio, ocupado, erro e
indisponível são explícitos, sem caminho ou ação de restauração. Senha real,
tema e layout responsivo permanecem.

**Bloco B, 08/12/2026 — incremento funcional, sem redesign.**
`/wealth-intelligence/insights` (Inteligência Patrimonial, aba **Central**,
ícone `ShieldCheck`, `IntelligencePage`/`PageLayout`/`Button`) permite selecionar
competência, filtrar severidade, abrir fonte de fatos e insights, escolher
recorte e gerar/copiar briefing, e consultar intenções reconhecidas. APIs
`GET /intelligence/insights`, `/briefings/{kind}` e `/ask`; fontes: fluxo
governado, orçamento, recorrências, Monitor, completude Pierre, Income e BCB/SGS. Estados:
carregando, parcial, sem evidência, erro e disponível. Exige JWT e certificado
para fatos privados. Os cards usam tokens/temas vigentes e empilham no mobile.
Nenhuma resposta usa LLM ou representa snapshot histórico imutável.

`/wealth/allocation` acrescenta `ManualAllocationSimulator`: campos de
patrimônio/aporte declarados e, por classe reconhecida, percentuais atual e
desejado e aporte explícito; botões **Usar distribuição desejada cadastrada**
e **Calcular cenário declarado**. APIs `GET /investments/allocation/manual-simulation/classes`,
`GET /investments/desired-allocation` sob escolha explícita e
`POST /investments/allocation/manual-simulation`. Estados de erro, espera e
resultado hipotético. Usa tabela rolável em telas estreitas; nenhuma posição
real é lida nem alterada. JWT obrigatório.

`/wealth/monitor` mantém `MonitorPage` e seus ícones/controles, com filtros de
estado das regras e reconhecimento das ocorrências, indicação da última
avaliação nesta sessão e links para Market/orçamento. Usa as APIs existentes
do Monitor; quando não há avaliação local, informa indisponibilidade em vez
de criar data. Configurações acrescenta `OperationsStatus`, sem nova rota ou
ícone: `GET /operations/status`, com sessão autenticada, certificado,
`alembic_version`, `quick_check`, disponibilidade declarada de provedores e
ausência de inventário central de backups. Não expõe caminhos ou segredos;
estados carregando/indisponível/disponível. Temas e layout existentes mantidos.

**Incremento funcional de 07/12/2026 — sem nova entrada Next.js ou redesign.**
`/governance/imports/review` (`PageLayout`/formulário e botões existentes,
Governança, ícones de alerta/confirmar já usados) mostra para Proventos o
conflito individual, valores anteriores e novos, moedas distintas, data,
identidade, conta e motivo. Cada linha elegível tem seleção inicialmente vazia
e campo de motivo; confirmação parcial exige reconhecimento explícito dos
efeitos, `POST /governance/imports/{run_id}/preview` revisado e digest daquela
prévia antes de `POST /confirm`. `GET /divergences` na mesma área exibe decisão,
ator, instante, revisão e estado financeiro não corrigido. Estados: pendente,
decisão incompleta, prévia obsoleta, bloqueado, pronto, confirmado e erro.
JWT e titularidade da conta são obrigatórios; controles empilham em telas
estreitas e seguem tokens/temas vigentes.

`/wealth/dividends` (`DividendsPage`, aba Investimentos, ícone `Coins`) agora
expõe cobertura da medida MyProfit por quantidade elegível, futuros, conflito
excluído e evidência monetária ausente, via `GET /income/payments`. Nenhuma
estimativa ou natureza líquida é inferida. `/wealth/market` (`MarketPage`,
aba Investimentos, ícones e cards existentes) recebe seção Agenda de proventos
anunciados: botão de consulta manual, lista de avisos oficiais para revisão,
link ao documento, versão, emissor, datas comprovadas e estado de termos.
`GET /market/announced-distributions/cvm` reutiliza o índice IPE, exige JWT e
escopo do titular. Estados: não consultado, carregando, fonte indisponível,
documento para revisão e nenhum anúncio elegível. Lista rolável no mobile,
tema e componentes preservados. Documento sem termos financeiros continua
fora de agenda de pagamentos e dos agregados Income.

**Ajuste funcional de 05/12/2026 — 46 entradas Next.js, sem redesign.**
`/governance/imports/review` usa formulário existente de conta e data; o ID
da conta canônica vem do detalhe autenticado do run, quando disponível,
botão “Analisar efeitos nesta conta”, `POST /governance/imports/{run_id}/preview`
protegido e confirmação existente. Mostra arquivo/hash, metadados da fonte e
declarações, linhas novas, existentes, evidências limitadas e conflitos;
confirmação bloqueada sem prévia READY da mesma conta/data. Estados incluem
carregamento, pendência de análise, conflito e erro. Responsividade, tema,
componentes e ícones existentes mantidos. `/wealth/allocation` ativa o painel
de alocação desejada com cadastro, revisão e estados de ausência existentes;
comparação com alocação observada ainda indisponível. `/wealth/explore`
identifica explicitamente o histórico contábil CVM por entidade e a exigência
de vínculo temporal para análise por instrumento.

**Ajuste funcional adicional de 04/12/2026 — sem nova entrada Next.js.**
`/wealth/explore` inclui seletor de ano FCA 2024/2025/2026 e botão de consulta
manual; `GET /api/v1/market/instruments/cvm-fca?year=` mantém JWT e escopo
do titular. A resposta preserva data pontual do documento e não atribui DFP
de 31/12 ao ticker por extrapolação. Campo seletor responsivo, botão e estados
existentes; sem navegação, gráfico ou tema novos.

**Ajuste funcional de 04/12/2026 — sem nova entrada Next.js.**
`/wealth/explore` mantém `ExplorePage`/aba Investimentos/ícone `TrendingUp`
e ganha botão “Vínculos documentais FCA 2026”. `GET
/api/v1/market/instruments/cvm-fca` exige JWT e escopo do titular; a ação
manual mostra PETR3/PETR4, mercado, estado documental, data de referência,
CNPJ, ID/versão do formulário, fonte, licença, aquisição e hash. Estados:
carregamento, fonte indisponível e evidência referenciada. Texto explícito
impede interpretar o vínculo como identidade atual ou histórica em 2024–2025.
`Button`, `PageLayout`, tokens, temas e comportamento responsivo existentes;
sem formulário de edição, gráfico novo ou redesign. A rota
`/wealth-intelligence/position` já existente foi incorporada somente à
expectativa de navegação e aos testes de ativação da aba/sidebar.

**Mudanças funcionais de 04/12/2026 — mesmas 46 entradas Next.js.**
`/wealth/explore` (`ExplorePage`, Investimentos, ícone `TrendingUp`) amplia
o catálogo local para WEGE3 autenticado e acrescenta botão “Comparar DFP
2024–2025”. `GET /api/v1/market/catalog` e `POST
/api/v1/market/explore/compare` preservam seleção 2–5 ativos, busca, período
e gráfico base 100. O botão novo usa `GET
/api/v1/market/fundamentals/cvm-annual-comparison`, mostrando crescimento,
ROE, ROA, período, base consolidada, moeda, metodologia, variação absoluta
quando percentual indisponível e estado de fonte. A entidade CVM permanece
separada dos tickers. `Button`, `PageLayout`, `MeasuredChart`, Recharts,
tabela e tokens existentes; estado responsivo/temas anteriores. JWT e
escopo do titular continuam exigidos; não há formulário de vínculo IDT nem
aviso de recomendação.

`/wealth/market` (`MarketPage`, Investimentos, ícone `LineChart`) mantém
macro e Radar e adiciona seção “Documentos oficiais CVM” na própria página.
Botão “Consultar índice CVM” faz `GET /api/v1/market/news/cvm` manual; lista
categoria, título metadado, link oficial em nova aba, referência, entrega CVM,
publicação não comprovada,
versão, aquisição e cobertura. Estados de carregamento, fonte indisponível e
lista vazia usam componentes e tokens atuais. Links têm domínio HTTPS
validado no backend; não há HTML externo, corpo de artigo, notícia ambígua
vinculada a ticker, scheduler ou notificação. JWT/escopo permanecem exigidos.
Radar para WEGE3 da própria Watchlist exige credencial backend; preço/RSI do
Monitor não foram desbloqueados. Sem redesign ou nova rota.

**Mudanças funcionais de 03/12/2026 — 46 entradas.** `/wealth/dividends`
(`DividendsPage`, aba Investimentos, ícone `Coins`) apresenta Income V1 na
superfície já existente. `PageLayout`, `MeasuredChart`, Recharts, tabela e
tokens atuais; campos competência, ativo, tipo, classe, moeda; gráfico de
**contagens** por competência, lista de pagamentos observados e detalhe de
run/base. `GET /api/v1/income/payments` exige JWT e escopo financeiro
certificado, além da invariante MyProfit ADR-023. Estados: login, carregamento,
recusa de escopo, vazio, moeda/base não comprovadas e cobertura parcial.
Sem projeção, total monetário ou ranking. Tabela com scroll em telas estreitas,
grades flexíveis e temas existentes.

`/wealth/explore` mantém seleção e gráfico anteriores e acrescenta painel
`Fundamentos oficiais CVM` com três botões de aquisição explícita: DFP 2025,
ITR 2026 e informe FII 2026. `GET /api/v1/market/fundamentals/cvm/{dataset}`
exige JWT e escopo do titular; tabela mostra fatos, unidade, base, versão,
entidade, data de referência/entrega/aquisição, URL e hash. Estados de loading,
fonte indisponível e vínculo ticker não comprovado. Fatos públicos não entram
no gráfico base 100. Painel rolável, mesmos temas/tokens. Não há nova rota Next.

`/wealth/market` e `/wealth/explore` usam os mesmos dados demonstrativos brapi;
`GET /api/v1/market/brapi/credential` informa configuração sem segredo e
`POST /api/v1/market/brapi/credential/probe` testa manualmente PETR4. Não foi
adicionado campo de token ao frontend. `/wealth/monitor` usa o mesmo formulário,
botões, modal/detalhe e estados já inventariados; a diferença é que a migration
real permite agora operações autenticadas. Alertas preço/RSI continuam
inelegíveis para ocorrência persistida.

**Incremento de 03/12/2026 — 46 entradas Next.js.** `/wealth/explore`
(`ExplorePage`, aba Investimentos, ícone `TrendingUp`) usa `PageLayout`,
`Button`, `MeasuredChart`, Recharts e tokens existentes. Campos: busca local,
seleção de 2–5 ativos do catálogo demonstrativo/Watchlist e período 1/3 meses.
Botão Comparar ativos aciona `POST /api/v1/market/explore/compare`; `GET
/api/v1/market/catalog` alimenta seleção. Tabela e gráfico base 100 mostram
data-base comum, preços nativos, variação de preço, moeda, fonte, base ajustada,
cobertura e indicadores SMA/EMA/RSI individuais. Estados: seleção insuficiente,
carregando, histórico indisponível/incompatível, cobertura parcial e erro.
JWT e escopo do titular são obrigatórios; ativos não precisam ser posições.

`/wealth/monitor` (`MonitorPage`, aba Investimentos, ícone `ShieldCheck`) usa
`PageLayout`, `Button` e controles existentes. Campos: tipo de regra (preço,
macro, RSI14, orçamento), entidade, competência/categoria quando orçamento,
operador, limite declarado, unidade/moeda e estado. Botões Criar, Salvar
revisão, Avaliar agora, Habilitar/Desabilitar, Arquivar e Reconhecer ocorrência.
Consome `GET /market/indicators`, `GET /market/catalog`, `GET
/budget/monthly/categories`, `GET/POST /monitor/rules`, `PUT
/monitor/rules/{id}`, `POST /monitor/rules/{id}/evaluate`, `GET
/monitor/occurrences` e `POST /monitor/occurrences/{id}/ack` sob `/api/v1`.
Lista exibe revisão, estado e resultado da avaliação; ocorrências expõem fato,
data, origem e reconhecimento. Sem modal novo, scheduler ou notificação.
JWT, certificado pessoal e `governance.write` para mutações. Antes da
migration real `5a42c9d1e730`, a página informa pendência estrutural e não
exibe confirmação de persistência. Layout responsivo e temas são os atuais.

`/wealth/market` (mesma rota e `LineChart`) acrescenta botão Atualizar ativo
selecionado, link Explore e leitura pública de fechamentos ajustados brapi
somente para símbolos demonstrativos da própria Watchlist. Estados de
quota, autenticação do fornecedor, indisponibilidade e cobertura são exibidos
sem preço fictício; `GET /api/v1/market/radar/{market}/{symbol}` aceita
`refresh=true` somente por ação explícita. Macro BCB mantém interface e
endpoints anteriores. Não houve redesign ou alteração global do Design System.

**Incremento funcional de 03/12/2026.** A mesma rota `/wealth/market`
(`MarketPage`, aba Investimentos, ícone `LineChart`) agora inclui seção
Market Radar, sem nova entrada Next. Campos: pesquisa local na Watchlist e
seletor explícito de mercado/código; botão de navegação `Gerenciar Watchlist`.
Consome `GET /api/v1/watchlist` e
`GET /api/v1/market/radar/{market}/{symbol}`. O backend exige JWT, escopo do
titular e presença do ativo na própria Watchlist. Estados: carregamento,
Watchlist vazia/indisponível, fonte não admitida e erro; quando futuramente
admitidos, o contrato de apresentação prevê último preço, moeda, data efetiva,
base de preço, histórico, variação comparável e indicadores técnicos. Hoje
esses valores reais não são exibidos nem consultados no fornecedor. Nenhum
ícone, componente global, tema, layout responsivo ou Design System foi
alterado. A seção macro existente mantém seletores, gráfico e atualização BCB.

**Incremento funcional de 02/12/2026.** `/wealth/market` é a 44ª entrada
Next e uma aba em Investimentos. A página `MarketPage` usa `PageLayout`,
`Button`, `MeasuredChart`, gráfico Recharts e tokens existentes; seletores
Indicador e Período (30/90/365/730 dias), botão Atualizar pelo BCB, valor da
última observação, data efetiva, unidade, histórico, proveniência, revisões,
fonte, cobertura, freshness e sincronização. Consome `GET /api/v1/market/indicators`,
`GET /api/v1/market/indicators/{key}` e `POST .../{key}/refresh`, com JWT e
titular da instalação; POST exige loopback. Exibe carregamento, ausência,
erro e desatualização sem valor fictício. Layout responsivo e temas existentes.

`/governance/quality` mantém a mesma rota e adiciona cartão de score global
(método, regras participantes, cobertura) e cartão de completude mensal por
conta/origem, motivos e evidência. Consome também
`GET /api/v1/governance/data-quality/completeness/{month}`. Exige JWT e
certificado pessoal `read`; não altera RAW ou decisões. Os cartões reutilizam
filtros de mês/origem, `PageLayout`, `Button` e `ShieldCheck`, com estados
indisponível/parcial/completo/aberto e temas/responsividade existentes.
Planning/FIRE continuam sem seleção CAP operacional pelo gate Health fechado.

**Atualização pontual de 01/12/2026.** `/categories` usa agora a revisão real
`21b6d8a0e4c9`; criar, renomear, arquivar, reativar e revisar categorias
próprias estão disponíveis com certificado e titularidade, sem escrita feita
pelo agente. `/wealth-intelligence/health` incorpora
`SustainableCapacitySection` dentro da página existente, sem nova rota Next:
campos Margem de segurança e Destinação mensal à reserva, consulta
`GET /api/v1/financial-health/sustainable-capacity`, histórico observável,
metodologia expansível, cobertura e estados indisponível/parcial/disponível.
JWT e certificado pessoal `read` são exigidos; valores são Decimal-string da API.
Painel responsivo e temas existentes; nenhum ícone ou navegação global novos.
Planning/FIRE mantêm o gate de leitura Health fechado e não exibem seleção CAP.

**Checkpoint anterior de 01/12/2026.** As 43 entradas Next foram mantidas.
`/categories` incorpora gestão de categorias próprias, ainda gated pela nova
migration não autorizada no banco real. `/recurring-expenses` incorpora
estimativas por Read Model compatível com o schema vigente. `RootLayout` usa
Inter oficial local e licença; temas e navegação não foram redesenhados.

**Baseline verificado em 26/11/2026** `develop` em `e5e6d129786d303636b1503501b5c8cd04af5454`. A árvore do App Router contém **39 arquivos `page.tsx`**, incluindo duas rotas dinâmicas, dois redirecionamentos e um alias de Metas. As áreas conceituais, funcionalidades e gates constam da [reconciliação funcional](FUNCTIONAL_ROADMAP_RECONCILIATION.md). Este inventário descreve o produto existente para transferência futura ao design.

**Incrementos de 27/11/2026.** O App Router contém agora 42 entradas após
Watchlist, orçamento e despesas recorrentes. A revisão real do orçamento e a de
segurança foram aplicadas; a revisão de despesas recorrentes permanece apenas
em isolamento. O baseline de 39 entradas abaixo é histórico.

**Incremento de 01/12/2026.** A revisão de recorrências foi ativada e a nova
rota `/governance/quality` eleva a árvore a 43 entradas. Os estados de 27/11
acima são históricos.

**Evidência.** Leitura das páginas, layouts, navegação, componentes, hooks, clientes HTTP e routers montados em [backend/main.py](../../backend/main.py). As descrições responsivas e temáticas são observações do código. A validação visual citada é histórica e delimitada. Os endpoints são relativos a `/api/v1`. “Sem contrato montado” indica que a interface ou hook existe, mas a operação pedida está ausente no registro atual do backend. Nas páginas sem formulário ou modal descrito, a interação identificada é de consulta/filtro/navegação. Leitura e escrita respeitam os gates do backend, mesmo quando um botão está visível.

## Shell, navegação e Design System

- [RootLayout](../../frontend/src/app/layout.tsx) usa Inter variável oficial por `next/font/local`, estilos normal/itálico e pesos 100–900, com [origem, hashes e licença](../../frontend/src/fonts/SOURCE.md); `pt-BR`, `ThemeProvider`, `AuthProvider` e `AppShell`. [AppShell](../../frontend/src/components/layout/AppShell.tsx) reúne marca, sidebar e a área de conteúdo. A sidebar ocupa `w-72` e aparece em `lg`. Abaixo de `lg`, permanecem as abas da seção e os links contextuais. O shell inspecionado carece de menu móvel equivalente para alternar todas as áreas primárias. Login tem layout sem navegação do produto.
- [TopNav](../../frontend/src/components/layout/TopNav.tsx), [PageLayout](../../frontend/src/components/layout/PageLayout.tsx) e [configuração de navegação](../../frontend/src/config/navigation.ts) compõem cabeçalho, identificação de seção, indicadores de aba, menu de usuário (avatar, nome, e-mail, papel, Meu perfil e Sair) e controle `ThemeSwitcher`. O trilho de abas quebra linhas, separando os controles de tema/usuário em telas estreitas. Breadcrumbs aparecem nos fluxos de administração e importação; o detalhe de ativo mantém Alocação ativa.
- **Controle Financeiro** → Visão Geral, Transações, Categorias, Parcelamentos, Orçamento mensal, Despesas recorrentes. **Investimentos** → Resumo, Patrimônio, Alocação, Dividendos, Evolução, Watchlist. **Inteligência Patrimonial** → Visão geral, Posição patrimonial, Metas, Saúde Financeira, Planejamento, Independência Financeira. **Governança** → Visão Geral, Pierre Finance, Qualidade, MyProfit, Importações, Auditoria. **Configurações** → Geral, Perfil, Contas. MyProfit tem subabas Posições, Evolução, Proventos e Categorias por `DataNav`.
- **Iconografia.** Lucide. Dashboard representa visão geral; Receipt, transação; Tag, categoria; CreditCard, parcelas; LineChart, investimentos/evolução; PieChart, patrimônio/alocação; BarChart3, proventos; Target, meta/FIRE; HeartPulse, saúde; ShieldCheck, governança/capacidade; Database, dados; Upload/Cloud, importação; History, trilha; Settings, configuração; UserCircle, perfil; Building2, conta/posição. Chevron/setas navegam ou expandem, lápis edita, X fecha, lixeira remove mediante confirmação, check confirma, alerta sinaliza erro ou atenção, spinner indica operação em curso.
- **Tokens e superfícies.** [globals.css](../../frontend/src/app/globals.css) usa Tailwind, shadcn e tw-animate-css. Base em OKLCH com `background/foreground`, `surface/surface-raised`, `card`, `popover`, `muted`, `accent`, `border/input/ring`, `destructive`, `success/warning/unavailable`, `financial-positive/negative/neutral`, `chart-1…5`, eixos e grid. A classe `.dark` troca os valores. `System/Light/Dark` persiste apenas a preferência de tema e tem bootstrap anterior à hidratação. Há legado com cores literais e superfícies próprias, em especial Investimentos, alguns formulários e Governança.
- **Escalas atuais.** Textos auxiliares `text-xs`/`text-sm`, conteúdo `text-sm`, títulos frequentes `text-lg`/`text-xl`, KPIs até `text-3xl`; espaçamento utilitário em múltiplos de 4 px, frequentemente `gap-3/4/6`, `p-4/6`. Raio-base 0,625 rem com escala CSS, grupos `rounded-xl/2xl`, chips e abas `rounded-full`; bordas de 1 px e sombras de elevação do menu/cartão. O foco usa `ring`/outline e há suporte a redução de movimento. A grade varia por componente em `sm/md/lg/xl` e alguns `2xl`; por padrão Tailwind 640/768/1024/1280/1536 px. O inventário usa “estreito” para layouts anteriores à expansão da grade.
- **Primitivas.** [Componentes UI](../../frontend/src/components/ui) incluem Button com variantes e tamanhos, cards, inputs, controles de data, tooltips, avisos/estados de autenticação e tema. `WealthKPICard`, `WealthChartCard`, `WealthPeriodToggle`, `DataTable`, `HealthPanel`, `PatrimonialComposition` e modais governados reutilizam padrões. Recharts usa barras, áreas, linhas, donut/pizza, treemap, composição e tooltips; `MeasuredChart` mede o contêiner antes de renderizar. Tabelas largas usam rolagem localizada ou cartões alternativos conforme a tela. Modais usam overlay, botão de fechar, foco/Escape onde explícito e rolagem interna em conteúdo longo.
- **Competência e parâmetros.** [period.ts](../../frontend/src/lib/period.ts), `WealthHomeExperience`, `FinancialHealthPage` e os links `TopNav`/Health preservam `month=YYYY-MM` entre Wealth Home e Health. Dashboard e Categorias usam estado do mês e passam o parâmetro aos endpoints; heatmap/Dashboard encaminha datas e filtros para Transações. Transações serializa busca/período/conta/categoria ao cliente governado. Wealth usa janela do calendário sobre a série observada; Posição Patrimonial usa data-base; Planning tem data efetiva de cenário, preview e referências. O layout global carece de um store único da competência no recorte inspecionado. URL é a solução existente para deep link e retorno no par Home↔Health; Context atende estado transitório de Planning/FIRE/Home; Zustand e Redux acrescentariam um store sem resolver shareability; variável de ambiente serviria à instalação, sem representar escolha do usuário. Este inventário preserva a convenção de URL existente.
- **Estados transversais.** AuthRequiredCard/redirecionamento, skeleton/spinner, mensagem vazia ou indisponível, erro/retry quando implementado e retorno de sucesso em ações persistentes. Operações do ledger exigem sessão e certificado com capacidade apropriada; importação, mutação governada e histórico acrescentam `import`, `governance.write` e `history`. Uma página acessível por URL não demonstra autorização de rota, cobertura do dado nem prontidão de produto.

## Controle Financeiro, autenticação e configurações

### `/` — Visão Geral do Controle Financeiro

[Página Next](../../frontend/src/app/page.tsx)

- **Entrada e hierarquia.** [DashboardPage](../../frontend/src/components/dashboard/DashboardPage.tsx). Cabeçalho com mês, sincronização/importação Pierre e feedback, cards Receitas, Despesas, Resultado do Período; composição patrimonial com carteira observada, disponibilidades, obrigações, bruto/líquido, cobertura/data/proveniência; painel de leitura do mês, ritmo de despesas, heatmap diário, categorias e transações recentes.
- **Ações e dados.** Setas mudam mês; dias/categorias levam a Transações filtradas; links levam ao detalhamento e ao registro patrimonial. `GET /dashboard/{summary-v2,pacing-v2,heatmap,categories,wealth}?month=YYYY-MM`, categorias do mês anterior, `GET /governance/transactions?page_size=5` e `POST /pierre/import` mediante capacidade. Calendário com célula selecionável, comparações e tooltips; carteira MyProfit observada permanece distinta do fluxo.
- **Estados e visual.** Carregamento, autorização pendente, erro de importação, dados parciais, moeda incompatível e composição indisponível. Grade larga e empilhamento móvel. Tema global com destaques legados. FIN-03/04 ativos aguardam aceite, totais dependem de cobertura. Captura histórica proporcional da estabilização em [FIN-03–04](DEFERRED_ISSUES_AND_UX_REVIEW.md), sem captura nova.

### `/transactions` — Transações

[Página Next](../../frontend/src/app/transactions/page.tsx)

- **Hierarquia.** Pesquisa por descrição efetiva/categoria/conta, datas inicial/final, conta composta, categoria efetiva e classificação; KPIs do subconjunto, aviso de pendências e link para Governança. Tabela Descrição/Categoria/Tipo/Conta/Data/Valor e ação com lápis; itens guardam original, efetivo, valor nativo/reais e provisoriedade. Setas de paginação e contagem. Grade de filtros e tabela no desktop, controles empilhados e overflow localizado em telas estreitas; tema misto semântico/legado.
- **Dados e estados.** `GET /governance/{transactions,summary}`, catálogo `GET /categories` com identidade composta, rótulo e arquivo da categoria própria, contas `GET /accounts`; detalhe `GET /governance/transactions/{provider}/{external_id}`. Loading, vazio, erro, certificado inacessível e valor monetário indisponível. Modal compartilhado permite selecionar categorias próprias ativas e mostra nome de arquivadas já vinculadas. FIN-01/02 aceitos; criação própria aguarda migration, seletor de moeda segue futuro.

### `/categories` — Categorias do mês

[Página Next](../../frontend/src/app/categories/page.tsx)

- **Hierarquia.** Mês anterior/próximo, título com referência, lista/ranking de despesas por categoria com total e participação; indicadores visuais acompanham o agrupamento. `GET /dashboard/categories?month=` devolve agrupamento governado com estados de moeda. Grade responsiva, linhas que acomodam nomes longos, cores temáticas e destaques do módulo.
- **Gestão própria.** [OwnCategoriesManager](../../frontend/src/components/categories/OwnCategoriesManager.tsx) ocupa seção na página existente, sem rota ou navegação nova. Ícone Tag, campo Nome, botões Criar categoria, Renomear, Salvar, Arquivar/Reativar e Revisões. `GET/POST /categories/own`, `PUT /categories/own/{key}`, `PUT /categories/own/{key}/archive`, `GET /categories/own/{key}/history`; JWT, certificado pessoal e `governance.write` nas mutações. Estados vazio, erro, sucesso, conflito 409 e revisão histórica; lista responsiva com quebra dos controles e tokens dos temas existentes. A migration própria está ativa no banco real; homologação de escrita é reservada ao titular. Merge permanece fora do escopo.
- **Estados e próximos.** Carregamento, vazio, erro e indisponibilidade monetária. Difere de `/governance/data/categories`, que é inventário administrativo. `GET /dashboard/categories?month=` separa identidade composta em agrupamentos; renomear altera rótulo atual sem reconstruir snapshot histórico.

### `/budget` — Orçamento financeiro mensal

[Página Next](../../frontend/src/app/budget/page.tsx). 41ª entrada Next após o
checkpoint de 39; aba de Controle Financeiro, distinta do orçamento de metas.

- **Finalidade e controles.** `PageLayout`, cards, lista e `Button` do Design
  System; ícone Wallet. Seletor de competência `month`, seletor de categoria
  (`provider` e `name`), campo de limite BRL e botão Salvar limite. Cada linha
  mostra limite, realizado, restante/excedido, percentual quando definido,
  provisoriedade e falta de cobertura; Editar limite preenche o formulário.
- **Fontes e permissões.** `GET /api/v1/budget/monthly/{month}` e
  `/categories`; `PUT /api/v1/budget/monthly/limits` com revisão esperada.
  JWT e certificado pessoal do ledger são exigidos; escrita requer
  `governance.write`. O backend reutiliza despesas governadas Pierre,
  catálogo efetivo e normalização monetária. Categorias próprias ativas podem
  receber novos limites após ativação da migration; arquivadas preservam
  limites históricos e nomes atuais. Valores do contrato são strings.
- **Estados e apresentação.** Carregamento, schema pendente, erro, vazio,
  competência parcial, limite ausente versus zero, despesa sem cobertura,
  conflito de revisão e confirmação de persistência. Grade de duas colunas
  em largura `sm`, campos empilhados no móvel, tokens de tema Claro/Escuro/
  Sistema. Migration de orçamento aplicada ao banco real em 27/11/2026;
  cadastro real de limites permanece com o proprietário.

### `/recurring-expenses` — Despesas recorrentes observadas

[Página Next](../../frontend/src/app/recurring-expenses/page.tsx). 42ª entrada
Next, em Controle Financeiro, sem alterar a navegação global além da aba.

- **Finalidade e componentes.** `PageLayout`, cards, lista e `Button` existentes;
  ícone `Repeat2`. Resumo separa candidatos, confirmadas e casos em revisão.
  Pesquisa por descrição/categoria e filtro por estado; detalhe abre as
  ocorrências, valores originais, BRL quando certificado, cobertura, fonte,
  periodicidade observada, janela e histórico de decisão.
- **Ações e fontes.** Botões Confirmar, Rejeitar e Revisar exigem evidência
  vigente e revisão esperada. `GET /api/v1/recurring-expenses`,
  `PUT /api/v1/recurring-expenses/{candidate_id}/decision` e
  `GET /api/v1/recurring-expenses/{candidate_id}/history`. Dados vêm das
  despesas governadas Pierre, categorias efetivas FIN-02 e valores FIN-01;
  decisões são trilha separada, sem lançamento financeiro futuro. JWT,
  certificado pessoal `read` e `governance.write` para mutação.
- **Estados e apresentação.** Carregando, vazio, indisponibilidade de schema
  ou certificado, erro, candidato, confirmado, rejeitado, em revisão, evidência
  desatualizada, cobertura parcial, mês em curso e conflito de revisão. O resumo
  e cada recorrência confirmada elegível mostram equivalente mensal/anual,
  última cobrança BRL/data/fonte, ausência de estimativa quando a evidência
  atual é insuficiente e aviso de que não é obrigação futura. Busca e controles
  quebram em telas estreitas; cards e detalhe empilham. Usa tokens dos temas
  Claro/Escuro/Sistema. A revisão `7c8e2f19a4b6` foi ensaiada apenas em
  isolamento no checkpoint de 27/11; aplicada ao banco real em 01/12.

### `/installments` — Parcelamentos

[Página Next](../../frontend/src/app/installments/page.tsx)

- **Hierarquia.** Quatro KPIs mostram compras em andamento, valor total estimado, já pago e restante. Barra de progresso geral e última parcela antecedem abas Em andamento/Finalizadas, lista detalhada e ordenação por restantes, maior ou menor parcela. A densidade varia de uma a quatro colunas. Avisos usam tokens de estado, e a vista disponível mantém superfícies escuras legadas.
- **Dados e estados.** `GET /pierre/installments` retorna resumo e itens somente quando a autoridade permitir. O frontend distingue loading, erro, recusa autorizativa, ausência de fonte e lista disponível vazia. FIN-07 aceito pelo tratamento da indisponibilidade, sem inferência de saldo em aberto. Evidência histórica em [Mercado e disponibilidade](DEFERRED_ISSUES_AND_UX_REVIEW.md#mercado-integrações-e-disponibilidade--2026-11-26).
- **Integração pendente com fatos locais.** O backend agora oferece `GET /api/v1/pierre/installments/observed` com paginação, filtros de data/conta e metadados por transação observada. A tela atual ainda não o consome. Os cards de total, pago, restante e término projetado não podem ser preenchidos por esse contrato; a apresentação de lista observada deve distingui-la de compras e obrigações futuras.

### `/cashflow` — Redirecionamento legado

[Página Next](../../frontend/src/app/cashflow/page.tsx)

Mostra “Redirecionando...” e executa `router.replace("/transactions")`; sem interface de fluxo paralela. Bookmarks preservados em qualquer viewport.

### `/login` — Acesso

[Página Next](../../frontend/src/app/login/page.tsx)

Painel central com marca, e-mail, senha, ação Entrar, carregamento/desabilitação e erro de autenticação. Usa `AuthContext` e `POST /auth/login`; sessão existente conduz à aplicação. Largura contida, adapta ao mobile e tem estilo de autenticação próprio com tons zinc. Sem cadastro público, recuperação ou 2FA nesta árvore. Tela de login observada no [checkpoint cambial](DEFERRED_ISSUES_AND_UX_REVIEW.md#ativação-cambial-real-e-encerramento-do-fin-05--2026-11-26); a própria autenticação owner não compõe aquela evidência.

### `/settings` — Configurações

[Página Next](../../frontend/src/app/settings/page.tsx)

- **Seções.** Segurança, Notificações, Aparência, Dados e Sistema. Alterar senha usa cadeado e consulta `GET /auth/password-change/availability`. Com a revisão real `29ba531c8e74`, mostra senha atual, nova senha, confirmação e botão Salvar nova senha. `POST /auth/password-change` só confirma após commit, limpa a sessão e envia ao login. Erros de senha, validação e limite de tentativas aparecem no formulário. Celular marca 2FA indisponível. Monitor “Esta sessão” é indicação visual. Toggles de e-mail, relatório semanal e anomalia usam estado React.
- **Dados/ações.** Tema Sistema/Claro/Escuro funciona. Idioma PT-BR aparece fixo. Download exporta conteúdo local de perfil e timestamp em JSON. Lixeira, confirmação nativa e reload removem esse conteúdo local. A área usa cards em coluna, linhas com ícone/descrição/controle e tokens de tema. A troca segue [SEC-SESSION](SECURITY_AND_GOVERNANCE.md#sec-session--alteração-de-senha); a senha real do proprietário não foi alterada pelo agente.

### `/profile` — Perfil

[Página Next](../../frontend/src/app/profile/page.tsx)

- **Hierarquia.** Identidade da sessão, renda bruta declarada e proveniência; candidatos recorrentes observados com valor, frequência, meses, datas, avisos e estado das decisões. Ações Salvar/Limpar renda e confirmar, rejeitar, redefinir/recarregar candidatos. Seção de apresentação/profissão local editável à parte (nome preferido, campos de contexto profissional e seletor de perfil).
- **APIs e estados.** `GET/PATCH /profile/context`; `GET /financial-context/income-candidates`, `POST /{id}/confirm`, `POST /{id}/reject`, `DELETE /{id}/decision` nesse recurso. Limpeza é explícita; há loading, vazio, autorização, feedback de ação, recusa e decisão obsoleta. Desktop usa seções largas e grades internas; mobile quebra chips/controles. Mistura tokens e superfícies zinc. Perfil continua fonte do declarado, sem transformar candidatos em renda automaticamente. Evidência R2-B6 em [estado atual](CURRENT_STATE.md).

### `/accounts` — Contas

[Página Next](../../frontend/src/app/accounts/page.tsx)

Cards de resumo exibem número de contas e “Sem saldo conciliado” para disponibilidades bancárias. A grade mostra instituição/nome, tipo/subtipo, provedor e identidade de conta. Ícones e badges tipificam a conexão. `useAccounts` lê `GET /accounts`, com skeleton, vazio e erro/certificado. A grade cresce de uma para duas e três colunas. FIN-11 corrigiu a identidade React composta. A lista identifica contas certificadas; configuração de integração, saldo automático e obrigações permanecem fora dessa tela. Evidência histórica no [FIN-11](DEFERRED_ISSUES_AND_UX_REVIEW.md).

## Investimentos

As rotas abaixo usam [layout Wealth](../../frontend/src/app/wealth/layout.tsx), cards, tabelas, gráficos e abas compartilhados. Cores legadas e alturas locais coexistem com o tema global. Em telas estreitas, cards empilham, tabelas largas rolam e gráficos medem o contêiner. Operações são de leitura. Até o contrato 10.5-B, as métricas operacionais legadas e as observações do MyProfit devem ser entendidas separadamente da análise certificada por posição.

### `/wealth` — Resumo

[Página Next](../../frontend/src/app/wealth/page.tsx)
Cards Carteira de investimentos, Média Mensal (12m), Diferença reportada vs IBOV e Score de Diversificação, com links para páginas correspondentes. Acesso Rápido e Insight de Risco da classe dominante/concentração, com resumo visual. Hooks de crescimento, dividendos, alpha e alocação consomem `/investments/evolution/{summary,history}`, `/investments/dividends/{history,breakdown}`, `/investments/dashboard/allocation`. A diferença reportada é indisponível sem retorno e benchmark na mesma referência; zero observado permanece zero. Skeleton/erro e dado indisponível; sinais de score e benchmarks são legados para fins de escopo 10.5. Evidência parcial de visual 10.R5 em [estado atual](CURRENT_STATE.md).

### `/wealth/patrimonio` — Patrimônio

[Página Next](../../frontend/src/app/wealth/patrimonio/page.tsx)
Cards Carteira de investimentos com competência, Compras na última competência, Rentabilidade informada e Nº de Ativos; composição patrimonial, gráfico Carteira observada e compras, timeline Marcos Patrimoniais e tabela Histórico de Crescimento Mensal. Janelas 3M/6M/1A/2A/Tudo preservam lacunas da série. Lê `/investments/evolution/{summary,history}` e alocação para contagem; origem MyProfit, D1–D36 para consolidação. Sem estado de transação editável. FIN-04 ativo e pronto para aceite, histórico insuficiente fora da cobertura. Captura histórica no [FIN-04](DEFERRED_ISSUES_AND_UX_REVIEW.md).

### `/wealth/allocation` — Alocação

[Página Next](../../frontend/src/app/wealth/allocation/page.tsx)
Painel `DesiredAllocationPanel` adiciona declaração por classe reconhecida
na mesma rota: campos percentuais em texto Decimal, ação Salvar distribuição
de 100%, consulta de revisões e estados não cadastrada, carregando, erro e
migration pendente. `GET/PUT /api/v1/investments/desired-allocation` e
`GET /api/v1/investments/desired-allocation/revisions`; JWT e certificado
`read`/`governance.write`, titularidade no servidor. Ícone/aba existente
permanecem; painel responsivo em grade. Não calcula desvio ou executa operação.
Indicadores valor/Classe Dominante/Concentração Top 5/Total de Ativos; donut Alocação Macro, treemap Posições por Ativo, lista filtrada por classe e Lista Completa de Posições, dados de posição, instituição, classe, quantidade e participação conforme view. Clique filtra classe ou abre ticker. `GET /investments/dashboard/allocation?include_market=false|true`; separa a carga local de atualização de mercado. Loading/erro/parcial e falha do fornecedor preservam dados internos. Futuro 10.5/10.6. Layout gráfico 1+2 colunas em desktop e empilhado no mobile.

### `/wealth/asset/[ticker]` — Detalhe de ativo

[Página Next](../../frontend/src/app/wealth/asset/[ticker]/page.tsx)
Entrada de Alocação/Dividendos, breadcrumb e retorno. Cabeçalho ticker/nome; cards Valoração da posição, custo, Quantidade e Peso na Carteira. Histórico de Preço com seletor de janela e tooltip. Indicadores apresentam Dividend Yield (%), Yield on Cost (recibo) e fundamentos com fonte yfinance (balança). Resumo Proventos traz total, últimos 12 meses e média mensal; Proventos Recebidos tem contador, mini barras e tabela Data/Tipo/Valor por cota/Total. Marcos Históricos e o painel legado Negócios Realizados completam a vista. `GET /investments/asset/{ticker}` separa leitura base e mercado opcional. Skeleton, ativo indisponível, erro de mercado, histórico vazio e ausência explícita de DY/Yield on Cost. Grades em `lg` e tabelas roláveis no mobile. É detalhe operacional de Investimentos, com contrato certificado de Portfolio/Explore pendente.

### `/wealth/dividends` — Dividendos

[Página Next](../../frontend/src/app/wealth/dividends/page.tsx)
O painel na mesma rota distingue a nova medida `recorded_myprofit`: contagens
incluídas/excluídas/futuras, grupos por moeda e tipo, mês, ano, 12 meses,
média dos meses observados e distribuição por ativo/classe, com proveniência
e natureza bruta/líquida indeterminada. Estado sem evidência explica a ausência
de agregados dos runs antigos. Nenhum ícone, navegação ou tema foi substituído;
as tabelas mantêm rolagem horizontal e o painel usa `Coins` existente.
Income V1: pagamentos MyProfit observados, contagem por competência, filtros de ativo/classe/tipo/moeda apresentada, histórico e proveniência por run. `GET /api/v1/income/payments`. Totais financeiros certificados, Yield on Cost e projeções estão indisponíveis por falta de autoridade de base e cobertura; a medida separada de registro da fonte é condicional a vínculo e moeda de apresentação literal por linha. O texto distingue essa moeda da moeda efetiva do pagamento e da moeda nativa do ativo. Competências ausentes não são zero. JWT/escopo certificado exigidos. Estados de loading, recusa, vazio e parcial. Gráfico e tabela adaptam por largura e scroll.

### `/wealth/evolution` — Evolução

[Página Next](../../frontend/src/app/wealth/evolution/page.tsx)
Cards Diferença reportada vs IBOV/CDI, Rentabilidade informada pela fonte e Proventos no Período. Gráfico de percentuais acumulados na referência da fonte, sem rebasing fictício, com seleção de séries; gráfico de compras/vendas/proventos e matriz analítica temporal. `GET /investments/evolution/{summary,history}` mantém `null` em retorno, benchmark e agregados sem cobertura. Linhas exigem ponto da carteira e benchmark no mesmo mês; meses faltantes interrompem a linha. Loading, ausência, parcial e erro são distintos de zero observado. Layout com cards e gráficos de largura fluida, tabela rolável. Benchmark/retorno importados não certificam desempenho 10.5.

### `/wealth/performance` — Performance legada

[Página Next](../../frontend/src/app/wealth/performance/page.tsx)
Rota direta, fora das abas principais. Mostra apenas carteira e proventos observados no resumo MyProfit, quando presentes, com referência mensal, além de aviso explícito de indisponibilidade de ganho, retorno, CAGR, TWR e MWR. `usePerformanceData` usa a leitura compartilhada de `GET /investments/evolution/summary`; não calcula ganho não realizado pela diferença entre patrimônio e compras líquidas. Estados de loading, erro e dado ausente; link contextual para Evolução. Performance, benchmark e atribuição certificadas seguem bloqueadas por 10.5-B.

### `/wealth/positions` — Posições legadas

[Página Next](../../frontend/src/app/wealth/positions/page.tsx)
Rota direta legada, fora das abas principais. Agora redireciona para
`/wealth/allocation`, onde a lista de posições existente identifica a cobertura
e as limitações da valoração. A implementação anterior dependia de
`GET /investments/positions`, ausente do router montado, e calculava KPIs MTM no
navegador; não constituía autoridade certificada de 10.5-B. O hook legado
`usePositionsData` permanece sem consumidor e é candidato a limpeza pontual.

### `/wealth/watchlist` — Lista de acompanhamento

[Página Next](../../frontend/src/app/wealth/watchlist/page.tsx).
Incremento da Jornada E e 40ª entrada Next após o checkpoint de 39.

- **Módulo e ações.** Aba de Investimentos, área conceitual Monitor. Estrela
  na aba e no título, sinal de adição em Adicionar e lixeira em Remover.
  Formulário com Código do ativo e Mercado do ativo. Buscar código e Filtrar
  mercado atuam sobre a lista carregada. Cada linha mostra código e mercado.
- **Fontes, API e permissões.** A declaração é persistida em
  `watchlist_entries`. `GET/PUT /api/v1/watchlist` lista/adiciona e
  `DELETE /api/v1/watchlist/{market}/{symbol}` remove. JWT geral e UUID do
  titular em todas as operações. A lista independe de cotações e IA.
  O vínculo ao detalhe legado aguarda identidade e titularidade compatíveis.
- **Estados e apresentação.** Sessão pendente, carregamento, vazio, sem
  resultados e erro com tentativa novamente. A revisão real da Watchlist foi
  aplicada em 27/11; a escrita real ainda aguarda homologação do proprietário.
  Feedback após confirmação. Formulário e filtros empilham no celular e usam
  colunas em telas largas. Botão compartilhado, tokens e temas Claro,
  Escuro e Sistema.

## Inteligência Patrimonial

### `/wealth-intelligence` — Wealth Home

[Página Next](../../frontend/src/app/wealth-intelligence/page.tsx)

- **Hierarquia.** `WealthHomeExperience` com seletor mensal, indicadores Health/Goals, carteira observada e modal de proveniência, análises sob demanda e seleção transitória de Planning/FIRE. Links de detalhes levam a Health com competência, Metas, Investimentos, Planning e FIRE. Painel de resultado integrado permite revisão e limpeza da seleção; estado em memória da sessão.
- **Fonte e visual.** `GET /wealth-home?reference_month=YYYY-MM`, Health e Goals autorizados pelo backend, carteira por fonte certificada e dados transitórios explicitamente selecionados. Loading, componentes indisponíveis, bloqueio, cobertura parcial, vazio com links a importação/Health, erro/retry. Cards e painéis empilham no móvel; modal de proveniência com plano de fundo. Componentes demonstrativos de carteira/alocação e Advisor bloqueado são condicionais. Evidências R5/W2 e revisão Comparar→FIRE no [estado atual](CURRENT_STATE.md).

### `/wealth-intelligence/position` — Posição patrimonial

[Página Next](../../frontend/src/app/wealth-intelligence/position/page.tsx)

- **Hierarquia.** Composição (investimentos, disponibilidades, outros ativos/obrigações, bruto, líquido, motivos de cobertura e proveniência), data-base, formulário de componente (tipo, conta certificada composta ou declarada, nome), formulário de observação (componente, valor nativo, BRL/USD/EUR/GBP/JPY, conciliação com carteira, referência privada, revisão), confirmação de ativos/passivos completos e histórico.
- **Ações e fontes.** Cadastrar, registrar, corrigir, invalidar e confirmar cobertura. `GET /patrimonial/register?month=YYYY-MM&reference_date=YYYY-MM-DD` abastece a tela; o histórico mensal de Investimentos usa `GET /patrimonial/history?window=`. Escritas usam `POST /patrimonial/{subjects,observations,coverage}`. Mostra taxa/data/fonte/versão USD quando elegível, valor nativo e motivo quando indisponível. Exige identidade/certificado, revisão nas mutações e observações temporais compatíveis. Loading/autorização, conflito, erro, sucesso e vazio. Duas colunas em largura útil, formulários empilhados em mobile e tokens de tema. Escrita real e aceite reservados ao titular. Evidência isolada e HTTP local em [ativação cambial](DEFERRED_ISSUES_AND_UX_REVIEW.md#ativação-cambial-real-e-encerramento-do-fin-05--2026-11-26).

### `/goals` e `/wealth-intelligence/goals` — Metas

[Página original](../../frontend/src/app/goals/page.tsx) · [Alias](../../frontend/src/app/wealth-intelligence/goals/page.tsx)
O segundo caminho reexporta o primeiro. Filtros de status, cards com tipo/título, descrição, alvo/valor atual, aporte planejado, prazo, prioridade, progresso/dado em falta. Ações Criar, Editar, Excluir, Planejar ou seguir ao FIRE quando elegível. Modal com nome, tipo, descrição, meta, valor atual, aporte, data, prioridade e estado quando edição. Confirmação separada de exclusão. `GET/POST /goals`, `GET/PUT/DELETE /goals/{id}` e modelos de progresso/monitoramento conforme o consumidor. Loading, vazio, erro e retorno após salvar, com cards compactáveis, controles e modal responsivos. A navegação contextual preserva as premissas explícitas. Capturas no [aceite Goal→FIRE](CURRENT_STATE.md#2026-11-23--goal--fire-contextual-implementado).

### `/wealth-intelligence/health` — Saúde Financeira

[Página Next](../../frontend/src/app/wealth-intelligence/health/page.tsx)
Mês selecionável; KPIs Receitas, Despesas, Fluxo líquido, Taxa de poupança; histórico em gráfico mensal e tabela paginada (mês/receitas/despesas/fluxo/taxa); ranking de categorias, tendências e sinais de despesa com expansão de demais itens, severidade e detalhes. `GET /financial-health/{cashflow,history,categories,anomalies,trends}` pelo mês. Separa lacuna, incerteza, provisoriedade e falta de autorização. Grades md/xl, tabela horizontal, gráficos acessíveis e cores semânticas em claro/escuro. Referências Health→Planning são delimitadas. Evidências [10.2 e R6](CURRENT_STATE.md).

### `/wealth-intelligence/planning` — Planejamento

[Página Next](../../frontend/src/app/wealth-intelligence/planning/page.tsx)

- **Navegação.** Três intenções conforme ADR-024. Simular abre projeção; Objetivo oferece meta livre, aporte necessário ou Meta cadastrada; Comparar combina cenários A/B ou abre revisão integrada. `PlanningInputs`, capabilities e `PlanningCharts` mantêm formulário e resultados por modo.
- **Formulários/ações.** Patrimônio inicial manual, fato elegível da meta ou prévia MyProfit, data/horizonte, aporte, retorno, basis nominal/real e inflação quando aplicável. Objetivo inclui alvo, prazo, seleção de metas, uso opcional de prazo/aporte cadastrado e referência de Selic/IPCA. Orçamento multi-meta tem total explicitamente informado, alocações A/B, saldo/excesso, disponibilidade e distribuição; comparação tem premissas e resultados lado a lado. Salvar/retomar/excluir Cenário Salvo V1 opera em premissas declaradas; ações explícitas passam valores a Simular/Comparar/FIRE e selecionam resultado transitório da Home. Área de Lab mostra estado fechado, demonstrações Fake e painéis de explicação/recuperação apenas nos recortes permitidos.
- **Resultados e estados.** Resumo, valor final e alvo, prazo/alcance, aporte requerido, timeline em gráficos e tabelas conforme modo, diferenças da comparação, lista/recibos de cenários. Loading, invalidade, fonte ausente, blocker específico, versão obsoleta, falta de acesso e ausência de dados. Respostas canceladas não sobrepõem resultados vigentes. Desktop com painéis lado a lado onde aplicável; abas e resultados empilham/rolam em mobile. Tokens de tema e gráfico.
- **APIs.** `POST /planning/{projection,target-achievement,required-contribution,scenarios/compare,goals/budget-preview}`; `POST /planning/goals/{id}/projection`; `GET /planning/goals/{id}/context`, `/planning/{portfolio-source-preview,selic-reference,ipca-reference}`; `GET/POST/PUT/DELETE /planning/saved-scenarios` conforme recurso; sessão/consulta separada de Health via `goals/budget-context`, laboratório/explicação em rotas próprias, sempre condicionadas ao gate.
- **Futuro/evidência.** 10.3.7-A, consumos adicionais e IA operacional são escopos próprios. Capturas de transferência, comparação integrada, cenários e Lab Fake em [estado atual](CURRENT_STATE.md) e testes E2E indicados abaixo.

### `/wealth-intelligence/fire` — Independência Financeira

[Página Next](../../frontend/src/app/wealth-intelligence/fire/page.tsx)
Três modos Resumo, previsão de data e aporte necessário. `FireInputs` com patrimônio inicial, gasto mensal, taxa de retirada, retorno esperado e basis/inflação, aporte/horizonte ou data desejada conforme modo. Revisão de premissa trazida do Planning e contexto opcional da meta, ambos explicitamente confirmáveis/descartáveis. `FireResults` mostra alvo, situação/gap, data/tempo, aporte, proveniência e timeline quando aplicável; pode mostrar resultado na Home. `POST /fire/analysis`, contexto da meta via endpoints oficiais de Goals/FIRE/Planning. Loading, erro, ineligibilidade e limpeza na troca de sessão. Grade da capacidade empilha no mobile, tokens claros/escuros. Alternativa A aceita, vínculo financeiro automático permanece fora do escopo. [Aceites e capturas](CURRENT_STATE.md#2026-11-23--goal--fire-contextual-implementado).

## Governança e dados administrativos

As abas principais usam `TopNav` e MyProfit usa `DataNav`. Tabelas de administração reutilizam `DataTable` e formulários usam `AdminEditDialog` e variantes. A superfície `/governance` combina rotas Pierre certificadas e router administrativo legado autenticado. O certificado Pierre não é uma afirmação de homologação de cada escrita MyProfit legada. Listas largas preservam o scroll da tabela e formulários estreitos se empilham. Controles/contratos sem montagem são explicitados por tela.

### `/governance` — Visão geral

[Página Next](../../frontend/src/app/governance/page.tsx)
Título, Atualizar, Nova Importação, resumo de transações/classificação/entrada/saída/pendências e atalhos Pierre/MyProfit/Importações/Auditoria conforme render. `GET /governance/summary` governado. Skeleton, erro e aviso para pendências, link à fila; cards empilham no mobile. Tema misto com badges de resultado. Futuro Data & Governance e saúde dos dados, distintos de Saúde Financeira.

### `/governance/classify` — Pierre Finance

[Página Next](../../frontend/src/app/governance/classify/page.tsx)
Filtros status de governança, classe econômica, datas, categoria efetiva e ordenação asc/desc. Grade de data, descrição/categoria, valor e estado/classificação, botão governar, chips e paginação; usa `GET /governance/transactions` e detalhe composto. Modal compartilhado com Transações. Loading, vazio, erro/certificado, retorno atualizado. Lista larga e filtros agrupados em desktop, controles quebram linha e modal rola no estreito. Cores de badges e tabela legadas ainda coexistem com o modal tokenizado. [Evidência FIN-02](DEFERRED_ISSUES_AND_UX_REVIEW.md).

O link de Qualidade com `provider` e `external_id` abre o mesmo modal por
identidade composta e `GET /governance/transactions/{provider}/{external_id}`;
falha de autorização ou detalhe ausente permanece erro, sem edição paralela.

### `/governance/quality` — Qualidade dos dados

[Página Next](../../frontend/src/app/governance/quality/page.tsx), 43ª entrada
Next. Aba de Governança com `PageLayout`, `Button`, ícone `ShieldCheck`, cards,
tabela rolável e detalhe expansível. Campos: competência mensal, origem,
tipo explícito, regra e resultado. Botões de paginação, Evidência e Abrir
transação; este último navega ao modal governado existente. Resumo distingue
transações analisadas, ocorrências de atenção/inconsistência e transações
distintas afetadas. Por regra mostra elegíveis, avaliáveis, válidas, atenção,
inconsistentes, indeterminadas, qualidade e cobertura com numerador/
denominador. Evidência contém códigos, não valores privados.

`GET /api/v1/governance/data-quality/monthly/{month}` com `source`,
`transaction_type`, `rule_id`, `result`, `offset` e `limit` usa certificado
pessoal `read`, JWT, ledger Pierre governado e normalização FIN-01. Estados:
sem sessão, carregando, erro/certificado, vazio, competência parcial,
indeterminado/não aplicável e percentual indisponível. Competências anteriores
são recomputadas com a governança atual. Filtros quebram linha no mobile,
tabela rola horizontalmente e cards empilham; tokens Claro/Escuro/Sistema.
O score global diagnóstico e a completude por escopo foram acrescentados em
02/12/2026; não há escrita financeira nessa superfície.

#### Modal compartilhado — Governança de Transação

[TransactionGovernanceModal](../../frontend/src/components/governance/TransactionGovernanceModal.tsx) e [TransactionCustomizationFields](../../frontend/src/components/governance/TransactionCustomizationFields.tsx). Header com descrição original/vigente, data, categoria, valor, moeda, status; destaque do original e da conversão FIN-01. Escolha de classificação Entrada/Saída/Ignorar, notas e vínculo de investimento quando aplicável. Histórico por evento/anterior/novo, autor/data e restauração para ações elegíveis. Seção Personalização tem descrição editável, categoria pelo catálogo composto, opções de remoção/uso da fonte e Salvar personalização separado de Salvar classificação. X fecha. Erros em português, bloqueio durante salvamento, recuperação sem sobrescrita automática no conflito 409, confirmação/feedback quando aplicável.

`PATCH /governance/transactions/{provider}/{external_id}/{customization,classify}`, `GET …/history`, `POST …/rollback/{audit_id}`; usa `read`, `governance.write` ou `history` conforme operação. Escrita de personalização inclui revisão, campo omitido preserva dado, `null` remove; não edita RAW. A versão do modal após FIN-02 inclui validação visual desktop e mobile em [evidências do FIN-02](DEFERRED_ISSUES_AND_UX_REVIEW.md).

### `/governance/audit` — Auditoria

[Página Next](../../frontend/src/app/governance/audit/page.tsx)
Tabela de eventos de governança por ação/data, vínculo da transação, valores anterior/novo e autor; badges de classificação, personalização e rollback e link à tela Pierre. Filtro de ação e atualização, sem histórico de importação nesta tabela. `GET /governance/audit-log` com `limit`, `action`, `provider` no backend, capacidade `history`. Loading, nenhum evento, erro/recusa. Tabela rollável e filtros adaptáveis no mobile; estilos de estados/cores legados. Futuro: composição de trilhas com semânticas separadas.

### `/governance/data` — Entrada MyProfit

[Página Next](../../frontend/src/app/governance/data/page.tsx)
Redirecionamento servidor para `/governance/data/positions`. `DataNav` é parte dos destinos, sem outra tela agregadora.

### `/governance/data/positions` — MyProfit · Posições

[Página Next](../../frontend/src/app/governance/data/positions/page.tsx)
`PositionsTab` lista ticker, classe, data efetiva, escopo/conta, fonte, quantidade, preço médio, total investido, observação, ações. Filtros ticker/classe/data e paginação. Lápis abre formulário com ticker e data bloqueados, classe e observação editáveis, Cancelar e Salvar. `GET /governance/positions` por filtros e `PUT /governance/positions/{ticker}/{snapshot_date}` têm montagem. A edição tem escopo restrito e trata ambiguidade de identidade. Loading/auth/erro, vazio e retorno após editar. FIN-06/08 aceitos e Portfolio Intelligence segue futuro. [Formulário de ajuste](../../frontend/src/components/admin/PositionEditDialog.tsx)

### `/governance/data/evolucao` — MyProfit · Evolução

[Página Next](../../frontend/src/app/governance/data/evolucao/page.tsx)
`EvolucaoTab`, tabela paginada com competência, carteira observada, % mensal/acumulada, compras, vendas, proventos e IBOV mensal. `GET /governance/data/evolution` com `limit/offset/account_id`; valores ausentes mantêm lacunas. Skeleton/recusa/vazio, sem formulário de escrita de snapshot. Tabela densa com scroll. Futuro: somente cobertura histórica governada.

### `/governance/data/dividends` — MyProfit · Proventos

[Página Next](../../frontend/src/app/governance/data/dividends/page.tsx)
`DividendsTab` com ticker/tipo/período e paginação. Tabela ticker, evento, valor, pagamento, observação e ações. `GET /governance/dividends` montado. Lápis abre formulário com ID econômico bloqueado, ticker, tipo de evento, observação, Cancelar e Salvar. `PUT /governance/dividends/{idEconomico}` chamado pelo formulário não tem correspondente montado. Modal pode cair em erro e a leitura tem loading/vazio/auth. Futuro contrato de revisão de provento preserva a evidência importada. [Formulário](../../frontend/src/components/admin/DividendEditDialog.tsx)

### `/governance/data/categories` — MyProfit · Catálogo

[Página Next](../../frontend/src/app/governance/data/categories/page.tsx)
`CategoriesTab` apresenta nome, contagem, indicador de relevância, busca local, paginação e ação de merge. O diálogo mostra origem bloqueada, quantidade afetada, entrada textual do destino, aviso, Cancelar e confirmação. `GET /categories` montado para leitura. `POST /governance/categories/merge` sem montagem. Loading/vazio/auth/erro. Futuro catálogo próprio usa identidade composta e exige regra explícita de merge. [Diálogo](../../frontend/src/components/admin/CategoryMergeDialog.tsx)

### `/governance/imports` — Central de Importações

[Página Next](../../frontend/src/app/governance/imports/page.tsx)
Cabeçalho com Atualizar e Nova Importação. Tabela Data/Origem/Arquivo ou lote/Status/Lidas/Inseridas/Ação, badge do run e links Revisar ou Detalhar conforme estado. `GET /governance/imports?limit=50`. Loading, erro/autorização, lista vazia, registros em revisão ou concluídos. Scroll local da tabela e toolbar responsiva. Fonte, data efetiva e ingestão têm semânticas distintas, conforme FIN-06.

### `/governance/imports/new` — Nova Importação

[Página Next](../../frontend/src/app/governance/imports/new/page.tsx)
O formulário MyProfit oferece data de referência declarada somente para Ativos,
data de exportação separada, escopo e custódia única opcional. Não oferece
moeda nativa global. Proventos usam data de pagamento por linha e Evolução usa
competência por linha. Esses campos seguem no `POST /governance/imports/upload`.
O backend separa declarações dos cabeçalhos/valores do arquivo e registra
SHA-256 no run; o ícone `FileUp`, dropzone, ações e estados atuais permanecem.
Em telas estreitas, os campos empilham; tema e tokens existentes seguem vigentes.
Breadcrumb, seletor de origem, instruções por arquivo, textarea para colar extrato quando oferecido ou dropzone/seletor de arquivo. Ações Enviar/Validar, limpeza e abertura da revisão; preview com contagem/staging e feedback por origem. `POST /governance/imports/upload` (multipart). O formulário legado de importação genérica pode oferecer material Pierre, cuja API recusa nesse caminho e indica importação Pierre certificada. Upload MyProfit usa sessão backend, loading, erro de validação, sucesso e navegação para `review?run=`. Coluna contenida e controles antigos zinc.

### `/governance/imports/review` — Revisar Importação

[Página Next](../../frontend/src/app/governance/imports/review/page.tsx)
Entrada obrigatória `?run=`; breadcrumb, nome/status, cards de linhas válidas/atualizações/inalteradas/erros, parâmetros (escopo da conta/carteira, data de referência do snapshot quando exigida), tabela Linha/Ativo ou referência/Status/Observação, log detalhado, ações Confirmar e Cancelar com estados pendentes e confirmação. Busca detalhe, `GET …/staging-items` e chama `POST …/confirm` ou `…/rollback` no run. Mostra ausência de ID, loading, erro, sucesso e valida parâmetros por fonte. Tabela larga e painéis empilháveis; superfícies legadas nesta tela. Restauração do backup é uma operação distinta do rollback do run.

`POST …/preview` exibe também avisos de declarações legadas e, em conflito
monetário único, conta, ativo, tipo, datas, valor anterior/novo, diferença
numérica, moeda de apresentação, moeda antiga não comprovada, quantidade e
valor por cota. O botão Confirmar permanece inativo em estado `BLOCKED`.

### `/governance/imports/[id]` — Detalhe do lote

[Página Next](../../frontend/src/app/governance/imports/[id]/page.tsx)
Topo com retorno e badge, data/origem/nome, contadores de leitura/inserção/atualização, card Referência dos dados (data de observação da posição e limites de replay) e áreas de log conforme run. Ação de revisão quando aplicável. `useAuditRunDetail` chama `GET /governance/imports/{run_id}`. Loading/404 ou autorização/erro e estados de evidência desconhecida. Cards quebram em uma coluna. Superfícies semânticas ajustadas na estabilização, com evidência FIN-06; sem reprocessar histórico a partir da apresentação.

### `/governance/database` — Diagnóstico local do banco

[Página Next](../../frontend/src/app/governance/database/page.tsx)
Rota direta vinculada na Governança. `DatabaseAdminPage` apresenta cards de revisão, tamanho, WAL, integridade e importações do titular via `GET /operations/database`. Sem SQL arbitrário ou manutenção. Estado de loading, erro/certificado e dado ausente; ícones `Database` e `ShieldCheck`. JWT e certificado exigidos. Cards empilham no mobile; tokens e temas existentes.

### `/governance/learning` — Observabilidade de aprendizado legada

[Página Next](../../frontend/src/app/governance/learning/page.tsx)
Rota direta, sem aba principal. Grid de métricas, Top Regras e Regras Problemáticas, visual de hits/misses/confiança por ciclo, tabela status/tipo/padrão/score/hits-misses/atualização; carregamento e erro de coleta. Chama `/governance/learning/metrics`, `…/rules/top?limit=10`, `…/rules/problematic?limit=10` e `…/rules?limit=50`; nenhuma montagem atual. Cards e tabela em layout escuro legado. Tela não comprova produção de dataset ou treinamento; ver reconciliação da Fase 3/4.7/4.8.

### `/governance/reconciliation` — Diagnóstico documental de importações

[Página Next](../../frontend/src/app/governance/reconciliation/page.tsx)
Rota direta vinculada na Governança. `ReconciliationPage` filtra origem e lista os últimos runs com contagens e estado de divergência, via `GET /governance/reconciliation/diagnostics`. Links levam à revisão governada; não há aprovação automática de correspondências. Loading, vazio, erro/certificado e divergência não avaliada são explícitos. Cards empilham no mobile; tokens e temas existentes. A conciliação patrimonial D20–D24 segue separada.

## Catálogo e filtros HTTP

As montagens abaixo são as de [backend/main.py](../../backend/main.py), [Pierre read router](../../backend/domains/pierre/read_router.py), [governance router](../../backend/domains/pierre/governance_router.py) e [Dashboard](../../backend/api/routers/dashboard.py). Os routers homônimos legados em `backend/api/routers/{accounts,categories,transactions}.py` não estão incluídos nesse entrypoint.

- `GET /accounts` retorna lista `AccountOut` com provider/external_id, nome, tipo/subtipo, banco e conector. Não declara query params. `useAccounts` sabe serializar `is_active/type`, mas este router não oferece esses filtros.
- `GET /categories` retorna `CategoryOut[]` com provider, name, normalized_name, transaction_count; contagem por rótulo RAW. Não declara busca, paginação ou merge; `useCategoriesAdmin` pagina a lista local. Categorias efetivas das despesas têm autoridades diferentes nas consultas de agregação.
- `GET /transactions` retorna `TransactionOut[]` com identidade composta de transação/conta, descrição/categoria original e vigente, campos monetários, status/tipo/data, contexto legado e personalização. Sem query params. O grid atual usa a versão paginada e governada.
- `GET /governance/transactions` devolve itens e total; query `governance_status`, `economic_classification`, `account_external_id`, `account_provider`, `category` RAW, `effective_category`, `q` até 200 caracteres, `start_date`, `end_date`, `sort_dir`, `page`, `page_size` até 200. Filtro temporal usa data da API da transação. Detalhe por `{provider}/{external_id}` fornece `TransactionDetailOut` com governança/histórico conforme permissão. Mutação e trilha usam ações do modal; histórico e rollback têm execução própria.
- `GET /governance/summary` devolve `SummaryOut` (totais de transações e montantes normalizados/filtros); query `start_date/end_date/economic_classification/category/effective_category/q/account_external_id/account_provider`. Pendências são contadas no período completo. `GET /governance/audit-log` retorna eventos decrescentes, com `limit` 1–500, `action/provider`.
- `GET /dashboard` fornece totais legados (contas/categorias/transações, total monetário, estado e provisoriedade). `GET /dashboard/{summary-v2,pacing-v2,heatmap,categories,wealth}` usa mês e DTO por vista (indicadores/ritmo/dias/agrupamentos/composição). Health usa orçamento de referência e disponibilidade própria, sem assumir autorização do Dashboard.
- `GET /governance/positions` aceita `ticker/classe_ativo/snapshot_date/limit/offset`; proventos usam `ticker/tipo_evento/start_date/end_date/limit/offset`; evolução aceita `account_id/limit/offset`. Listas admin paginadas por total e itens. `GET /governance/imports` é histórico de runs, independente da trilha de governança de transações.

## Evidências visuais e questões registradas

- Checkpoint R5 tem aceite do proprietário para desktop/tablet/mobile. Não é uma matriz exaustiva de todas as rotas, estados, temas ou acessibilidade. Os fluxos anteriores dos E2E de [Health, Planning, Cenários e Goal→FIRE](../../tests/e2e) permitem repetir capturas sintéticas em escopo autorizado. [Estado atual](CURRENT_STATE.md).
- A série de Goal→FIRE registra sete capturas entre `01-goals-elegivel-desktop.png` e `07-fire-meta-removida-desktop.png`. Comparar/FIRE e Home integrada têm oito capturas no checkpoint de 20/11. A demonstração Fake do Lab registra `available-798x676.png` e `available-390x844.png` e vistas de contexto. Esses arquivos são referenciados pelas evidências locais anteriores e estão fora do Git. [R6 e Lab no estado atual](CURRENT_STATE.md).
- Arquivos sintéticos localizados para consulta neste computador. [Metas desktop](C:/Users/Cleidson/AppData/Local/Temp/finanalytics-goal-fire-a278ad4fdcad4289848d14f14d695e23/visual/01-goals-elegivel-desktop.png) · [FIRE desktop após remoção](C:/Users/Cleidson/AppData/Local/Temp/finanalytics-goal-fire-a278ad4fdcad4289848d14f14d695e23/visual/07-fire-meta-removida-desktop.png) · [Lab Fake a 798 × 676](C:/Users/Cleidson/.codex/visualizations/2026/11/02/01a19a43-eb33-7cb3-8cb0-1183fa46e755/r4g-planning-20261118-254f645a/available-798x676.png) · [Lab Fake a 390 × 844](C:/Users/Cleidson/.codex/visualizations/2026/11/02/01a19a43-eb33-7cb3-8cb0-1183fa46e755/r4g-planning-20261118-254f645a/available-390x844.png). Para cópias do repositório em outra instalação, usar os scripts E2E e os registros de aceite acima.
- Para FIN-01/02, estabilização do frontend, patrimônio/posição e visual BRL/USD, usar as referências a Playwright e capturas em [issues e evidências da estabilização](DEFERRED_ISSUES_AND_UX_REVIEW.md). Após ativação cambial real, a verificação do navegador parou no login e a prova autenticada permanece pendente. Sem captura nova ou uso de dados reais nesta reconciliação.
- Questões para uma futura revisão autorizada: contraste e semântica de componentes legados, tabelas densas com rolagem, foco/teclado/conteúdo de diálogos, paridade temática dos gráficos e telas diretas órfãs. [Observações UX-1 a UX-4](DEFERRED_ISSUES_AND_UX_REVIEW.md#inventário-futuro-de-ux) registram navegação estreita, seletor FIRE, terminologia e redundância de mensagem. Também documentam apresentação ISO dos cenários, mensagem de trajetória e selo “Em construção”. Chave React, cancelamentos e dimensões dos gráficos têm correções aceitas em FIN-09/11/12.
