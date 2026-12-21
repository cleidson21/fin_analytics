# Data Lineage & Source of Truth Matrix

## 14/12/2026 — leitura D5 de impacto, sem política de retificação

O detalhe de run Ativos ou Proventos expõe `correction_impact` somente leitura.
Conta confirmada ausente deixa contagens de fatos como `null`; uma contagem
`0` requer conta conhecida e consulta efetiva. O inventário distingue fatos
criados pelo run, fatos existentes que receberam evidência, e runs posteriores
do mesmo titular e conta que referenciam o run. Identidade persistida de Ativos
é conta, ativo e data de referência, sem custódia na chave; em Proventos inclui
tipo, pagamento, data COM e valor, com limitação de unicidade quando a data COM
é nula. Essas chaves não autorizam retificação automática. Dependências de
Income e composição observada exigem nova análise antes de corrigir fatos.
`financial_correction_enabled=false` e reversibilidade permanece indeterminada
até contrato D5 específico aprovado. Nenhum fato anterior foi alterado.

## Limites corrigidos do backend financeiro — 12/12/2026

Uma despesa classificada como `SAIDA` pode ter sinal negativo; recorrências
usam a classificação econômica e excluem tipos de estorno/transferência, sem
descartar o sinal negativo. Filtros civis sobre as datas RAW usam intervalo
semiaberto e aceitam armazenamento com data pura ou timestamp ISO.
Categoria efetiva usa a identidade composta de provedor e nome; customização
substitui a categoria RAW na contagem. Mês sem fatos classificados não prova
zero financeiro, e percentual comparativo com base zero é indisponível.

Leituras patrimoniais legadas exigem conta MyProfit canônica e runs elegíveis
do titular. A antiga edição direta de posição fica bloqueada até existir
contrato de escrita com revisão e auditoria. Divergências de Evolução entre
observações mensais não autorizam substituição automática: preservar ambos os
valores, run, linha, hash e competência para decisão material posterior.

## Retomada de staging MyProfit — 11/12/2026

`FAILED` legado não distingue erro de descarte: o estado sozinho não é
autoridade para retomar. A leitura de elegibilidade exige titular do run,
Proventos/Evolução, hash de origem registrado, staging e parse íntegros,
identidades de linha e fato não ambíguas e ausência de linhas financeiras,
evidências de confirmação ou erro da execução. A retomada explícita registra
ator, momento, hash e estado anterior no próprio run; não altera RAW, fatos,
certificados ou decisões financeiras. Prévia e confirmação continuam a usar
as validações e a transação originais. O hash do arquivo prova os bytes quando
o original ainda está disponível, mas não certifica o destino financeiro.

## Ativo público admitido e fila de revisão — 11/12/2026

`/api/v1/market/assets/B3/{symbol}` é uma leitura externa factual restrita ao
adapter brapi e ao seu conjunto admitido. O último fechamento ajustado é
observação histórica, não cotação corrente, retorno total nem valor de posição.
`freshness=UNKNOWN` enquanto o calendário esperado não for certificado. A
aquisição falha sem converter ausência em zero ou recorrer a yfinance. Fundamentos
CVM exigem vínculo IDT point-in-time; nenhuma junção por ticker é inferida.

`/api/v1/governance/pending-actions` sintetiza apenas metadados de runs MyProfit
do titular. Um conflito excluído da confirmação permanece divergência financeira
sem correção. A listagem usa referência de detalhe governado e não publica RAW,
staging ou justificativa livre da decisão.

## Identidade observada de ativos — 10/12/2026

`/api/v1/investments/owned-assets` e `/{asset_id}` utilizam `assets.id` como
identidade estável de navegação e o escopo MyProfit único autorizado por
ADR-023, além da leitura local certificada. A posição é observação da fonte;
`reported_current_value` e `average_purchase_price` são strings Decimal ou
`null`, sem certificar 10.5-B, retorno ou peso patrimonial. `source_label` é o
texto importado; `reported_symbol` só aparece para classes negociadas e ainda
tem `public_identity_state=UNVERIFIED`. Em renda fixa sem ticker, o nome do
produto não se torna código de negociação. `market`, `issuer`, `custody`,
`native_currency` e `presentation_currency` são `null` quando não comprovados.
`reference_date` vem do snapshot, acompanhado de
`DECLARED_OR_IMPORTED_NOT_CERTIFIED`. O vínculo entidade CVM ↔ instrumento
continua condicionado a evidência exata e temporal no resolvedor IDT.

O agregado `get-installments` do Pierre continua 403. O contrato do cliente
existente só especifica `startDate` e `endDate`; a capacidade visual do produto
Pierre e um espelho público de OpenAPI não demonstram pertencimento por conta
certificada, identidade de compra nem autoridade financeira de pagos/futuros.
`/observed` permanece o único recorte autorizado, sem agrupar por descrição ou
inferir dívida. Nenhuma consulta autenticada ao agregado foi feita nesta tarefa.

## Contratos operacionais de leitura — 10/12/2026

Parcelas observadas: `filtered_summary.metadata_coverage` usa numerador de
metadados `COMPLETE` e denominador de transações observadas após **todos** os
filtros aplicados, antes de `page/page_size`. `brl_evidence_coverage` usa
numerador com `brl_amount` não nulo, mesmo que `money_status=PROVISIONAL`;
isso é cobertura de evidência monetária, não valor realizado certificado.
Percentuais são strings Decimal com duas casas; sem denominador, `null`.
`insufficient_brl_evidence_count` conta ausência de BRL elegível, nunca a
converte em zero. Busca `q` é literal, sobre descrição efetiva governada.

Prontidão patrimonial: estado de negócio `BLOCKED` indica ausência/invalidade
de agregado ou proveniência de posição; `EVIDENCE_REQUIRED` preserva agregado
observado e contagens parciais, mas `certified_position_total_brl=null`.
Motivos possíveis: `NO_ELIGIBLE_AGGREGATE`, `MULTIPLE_PORTFOLIO_SCOPES`,
`AGGREGATE_PROVENANCE_INVALID`, `POSITION_DATE_INVALID`,
`POSITION_PROVENANCE_INVALID`, `NO_POSITION_OBSERVATIONS`,
`POSITION_VALUES_MISSING`, `AGGREGATE_POSITION_PERIOD_MISMATCH`,
`SOURCE_EFFECTIVE_DATE_NOT_CERTIFIED`, `CUSTODY_NOT_CERTIFIED`,
`NATIVE_AND_PRESENTATION_CURRENCY_NOT_RECONCILED`,
`POSITION_VALUE_SEMANTICS_NOT_CERTIFIED`, `UNIVERSE_NOT_RECONCILED`.
`aggregate_observation.value_brl` é string Decimal BRL, com competência mensal;
`positions.coverage` é `NO_POSITIONS` ou `PARTIAL_EVIDENCE_NOT_CERTIFIED`.
401/403/422 e falhas de transporte são erros de acesso/requisição, não estados
de evidência.

Income: `events[].event_state=MYPROFIT_RECORDED_PAST` mantém valores apresentados
pela fonte e pagamento/moeda nativa sem certificação; `future_events[]` usa
`FUTURE_DATED_NOT_OFFICIAL_ANNOUNCEMENT` e não entra nos agregados. O estado
`DOCUMENT_REVIEW` do comunicado oficial é somente estrutura isolada, sem
registro financeiro ou anúncio operacional. A medida `recorded_myprofit`
mantém `SOURCE_PRESENTATION; PAYMENT_CURRENCY_UNVERIFIED`, natureza
`RECEIVED_UNSPECIFIED_GROSS_OR_NET` e cobertura de eventos vinculados à fonte.

## Parcelas observadas, prontidão patrimonial e agenda — 10/12/2026

Uma transação Pierre com `installment_number` ou `total_installments` prova
somente o lançamento observado e seus metadados. O `bill_id` pertence à fatura;
sem identificador original de compra e relação documental inequívoca, parcelas
não formam uma compra agrupada nem dívida futura. Nome da conta deriva apenas da
conta no certificado local; categoria efetiva preserva a origem observada ou a
personalização governada. Valores BRL ausentes permanecem `null`.

Prontidão 10.5-B é inventário de evidência, não valoração. `aggregate_observation`
reutiliza o resolvedor MyProfit de Evolução; `positions.value_present_count`
conta apenas campos legados presentes. `certified_position_total_brl` permanece
`null` enquanto data, custódia, moeda, escopo, semântica e reconciliação não
forem comprovados. Nenhum subtotal parcial vira patrimônio total.

Income `events` contém pagamentos registrados até a referência; `future_events`
contém datas futuras MyProfit sem promover anúncio oficial. A medida monetária
usa moeda de apresentação comprovada pela linha original, separada da moeda do
pagamento e da natureza bruta/líquida. Termos de documento oficial são revisão
documental isolada até comprovação e admissão de evento; não entram nos agregados
realizados.

## Portabilidade sintética e alocação declarada — 08/12/2026

`portable_export.render_portable_export` serializa apenas linhas de Read Models
já autorizadas que o chamador fornecer: distribuição desejada e limites de
orçamento de uma competência explícita. A versão V1 permite JSON ou CSV,
preserva números Decimal como texto, exige titular igual em todas as linhas e
rejeita campos extras, identidade inválida e valores CSV que iniciariam fórmula
de planilha. Não consulta o banco nem expõe endpoint; somente fixtures
sintéticas foram exportadas. Ativação financeira real exige contrato de seleção,
permissão e privacidade próprio. No simulador, valores por classe e restrições
`USER_DECLARED` produzem cenário transitório, nunca patrimônio observado.


## Central determinística e simulação manual — 08/12/2026

`GOVERNED_CASHFLOW` reutiliza o resolvedor monetário e a classificação do
ledger certificado, sem converter mês sem registros em zero. Orçamento,
recorrências confirmadas/estimadas, ocorrências do Monitor, completude Pierre,
Income MyProfit e séries BCB vêm
de seus Read Models; cada fato carrega fonte, referência e limitação. Briefings
são recomputados sob demanda e não são snapshots históricos. A simulação
manual recebe apenas valores/percentuais declarados; não lê ou certifica
posições reais, não persiste cenário e não determina estratégia financeira.

## Confirmação parcial governada — 07/12/2026

O run Proventos conserva hash e staging originais. A decisão de excluir uma
linha conflitante vale apenas para aquela confirmação e requer motivo do
titular. Revisão de destino, conta, identidade, valores, linha e hash entram
no fingerprint da decisão. A prévia é recalculada sob transação antes de
qualquer vínculo documental; mudança ou conflito novo rejeita a operação.
O evento anterior conserva valor, `run_id` e moeda indeterminada. O log de
divergência no próprio run registra `financial_correction=NOT_PERFORMED`.
Um evento excluído não se torna elegível para a medida Income. A medida
`recorded_myprofit` segue por apresentação BRL literal, identidade única e
hash do novo run; natureza bruta/líquida e moeda efetiva continuam sem atestado.

O índice público CVM IPE existente contém metadados de documentos, não termos
financeiros da distribuição. A agenda separa avisos oficiais para revisão de
eventos anunciados admitidos; nenhum aviso do índice atual é convertido em
pagamento realizado, obrigação, data COM/ex ou valor por instrumento.

## Semântica de Proventos multimoeda — 07/12/2026

O símbolo monetário literal de `Recebido` identifica a moeda na qual o
MyProfit **apresenta** aquele valor. Pode ser BRL mesmo quando o pagamento
efetivo ocorreu em USD; o CSV atual não fornece moeda de pagamento nem taxa
para reconstruir USD. Ticker e declaração global de moeda nativa não são prova
dessas dimensões. Income agrupa a medida `recorded_myprofit` somente pela
moeda de apresentação explícita na linha, por tipo e vínculo inequívoco com
arquivo de hash conhecido. Não a usa como renda líquida certificada ou como
valor de pagamento na moeda nativa. Não há conversão cambial pelo FinAnalytics.

Proventos usam a data de pagamento individual; Evolução usa a competência da
linha; Ativos pode receber data de referência da posição. Data de exportação
é declaração distinta, e aquisição é o instante da importação. Novos uploads
recusam moeda nativa global e data efetiva global para Proventos/Evolução.
Runs anteriores preservam essas declarações para auditoria, com aviso de que
não certificam linhas. Divergência monetária continua bloqueando a confirmação
integral, sem substituição do registro financeiro.

## Vínculo documental em importação V2 — 05/12/2026

