# 10.5-B — Valoração de posições MyProfit

## Verificação pontual de 07/12/2026

O novo run de Proventos e sua exclusão individual não alteram a autoridade de
valoração de posições. Na cópia atual, Ativos tem 30 posições recentes, 2 com
`current_value` legado; Evolução tem 52 competências, mas não fornece
conciliação de mesmo instante, moeda, custódia e universo com as 30 linhas.
`Total atual` em staging continua observação da fonte, sem promoção para
composição certificada. Subtotal parcial, concentração e desvio atual versus
desejado continuam indisponíveis como medidas de carteira completa. Na próxima
exportação, o titular precisa obter data/hora efetiva, identificador de
carteira e custódia por posição, moeda/base de `Total atual`, classe/unidade e
quantidade, mais Evolução do mesmo instante/escopo com componentes incluídos.

## Ensaio de 05/12/2026 — evidência de arquivo sem certificação patrimonial

O upload dos três CSVs originais em cópia isolada acrescentou hash e vínculo
de evidência a 30 posições existentes, sem alterar seus valores ou `run_id`.
As 30 linhas de Ativos contêm `Total atual` e moeda de apresentação de origem,
mas não comprovam moeda nativa, data efetiva, custódia e universo patrimonial
conciliável. Há somente dois `current_value` legados nas posições recentes do
banco real. O subtotal das linhas não constitui carteira completa; o agregado
de Evolução não fornece reconciliação de mesmo instante e escopo. Logo, nenhum
Read Model certificado por posição nem desvio da alocação desejada foi liberado.

## Incremento do pipeline em 04/12/2026

Uploads futuros guardam hash do arquivo, texto Decimal monetário, corretora,
campos de moeda efetivamente presentes e declarações separadas de data,
escopo, moeda nativa e custódia. `Total atual` continua em staging, sem
promoção adicional de classes ou certificação de posição pelo novo pipeline.
O arquivo conhecido não atesta data efetiva, moeda/custódia de todas as
posições nem composição do agregado Evolução. A migration de alocação
desejada não altera a valoração observada. O primeiro Read Model certificado
segue bloqueado pelos critérios abaixo; nenhuma remediação histórica ocorreu.

## Evidência adicional de 27/11/2026 — arquivos originais, somente leitura

Foram inspecionados `Pictures/Ativos.csv`, `Evolução.csv` e `Proventos.csv`
sem reimportação ou exposição de posições pessoais. `Ativos.csv` contém
`Qtd`, `Preço atual`, `Total atual`, `Total investido`, `Setor`, `Corretora`
e `Câmbio compra`, mas não data de referência, moeda ou identificador de
custódia estável por linha. A Evolução contém competências agregadas sem
vínculo temporal e de escopo certificado com cada linha de Ativos.

Em parte dos ativos listados de ações BR e FIIs, `Total atual` coincide com
`Qtd × Preço atual` dentro de dois centavos. Cripto, Tesouro Direto e parte
de Outros/Diversos não seguem essa relação; RDB não traz os três campos
comparáveis. Isso é evidência aritmética do arquivo, não atestado de unidade,
moeda, data, base de resgate, titularidade ou universo completo. Não se pode
generalizar a semântica nem conciliar com o agregado mensal por igualdade.

O parser passou a preservar `Total atual` como texto Decimal no staging de
importações futuras, mantendo zero distinto de ausência e rejeitando não
finitos. Os demais campos numéricos legados ainda usam float; a precisão
integral do pipeline não está certificada. Nenhuma nova classe foi promovida
nem houve Read Model certificado ou reimportação real.

**Evidência necessária para o primeiro recorte:** relatório MyProfit
**Ativos (posição detalhada)** com data/hora de referência, carteira e
titular, mercado/código e identificador do instrumento, corretora/conta
de custódia, classe, quantidade/unidade, moeda do preço e do `Total atual`,
preço atual, `Total atual`, `Total investido` e base bruta/líquida. Para
conciliação, relatório **Evolução da carteira** da mesma carteira e
competência/data com definição dos componentes incluídos (caixa, renda fixa,
cripto e posições fora de Ativos). Amostra sanitizada e dicionário oficial
dos campos podem suprir os arquivos se preservarem essas garantias.

