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

**FIN-02 — RECORTE A IMPLEMENTED / VALIDATED / OWNER ACCEPTANCE PENDING**.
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

**FIN-02 — RECORTE B GOVERNED TRANSACTION CUSTOMIZATION PENDING**.
Toda alteração manual autorizada feita pelo FinAnalytics deve persistir
após importações, sincronizações e reprocessamentos. O recorte futuro deve
avaliar categoria e descrição personalizadas, classificação econômica,
observações, vínculos, exclusão autorizada de indicadores, histórico e
remoção de personalizações. A precedência proposta aplica categoria e
descrição personalizadas vigentes quando houver, com retorno ao atributo
original na ausência delas. RAW permanece preservado, a classificação
econômica segue governada e os valores monetários seguem o FIN-01.
A futura definição deve cobrir filtros, pesquisa, categorias, Dashboard,
Governança, Health e indicadores.

**PATCH legado de reclassificação de Transações (HTTP 404).** Avaliação
pendente para distinguir rota obsoleta, chamada incorreta da interface,
funcionalidade sem suporte e reaproveitamento do fluxo governado existente.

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