Quando uma linha de arquivo com SHA-256 corresponde de modo inequívoco a um
registro financeiro existente, a confirmação guarda no novo run a linha de
origem, ID do registro, `run_id` anterior, estado e limitação. O registro
financeiro conserva seu `run_id` e valor. A vinculação é transacional após
reavaliação sob lock SQLite. Divergência monetária, identidade ambígua ou
duplicata de origem bloqueiam o run. Income pode usar moeda comprovada pela
linha vinculada, com natureza bruta/líquida ainda indeterminada. Hashes dos
runs históricos não são fabricados. `Total atual` permanece em staging.

## Import V2 e medida MyProfit registrada — 04/12/2026

Para uploads futuros, `sync_logs.provider_metadata` registra SHA-256 dos bytes
originais, nome, cabeçalhos, staging e declarações explícitas de data efetiva,
escopo, moeda nativa e custódia. O parser conserva `Total atual`, `Preço atual`,
`Preço médio`, `Total investido`, câmbio, montantes de Evolução e `Recebido`
como texto Decimal, preservando o texto monetário original junto à linha.
Corretora e custódia são retidas somente se constarem da origem. O marcador
`R$` de `Recebido` prova a moeda apresentada naquela linha, não a denominação
original do instrumento nem a natureza bruta/líquida. Declaração do titular
não é prova do provedor. A data do upload não vira data efetiva.
Duplicatas de identidade por arquivo são recusadas antes do staging: ticker
de Ativos, competência de Evolução, ou ativo/tipo/datas/montante de Proventos.
O schema atual não distingue duas custódias do mesmo ticker na mesma posição;
essa limitação continua bloqueando promoção certificada de tais linhas.

`recorded_myprofit` em Income é Read Model separado dos agregados certificados:
uma linha entra apenas se seu evento persistido resolver unicamente para linha
de um run com hash, escopo confirmado e moeda de apresentação literal no valor `Recebido`, seja do próprio run
ou de vínculo documental posterior inequívoco. Grupos mantêm moeda e tipo
distintos; meses sem evidência não são zeros. Runs anteriores à captura do
hash não são prova por si; a elegibilidade requer confirmação posterior pelo
titular de nova evidência. Sem hash retroativo nem integração Planning/FIRE.

A distribuição desejada é `DECLARED`, por titular e classe estável, sem
autoridade para valorar ou rebalancear a composição observada. Sua persistência
usa a migration `9f3c7d21a6b4`, aplicada ao banco real em 05/12/2026.

FCA oficiais de 2024 e 2025 foram consultados em leitura: PETR3/PETR4 constam
nas referências exatas de `2024-01-01` e `2025-01-01`, respectivamente. Isso
não comprova o vínculo nas datas de balanço `2024-12-31`/`2025-12-31`.
Recursos: [FCA 2024](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca/resource/fe56b047-d57f-4d24-9e1d-ccb5089eac8e)
SHA-256 `d33fc688736b2e381b139f0db8abf6ddbbb43965440217d89bea6e9e94b84570`;
[FCA 2025](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca/resource/532068a7-79a3-4a4f-b822-f61ac573dbcf)
SHA-256 `78424beae5dac635efc3902b6ae902d4cfa1192bb17ad6009c640dc0c46641c6`.

## Evidência atualizada — nova importação MyProfit e FCA, 04/12/2026

Os últimos runs Ativos, Evolução e Proventos foram confirmados pelo titular e
seus `staging_rows` correspondem exatamente aos parses dos três arquivos
originais conhecidos (30/52/639). O run guarda nome, staging e relatório,
mas não SHA-256 do arquivo: a correspondência atual é verificável em leitura,
não uma prova durável de identidade binária da origem. Ativos guarda data
declarada de confirmação `2026-12-03`, que não prova a data efetiva de cada
posição. O CSV contém corretora por linha, mas o staging a descarta; só os
dois RDBs do run possuem `current_value`. O agregado Evolução não fornece
custódia ou escopo por linha para reconciliar essas posições. Proventos tem
marcador R$ em `Recebido`, mas não define bruto/líquido. Nenhum novo total
monetário Income ou valoração de carteira é certificado por esta importação.

O FCA CVM 2026, recurso oficial ODbL, fornece CNPJ, código de negociação,
administradora B3, mercado, referência, versão e ID documental para PETR3/
PETR4. O vínculo `CONFIRMED` no Read Model IDT significa somente que a relação
consta explicitamente no formulário de referência `2026-01-01`; a data de
início declarada não é extrapolada para outras competências e campo de fim
vazio não certifica permanência atual. DFP 2024/2025 e notícias IPE seguem
fatos da entidade contábil, sem atribuição histórica automática ao ticker.

## Atualização R3-G, IDT e CVM — 04/12/2026

WEGE3 foi observado com autenticação brapi: `quote` confirmou identidade
inalterada e moeda BRL; `historical` confirmou 60 observações de
`adjustedClose` em 3 meses. Apenas esse campo de preço e seu contexto entram
em Radar/Explore, sem retenção durável ou autoridade de valoração. Cotação
nominal, volume e cálculo de alertas persistentes não foram admitidos.
`InstrumentLinkEvidence` resolve mercado+código+vigência por evidência
documental explícita; o catálogo local não fornece por si a relação
instrumento↔CNPJ/CVM. Entidade CVM permanece separada até vínculo confirmado.

DFP 2024/2025 fornece fatos anuais consolidados de receita `3.01`, lucro
`3.11`, patrimônio `2.03` e ativo `1`. Crescimento exige base anterior
positiva; ROE/ROA usam lucro anual sobre médias de estoques positivos de
31/12 de anos consecutivos. Sem base, período, versão ou moeda compatível, a
métrica fica indisponível. IPE 2026 fornece apenas metadados oficiais por
CNPJ+código CVM, categoria, protocolo e data de entrega CVM. A data de
publicação externa não é inferida da entrega. URL é restrita a HTTPS no domínio
`www.rad.cvm.gov.br`. Documento não prova pagamento nem notícia de ticker.

O CSV Proventos original observado tem marcador `R$` em todas as linhas de
`Recebido`, mas não comprova bruto/líquido nem fingerprint de correspondência
com todos os runs importados. `gross_amount` é nome de coluna legada e não
autoridade econômica. O histórico monetário permanece indeterminado até
vínculo documental por run/linha e semântica da fonte.

## Income V1 e fatos contábeis CVM — 03/12/2026

`income_events` é a fonte de pagamentos históricos MyProfit. O vínculo de
escopo usa a carteira única guardada por ADR-023 mais run/provider/status para
cada linha; `sync_logs.user_id` isolado não prova titularidade financeira.
`payment_date` limita pagamentos observados até hoje, sem transformar registros
futuros em realizados. `gross_amount` armazena `recebido`, porém o arquivo não
certifica bruto/líquido nem moeda. Nenhuma soma, média ou concentração monetária
é certificada nesse conjunto; contagens são apenas fatos de registros.

DFP/ITR e informes FII CVM são `EXTERNAL_OBSERVATION` de entidade contábil.
Identidade da companhia: CNPJ + código CVM; do fundo: CNPJ + ISIN quando
declarado. Ticker é instrumento distinto e não é chave suficiente para join.
DFP/ITR preservam demonstração, conta, base consolidada, referência, início/fim
de período, versão, escala, moeda, entrega e aquisição. FII preserva campos
oficiais, mas o arquivo mensal usado não declara moeda: seu valor não recebe
rótulo BRL por presunção. O cache CVM é de processo; não há promoção ao ledger
nem ao registry BCB `LOCKED`.

## Ativos brapi, Explore e Monitor — 03/12/2026

O `BrapiProvider` recebe somente o símbolo público demonstrativo B3 escolhido
explicitamente. A cotação fornece a moeda nativa e o histórico fornece
`adjustedClose` diário; o parser usa `Decimal` diretamente do JSON lexical,
separa data efetiva da aquisição e não converte moeda. Esses valores são
`EXTERNAL_OBSERVATION`, com atribuição brapi e cobertura de sessões observadas,
sem prova de calendário completo. Preço bruto/ajuste implícito, volume e
valor patrimonial certificado não são inferidos. Explore usa interseção de
datas e base comum, nunca mistura moedas como valores nominais equivalentes.

Monitor armazena apenas definição declarada pelo titular, revisão e evidência
mínima da ocorrência; não duplica transações. Regras de orçamento leem o
Read Model FIN-01/02 e rejeitam percentual sem denominador ou cobertura
monetária. Macro usa observação e freshness R3. Preço/RSI não geram ocorrência
sem elegibilidade temporal comprovada. A migration necessária ainda não foi
aplicada ao banco real. Reconhecimento não modifica a observação nem a regra.

## Evidência Pierre e Radar — 03/12/2026

Matriz minimizada para a finalidade `CAP_GOVERNED_MONTHLY_CASHFLOW`, com seis
contas certificadas (`C1`–`C6`) em namespaces Pierre distintos. Somente `C5`
e `C6` têm movimentos observados na janela; ausência de movimento em
`C1`–`C4` **não comprova** mês de valor zero. Cada célula abaixo é avaliação
recalculada sobre evidências atuais, não certificação histórica.

| Competência | Escopo de origem/conta | Evidência local observada | Lacuna | Estado |
|---|---|---|---|---|
| 2026-06 | Pierre C1–C6; C5=84, C6=18 | 102 lançamentos | Sem recibo de mês inteiro e universo de contas | INDETERMINATE |
| 2026-07 | Pierre C1–C6; C5=68, C6=20 | 88 lançamentos | Sem recibo de mês inteiro e universo de contas | INDETERMINATE |
| 2026-08 | Pierre C1–C6; C5=67, C6=29 | 96 lançamentos | Sem recibo de mês inteiro e universo de contas | INDETERMINATE |
| 2026-09 | Pierre C1–C6; C5=57, C6=31 | 88 lançamentos; nove recibos sobrepostos | Sem atestado único de escopo integral | INDETERMINATE |
| 2026-10 | Pierre C1–C6; C5=56, C6=36 | 92 lançamentos; nove recibos sobrepostos | Sem atestado único de escopo integral | INDETERMINATE |
| 2026-11 | Pierre C1–C6; C5=23, C6=23 | 46 lançamentos; dois dias consultados somente leitura | Sem recibo integral; lançamento provisório | PARTIAL |

Consultas delimitadas `get-transactions` em 30/11 (0 linhas) e 06/11 (7)
retornaram `success/count/filters/data`, sem prova de universo de contas,
paginação ou intervalo realmente exaurido. A evidência necessária é um recibo
da fonte, por competência e conta, com período integral, universo de contas,
paginação concluída, limitações e declaração de completude da origem. HTTP 200,
contagens e intervalos **solicitados** não substituem esse recibo; nenhuma
transação foi importada. CAP permanece sem seis meses consecutivos elegíveis.

O Radar usa `(titular, mercado, código)` da Watchlist para seleção, sem criar
posição. `read_market_radar` e `TECHNICAL_DAILY.v1` são fronteiras de leitura:
preço/histórico/variação/volume/indicadores reais requerem admissão R3-G por
direitos, moeda nativa, base ajustada ou não ajustada, tempo efetivo/aquisição,
calendário e proveniência. Sem essa prova, a API responde
`SOURCE_NOT_ADMITTED`; não usa preço legado convertido como valor patrimonial.
O núcleo técnico não certifica cobertura do calendário de pregão por contar
somente sessões observadas; lacuna conhecida retorna cobertura parcial.

## Completude mensal, score GOV e Market V1 — 02/12/2026

`MONTHLY_COMPLETENESS.v1` avalia escopo `CAP_GOVERNED_MONTHLY_CASHFLOW` por
titular, mês, origem e contas certificadas. `COMPLETE` exige mês encerrado,
recibo de intervalo integral, paginação concluída, universo exato de contas e
completude da fonte atestados, além de cobertura monetária, classificação e
ausência de sinais materiais de duplicata/provisoriedade. `PARTIAL` marca
lacuna conhecida; `INDETERMINATE` marca prova insuficiente; `OPEN` marca mês
corrente. O importador Pierre registra intervalo solicitado e conclusão do
payload, mas **não atesta universo total da fonte ou das contas**. Por isso os
recibos atuais não promovem mês real a `COMPLETE`; CAP conserva seis meses
consecutivos completos como requisito. A API entrega recomputação atual,
motivos e evidências, não snapshot histórico nem zero para mês ausente.

