# Pendências de estabilização e revisão de UX

Relatos originais registrados em 20/11/2026.

**FUNCTIONAL STABILIZATION AUTHORIZED BY OWNER — 2026-11-23**

FIN-01 a FIN-12 estão liberados para triagem e diagnóstico direcionado.
Cada correção depende de aprovação própria. A ordem da fila oficial segue
vigente.

## Dados financeiros e importações

- **FIN-01 — Moedas na importação Pierre.** Transações originalmente em dólar
  aparecem em Gastos Mensais como reais, aparentemente sem conversão. Conferir
  moeda e valor originais, moeda de apresentação, taxa e data de câmbio, casos
  multimoeda e os contratos entre importação, persistência e apresentação.
- **FIN-02 — Alterações sobrescritas na reimportação Pierre.** Valores editados
  diretamente no banco seriam substituídos na importação seguinte. Investigar
  autoridade da fonte, reprocessamento, idempotência, correções governadas do
  usuário, resolução de conflitos e preservação de alterações autorizadas.
- **FIN-03 — Card Patrimônio Total do Dashboard.** A composição exibida diverge
  da expectativa do proprietário. A revisão deve definir patrimônio, saldos,
  investimentos, passivos, moedas, conversões, relação com fluxo e gastos,
  proveniência e prevenção de dupla contagem. Qualquer inclusão de gastos no
  cálculo depende de decisão financeira.
- **FIN-04 — Histórico patrimonial por competência.** Há dúvida sobre a suficiência
  dos estados históricos de investimentos. O comportamento desejado é mostrar
  **Sem dado governado** nos meses sem estado histórico governado. Reconstrução
  com posições e cotações atuais exigiria contrato e evidências apropriados.
- **FIN-05 — Lentidão e falhas yfinance.** O proprietário observou demora na abertura
  de Investimentos e mensagens repetidas `Expecting value: line 1 column 1 (char 0)`,
  `No price data found, symbol may be delisted (period=5d)` e `YFinance sem dados para ...`,
  em ativos brasileiros, americanos, ETFs e BTC. Investigar provedor, respostas,
  conectividade, limites, repetição, timeout, cache, paralelismo, degradação e
  tempo de abertura. As mensagens isoladas são insuficientes para confirmar deslistagem.
  Em conjunto com FIN-04, investigar o fallback cambial fixo de `5.0` e o uso
  de uma única cotação na conversão de séries históricas. O impacto ainda
  precisa ser medido. Esses mecanismos ficam fora do ledger Pierre.
- **FIN-06 — Snapshots da Central de Importações.** Verificar se guardam estados
  completos ou evidências e diferenças de importação. Inspecionar granularidade,
  imutabilidade, referência e captura, quantidades, preços, moedas, proveniência,
  capacidade de reconstrução e requisitos de certificação histórica.
- **FIN-07 — Parcelamentos HTTP 403.** Relato de falha em
  `GET /api/v1/pierre/installments`. Distinguir autenticação, autorização, gates
  e regressão antes de considerar mudanças de permissão.
- **FIN-08 — Posições aparentemente duplicadas.** O proprietário observou mais
  de 490 posições aparentemente repetidas em `/governance/data/positions`.
  Investigar identidade, fonte, identificador externo, reimportações, upsert,
  idempotência, apresentação e efeitos sobre agregações. É um risco potencial
  de qualidade financeira com causa pendente. Intervenções operacionais e
  deduplicação dependem de diagnóstico e autorização próprios.

## Interface, segurança e diagnóstico

- **FIN-09 — AbortError no Planning.** A leitura de `/goals` registraria
  `AbortError` na desmontagem ou atualização do efeito React. Distinguir
  cancelamento esperado tratado nos logs de uma regressão funcional.
- **FIN-10 — HTTP 503 no laboratório de IA.** Os endpoints demonstrativos
  retornariam 503. Distinguir bloqueio intencional de falha de implementação,
  preservando os gates de segurança.
- **FIN-11 — Chave React na página Contas.** Relato do aviso
  `Each child in a list should have a unique "key" prop.` em `AccountsPage`.
- **FIN-12 — Console e Recharts.** Registrar o aviso de dimensões preexistente,
  mensagens encaminhadas por `RechartsConsoleWarningFix` e a necessidade de
  separar avisos, erros de API e cancelamentos esperados.

## Triagem da estabilização

- **Integridade financeira.** Diagnóstico inicial FIN-01, seguido de FIN-02
  e FIN-03. FIN-04 trata cobertura por competência. Em FIN-07, o 403 do
  proxy Pierre é previsto enquanto faltar escopo certificado para os
  parcelamentos. Em FIN-09, verificar se o cancelamento esperado afeta a
  jornada ativa.
- **Estabilidade operacional.** Priorizar a verificação de identidade em
  FIN-08 e do significado dos snapshots em FIN-06. Em FIN-05, separar
  latência de falha de dados no mesmo diagnóstico. FIN-11 e FIN-12 seguem
  para verificação de renderização e console. Em FIN-10, distinguir
  `LAB_DISABLED` de indisponibilidade e avaliar a comunicação do motivo.
- **Etapas posteriores.** Revisão completa de UX/UI adiada e homologação
  integrada pendente. Autorizações de diagnóstico preservam os gates.

### FIN-01 — primeiro diagnóstico

No teste dirigido em SQLite 3.54.1 descartável, a importação autenticada com
Pierre simulado preservou `10.25 USD` e `20.50 BRL` no ledger. As duas APIs
de transações devolveram moeda e valor. Após classificação sintética como
despesa, os resumos de governança e do Dashboard, o ritmo de gastos, o mapa
de calor e as categorias retornaram `30.75` sem unidade monetária. A consulta
de fluxo do Health produziu o mesmo agregado. O campo `patrimonio` do
Dashboard devolveu `-30.75` porque utiliza o saldo líquido mensal. O
formatador legado exibiu `R$ 30,75`.