**Retomada em 26/11/2026. Proposta delimitada, pendente de evidência de origem e
aprovação financeira.** Este contrato cobre a promoção de observações de
valoração por posição. A [auditoria 10.5-A](PORTFOLIO_INTELLIGENCE_CONTRACT_AUDIT.md)
preserva as decisões de usar `total_atual` como fonte e adiar performance e
benchmarks. A [ADR-023](DECISION_LOG.md#adr-023-investment-portfolio-initial-wealth-source)
continua regendo o agregado mensal. FIN-01/03/04/06/08 e D1–D36 continuam em vigor.

## Evidência disponível

- O CSV sintético de ações BR em [test_phase1_myprofit_ativos.py](../../tests/test_phase1_myprofit_ativos.py)
  ilustra `Total atual = Qtd × Preço atual`, em BRL, e distingue o custo
  investido. É evidência da intenção do fixture. A data da observação,
  a custódia e o universo exportado continuam sem atestado do provedor.
- No ramo RDB, a promoção legada persiste `total_atual` em `current_value`,
  fixa quantidade em 1 e usa `total_investido` como custo. A unidade é uma
  convenção local. O código não comprova se o valor é bruto, líquido,
  de resgate, de um título ou de um agrupamento, nem como os RDBs se separam.
- Para FIIs, BDRs, ETFs, ações internacionais, cripto, Tesouro/Renda Fixa
  fora de RDB e demais classes, os artefatos disponíveis não comprovam a
  unidade, a moeda efetiva ou o significado econômico do campo por classe.
  Fixtures de quantidade e custo não demonstram a semântica de `total_atual`.
- Na auditoria original, o parser convertia a maioria dos montantes para
  `float`. O incremento V2 acima preserva esses montantes como texto Decimal
  e retém o texto monetário da linha no staging. Valores inválidos ainda
  exigem revisão; a representação persistida legada (`Numeric`) não mudou.
  O upload mantém a linha no run e não inventa moeda nativa.
- O [confirmador](../../backend/application/use_cases/confirm_myprofit_ativos.py)
  recebe a data declarada e uma string de conta escolhida no fluxo de
  confirmação. O catálogo força BRL ao criar ativos. O snapshot usa
  conta lógica × ativo × data, com `run_id` e `Numeric(18,2)` para o valor.
  A posse do run comprova autoria e linhagem. A titularidade financeira,
  a custódia e a data efetiva exigem evidência independente. A chave atual
  também pode colapsar linhas do mesmo ticker e custódias distintas.

## Critério proposto para promoção futura

1. Identificar a posição por titular, fonte e carteira, instrumento com
   identificador/mercado/namespace, custódia e data efetiva. Vincular o run
   confirmado e a evidência da classe e do escopo. Resolver titularidade no
   servidor por relação comprovada, sem seletores arbitrários do cliente.
2. Preservar valor total observado, moeda da observação e moeda nativa quando
   comprovadas, quantidade/unidade, base econômica, data efetiva, data
   declarada de referência e momento de conhecimento. Conservar proveniência,
   versão da regra de promoção e referência da linha. Se o provedor já
   converteu o montante, registrar esse fato e sua moeda. Evitar conversão
   repetida e inferência por ticker ou moeda padrão do catálogo.
3. Usar texto decimal canônico e `Decimal` no caminho financeiro. Ausência
   continua ausente, zero observado ou atestado é válido e não finitos,
   formatos ambíguos e sinais incompatíveis com a classe ficam inelegíveis.
   Escala por moeda, regra de arredondamento e eventual tolerância dependem
   da evidência de exportação. Custo e cotação posterior não substituem a
   observação. A quantidade é evidência de consistência ou dimensão própria.
4. Emitir posição elegível com observação, posição sem valor ou incompatível.
   Conversão requer autorização específica, par e direção comprovados, taxa
   elegível para a data efetiva, janela temporal e proveniência adequada à
   mesma finalidade. As regras patrimoniais existentes não passam a valer
   automaticamente para um escopo de posições.
5. Fixar o universo esperado e uma única versão elegível por identidade.
   Identidades ambíguas, duplicidade, sobreposição de carteira ou custódia
   geram conflito de escopo. Mostrar fatos parciais e a cobertura apenas do
   universo comprovado. A composição completa requer que todas as posições
   esperadas estejam cobertas numa base monetária e temporal comum.
6. Conciliar com `portfolio_snapshots.patrimonio` somente com encaixe
   explícito de escopo, custódia, data, moeda e bases de estoque, inclusive
   caixa e outros componentes. O mês compartilhado e a igualdade numérica
   isolada não demonstram identidade. Tratar o agregado mensal como fato
   separado. Agrupar por ativo ou classe e calcular Top N apenas com
   composição completa e denominador definido para essa finalidade.

## Decisão financeira pendente

Validar o **primeiro recorte elegível** com especificação da exportação ou
amostra sanitizada que comprove, por classe, unidade, moeda, data efetiva,
escopo e chave de custódia. Confirmar também a base econômica e precisão,
inclusive a política de conciliação ou o tratamento explícito de divergências.
Ações BR são candidatas para esse primeiro recorte. Sem esse atestado,
`total_atual` permanece evidência de staging e a promoção RDB existente
continua legada. Nenhum read model certificado, backfill, cálculo de peso ou
Top N está habilitado por esta proposta.

Performance, atribuição, TWR, MWR/XIRR, CAGR, alpha, benchmarks, score, risco
avançado, recomendação e rebalanceamento efetivo conservam seus contratos.