`SCORE.EQUAL_RULE_MEAN.v1` usa as 15 avaliações GOV por competência e origem.
Cada regra com `avaliáveis>0` contribui com `válidas/avaliáveis`; score é
`100 × soma(qualidades) / quantidade de regras incluídas`, Decimal arredondado
a 0,01 somente no resultado. `elegíveis=0` é não aplicável;
`elegíveis>0, avaliáveis=0` é lacuna. Cobertura individual permanece
`avaliáveis/elegíveis` e indeterminadas não são válidas. Não há cobertura global
agregada, certificado de completude nem classificação qualitativa arbitrária.

Market V1 lê `external_observation_versions` e `external_series_sync_state`
pelas fronteiras R3, com cabeças bitemporais e revisões. As chaves admitidas
são `BCB_SGS_SELIC_TARGET` (432, % ao ano), `BCB_SGS_SELIC_EFFECTIVE` (11,
% ao dia), `BCB_SGS_CDI` (12, % ao dia), `BCB_SGS_IPCA_MONTHLY` (433, variação
mensal em %), `BCB_SGS_USD_SELL` (1, BRL/USD). Data econômica, publicação
comprovada, aquisição, `known_from`, cobertura e estado de sincronização são
separados. Freshness desconhecida permanece desconhecida; não há preenchimento
de lacunas, anualização ou alegação de cotação atual. Leituras não adquirem
dados; apenas ação manual explicitamente acionada pode invocar o refresh R3.

## CAP-01–CAP-35 — capacidade sustentável, decisão de 01/12/2026

O proprietário aprovou a fórmula de 10.3.7-A. A entrada é uma sequência de até
12 competências mensais encerradas imediatamente anteriores ao mês corrente,
com receitas e despesas elegíveis, normalizadas em BRL pelo FIN-01. São exigidas
seis competências consecutivas com **completude da fonte comprovada** e cobertura
monetária; lacuna interrompe a série, sem preencher zero ou buscar meses antigos.
Fechamento do calendário e existência de lançamentos não provam completude.
O ledger local atual certifica titularidade e valores governados, mas não a
integralidade mensal da fonte. A leitura real permanece `UNAVAILABLE /
COMPLETENESS_NOT_CERTIFIED`; fatos mensais observados podem ser mostrados sem
atribuir capacidade. O gate `health.goal_budget.read` para consumidores de
Planning permanece fechado; não se cria leitura alternativa.

Para sequência elegível, fluxo líquido mensal = receitas − despesas, incluindo
déficits e extraordinários. P25 é nearest rank, posição `ceil(0.25*n)` na série
ordenada. `base=max(0,P25)`; capacidade=`base*(1−margem)`, margem padrão `0.20`
e configurável em `[0,1]`. Média, mediana, extremos, amplitude e número de
déficits são fatos complementares, sem limiares novos de volatilidade.
Destinação transitória à reserva, quando declarada, produz residual
`max(0,capacidade−destinação)` e insuficiência excedente. Ausência de declaração
difere de zero declarado. Aritmética é Decimal no backend. Orçamento, recorrências
e renda declarada são referências separadas: nenhuma soma ou substituição
automática, nem alteração de metas/cenários. A capacidade é estimativa
histórica, não saldo, obrigação, garantia ou autorização de investimento.

O núcleo reutilizável é `backend/domains/planning/sustainable_capacity.py`;
`GET /api/v1/financial-health/sustainable-capacity` exige JWT e certificado
`read` do titular e consulta no máximo 12 meses encerrados. A UI Health apresenta
método, cobertura, histórico e indisponibilidade. Planning/FIRE não consomem
esse resultado enquanto o gate de leitura e a certificação de completude
estiverem fechados. O bloco de proposta abaixo é um checkpoint anterior,
substituído pelas decisões CAP, salvo as lacunas operacionais aqui descritas.

## Categorias próprias CAT-01–CAT-16 e estimativas EST-01–EST-12 — 01/12/2026

FIN-02 preserva categoria RAW da fonte. A categoria externa permanece
`(provider,name)`; a própria usa `provider=finanalytics` e chave opaca
`own_<uuid>` no catálogo composto existente. `owned_categories` relaciona a
chave imutável ao titular, nome de exibição, nome normalizado, estado de arquivo
e revisão. Normalização NFKC/casefold, remoção de diacríticos e espaços
repetidos impõe unicidade por titular, inclusive arquivadas. Eventos
append-only registram criar, renomear, arquivar e reativar. A identidade
histórica de transações e orçamento não muda com o nome; arquivadas seguem
legíveis e inelegíveis para novos vínculos. Categorias externas semelhantes
continuam distintas. Nenhuma operação altera RAW ou a plataforma externa.

O detector REC-01–14 continua sendo a autoridade de candidatos e decisões.
O Read Model EST usa apenas `CONFIRMED` com fingerprint vigente, periodicidade
aprovada e última cobrança com BRL FIN-01. Valor ausente na cobrança mais
recente bloqueia a estimativa; zero observado é legítimo. Semanal: mensal
`valor*52/12`, anual `valor*52`; mensal: `valor`, `valor*12`;
bimestral: `valor/2`, `valor*6`; trimestral: `valor/3`, `valor*4`.
Os fatores anualizam, não preveem datas de pagamento. Decimal permanece até
os resultados; o agregado soma valores não arredondados e arredonda uma vez.
Exibem-se referência temporal, fonte monetária, histórico, motivo de ausência
e cobertura parcial. Estimativa não é obrigação futura nem despesa realizada,
e não altera limites, metas, Planning ou FIRE.

### Proposta anterior de decisão financeira para 10.3.7-A (substituída por CAP-01–35)

Read Models candidatos: receitas recorrentes confirmadas R2, Health e
`GovernedFinancialQuery` para fluxos realizados, orçamento UC-24 para limites
declarados, recorrências confirmadas e estimativas EST para observações
anualizadas, qualidade GOV para cobertura. Antes de qualquer fórmula, o
proprietário precisa escolher janela histórica e mínimo de competências,
tratamento do mês parcial, receitas/despesas extraordinárias, medida da
variabilidade e déficits, margem de segurança, reserva exigida e política para
dados insuficientes. O contrato deverá definir o vínculo de cada componente
com origem, data, moeda e população, impedir somar estimativas a despesas já
realizadas e separar resultado passado de compromisso futuro. Nenhuma dessas
escolhas é inferida nesta entrega; `sustainable_monthly_contribution_capacity`
continua indisponível.


## Qualidade governada por competência — GOV-01–GOV-16, 01/12/2026

O proprietário aprovou GOV-01–16. O Read Model `GET
/api/v1/governance/data-quality/monthly/{YYYY-MM}` faz uma única leitura mensal
das transações Pierre sob certificado pessoal `read` e autenticação. As
avaliações usam identidade composta `(provider,external_id)`, conta composta,
classificação e categoria efetivas, `LedgerMoneyResolver` FIN-01, status e
campos RAW disponíveis. Não alteram RAW, importação, classificação ou ledger;
não usam IA ou dataset de treinamento. O resultado histórico é rotulado
`RECOMPUTED_CURRENT_STATE`, pois reflete a governança vigente na consulta.

As regras estáveis `GOV.*.v1` cobrem identidade, referência de conta, dinheiro,
data, status, classificação, categoria, parcelas, possível duplicata e os tipos
explícitos PIX, cartão, transferência/TED, boleto, estorno e investimento.
Descrição semelhante isolada nunca define tipo. Sem atributo específico da
fonte, a regra é `INDETERMINATE`; fora do tipo, `NOT_APPLICABLE`. Duplicata
econômica exata e estorno classificado como despesa são `ATTENTION` para
revisão humana. Inconsistência é reservada a conflitos objetivos, inclusive
identidade faltante, par de parcelas inválido e classificação contraditória.

Por regra e competência/origem, `eligible` exclui `NOT_APPLICABLE`,
`evaluable = VALID + ATTENTION + INCONSISTENT`, qualidade é
`VALID/evaluable` e cobertura é `evaluable/eligible`. Denominador vazio produz
`null`, jamais 0% ou 100%. `issue_occurrences` soma avaliações com atenção ou
inconsistência; `affected_transactions` conta identidades compostas distintas.
Não há score global ponderado. A API pagina o detalhe, mas calcula o resumo
sobre todo o lote mensal filtrado por origem, sem N+1. O detalhe contém códigos
de evidência sem revelar valores privados desnecessários e liga ao modal de
correção governada existente. Nenhuma tabela ou migration adicional foi criada.

## Despesas recorrentes — REC-01–REC-14, 27/11/2026

O proprietário aprovou REC-01 a REC-14. Despesas recorrentes usam somente
transações `CLASSIFIED`/`SAIDA` do ledger Pierre certificado (REC-01),
`LedgerMoneyResolver` e BRL elegível da FIN-01 (REC-02), descrição e categoria
efetivas da FIN-02 (REC-03). O detector é determinístico (REC-04/12) e gera
**candidatos**, nunca confirmação automática (REC-05). O titular pode
confirmar, rejeitar ou marcar para revisão, com revisão otimista e evento
append-only (REC-06/14). Cobranças observadas diferem de compromisso futuro
(REC-07); nenhuma transação futura ou limite de orçamento é criado (REC-13).

A identidade conservadora V1 combina provider, conta, moeda original,
contraparte quando presente, categoria efetiva e descrição normalizada
por NFKC/casefold/espaços. Não há agrupamento aproximado nem equivalência
por valor. O mesmo fundamento de normalização e o limiar mensal 3 meses em
6 vêm do Smart Financial Context, sem compartilhar autoridade de receita.
Quatro ocorrências com intervalos de 5–9 dias em 8 semanas são candidato
semanal; três meses adjacentes em seis indicam mensal, três com intervalos
de dois meses indicam bimestral e três intervalos trimestrais em doze meses
indicam trimestral. Outros padrões 3/6 permanecem `UNDETERMINED`. A janela
e o mês incompleto são explícitos. A falta de cobrança recente produz
evidência desatualizada, nunca cancelamento presumido.

Parcelas identificadas e estornos são inelegíveis (REC-08). Pagamentos de
fatura por tipo/descrição/categoria e transações governadas fora de `SAIDA`
não geram nova despesa recorrente (REC-09). Valores por ocorrência e suas
variações ficam na leitura, sem substituir transações RAW (REC-10).
Periodicidade só aparece quando o padrão é observável (REC-11). Linhas
sem BRL certificado conservam valor original, mas não total BRL; cobranças
semelhantes no mesmo dia recebem conflito de possível duplicata e o total
fica indisponível, sem remoção arbitrária de lançamentos. A decisão guarda
fingerprint e resumo da evidência, não cópia das transações. Nova evidência
torna a decisão `REVIEW_REQUIRED`; perda do limiar mostra `STALE`.

O método EST-01–12 acima aprovou equivalentes mensal/anual para recorrências
confirmadas elegíveis, sem provar obrigação futura. Esta leitura pode ser consumida futuramente por
orçamento e Planning sem somar estimativas a despesas realizadas nem definir
capacidade sustentável de aporte. O caso legado `get_subscriptions.py` usa
outro modelo, `is_recurring=True`, float e mensalidade presumida; não foi
remontado. A revisão `7c8e2f19a4b6` estava apenas em isolamento em 27/11;
foi aplicada ao banco real em 01/12, conforme `CURRENT_STATE.md`.

## Orçamento mensal Fase 13/UC-24 — incremento de 27/11/2026

O limite é `DECLARED` pelo titular para `(titular, competência,
provider de categoria, nome de categoria)`; zero declarado difere de
limite ausente. Eventos append-only conservam cada revisão. Despesa
realizada é `OBSERVED` no ledger Pierre certificado e reutiliza o filtro
`CLASSIFIED` + `SAIDA`, classificação econômica, categoria efetiva,
exclusões governadas e `LedgerMoneyResolver` da FIN-01. Transação sem BRL
elegível torna o total da categoria e o total mensal indisponíveis, sem
substituir valor ausente por zero; provisoriedade continua explícita.
Consulta histórica recalcula a classificação efetiva vigente para a
competência original. Reclassificações podem mudar o realizado histórico,
mas não alteram os limites declarados nem suas revisões. Não existe
fechamento mensal, congelamento, recorrência ou transferência de sobras.
Restante de limite é apenas comparação de planejamento, sem equivalência
com saldo bancário ou capacidade de aporte. O orçamento foi ativado com a
migration real `63e2a147bf90` em 27/11/2026; nenhum limite real foi
cadastrado pelo agente.
**Status:** `CONTRACT LOCKED — 10.R1 + 10.R2-A` plus accepted domain contracts
**Date:** 2026-10-09

