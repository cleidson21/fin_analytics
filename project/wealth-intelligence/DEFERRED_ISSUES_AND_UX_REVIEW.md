# Pendências de estabilização e revisão de UX

Registro de 20/11/2026. Os itens FIN-01 a FIN-12 são relatos ou dúvidas do
proprietário, pendentes de diagnóstico. A correção e a ordem de execução
dependem de decisão posterior. O registro preserva a fila oficial.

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