A causa demonstrada combina soma de moedas na leitura e rótulo BRL fixo
na apresentação. A reprodução sintética distingue esse comportamento
de perda de moeda na ingestão. A evidência não determina a extensão em
dados reais nem a cobertura histórica. [Agregação de governança e Dashboard](../../backend/domains/pierre/repository.py#L387)
 · [Agregação Health](../../backend/domains/health/repository.py#L33)
 · [Formatação da interface](../../frontend/src/lib/utils.ts#L8).

### FIN-01 — correção do recorte legado

**FIN-01 — PARTIALLY REMEDIATED / BRL NORMALIZATION PENDING**

Transações e Governança exibem valor, sinal e moeda nativa. Quando a
moeda é indeterminada, o valor aparece sem símbolo e com aviso. Os
resumos legados retornam `null` nos valores e comparações monetárias
afetados, com `currency_status: INCOMPATIBLE_CURRENCY`. No mapa de calor
e na distribuição por categoria, o mesmo código é devolvido em HTTP
422 sem alterar o formato da lista disponível. O filtro de Transações
aplica a identidade composta da conta à listagem e ao resumo. A soma
BRL válida usa Decimal antes da serialização legada.

Validação em 24/11/2026 com SQLite 3.54.1 descartável e sem remediação
histórica. Passaram 292 testes backend e 15 frontend, TypeScript,
ESLint direcionado e build Webpack. O Playwright validou totais BRL,
indisponibilidade no recorte misto, moeda nativa e alternância de conta
nos dois tamanhos de tela. As oito capturas e `playwright-result.json`
estão em
`%LOCALAPPDATA%/Temp/finanalytics-fin01-377bdd8b8e934bdb8661465406201f8c/visual`.
O aceite do recorte legado está pendente.

**Health.** Os DTOs de caixa, histórico e categorias requerem valores
monetários. O contrato distingue lacuna histórica de mês explicitamente
zero e os serviços recebem fatos mensais em Decimal. A proteção exige
autorizar uma semântica de indisponibilidade monetária por indicador e
competência, incluindo o tratamento em histórico, médias, tendências e
referências dependentes e a preservação dos resultados independentes.
Até essa decisão, a leitura Health diagnosticada continua exposta à soma
incompatível. [DTOs Health](../../backend/application/dtos/financial_health_response_dto.py#L7)
 · [Contrato de dados Health](DATA_AND_SOURCE_OF_TRUTH.md#financial-health-data-semantics-lote-102).

FIN-03 conserva a decisão de composição patrimonial. Câmbio, remediação
histórica, migrations e alteração de RAW ficam fora da entrega.

### FIN-01 — normalização em BRL

Em 24/11/2026, o proprietário esclareceu que despesas internacionais devem
integrar o controle financeiro em BRL, preservando valor e moeda originais.
A inspeção local somente leitura mostrou que o importador guarda
`amount_in_account_currency` em `transactions.extra_json`. O modelo de conta
do Pierre carece de moeda explícita. O valor alternativo, com representação
textual ou numérica, ainda exige comprovação de moeda, significado e situação
de liquidação. Lançamentos de IOF têm identidade própria. A fatura pode
agrupar compras e IOF sem identificar qual cobrança pertence a qual compra.
[Mapeamento RAW](../../backend/domains/pierre/mapper.py#L50)
 · [Modelos Pierre](../../backend/domains/pierre/models.py).

A estratégia proposta prioriza o valor nativo em BRL e, para compras em
outra moeda, o valor BRL observado por operação quando corroborado pela
fonte. A consolidação deve contabilizar uma representação por operação e
preservar o IOF separado conforme a evidência de inclusão, com atenção a
pagamentos de fatura. Estimativa por cotação histórica exige contrato que
defina fonte, data-base, direção, dias sem observação, arredondamento Decimal
e proveniência. A SGS 1 tem finalidade de referência. A proteção do
FIN-01 cobre recortes sem valor confiável. As decisões D1–D10 aprovadas em
24/11/2026 estabeleceram normalização compartilhada e disponibilidade por
indicador e competência no Health. A ativação e a validação em leitura
foram concluídas para a conta revisada. O proprietário aprovou o recorte
funcional em 24/11/2026. A primeira renovação assistida confirmou a continuidade
e preservou a ACL do `.env`. O FIN-01 foi encerrado em 24/11/2026. O FIN-02
é a próxima prioridade da estabilização.
[Contrato e ativação](DATA_AND_SOURCE_OF_TRUTH.md#fin-01--normalização-monetária-do-ledger-pierre)
 · [Verificação operacional](CURRENT_STATE.md#2026-11-23--abertura-da-estabilização-funcional)
 · [Registro da SGS 1](EXTERNAL_SERIES_REGISTRY.md#35-bcb_sgs_usd_sell--sgs-1).

### FIN-02 — diagnóstico direcionado

**FIN-02 — TARGETED DIAGNOSIS AUTHORIZED BY OWNER**. Quatro casos dirigidos
e oito regressões passaram em SQLite 3.54.1 descartável com Pierre simulado.
Nos dois endpoints de importação, a classificação econômica, o estado de
governança, o vínculo de investimento, as notas, a data da decisão e a
auditoria permaneceram íntegros em reexecução idêntica e em atualização RAW.
A identidade permaneceu estável. A transação de outra conta permaneceu
inalterada e a identidade sem acesso foi recusada.

A reimportação substituiu edições diretas sintéticas de valor, descrição e
categoria em colunas RAW. O contrato atribui esses campos à fonte. A
categoria exibida e os agrupamentos vêm do RAW e podem mudar sem alterar
a classificação econômica governada. A aplicação montada não oferece
override de categoria, de descrição ou de valor no ledger Pierre. O PATCH
legado referenciado pela tela de Transações não é uma rota montada. O
pipeline não executa classificação automática. O caso histórico exato
permanece indeterminado e os testes não acessaram o banco real.

**Desvio confirmado em metadados de conta.** O pipeline remove campos
omitidos do payload, mas `AccountRepository.upsert` constrói o UPDATE a
partir de todas as colunas de `excluded`. Quando a transação muda e a
conta é sincronizada, a omissão apaga `subtype`, `bank`, `connector`
e `credit_metadata_json`. Se a atualização modificar somente a conta,
o teste de igualdade RAW da transação executa `continue` antes do
upsert e ignora a atualização. O efeito comprovado é de persistência
de metadados. Não foi demonstrada alteração das somas financeiras por
esse desvio. [Contrato de importação](SECURITY_AND_GOVERNANCE.md#shared-import-and-financial-preservation).

### FIN-02 — Recorte A

**FIN-02 — RECORTE A IMPLEMENTED / VALIDATED / ACCEPTED BY OWNER**.
O aceite formal vincula o commit de implementação
`029b5023786be376eef7a4a3cddbf9ffc52180df` e a evidência dos 97 testes direcionados.
O proprietário esclareceu que as edições diretas no banco serviram apenas
para corrigir a conversão monetária, já resolvida pelo FIN-01. A autoridade
do Pierre sobre o RAW permanece vigente e a recuperação dessas edições
diretas fica fora do escopo. Eventuais metadados apagados historicamente
exigem evidência confiável e autorização própria para remediação.

O upsert atualiza os campos fornecidos. Omissões preservam os valores
existentes. Nulos em nome e tipo preservam o fallback revisado, enquanto
nulos em subtipo, banco, conector e metadados de crédito limpam o campo.
Uma estrutura de crédito fornecida segue a serialização existente e
substitui o campo inteiro. Os dois endpoints aplicam as atualizações de
conta independentemente do `SKIP` da transação, dentro da mesma transação
SQLite e após a validação do lote e do escopo certificado. Para linhas da
mesma conta, vale o último valor fornecido de cada campo na ordem do lote.

Os 97 testes direcionados passaram em SQLite 3.54.1 descartável com Pierre
simulado. A seleção cobriu omissão, nulos, substituição de metadados de
crédito, entrada inválida, identidade, titularidade, isolamento, idempotência,
rollback e auditoria. A regressão do FIN-01 verificou PENDING → POSTED, preservação da
decisão econômica e atualização do valor BRL com proveniência mantida.
A ausência de valor alternativo vigente continua bloqueando a normalização.
[Testes de integração](../../tests/unit/test_local_ledger_restore.py).

### FIN-02 — Recorte B — contrato aprovado

**D1–D12 APROVADAS PELO PROPRIETÁRIO — 2026-11-25**.
**FIN-02 — RECORTE B IMPLEMENTED / VALIDATED IN ISOLATED ENVIRONMENT / REAL MIGRATION AND ACTIVATION PENDING**.
Diretriz aprovada pelo proprietário: toda alteração manual autorizada feita pelo
FinAnalytics deve persistir após reinícios, importações, sincronizações e
reprocessamentos suportados. Foram aprovados a persistência na linha governada,
o catálogo Pierre no incremento inicial, a aplicação às competências recalculadas,
a auditoria, a revisão otimista e o reuso da governança na interface. O FIN-02
permanece aberto para migration e homologação reais, sob autorização posterior.

#### Autoridades e estruturas verificadas

- O ledger Pierre usa a chave `(provider, external_id)` e vincula a conta
  pela chave composta. `transactions` separa RAW de governança e o importador
  altera o conjunto permitido de atributos RAW. `description` e `category`
  são os valores da fonte usados no extrato. `original_description` e
  `original_category` são campos adicionais da fonte e também permanecem
  acessíveis. Valores, data, moeda, estado, identidade e normalização em BRL
  seguem exclusivamente a fonte e o FIN-01 conforme o campo.
  [Modelo Pierre](../../backend/domains/pierre/models.py#L25) · [Upsert](../../backend/domains/pierre/repository.py#L161)
  · [FIN-01](DATA_AND_SOURCE_OF_TRUTH.md#fin-01--normalização-monetária-do-ledger-pierre).
- A governança suporta `economic_classification` (`ENTRADA`, `SAIDA`, `IGNORAR`),
  observações em `notes` e uma referência textual de investimento em
  `investment_name`. `IGNORAR` exclui das somas governadas, mantém a transação
  no histórico e permite reclassificação. A classificação tem PATCH e rollback
  próprios e grava eventos append-only com ator, hora e estados anterior e
  posterior. O guard verifica o usuário, a instalação, o banco, a conexão,
  as contas revisadas e a capacidade da operação.
  [Classificação e rollback](../../backend/domains/pierre/governance_router.py#L289)
  · [ADR-031](DECISION_LOG.md#adr-031-certified-personal-local-pierre-ledger-scope)
  · [Contrato de importação e governança](SECURITY_AND_GOVERNANCE.md#shared-import-and-financial-preservation).
- O catálogo Pierre `categories` é persistente e plano. `(provider, name)` é
  a chave estável enquanto o nome existir. `normalized_name` auxilia busca,
  sem unicidade própria. `Transaction.category` é texto da fonte e carece de
  FK de categoria. O catálogo montado é somente leitura, sem hierarquia,
  subcategorias, tipo receita/despesa, criação própria, exclusão ou desativação.
  Colisões de rótulo entre namespaces são possíveis. O catálogo com UUID,
  `slug` único e `parent_id` pertence ao modelo genérico, cuja rota de categorias
  não está montada. A matriz transversal menciona um log de correções e um
  catálogo hierárquico. A inspeção do Pierre montado encontrou o catálogo por
  rótulos e a auditoria de classificação, sem armazenamento de overrides.
  [Catálogo Pierre](../../backend/domains/pierre/models.py#L147)
  · [Leitura](../../backend/domains/pierre/read_router.py#L101)
  · [Modelo genérico](../../backend/infrastructure/persistence/models/category.py#L6)
  · [Matriz transversal](DATA_AND_SOURCE_OF_TRUTH.md#current-source-inventory-verified)
  · [Rotas montadas](../../backend/main.py#L32).

#### Avaliação D1–D12

| Decisão | Compatibilidade existente | Refinamento | Regra aprovada |
|---|---|---|---|
| D1 Autoridade | RAW e governança separados | Definir campos editáveis e origem efetiva | Personalizar só descrição e categoria. Manter notas, classificação, referência de investimento e `IGNORAR` no fluxo vigente |
| D2 Persistência | Governança na linha `transactions` | Campos próprios e revisão persistente | Ampliar a linha existente e resolver no backend |
| D3 Descrição | Há `description` e `original_description` RAW | Definir fallback e validação | `custom_description` vigente → RAW `description`. Expor `original_description` também |
| D4 Categoria | Catálogo de chave composta, agrupamentos por rótulo | Referenciar categoria por chave, preservar identidade analítica por rótulo | Selecionar categoria existente. Fallback em RAW `category` e preservar `original_category` |
| D5 Reimportação | Upsert isola a governança | Blindar novos campos em INSERT e UPDATE | Manter atualização legítima do RAW, inclusive mudando o fallback futuro |
| D6 Reversão | Rollback atual restaura classificação inteira | Remoção autônoma por campo | PATCH parcial. Omissão preserva, `null` remove e inválido rejeita o pedido |
| D7 Auditoria | `governance_audit_log` append-only | Eventos de personalização e filtro de rollback | Auditar somente campos alterados, com escrita atômica e acesso `history` |
| D8 Titularidade | ADR-031 e `governance.write` | Mapear nova operação no guard por nome de rota | Revalidar identidade composta, conta, certificado e capacidade antes da gravação e do commit |
| D9 Consumidores | Agrupamentos e filtros usam a categoria RAW | Resolução única, escopo e política temporal | Usar efetivos na organização do extrato, agrupamentos e séries por categoria em leitura. Preservar RAW nas evidências |
| D10 FIN-01 | Resolução monetária compartilhada | Impedir entrada monetária nos DTOs da edição | Preservar valor, moeda, data, estado, IOF, proveniência, provisoriedade e disponibilidade |
| D11 Concorrência | SQLite serializa escrita. Cenários Salvos usa revisão e HTTP 409 | O bloqueio sozinho não detecta formulário antigo | `expected_revision` obrigatório para personalizações, compare-and-set, conflito 409 e recarga explícita |
| D12 Integração | A classificação governada existe. O PATCH legado não está montado | Separar dois comandos e reutilizar o editor | Retirar a referência legada, usar `/classify` para classificação e um PATCH governado para personalização |

#### Persistência, categorias e atributos efetivos

**Persistência A aprovada.** Usar duas personalizações opcionais na mesma
linha governada de `transactions`, mais `customization_revision` inteiro
inicial `0`. A descrição é texto e a categoria é uma referência composta
nullable a `categories(provider, name)`. Uma migration explícita do schema
Pierre acrescentaria essas colunas, um `CHECK` de nulidade conjunta da chave
de categoria, revisão não negativa, FK composta com alteração/exclusão
restritas enquanto houver referências e índice na chave de categoria
personalizada. As PKs atuais permanecem. Registros existentes começam sem
personalização e sem inferência a partir de edições antigas. Revisar a cadeia
Alembic explicitamente, pois o metadata de autogeração é o `Base` genérico e
o Pierre usa `LegacyBase`. Validar integridade, `foreign_key_check`, schema
legado, rollback transacional e preservação de dados em SQLite descartável.
O retorno operacional prioriza reverter a aplicação com schema aditivo e
preservar as colunas e a auditoria. Um downgrade destrutivo após gravações
depende de plano e autorização próprios. A ativação real e qualquer operação
sobre o banco ou certificado vigentes ficam para autorização específica.
[Modelo legado](../../backend/domains/pierre/models.py#L1) · [Ambiente Alembic](../../backend/database/migrations/env.py#L22).

**Persistência B** seria uma tabela 1:1 com FK para a transação composta e
para a categoria, no mesmo escopo certificado, usando o mesmo log e revisão.
Ela também requer migration, além de joins, inicialização concorrente da
primeira linha e controles contra registros órfãos. É adequada se surgir
necessidade de outro ciclo de vida. **Persistência C** permanece sem base
reutilizável no ledger: os overrides de Smart Context são referenciais e
específicos de cenários. O `extra_json` Pierre pertence ao RAW. O log de
auditoria comprova mudanças e a linha atual serve filtros e agregações sem
replay de eventos. [Smart Context](../../backend/domains/smart_context/composition.py#L94)
· [Allowlist RAW](../../backend/domains/pierre/repository.py#L79).

**Categorias A no incremento inicial**, com escolha de uma entrada do catálogo
Pierre existente pela sua chave exata. O rótulo pode ser exibido no seletor,
com o namespace indicado se houver homônimos. Os agrupamentos analíticos
mantêm a identidade pelo rótulo exato da categoria efetiva, inclusive a
agregação de rótulos iguais de namespaces distintos que o ledger já pratica.
Filtragem de texto pode normalizar somente para busca. O servidor valida a
chave recebida no catálogo do ledger certificado, sem normalizar os dois
componentes de identidade. A opção **B**, categorias próprias em separado,
duplicaria o catálogo usado no extrato. A opção **C**, híbrida, é a evolução
preferida. Ela exige namespace próprio, regras para nomes/colisões,
titularidade, desativação e referências históricas. O inventário atual da
ADR-031 recusa categorias fora dos namespaces Pierre. A criação de categorias
próprias deve ter aprovação específica e jamais usar namespace Pierre como
atalho. [Inventário certificado](../../backend/application/services/local_ledger_scope.py#L138)
· [Identidade analítica por rótulo](DECISION_LOG.md#adr-018-financial-trend-acceptance-boundary-and-stability-readiness).

**Contrato de edição aprovado.** O backend resolve `effective_description` e
`effective_category` pela personalização vigente e o RAW vigente como fallback.
As respostas operacionais expõem os efetivos e a proveniência por campo (`OBSERVED`
da fonte ou `USER_OVERRIDE`), preservando o bloco RAW e a chave de categoria
personalizada no detalhe. Categoria RAW ausente permanece ausente no DTO. Seus
agrupamentos mantêm as regras de ausência vigentes do consumidor. A descrição
usa NFC, trim externo e texto plano de 1 a 200 caracteres, preservando
acentos e caixa. Texto vazio ou caracteres de controle são rejeitados. Categoria
aceita a chave completa existente, ou `null`. Chave parcial, inexistente ou
fora do escopo é recusada sem gravar. Apenas campos explicitamente presentes são
atualizados, com `null` como remoção individual e retorno ao RAW mais recente.
O DTO rejeita chaves desconhecidas, inclusive campos RAW, monetários e de
classificação. A remoção de um campo preserva o outro e toda a governança anterior.

**Concorrência e auditoria.** Revisão da personalização é separada de
`governed_at` e da atualização automática do RAW. Reusar o padrão de revisão
de Cenários Salvos, com escrita por identidade e revisão esperada sob
`BEGIN IMMEDIATE`, revalidação do escopo e atualização da revisão com o evento
no mesmo commit. Revisão antiga retorna 409 sem escrita ou replay automático.
Pedido vazio é inválido. Pedido válido idêntico com revisão atual mantém revisão
e auditoria. A classificação e seu rollback continuam com os campos próprios.
Eventos de personalização registram tipo de mudança/remoção, chave da transação,
campos alterados, valores anteriores e novos, ator autenticado, horário e origem
manual. Usar JSON dos eventos existentes, sem copiar payloads RAW, valores
financeiros ou credenciais. Fornecer esses eventos somente com `history`,
inclusive quando houver histórico embutido no detalhe. O rollback de
classificação precisa aceitar apenas eventos da classificação. A personalização
é revertida por sua remoção individual com revisão. A UI apresenta o tipo de
evento e omite a ação de rollback de classificação nesses eventos.
[Repositório de revisão](../../backend/infrastructure/persistence/repositories/saved_scenario_repository.py#L50)
· [Registro e rollback atuais](../../backend/domains/pierre/repository.py#L329).

#### Projeções, interface e HTTP 404

- **Transações e Governança.** Uma autoridade de leitura no backend entrega
  projeções efetivas para listagem, pesquisa e filtros antes da paginação.
  Hoje a pesquisa filtra a página carregada e a consulta de categoria compara
  o RAW. Nas rotas de lista e resumo, preservar `category` para chamadas antigas
  e adicionar `effective_category` para o agrupamento por rótulo exato. Rejeitar
  uso simultâneo dos dois filtros. A pesquisa `q` usa os efetivos e os demais
  campos já pesquisáveis, com o mesmo predicado nos dois handlers. Totais e
  paginação usam a seleção no backend. O aviso de pendências conserva o
  universo original de conta e período. O detalhe apresenta descrição,
  categoria e proveniência com opção de consultar o RAW.
  [Lista e filtro atuais](../../backend/domains/pierre/repository.py#L261)
  · [Pesquisa atual](../../frontend/src/app/transactions/page.tsx#L337).
- **Dashboard, Categorias e Health.** Listas de transações recentes e
  agrupamentos de despesas usam o efetivo, preservando seleção das
  contribuições e normalização BRL. Séries e anomalias por categoria recebem
  os rótulos efetivos no read model de Health e mantêm os Engines, os cortes
  por mês e os critérios de indisponibilidade. Exemplo: BRL 150,00 sai do grupo
  Outros e aparece em Alimentação, com total de BRL 150,00 no mesmo universo
  de despesas. Indicadores globais, patrimônio, ritmo, mapa de calor e
  classificação econômica conservam suas regras. O catálogo de origem,
  evidências imutáveis e a detecção governada de renda recorrente mantêm
  entradas RAW. Categorias e descrições personalizadas aplicam-se também a
  competências antigas recalculadas em leitura. Snapshots,
  exportações e relatórios já gravados permanecem como emitidos. Relatórios
  operacionais recalculados seguem o read model efetivo quando forem por
  categoria.
  [Dashboard](../../backend/domains/pierre/repository.py#L583)
  · [Health](../../backend/domains/health/repository.py#L52)
  · [Evidência de renda](../../backend/infrastructure/persistence/repositories/recurring_income_evidence.py#L80).
- **Solução para HTTP 404.** O modal e a chamada legados de Transações foram
  removidos. O handler anterior referenciava `PATCH
  /api/v1/transactions/{provider::external_id}/reclassify` com
  `macro_categoria`, `natureza` e `subnatureza`, esperando `status`/`message`.
  O aplicativo monta `GET /api/v1/transactions` em modo certificado e
  `PATCH /api/v1/governance/transactions/{provider}/{external_id}/classify`
  para `economic_classification`, `investment_name`, `notes` e `reason`, com
  resposta `raw`/`governance` e erros do guard. O router genérico não montado
  oferece `/{id}/category` com UUID, caminho e autoridade diferentes.
  Reaproveitar o detalhe/modal governado a partir de Transações e Governança.
  O controle de classificação chama `/classify`. Uma seção de personalização
  usa o novo `PATCH /api/v1/governance/transactions/{provider}/{external_id}/customization`,
  pois classificação é obrigatória em `/classify` e alterá-la ao personalizar
  uma transação `PENDING` poderia incluí-la nos indicadores. O novo PATCH
  retorna detalhe atualizado sem exigir histórico, com a revisão vigente.
  Entradas inválidas retornam 422. Chave de transação inexistente no ledger
  certificado retorna 404. Falha de autorização segue o guard vigente.
  O modal usa o cliente autenticado que distingue HTTP 409, mantém BRL em
  destaque, salva apenas o comando escolhido, oferece remoção independente
  e atualiza detalhe, lista e resumo a partir do backend. No conflito, oferece
  recarregar e revisar os valores antes de novo envio.
  [Handler legado](../../frontend/src/app/transactions/page.tsx#L405)
  · [Modal governado](../../frontend/src/components/governance/TransactionGovernanceModal.tsx#L122)
  · [Cliente HTTP](../../frontend/src/lib/api.ts#L52).

#### Implementação e critérios de aceite

1. Migration `19ae237d6c44` e modelo Pierre versionados, com campos governados
   separados. Compatibilidade e reversão verificadas em schema sintético anterior.
2. Estender repositório e `governance_router.py`, cadastrar a operação no
   guard certificado e fornecer o read model compartilhado. Integrar
   `read_router.py`, os filtros de Governança, `GovernedFinancialQuery` e
   `HealthFinancialQuery` nos pontos de leitura pertinentes.
3. Integrar Transações ao modal governado existente, adaptar consumidores dos
   efetivos, adaptar a exibição dos novos eventos no detalhe e na auditoria e
   substituir o código do PATCH obsoleto. Validar estado carregando, erro,
   sucesso, remoção, conflito, sessão substituída e recarga dos indicadores.
4. Verificar, com fixtures sintéticas, persistência após refresh, nova sessão
   e reinício do backend; reimportações idênticas e com mudança RAW nos dois
   endpoints; reprocessamentos suportados por esses caminhos e atualização
   independente de conta do Recorte A. Testar retorno ao RAW vigente e
   preservação de notas, classificação, vínculo textual e `IGNORAR`, inclusive
   ao remover uma personalização e ao reverter classificação legada.
5. Cobrir autorização negativa para outro proprietário, conta, namespace,
   certificado e capacidade incorretos. Cobrir alteração e remoção em duas
   sessões, revisões obsoletas e importação concorrente, falha de gravação ou
   auditoria, histórico por capacidade e dados inválidos. Verificar que editar
   título ou categoria de uma transação `PENDING` não a classifica.
6. Comparar busca/filtros antes da paginação, totais por categoria em Dashboard,
   Categorias e Health, séries em competência anterior, evidências anteriores
   preservadas e totais financeiros do mesmo universo. Cobrir operação
   internacional `PENDING` → `POSTED`, provisoriedade, valor alternativo
   vigente/ausente, IOF e preservação do FIN-01. Demonstrar que a UI chama a
   rota governada correta e que o caminho legado deixa de ser consumido.

**Backlog futuro — Gerenciamento de categorias próprias do FinAnalytics,
modelo híbrido.** Avaliar criação, renomeação, identidade estável, namespace,
colisões, titularidade, desativação, hierarquias e regras automáticas. Requer
aprovação própria, incluindo adaptação do inventário certificado.

**Evidências isoladas de entrega.** 315 testes backend, incluindo 4 da
migration, com SQLite 3.54.1 e Pierre simulado. A migration preservou os
registros, auditoria, FK existente, CHECK preexistente, índice parcial de
expressão, trigger, view e evidência persistida da fixture. Falha injetada
entre a remoção da tabela anterior e a renomeação da cópia reverteu schema e dados.
Downgrade validado quando ainda sem personalizações. O downgrade recusa
descartar intervenções. O rebuild recusa chaves estrangeiras de entrada
desconhecidas e exige o schema governado anterior. A busca de 100 transações
sintéticas confirmou paginação no backend e uma consulta em lote para nomes
de contas. Os testes cobriram revisão entre sessões, rollback da auditoria,
Recorte A, FIN-01, namespaces homônimos e agrupamentos históricos.
Os dois endpoints Pierre compartilham o replay testado. O rollback de
importações Pierre permanece bloqueado pelo contrato vigente. Reconstrução
destrutiva externa do ledger fica fora da garantia de persistência.

Frontend: 621 testes, TypeScript, ESLint direcionado sem erros e build Webpack.
Permanecem avisos preexistentes de lint, depreciações backend e tamanho
inicial de gráfico no build. Playwright em 1440 × 960 (escuro) e 390 × 844
(claro), com backend local isolado e upstream simulado, confirmou atualização,
nova sessão, conflito 409, preservação do rascunho, reimportação, remoção
individual, agrupamentos por categoria efetiva e classificação sem HTTP 404.
O backend reiniciado recuperou a mesma revisão e os valores preservados da
base descartável. [Migration](../../backend/database/migrations/versions/19ae237d6c44_add_pierre_transaction_customization.py)
· [Testes da migration](../../tests/unit/test_fin02_customization_migration.py)
· [Regressão integrada](../../tests/unit/test_local_ledger_restore.py).

**Ativação real pendente.** Antes de autorizar a execução, verificar a revisão
e o schema efetivos em leitura, interromper escritores, obter backup SQLite
consistente com teste de restauração isolado e ensaiar a migration sobre a
cópia protegida. Em janela aprovada, aplicar `19ae237d6c44`, verificar
`integrity_check`, `foreign_key_check`, identidades, contagens e auditorias,
reiniciar com o novo código e homologar o fluxo governado. O launcher
operacional inicia o backend sem reload automático. Para reversão, priorizar
o binário anterior com o schema aditivo preservado. Restaurar backup somente
com autorização e análise das gravações posteriores. Nenhuma operação no
banco real integra esta entrega.

#### Preflight da ativação real — 2026-11-25

O proprietário autorizou a aplicação real exclusiva da revisão `19ae237d6c44`,
condicionada ao preflight, backup consistente, restauração e ensaio aprovados.
Em leitura no banco configurado, o SQLite 3.54.1 retornou `integrity_check=ok`
e zero violações em `foreign_key_check`. O banco estava em modo WAL com WAL e
SHM presentes. A tabela `transactions` tem os campos governados anteriores,
PK composta, FK composta para `accounts`, dois índices de governança e o
índice da PK. A inspeção encontrou zero FKs de entrada, triggers ou views
relacionados. `categories` tem PK composta e a tabela de auditoria está presente.

**Bloqueio de revisão.** O banco real está em `2d6b4f8a9c1e`. O pai direto de
`19ae237d6c44` é `6fd2e1b4a9c7`. A partir da revisão instalada, o Alembic
executaria as três revisões intermediárias abaixo antes do alvo autorizado.

1. `4f9c2d7e1a6b` — armazenamento de contexto externo.
2. `b7e2d1a4c9f3` — revisão condicional da FK de `position_snapshots`.
3. `6fd2e1b4a9c7` — persistência de Cenários Salvos do Planning.

A ativação parou no preflight. Banco, serviços, configuração, certificado e
gates foram preservados. Naquela execução, backup, ensaio e aplicação real
ficaram pendentes. O proprietário autorizou posteriormente apenas o ensaio
da cadeia em cópia privada. O primeiro salvamento real e o aceite seguem
reservados ao proprietário.

#### Ensaio integrado do schema — 2026-11-25

**Estado ao fim do ensaio — SEQUENCE VALIDATED / REAL MIGRATION AUTHORIZATION PENDING.**
O backup online do SQLite 3.54.1 foi obtido com origem `mode=ro`,
`query_only=ON` e snapshot de leitura em WAL às 20h09min37s (America/Bahia).
Backup, cópia migrada e cópias auxiliares ficaram fora do repositório, em
diretório local com acesso restrito. O SHA-256 binário do backup permaneceu
intacto. A restauração anterior ao ensaio e uma segunda restauração após as
quatro etapas coincidiram com o conteúdo e o schema do backup.

O grafo Alembic confirmou caminho linear desde `2d6b4f8a9c1e`, com head único
`19ae237d6c44` e sem dependências adicionais. Cada etapa executou um upgrade
para o alvo explícito sobre a cópia, em processo separado com destino
verificado, configuração isolada e rede bloqueada.

| Revisão | Efeito constatado | Duração | Verificação |
|---|---|---:|---|
| `4f9c2d7e1a6b` | Criou duas tabelas vazias de Contexto Externo, três índices, duas FKs `RESTRICT` e dois gatilhos append-only. | 0,369 s | `ok`, zero violações de FK, conteúdo anterior igual |
| `b7e2d1a4c9f3` | Avançou a revisão sem DDL. `position_snapshots` já tinha apenas a FK `asset_id → assets.id`, com `NO ACTION` em atualização e exclusão. `account_id` segue vínculo lógico. | 0,298 s | `ok`, zero violações de FK, posições e vínculos iguais |
| `6fd2e1b4a9c7` | Criou duas tabelas vazias de Cenários Salvos e recibos, com índices por proprietário/ordenação e vencimento, FK de proprietário e restrições de revisão e validade. | 0,280 s | `ok`, zero violações de FK, nenhum cenário ou recibo inicial |
| `19ae237d6c44` | Reconstruiu `transactions` com quatro colunas adicionais, FK composta de categoria, dois `CHECK`s e um índice adicional. Os índices de governança foram recriados. | 0,286 s | `ok`, zero violações de FK, personalizações ausentes e revisão inicial `0` em todos os registros |

O hash lógico de todas as colunas preexistentes e das identidades
correspondeu ao baseline nas 18 tabelas de origem, incluindo ledger RAW e
governado, valores e metadados do FIN-01, auditoria, ativos, posições,
snapshots, metas e usuários. A comparação usa tipos SQLite, `NULL`, valores
`REAL` em representação hexadecimal exata e ordenação determinística dos
hashes por linha. A conferência final encontrou 22 tabelas de aplicação.
Sondas sintéticas em segunda cópia verificaram os gatilhos append-only,
restrições de titularidade e revisão de Cenários Salvos e a FK composta,
nulos em par e revisão do FIN-02. As sondas foram revertidas.

O backend atual e o anterior ao Recorte B (`c6ed526`) carregaram o app e
os leitores de ledger, governança e posições em modo somente leitura. Na
versão atual, passaram também as consultas direcionadas de Contexto Externo,
Planning, Health e atributos efetivos. As entradas de inventário e os
usuários usados no vínculo certificado permaneceram iguais. A vigência e o
reconhecimento efetivo do certificado real continuam para a ativação, com
o arquivo real e sua identidade física preservados. Nenhum serviço externo,
importação ou rotina operacional foi acionado. A releitura final do banco
real confirmou `2d6b4f8a9c1e`, integridade, schema e hashes lógicos iguais
ao snapshot do backup.

O Alembic deste ambiente assume DDL não transacional. Em uma falha futura,
revisões anteriores podem já estar confirmadas. A etapa condicional de
posições bloqueia downgrade, e downgrades de Contexto Externo e Planning
podem apagar os dados que vierem a ser gravados nessas tabelas. Para a
aplicação real autorizada, suspender escritores, obter um backup novo com
restauração verificada e repetir os controles após cada alvo explícito.
Antes de novas gravações, a recuperação de referência é restaurar o backup
validado. Com gravações posteriores, preservar o estado atual e avaliar
reconciliação antes de qualquer restauração. Nenhum downgrade foi executado.

[Contexto Externo](EXTERNAL_CONTEXT_CONTRACT.md)
· [Correção da FK de posições](POSITION_SNAPSHOT_FK_REMEDIATION.md)
· [Cenários Salvos V1](PLANNING_SAVED_SCENARIOS_V1_PROPOSAL.md).

#### Ativação real do Recorte B — 2026-11-25

**FIN-02 — RECORTE B IMPLEMENTED / VALIDATED / REAL MIGRATION COMPLETED / ACTIVATED / OWNER ACCEPTANCE PENDING**.
O proprietário autorizou a cadeia completa ensaiada. O preflight confirmou
SQLite 3.54.1, schema e arquivos das migrations equivalentes aos do ensaio,
WAL ativo e ausência de serviços ou tarefas do FinAnalytics em execução.
O acesso exclusivo ao SQLite foi confirmado com uma segunda conexão bloqueada.
O backup novo de `2d6b4f8a9c1e` foi criado pela API do SQLite às 20h24min58s
(America/Bahia), em diretório privado fora do repositório. Seu SHA-256 permaneceu
idêntico e a restauração em cópia separada reproduziu revisão, schema e dados.

- `4f9c2d7e1a6b` (0,809 s) criou duas tabelas vazias de Contexto Externo,
  índices e gatilhos append-only.
- `b7e2d1a4c9f3` (0,060 s) avançou a revisão sem DDL. A FK de
  `position_snapshots` aponta para `assets.id` e `account_id` segue vínculo lógico.
- `6fd2e1b4a9c7` (0,222 s) criou duas tabelas vazias de Cenários Salvos e recibos.
- `19ae237d6c44` (1,159 s) reconstruiu `transactions`, preservou os índices e
  acrescentou quatro colunas, a FK composta de categoria, checks e índice.
  Todas as personalizações iniciaram ausentes e a revisão em `0`.

Após cada etapa e na releitura após a inicialização, a integridade SQLite foi
`ok` e o número de violações referenciais foi zero. Os hashes lógicos tipados
de todas as colunas e identidades das 18 tabelas de origem coincidiram com o
baseline. As quatro tabelas novas iniciaram vazias. Foram preservados o
ledger, valores e moedas, metadados RAW, governança, auditorias, posições,
snapshots, dados de Planning e entradas do inventário certificado.

Backend e frontend foram iniciados com o launcher local e responderam em
loopback. A rota governada de personalização consta no OpenAPI e a rota legada
`/reclassify` está ausente. O guard real confirmou as capacidades `read`,
`import`, `governance.write` e `history` do certificado vigente. A homologação
em leitura passou para Transações, Governança, catálogo, auditoria, Dashboard,
Categorias, Health e Cenários Salvos. Nos recortes equivalentes, os totais
dos consumidores coincidiram. O FIN-01 preservou a moeda original, o valor
normalizado, sua proveniência, a provisoriedade da operação pendente e o IOF
separado. A interface mostrou a tela de login. Os módulos autenticados ficaram
sem inspeção visual devido à indisponibilidade de sessão acessível. O log do
frontend registrou HTTP 404 para o recurso local da fonte Inter usada na
inicialização sem rede. A tela de login respondeu normalmente.

O backup validado continua disponível para recuperação antes de novas
gravações legítimas. Se já houver gravações posteriores, preservar o estado
atual e avaliar reconciliação antes de restaurar. Os gates foram preservados.
O primeiro salvamento real e o aceite ficam a cargo do proprietário.

#### Correção do HTTP 500 — 2026-11-25

O primeiro teste do proprietário retornou HTTP 500 porque o CHECK legado de
`governance_audit_log.action` não admitia `UPDATE_CUSTOMIZATION`. A
fixture anterior criava a tabela pelo ORM sem esse CHECK. A leitura da
transação mostrou revisão `0`, personalizações ausentes e somente a
classificação prévia. A correção autorizada em `a8c42e0f135d` admite o novo
evento e preserva o CHECK, os três valores anteriores, a tabela de
auditoria, seus índices e a sequência de IDs.

Com as escritas suspensas, o backup privado criado às 22h24min50s
(America/Bahia) foi restaurado e a revisão foi ensaiada nessa cópia. O
upgrade real partiu de `19ae237d6c44` e aplicou somente `a8c42e0f135d`.
Após o upgrade e a inicialização, `integrity_check` retornou `ok` e
`foreign_key_check` retornou zero violações. Os hashes lógicos das 22
tabelas e os 1.617 eventos de auditoria permaneceram iguais. O guard
reconheceu o certificado vigente com suas quatro capacidades. O backup
pode ser usado para recuperação antes de novas gravações legítimas.

Passaram 26 testes backend direcionados em SQLite 3.54.1, três testes
frontend, TypeScript, build Webpack e ESLint sem erros. O Playwright usou o
schema legado com as revisões do Pierre e a autenticação e o guard reais
com certificado sintético. Confirmou PATCH pelo navegador, categoria da
fonte, valor provisório, classificação, evento registrado, revisão,
recarga e reimportação simulada. A regressão HTTP confirmou rollback quando
o insert de auditoria é rejeitado. Foram verificadas as duas telas e quatro
combinações de viewport e tema. O modal passou a usar os tokens e botões
existentes, com feedback em português e salvamentos independentes.

O ambiente local foi atualizado. A validação de escrita em navegador pela
equipe foi feita em isolamento. Na homologação real, o proprietário confirmou
“Funcionou, aprovado”. **FIN-02 — CLOSED / ACCEPTED BY OWNER** no baseline
`f998f4451985871da5592d7f65aa610c3ece4c91`, schema `a8c42e0f135d`.

#### Bloco 2 — Núcleo patrimonial

- **FIN-08.** A consulta de Governança retorna todas as observações. No
  banco real havia 493 registros MyProfit em 17 datas, 30 ativos em um
  escopo e 30 posições na data mais recente. O JOIN com ativos preservou
  as 493 linhas, sem colisão da chave `(account_id, asset_id, reference_date)`.
  A alocação lê a última data. Seus fallbacks de cotação e custo ficam fora
  da composição patrimonial. A tabela agora distingue origem, escopo e
  data, filtra por referência e pagina com desempate determinístico. A
  apresentação preserva quantidades fracionárias e distingue zero de ausência.
- **FIN-06.** As 17 importações bem-sucedidas de Ativos mantinham staging e
  data de referência confirmada. Todos os registros de posição tinham run
  associado. A referência de posição é escolhida na confirmação. As
  competências da Evolução vêm do arquivo. O detalhe agora distingue essas
  referências do horário de início da importação e mostra os contadores
  persistidos da confirmação de Ativos. Os arquivos de Ativos
  fornecem posições observadas com a cobertura do arquivo. O staging e os
  logs ajudam a verificar a importação, mas o UPSERT não guarda versões
  históricas completas. A ausência de linha não estabelece saldo zero.
- **FIN-04.** A carteira contém 51 competências MyProfit, de `2022-09`
  a `2026-11`, sem lacuna interna no escopo observado. As quantidades de
  posições abrangem quatro competências entre `2026-08` e `2026-11`. Só
  34 de 493 registros têm valoração explícita na posição, dois na última
  data. A série de carteira informa competência, preserva lacunas e
  separa compras, vendas e rentabilidade da fonte. Uma consulta sem
  escopo explícito com múltiplas carteiras retorna conflito. Os snapshots
  mensais são observações de carteira, com revisões por UPSERT, sem
  reconstrução retroativa de estados com posições ou câmbio atuais.
- **FIN-03.** A API do Dashboard usava o mesmo saldo do mês como
  `saldo_liquido` e `patrimonio`. A primeira métrica continua como fluxo
  e aparece como “Resultado do Período”. O patrimônio consolidado passou
  a indisponível. As contas Pierre identificam cinco contas bancárias e
  uma conta de crédito, sem coluna de saldo observado e sem série de
  saldos ou passivos conciliados. O ledger tem cobertura de fluxo para 19
  competências. O crédito possui metadados de limites, datas, mínimo e
  moeda estrangeira, insuficientes como inventário de obrigações. A carteira
  MyProfit é um agregado próprio, com a semântica
  da ADR-023. A base local de observações externas estava vazia. Uma
  composição total exige aprovar cobertura, fonte de saldos e obrigações,
  identidade entre conta e custódia e política de referência e moeda.

Os quatro recortes mantêm as autoridades financeiras existentes. Nenhuma
posição ou snapshot real foi alterado. Uma futura reconstrução deve começar
pelos meses e escopos com evidência completa de quantidades, valores, câmbio
quando aplicável e obrigações, com política explícita de reconciliação.
Passaram 45 testes backend e oito frontend, TypeScript e build. O
Playwright autenticado em ambiente descartável com schema patrimonial
produzido pelas migrations verificou Dashboard, Posições, detalhe de
Importações e carteira em desktop e mobile.
Após o reinício local, as rotas responderam e os handlers passaram em
somente leitura. O certificado vigente foi reconhecido e o schema
`a8c42e0f135d` e os hashes lógicos do banco coincidiram com a referência
anterior à ativação.
[Autoridades dos dados](DATA_AND_SOURCE_OF_TRUTH.md)
· [Auditoria da carteira](PORTFOLIO_INTELLIGENCE_CONTRACT_AUDIT.md).

## Conclusão patrimonial e estabilidade do frontend — 2026-11-26

- **FIN-06 e FIN-08 — CLOSED / ACCEPTED BY OWNER.** Aceite de 26/11/2026 no
  baseline `1a5515dfa4089c7153809eeeb9280c6cc7645967`. Permanecem os limites
  de observação, replay e identidade registrados no núcleo patrimonial.
  FIN-01 e FIN-02 continuam encerrados e aceitos.
- **FIN-03 e FIN-04.** D1–D12 aprovadas. `/api/v1/dashboard/wealth` reusa
  a admissão MyProfit da ADR-023 com leitura certificada, preserva a
  competência observada, publica a carteira em BRL com cobertura parcial
  e mantém o resultado do período independente. Disponibilidades,
  obrigações, patrimônio bruto e líquido dependem de reconciliação e
  evidência suficiente. O banco tinha 51 competências de `2022-09` a
  `2026-11` no escopo observado, todas com valor, compras, vendas, proventos
  e rentabilidade mensal e acumulada. Janelas 3M, 6M, 1A, 2A e Tudo mantêm
  lacunas explícitas. Nenhum snapshot foi reescrito.
- **FIN-09, FIN-11 e FIN-12.** A leitura de metas preserva cancelamento sem
  mascarar erros reais. A página Contas usa `(provider, external_id)` e
  indica ausência de saldo conciliado. Os gráficos aguardam a medição de
  um contêiner visível e positivo, reagem a redimensionamento e dispensam
  a supressão de avisos do console. O detalhe de importação recebeu ajustes
  de superfície e quebra de linha compatíveis com o escopo aceito.

Validação de 26/11/2026: 62 testes backend em SQLite 3.54.1 e 54 frontend,
TypeScript e build Webpack aprovados. O ESLint direcionado manteve os mesmos
10 erros e cinco avisos do baseline. Playwright com backend isolado validou
Dashboard, carteira, Contas, detalhe de importação, Health e Planning em
desktop e mobile, incluindo redimensionamento e cancelamento da leitura de
metas. Nos recortes validados, o console ficou sem os avisos de dimensão,
chave e abortamento investigados. Permaneceram o 404 da fonte no build
offline de teste e o 503 esperado do Lab com o gate fechado.

Backend e frontend locais foram reiniciados. O esquema `a8c42e0f135d`,
a integridade, as FKs e os hashes lógicos coincidiram com o baseline.
O certificado vigente foi reconhecido nos leitores locais. A inspeção visual
foi realizada com dados sintéticos.

## Mercado, integrações e disponibilidade — 2026-11-26

**Aceites.** FIN-01, FIN-02, FIN-06, FIN-08, FIN-09, FIN-11 e FIN-12 estão
`CLOSED / ACCEPTED BY OWNER`. O proprietário aceitou os recortes de
carteira observada de FIN-03 e FIN-04 no baseline
`cf607a33c231e689950fdb1c0c52225482689357`. A consolidação segue pendente.

- **FIN-05.** O carregamento de alocação e detalhe aguardava chamadas
  síncronas individuais. Agora o primeiro carregamento usa observações locais,
  com consulta externa sob ação explícita. O cache existente agrupa chamadas
  idênticas em curso, limita concorrência e retorna em até cinco segundos de
  espera por mercado. O câmbio fixo e o uso de câmbio atual em histórico
  foram substituídos pela observação Yahoo da mesma data, com indisponibilidade
  explícita se faltar evidência. Custo de aquisição usado em pesos legados
  permanece identificado separadamente da valoração da posição.
- **FIN-07.** `GET /api/v1/pierre/installments` permanece 403 após a
  certificação por ser um resumo global sem prova de escopo, conforme ADR-031.
  A tela distingue o bloqueio intencional, a recusa de autorização, a falha
  de consulta e o vazio confirmado. Nenhum dado foi reconstruído.
- **FIN-10.** `GET /api/v1/planning/ai-lab/status` consulta apenas os gates
  autenticados e sem cache. O frontend informa bloqueio e evita chamadas
  a operações fechadas. Falhas de status e falhas operacionais permanecem
  distinguíveis. Autorizações e gates de IA permanecem intactos.

No ensaio com 60 ms por chamada simulada, oito cotações frias levaram
486 ms antes e 123 ms depois, com oito chamadas distintas. Quatro consultas
concorrentes à mesma chave passaram de quatro chamadas para uma. O cache
quente não gerou chamadas adicionais. Nenhum fornecedor foi consultado.
Passaram 38 testes backend direcionados, 114 frontend, TypeScript, ESLint
nos arquivos afetados e build Webpack. Playwright desktop e mobile verificou
consulta sob demanda, falha simulada de mercado, 403 preservado e apenas uma
consulta de status com ambos os gates de Lab fechados.
A suíte do Lab habilitado reproduziu as mesmas 11 falhas no baseline e
na revisão atual deste ambiente. O teste de cancelamento dessa suíte ficou
pendente nos dois, aguardando a descoberta do provedor sintético. A
validação entregue abrange a consulta dos gates e o Lab desativado.

O reinício local publicou as rotas atualizadas, reconheceu o certificado,
preservou o schema `a8c42e0f135d` e manteve os hashes lógicos do banco.
FIN-05, FIN-07 e FIN-10 aguardam aceite do proprietário.

**FIN-03 e FIN-04.** O contrato legado Pierre prevê um campo de saldo no
DTO de contas, porém o fluxo certificado e a tabela real não persistem saldo
bancário conciliado ou sua competência. `official_bill_amount` é o total
nominal da fatura e se repete entre transações. A amostra local encontrou
409 linhas ligadas a 18 faturas, com uma divergência de total no mesmo grupo.
Faltam saldo em aberto, quitação verificável por data e moeda própria da
fatura. Os snapshots MyProfit preservam a carteira mensal e as posições no
escopo importado. Falta mapeamento certificado entre custódias e contas
Pierre. O flag `is_manual` de posição e o contexto declarado do Perfil
têm autoridades próprias e não oferecem observações de saldo.

**Próxima decisão patrimonial.** Aprovar um registro mínimo de observações
manuais para disponibilidades e obrigações em aberto. Usar identidade do
titular e da conta ou obrigação, data-base, valor exato e moeda, proveniência
manual, evidência opcional privada e correção auditável por revisão.
Reaproveitar a autorização e o padrão de auditoria existentes. Exigir
conciliação explícita com as custódias MyProfit e cobertura reconhecida
por competência antes de consolidar em BRL. Uma observação sem cobertura,
moeda ou reconciliação suficiente continua separada. A implementação e
qualquer migration dessa frente têm autorização própria pendente.

## Registro Patrimonial Governado — 2026-11-26

**Aceites.** FIN-01, FIN-02, FIN-06, FIN-07, FIN-08, FIN-09, FIN-10,
FIN-11 e FIN-12 estão `CLOSED / ACCEPTED BY OWNER`. FIN-05 recebeu aceite
técnico. Para FIN-03/04, o proprietário preservou D1–D12 e aprovou D13–D24.

**Entrega.** A Posição Patrimonial em Inteligência Patrimonial cadastra
contas, ativos e obrigações, vincula contas certificadas e guarda observações
por data e revisão. A migration aditiva `73c9a2f1e6b4` cria três tabelas
com FKs e seis proteções append-only. O Dashboard e o histórico consomem
a mesma composição do backend. A série MyProfit de 51 competências
permanece preservada. A composição exige data efetiva confirmada, cobertura
explícita e reconciliação. A política temporal, a precisão e a autoridade
de moeda estão em [Fontes e autoridades](DATA_AND_SOURCE_OF_TRUTH.md#fin-03-e-fin-04--carteira-observada-e-consolidação-patrimonial).

**Ensaio.** SQLite 3.54.1 aplicou a revisão em cópia privada consistente
da origem `a8c42e0f135d`. As três tabelas nasceram vazias, com
`integrity_check` aprovado e zero violações de FK. A reversão vazia
reproduziu os hashes das 23 tabelas preexistentes. A criação de uma base
desde as raízes históricas ainda encontra a colisão preexistente em
`categories`. O caminho testado para o banco instalado parte da revisão
operacional, sem reaplicar as raízes.

**FIN-05.** ITUB4 e SPY foram consultados pelo adapter em ambiente isolado.
Duas leituras concorrentes geraram uma chamada por ativo em 1.345,6 ms.
O cache negativo respondeu em 0,3 ms sem repetir a chamada. O Yahoo
respondeu HTTP 429 na verificação pública do gráfico. Nenhum preço, data
ou câmbio reais foram confirmados. O teste de timeout continua simulado.

**Pendências técnicas.** Dividend Yield usa o indicador da fonte quando
disponível. Yield on Cost exige proventos observados e custo válido. As
métricas de performance sem série ou cálculo de suporte foram retiradas
do zero padrão. A navegação quebra linhas em tela estreita e reserva
espaço próprio para tema e perfil. A limpeza de tipos e código sem uso
reduziu o ESLint em `src` de 15 erros e 16 avisos a zero erros e quatro
avisos. Permanecem três avisos de dependências de efeitos na Governança
e um no stub de Transações. O Lab habilitado permanece fora do escopo de
ativação com as 11 falhas e o teste pendente já registrados.

**Validação isolada.** 39 testes backend, incluindo FIN-01 e FIN-02,
43 frontend, TypeScript e build Webpack. Playwright autenticado com
dados sintéticos verificou cadastro, revisão, quitação explícita,
persistência após recarga e nova sessão, composição no Dashboard e
histórico, navegação desktop e mobile e os temas claro e escuro.

**Disponibilização anterior à migration.** As rotas compatíveis subiram com o schema
`a8c42e0f135d`. As verificações em leitura reconheceram o certificado e
compararam os hashes lógicos antes e depois da inicialização.

## Ativação real do Registro Patrimonial — 2026-11-26

O proprietário autorizou a revisão única `73c9a2f1e6b4`. Com os serviços de
escrita suspensos, a API de backup do SQLite 3.54.1 capturou o banco com WAL em
arquivo privado. A restauração reproduziu a estrutura e os hashes lógicos da
origem. O ensaio atualizado aplicou a revisão na cópia restaurada e confirmou
integridade, zero violações de FK e três tabelas vazias com seis gatilhos
append-only. O backup original permaneceu preservado com SHA-256 registrado.

A revisão foi aplicada no banco real às 13h04, horário da Bahia. Os hashes
lógicos das 22 tabelas preexistentes de conteúdo, os índices, as constraints,
as FKs e o inventário certificado foram preservados. A tabela de controle
Alembic passou de `a8c42e0f135d` a `73c9a2f1e6b4`. A integridade retornou
`ok`, sem violações de FK. As três tabelas novas iniciaram vazias.
A recuperação por backup continua condicionada à ausência de gravações
legítimas posteriores. Downgrade com registros no diário é recusado.

Backend e frontend foram reiniciados. As rotas protegidas recusaram acesso
anônimo. Os handlers executados em leitura no banco real reconheceram o
certificado e suas quatro capacidades vigentes. Confirmaram o registro ativo,
seis contas certificadas elegíveis, o diário vazio, 51 competências MyProfit
e o Dashboard exibindo a carteira observada com cobertura parcial, separado
do resultado mensal. O navegador disponível apresentou a tela de login.
A gravação foi verificada somente em isolamento com o schema oficial.
Cinco testes direcionados passaram, incluindo migração, Registro Patrimonial
e regressão conjunta de FIN-01 e FIN-02. A primeira gravação real e o aceite
funcional estão reservados ao proprietário.

FIN-05 mantém o aceite técnico. A indisponibilidade, o cache e a deduplicação
foram verificados anteriormente. O HTTP 429 deixou pendente a evidência de
preços reais. Nenhuma nova tentativa externa foi executada.
Quatro avisos de ESLint, falhas preexistentes e o teste de cancelamento do
Lab habilitado e ajustes de UX seguem na fila técnica, com os gates vigentes.

## Câmbio patrimonial e revisão técnica — 2026-11-26

D25–D36 aprovadas e implementadas. O Read Model resolve SGS 1 por data-base
e corte de conhecimento para ativos e passivos em USD. A data anterior
exige cobertura comprovada e defasagem de até quatro dias corridos. A
confirmação de cobertura guarda a taxa e a versão utilizadas. Revisões de
câmbio aparecem nas consultas recalculadas e exigem nova confirmação para
recompor os totais. As confirmações anteriores permanecem imutáveis.
[Regra e proveniência](DATA_AND_SOURCE_OF_TRUTH.md#câmbio-histórico-patrimonial--d25d36-aprovadas-em-26112026).

O BCB respondeu nos intervalos públicos 08–15/02/2024 e 13–19/11/2024.
O segundo persistiu quatro observações no diário R3 e um recibo em SQLite
descartável. A repetição foi atendida pelo recibo, sem outra chamada.
USD 100,00 equivaleram a BRL 578,85 em 14/11 pela taxa de 5,7885. A mesma
taxa foi elegível no feriado de 15/11 e no fim de semana de 16–17/11. Casos
sintéticos verificaram o limite de quatro dias, ausência, falha de aquisição,
taxa futura excluída, revisão da fonte e arredondamento exato.

A migration `8f6fa1b2c49e` preserva o diário de taxas R3. Acrescenta
recibos append-only para provar intervalos consultados e evidência cambial
nas novas confirmações. Upgrade, reversão vazia e recusa de downgrade com
evidência passaram em SQLite 3.54.1 descartável. A migração real aguarda
autorização, backup consistente e ensaio sobre restauração atualizada.
Após ativação, a aquisição será interna e por intervalo explícito.

O reteste FIN-05 recebeu HTTP 429 e reutilizou o cache de indisponibilidade.
A tentativa revelou duplicação do sufixo `.SA` para um ticker já qualificado,
corrigida com regressão. O aceite técnico foi preservado. A obtenção de
preços reais permanece sem confirmação.

O ESLint em `src` encerrou com zero erros e zero avisos. As 11 falhas
do Lab foram reproduzidas com o runtime sem o SDK declarado. O SDK fixado
2.34.0 foi recuperado do cache para o processo isolado e a bateria passou
com zero tentativas de rede inesperadas. O teste backend de cancelamento
agora tem espera limitada. No frontend, interromper a espera mantém o
uso único e descarta uma resposta tardia. Os gates reais estão fechados.

Passaram 318 testes direcionados no backend e 40 no frontend.
TypeScript e build Webpack passaram. Playwright com backend de teste
verificou patrimônio BRL/USD, proveniência, histórico e cobertura parcial
em desktop e mobile. As correções compatíveis subiram no schema
`73c9a2f1e6b4`. O certificado e os hashes das 25 tabelas foram conferidos
em leitura antes e depois. As 51 competências MyProfit foram preservadas.
A aquisição BCB ocorreu em isolamento. O banco real manteve vazios o
diário externo e o estado de sincronização.

## Ativação cambial real e encerramento do FIN-05 — 2026-11-26

Com a autorização do proprietário e as escritas suspensas, foi criado um
backup privado pela API SQLite 3.54.1 a partir do banco em WAL. A restauração
comprovou equivalência lógica e estrutural. O ensaio sobre a cópia restaurada
confirmou a coluna de evidência e a tabela de recibos com proteções append-only.
A única revisão aplicada ao banco real foi `8f6fa1b2c49e`, sobre
`73c9a2f1e6b4`, às 19h52 de 26/11 (America/Bahia). O `integrity_check`
retornou `ok` e o `foreign_key_check` retornou zero violações. Os hashes
lógicos das 25 tabelas preexistentes coincidiram após a migration. O backup
foi preservado para recuperação condicionada à ausência de gravações legítimas
posteriores. SHA-256 `66f5651d2f992879bc97cb22ce5debf62ac4e6480c2ca59bf37c36f9b98be09a`.

Como não havia observações vigentes em USD, uma única consulta pública à
SGS 1 cobriu 14–17/11/2024. Ela persistiu uma versão da taxa, um estado de
sincronização e um recibo de aquisição. A repetição reutilizou o recibo
sem nova chamada. Em leitura com valor sintético, USD 100,00 equivaleram
a BRL 578,85 pela taxa de venda 5,7885, versão 1 de 14/11, válida no dia
e como observação anterior no feriado e no fim de semana cobertos.
18/11 ficou indisponível por falta de cobertura. Os dados financeiros
privados permaneceram idênticos após a aquisição e a reinicialização.

Backend e frontend locais responderam após a reinicialização. Os handlers
em leitura reconheceram o certificado e suas capacidades e confirmaram as
51 competências MyProfit, os fluxos mensais separados, a cobertura parcial
e a indisponibilidade do patrimônio líquido. Cinco testes direcionados
passaram em isolamento, incluindo consolidação, migração, cache e regressões
FIN-01 e FIN-02. O navegador apresentou o login; a homologação visual
autenticada e o primeiro salvamento ficam com o proprietário. Os gates
operacionais permaneceram preservados.

**FIN-05 — CLOSED / ACCEPTED BY OWNER WITH EXTERNAL PROVIDER LIMITATION.**
As tentativas anteriores retornaram HTTP 429 do Yahoo. Cache, deduplicação,
timeout, indisponibilidade e normalização de símbolos foram validados. A
obtenção de preços reais segue sem comprovação. A entrega manteve o
yfinance e encerrou o item sem novo reteste. Fica no backlog avaliar fontes
alternativas e validar cotações públicas quando houver disponibilidade.

## Gestão do ciclo de vida dos certificados locais

Melhoria operacional futura adiada. O escopo proposto abrange exibição da
validade e do tempo restante, avisos em sete dias e 24 horas, assistente de
renovação, reaproveitamento governado de evidências e histórico de emissões
e renovações. Avaliar a separação entre evidência financeira e autorização
operacional e mecanismos seguros de automação. O operador local continua
acompanhando os vencimentos conforme a ADR-031.

## Seletor global de moeda de apresentação

Feature futura solicitada pelo proprietário em 24/11/2026. BRL é o padrão
e a alternância BRL/USD deve seguir o padrão visual do seletor de tema.
O modo de apresentação usa cotação atual disponível com fonte, data-base
e indicação de validade. Preserva os valores originais, os dados
persistidos e os resultados certificados. Essa visualização fica separada
da normalização histórica em BRL usada para contabilização. A solução de
taxa e o escopo visual dependem de aprovação futura.

## Inventário futuro de UX

Iniciar por **Controle Financeiro** e avançar pelos demais módulos. Para cada
módulo, documentar página, rota, menu, submenu, ícones, ações, botões, entradas,
filtros, tabelas e colunas, cards, indicadores, gráficos e modais. Mapear
mensagens, carregamento, vazio, erros, permissões, APIs e fontes de verdade.
Comparar comportamentos observados e contratados, fluxos entre telas,
responsividade e acessibilidade. Registrar problemas, propostas, prioridades e
evidências de validação. A revisão e o redesenho ficam para uma etapa futura.

Observações não bloqueantes do aceite de **Comparar → FIRE** em 20/11/2026,
para avaliar quando houver autorização para o inventário:

- **UX-1 — Navegação superior mobile.** Opções da navegação horizontal ficam
  parcialmente ocultas em telas pequenas, também observado no aceite de
  **Goal → FIRE — Alternativa A** em 23/11/2026, a 390 × 844. Avaliar o
  comportamento responsivo da navegação global.
- Oportunidade de compactar a apresentação das premissas transferidas.
- Esclarecer o significado do selo **Em construção** nos resultados FIRE.

Observações não bloqueantes do aceite de **Cenários Salvos V1** em 21/11/2026,
para a futura estabilização:

- Apresentar o instante declarado em formato legível no lugar do ISO 8601
  exibido ao usuário.
- Ajustar a mensagem “Informe as premissas para visualizar a trajetória”
  quando a retomada já tiver preenchido o formulário.

Observações não bloqueantes do aceite de **Goal → FIRE — Alternativa A**
em 23/11/2026, além de UX-1, para futura estabilização:

- **UX-2 — Seletor dos modos FIRE mobile.** A 390 × 844, o seletor horizontal
  deixa opções parcialmente ocultas. Avaliar uma apresentação que assegure
  acesso adequado aos três modos.
- **UX-3 — Padronização terminológica.** Avaliar o uso de “Metas” no lugar
  de “Goals” no contexto visual FIRE, preservando os identificadores técnicos
  e os contratos internos.
- **UX-4 — Redundância textual.** A mensagem “Meta não alcançada dentro do
  horizonte analisado” aparece no título e na descrição do resultado.
  Avaliar a remoção da repetição na revisão de UX.