**Canonical responsibility:** data classifications, source authority,
provenance, freshness, scope, and the boundary between internal facts,
external context, assumptions, and interpretation.

---

## FIN-03 e FIN-04 — Carteira observada e consolidação patrimonial

Em 26/11/2026, o proprietário aprovou D1–D12 para o patrimônio. A carteira
mensal observada usa MyProfit no escopo comprovado pela ADR-023. O Dashboard
consulta a última competência elegível até o período selecionado e mostra a
competência efetiva e a fonte em BRL. O histórico usa as competências
observadas e preserva lacunas e dados parciais. Compras, vendas, proventos,
rentabilidade informada e estoque patrimonial têm significados distintos.

Disponibilidades exigem saldo bancário conciliado. Obrigações desconhecidas
permanecem indisponíveis. A composição exige conciliar contas, investimentos
e custódias. Patrimônio bruto soma os ativos reconhecidos sem sobreposição.
Patrimônio líquido deduz passivos reconhecidos quando a cobertura for
suficiente. Em cobertura parcial, os componentes conhecidos permanecem
visíveis e o resultado financeiro do período permanece independente.

**Registro Patrimonial Governado — D13–D24 aprovadas em 26/11/2026.**
Cada componente tem titular, identidade e início de cobertura. O vínculo
com Pierre usa a chave composta certificada. Aliases comprovados como a
mesma conta não podem ser contabilizados duas vezes. Observações manuais
têm data efetiva, moeda, valor exato e referência privada opcional. Revisões
e invalidações acrescentam eventos sem reescrever a trilha. Obrigações
registram o saldo em aberto na data e a quitação comprovada admite zero.

A consolidação exige observações da mesma data para os componentes do
escopo e confirmação explícita de cobertura. Para ativos, o titular
referencia a evidência da data efetiva da versão MyProfit da competência.
A competência mensal por si só não estabelece o dia. Mudança posterior de
observação ou da versão da carteira invalida a confirmação correspondente.
Custódias já incluídas no MyProfit ficam fora da soma dos ativos externos.
Observações em moeda estrangeira preservam o valor e a moeda nativos.

### Câmbio histórico patrimonial — D25–D36 aprovadas em 26/11/2026

O catálogo atual oferece somente BCB/SGS 1 para câmbio: dólar americano
livre, venda, divulgação diária, fonte Sisbacen PTAX800, escala 4 e
`BRL/USD` no período normalizado a partir de 01/07/1994. A cobertura nominal
da série começa em 28/11/1984 e inclui regimes monetários anteriores.
O catálogo atual não oferece taxa de compra nem pares em EUR, GBP ou JPY.
Na ativação de 26/11/2026, o diário local recebeu a primeira taxa pública
da SGS 1, com cobertura comprovada de 14 a 17/11/2024.
[Registro SGS 1](EXTERNAL_SERIES_REGISTRY.md#35-bcb_sgs_usd_sell--sgs-1).

O proprietário autorizou a SGS 1 de venda como referência de valoração em
BRL para ativos e obrigações em USD, exclusiva do Registro Patrimonial.
Priorizar a observação da data-base. Para data sem publicação,
aceitar a última observação anterior se uma aquisição completa e validada
cobrir o intervalo entre a taxa e a data-base. Limitar a defasagem a quatro
dias corridos, inclusive. Dia com publicação ainda pendente, lacuna de
aquisição, taxa inválida, par não autorizado ou excesso de defasagem resultam
em consolidação indisponível. A regra de seis horas do R3 controla chamadas
de atualização. Ela é independente da defasagem econômica e da saúde da
aquisição. Feriados e fins de semana não geram observações artificiais.

Multiplicar em `Decimal`, manter os quatro decimais da taxa e arredondar
uma vez por observação convertida a centavos com `ROUND_HALF_EVEN` antes
de somar. Expor valor e moeda nativos, valor em BRL, fonte, lado de venda,
taxa, data efetiva, defasagem, URL de proveniência, identidade da versão e
corte de conhecimento. Selecionar apenas datas econômicas até a data-base
e versões com `known_from` até o corte de processamento. Uma reconstrução
retrospectiva explicita o seu corte. A reprodução de evidência anterior
mantém o corte e a versão usados originalmente. Correções da fonte seguem
o diário append-only do R3.

A aquisição interna reutiliza R3-E2/E3/E4 em intervalos explícitos de até
31 dias. A revisão `8f6fa1b2c49e` adiciona recibos append-only do intervalo
consultado e o resultado da aquisição. Apenas a parte concluída e anterior
ao dia civil da consulta em São Paulo prova ausência de publicação. O
recibo permite reaproveitamento por seis horas e deduplicação no mesmo
processo. As cotações e versões continuam no diário R3. Uma revisão da
fonte pode alterar a leitura recalculada. A confirmação anterior preserva
a versão utilizada e a consolidação exige nova confirmação da cobertura.
O FIN-01 continua usando o valor certificado informado na moeda da conta.
A carteira MyProfit observada em BRL fica fora da conversão.
[Contrato de contexto externo](EXTERNAL_CONTEXT_CONTRACT.md#emenda-patrimonial-d25d36--2026-11-26).

## FIN-07 — Parcelas observadas no ledger Pierre

`GET /api/v1/pierre/installments` continua recusado: o agregado remoto
`get-installments` não comprova escopo por conta certificada (ADR-031). O
read model separado `GET /api/v1/pierre/installments/observed` expõe somente
transações locais com `installment_number` ou `total_installments`, sob o mesmo
certificado de leitura. Cada item mantém identidade composta da transação e
conta, data, status, par de metadados, valor observado e resolução monetária
FIN-01. Paginação e filtros de conta/data não ampliam o escopo certificado.
`OBSERVED_ONLY` não certifica compra agrupada, parcela futura, saldo devedor,
total de compra, data de vencimento ou quitação. `NO_OBSERVATIONS` não prova
ausência de obrigações. Campos futuros dependem de contrato da fonte com
identidade da compra, conta, cobertura, pagamento e cronograma verificáveis.

## FIN-01 — Normalização monetária do ledger Pierre

Escopo aprovado pelo proprietário em 24/11/2026. A titularidade continua sob
a [ADR-031](DECISION_LOG.md#adr-031-certified-personal-local-pierre-ledger-scope).
O proprietário conferiu de forma independente duas compras da mesma conta em
fatura, com principal em BRL correspondente ao campo da fonte e IOF em
lançamentos separados. Essa evidência é específica da conta revisada.

- **D1–D3 · Base e autoridade.** BRL é a base de contabilização destes fluxos.
  O backend usa primeiro o `amount` original em BRL. Para outra moeda, usa
  `amount_in_account_currency` somente se a conta, por chave exata
  `(provider, external_id)`, tiver declaração BRL em certificado local vigente
  do proprietário. A declaração exige proveniência de fatura revisada e
  comprovação de que o campo representa o principal excluindo tributo reportado
  separadamente. Certificados anteriores continuam válidos para sua finalidade
  sem habilitar o valor alternativo. Nenhum RAW é sobrescrito pela leitura.
- **D4–D5 · Proveniência e situação.** `ORIGINAL_BRL` identifica valor nativo e
  `PIERRE_ACCOUNT_AMOUNT` identifica o valor na moeda da conta informado pela
  fonte. `REPORTED` significa informado pela fonte. `PROVISIONAL` identifica
  estado `PENDING` da fonte e se propaga aos indicadores que o utilizam nas
  regras de inclusão vigentes. `POSTED` por si só não comprova liquidação.
  Se a fonte mudar a situação ou identidade monetária sem fornecer novo valor
  alternativo, o valor RAW retido deixa de ser elegível até nova observação.
  A classificação manual continua determinando os recortes governados.
- **D6–D8 · Contribuição, precisão e disponibilidade.** O principal comparece
  uma vez por identidade e o IOF independente mantém sua classificação e
  identidade. Não há vinculação por data ou cálculo de imposto. O valor
  alternativo é lido como Decimal, com centavos exatos, limite da escala do
  ledger e sinal compatível com o valor original. Zero válido permanece zero.
  Transações, Governança, resumos Pierre, Dashboard, categorias, ritmo de
  gastos, mapa de calor e Health compartilham a resolução. Contribuição sem
  valor BRL confiável produz indisponibilidade nos resultados dependentes.
- **D9–D10 · Apresentação.** O valor em BRL disponível é exibido como principal.
  Os detalhes preservam a moeda e o valor originais, a origem e o estado do
  valor informado. Câmbio histórico, cotação implícita, taxas fixas e seletor
  global BRL/USD ficam fora deste recorte. O legado de patrimônio segue o
  contrato vigente até o FIN-03.

**Health.** Uma competência com lançamentos válidos pode totalizar zero.
Competências sem contribuições classificadas permanecem lacunas no histórico.
Uma contribuição indisponível invalida seu total de receita ou despesa e os
derivados dependentes, preservando a outra série quando válida. Médias mantêm
as competências da janela existente. Um valor inválido torna indisponível a
média que depende dele, sem reduzir seu denominador. Em categorias, um total
incompleto bloqueia ranking e participações. Sinais e tendências por categoria
mantêm comparações com evidência suficiente e identificam as categorias
bloqueadas. Referências que exigem fatos certificados ficam indisponíveis se
o período depende de um valor indisponível ou provisório.

**Ativação e renovação.** Após autorização específica, preparar a revisão privada
da instalação com `scripts/certify_local_ledger.py prepare`. Na entrada da conta
revisada em `account_confirmations`, adicionar `monetary_authority` com
`currency: BRL`, `source: OWNER_REVIEWED_STATEMENT`,
`account_amount_semantics: TRANSACTION_PRINCIPAL_EXCLUDING_SEPARATE_TAX` e
`evidence` resumindo a conferência sem dados pessoais desnecessários. Confirmar
escopo, titularidade e inventário, verificar a revisão e emitir um novo
certificado local com as capacidades já autorizadas em um destino privado novo.
Preservar o certificado anterior para retorno reversível e apontar para o novo
somente após a conferência autorizada. Para reverter, parar a aplicação, restaurar
somente o apontamento anterior de `LOCAL_LEDGER_CERTIFICATE_FILE`, conferir
validade e vínculo do certificado anterior e iniciar a aplicação. A declaração
dispensa migration e reimportação. A proteção continua aplicável às contas
sem declaração válida.

## FIN-02 — Personalização governada do ledger Pierre

O proprietário aprovou D1–D12 em 25/11/2026. Descrição e categoria
personalizadas ocupam campos próprios na linha governada da transação.
Sua proveniência é `USER_OVERRIDE`. Sem personalização, os atributos efetivos
vêm do `description` e do `category` vigentes da fonte (`OBSERVED`). Os campos
`original_description` e `original_category` continuam disponíveis para consulta.
Identidade, estado, datas, valores e normalização seguem suas autoridades
vigentes, incluindo FIN-01. Classificação econômica mantém suas regras de
inclusão e exclusão financeira.

A seleção usa a chave exata `(provider, name)` do catálogo Pierre certificado.
Agrupamentos aprovados preservam a identidade analítica pelo rótulo exato,
inclusive quando dois namespaces do catálogo usam o mesmo rótulo. O efeito
vale para competências históricas recalculadas em leitura. Snapshots, eventos
persistidos e evidências RAW, incluindo a detecção de renda recorrente,
preservam suas fontes e registros. Criação de categorias próprias fica adiada.
[Decisões e critérios FIN-02](DEFERRED_ISSUES_AND_UX_REVIEW.md#fin-02--recorte-b--contrato-aprovado)
· [Controle de escrita](SECURITY_AND_GOVERNANCE.md#personalização-governada-fin-02).

## Canonical Smart Context taxonomy

| Class | Meaning | Example | Authority rule |
|---|---|---|---|
| `DECLARED` | A personal fact or preference deliberately stated by the user | employment salary, Goal | User-governed; never overwritten silently |
| `OBSERVED` | A governed event or fact seen in financial data | transaction, portfolio snapshot | Preserve source, scope, date, and completeness |
| `DERIVED` | Deterministic output from governed inputs | savings rate, allocation weight | Backend engine/query authority |
| `EXTERNAL_OBSERVATION` | Current or historical third-party observation | quote, observed SELIC | Source, observation/retrieval time, and freshness required |
| `EXTERNAL_EXPECTATION` | Third-party forecast or forward expectation | Focus inflation expectation, analyst estimate | Label provider, publication date, horizon, and expectation semantics |
| `ASSUMPTION` | Explicit premise used by a scenario | expected return, withdrawal rate | Reviewable and scoped to the analysis; never presented as fact |
| `USER_OVERRIDE` | User-selected replacement for a reference or premise | chosen inflation for one run | Preserve both offered reference and chosen value |

There is **no global precedence rule** such as observed over declared over
external. Each feature selects the semantically correct class. Employment
salary can be declared, recent cash income can be an observed candidate,
inflation can be an external expectation, and expected portfolio return remains
an assumption.

## Smart value and provenance policy

If FINANALYTICS already knows an eligible, semantically correct value, the
product should not ask the user to type it again. The value must still disclose:

- where it came from;
- when it was observed, declared, calculated, or retrieved;
- what it represents and its scope;
- freshness/completeness when applicable;
- whether and how it may be overridden.

An auto-filled fact, a reference suggestion, and a default assumption are three
different UX and data concepts. They must not share an indistinguishable
presentation or API meaning. Empty form entry is the fallback when no legitimate
fact/reference exists or when the value is intentionally an assumption.

## External Context architecture

```text
Provider
  -> Adapter
  -> Normalization and semantic classification
  -> Cache or governed observation
  -> Freshness, completeness, and status
  -> Reference Context
  -> Feature, deterministic tool, or approved AI tool
```

Individual pages must not create provider-specific truth paths. External
observations and expectations remain external through API and UI. A quote,
rate, forecast, or analyst estimate never silently replaces a governed internal
fact such as an imported portfolio snapshot.

Every external context record must be able to carry the smallest relevant set
of provider/source, semantic class, value and unit/currency, scope/horizon,
observed/published/retrieved time, freshness/status, and completeness.

R3-B locks the detailed model in `EXTERNAL_CONTEXT_CONTRACT.md` and the
allowlisted BCB/SGS catalog in `EXTERNAL_SERIES_REGISTRY.md` under accepted
ADR-029. The contract is `APPROVED / LOCKED`, while implementation remains not
started; it adds no current runtime data authority or behavior. The contract
separates economic reference time from committed local knowledge time so
historical `as_of` queries cannot use observations learned later. It also
separates operational refresh age, economic freshness, acquisition health, and
availability.

The locked SQLite observation-store contract represents normalized values as
canonical fixed-scale `TEXT`, validated and converted explicitly to Python
`Decimal`. The registry owns each scale; provider unit and declared precision
remain separate metadata. This preserves exact digits without relying on
SQLite `NUMERIC` affinity. Because text collation is not numeric ordering, R3
repositories may not use SQL value ordering, range predicates, casts,
aggregates, or arithmetic as financial authority. Knowledge-event identity is
separate from content identity, preserving a true `A -> B -> A` history while
deduplicating only consecutive identical retransmissions.

## Profile and observed income boundary

Profile owns nullable `declared_monthly_gross_income`: a positive, cent-scale
BRL `Decimal` with `GROSS`/`MONTHLY` meaning and declaration timestamps. It is
`DECLARED`, editable, and never silently overwritten by transactions.

Transactions may produce `OBSERVED` recurring-income candidates. R2 locks a
versioned exact-signature detector over eligible governed incoming rows, using
at least three distinct calendar months inside a six-month evidence window.
Multiple occurrences in one month count once; no amount-similarity threshold or
numeric confidence score is authoritative. Candidates require explicit
confirm/reject decisions and remain distinct from Profile and Health aggregates.

Candidate lists must be computed from current governed evidence; user decisions
must be persisted separately. Because the active ledger has no per-row user ownership,
R2 must fail closed unless the authenticated user matches the exact-single-user
local invariant. Feature-specific composition exposes the minimum approved
context and preserves source, meaning, scope, dates/freshness, and override
semantics. `SMART_FINANCIAL_CONTEXT_CONTRACT.md` is authoritative for the exact
contract.

## Legacy four-bucket framing

The original four-bucket summary below remains useful as a broad grouping but
is superseded by the seven-class taxonomy above wherever precision matters.

The system enforces strict separation between:
- **USER GOVERNED DATA** — entered or confirmed by the user
- **EXTERNAL DATA** — retrieved from external services
- **DETERMINISTIC CALCULATIONS** — computed by the backend from verified inputs
- **AI INTERPRETATION** — generated by LLM, never authoritative

The LLM is **READ-ONLY** with respect to financial truth.

---

## Current source inventory [VERIFIED]

| Domain | Data | Source of Truth | Type | Persistent? | External? | AI Can Modify? |
|--------|------|-----------------|------|-------------|-----------|----------------|
| Identity | Users | Database (users table) | User Governed | YES | NO | NO |
| Identity | Accounts | Database (accounts) | User Governed | YES | NO | NO |
| Identity | Institutions | Database (institutions, seeded) | System | YES | NO | NO |
| Cashflow | Transactions | Database (transactions — IMMUTABLE) | User Governed | YES | NO | NO |
| Cashflow | Transaction Category | database (corrections table, append-only) | User Governed | YES | NO | **FEEDBACK ONLY** |
| Cashflow | Merchants | Database (merchants) | Derived (auto-normalized) | YES | NO | NO |
| Cashflow | Categories | Database (categories, hierarchical) | System + User | YES | NO | NO |
| Investments | Asset Catalog | Database (assets) | System + MyProfit import | YES | NO | NO |
| Investments | Position Quantity | Database (position_snapshots from MyProfit) | External → Governed | YES | YES (MyProfit) | NO |
| Investments | Average Price | Database (position_snapshots.avg_price) | External → Governed | YES | YES (MyProfit) | NO |
| Investments | Portfolio History | Database (portfolio_snapshots from MyProfit) | External → Governed | YES | YES (MyProfit) | NO |
| Investments | Dividends/Income | Database (income_events from MyProfit) | External → Governed | YES | YES (MyProfit) | NO |
| Market | Current Price | yfinance (in-memory cache, 15 min TTL) | External | CACHE ONLY | YES | NO |
| Market | Price History | yfinance (in-memory cache, 60 min TTL) | External | CACHE ONLY | YES | NO |
| Market | FX Rate (USD/BRL) | yfinance BRL=X (1hr cache) | External | CACHE ONLY | YES | NO |
| Market | Fundamentals | yfinance .info (24hr cache) | External | CACHE ONLY | YES | NO |
| Market | IBOV/CDI/IPCA benchmarks | portfolio_snapshots (from MyProfit) | External → Governed | YES | YES (MyProfit) | NO |
| Goals | Goal definitions | Database (goals) | User Governed | YES | NO | NO |
| Goals | Goal progress | Calculated (target_amount vs current_amount) | Deterministic Calc | NO (runtime) | NO | NO |
| Goals | Goal projections | Calculated (contribution + return assumptions) | Deterministic Calc | NO (runtime) | NO | NO |
| AI | Classification rules | Database (classification_rules) | User Governed + System | YES | NO | FEEDBACK ONLY |
| AI | Prompt versions | Database (ai_prompt_versions — IMMUTABLE) | System | YES | NO | NO |
| AI | Historical AI run-log schema | Legacy SQL `ai_runs` scaffolding; not an active R4 sink | Scaffolding only | NOT ACTIVE / NOT AUTHORIZED FOR R4 | NO | NO |
| AI | Insights | Database (ai_insights — future) | AI Generated | YES (future) | NO | **READ DISPLAY** |
| External | News articles | External APIs (future) | External | OPTIONAL | YES | SUMMARIZE ONLY |
| External | Analyst consensus | External APIs (future) | External | OPTIONAL | YES | SUMMARIZE ONLY |
| Retirement | Real FIRE target | Explicit spending + explicit assumed withdrawal rate | Deterministic Calc | NO (transient) | NO | EXPLAIN ONLY |
| Retirement | FI date projection | FIRE target + certified Planning solver | Deterministic Calc | NO (transient) | NO | EXPLAIN ONLY |

R4-C adds only a minimized logical audit/telemetry envelope and volatile
in-memory test sinks. It does not reuse or modify `ai_runs`. Durable audit
persistence, schema choice, definitive retention, access, deletion, and
sampling remain separately gated.

---

## Data Authority Rules

### USER GOVERNED DATA (never overwritten by system)
- Transaction ledger (immutable, append-only)
- Category corrections (append-only event log)
- Account definitions
- Goals (user creates/edits)
- is_manual=1 positions (protected from MyProfit overwrite)

### EXTERNAL DATA (always labeled and never silently internalized)
- yfinance quotes and history
- yfinance fundamentals
- MyProfit imported positions and returns
- Pierre Finance imported transactions
- Future: news, analyst consensus, BCB macro data

### DETERMINISTIC CALCULATIONS (authoritative only when contracted)
- Financial Health cashflow, savings rate, category metrics, anomaly rules, and
  closed-month trends are certified under their accepted contracts.
- Planning projection, target achievement, required contribution, Goal
  planning, and scenario comparison are certified under ADRs 019–024.
- FIRE summary and Planning composition are certified under ADR-025.
- Goal progress is a deterministic presentation of user-governed Goal values.
- Current Investments allocation, yield, performance-like, score, and browser
  calculations are **not** certified Portfolio Intelligence authority.
- Provider-reported returns/benchmarks remain external reported facts, not a
  locally certified performance engine.
- Portfolio allocation/concentration becomes authoritative only after 10.5-B
  contracts one valuation basis, temporal alignment, completeness, Decimal
  precision, and ownership. The resumed [position valuation contract](PORTFOLIO_POSITION_VALUATION_CONTRACT.md)
  records the evidence and approval still required for MyProfit promotion.
- Watchlist entries are owner-declared monitoring interests in the listed
  exchange symbol namespace. They provide no position or valuation evidence.

### AI INTERPRETATION (never authoritative, always labeled)

TSK-R6-AI-PLANNING-02 extends this boundary only for the gated development UI:
typed manual USER_PROVIDED_SCENARIO premises remain ASSUMPTION under
`planning.manual.inputs`; the unchanged Engine's projection is DERIVED under
`planning.forward-projection`. The backend captures that result once and issues
an expiring user-bound opaque reference, preserving original premises and minimal
provenance in memory. Browser edits cannot become certified input to explanation:
the endpoint accepts only the reference and an explicit action. It never accepts
returned projection JSON or reads Goal/portfolio/ledger facts for this demo.
The existing deterministic factual gate and durable final audit precede publication.
HTTP/UI details and future real-data gates remain owned by `AI_AND_LLM.md`.

TSK-R6-AI-PLANNING-01 adds a fake-only internal explanation of an existing
Planning projection, via `PlanningScenarioCertification` and
`ExplainCertifiedPlanningScenario`. The bridge calls the unchanged ADR-020
Engine on typed synthetic inputs once and issues an opaque, principal-bound
receipt; frontend JSON is never certification evidence. Its minimized snapshot
preserves exact Decimal strings, dates/periods, rules, completeness and source
references. Synthetic inputs remain assumptions and the projection remains
DERIVED conditional output. No existing Goal/portfolio/ledger reader is invoked
or implicitly certified by this synthetic-only boundary.

Closed Portuguese output is compared in full against that receipt, including
numbers in prose, assumptions and sources, before the durable final audit.
Incomplete context produces an insufficiency message without invented values.
The explanation adds no financial truth, result, rate or conversion. Consent,
demo, scope of VALIDATED and future operational gates are owned by
[AI_AND_LLM.md](AI_AND_LLM.md#tsk-r6-ai-planning-01--certified-planning-explanation).

- "Your spending pattern suggests..."
- "The portfolio movement may be explained by..."
- "Current market conditions relevant to your holdings include..."
- "Based on your goals and current trajectory..."

---

## Financial Health Data Semantics (Lote 10.2)

### 1. Data Authority
* **RAW Data**: As brought by `TransactionRepository.upsert()`. `amount` is stored exactly as received.
* **Governance State**: Regulated via `governance_status` and `economic_classification`.
* **CLASSIFIED**: Only transactions with `governance_status = 'CLASSIFIED'` are considered certified financial facts.
* **PENDING**: Transactions yet to be classified. Excluded from all financial health aggregations (except for a possible warning count).
* **ENTRADA**: Governed transactions classified as Income. Included in Total Income (`sum(abs(amount))`).
* **SAIDA**: Governed transactions classified as Expense. Included in Total Expenses (`sum(abs(amount))`).
* **IGNORAR**: Ignored transactions. Strictly excluded from all cashflow and anomaly metrics.
* **Transaction Date**: The authoritative period is the RAW API date (`transactions.date`), NOT the `governed_at` timestamp.
* **Amount Semantics**: Always calculated as `abs(amount)` to prevent signal collision (e.g., negative expense).
* **Consolidated Account Scope**: Financial Health aggregates all eligible governed transactions across accounts and providers in the local single-tenant database. It does not filter by `account_provider`, `account_external_id`, or account identifier in this phase (ADR-017).
* **Live Health Outputs**: Financial Health is read-only and calculated from the current `CLASSIFIED` ledger at request time. A legitimate later governance decision changes future Health responses automatically; no snapshot, reimport, migration, rebuild, or cache invalidation is required.
* **Certified Read Layer**: `HealthFinancialQuery` is the single source of truth for downstream Financial Health services.

### 2. Temporal Semantics
* **Closed Month**: A fully completed calendar month (e.g., September is closed on October 1st).
* **Current/In-Progress Month**: The ongoing calendar month. Aggregations here represent a partial *run-rate*.
* **Baseline Period**: The historical closed months used for comparison. The operational baseline currently uses the three continuous closed months immediately preceding the analysed month; the current month is *never* part of the baseline. The horizon may evolve in a future phase without changing the data contract.
* **Minimum Historical Data**: The minimum occurrences required by future historical and anomaly metrics remain part of their own phase contracts; it does not change the operational three-month baseline defined here.
* **Boundary Behavior**: A query for "2026-09" uses the half-open interval `[2026-09-01 00:00:00, 2026-10-01 00:00:00)`.

### 3. Consolidated Scope and Governed-Ledger Snapshot
* **Scope:** Financial Health represents the consolidated financial health of the local single-tenant database. All governed, eligible transactions from all accounts/providers participate; Health does not isolate results by account in this phase.
* **Read-only audit at 2026-09-14:** `transactions` contains 1,420 rows: 1,420 `CLASSIFIED`, 0 `PENDING`; economic decisions are 341 `ENTRADA`, 898 `SAIDA`, and 181 `IGNORAR`. There are no null/unknown governance or economic-classification values and no null transaction dates.
* **Coverage:** all 17 calendar months from `2025-05` through the current partial month `2026-09` exist consecutively. As of the audit date, `2025-05` through `2026-08` are 16 continuous closed months; `2026-09` is partial. Every listed month has eligible income/expense records as well as ignored records; no month is represented only by `IGNORAR`.
* **Snapshot warning:** these are live governed-ledger facts, not hardcoded product fixtures. Later legitimate governance or imports may change counts and totals.

| Month | Classified | Eligible | ENTRADA | SAIDA | IGNORAR | Income | Expense |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2025-05 | 9 | 6 | 4 | 2 | 3 | 8460.46 | 68.69 |
| 2025-06 | 86 | 77 | 19 | 58 | 9 | 8633.87 | 7075.05 |
| 2025-07 | 81 | 72 | 17 | 55 | 9 | 8119.11 | 7303.70 |
| 2025-08 | 83 | 71 | 19 | 52 | 12 | 4788.71 | 15298.98 |
| 2025-09 | 99 | 83 | 29 | 54 | 16 | 41102.19 | 44847.55 |
| 2025-10 | 99 | 80 | 17 | 63 | 19 | 9011.12 | 18445.81 |
| 2025-11 | 87 | 77 | 25 | 52 | 10 | 14706.14 | 7083.08 |
| 2025-12 | 117 | 95 | 30 | 65 | 22 | 34112.43 | 16576.82 |
| 2026-01 | 90 | 84 | 21 | 63 | 6 | 4214.36 | 8927.62 |
| 2026-02 | 85 | 76 | 24 | 52 | 9 | 11639.63 | 10970.99 |
| 2026-03 | 94 | 87 | 26 | 61 | 7 | 17041.07 | 10775.48 |
| 2026-04 | 80 | 67 | 16 | 51 | 13 | 13600.70 | 5883.16 |
| 2026-05 | 75 | 66 | 21 | 45 | 9 | 17581.17 | 7400.02 |
| 2026-06 | 102 | 83 | 22 | 61 | 19 | 8259.28 | 4565.53 |
| 2026-07 | 89 | 85 | 21 | 64 | 4 | 12518.77 | 5864.62 |
| 2026-08 | 89 | 82 | 22 | 60 | 7 | 13045.54 | 11166.78 |
| 2026-09 | 55 | 48 | 8 | 40 | 7 | 3661.44 | 4661.10 |

### 4. Cashflow Metrics Contract (10.2.2)
* **Totals:** `total_income` and `total_expense` are the certified values supplied by `HealthFinancialQuery`.
* **Net cashflow and savings:** `net_cashflow = total_income - total_expense`; `savings_amount = net_cashflow`.
* **Savings rate:** `savings_rate = savings_amount / total_income`. When `total_income == 0`, the rate is `None` rather than an artificial zero.
* **Monthly averages:** income, expense, and monthly net cashflow are averaged only over supplied monthly totals. An empty collection yields `None` averages; missing months are never synthesized.
* **Precision:** `transactions.amount` is `NUMERIC(12,2)`. SQLite returns `SUM(ABS(amount))` as a binary `float`; `HealthFinancialQuery` therefore normalizes monetary aggregates once at its read boundary to `Decimal` quantized to `0.01`. Downstream calculations use those certified `Decimal` values without premature rounding. Savings rate remains an analytical `Decimal` fraction (`0.4` represents 40%) and is not quantized to cents.
* **Trend:** the deterministic month-over-month contract is locked by ADR-018, implemented by `FinancialTrendService` in 10.2.10-B, and independently validated on 2026-09-15 against the read-only certified SQLite ledger with a separate Python `Decimal` oracle.

---

### 5. Historical Financial Metrics Contract (10.2.3)
* **Input and authority:** `HistoricalFinancialMetricsService` receives only certified monthly totals supplied by `HealthFinancialQuery`; it does not access transactions, SQLite, RAW, or SQLAlchemy.
* **Series:** each `MonthlyFinancialMetricsDTO` uses the existing `YYYY-MM` `reference_month` convention and contains certified income, expense, net cashflow, savings amount, and savings rate. Records are returned in chronological ascending order.
* **Gaps and zeros:** only supplied months appear. Missing months remain absent and are never synthesized; an explicitly supplied zero-income/zero-expense month remains a real record. Empty input returns an empty series.
* **Duplicates:** duplicate `reference_month` input is rejected with `ValueError`; monthly input is expected to be pre-consolidated by the read layer.
* **Closed/current selection:** this layer does not infer baseline membership or complete current partial months. The caller selects the supplied months; the closed-month baseline remains separate.
* **Trend boundary:** ADR-018 supersedes the prior absence of a month-over-month contract. `FinancialTrendService` now compares only the exact required closed months without filling or skipping gaps. Rolling averages remain outside the locked acceptance contract.

---

### 6. Category Expense Intelligence Contract (10.2.4)
* **Input and authority:** `CategoryExpenseIntelligenceService` receives only pre-consolidated, certified category totals from `HealthFinancialQuery.get_category_expenses`. It does not access transactions, SQLite, RAW, Pierre, or SQLAlchemy.
* **Metrics:** `total_expense` is the exact sum of supplied `expense_total` values. Each category has `share_of_expenses = expense_total / total_expense`, or `None` when the supplied total is zero. Monetary values remain cent-scale `Decimal`; shares remain analytical `Decimal`.
* **Ranking:** output is sorted by expense descending and, for equal values, lexicographically by the received category label. Ranks are sequential. The first item is `top_category`; empty input has no top category.
* **Labels and duplicates:** labels are preserved exactly as received, including the repository fallback `Uncategorized`; no aliases, encoding fixes, or semantic grouping occur. Duplicate category input is rejected with `ValueError` because the read layer must already consolidate it.
* **Scope boundary:** ADR-018 exact month-over-month category trends are implemented in 10.2.10-B. Additional concentration measures, rolling history, normalization, and aliases remain outside this contract; anomalies remain governed independently by ADR-015.

---

### 7. Spending Anomaly Contract (10.2.5, ADR-015)
* **Global baseline:** the target month is evaluated only with its three immediately preceding continuous closed months. The target month is excluded; gaps are not synthesized. If those three months do not exist, the global state is `INSUFFICIENT_BASELINE` and no anomalies are produced.
* **Category presence:** a category is present in a month only when a certified record exists. Absence is not zero. An explicit `Decimal('0.00')` record is present, including for history counting and the arithmetic mean.
* **SPIKE eligibility and reference:** a current category needs presence in at least two of the three baseline months. Its `baseline_reference` is the arithmetic mean of certified values from months where it is present; absent months are not inserted as zero. The reference must be `>= Decimal('50.00')`.
* **SPIKE rule:** `SPIKE` when `current_expense > baseline_reference * Decimal('1.5')`. Equality at exactly 1.5x is `NORMAL`. A one-of-three history is `INSUFFICIENT_HISTORY`; an eligible category below the floor is `BELOW_BASELINE_FLOOR`.
* **NEW_EXPENSE rule:** a current category absent in all three baseline months is `NEW_EXPENSE` when `current_expense >= Decimal('100.00')`; otherwise it is `NEW_EXPENSE_BELOW_THRESHOLD`. An explicit historical zero prevents NEW_EXPENSE because the category is present.
* **States and anomalies:** valid states are `NORMAL`, `SPIKE`, `NEW_EXPENSE`, `INSUFFICIENT_HISTORY`, `BELOW_BASELINE_FLOOR`, `NEW_EXPENSE_BELOW_THRESHOLD`, and global `INSUFFICIENT_BASELINE`. Only `SPIKE` and `NEW_EXPENSE` belong in an anomalies collection.
* **Precision and matching:** money and thresholds use `Decimal`; ratio is unrounded analytical `Decimal` when baseline is positive, otherwise `None`. Categories match by the exact certified string: no trim, case, accent, encoding, alias, or semantic normalization occurs.
* **Explainability:** every future evaluation must retain category, state, current expense, historical values, baseline months used, baseline reference, ratio, ratio threshold, baseline floor, and NEW_EXPENSE threshold when applicable. No severity or AI narrative is part of the contract.

### 8. Financial Trend and Acceptance Boundary (10.2.10-A, ADR-018)
* **Authority:** ADR-018 is the complete executable contract. This document records only its data-boundary consequences.
* **Closed-month comparisons:** global and category trends compare two consecutive closed calendar months. A current partial requested month resolves to the latest closed target month; unavailable or non-consecutive data yields `INSUFFICIENT_DATA`. Gaps are never synthesized or skipped.
* **Facts:** global trends cover income, expense, net cashflow, and savings rate. Category trends preserve exact label identity, explicit-zero presence, and absence semantics. All values and deltas remain `Decimal`.
* **Savings semantics:** `savings_amount` is realized surplus/deficit and is not sustainable contribution capacity or investment capacity. Those capacities are deferred to Planning and Portfolio Intelligence.
* **Stability readiness:** the 16 continuous closed months make a simple deterministic stability-facts contract feasible, but no formula or composite score is approved yet.
* **Implemented boundary:** `FinancialTrendService` accepts already-certified monthly financial metrics and monthly category totals. It has no transaction, SQLite, RAW, Pierre, API, or UI access. Caller-supplied current-month identity keeps partial-month resolution deterministic and testable.
* **Category ordering:** target-present categories are emitted by current expense descending with lexical tie-break; disappeared categories follow, ordered by previous expense descending with lexical tie-break. Ordering is technical and creates no new rank or pressure score.
* **Exposure boundary:** 10.2.10-C implements authenticated read-only API/UI exposure of the validated facts. The endpoint serializes `Decimal` as JSON strings/null, passes the API-boundary current month explicitly to the engine, and never recalculates trend arithmetic. The UI labels closed-period context and formats savings-rate absolute deltas as percentage points only for presentation.
* **Deferred:** stability remains `NOT IMPLEMENTED — CONTRACT PENDING`.

---

## Planning Data Boundary (10.3.1–10.3.6 VALIDATED; 10.3.7-A DEFERRED — INSUFFICIENT CONTRACT / DATA)

Planning will not create a second financial truth. Its inputs must retain source, scope, reference/as-of date, and Decimal precision.

| Planning Input | Source | Authority | Approved Use | Not Approved |
|---|---|---|---|---|
| Goal target/date/type/status | `goals` | User governed | Goal-specific planning facts | Duplicating Goal ownership in Planning |
| `GOAL_CURRENT_AMOUNT` | `goals.current_amount` | User governed | Explicit goal-specific initial-wealth origin | Treating it automatically as total wealth or adding it to another origin |
| `INVESTMENT_PORTFOLIO_SNAPSHOT` | Selected `portfolio_snapshots.patrimonio` | External → governed (MyProfit) | Explicit investment-wealth origin with account/scope/as-of provenance | Calling it consolidated net worth or summing positions again |
| `USER_PROVIDED_SCENARIO` | Explicit Planning request | User assumption | Explicit scenario initial-wealth origin | Presenting it as observed/certified wealth |
| Realized surplus/deficit | `HistoricalFinancialMetricsService` over certified Health facts | Deterministic historical fact | Context and future capacity-contract input | Equating it to sustainable contribution capacity |
| Goal planned contribution | `goals.monthly_contribution` | User governed | `goal_planned_monthly_contribution` only | Treating it as the scenario contribution without explicit user selection/copy |
| Scenario contribution | Explicit Planning request | User assumption | Non-negative `scenario_monthly_contribution` | Deriving it from Goal or Health automatically |
| Return rate | Explicit Planning request | Scenario assumption | Finite effective annual Decimal `> -1` | Inferring future return from portfolio history or market data |
| Inflation rate | Explicit Planning request | Scenario assumption | Finite effective annual Decimal `> -1`, only in the approved nominal-to-real mode | Treating historical IPCA as a future forecast or double-adjusting a real return |
| Target value basis | Explicit Planning request | User assumption | `NOMINAL` or `REAL` basis required for Goal Planning | Inferring basis from the existing Goal row |
| Portfolio history/benchmarks | `portfolio_snapshots` | External → governed historical fact | Context and independent reconciliation | Automatic projection assumptions |
| Dividends | `income_events` | External → governed historical fact | Historical context | Guaranteed future income or FIRE result |

### Required Read Boundary

- Existing Goals and Investments HTTP responses are not internal Planning data sources. `PlanningGoalReadQuery` and `PlanningPortfolioReadQuery` read their approved persisted sources directly and return typed immutable facts.
- Goal persistence uses SQL `Numeric`, while the current public Goal entity/repository/DTO path converts money to `float`. `PlanningGoalReadQuery` bypasses that path, filters by `goal_id + user_id`, and preserves `target_amount`, nullable `current_amount`, and nullable `goal_planned_monthly_contribution` as `Decimal`. The public Goals flow remains unchanged.
- The validated 10.3.1 `PlanningPortfolioReadQuery` requires an explicit `portfolio_snapshots.account_id` and returns the greatest canonical `reference_month` for only that account. The composite primary key `(account_id, reference_month)` prevents temporal duplicates, so no tie-break is required. It reads `patrimonio` directly as `Decimal` and does not query positions or asset valuations.
- ADR-023 locks the authenticated orchestration without pretending that this logical scope is a Pierre/Core account. B1 enforces the formal single-user/single-tenant invariant, exactly one MyProfit snapshot scope, successful `MYPROFIT_EVOLUCAO` run ownership against `current_user`, strict monthly buckets, and latest-eligible-as-of Decimal fact resolution. B2 exposes only the source discriminant through all five authenticated Planning endpoints; zero, multiple, inconsistent, or no eligible as-of scopes map to safe `422` outcomes.
- MyProfit Evolução supplies only `Data = Mmm-YYYY`; `reference_month` is therefore a monthly evolution bucket, not a guaranteed month-end timestamp. Closed months may contain final monthly values, while the current month may be month-to-date. A live September row persisted before month-end proves the latter is supported by the source.
- Snapshot selection is `LATEST ELIGIBLE AS OF`: greatest `reference_month` not after the scenario's as-of month, with the current row version's `updated_at` not after `as_of_date`. `updated_at` is assigned during INSERT/UPSERT and means snapshot-version update/import time, not financial observation time; it must not populate `PlanningFactAsOf.observed_at`. The predicate remains a conservative availability barrier against look-ahead. Reproducible historical as-of is unsupported because mutable UPSERT history retains neither prior versions nor a source observation timestamp; future-only or later-updated rows are never used silently.
- `PlanningHealthReadAdapter` calls `HealthFinancialQuery.get_monthly_totals` and `HistoricalFinancialMetricsService.build`. It does not access `Transaction`, duplicate Health SQL, synthesize gaps, or reinterpret `savings_amount`.
- `PortfolioSnapshotModel.patrimonio` represents the investment portfolio imported from MyProfit. It is not proven to be consolidated net worth across cash accounts, liabilities, real estate, non-imported accounts, or all asset sources; future API/UI must not label it `net worth`.
- Exactly one initial-wealth origin participates in a calculation. Planning never sums Goal progress, portfolio snapshots, position valuations, or user-provided scenario wealth automatically.
- Every input/result retains origin, scope/account where applicable, reference/as-of date, source/update timestamp when available, and Decimal precision. No silent fallback is approved.
- Portfolio source currency is constrained to the application's current single BRL context. The snapshot has no currency column, so no FX conversion, mixed-currency aggregation, or multi-currency claim is permitted; a change in that deployment assumption requires a new currency-aware contract.
- Health trends, categories, and anomalies can provide factual context but are not default numerical projection inputs.
- `realized_savings_amount`, `goal_planned_monthly_contribution`, `scenario_monthly_contribution`, and `sustainable_monthly_contribution_capacity` are distinct. No automatic conversion is permitted; sustainable capacity remains uncontracted and deferred to 10.3.7.
- Portfolio return history, CDI, IPCA, IBOV, dividend history, and Health trends are context only and never automatic future assumptions.

### FIRE data boundary (ADR-025)

FIRE v1 is a transient deterministic consumer of the existing Planning boundary. It creates no new observed financial truth.

| FIRE concept | Authority | Locked use | Prohibited interpretation |
|---|---|---|---|
| `eligible_investment_wealth` | Exactly one Planning initial-wealth fact | `INVESTMENT_PORTFOLIO_SNAPSHOT` through ADR-023, or explicit `USER_PROVIDED_SCENARIO` | Net worth, automatic source sum, or fallback |
| `monthly_retirement_spending` | Explicit request assumption | Positive cent-scale real spending in current purchasing power | Current Health expense, budget, or historical average |
| `assumed_annual_withdrawal_rate` | Explicit request assumption | Finite annual Decimal fraction strictly between zero and one | Safe/guaranteed rate or silent 4% default |
| `fire_target` | FIRE deterministic calculation | Annual spending divided by assumed rate, rounded up to cents with `ROUND_CEILING` | User-entered Goal target or nominal future target |
| Projection return | Explicit request assumption | Existing Planning `expected_return_rate`; real, or nominal with explicit inflation | CDI, SELIC, portfolio return, or dividend forecast |
| Future contribution | Explicit request assumption | Existing Planning `scenario_monthly_contribution` in `PROJECTED_DATE` | Health savings, salary, Goal contribution, or sustainable capacity |
| Projected date | Planning `TargetAchievementSolver` | Canonical real FIRE target passed unchanged | FIRE-owned projection/crossing math |
| Required contribution | Planning `RequiredContributionSolver` | Canonical real FIRE target and explicit desired date | FIRE-owned inverse solver |

`GOAL_CURRENT_AMOUNT` is not an eligible FIRE v1 wealth source. Financial Health, dividends, external retirement income, emergency-reserve adjustments, and macro history supply no automatic FIRE input. The canonical FIRE target and all solver outputs remain derived facts under explicit assumptions; they are not observed facts or guarantees.

FIRE output basis is always `REAL`. `REAL → REAL` uses no inflation. `NOMINAL → REAL` requires explicit inflation and delegates the one Fisher conversion to Planning. No other nominal/real path is exposed by FIRE v1.

### Post-10.3 UX boundary (ADR-024)

- Brazilian money and percentage controls are lexical adapters over the existing exact request contract. Display text and editable strings are separate from canonical `DecimalString` truth; cards/text never pass financial values through binary floating point.
- A percentage field expresses percentage points to the user (`8,5%`) and shifts the exact text two decimal places for the API (`0.085`). This is representation conversion, not a return calculation.
- Today and the manual-source observation timestamp may be captured at submit as explicit temporal context. They are not financial assumptions and are always materialized in the request.
- `NOMINAL → NOMINAL` may be the visible standard interpretation; expected return, inflation, contribution, target, horizon, source, and comparison reference remain explicit and are never inferred from historical data.
- Shared Scenario Comparison controls only de-duplicate values the domain already requires to be compatible. Initial source, contribution, return type/rate, conditional inflation, label, and archetype remain scenario-specific.
- MyProfit preview and assumption references require separate certified backend contracts. Existing benchmark fields and future macro data cannot bypass this boundary.

### Sustainable-capacity evidence audit (TSK-10.3.7-A)

The current certified Health boundary can provide monthly `Decimal` income, expense, net cashflow/realized savings, savings rate, reference month, gaps, category totals, anomaly evaluations, and closed-month trends. A read-only reconciliation on 2026-09-19 returned 17 consecutive monthly facts from `2025-05` through partial `2026-09`; the 16 closed months contained 12 surpluses and 4 deficits. These counts describe available evidence only and do not establish a lookback or minimum-history contract.

No certified Planning input states future debts or obligation schedules, annual/seasonal expenses, future taxes, required cash buffer/emergency reserve, dependents, future income continuity or salary changes, planned acquisitions, commitments outside the imported ledger, or personal risk tolerance. Raw transaction installment metadata is not a certified forward schedule. Health currently aggregates its approved transaction population without a sustainable-capacity currency-normalization contract; the current ledger contains both BRL and USD rows. Therefore no mean, median, percentile, minimum, haircut, deficit exclusion, anomaly exclusion, or clamp-to-zero may be inferred. `0.00` and unavailable evidence remain distinct.

The 10.3.7-A decision is `DEFERRED — INSUFFICIENT CONTRACT / DATA`. Planning continues to use explicit `scenario_monthly_contribution`; Goal planned contribution and Required Contribution remain separate. This deferral does not block a 10.3.8 API/persistence contract audit over already certified transient engines, but does not approve scenario persistence.

### Planning API source boundary (TSK-10.3.8-A)

`10.3.8-B` implements the common API boundary: strict string-to-`Decimal` parsing that preserves declared scale, explicit date/date-time parsing, canonical Planning enums, a supported-source selector, and pure request-to-domain/response mapping. Its user-provided mapper uses `planning_request` only as internal provenance and never exposes that internal table label. `10.3.8-C` implements the first three transient authenticated operations — Forward Projection, Target Achievement, and Required Contribution — over that boundary. For `GOAL_CURRENT_AMOUNT`, the server uses the owned Decimal Planning reader. B2 adds the source-only `INVESTMENT_PORTFOLIO_SNAPSHOT` discriminant and dispatches it exclusively to B1; public provenance keeps monthly `reference_month` and technical `updated_at`, while `observed_at` remains null.

`10.3.8-C` is independently validated: the HTTP boundary delegates only to the certified engine selected by each capability, preserves the complete certified result and Decimal representations, returns valid solver outcomes as data rather than transport failures, and makes no new financial source of truth. The API neither writes nor stores a calculation, converts target basis, selects a fallback source, infers assumptions, or exposes Scenario Comparison or Sustainable Capacity.

`10.3.8-D` implements the owned Goal Planning route. Its path Goal is loaded server-side through `PlanningGoalReadQuery`; neither Goal facts nor lifecycle/type/target/deadline fields are client input. `GoalPlanningService` remains the sole authority for lifecycle/type applicability: the router asks its pure applicability preflight before consuming the selected projection source, without reproducing Goal status/type rules. A structurally valid non-projectable Goal returns `NOT_APPLICABLE` without resolving a null Goal current amount; an ACTIVE eligible Goal requiring that selected fact receives `422` when it is unavailable. No zero, placeholder wealth, or fallback source is created. The route is read-only and does not expose Scenario Comparison or Sustainable Capacity.

The authenticated transient API is a boundary over certified Planning engines, not a new source of financial truth. Public requests never deserialize an arbitrary client-authored `InitialWealthFact`. They select one supported origin through a discriminated request:

- `USER_PROVIDED_SCENARIO`: the caller supplies the Decimal-string amount and explicit provenance timestamp; the server labels it user-provided and never certified Goal/portfolio wealth.
- `GOAL_CURRENT_AMOUNT`: the caller identifies an owned Goal, or uses the Goal Planning path ID; the server reads `goals.current_amount` through `PlanningGoalReadQuery(goal_id, current_user.id)` and constructs the fact/provenance. Client amount and provenance fields are forbidden for this origin.
- `INVESTMENT_PORTFOLIO_SNAPSHOT`: 10.3.8 correctly withheld this source while the external snapshot `account_id` had no certified authorization relation to the authenticated user. B1 and B2 now enforce ADR-023's guarded single-user/single-tenant resolver for every authenticated Planning endpoint. B3 exposes only that source choice in the Planning UI: no amount, account, run, temporal, provenance, currency, scope, preview, or Investments lookup originates in the browser. Deployment being local or currently single-user is not, by itself, ownership proof.

The server never sums or falls back between origins. A selected Goal with null current amount remains unavailable and is not converted to zero. Response provenance exposes source, scope, temporal anchor, source type, and relevant Goal/account/reference/run/timestamp identifiers while omitting internal table names. Monetary values and rates cross JSON as exact decimal strings; dates use ISO date form and provenance timestamps use ISO date-time form. API mappers copy certified results and never recalculate money, rates, crossings, deltas, or calendar periods.

All calculation requests remain transient and read-only. Scenario persistence is `DEFERRED — TRANSIENT API FIRST`: there is no approved frozen-versus-live source policy, staleness/refresh behavior, owner-scoped lifecycle, versioning, expiration, deletion, Goal relationship, or schema. `goals.assumptions_json` is not a Planning truth source or scenario store.

### Approved Deterministic Lineage

```text
Certified Wealth + Certified Health Facts + User-Governed Goals
                              + Explicit User Assumptions
                                      ↓
                         Decimal Planning Inputs
                                      ↓
                    Deterministic Planning Engines
                                      ↓
               Results + assumptions + provenance/as-of
                                      ↓
                              API → UI
                                      ↓
                    Future LLM interpretation only
```

The validated 10.3.1 typed Decimal read foundation and independently validated 10.3.2 immutable assumptions boundary feed the independently validated 10.3.3 Forward Projection Engine. The engine accepts exactly one explicit `InitialWealthFact`, preserves its complete provenance, applies the approved nominal/real transformation once, derives a compound-equivalent monthly rate under magnitude-derived local Decimal precision, and returns an immutable monthly cent-scale timeline and summary. V2 numerical revalidation proved exact money equality against an independent 800-digit oracle across the original blocker and large cross-mode cases. The independently validated 10.3.4-A Target Achievement Solver consumes that result without a second financial formula, compares a positive finite cent-scale Decimal target in the caller-declared projection output basis, and preserves the fact, assumptions, and complete projection result. The independently validated 10.3.4-B Required Contribution Solver preserves the original assumptions template, replaces only `scenario_monthly_contribution`, and delegates every zero/binary/final-minimality candidate to that same target/projection oracle chain. The 10.3.5 Goal Planning layer is `VALIDATED` (TSK-10.3.5-V3, 2026-09-19): final independent probes confirmed type/status applicability first, followed by projection-specific target basis/output, Goal-current-amount provenance, and deadline validation. Only ACTIVE eligible Goals reach the solver; lifecycle `ACHIEVED`, `PAUSED`, `CANCELLED`, and reserved types return `NOT_APPLICABLE`. `GoalPlanningStatus.ALREADY_ACHIEVED` remains strictly mathematical for an ACTIVE Goal. No source selection/aggregation, target conversion, planned-to-scenario contribution mapping, required-contribution automation, scenario persistence, API, UI, or lifecycle reconciliation was added. ADR-020 and ADRs 019–022 remain the approved contracts; `IMPLEMENTATION_ROADMAP.md` owns execution status.

The validated 10.3.6-B comparison engine applies the locked 10.3.6-A boundary: at least two explicitly identified, ordered scenarios and one explicit reference ID. Each scenario carries its own immutable `InitialWealthFact` and `ProjectionAssumptions`; no fact is selected, merged, or copied automatically. Comparable scenarios share assumptions `as_of_date`, resolved monthly horizon, output mode, and contribution timing. Planning has no currency field, so the boundary is limited to one application-currency context and cannot perform multi-currency comparison. An optional target is shared at comparison level with one Decimal amount and explicit basis. Results preserve complete certified projection/achievement outputs and provenance, use exact candidate-minus-reference money deltas and reference-minus-candidate month deltas, and provide no attribution, ranking, recommendation, persistence, or mutation of source data.

**Phase 10.3 closure (2026-09-26):** `VALIDATED / CLOSED`. The source-of-truth constraints remain unchanged: every calculation uses one explicit source; `INVESTMENT_PORTFOLIO_SNAPSHOT` means BRL investment-portfolio wealth rather than net worth, realtime wealth, or complete historical reconstruction; and Planning remains deterministic, read-only, transient, and non-advisory. ADR-024's post-closure UX cycle is `VALIDATED / CLOSED` (`UX-B1–UX-B7`) without changing those truths: certified text values are string-safe in UI presentation, chart number conversion remains rendering-only, and provenance remains source-preserving without raw technical identifiers.

`10.3.8-E` exposes that same comparison only as an authenticated transient API boundary: each `USER_PROVIDED_SCENARIO` amount remains caller-provided and each selected `GOAL_CURRENT_AMOUNT` is resolved server-side through the owned Decimal Planning reader before the single comparison-engine call. `INVESTMENT_PORTFOLIO_SNAPSHOT` is now certified end-to-end through B1–B4: the source-only selector delegates to the guarded ownership/as-of resolver, and the frontend never supplies its amount, account, provenance, or temporal facts. The API does not save scenarios or comparison results, infer a reference, apply Goal lifecycle semantics, or derive financial deltas.

---

## Data Quality Notes

### MyProfit Data [VERIFIED]
- Positions: quantity + avg_price from MyProfit CSV exports
- Portfolio evolution: monthly snapshots with benchmark comparisons
- Income events: dividends, JCP, amortization
- **Limitation:** MyProfit is a third-party app. Data is as accurate as the user's MyProfit account. Manual reconciliation required for full trust.

### yfinance Data [VERIFIED]
- **Quote cache:** 15 minutes in memory. The quote exposes its observation
  date and retrieval time. Cache age is distinct from the age of the market observation.
- **History:** OHLCV, not adjusted for corporate actions in all cases
- **Fundamentals (yf.info):** Unreliable, especially for Brazilian FIIs and smaller stocks
- **FX:** USD market prices use Yahoo `BRL=X` on the observation date.
  A missing historical rate leaves a gap and a missing quote rate leaves the
  valuation unavailable. FX observations have a one-hour cache and never
  revalue a governed MyProfit portfolio snapshot.
- **FIXED_INCOME assets:** No yfinance ticker available — returns None

### Goals Data [VERIFIED FOUNDATION / GOAL PLANNING IMPLEMENTED]
- `target_amount`, `target_date`, `current_amount`, `monthly_contribution`, `goal_type`, `status`, `priority`, `linked_account_id`, and `assumptions_json` exist after Phase 10.1.
- Goal values are user governed. `current_amount` is manual and nullable; it is not automatically linked to certified wealth.
- Goal Planning consumes `GoalPlanningFact` directly, after the validated `goal_id + user_id` read boundary. It does not query Goals again. `assumptions_json` is omitted from the fact and remains opaque storage, not an executable Planning contract or canonical scenario persistence.
- Goals still does not persist whether `target_amount` is future nominal money or current purchasing power. Goal Planning therefore requires explicit `TargetValueBasis.NOMINAL | REAL`; absence is `INSUFFICIENT_DATA`, mismatch with projection output is invalid, and no inference/conversion changes the Goal row.
- `goal_planned_monthly_contribution` remains a manual Goal fact. Only the independently supplied `ProjectionAssumptions.scenario_monthly_contribution` drives projection math.

---

## Future External Data Sources [CONTRACTED / PROPOSED]

| Source | Data | Coverage | Status |
|--------|------|----------|--------|
| BCB/SGS API | SGS 432 Selic target; 11 effective Selic; 12 daily CDI; 433 monthly IPCA; 1 USD selling reference | Macro BR | Official registry locked in R3-B; implementation not started |
| python-bcb | BCB wrapper for Pandas | Macro BR | PyPI package |
| brFinance (eudesrodrigo) | CVM financial statements | BR stocks | Async, CVM official |
| Google News RSS | News articles | Global/BR | Free, no API key |
| yfinance .info | P/L, P/VP, DY, Beta, Mkt Cap | BR/US/Crypto | Free, unreliable |
| Fundamentus scraping | BR fundamentals | BR stocks | Legal risk |
| IBGE/SIDRA | IPCA components | BR macro | Free REST API |

---

## What AI May and May NOT Do [NON-NEGOTIABLE]

### AI MAY:
- Interpret verified financial data
- Summarize trends from calculated metrics
- Explain possible causes for observed patterns
- Present external analyst consensus (clearly labeled as external)
- Summarize retrieved news (traceable to source)
- Generate portfolio briefings from calculated data
- Identify anomalies in spending patterns
- Generate natural-language explanations of goal progress
- Present scenarios based on user-provided assumptions

### AI MAY NOT:
- Modify transactions, balances, positions, or portfolio values
- Generate financial data not derived from the verified pipeline
- Fabricate analyst consensus
- Invent price movements or reasons for them
- Perform financial arithmetic that replaces backend calculations
- Store interpretations as financial facts
- Present AI-generated text as objective financial data

If no reliable explanation is available, the system must state:
> "The available sources do not provide enough evidence to attribute this movement."

## MyProfit Evolution monthly revisions — D1

The active month is one complete `portfolio_snapshots` row. A changed,
comparable month requires one explicit `KEEP_EXISTING` or `ADMIT_SOURCE`
decision with a reason. Preview supplies a run/account/line fingerprint and
revision; confirmation rechecks both under `BEGIN IMMEDIATE`. The append-only
`portfolio_evolution_revisions` record stores before/after whole-month values,
both run identities, available SHA-256 values, scope, presentation currency,
actor and knowledge time. A source SHA is required for the new observation;
historically absent SHA values are never invented. Incompatible owner, month,
scope, currency or source identity stays blocked. No Proventos or Ativos
rectification is implied by this contract.

`LATEST_KNOWN_FOR_MONTH` presents the active monthly observation and its
knowledge time. `AS_OF_STRICT` can use an older version only when the
append-only revision evidence proves it; otherwise the historical read remains
unavailable. The un-applied migration is `c28e7b51d492`.

For D2, `total_atual` is retained in the confirmed MyProfit Ativos staging
with the run SHA. `observed-composition` sums only comparable source values
and reports its own coverage and denominator. It does not set missing
`current_value`, create FX, or certify 10.5-B reconciliation.

## MyProfit legacy Evolution regularization — D7

D7 has two explicit paths and applies only to `MYPROFIT_EVOLUCAO`. A recovered
original file may be bound to its original run only after an independent
SHA-256 calculation, complete reparse, unique monthly identities and fieldwise
comparison with preserved staging. The recorded upload SHA may be absent; it
is never fabricated. The owner declares export scope; presentation currency
must be visible in every source row. The sidecar records these distinct
authorities without editing the old run or financial facts. A file whose
current parse differs from legacy staging, including an omitted negative
`op_finalizadas`, cannot certify that staging through this path.
The request does not store original CSV bytes; the owner retains each original
privately so its hash can be checked again.

When historical comparability cannot be recovered, the owner may explicitly
establish one complete new `SOURCE_OBSERVED` baseline. Its file must match its
own preserved staging, cover exactly the active monthly universe, have one
currency of presentation and an explicit declared scope. The preview shows
whole-month before/after effects and a digest. Confirmation checks owner,
account, file and destination again inside `BEGIN IMMEDIATE`, requires a reason
and acknowledgement that old and new series are **not** financially equivalent,
then stores every former monthly version in append-only
`portfolio_evolution_baseline_rows`. The active version changes atomically;
`AS_OF_STRICT` uses the preserved former version before the transition's
knowledge date. Repeating the same decision is idempotent; a changed decision
or stale preview is rejected. No historical staging is rewritten, no Proventos
or Ativos replacement is permitted, and 10.5-B remains separate.

Implementation and the linear Alembic successor `d7a4b8c2e610` are validated
only on disposable SQLite. Operational migration, evidence binding, financial
confirmation and Wealth activation each require their own later authorization.
