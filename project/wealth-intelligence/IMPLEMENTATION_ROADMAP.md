# Implementation Roadmap — Wealth OS

**Fila após aprovação D1–D4 e correções GOV, 13/12/2026:** (1) concluir
persistência append-only, revisão concorrente e testes de retificação de
Evolução antes de ativar atualizações de competência; (2) estabelecer escopo
Wealth revogável com identidade de instalação, sem certificado Pierre para
leituras puramente patrimoniais, mantendo proteção híbrida; (3) testar
composição observada em E2E autenticado sintético e alinhar seu consumidor;
(4) preparar migrations necessárias somente em SQLite descartável, com OPS
para eventual aplicação real; (5) verificar elegibilidade dos runs pendentes
em leitura operacional autorizada. 10.5-B, Planning/FIRE e IA continuam nos
gates vigentes. D5 requer contrato próprio de correção pós-confirmação; D6
não possui definição no pedido recebido.

**Fila INV após correções independentes, 12/12/2026:** (1) alinhar consumidores
frontend dos contratos legados de alocação, dividendos e resumo de Evolução;
(2) deliberar D1–D4 com casos sintéticos de bootstrap, revisão mensal,
composição observada e leitura temporal; (3) reduzir leituras duplicadas e N+1
nas confirmações MyProfit, medindo queries e lock em SQLite descartável;
(4) avaliar índices e unicidade nullable com EXPLAIN/colisões antes de uma
migration OPS; (5) homologar fluxos autenticados após ativação controlada.
10.5-B, Planning/FIRE e os gates de IA permanecem fechados.

**Fila curta de refinamento, 09/12/2026:** (1) corrigir ausência versus zero e
rótulos de desempenho em `/wealth/evolution` e na rota direta legada
`/wealth/performance`, com contrato de API, tipos e testes de regressão;
(2) homologar com o titular os fluxos ativos de alocação, Monitor, Income,
Central e Governança, sem mutações pelo agente; (3) remover o hook órfão de
posições e consolidar leituras duplicadas de evolução após estabilizar a
semântica; (4) tratar acessibilidade/mobile e performance das consultas apenas
com falha reproduzida. A rota legada `/wealth/positions` foi encaminhada para
`/wealth/allocation`; nenhum gate financeiro foi aberto.

**Checkpoint Bloco E, 09/12/2026:** funções puras sintéticas de composição,
performance e benchmark e protótipo de distribuição automática de aporte foram
implementados sem rota ou acesso a dados reais. Não são entregas operacionais de
10.5-B nem estratégia de rebalanceamento aprovada. O primeiro documento oficial
com termos de proventos foi conferido; natureza da distribuição e valor final
continuam pendentes, logo a agenda permanece documental. Próximo trabalho
essencial: evidência patrimonial point-in-time, homologação autenticada das
superfícies existentes e contratos específicos para operações reais. Refinamento
posterior: acessibilidade, performance, automação e limpeza de dívida técnica.

**Checkpoint Bloco D, 08/12/2026:** simulador manual aceita valores atuais
hipotéticos por classe e restrição explícita de não aportar, sem escolher
aportes nem ler a carteira real. Central filtra por fonte e invalida respostas
assíncronas obsoletas. Inventário OPS distingue falha parcial, schema ausente,
quick_check e hash não comparado a manifesto. Serialização JSON/CSV V1 de
alocação desejada e orçamento está pronta apenas como núcleo sintético;
exportação real requer contrato de autorização, seleção de Read Model e
privacidade. Focus segue diferido em R3, anúncios oficiais exigem termos
documentais e análise patrimonial/retornos certificados aguardam 10.5-B.
Próxima entrega essencial: homologar o fluxo já ativo e obter evidências
point-in-time para 10.5-B. Refinamento opcional: performance de diagnósticos,
acessibilidade, histórico de briefings e automação isolada. Gates mantidos.
O reinício do launcher local após preflight disponibilizou a rota de backups
no OpenAPI e confirmou 401 anônimo; aceite autenticado permanece separado.


**Checkpoint Bloco C, 08/12/2026:** Central ampliada com fatos autorizados
do Wealth Home; Governança oferece diagnóstico documental de importações e
estado SQLite somente leitura, com links para os fluxos governados. SEC-CORS,
SEC-SESSION e SEC-BOOT receberam correções locais pontuais. Não há reconciliação
financeira automática, exportação financeira operacional, scheduler ou
restauração ativados. O inventário manual dos backups OPS conhecidos foi
implementado e ensaiado, mas aguarda reinício final; informa hash, schema e
quick_check sem comprovar restauração. Próximos recortes funcionais:
homologação autenticada das superfícies e evidência patrimonial 10.5-B para
composição certificada; propostas de backup/exportação e automação permanecem
em isolamento até contrato operacional. Prioridade de refinamento posterior:
contrato de bootstrap de nova instalação, testes E2E de configuração,
performance de diagnósticos, acessibilidade e UX; gates CAP, Health e IA seguem.

**Checkpoint Bloco B, 08/12/2026:** simulação manual de alocação,
Central determinística (fatos, insights, briefings sob demanda e intenções
reconhecidas), filtros do Monitor e diagnóstico operacional de leitura foram
implementados sem migration. A simulação usa somente patrimônio, percentuais e
aporte declarados; não calcula carteira real nem estratégia de aporte.
Manter 10.5-B, CAP, Health→Planning/FIRE e IA LIVE nos gates atuais. Próximo
incremento funcional: homologação autenticada dos fluxos novos e ampliação
de fatos elegíveis da Central; composição por posição depende da evidência
MyProfit delimitada em 10.5-B. Sem scheduler ou LLM nesta entrega.
Backlog técnico não impeditivo: avisos de depreciação preexistentes de
Starlette/httpx, Pydantic class config e `datetime.utcnow` nos testes backend.

**Checkpoint 07/12/2026:** CONF-01–18 implementadas para Proventos MyProfit
sem migration. Ensaio na cópia confirmou exclusão individual AGG com valor
anterior preservado, auditoria, recálculo transacional e Income parcial
elegível, mas o run real aguarda decisão explícita do titular. Market ganhou
agenda documental CVM: avisos para revisão, nenhum evento financeiro anunciado
admitido sem termos oficiais comprovados. Portfolio 10.5-B e comparação de
alocação permanecem condicionados a evidência patrimonial point-in-time e
reconciliação; não alterar o gate. Próximo incremento: extração governada dos
termos de um aviso oficial e evidência temporal/custódia da exportação Ativos.

**Checkpoint MyProfit Proventos, 07/12/2026:** importador e revisão distinguem
moeda de apresentação, pagamento e instrumento. O run real
`08556034-4331-468c-aca7-6f678fae56b2` segue bloqueado pelo conflito AGG;
confirmação parcial depende de contrato próprio. Income monetário real e
Portfolio 10.5-B permanecem condicionados às evidências já previstas. Ensaio
do CSV atual ocorreu somente em cópia privada. Detalhes em `CURRENT_STATE.md`.

## Checkpoint funcional de 05/12/2026

Alocação desejada: migration `9f3c7d21a6b4` ativada sob OPS, cadastro
explícito disponível em `/wealth/allocation`, homologação funcional pendente.
Import V2: prévia de destino e confirmação transacional preservam registros
existentes e vinculam nova evidência ao run com hash. Ensaio integral na cópia
do banco atual passou sem inserção financeira. Próximo passo é confirmação
manual dos três arquivos pelo titular após conferir SHA-256 e prévia; só então
a medida Income poderá expor agregados reais elegíveis. Portfolio 10.5-B e
comparação patrimonial dependem de evidência de data, moeda, custódia e escopo
reconciliável. Explore separa histórico contábil de entidade da análise
instrumental temporal. Gates vigentes preservados.

## Incremento MyProfit V2, Income e alocação — 04/12/2026

Pipeline das próximas importações preserva hash, Decimal e metadados com
proveniência separada, sem reimportação. Income tem medida independente por
linha única, moeda e tipo; agregados dos runs reais antigos permanecem
indisponíveis sem hash por run, e a natureza bruta/líquida segue indeterminada.
FCA 2024/25 acrescenta referências pontuais PETR3/PETR4, sem vínculo
automático aos DFP de 31/12. A distribuição desejada foi implementada em
isolamento, com migration `9f3c7d21a6b4` pendente de autorização real.
Próxima entrega funcional: ativar a distribuição desejada sob OPS mediante
autorização específica e homologar a nova importação prospectiva pelo titular;
vínculo DFP exige evidência temporal da data de balanço. 10.5-B, CAP e gates
Health/IA permanecem em seus estados vigentes.

## Estabilização de 04/12/2026 — fila canônica

Após HEAD local `b115453`, a aba Posição patrimonial foi incorporada à
assertiva de navegação e aos casos de seleção exclusiva/sidebar. A nova
importação MyProfit foi verificada em leitura, mas não preencheu os requisitos
de Income monetário ou 10.5-B: bruto/líquido dos proventos e data/moeda/
custódia/escopo da posição continuam sem evidência suficiente. Não repetir
importação ou preencher valores históricos. O FCA CVM 2026 agora documenta
PETR3/PETR4 apenas em sua referência de 01/01/2026; o passo IDT seguinte é
comprovar a vigência para cada data consumida e, somente se necessário,
contratar persistência governada. Fundamentos V2 e IPE permanecem por entidade
até haver vínculo temporal elegível. Preservar brapi Free e provedores atuais,
sem novo adapter ou fallback por conveniência. Alertas de preço/RSI seguem
bloqueados por retenção e elegibilidade temporal.

## Incremento de 04/12/2026 — R3-G, IDT, FUND V2, IPE e E2E

Admitir WEGE3 apenas para identidade/currency check da cotação e fechamento
ajustado diário brapi em 1/3 meses; Radar e Explore reutilizam o mesmo adapter,
cache e limites. Não ampliar automaticamente outros tickers ou campos.
Fundamentos DFP anuais 2024/2025 e índice IPE 2026 estão disponíveis por
entidade CVM separada no Explore/Market, sem vínculo instrumental presumido.
O resolvedor IDT temporal foi implementado com fixtures; próximo incremento
exige arquivo B3 legítimo com instrumento, entidade, classe e vigência ou
documento oficial equivalente, além de persistência governada se vínculo
durável for necessário. Income aguarda prova de semântica bruto/líquido e
correspondência entre exportação original e runs históricos. 10.5-B aguarda
exportação de Ativos com data, moeda, custódia e escopo reconciliável.
Playwright passa a ser dependência direta; E2E sintético valida navegação e
estados, sem promover homologação real. A fila canônica e os gates R4/R7,
Health e AI permanecem intactos.
O ajuste final de data de entrega/publicação IPE está validado em build,
aguardando reinício local e commit pelo proprietário após limite da revisão
automática de permissões; não o contabilizar como operacional até lá.

## Incremento de 03/12/2026 — Monitor, Income e fundamentos CVM

Monitor V1 foi ativado no schema `5a42c9d1e730` pelo procedimento OPS, com
backup privado, ensaio, comparação lógica e reinício. Próxima homologação:
regras reais criadas pelo titular para macro/orçamento, sem decisão do agente.
Preço/RSI continuam bloqueados em seu escopo. A brapi aceita token pessoal
somente no backend, mas o token não foi cadastrado e a allowlist pública não
foi ampliada. R3-G permanece parcial.

Income V1 lê eventos MyProfit no escopo único guardado de ADR-023 e disponibiliza
histórico/contagem na página de Dividendos. Agregados monetários, concentração e
agenda anunciada aguardam moeda, bruto/líquido, cobertura e fonte elegível. O
adapter CVM lê DFP/ITR e informe FII oficiais em recorte público demonstrativo;
Explore mostra fatos de entidade sem vinculação automática a ticker. Próximo
incremento funcional: resolver identidade instrumento↔entidade com fonte
temporalmente válida e a semântica monetária dos proventos; só então admitir
comparações e totais. Playwright requer declaração explícita como dependência
do projeto. CAP e 10.5-B mantêm pendências próprias.

## Incremento de 03/12/2026 — brapi, Explore e Monitor

PROV-01–12 permitem um segundo adapter explícito sem alteração do yfinance
legado. R3-G admite somente identidade, moeda e fechamento ajustado diário
da brapi gratuita para símbolos demonstrativos B3, com consulta pública
delimitada, cache de processo e cobertura parcial; preço bruto, volume,
alertas de preço/RSI operacionais e valoração patrimonial permanecem fora da
admissão. Radar pode exibir esses fatos no limite da Watchlist e da fonte.

Explore V1 implementa comparação determinística de 2–5 ativos do catálogo
local com data-base comum e índice base 100, sem nova migration. Monitor V1
implementa núcleo, API, interface e migration aditiva `5a42c9d1e730` apenas
em isolamento; a ativação persistente aguarda autorização específica da
migration. Próxima entrega funcional: ativar essa revisão mediante procedimento
OPS e homologar regras macro/orçamento; ampliar R3-G por campo somente com
direitos, freshness e cobertura comprovados. CAP/Health, 10.5-B e gates de IA
mantêm seus impedimentos próprios, sem bloquear Explore.

## Incremento de 03/12/2026 — R3-G e evidência de cobertura

R3-G foi retomada sem admissão operacional de campos yfinance: direitos de uso
para o armazenamento/consumo governado e a estratégia de compatibilidade dos
consumidores legados ainda não foram comprovados. O Radar factual na aba
Market seleciona identidades da Watchlist e informa fonte indisponível; o
núcleo técnico Decimal SMA/EMA/RSI e o Read Model reutilizável pelo Explore
foram implementados e validados em isolamento. Próximo passo localizado:
admitir, por campo, dados com moeda nativa, base de ajuste, datas, direitos e
proveniência, e aprovar a estratégia R3-G de migração dos consumidores antes
de consultas públicas de ativos. Não alterar FIN-05 ou valoração patrimonial
por essa preparação.

O procedimento OPS passou por ciclo sintético integral com suspensão, backup,
ensaio, revisão exata e reinício. Pierre foi consultada apenas em dois dias
de novembro para examinar metadados; a fonte não forneceu atestado do universo
de contas e da cobertura mensal, portanto CAP permanece indisponível. O gate
Health→Planning/FIRE continua fechado. Market V1 ganhou cobertura pública
governada para SGS 11, 12, 433 e 1; a série 432 mantém freshness `UNKNOWN`.
Nenhuma migration real foi aplicada. A fila continua com R3-G parcial, prova
de cobertura Pierre, homologação Market e 10.5-B condicionado às evidências
MyProfit, sem liberar IA.

## Incremento de 02/12/2026 — OPS, completude, score e Market V1

O procedimento OPS fail-closed, o avaliador mensal `MONTHLY_COMPLETENESS.v1`,
o score `SCORE.EQUAL_RULE_MEAN.v1` e Market V1 avançaram em frentes
determinísticas independentes. Score e Market usam schema existente. A
completude Pierre real não atinge `COMPLETE` sem recibo de universo de
contas e escopo integral da fonte; novembro foi `PARTIAL` por lançamento
provisório e falta de recibo integral. CAP permanece parcial e indisponível no
ledger real. Referência tipada CAP foi preparada em isolamento, mas
Planning/FIRE conservam o gate `health.goal_budget.read` fechado e não expõem
seleção operacional. Próxima entrega: obter recibos de cobertura Pierre para
as contas e competências necessárias, homologar Market/score pelo titular e
contratar o gate de leitura Health antes de integrar consumidores.

Market V1 é o recorte BCB/SGS admitido de 10.7; notícias, Radar, novos
fornecedores e IA continuam em suas próprias filas. A exceção de
sequenciamento determinístico não altera R4-F, C2, R7 nem 10.5-B.

## 10.3.7-A retomada — 01/12/2026

CAP-01–35 aprovadas. Núcleo Decimal e Read Model determinístico implementados;
fixture de 12 meses reproduz P25 nearest rank R$ 900,00 e capacidade com margem
de 20% R$ 720,00. A superfície `/wealth-intelligence/health` exibe método,
premissas e fatos; a API exige certificado pessoal `read`. O ledger não comprova
completude integral das competências: resultado real permanece indisponível,
sem promover lançamentos observados a mês completo. Planning/FIRE aguardam o
gate específico de leitura Health e cobertura certificada; não há prefill ou
alteração de Engines, metas e cenários. 10.3.7-A está **PARCIAL / NÚCLEO
VALIDADO**, sem encerramento operacional. Próxima entrega: contratar e
implementar evidência de completude mensal da fonte e autorização específica
do leitor Health para consumidores de planejamento, sem inferir cobertura.

Categorias próprias: revisão real `21b6d8a0e4c9` autorizada e aplicada após
backup privado, restauração e ensaio; catálogo híbrido está disponível, com
homologação de escrita reservada ao proprietário.

## Checkpoint anterior — 01/12/2026: categorias, estimativas e Inter local

CAT-01–CAT-16 implementam o catálogo híbrido sobre a chave externa composta já
usada em FIN-02. A categoria própria recebe `finanalytics/own_<uuid>` imutável;
nome, normalização, arquivamento, revisão e eventos ficam em tabela do titular.
Renomeação não remapeia transações ou limites. A revisão aditiva
`21b6d8a0e4c9` foi ensaiada somente em SQLite descartável: **não está
autorizada no banco real**. A gestão em `/categories` informa schema pendente
até a ativação; os fluxos anteriores seguem compatíveis com `7c8e2f19a4b6`.
Merge e reclassificação automática permanecem fora desta entrega.

EST-01–EST-12 acrescentam Read Model sem migration à UC-20: somente decisão
`CONFIRMED` com evidência vigente e última ocorrência BRL elegível. Fatores
semanal 52/12 e 52, mensal 1 e 12, bimestral 1/2 e 6, trimestral 1/3 e 4;
Decimal e arredondamento apenas no resultado. Total disponível distingue
cobertura parcial. Não altera ledger, orçamento nem metas. A Inter 4.1 oficial
está vendorizada com licença, hashes e `next/font/local`; build normal passou
sem a dependência de Google Fonts. O contrato financeiro de 10.3.7-A permanece
pendente conforme a proposta delimitada no dono dos dados.

Próxima entrega funcional da fila: ativar **somente após autorização específica**
a revisão de categorias próprias, homologar criação/renomeação e vínculos reais
pelo titular, e decidir o contrato 10.3.7-A. Portfolio 10.5-B continua aguardando
as exportações MyProfit já especificadas; R4-F, C2 e R7 mantêm seus gates.

## Atualização de execução — 01/12/2026

UC-20 foi ativada com a revisão real `7c8e2f19a4b6`, após backup SQLite
privado, restauração, ensaio e preservação lógica das 31 tabelas anteriores.
`/recurring-expenses` está disponível localmente; confirmação/rejeição real
permanece decisão do titular. Estimativas futuras continuam fora do escopo.

A antiga Fase 3 avançou em Governança: motor determinístico `GOV.*.v1` e
Read Model mensal por competência/origem, somente leitura, com estados,
denominadores e cobertura explícitos; `/governance/quality` integra o detalhe
à correção governada existente. Não há score ponderado, treinamento, nova
migration ou fechamento dos gates de IA. A próxima entrega funcional após
homologação do proprietário é ampliar as regras específicas somente mediante
campos de fonte comprovados, mantendo o contrato 10.5-B condicionado aos
arquivos MyProfit solicitados.

## Atualização de execução — 27/11/2026

O proprietário autorizou e as revisões reais `29ba531c8e74` (SEC-SESSION)
e `63e2a147bf90` (orçamento mensal UC-24) foram aplicadas após backup,
restauração e ensaio conjunto. Watchlist tem aceite técnico; sua escrita real
aguarda homologação do proprietário. Senha e `/budget` estão disponíveis
localmente, sem alteração real de senha ou limites pelo agente.

UC-20 avançou como despesas recorrentes determinísticas sob REC-01–REC-14:
detecção conservadora, evidência histórica, decisões humanas, revisão e
auditoria. O legado `get_subscriptions.py` não foi remontado porque usa
`TransactionModel.is_recurring`, float e periodicidade mensal presumida.
A revisão `7c8e2f19a4b6` é apenas isolada; `/recurring-expenses` aguarda
autorização de migration real. Estimativa mensal/anual, futura integração com
orçamento e capacidade sustentável de aporte conservam contratos próprios.
10.5-B permanece sob a evidência MyProfit já delimitada. A próxima entrega
funcional é homologar as ativações por sessão do titular e, quando autorizada,
ativar a decisão de recorrências sem remediar transações históricas.

## 2026-11-20 — R6 / Jornada B, horizonte até o mês da meta

O proprietário aprovou a adoção explícita do mês-alvo da meta como horizonte
em 20/11/2026, no recorte de TSK-R6.1 e dos §§13 e 20 de
`PLANNING_UX_CONTRACT.md`. **Usar mês da meta como horizonte** reutiliza
o contexto autenticado e a data-base efetiva da projeção. O mês-base é o
período zero. A ação copia de 1 a 1.200 competências civis e mantém o campo
editável. Trocas de meta e data-base preservam o horizonte escolhido. O Engine
permanece responsável pela classificação de atingimento.

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual
e funcional expresso em 20/11/2026 para o commit
`8a25b5601eb94dd4dade524f0208888e8bed8d54`, após avaliação de três capturas e
apresentação do relatório técnico. Os 137 testes frontend, 213 backend e
a demonstração Playwright da entrega constam de `CURRENT_STATE.md`.

### R6 / Jornada B — comparar a partir desta projeção — 2026-11-20

O proprietário autorizou o fluxo em 20/11/2026. **Comparar a partir desta
projeção** leva as premissas da última execução bem-sucedida de **Simular**
para duas cópias editáveis em **Comparar**, desde que o formulário
corresponda ao request aceito. Reutiliza **TSK-10.3.6-A**, **10.3.8-E** e
§14 do contrato UX. O usuário escolhe a referência e executa a comparação
explicitamente. Patrimônio declarado mantém valor e instante exatos.
MyProfit transfere o seletor governado, revalidado pelo POST existente.

**IMPLEMENTADO / VALIDADO / ACEITO PELO PROPRIETÁRIO.** Aceite visual e
funcional de 20/11/2026 para o commit
`cb0cce283ce158300087c49360f5d22d252983fa`, com base no relatório técnico
e nas três capturas avaliadas. A sessão protege o rascunho, e mudanças de
premissa invalidam resultados anteriores. Os 94 testes frontend, 132
backend e a demonstração Playwright da entrega constam de `CURRENT_STATE.md`.

### R6 / Jornada B — simular com o aporte calculado — 2026-11-20

Autorizado pelo proprietário em 20/11/2026, sobre o solver **10.3.4-B**,
os endpoints **10.3.8-C** e a ADR-020. A ação explícita **Simular com este
aporte** reutiliza o aporte mensal certificado e as premissas compatíveis
da execução atual de **Objetivo → Quanto aportar?**. O recorte abrange
patrimônio declarado em `SOLVED` ou `ZERO_CONTRIBUTION_REQUIRED`. O
alvo fica no solver. O usuário pode revisar a cópia editável em **Simular**
e executa a projeção em clique separado.

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual e
funcional expresso em 20/11/2026 para o commit
`012dbb1a7a4704816dba5b309fd2038dc114bfe3`, com base no relatório técnico
e nas quatro capturas apresentadas. A transferência em memória preserva o
aporte certificado e as premissas compatíveis. Passaram 148 testes frontend,
148 backend e a demonstração Playwright em desktop e celular. Evidências e
ajustes estéticos não bloqueantes em `CURRENT_STATE.md`. Contrato em
`PLANNING_UX_CONTRACT.md`.

R6 segue aberta e a fila oficial mantém o item 4,
**R4-C/F activation prerequisites + R4-G pilot specification**, com os
gates operacionais. Os relatos FIN-01 a FIN-12 e o inventário futuro de UX
estão em [DEFERRED_ISSUES_AND_UX_REVIEW.md](DEFERRED_ISSUES_AND_UX_REVIEW.md).

### R6 / Jornada B — continuar no FIRE com este cenário — 2026-11-20

Autorizado pelo proprietário em 20/11/2026. O recorte de TSK-10.3.6-A,
10.3.8-E e ADR-025 estende a origem da revisão de **Simular** para
**Comparar**, com escolha explícita de um cenário declarado por vez.
O adaptador, o contexto transitório e o endpoint FIRE existentes são
reutilizados. Confirmar aplica as premissas compatíveis em **Previsão
de alcance**. Cancelar preserva o formulário. A execução é explícita.

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual e
funcional expresso em 20/11/2026 para o commit
`feec56d597de518d01d090fb145fff5c453c09d5`, após análise do relatório
técnico e de oito capturas. A validação do recorte incluiu 137 testes
frontend, 150 backend e Playwright com API real e dados sintéticos.
Evidências em `CURRENT_STATE.md`. R6 continua aberta. A ordem oficial e
os gates operacionais permanecem vigentes.

### R6 / Jornada B — revisão integrada de Comparar e FIRE — 2026-11-20

Autorizado em 20/11/2026 no recorte de recomposição da Visão Geral de
10.R6, sobre TSK-10.3.6-A, 10.3.8-E, ADR-020 e ADR-025. O usuário pode
selecionar explicitamente uma revisão transitória com a comparação e o
FIRE comprovadamente executado a partir do cenário declarado escolhido.
A correspondência usa a transferência confirmada e o request e a
resposta FIRE da mesma execução. Cada resultado mantém fonte, data-base
e base monetária. A exibição avulsa continua disponível. Contrato em
`PLANNING_UX_CONTRACT.md`.

**IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO.** Aceite visual e
funcional expresso em 20/11/2026 no commit
`9d4082886585ced9411795027543271397be647a`, após análise do relatório e
das oito capturas apresentadas. Evidências de 211 testes frontend,
143 backend e Playwright com backend real e SQLite descartável em
`CURRENT_STATE.md`. R6 segue aberta.

**Encerramento funcional delimitado da Jornada B em 20/11/2026.** Após
análise da matriz de 15 capacidades no commit
`16e044d5073c98aeb138ed3a4b3302392c649a0c`, o proprietário aprovou
expressamente a consolidação e o encerramento dos nove incrementos aceitos.
O escopo, a matriz, as evidências e os aceites anteriores constam de
`CURRENT_STATE.md`.

Health R6.5 conserva a validação descartável, a evidência real
`INVALID_AMOUNT`, os gates operacionais e o orçamento manual. Capacidade
sustentável `10.3.7-A`, vínculo Goal → FIRE e persistência de cenários
mantêm seus estados anteriores. R6 / 10.R6 seguem abertas. A posição
oficial permanece no item 4, sob os gates vigentes.

## 2026-11-19 — R6 / Jornada B, IPCA mensal informativo

O proprietário autorizou o recorte da referência mensal descrito nos §§20–21
do contrato UX, sem identificador próprio. O complemento da ADR-029 libera a
leitura autenticada R3-F1 da SGS 433 na projeção de retorno nominal com saída
real. A consulta é explícita e informa variação mensal, competência, fonte e
frescor. O usuário mantém a hipótese anual independente. Evidências em
`CURRENT_STATE.md`.

**R6 / Jornada B — Referência IPCA Mensal BCB/SGS 433 — IMPLEMENTADA, VALIDADA E ACEITA PELO PROPRIETÁRIO.**

Aceite visual e funcional expresso em 20/11/2026 para o commit
`bdd1e2c3ae561567928178720a3bd083ea4370af`, após análise das quatro
capturas apresentadas e do relatório técnico. O aceite encerra o recorte
informativo. A evidência técnica da entrega está em `CURRENT_STATE.md`.

O recorte seguinte do Caminho B, horizonte até o mês da meta, recebeu
aprovação específica e está registrado acima.

## 2026-11-19 — R6 / Jornada B, referência opcional da meta Selic

O proprietário aprovou a meta Selic SGS 432 como referência de adoção explícita
na projeção nominal, conforme a extensão ADR-029 e o adendo do contrato UX.
Em Planning → Simular, a consulta autenticada para a data-base de hoje usa o
armazenamento R3-F1. A cópia editável depende de corte temporal, proveniência,
valor válido e frescor confirmado. A mudança da observação não altera a hipótese
escolhida. Market e o Engine preservados. Evidências em `CURRENT_STATE.md`.

**R6 / Jornada B — Referência Selic BCB/SGS 432 no Planning — IMPLEMENTADA, VALIDADA E ACEITA PELO PROPRIETÁRIO.**

Aceite expresso em 19/11/2026 para o commit
`80d92d20d0850426923b4a9fd4b92e670dfa9023`, baseado no relatório e nas três
capturas examinadas pelo proprietário e pelo revisor. A data, a fonte e o frescor
informam a ação explícita. O retorno escolhido permanece editável e independente
de novas observações da meta de política monetária. A entrada manual segue
disponível. O item 4 e os gates de R4-F operacional, R7 e 10.5-B permanecem.
A fase R6 continua aberta.

O recorte informativo da SGS 433 foi autorizado no complemento da ADR-029
e está registrado acima.

## 2026-11-19 — R6 / Jornada B, aporte planejado da meta

O proprietário resolveu a escolha do Caminho B e autorizou o recorte de
aporte dos presets previstos no contrato UX, sobre TSK-R6.1. Em Objetivo →
Meta cadastrada, o usuário pode copiar explicitamente o aporte nominal mensal
da meta em BRL para a premissa editável. A ação preserva horizonte e cadastro
e a análise continua explícita. O GET e POST existentes foram reutilizados.
Contrato no adendo de `PLANNING_UX_CONTRACT.md`. Evidências de 114 testes backend,
39 frontend e dois fluxos Playwright com API real descartável em `CURRENT_STATE.md`.

Estado `IMPLEMENTADO / VALIDADO / ACEITO FUNCIONALMENTE` em 19/11/2026 no
commit `114156f4f454a8c53a8401d3fe7187d0c0fa94cd`, pelo comportamento demonstrado
e relatado. O aceite fecha este recorte. A R6 continua aberta e o item 4 da fila
continua com os gates de R4-F operacional, R7 e 10.5-B preservados.

O recorte seguinte do Caminho B, referência opcional da meta Selic, foi
autorizado e entregue no registro acima.

## 2026-11-19 — repriorização limitada R6 / Jornada B

Registro anterior à aprovação específica e à entrega descritas acima.

O Caminho B autoriza um único consumidor elegível em 10.R6. A repriorização
está aprovada. O cartão da Jornada B ainda exige contrato específico para um
novo consumidor. Referência mensal Health, transferência declarada Planning →
FIRE e prévia MyProfit já têm entregas delimitadas. A experiência de metas
também já exibe o aporte planejado como dado cadastrado.

Entre as opções previstas, o uso explícito de um fato da meta como premissa do
cenário e as referências de premissas ainda dependem de contrato conforme
PLANNING_UX_CONTRACT.md §20. A documentação não estabelece precedência entre
essas opções. A capacidade sustentável 10.3.7-A segue adiada e a ligação
financeira Goal → FIRE exige reconciliação própria da ADR-025.

Próxima decisão da exceção: escolher o consumidor e aprovar seu contrato.
Se escolhido o uso do aporte cadastrado, o minicontrato deve definir ação de
cópia, semântica da premissa editável, comportamento na troca de meta e
independência do prazo cadastrado. Estado `BLOQUEADO — CONTRATO DO CONSUMIDOR
PENDENTE`. A ordem da fila R4-F e os gates R7/10.5-B permanecem vigentes.

## 2026-11-18 — aceite visual R4-G e próximo gate da fila

**R4-G / JORNADA C — INTEGRAÇÃO VISUAL DE `ProjectionExplanation` — ACEITA PELO PROPRIETÁRIO EM 18/11/2026.**

Aceite expresso das capturas desktop/celular do commit
b7b9dacde4c47edb4a776fd2aaca6ca6b947c711, limitado ao demo sintético Fake e
à apresentação de TSK-R6-AI-PLANNING-01. Pendências estéticas não bloqueantes
no contrato UX; não implementadas. Nenhuma fase inteira foi encerrada.

A próxima pendência da fila única permanece no item 4, R4-C/F activation
prerequisites + R4-G pilot specification: R4-C encerrada, mecanismos F1/P1–P5
isolados e piloto/demonstração delimitados não equivalem a R4-F operacional.
O alvo Perfil C está aprovado; custódia independente, referência e composição
operacionais concretas continuam pendentes de decisão/autorização. Sua
implementação está fora da autorização atual. Não há próximo incremento
funcional já desbloqueado para execução automática nesta fila.

Menor alternativa funcional prevista, sem executá-la: consumidor delimitado de
contexto R6 / Jornada B, na posição posterior ao piloto e anterior a R7, conforme
seu cartão. Exige contrato do consumidor e decisão expressa de repriorização
limitada. Health, Planning → FIRE e prévia MyProfit já aceitos não são novas
entregas. Não se define outro consumidor ou identificador por inferência.
Continuidade aguarda decisão de escopo R4-F ou daquele recorte R6. A sequência
e os gates R7/10.5-B permanecem vigentes; nenhuma infraestrutura foi iniciada.

## 2026-11-18 — R4-G, integração visual da explicação certificada

Recorte autorizado de R4-G / Jornada C, reutilizando TSK-R6-AI-PLANNING-01.
ProjectionExplanation consome presentation do endpoint demonstrativo existente,
preservando content original e publicando somente resposta Fake aprovada.
Contrato e estados no adendo de PLANNING_UX_CONTRACT.md. A fixture A foi gerada
pelo Engine/consumidor existentes e permanece restrita aos testes.

31 casos backend e 33 frontend aprovados, TypeScript, ESLint e build isolado de
38 rotas passaram. Oito fluxos Playwright em 798x676 e 390x844 demonstraram
disponibilidade, indisponibilidade, rejeição e erro, sem overflow ou rede externa.
Capturas e limites da demonstração em CURRENT_STATE.md. Zero novas chamadas LIVE,
permits operacionais ou dados pessoais. Nenhuma infraestrutura foi acrescentada.

Estado INTEGRADO / VALIDAÇÃO TÉCNICA APROVADA / ACEITO PELO PROPRIETÁRIO EM
18/11/2026. Próximo gate da fila descrito acima. R4-G inteira, R4-F
operacional, Perfil C, R7 e Portfolio
Intelligence mantêm seus gates e a fila oficial permanece vigente.

## 2026-11-18 — R4-G, apresentação certificada refinada offline

Refinamento autorizado no mesmo R4-G / Jornada C. O consumidor ganhou a
propriedade presentation, uma apresentação local dos fatos já validados,
preservando content como texto original. O demo existente mostra as duas
origens. BRL, porcentagem anual, nominal/real, composição e competências
receberam redação acessível. A semântica de datas ADR-020 foi confirmada.
O validador factual e o adapter permanecem no contrato anterior.

41 casos distintos aprovados e uma reexecução do guard final, zero rede
inesperada, zero LIVE, zero permits operacionais e zero credenciais reais.
Antes/depois, fontes, limitações e cobertura em CURRENT_STATE.md. A aprovação
factual histórica do segundo piloto permanece preservada. A apresentação local
foi validada com Fake e Gemini simulado, sem certificar nova qualidade do LLM.

Próximo incremento mínimo recomendado no mesmo R4-G / Jornada C é integrar
presentation à seção ProjectionExplanation no fluxo demonstrativo já existente,
mantendo referência, ação explícita, sessão e distinção de origem. Nenhuma UI
foi alterada neste recorte. R4-G inteira, R4-F operacional, Perfil C, R7 e
Portfolio Intelligence conservam seus gates. A fila oficial permanece vigente.

## 2026-11-18 — R4-G, segunda rodada LIVE sintética aprovada

Segunda rodada independente autorizada, r4g-a-dotenv-20261118-02, executada com
novo permit de uso único e a chave exclusiva do .env. O preflight manual e a
composição existente foram reutilizados, incluindo auditoria/P5 sintéticas e
validador factual. Nenhuma funcionalidade ou infraestrutura foi implementada.

Um GET e um POST, HTTP 200, models/gemini-3.5-flash-lite, APPROVED / factual
VALIDATED. Entrada 739 tokens, saída 599, total 1338, latência 2151 ms. Uma
tentativa, zero retry/fallback. Condição gratuita atestada pelo proprietário
para o projeto do .env, custo medido indisponível. INTENT/RESULT SUCCEEDED,
P5 VERIFIED, novo permit consumido e reabertura confirmados. Resposta integral,
fingerprint e limites em CURRENT_STATE.md. Nenhuma suíte histórica foi repetida.

Estado SEGUNDO PILOTO APROVADO PARA A SINTÉTICO, com utilidade qualitativa
pontual e limites de generalização. Próximo passo mínimo recomendado no mesmo
R4-G / Jornada C é avaliação qualitativa do proprietário e decisão sobre eventual
ampliação delimitada. Esta rodada está encerrada. A fila oficial, R4-G inteira,
R4-F operacional, Perfil C, R7 e Portfolio Intelligence mantêm seus gates.

## 2026-11-18 — R4-G, conflito de credenciais resolvido e rodada encerrada

O proprietário definiu GEMINI_API_KEY do .env raiz como fonte exclusiva do
laboratório e confirmou especificamente a gratuidade/elegibilidade desse projeto.
O carregador comum recusa ausência/ambiguidade e revalida a origem. O processo
filho filtra fontes GOOGLE_*/GEMINI_* e recebe a chave explícita no SDK.
Variável permanente Windows e precedência global da aplicação preservadas.
Doze casos distintos offline passaram, incluindo preflight P3/P4/P5 e permit.

Rodada r4g-a-dotenv-20261118-01 executou um GET autenticado de catálogo e um
POST ao modelo aprovado. HTTP 503 / PROVIDER_OVERLOADED encerrou a única
tentativa, sem resposta explicativa, retry ou fallback. INTENT/RESULT FAILED
confirmados, P5 VERIFIED e reabertura verificada. Evidências em CURRENT_STATE.md.
Estado LIVE EXECUTADO / INCONCLUSIVO. Gratuidade atestada pelo proprietário,
tokens e custo medido indisponíveis. Nenhuma utilidade do LLM foi avaliada.

Próxima decisão no mesmo R4-G / Jornada C é autorizar uma nova rodada sintética
delimitada ou encerrar a avaliação. A geração autorizada nesta rodada foi
utilizada. R4-G inteira, R4-F operacional, Perfil C, R7 e Portfolio Intelligence
conservam seus gates. A fila e o escopo das demais fases foram preservados.

## 2026-11-18 — R4-G, perfil LIVE sintético preparado e credencial divergente

Confirmação manual expressa do proprietário recebida sobre chave/projeto Free
Tier e elegibilidade gratuita. Foi preparada a composição delimitada de uso
único para A, sem ampliar operação financeira. Um preflight offline passou,
incluindo SDK simulado, INTENT/RESULT, P5 e limites de transporte. Evidências em
CURRENT_STATE.md e contrato em AI_AND_LLM.md. Os 132 testes não foram repetidos.

A rodada manual foi bloqueada antes da rede porque GEMINI_API_KEY herdada e
GEMINI_API_KEY do .env raiz têm valores diferentes. A recusa é do mecanismo
aprovado de credenciais, e ambas as fontes foram preservadas. GETs reais 0,
POSTs reais 0, sem avaliação de utilidade do modelo. Próximo requisito no mesmo
R4-G / Jornada C é alinhar as fontes à credencial verificada pelo proprietário.
Nenhuma nova frente de infraestrutura foi iniciada. R4-G inteira, R4-F operacional,
Perfil C, R7 e Portfolio Intelligence mantêm seus gates.

## 2026-11-18 — R4-G, primeira rodada LIVE A bloqueada por gratuidade

O proprietário autorizou uma geração sintética, até dois GETs de catálogo e
custo máximo USD 0.00. O preflight read-only confirmou runtime/SDK e presença
de credencial pelo mecanismo aprovado. A configuração privada de confirmação
da conta não está indicada. A gratuidade efetiva e elegibilidade do projeto
permanecem sem comprovação. Evidência em CURRENT_STATE.md.

Rodada r4g-a-20261118-preflight-01 encerrada antes de qualquer chamada autenticada,
com zero GETs de catálogo e zero POSTs. Não houve avaliação factual ou qualitativa
do modelo. O próximo requisito no mesmo R4-G / Jornada C é fornecer confirmação
privada vigente da correspondência chave/projeto e condição gratuita, preservando
os limites já autorizados. Nenhuma nova sequência de infraestrutura foi iniciada.
R4-G inteira, R4-F operacional, R7 e Portfolio Intelligence mantêm seus gates.

## 2026-11-18 — R4-G, permit certificado A validado em simulação

Recorte expressamente autorizado no item existente R4-G / Jornada C. O permit
Gemini existente recebeu binding canônico ao cenário A e reutiliza o journal
durável GeminiPlanningLab para consumo único. Guardas, auditoria e P5 permanecem
na composição anterior, com recusa do perfil sintético em LIVE. Contrato em
AI_AND_LLM.md e evidências em CURRENT_STATE.md. 23 casos distintos passaram.

Estado PERMIT LABORATORIAL A VALIDADO / LIVE AGUARDANDO AUTORIZAÇÃO. O próximo
passo é a decisão de autorizar uma geração sintética, abrangendo ativação do
perfil LIVE correspondente, modelo, conta/elegibilidade, consentimento e limites
de tokens/custo/prazo/dados. A execução real permanece bloqueada nesta entrega.
Nenhuma sequência adicional P5 foi iniciada. R4-G inteira, R4-F operacional,
R7 e Portfolio Intelligence conservam seus gates. Docker permanece em 10.11.

## 2026-11-18 — R4-G, reconciliação Gemini/Planning/P5 validada offline

O proprietário autorizou o recorte existente R4-G / Jornada C, reutilizando
R4-E/R6-AI-PLANNING-03 e TSK-R6-AI-PLANNING-01. As três incompatibilidades foram
reconciliadas exclusivamente com MockTransport, recibo certificado e P5 sintética.
O contrato e limites estão em AI_AND_LLM.md, evidências em CURRENT_STATE.md.
132 casos distintos passaram, incluindo 37 novos de integração e as regressões
Gemini/Fake afetadas. Uma fixture antiga ganhou a DACL sintética P1/P2 exigida.

Estado COMPOSIÇÃO GEMINI SIMULADA VALIDADA / LIVE PENDENTE. R4-G inteira não está
concluída. O caminho LIVE do cenário A continua bloqueado, com o permit anterior
vinculado à fixture compacta. O próximo recorte mínimo é autorizar a vinculação
laboratorial desse cenário ao permit existente, junto aos limites da rodada
única, condição de conta/modelo, consentimento e política de dados específicos.
Essa execução não foi autorizada aqui. Não há dependência de nova infraestrutura
P5 para essa decisão sintética. Perfil C operacional e R4-F continuam bloqueados.
R6, R7, Portfolio Intelligence e Docker 10.11 conservam seus estados e posições.

## 2026-11-17 — R4-G, preparação offline Gemini autorizada

O Perfil C foi aprovado como arquitetura-alvo para dados pessoais, conforme
adendo ADR-030. Sua implementação/custódia operacional continua bloqueada.
O proprietário autorizou preparar uma avaliação Gemini sintética no recorte
existente R4-G / Jornada C, reutilizando R4-E, R6-AI-PLANNING-03 e o consumidor
TSK-R6-AI-PLANNING-01. Nenhum identificador, fase ou fila nova foi criado.

SDK 2.34.0 validado em venv exclusiva, 59 casos distintos aprovados e dry-run
Fake/P5 certificado comprovado. Evidências e execução em CURRENT_STATE.md.
Candidato, limites propostos e ficha de avaliação em AI_AND_LLM.md.

Estado PREPARAÇÃO PARCIAL. O consumidor certificado e o runtime P5 recusam
Gemini. O adapter permite somente a fixture compacta de 120 meses/170000.00 BRL,
e o validador certificado rejeita paráfrases. O alvo A de 12 meses/62000.00 BRL
não compôs um dry-run Gemini/P5. Os guards foram preservados.

Próximo incremento mínimo recomendado neste mesmo recorte é reconciliar o
contexto/schema do adapter, a composição simulada P5 e a semântica de fidelidade
do consumidor existente, com testes offline de uma única explicação. Isso requer
autorização própria de reconciliação. Modelo/orçamento/consentimento LIVE continuam
decisão posterior. R4-F operacional, R7 e Portfolio Intelligence permanecem
bloqueados. R6 aceita, O1–O5 concretas e Docker 10.11 conservam seus estados.

## 2026-11-17 — R4-F, decisão de perfil P5 preparada

O modelo de ameaça e os perfis A/B/C foram propostos em seus proprietários
SECURITY_AND_GOVERNANCE.md e AI_AND_LLM.md. C é recomendado para uso pessoal
mantendo a referência fora da autoridade do writer. A continua Fake sintética.
B permanece proposta de garantia limitada que depende de aceitação explícita
e reconciliação P5. Nenhum mecanismo O1–O5 foi escolhido ou provisionado.

12 testes direcionados passaram, incluindo um teste novo de referência antiga
com assinatura válida, que produz INCOMPLETE e impede dispatch adicional.
Demais evidências e limitações em CURRENT_STATE.md. R4-F operacional, R7 e 10.5-B
permanecem bloqueados, com a Jornada C Fake já validada.

A próxima avaliação útil de modelo pode reutilizar o laboratório sintético
R6-AI-PLANNING-03/R4-E dentro do protocolo R4-G / Jornada C. Essa superfície tem
fixture fixa, auditoria durável e autorização laboratorial próprias, sem P5.
Uma rodada pequena exige nova autorização de provider/modelo, contexto sintético,
consentimento e tetos de chamadas/tokens/custo/prazo. A proposta não autoriza
execução, não altera a fila automaticamente nem libera o consumidor operacional.
A decisão de custódia P5 permanece separada da autorização de avaliação sintética.
O caminho Gemini exige preparar em ambiente laboratorial o SDK 2.34.0 já
declarado, atualmente ausente no runtime aprovado. Essa preparação e a chamada
dependem de autorização própria, sem instalação nesta tarefa.

## 2026-11-17 — R4-F / Jornada C, composição explicativa Fake comprovada

O proprietário autorizou uma explicação read-only de Planning com resultado
sintético certificado, runtime Fake e auditoria existente. O consumidor já estava
implementado sob o contrato TSK-R6-AI-PLANNING-01. Foi acrescentada somente a
prova de integração com P3/P4/P5, sem alteração de produção, API/UI ou Engines.
25 testes passaram, incluindo recusas de autorização/fidelidade, falhas duráveis,
rollback e referência sintética Ed25519 em processo separado. Evidências em
CURRENT_STATE.md, composição e exemplo em AI_AND_LLM.md.

Estado deste recorte EXPLICAÇÃO SINTÉTICA VALIDADA / FAKE ONLY. R4-F operacional,
R7 e 10.5-B conservam os gates. O1–O5 permanecem propostas. A fixture P5 sob o
mesmo SID não estabelece autoridade operacional independente.

O próximo requisito indispensável continua em R4-F / Jornada C, aprovar a
referência operacional confiável e sua custódia para este único consumidor.
Qualquer futura substituição do Fake exige ainda provedor elegível, finalidade,
contexto e autorização específicos. Esta prova não libera integração real nem
inicia outra sequência de infraestrutura. Docker permanece em 10.11.

## 2026-11-17 — R4-F, primeira fronteira portável de capacidade

O proprietário autorizou somente o desacoplamento P4 entre política e observação
Windows, no item existente R4-F / Jornada C. StorageObservation/assess separam
metadados e avaliação pura. O coletor nativo conserva P3 e measure mantém os
chamadores atuais. AIAuditSink/ReferencePort e contratos P1–P5 foram preservados.
41 testes direcionados passaram, incluindo política sem dependências nativas,
medição/journal Windows, concorrência e bloqueio antes de dispatch Fake.
Evidências em CURRENT_STATE.md e contrato de composição proposto em AI_AND_LLM.md.

Estado deste recorte IMPLEMENTADO / VALIDADO EM ISOLAMENTO. R4-F operacional
permanece BLOQUEADA, O1–O5 propostas e Linux operacional sem adaptador validado.
R7, Portfolio Intelligence e Docker 10.11 conservam seus gates e posições.

O próximo recorte mínimo continua na Jornada C de R4-F, definir a composição de
um único consumidor de explicação read-only sobre os ports existentes, com
finalidade/contexto mínimos e referência P5 confiável explicitamente escolhida.
A primeira prova deve usar Fake e dados sintéticos, sem criar nova sequência de
infraestrutura ou liberar provedores. A decisão sobre independência/custódia da
referência e qualquer implementação desse recorte exigem autorização própria.

## 2026-11-16 — R6 / Jornada B, prévia MyProfit implementada

**R6 / JORNADA B — PRÉVIA PATRIMONIAL MYPROFIT — ACEITA PELO PROPRIETÁRIO EM 16/11/2026.**
Manifestação expressa nesta conversa sobre o commit
78c3ede68eecfd9f06f82216536d5a0c519fc1c4. Este registro não acrescenta inspeção
visual ou execução de regressões e não encerra toda a R6.

O proprietário autorizou a repriorização delimitada da prévia patrimonial na
Projeção. PLANNING_UX_CONTRACT.md contém a extensão funcional aprovada. A GET
autenticada reutiliza o resolver ADR-023 e apresenta patrimônio, BRL, competência,
fonte e disponibilidade. O cálculo continua explícito e resolve a origem novamente.
Mudança entre prévia e cálculo fica visível. Formulários manual/Goal e Planning →
FIRE conservam seus contratos. Nenhuma fonte, Engine ou persistência foi criada.

68 testes backend, 127 frontend, Playwright desktop/mobile, TypeScript, ESLint,
build Next, compilação Python e diff --check passaram. Evidência em CURRENT_STATE.md.
Os cenários visuais usam apenas identidade, banco e patrimônio sintéticos.
Estado deste recorte é IMPLEMENTADO / VALIDADO TECNICAMENTE / ACEITO PELO
PROPRIETÁRIO. Os serviços da demonstração foram encerrados.

Esta exceção está limitada ao consumidor entregue. A fila oficial retorna aos
pré-requisitos operacionais R4-F, com decisão de perfil mínimo portável e escopo
próprio. O1–O5 continuam propostas. R4-F operacional permanece suspensa/bloqueada,
R6 inteira permanece aberta e os gates R7/10.5-B conservam seus estados.

## 2026-11-16 — estados reconciliados e fronteira de priorização

R4-F é a fase proprietária de F1/P1–P5. A fila de 28/10 já previa auditoria
durável, HMAC, custódia, retenção e recuperação como pré-requisitos de ativação.
Os mecanismos concretos foram aprofundados por autorizações sucessivas, com
validação isolada e checkpoints registrados em CURRENT_STATE.md. R4-C original
permanece encerrada. R4-F operacional permanece parcial e bloqueada.

Os registros datados preservam o estado de cada entrega. A fila e os cartões
abaixo foram reconciliados para refletir P1–P5 e os recortes R6 aceitos, sem
alterar a ordem aprovada. O1–O5 são propostas, incluindo a alternativa de serviço
Windows. Windows/Linux são objetivos de implantação do produto mono-usuário
local. Docker continua em 10.11, com entrada após estabilidade das fases backend.

A recomendação desta revisão é contratar um recorte determinístico da Jornada B
R6 para apresentar a prévia da fonte patrimonial já elegível na Projeção, antes
do cálculo. Há resolver ADR-023 e seleção de fonte na UI. Falta a prévia do fato.
Essa recomendação depende de aprovação de repriorização delimitada e contrato
do consumidor. Não constitui item executável novo nem libera Portfolio Intelligence,
expansão de fontes, Health, IA ou gates R7. A fila oficial continua em R4-C/F.

## 2026-11-16 — R4-F / P5 implementada em isolamento

P5 foi expressamente autorizada para checkpoints, backup e diagnóstico de
recuperação sintéticos. A composição P3/P4/Fake agora confirma a transição
independente antes do recibo durável. Backup SQLite, manifesto autenticado,
contenção e restauração em cópia conservam a ausência de replay e purge.
Contrato em AI_AND_LLM.md, evidências dos 56 testes em CURRENT_STATE.md.

P5 isolada está concluída dentro da fronteira declarada de referência confiável.
O próximo gate exige decisão sobre custódia operacional da autoridade/âncora,
persistência após reinício, canal autenticado e chaves de assinatura. Orçamentos
de backup/evidências e qualquer provisionamento real exigem autorização própria.
R4-F operacional continua bloqueada. R7 e Portfolio Intelligence mantêm os gates.
Nenhum provedor, dispatch, diretório real ou descarte foi liberado.

## 2026-11-16 — R4-F / P4 implementada em isolamento

Decisões P4-A/B do proprietário implementadas para composição P3 sintética.
Retenção-alvo de 24 meses civis sinaliza revisão e preserva histórico/chaves.
Capacidade de 1 GiB e alerta de 80% usam bytes inteiros e admissão conservadora
com reserva de RESULT. Contrato em AI_AND_LLM.md, evidências em CURRENT_STATE.md.
59 testes direcionados passaram, incluindo medição e concorrência Windows.

P4 isolada está concluída dentro do envelope documentado. Próxima decisão é P5
de preservação, arquivamento/descarte verificável e recuperação. Ainda será
necessária autorização específica de provisionamento real e aprovação dos demais
pré-requisitos operacionais. R4-F operacional, dispatch, R7 e 10.5-B continuam
bloqueados. Nenhuma política de backup, purge ou recuperação foi antecipada.

## 2026-11-14 — R4-F / P3 implementada em isolamento

O proprietário autorizou contrato e validação da raiz candidata privada de
auditoria, com provisionamento exclusivamente sintético. AI_AND_LLM.md contém
a fronteira e suas limitações. O sink existente recebe composição P3 explícita,
com P1/P2, diretório exclusivo, chaves separadas e auxiliares DELETE delimitados.
101 testes distintos direcionados passaram, incluindo NTFS e processos reais.
CURRENT_STATE.md registra resultados, falhas simuladas e limpeza manifestada.

P3 isolada está concluída. Adoção da localização real continua bloqueada por
autorização específica, sem diretório operacional provisionado nesta etapa.
Próximas decisões são P4 de retenção/capacidade e P5 de preservação/recuperação.
Somente após seus contratos e validações caberá decidir o provisionamento real
e os demais gates de habilitação. Nenhuma política de retenção, recuperação,
provider, dispatch, R7 ou Portfolio Intelligence foi liberada.

## 2026-11-14 — pendência de regressão SDK F1 encerrada

Sobre dcd26dac0308eabdf1fde2555275ab588a803b92, venv Python 3.14.0 descartável com
google-genai 2.34.0 permitiu concluir 43 testes Gemini e 29 Planning Gemini,
mais um F1 direcionado. Zero rede inesperada/LIVE e nenhum permit operacional.
Fixture Planning passou a manter os dois níveis de custódia dentro da raiz própria.
Validador Windows e guards preservados. CURRENT_STATE.md registra isolamento,
versões, avisos e a pendência de limpeza das 29 raízes sem manifesto inicial.

A regressão mockada está concluída. Retornar às decisões operacionais P3/P4/P5
com escopo e autorização próprios. Dispatch operacional, R7 e 10.5-B mantêm os gates.

## 2026-11-14 — continuação delimitada TSK-R4-F1, custódia Windows

P1/P2 autorizadas e implementadas no carregador privado, usando SID do processo,
AuthzAccessCheck e leitura com handles fixados. Perfil e limites em AI_AND_LLM.md.
191 testes nativos/F1/CF/R4 passaram. Duas regressões consumidoras Gemini com
MockTransport dependem do google-genai==2.34.0 ausente nos ambientes instalados;
CURRENT_STATE.md registra a limitação. Não houve instalação de dependências.

O incremento mantém o sink descartável, dispatch operacional bloqueado e P3/P4/P5
pendentes. Concluir a regressão SDK em ambiente isolado precede a próxima decisão
de localização/custódia operacional, retenção e recuperação. R7 e Portfolio
Intelligence mantêm os gates. Nenhuma fase ou arquitetura paralela foi criada.

## 2026-11-13 — exceção delimitada 10.R6 Planning → FIRE

O proprietário repriorizou expressamente esta continuidade determinística antes
do fechamento operacional R4-C/F. O consumidor implementado propõe somente
premissas USER_PROVIDED_SCENARIO, em memória, com revisão e confirmação no FIRE.
CURRENT_STATE.md registra o contrato de campos, validação e limitações.
O status funcional é implementado e ACEITO COM AJUSTES ESTÉTICOS FUTUROS pelo
proprietário em demonstração manual sintética de 13/11/2026. Revisão, confirmação,
edição do aporte e apresentação do resultado foram relatadas. A repetição da
mensagem de meta não alcançada fica para UX futura. CURRENT_STATE.md registra
as evidências e o encerramento dos serviços temporários.

Esta exceção conserva a ordem e os gates restantes. R4-C/F operacional continua
pendente, R7 permanece sem liberação e 10.5-B permanece pausado. A próxima tarefa
oficial continua vinculada aos pré-requisitos R4-C/F e sua autorização específica.
Nenhuma fase ou identificador novo foi criado. Aceitação humana deste recorte
concluída. Retorno recomendado à fila oficial R4-C/F, mediante escopo e autorização
próprios, preservando os gates de R7 e Portfolio Intelligence.

## 2026-11-13 — consulta visual real concluída e aceita pelo proprietário

Com nova autorização após a janela anterior sem interação, o observador existente
iniciou uma sessão real de 120,478110 segundos. POST 200, exatamente um GET 200
para 12/11/2026 e sondagens HEAD sem GET adicional. O proprietário relatou cartão
INCOMPLETE_OR_UNAVAILABLE / INVALID_AMOUNT, competência 11/2026 e preenchimento
manual disponível. CURRENT_STATE.md contém horários e evidências sanitizadas.

Sessão encerrada sem força, autorização fechada, 8084 livre e TCP recusado.
Certificados e configuração preservados, flags persistentes desligadas. O
proprietário confirmou a limpeza do cartão após a parada e aceitou a apresentação
visual observada. Evidência manual relatada, limitada ao cenário indisponível
demonstrado. Melhorias estéticas foram mencionadas como possibilidade futura,
com escopo ainda a definir. Nenhuma nova consulta, cálculo ou ativação foi programada.

## 2026-11-13 — tentativa real consumida e demonstração visual pendente

Após restabelecer Planning de HTTP 404 para 200 pelo reinício do frontend, o
proprietário confirmou a tela e a data solicitada. O observador aprovado iniciou
uma única janela operacional real. CURRENT_STATE.md registra preflight e horários.

O servidor encerrou automaticamente em 293,138462 segundos, sem força, com zero
HEADs, autenticações e GETs recebidos. Porta 8084 livre e TCP recusado depois do
encerramento. Não houve resposta financeira ou sessão autenticada para avaliar a UI.
Certificados e configuração preservados, Health e emissão persistentes desligados.

A correção e os testes sintéticos permanecem aprovados. A demonstração visual real
continua parcial, com aceitação humana pendente. Próximo passo é esclarecer pelo
relato do proprietário a interação durante a janela. Uma nova execução real exige
autorização específica. Nenhuma sessão foi reprogramada ou reativada.

## 2026-11-13 — observador com ambiente pré-configurado e socket sintético aprovado

O procedimento de observação foi corrigido em scripts/observe_health_read_only.py.
O supervisor define o ambiente antes de iniciar Python e delega ao CLI oficial.
Não altera Settings depois do import, guards, certificação ou backend financeiro.
CURRENT_STATE.md registra os três testes direcionados e os gates atuais.

A validação usou processo independente, WAL e certificado sintéticos, socket
loopback real, HEAD/POST/um GET, contador de recebimento e timeout sem interação.
O encerramento automático liberou a porta sem força. GET 401 também foi contado
em cenário independente. As fases de correção e validação sintética estão aprovadas.

O certificado operacional passou no preflight documental V1, com flags persistentes
desligadas. Frontend e backend convencionais foram restabelecidos. A demonstração
real aguarda conferência manual da data 12/11/2026 e prontidão após esse restabelecimento.
Nenhuma sessão real foi iniciada até este registro. A aceitação visual continua
dependente de manifestação expressa do proprietário.

A preparação terminou sem iniciar Health, com zero segundos e zero GETs reais.
O próximo passo é a conferência manual da tela restabelecida com data explícita
12/11/2026, antes de consumir a única tentativa operacional autorizada.

## 2026-11-12 — tentativa visual manual encerrada no startup

A nova autorização permitiu preparar os serviços sem Computer Use e executar
uma sessão Health de até cinco minutos com um único GET. Frontend e backend
convencionais ficaram disponíveis. O proprietário relatou login convencional
manual, orçamento visível e data-base 12/11/2026 preenchida.

O startup Health foi recusado antes de abrir 8084 porque o observador temporário
do agente carregou Settings antes da configuração de processo feita pelo CLI.
O guard recebeu Health desligado. CURRENT_STATE.md registra preflight, causa,
limites de evidência e encerramento.

A ordem do observador foi ajustada em memória e verificada em teste sintético
sem socket. Nenhum código produtivo foi modificado. A tentativa terminou com
zero segundos de sessão e zero GETs Health, sem repetição operacional. Os serviços
temporários foram encerrados. A avaliação visual real permanece pendente.

Próxima ação depende de nova autorização de execução, mantendo o script existente,
carregamento de configuração na ordem correta, preflight atual e sessão convencional
válida. A autorização encerrada não libera retry automático ou novas consultas.

## 2026-11-12 — remediação das sondagens concluída em ambiente descartável

A autorização de correção foi executada com HEAD dedicado e consulta financeira
explícita. CURRENT_STATE.md reúne os resultados e os recibos de contagem sanitizados.
SECURITY_AND_GOVERNANCE.md estabelece o alcance do HEAD e a preservação dos guards.

O fluxo agora segue Conectar Health local → HEAD → Autenticar Health → POST →
Consultar referência Health → um GET. Polling, detecção de outra janela e verificação
anterior à cópia usam exclusivamente HEAD. O POST não carrega contexto. Uma proteção
local síncrona impede duplicação da ação de consulta. Falha não provoca retry.

O backend descartável comprovou zero GET até a ação de consulta e exatamente um
até o desligamento/logout, em desktop e mobile. Cenários independentes cobriram
expiração, erro contado, token anterior, indisponibilidade, INVALID_AMOUNT/null,
zero legítimo, Pierre, edição manual e R6.5. A alteração não reabre os cálculos,
o modelo de metas ou os contratos de certificação.

O bloqueio técnico específico das sondagens GET está resolvido. Health e emissão
operacionais permanecem false, com caminho Health persistente ausente. Nenhuma nova
consulta real ou demonstração operacional foi executada nesta entrega.

Próxima decisão é autorizar a demonstração visual real com preflight atualizado,
janela e período definidos e uma única ação Consultar referência Health. A existência
do código validado não autoriza iniciar essa sessão automaticamente. Disponibilidade
dos serviços e validade do certificado deverão ser conferidas no preflight futuro.
A aceitação visual humana da demonstração permanece pendente.

## 2026-11-12 — demonstração visual bloqueada antes da ativação

O proprietário autorizou uma demonstração visual real de até cinco minutos e
no máximo um GET ao endpoint de contexto, incluindo negativas e erros na contagem.
O preflight identificou incompatibilidade concreta com as sondagens GET existentes.
CURRENT_STATE.md registra a evidência e as verificações parciais.

Conectar Health local já envia um GET sem token e recebe 401 antes de pedir senha.
A autenticação bem-sucedida seria seguida de outro GET para obter a referência.
O efeito conectado ainda envia sondagens GET periódicas. Embora o 401 não consulte
fontes, o limite HTTP aprovado conta essa requisição. O gate permanece bloqueado.

Nenhuma sessão foi iniciada, nenhum login foi enviado e nenhum GET real foi
executado. A aceitação visual humana permanece pendente. As flags continuam false,
o caminho Health persistente permanece ausente e a porta 8084 está sem listener.
As portas 3000 e 8080 também estavam sem listeners no preflight.

Próxima entrega candidata é remediação descartável da sondagem de disponibilidade,
por método sem GET financeiro, preservando X-Health-Session, guards e CORS.
Sua validação deverá contar todos os GETs ao endpoint e assegurar uma única
consulta no fluxo visual completo. Essa proposta não foi implementada nesta
autorização de demonstração. Nova execução real exigirá os gates satisfeitos
e autorização própria. Certificados e código produtivo permanecem preservados.

## 2026-11-12 — transporte visual Health entregue, operação real desligada

A autorização específica de integração visual foi executada com bancos,
identidades e certificados descartáveis. Evidências e resultados exatos estão
em CURRENT_STATE.md. Os limites do transporte e da sessão pertencem a
SECURITY_AND_GOVERNANCE.md.

O fluxo Planning → Objetivo → Meta cadastrada → Distribuir orçamento oferece
Conectar Health local, autenticação separada e referência contextual. Reutiliza
diretamente os dois endpoints dedicados em 127.0.0.1:8084. A conexão depende de
sessão temporária previamente autorizada e iniciada pelo operador. O navegador
não inicia servidor nem concede capacidade financeira.

Estados desligado, autenticação, carregamento, acesso negado, expiração,
referência elegível, zero e indisponibilidade são distintos. INVALID_AMOUNT
preserva null e explica a validação recusada pela fonte. Não presume causa
temporal. Cópia é explícita e exige confirmação quando substitui orçamento.
O usuário pode editar a hipótese, com USER_OVERRIDE, e solicitar R6.5 normalmente.
Nenhuma consulta, cópia ou cálculo é disparado ao montar o cartão.

O transporte não usa proxy, persistência de JWT Health ou fallback Pierre.
Sondagens sem token conferem a mesma janela sem repetir fontes financeiras.
Logout, troca de contexto, expiração, fechamento e negativa descartam o estado.
O encerramento efetivo continua a cargo do processo dedicado, com recusa de
JWT anterior em nova janela. Defaults e certificados operacionais foram preservados.

Próxima entrega candidata é a demonstração visual real, sujeita a autorização
expressa própria e certificado válido. Sua aceitação humana permanece pendente.
Nenhuma nova consulta financeira real foi realizada nesta etapa. A indisponibilidade
do piloto anterior continua sem diagnóstico financeiro adicional autorizado.

## 2026-11-12 — piloto backend aprovado com referência indisponível

Estado PILOTO HEALTH REAL APROVADO COM REFERÊNCIA INDISPONÍVEL — SESSÃO ENCERRADA.
O proprietário solicitou nova tentativa única após esclarecer o identificador da
conta local FinAnalytics. O login read-only retornou HTTP 200, seguido de uma
única consulta Health autorizada, também HTTP 200, para 12/11/2026. A sessão
durou 3,384629 segundos. CURRENT_STATE.md contém os horários e as evidências.

Competência 2026-11, origem FINANCIAL_HEALTH/DERIVED/CONSOLIDATED_HEALTH.
A resposta preservou value=null, availability=INCOMPLETE_OR_UNAVAILABLE,
eligible=false, motivo INVALID_AMOUNT e freshness=null. O fechamento não foi
confirmado pela resposta. O resultado sustenta consulta funcional com referência
indisponível. Não houve nova consulta para investigar o valor de origem.

Dois snapshots de usuário/last_login_at coincidiram. As duas conexões mode=ro
fecharam com total_changes=0 e zero SQL de escrita. Certificados, geração e .env
conservaram seus hashes privados. Autorização fechada, processo terminado, zero
listeners em 8084 e defaults desligados foram conferidos. Não houve cópia,
alteração de metas/orçamento ou R6.5 operacional.

### Próxima entrega candidata, sem execução automática

Preparar o transporte visual temporário dos dois endpoints Health dedicados,
preservando a API convencional usada por metas e R6.5, o login read-only e o
desligamento. Validar primeiro com dados descartáveis, incluindo exibição clara
de INVALID_AMOUNT/null e ação de cópia inelegível. A preparação de interface e
qualquer nova demonstração real dependem de autorização específica do proprietário.

A consulta real única desta execução foi consumida. Novas leituras, outros
períodos e investigação operacional do valor não estão autorizados automaticamente.
O certificado existente continua sujeito à expiração em 19/11/2026 às
11:49:44.984631 America/Bahia. Não há renovação automática. O piloto backend
aprovado mantém Health desligado por padrão e não libera produção ou IA LIVE.

## 2026-11-12 — piloto real interrompido no login, sem consulta Health

Estado PILOTO HEALTH REAL BLOQUEADO — AUTENTICAÇÃO HTTP 401 — SESSÃO ENCERRADA.
O proprietário executou manualmente a entrada segura em PowerShell visível.
O certificado Health e os metadados do preflight foram aceitos, e a sessão dedicada
durou 2,535910 segundos. Houve uma autenticação, recusada com HTTP 401, e zero
consultas financeiras. CURRENT_STATE.md registra horários, recibos e verificações.

O procedimento respeitou a interrupção imediata. Não repetiu senha, login ou GET.
O observador registrou uma conexão mode=ro, total_changes=0 e zero SQL de escrita.
Autorização fechada, processo terminado, nenhum listener em 8084 e flags reais false.
Pierre, certificado Health, geração e .env conservaram seus hashes privados.

### Próxima decisão mínima

Confirmar localmente o identificador cadastrado usado pelo login do FinAnalytics,
sem enviar credenciais pelo chat. A resposta 401 não distingue identificador
inexistente e senha inválida. Esta execução não realizou consultas complementares
para descobrir o identificador nem testar alternativas.

Quando estiver pronto, o proprietário deverá autorizar especificamente uma nova
tentativa única de autenticação e, em caso de sucesso, uma consulta Health para a
data delimitada. O limite de uma sessão desta tentativa já foi utilizado. A recusa
401 não autoriza retry automático. Reutilizar o certificado existente somente
dentro de sua validade, com preflight temporal e sem emissão/revisão automática.

A demonstração visual real permanece posterior à consulta backend bem-sucedida.
O transporte dedicado Health continua separado da API convencional de metas/R6.5.
Nenhuma integração frontend ou alteração de CORS foi realizada nesta tentativa.

## 2026-11-12 — piloto autorizado, execução pendente de credenciais locais

Estado PILOTO HEALTH REAL BLOQUEADO ANTES DA ATIVAÇÃO / SESSÃO NÃO INICIADA.
O proprietário autorizou uma sessão local de até cinco minutos em 127.0.0.1:8084
e uma única consulta para as_of_date=2026-11-12. Não existe nova pendência genérica
de autorização para esses parâmetros. O preflight técnico e do certificado passou.
CURRENT_STATE.md registra a tentativa e o encerramento confirmado.

A entrada local de credenciais não foi concluída. Foram realizadas zero
autenticações e zero consultas financeiras. O controlador de entrada foi encerrado
pelo agente, sem deixar servidor ou ativação pendente. Flags reais permanecem false,
caminho Health persistente ausente e certificados/seleção Pierre preservados.
Não há resultado operacional de disponibilidade, competência, valor ou proveniência
a interpretar nesta tentativa. O smoke dos observadores utilizou somente dados
descartáveis e não substitui a autenticação nem a consulta real autorizada.

### Próxima ação mínima

Retomar a entrada local segura quando o proprietário estiver disponível para
preenchê-la. Revalidar somente as condições temporais do preflight e executar a
única sessão pelo comando existente, com --minutes 5 e --port 8084, após a entrada
ser concluída. O certificado existente continua sujeito à expiração registrada
em 19/11/2026 às 11:49:44.984631 America/Bahia. Divergência ou expiração recusa
execução, sem emissão/revisão automática. Preservar autenticação read-only, uma
consulta, ausência de retry financeiro e encerramento imediato.

A demonstração visual permanece posterior ao piloto backend. Sua preparação deve
delimitar o transporte Health dedicado, preservando a API convencional de metas e
R6.5. Nenhuma alteração de frontend, CORS ou proxy foi executada nesta tentativa.

## 2026-11-12 — guards e sessão Health preparados para autorização futura

Estado GUARDS HEALTH PREPARADOS E VALIDADOS — ATIVAÇÃO OPERACIONAL DESLIGADA.
Baseline develop ee4b2ab259b5d57285dc5eee5486e384f0af89d8. A preparação dos guards,
seleção privada e desligamento foi expressamente autorizada. A demonstração
utilizou somente bancos, identidades e certificados descartáveis.
CURRENT_STATE.md registra 176 testes backend, 26 verificações Playwright desktop/mobile,
compilação e estado final. SECURITY_AND_GOVERNANCE.md contém as condições de segurança.

O factory Health é explicitamente opt-in, separado do startup normal. Um objeto
finito por aplicação autoriza somente o consumidor certificado, com snapshot
read-only, assinatura/escopo atuais e runtime corrigido. A seleção por processo
preserva Pierre. Desligamento e token restrito de sessão anterior foram testados
com o mesmo JWT ainda dentro da validade. O endpoint mantém GOAL e allowlist
HEALTH_SAVINGS_AMOUNT. Campos indisponíveis, zero e proveniência seguem seus contratos.

### Procedimento mínimo futuro, condicionado a autorização específica

Esta entrega não executou o procedimento abaixo com dados reais. Antes de qualquer
sessão futura, obter autorização da janela e confirmar que o certificado continua
válido. O certificado existente expira em 19/11/2026 às 11:49:44.984631 America/Bahia.
Uma expiração exige decisão própria para nova emissão, sem renovação automática.

Em processo próprio, na raiz do repositório, usar o runtime corrigido e o caminho
privado aprovado. O comando somente poderá ser executado após essa autorização.

```powershell
$healthPython = Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
$healthCertificate = Join-Path $env:LOCALAPPDATA 'FinAnalytics\security\personal-ledger\health-issuance-20261112T144941Z-03694f47\health-certificate-v1.json'
& $healthPython -m scripts.start_health_read_only --authorize-operational-health-session --certificate-file $healthCertificate --minutes 15 --port 8084
```

1. Preservar o backend normal e sua configuração. A sessão dedicada escuta somente
   127.0.0.1:8084 e expõe os dois endpoints Health existentes.
2. Autenticar pelo POST /api/v1/planning/goals/budget-context/session, em cliente HTTP
   local autorizado, com credenciais somente no corpo privado da requisição.
   Não registrar senha ou token em logs, scripts versionados ou evidências públicas.
3. Usar a sessão restrita para GET /api/v1/planning/goals/budget-context com as_of_date
   explícita, dentro do escopo autorizado. A cópia de referência e cálculo R6.5
   continuam ações do usuário. O JWT Health não autoriza APIs convencionais/R6.5.
4. Encerrar com Ctrl+C exclusivamente o processo temporário. Confirmar término do
   processo/listener. Nova consulta deve sofrer recusa de conexão. Se a janela
   apenas expirou e o processo permanece vivo, os endpoints retornam 503.
5. Confirmar os defaults no backend normal e a ausência do processo temporário.
   Remover variável do terminal isoladamente não muda Settings já carregado.

O frontend atual conserva sua URL de API. A instância dedicada não substitui a API
convencional usada por metas e R6.5. O E2E validou a interface com roteamento de
transporte exclusivamente descartável e R6.5 em sessão convencional sintética
separada. Nenhum redirecionamento operacional do navegador foi instalado. Uma
futura demonstração visual real deve delimitar o transporte Health dedicado sem
redirecionar as demais APIs ou ampliar o JWT restrito.

Continuam pendentes a autorização específica do piloto e sua janela, e a seleção
temporária do transporte para eventual demonstração visual real. Nesta entrega,
flags reais permaneceram false, caminho Health persistente ausente, certificados
preservados e zero endpoint Health operacional executado. Nenhuma emissão real,
escrita financeira, importação, Engine, migração, seed, LIVE, dispatch, permits,
push ou deploy. Os registros abaixo preservam os estados históricos anteriores.

## 2026-11-12 — certificação Health concluída, ativação ainda pendente

Estado CERTIFICADO HEALTH EMITIDO E VALIDADO — HEALTH DESABILITADO.
Baseline develop 310de6f14fe66bda3bfce4415d4f77da263465da. O proprietário aprovou
a revisão health-review-20261112T025305Z-0590bb3f e autorizou uma emissão exclusiva
Health por sete dias. Inventário, titularidade, seis contas, preparação HMAC e
vínculos atuais corresponderam integralmente. O emissor V1 existente produziu
exatamente um certificado com health.goal_budget.read e o verificador independente
confirmou assinatura, prazo e escopo. A operação utilizou aplicação já parada,
diretório novo privado e opt-in restrito ao subprocesso emissor, encerrado ao final.

CURRENT_STATE.md contém destino e horários efetivos. SECURITY_AND_GOVERNANCE.md
registra os controles e o uso de cópia declaratória privada da revisão aprovada,
preservando o original e sua prova. Certificado Pierre, capacidades anteriores,
geração, revisões e .env permaneceram intactos. A evidência privada inclui hashes,
proveniência e validação independente. Verificações direcionadas foram aprovadas.
Código, frontend e contratos financeiros permaneceram sem alterações nesta entrega.
As suítes de 292 casos backend e 20 fluxos E2E anteriores conservam seu caráter histórico.

### Próxima decisão mínima, sem execução automática

Autorizar separadamente a preparação dos guards do consumidor para uma janela local
de consulta Health restrita e seu procedimento de desligamento. O certificado é uma
pré-condição atendida dentro de sua validade de sete dias. Continuam pendentes

- Seleção privada reversível do arquivo Health. LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE
  permanece ausente na configuração persistente, sem fallback para Pierre.
- Adequação explicitamente autorizada dos guards Health que ainda exigem banco
  descartável, mantendo finalidade GOAL, allowlist HEALTH_SAVINGS_AMOUNT, titularidade,
  certificado específico e conexão read-only sob Política B.
- Autorização própria da futura janela de ativação/consulta e prova de desligamento.
  PLANNING_HEALTH_READ_ONLY_ENABLED e LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED permanecem false.

Esta entrega encerra a emissão solicitada. Nenhum endpoint Health operacional foi
executado. Expiração exige nova decisão para qualquer emissão posterior, sem
renovação automática. Os registros abaixo preservam a fila histórica anterior.

## 2026-11-12 — nova revisão Health e remediação delimitada V1

Estado REVISÃO GERADA E VERIFICADA — PENDENTE DE CONFIRMAÇÃO HUMANA / EMISSOR
PREPARADO POR OPT-IN / EMISSÃO REAL BLOQUEADA / HEALTH DESLIGADO. Baseline develop
965bb3199d09d6a668c4cf6ff6eafce05b634246, sem mudanças versionadas preexistentes.
O proprietário autorizou nova revisão privada, leituras mínimas V1 e alterações
de emissor/seleção, com testes exclusivamente descartáveis. Emissão real, alterações
em certificados/geração e ativação do consumidor continuam fora desta entrega.

### Nova revisão operacional

Artefato sob %LOCALAPPDATA%/FinAnalytics/security/personal-ledger/
health-review-20261112T025305Z-0590bb3f/review.json. Preparado em
11/11/2026 23:53:09 America/Bahia, 12/11/2026 02:53:09 UTC. A origem foi o banco
operacional certificado, pelo runtime corrigido sqlite3541-py314-20261111T221135Z.
Seis contas permaneceram correspondentes ao certificado/revisão anterior. Contagens
e digest atuais diferem do histórico em transaction_count, audit_count e
legacy_identity_digest. Os valores dessas comparações permaneceram privados.

scripts.certify_local_ledger prepare reutilizou reviewed_inventory/inventory V1.
O novo ledger_review_session abre mode=ro com query_only/authorizer, BEGIN explícito,
NullPool e fechamento controlado. O modo de preparo Health, selecionado por
--capability health.goal_budget.read, exige âncora V1, identidade física e titular
ativo antes do inventário. A revisão efetivamente criada teve esses vínculos
conferidos. O preparo legado conserva o bootstrap de revisão pendente sem certificado
prévio, com titular único, sem conceder capacidade ou autorização Health.
As colunas permitem apenas users.id/is_active,
accounts.provider/external_id/name e os metadados exatos de identidade/referência
de transactions/categories/governance_audit_log já exigidos pelo inventário V1.
Os demais campos, funções, DML, DDL, TEMP, ATTACH e PRAGMAs mutáveis ficam recusados.
Uma transação mantém coerência entre titularidade, contas, contagens e digests.

Snapshot coerente permite preparar rascunho enquanto serviços continuam ativos.
O horário registra essa observação e não promete atualidade indefinida. Alteração
de identidade/auxiliares ou perda da transação provoca recusa controlada. Emissão
futura exige revalidar revisão contra inventário atual. A regra de parada da
aplicação para emitir/revogar permanece. Nenhum serviço operacional foi encerrado.

Destino novo criado com ACL owner/SYSTEM antes da gravação, abertura exclusiva e
verificação do JSON persistido. Um segundo processo executou verify-review, sem
reconsulta financeira. A prova de preparação, os vínculos com certificado/instalação,
as seis contas e as declarações pendentes foram conferidos. Certificado Pierre,
instalação e revisões anteriores mantiveram SHA-256. Total_changes=0 na sessão.
Nenhum banco foi copiado ou modificado por SQL. Bookkeeping SQLite segue a Política B.

### Formato e confirmação humana

Revisão V1 mantém os fatos e três campos declaratórios existentes. A extensão
opcional preparation registra version=1, prepared_at, inventory_digest original
e prova de integridade sobre os fatos e horário. Essa prova usa fingerprint/HMAC
existente em domínio próprio, sem alterar o digest financeiro ou o certificado V1.
reviewed_facts exclui declarações e preparation ao comparar com inventário atual.
Revisões antigas continuam utilizáveis pelo fluxo legado, sujeitas aos mesmos checks.

connection_evidence, cada account_confirmations.evidence e os registros de colisões
foram gerados como PENDING OWNER REVIEW. Não houve transferência automática das
evidências antigas, approved=true ou declaração de aprovação. O proprietário deve
confirmar titular/conexão, cada conta e relações de colisão indicadas no documento.
Mudanças nesses campos humanos não alteram a prova dos fatos capturados. A emissão
valida separadamente todas as declarações e a igualdade com o snapshot corrente.

### Emissor preparado, mantendo emissão operacional desabilitada

LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED foi acrescentada com default false. A via
operacional exige essa configuração e --authorize-operational-health-issuance,
além de --confirm-reviewed-accounts/--confirm-reviewed-connection, revisão com
preparação válida/evidências completas e inventário atual exatamente igual.
Também exige development, ledger habilitado, SQLite 3.54.1, âncora V1 válida,
titular ativo, vínculos/universo preservados, sessão query_only com transação ativa
e prazo finito de 1 a 30 dias. Capacidade única permitida health.goal_budget.read.
Capacidade mista/desconhecida ou confirmação Health para init/revoke/Pierre é recusada.

Sem confirmação operacional explícita, Health conserva a exigência de banco
descartável. A flag isolada não muda isso. O destino Health deve ser absoluto,
novo e diferente do certificado Pierre. write_new recusa sobrescrita. Nenhuma
flag foi habilitada na instalação real e nenhuma ação certify foi executada nela.

### Seleção Health/Pierre

LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE foi acrescentada com default None. resolve_scope
passa a capacidade ao verificador V1 existente. Health seleciona somente esse caminho,
com certificado exclusivo de sua capacidade. Não há fallback para Pierre.
Pierre conserva LOCAL_LEDGER_CERTIFICATE_FILE, read/import/governance.write/history
e seus contratos. O caminho antigo e seu arquivo real permaneceram intactos.
Não há mutação de configuração entre requisições ou segundo ledger/verificador.

O CLI seleciona o destino da capacidade emitida. Assim a futura emissão em processo
isolado pode definir seu arquivo Health novo sem alterar a seleção Pierre do backend.
Essa configuração real permanece ausente. Guards de endpoint/reader/resolve_scope
Health continuam restritos ao descartável. Preparar o emissor não habilita leitura
operacional. O backend operacional não foi reiniciado, portanto carregará as mudanças
na próxima inicialização autorizada. O CLI em processo novo já usa a implementação.

### Testes e E2E

292 casos backend distintos aprovados nas seleções pertinentes, com zero falhas

- 39 de preparação/proveniência, guard de emissão operacional e seleção por consumidor.
- 24 do contrato de escopo certificado Health.
- 229 de compatibilidade Pierre/V1 e autenticação read-only.

Cobertura inclui revisão atual/obsoleta, vínculo/digest/universo divergentes, pendência
humana, recusa de sobrescrita, preservação de artefatos, emissão sintética exclusiva,
ausência de autorização/flag, capacidades indevidas, geração e isolamento entre
consumidores. Falha na validação final do snapshot impediu publicar revisão ou
certificado. Um escritor sintético confirmou uma conta durante a leitura WAL. A
revisão manteve o snapshot original e uma sessão seguinte observou a alteração.
Nenhum teste utilizou banco, identidade, chave ou certificado operacional.

Playwright aprovou 20 fluxos com backend descartável real em 798×676 e 390×844.
O frontend local existente foi reutilizado somente como interface. Antes da rede,
todas as rotas API do navegador foram direcionadas a 127.0.0.1:8083, com service
workers bloqueados e demais origens recusadas. O backend aplica proteção de caminhos
descartáveis antes de SQLite. Nenhum endpoint Health operacional foi executado.
Foram verificados login restrito/recusa, referência/cópia/edição, R6.5 em sessão
convencional sintética, certificado ausente/insuficiente, desligamento, logout,
limpeza, ausência de overflow/requisições externas e leitura Pierre preservada
após ausência do certificado Health. Capturas sintéticas desktop/mobile foram
inspecionadas. O backend de teste foi encerrado e os serviços reais preservados.

Evidências E2E descartáveis em %LOCALAPPDATA%/Temp/finanalytics-disposable-1jxlkezd,
com results.json e capturas sintéticas. Playwright usou Chromium instalado 1228,
selecionado explicitamente, após o pacote solicitar um binário 1234 ausente. Nenhum
navegador foi instalado/atualizado. Compilação Python e git diff --check aprovados.
Frontend permaneceu sem alterações, com build dispensado. Avisos de depreciação
existentes foram registrados pelos testes, sem falhas.

### Última decisão de certificação, sem execução automática

1. O proprietário deve conferir a revisão privada indicada, incluindo conexão,
   seis contas e colisões, e confirmar sua aprovação. O documento permanece pendente.
2. Definir e autorizar explicitamente uma emissão exclusiva Health, seu prazo e
   destino privado novo. Usar o runtime corrigido e o procedimento V1 com a aplicação
   parada na janela própria de emissão. A janela de atualização SQLite anterior
   foi encerrada e não cobre essa futura operação.
3. No processo emissor autorizado, definir temporariamente a configuração de emissão
   e o caminho Health exclusivo. Revalidar fatos/proveniência, evidências humanas,
   vínculos, inventário atual e ausência do destino. Emitir com as três confirmações
   CLI, mantendo o certificado Pierre e sua configuração preservados.
4. Validar o novo certificado sem ativação. Health permanece desligado até autorização
   própria para seus guards operacionais e consulta real. Nenhuma dessas operações
   posteriores foi executada nesta entrega.

Estado final real confirmado por Settings novo em processo independente
PLANNING_HEALTH_READ_ONLY_ENABLED=false, LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=false,
LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE=None. Zero certificado operacional emitido,
renovado, substituído ou revogado, rotação de geração, escrita financeira, Engine,
importação, migração, seed, LIVE, dispatch, permits, push ou deploy.

## 2026-11-11 — preparação da certificação operacional Health/Planning

Estado PREPARAÇÃO CONCLUÍDA / EMISSÃO OPERACIONAL BLOQUEADA. Baseline develop
a66c4791e37edd10eb2a963a6b1e3f8a978210ba, sem alterações versionadas preexistentes.
Autorização do proprietário limitou a leitura operacional a vínculos, universo de
contas e metadados necessários à comparação da revisão V1. Nenhuma emissão, renovação, revogação,
alteração de geração/revisão, ativação Health ou chamada do endpoint operacional
foi executada. Esta entrega atualiza os gates Health registrados após a troca SQLite.

### Método efetivamente utilizado

O runtime sqlite3541-py314-20261111T221135Z/env/Scripts/python.exe carregou Python
3.14.0 e SQLite 3.54.1 da DLL própria base/DLLs/sqlite3.dll. A inspeção ocorreu pelo
caminho de operador offline V1, separado do consumidor Health desabilitado.
read_certificate verificou assinatura HMAC e restrições atuais do sidecar configurado.
O vínculo database_identity foi comparado antes de qualquer conexão SQL. O usuário
do certificado foi submetido ao SingleTenantUserScopeGuard e à verificação de ativo.
Nenhum login convencional, acesso a senha/hash, token ou chamada de provedor ocorreu.

Conexão sqlite3 mode=ro, query_only=ON, SQLAlchemy Core/Session com NullPool,
authorizer restritivo reutilizado e allowlist adicional de colunas. Única transação
BEGIN com snapshot compartilhado entre titularidade e contas. As colunas permitidas
foram users.id/is_active, accounts.provider/external_id/name e os metadados exatos
de transactions, categories e governance_audit_log descritos abaixo. A comparação
usou reviewed_inventory/inventory existentes no mesmo snapshot. Outros campos e
tabelas, escritas, DDL, TEMP, ATTACH e alterações de PRAGMA ficaram recusados.
Valores, descrições e payloads de auditoria permaneceram bloqueados. resolve_scope
Health e issue_certificate ficaram sem execução operacional. Seus guards
descartáveis permaneceram intactos.

A abertura exigiu banco existente e, para WAL, auxiliares existentes válidos.
Identidades técnicas dos arquivos foram conferidas antes/depois da abertura e ao
encerrar. A identidade certificada do banco foi revalidada. Total_changes=0,
query_only=1 e transação ativa foram conferidos antes do fechamento controlado.
Não houve conexão de escrita, checkpoint, manutenção SQLite, parada de serviços,
manipulação de auxiliares ou configuração operacional. Efeitos normais de wal-index
seguem os limites da Política B. Essa evidência delimita a sessão inspecionada.

### Resultado operacional sanitizado

- Titular certificado corresponde ao único usuário armazenado, ativo. Instalação,
  geração, identidade física do banco e fingerprint da conexão conferiram.
- Universo de seis contas elegíveis no modelo personal-local V1, com identidades
  compostas exatas e nomes correspondentes ao certificado/revisão. Zero adições e
  zero remoções. Nenhum identificador, nome bancário, saldo ou valor foi publicado.
- Certificado configurado V1 com assinatura/validade reconhecidas, sem revogação
  segundo flag assinada e geração vigente. Emitido em 01/11/2026 16:31 e válido até
  01/12/2026 16:31 America/Bahia. Capacidades read, import, governance.write e history.
  health.goal_budget.read ausente. Esses dados foram revalidados nesta execução.
- review.json corresponde ao digest base assinado e às declarações de contas,
  colisões e conexão do certificado. review.pre-transfer.json tem o mesmo digest
  base, mas declarações diferentes. A seleção inicial recusou a ambiguidade antes
  de abrir SQLite. A seleção foi refinada por correspondência exata das declarações,
  testada e então usada na inspeção. As duas revisões permaneceram preservadas.
- Certificado, instalação e revisões foram comparados por SHA-256 antes/depois,
  com conteúdo preservado. Hashes privados e inventário integral ficaram em memória.
- Revisão classificada B — DESATUALIZADA. Os vínculos e metadados de contas conferem.
  O inventário atual completo diverge em inventory.transaction_count,
  inventory.audit_count e inventory.legacy_identity_digest. Contagens e digests
  privados foram comparados somente em memória. Nenhum valor financeiro ou causa
  das alterações foi inferido. Nova revisão confirmada é necessária à próxima emissão.
- A inspeção inicial limitada a contas ficou inconclusiva quanto à revisão completa.
  A comparação foi concluída com os metadados V1 necessários já abrangidos pela
  autorização de compatibilidade. O resultado final acima substitui essa avaliação
  preliminar. Nenhuma nova autorização ou ampliação financeira foi presumida.

### Dependências materiais identificadas

1. O emissor reviewed_inventory inclui metadados de transações
   (provider/external_id/account_provider/account_external_id), categorias
   (provider/name) e auditorias (id/provider/external_id), suas contagens e digest.
   issue_certificate exige igualdade exata com a revisão, excetuando os três campos
   declaratórios. A comparação completa atual comprovou a desatualização da revisão.
   Preparar outra revisão privada requer autorização específica, preservação da
   anterior e confirmação humana das evidências. Valores monetários e textos de
   transações permanecem desnecessários a esse inventário.
2. issue_certificate reconhece health.goal_budget.read, mas exige development e
   require_disposable_sqlite_url antes da leitura do inventário. O comando operacional
   atual recusa emissão Health. É necessária uma extensão estrita e autorizada desse
   guard para a instalação/banco definidos, preservando deny-by-default e a emissão
   descartável existente. O CLI atual configura mode=ro. A futura conciliação deve
   preservar query_only, authorizer e snapshot consistente no caminho de emissão,
   como demonstrado nesta inspeção. Nenhum guard foi alterado nesta preparação.
3. LOCAL_LEDGER_CERTIFICATE_FILE é compartilhado pelos consumidores V1. Emitir em
   destino novo preserva o certificado atual. Selecionar futuramente um certificado exclusivo Health
   nesse caminho retiraria as quatro capacidades Pierre da configuração ativa.
   Uma combinação de capacidades ou alteração de seleção exige decisão explícita.
   A emissão de um arquivo ainda sem seleção pode ser tratada separadamente da
   ativação do consumidor. Nenhuma nova arquitetura ou configuração foi implementada.

### Procedimento futuro de emissão controlada, sem execução

1. Obter autorização para preparar uma nova revisão privada e para a extensão
   delimitada do guard do emissor. Demonstrar em descartável
   revisão atual/obsoleta, vínculos corretos/divergentes e preservação de certificados.
2. Usar prepare existente em novo arquivo privado, preservando a revisão desatualizada,
   instalação e geração. O procedimento V1 exige aplicação parada para essa etapa.
   Submeter contas, colisões e conexão à confirmação humana. Transferência de evidência
   declaratória exige correspondência exata e autorização. Exigir igualdade integral
   com o inventário do mesmo snapshot antes de emitir, revalidando qualquer mudança
   ocorrida entre a preparação e a emissão.
3. Para emissão propriamente dita, obter autorização específica e janela para parar
   a aplicação conforme o procedimento V1 existente. Confirmar runtime corrigido,
   arquivos privados e ACLs, usuário, instalação/geração, conexão e banco. A autoridade
   continua sendo o operador local com a configuração server-side existente de HMAC.
4. Usar scripts.certify_local_ledger, ação certify, --review apontando à revisão
   comprovada, --days explícito entre 1 e 30, --capability health.goal_budget.read,
   --confirm-reviewed-accounts e --confirm-reviewed-connection. Esses são argumentos
   do emissor existente. O guard operacional precisa estar previamente conciliado.
   Esta sequência é proposta para autorização posterior.
5. Definir um destino privado absoluto novo por configuração somente do processo
   emissor. A criação exclusiva deve recusar sobrescrita. Preservar o arquivo e a
   seleção do certificado atual. O emissor cria certificate_id e connection_id novos,
   mantendo os vínculos da instalação/geração, banco, usuário e fingerprint existente.
   A emissão não modifica a conexão no banco ou a flag Health.
6. Validar o novo envelope pelo verificador V1 em contexto isolado, sem ativação,
   preservando o certificado anterior. Nenhuma capacidade adicional é implícita.
   GOAL e HEALTH_SAVINGS_AMOUNT continuam impostos pelo consumidor. O modelo V1
   representa essa autorização por health.goal_budget.read e recusa campos extras.
7. Manter Health desligado após a emissão. Futura seleção e ativação exigem escopo
   próprio, validação dos guards do endpoint/leitor/resolve_scope e decisão sobre o
   certificado compartilhado. A emissão isolada não habilita o consumidor atual.

Revogação existente usa flag assinada no verificador e o comando revoke, que gira
a geração e invalida todos os certificados da instalação. Não há comando de revogação
individual preservando a geração. Desligamento da funcionalidade tem alcance próprio.
Qualquer revogação/rotação futura exige autorização e avaliação do certificado anterior.

### Testes e preservação

52 testes da seleção final aprovados exclusivamente com usuários, contas, certificados
e revisões sintéticos, com zero falhas e 55 avisos de depreciação de dependências/JWT.
Incluem assinatura,
expiração, revogação/geração, capacidade ausente/presente/insuficiente, titular/banco
divergentes, negativa antes das fontes, desligamento, restrição de colunas e escrita,
revisão preliminar com digest igual, universo alterado e fechamento por exceção.
Uma alteração sintética de identidade de transação com contas iguais produziu
classificação B no leitor e foi recusada pelo emissor com a revisão antiga.

Os testes não utilizaram o banco operacional. Os scripts temporários foram compilados
e preservados com a saída sanitizada em
%LOCALAPPDATA%/Temp/finanalytics-disposable-u5lq9gty. Essa evidência descartável contém
somente código, resultados sanitizados e hashes desses artefatos. Certificados,
revisões e inventário privado permaneceram fora dela. git diff --check foi executado.
Código produtivo, frontend e contratos ficaram intactos. Suítes WAL/SQLite,
Playwright e build permaneceram como evidência anterior.
Health ficou desligado e seu endpoint operacional permaneceu sem execução. Nenhuma
emissão, revogação, alteração privada/configuração, escrita financeira, Engine,
importação Pierre, migração, seed, LIVE, dispatch, permits, push ou deploy.

## 2026-11-11 — atualização operacional SQLite 3.54.1 concluída

Estado COORDINATED UPDATE COMPLETE / FINANALYTICS LIBERADO PARA USO.
Baseline develop 9baab6a59a005b77349ef3eda6d9760c21693e39, sem alterações versionadas
preexistentes. O proprietário confirmou a janela contínua desta manutenção e
autorizou resolver as pendências do backup, testar o procedimento, proteger o estado
e trocar os seletores quando os gates fossem satisfeitos. As pendências de janela,
proteção e seleção registradas nas seções históricas abaixo foram resolvidas.

### Dependências recuperadas e delimitação do procedimento

O REFERENCE_HELPER_PATH de create_backup.py levou ao maintenance_common.py existente.
Seu SHA-256 conferiu com source_module_sha256 de methodology-provenance.json. A
inspeção textual/AST identificou preflight ligado a evidências, reconciliação e
baseline financeiros antigos. Esse módulo permaneceu sem importação ou execução.

O evidence_format.py do pacote 20261101 teve hash conferido contra seu manifesto.
Foram reutilizadas exclusivamente suas funções de caminhos canônicos, handles
FILE_SHARE_READ, identidade/tamanho/SHA-256, estabilidade de metadados, criação
exclusiva e ACL privada owner/SYSTEM. O novo roteiro específico dispensou HEAD,
contagens, fingerprints e identidades de revisão antigos. Código, configuração
atual e resultados foram preservados no pacote privado desta manutenção. O roteiro
recusa rede e conexões sqlite3 fora da URI exata da cópia separada de verificação.
Sua execução não depende dos módulos de reconciliação histórica.

### Proteção atual e evidência privada

Referência sob %LOCALAPPDATA%/FinAnalytics/backups

- sqlite3541-maintenance-20261111T231713Z contém configuração própria, scripts,
  preflight, provas do runtime, smoke e resultado final sanitizável.
- protection/original preserva DB/WAL/SHM do ponto frio e protection/verification-copy
  contém uma cópia independente da mesma tríade. Os backups históricos permaneceram
  intactos. Arquivos privados adicionais de certificados, tokens ou credenciais
  ficaram fora da cópia.
- protection/manifest.json registrou COMPLETE / VERIFIED. SHA-256 do manifesto
  21d61f0eae3ba958cf2681d2fa882237efb11b2e0327f9e3789ef6d50d053cde.
  Manifesto e artefatos foram novamente conferidos antes da liberação.

O procedimento adquiriu handles de leitura com compartilhamento somente de leitura
sobre todos os arquivos existentes da origem. Isso recusou escritores concorrentes
e substituição/exclusão enquanto os handles estavam ativos. Cópias foram criadas
exclusivamente em destino novo privado e comparadas por SHA-256/tamanho.
A verificação independente abriu somente verification-copy em SQLite 3.54.1,
mode=ro/query_only, e executou integrity_check=ok e foreign_key_check sem violações.
O original preservado e a cópia de verificação mantiveram seus hashes.

Um guard externo manteve a origem protegida durante proteção, seleção e smoke.
A comparação final confirmou bytes, identidades, tamanhos e metadados relevantes
estáveis, excluindo tempos de acesso. Nenhuma conexão SQLite foi aberta na origem
pelo roteiro de manutenção. Nenhum checkpoint ou manipulação de WAL/SHM foi usado.
O SHM foi preservado como artefato do ponto frio. A garantia de consistência deriva
da estabilização conjunta DB/WAL, das proteções e das verificações da cópia.

### Testes do procedimento antes do acesso operacional

SQLite 3.54.1, sete casos descartáveis aprovados

1. Cópia fria WAL, hashes, checks estruturais e preservação da origem sintética.
2. Recusa de destino existente.
3. Handles Windows recusando abertura concorrente para escrita.
4. Escritor SQLite ativo recusando a proteção antes da cópia.
5. Cópia corrupta recusada sem selo COMPLETE e sem alterar a origem.
6. Violação FK recusada sem selo COMPLETE e sem alterar a origem.
7. Verificação reproduzida com código/configuração arquivados no próprio pacote.

Esses testes usam apenas registros sintéticos. A cópia operacional recebeu somente
checks estruturais, sem consultas de reconciliação, exportação ou registro de fatos
financeiros. Restauração permanece sem execução e exige autorização própria.

### Janela, processos e troca

Preflight atualizado em 20:17 America/Bahia encontrou zero processos Python/SQLite
relacionados, zero serviços/tarefas correspondentes, zero listeners nas portas
examinadas e zero usuários identificados de DB/WAL/SHM por Restart Manager. Não houve
serviço anterior a drenar ou encerrar. Os handles foram adquiridos na mesma janela
e mantidos até 20:29. A ausência observada de processos é uma amostra temporal.

Seleção anterior sec-dep-c-py314-0803511/Scripts/python.exe com SQLite 3.50.4.
Nova seleção sqlite3541-py314-20261111T221135Z/env/Scripts/python.exe, base própria,
Python 3.14.0 x64, SQLAlchemy 2.0.44 e aiosqlite 0.22.1. DLL efetiva do processo
backend em base/DLLs/sqlite3.dll, SQLite 3.54.1, SHA-256
4b59d3cded9dc1608544160f3b4b10ac974c6ac0d6ffc23064e5f4c8dbd05aea.
Origem oficial e SHA3-256 do ZIP continuam vinculados à preparação já validada.

scripts/start_dev.ps1 agora seleciona o candidato e verifica SQLite 3.54.1 antes
de iniciar serviços, inclusive em overrides. README.md foi atualizado. O seletor
python.defaultInterpreterPath em .vscode/settings.json foi alinhado, preservando
as demais opções. Esse arquivo já era versionado, apesar da regra geral .vscode/
no gitignore, e usa a variável LOCALAPPDATA para evitar caminho pessoal absoluto.
Nenhum PATH ou
override persistente foi alterado. Runtime anterior, .venv e base global foram
preservados. Hashes de python.exe, _sqlite3.pyd e SQLite DLL da base anterior
conferiram com a preparação.

Backend iniciado em 127.0.0.1:8080, PID 37852, com redirector Python PID 43940.
O bootstrap privado registra sys.executable, DLL e probes em memória no mesmo processo
antes de executar a aplicação normal. Uma sinalização privada stop-backend permite
encerramento gracioso dessa árvore de manutenção, se necessário. Frontend Next
iniciado em 127.0.0.1:3000. O inventário após inicialização encontrou apenas backend
e guard com SQLite 3.54.1, além de Next sem DLL SQLite carregada. O guard encerrou
depois de validar a origem. Serviços permanecem disponíveis.

### Validação final e reversão

- Versão 3.54.1 confirmada em sqlite3, SQLAlchemy Core e aiosqlite em memória,
  também no processo real do backend. Leitor Health revalidado em WAL descartável.
- pip check aprovado. Três verificações do launcher aprovadas, cobrindo sintaxe,
  seleção corrigida e recusa de override antigo, sem iniciar serviços nesses testes.
- Smoke descartável retornou OpenAPI/docs 200 e Health desligado 503. Smoke dos
  serviços locais retornou OpenAPI/docs/login público 200 e Health desligado 503.
  OpenAPI e login público continuaram 200 após liberar o guard.
- Checks de compilação dos scripts de manutenção e git diff --check executados.
  As 65 regressões do candidato preparado continuam como evidência anterior.
  Suítes financeiras, frontend, Playwright e build Next ficaram sem reexecução,
  pois o comportamento visual e o contrato financeiro permaneceram intactos.
- Proteção e hashes validados. Origem física preservada até a liberação do guard.
  Nenhuma parada forçada, reversão, restauração, migration, seed ou escrita de teste
  no banco operacional ocorreu. O roteiro não consultou fatos financeiros na origem.

Reversão permanece possível por referência ao seletor anterior e instalação
preservada. Antes de qualquer retorno, encerrar a árvore candidata e avaliar escritas
posteriores à liberação. Havendo possibilidade de escrita operacional, conter e
diagnosticar antes da decisão expressa. Rollback de runtime não restaura dados.
Restauração de backup exige autorização específica. Nenhuma reversão foi necessária.

### Estado final e próximo gate

FINANALYTICS LIBERADO PARA USO com SQLite 3.54.1. Health permanece desligado,
confirmado por 503 antes das fontes. Certificado operacional sem health.goal_budget.read,
atualidade da revisão privada, titularidade/universo e guards restritos ao descartável
permanecem pendências da habilitação Health. A próxima decisão mínima é autorizar
o tratamento desses gates específicos. A presente execução não iniciou essa etapa.
Zero alterações de Engines, importações Pierre, LIVE, dispatch remoto, permits,
push ou deploy. Certificados, revisão e credenciais permaneceram intactos.

## 2026-11-11 — recuperação documental do procedimento de proteção

Escopo autorizado de investigação dos dois backups privados indicados pelo
proprietário, sobre develop em a30361a7b65e2f5e4a6edcc8d8ec1bdc2e16d64b.
Estado HISTORICAL PROCEDURE RECOVERED / CURRENT EXECUTION GATE BLOCKED.

Referências privadas mínimas, sob %LOCALAPPDATA%/FinAnalytics/backups

- ledger-cold-da9637a1-36c1-4c09-a004-9315dba05902. Manifesto com três entradas
  File/SHA256 para DB/WAL/SHM e diretório verification com a mesma tríade. O comando
  PowerShell original e um relatório próprio de integrity/FK ficaram sem evidência
  arquivada nesse pacote examinado. A descrição PowerShell provém do proprietário.
- 20261101T045812977594Z-9b5c44c134d847a5bf977e5c5d861abe. create_backup.py,
  verify_copy.py, verify_manifest.py, evidence_format.py, snapshot_methods.py e
  registros de configuração/captura/proveniência/resultado. Manifesto registra
  BACKUP COMPLETE / VERIFIED, conclusão em 2026-11-01 05:01 UTC e verificação
  independente PASSED. verification-config.json/approved_scope e manifest.json/scope
  registram o mesmo escopo histórico de backup frio e validação. Essa é a evidência
  documental de aprovação encontrada. A transcrição original de autorização ficou
  fora dos dois pacotes examinados. Os hashes documentam integridade, sem assinatura
  digital ou nova aprovação operacional.

A conferência atual confirmou SHA-256 do manifest.json contra manifest.sha256 e
hash/tamanho dos nove artefatos textuais referenciados. Identidades, escopos e
referências físicas dos registros conferiram entre si. Os tamanhos de original/
e verification-copy/ conferiram com o manifesto. Hashes atuais dos arquivos de
banco ficaram fora desta inspeção documental. Os scripts foram lidos como texto/AST.

O procedimento efetivo preservado usa guards Windows FILE_SHARE_READ sobre os
arquivos de origem, caminhos sem redirecionamento, ACL privada owner/SYSTEM,
snapshots de identidade/tamanho/SHA-256 antes/depois e criação exclusiva de destinos.
Copia os bytes de todos os arquivos presentes DB/WAL/SHM para original/ e cria
verification-copy/ separada. A chamada interna preservada de verificação usa
sys.executable -B com verify_copy.py. SQLite mode=ro/query_only na cópia verifica
integrity_check=ok, foreign_key_check vazio e igualdade lógica com o baseline.
O backup original permanece protegido por handles de leitura durante a verificação.

Condições que impedem executar o pacote histórico diretamente agora

1. create_backup.py importa maintenance_common de REFERENCE_HELPER_PATH externo.
   Esse módulo e o pacote de evidências externas exigido pelos verificadores ficaram
   fora dos diretórios autorizados nesta investigação. Sua resolução está pendente.
2. Configuração, HEAD, contagens e fingerprints correspondem ao caso financeiro
   histórico. A atualidade dessas premissas requer avaliação no escopo apropriado.
3. O criador abre a origem e chama validate_pre, capture e fingerprints financeiros.
   Essas consultas ultrapassam as verificações técnicas permitidas para a atualização
   de runtime. A reutilização precisa de escopo compatível definido expressamente.
4. O criador exige INCOMPLETE.json e ausência de manifesto/captura, além de diretórios
   novos. A repetição sobre o pacote histórico é recusada por seus próprios guards.

Os critérios recuperados para uma futura cópia são cessação/controlabilidade de
escritores, identificação física e proteção de leitura dos arquivos, inclusão da
tríade conforme presença real, estabilidade da origem, hashes/tamanhos iguais,
permissões privadas e resultado completo dos verificadores. A avaliação de eventual
recuperação deve preservar DB/WAL/SHM do mesmo ponto, considerar escritas legítimas
posteriores e revalidar vínculos aplicáveis. O histórico registra verificação de
cópia, com restauração ainda sujeita a autorização específica.

Próxima ação mínima é resolver as dependências arquivadas e delimitar a reutilização
das verificações históricas para a manutenção, conservando os controles físicos.
O gate de proteção permanece bloqueado. A janela continua pendente de confirmação
expressa. Esta entrega realizou consultas de documentos/metadados e git diff --check.
Os scripts privados foram analisados como texto/AST, com os resultados SQLite
obtidos exclusivamente dos registros históricos.

## 2026-11-11 — execução coordenada, prontidão parcial antes da janela

Estado PARTIAL / FULL CANDIDATE READY / WINDOW AND STATE-PROTECTION GATES PENDING.
Baseline develop 78de299b650ae7a8b66e73c5e6df6ae7aaccb935, sem alterações versionadas
preexistentes. A autorização recebida contempla atualização coordenada, exigindo
confirmação expressa da janela antes da intervenção. A solicitação de confirmação
foi apresentada com processos afetados, disponibilidade, runtimes, proteção,
critérios de interrupção e reversão. Nesta entrega a confirmação está pendente.

### Preflight efetivamente observado

Observação em 2026-11-11 18:48 America/Bahia, por Get-CimInstance, Get-ScheduledTask,
módulos de processos selecionados e listeners nas portas 8080/8082/8083/8000 e
3000/3002/3003. Os critérios incluíram Python, ferramentas SQLite e processos Node
com referência ao repositório, serviços associados e ações de tarefas que apontem
para Python/Uvicorn/SQLite/Node ou para FinAnalytics/Pierre. Resultado sanitizado
com zero processos relacionados, zero serviços/tarefas correspondentes aos critérios
e zero listeners nessas portas. Isso caracteriza a amostra consultada.

Windows Restart Manager registrou os três caminhos existentes DB/WAL/SHM e retornou
zero usuários de arquivo identificados. Foram usadas apenas operações de consulta
de recursos, encerrando a sessão de inspeção. Essa API fornece uma visão de usuários
identificáveis dos arquivos, sem enumerar universalmente direitos de escrita de
todos os handles ou impedir novos processos. A quiescência necessária à implantação
continua condicionada à janela, à rechecagem e ao controle de reinicialização.

FINANALYTICS_PYTHON estava ausente nos escopos Process/User/Machine. PYTHONHOME e
PYTHONPATH estavam ausentes no processo de inspeção. .vscode/settings.json existe,
sem python.defaultInterpreterPath/python.pythonPath nas chaves examinadas.
.vscode/launch.json e o caminho padrão Antigravity/User/settings.json pesquisado
estavam ausentes. Perfis alternativos/terminais externos permanecem parte da
confirmação do proprietário na janela. O launcher padrão segue como seletor
documentado do runtime anterior. O inventário estático da seção seguinte continua
aplicável aos possíveis leitores/escritores e ferramentas avulsas.

### Runtime completo preparado, ainda sem seleção operacional

Novo diretório
%LOCALAPPDATA%/FinAnalytics/runtimes/sqlite3541-py314-20261111T221135Z.
Estrutura base/ com Python 3.14.0 x64 e sua biblioteca padrão/DLLs e env/ com ambiente
próprio e dependências copiadas do runtime validado do launcher. Site-packages
globais e scripts globais foram excluídos da cópia da base. O ambiente foi criado
por base/python.exe -m venv --without-pip e recebeu o conjunto de dependências
existente em seu próprio Lib/site-packages. A validação de .pth encontrou zero
entradas absolutas de redirecionamento nas condições verificadas.

O ZIP oficial previamente obtido foi novamente conferido antes de extrair a DLL
para o candidato offline. SHA3-256 do ZIP
c2d09c8babb9399277055c057c97a53f1ffd7c5f11d0c1f2118ffdfa39f2daa4.
PE x64 confirmado e SHA-256 da DLL
4b59d3cded9dc1608544160f3b4b10ac974c6ac0d6ffc23064e5f4c8dbd05aea.
A cópia/extração afetou somente o diretório novo. Hashes dos arquivos de origem
python.exe, DLLs/_sqlite3.pyd e DLLs/sqlite3.dll foram preservados na comparação
antes/depois. Nenhum pacote foi instalado no runtime anterior.

No candidato, sys.executable aponta para env/Scripts/python.exe, sys.prefix para
env e sys.base_prefix para base. O Windows identificou a biblioteca efetiva em
base/DLLs/sqlite3.dll. SELECT sqlite_version() retornou 3.54.1 em sqlite3, Core
SQLAlchemy, aiosqlite e health_read_only_session, com WAL real descartável. Source_id
2026-10-16 14:45:20 555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76.
SQLAlchemy 2.0.44 e aiosqlite 0.22.1 foram carregados do env do candidato.
O processo dispensou preload da DLL experimental e possui base independente.
Estado registrado PREPARED_NOT_SELECTED, com manifesto privado de preparação no
diretório candidato. Seletores da aplicação têm alteração pendente da janela.

### Verificações desta preparação

pip check retornou No broken requirements found. Os 65 casos de
test_sqlite_runtime_interfaces, test_health_shm_phases, test_health_read_only_wal e
test_health_read_only passaram no runtime completo, com versão esperada 3.54.1.
Incluem interfaces reais, snapshot, concorrência/checkpoint sintéticos, proibições
de escrita, inexistência/inacessibilidade de arquivos, autenticação sem escrita,
escopo certificado sintético e desligamento. Avisos JWT/Starlette preexistentes.

Smoke da aplicação completa em TestClient usou DATABASE_URL descartável, credenciais
e flags sintéticas. GET /openapi.json e /docs retornaram 200 e o endpoint Health
desligado retornou 503. O código de inicialização examinado oferece esses endpoints
públicos de documentação. Um endpoint dedicado /health não foi identificado.
Esse smoke comprova a inicialização no ambiente descartável. Backend operacional
e verificações sobre seu banco permanecem na etapa de intervenção autorizada.
Frontend e Playwright anteriores foram reutilizados como evidência pertinente.
Somente a regressão ligada à montagem do runtime foi executada nesta preparação.

### Proteção do estado e gates da intervenção

A busca pontual localizou requisitos gerais de proteção nos documentos canônicos
e registro histórico de backup frio DB/WAL/SHM na continuidade de 2026-10-31. A
referência ao histórico de execução desse registro estava indisponível no caminho
registrado. O repositório examinado ofereceu requisitos, mas nenhum roteiro de
backup operacional verificável correspondente foi localizado. O caminho do
procedimento aprovado foi solicitado ao proprietário. Esta lacuna é um bloqueio
material da Etapa D, conforme a autorização recebida. O backup operacional de
manutenção segue pendente, sem implementação de mecanismo substituto nesta entrega.

Também permanece pendente a confirmação da janela. A amostra de processos atual
serve ao preflight, com nova consulta obrigatória imediatamente antes da intervenção.
O estado de aplicação selecionada, fechamento de escritores, proteção, troca,
retomada e reversão requer os gates acima. A reversão planejada permanece na seção
seguinte, com tratamento distinto para o cenário anterior a novas escritas e o
cenário de possíveis escritas posteriores. Restauração de dados exige autorização
específica. O candidato preparado fica disponível para a próxima sessão controlada.

### Estado final desta entrega

Preflight parcial e candidato técnico preparado. Janela ausente e procedimento
de proteção verificável pendente. Backend operacional não foi iniciado/encerrado
pela tarefa, e o preflight apresentou ausência de processos correspondentes na
amostra. Runtime padrão anterior tem última versão verificada 3.50.4. Candidato
completo tem 3.54.1 comprovado e está sem seleção operacional. Flag Health desligada,
guards e certificados sem alteração. Nenhum banco financeiro operacional foi aberto
por conexão SQLite, nem houve leitura de tabelas financeiras, backup, manutenção,
checkpoint manual, migração, importação, LIVE, permits, troca de seletor ou reversão.
Consultas operacionais limitaram-se a metadados/processos/recursos de arquivos.

Revisão documental e git diff --check integram a entrega. Scripts e relatórios
temporários de inspeção/preparação/teste são privados e ficam fora do commit,
assim como executáveis, DLLs, banco e certificados. Próxima ação mínima é confirmar
a janela e fornecer a referência verificável do procedimento de proteção já
aprovado. Após isso, retomar da rechecagem operacional, conforme o plano coordenado.

## 2026-11-11 — Política B aprovada e plano de atualização coordenada SQLite

Estado POLICY B APPROVED / COORDINATED UPDATE PLANNED / EXECUTION REQUIRES OWNER
AUTHORIZATION. A decisão de segurança vigente pertence a SECURITY_AND_GOVERNANCE.md.
Esta entrega documental parte de develop em 3b0acc08956ed1d3a06b49dd7390d4c604d2a74d,
sem alterações versionadas preexistentes. O proprietário autorizou registro da
decisão, inventário estático e preparação do procedimento de implantação/reversão.

### Componentes e processos identificados por código e configuração

- Backend principal em backend/main.py. scripts/start_dev.ps1 inicia Uvicorn em
  loopback, com um processo, sem reload/workers adicionais nos argumentos. Usa
  FINANALYTICS_PYTHON quando definido, ou o runtime Python 3.14 local documentado
  em README.md. O encerramento do frontend aciona a limpeza da árvore do backend
  criada pelo launcher. Esse cleanup usa taskkill /F, portanto a futura janela
  deve priorizar drenagem e encerramento gracioso antes desse fallback.
- backend/database/engine.py cria os engines síncrono e assíncrono. session.py
  fornece SessionLocal/AsyncSessionLocal e a dependência database.py faz commit/
  rollback por requisição. SQLAlchemy sqlite3 e aiosqlite convergem para a biblioteca
  sqlite3 do mesmo processo. Pools e threads aiosqlite precisam ser drenados antes
  de encerrar a árvore de processos.
- Leitores Financial Health, Planning, FIRE, Wealth Home e rotas de consulta usam
  essas sessões. Health/Planning budget-context possui sessão própria mode=ro,
  NullPool, query_only e authorizer em health_read_only.py. Seu fluxo de autenticação
  restrita compartilha o snapshot. O login convencional atualiza last_login_at
  em authenticate_user.py/user_repository.py e é um escritor operacional.
- Caminhos escritores expostos pelo backend incluem metas, Profile/contexto,
  decisões financeiras, investimentos/importações e governança. As rotas registradas
  em main.py e os commits dos handlers/repositórios são a evidência de participação.
  A importação Pierre usa PierreImportPipeline e escopo certificado. Rotas sync e
  async do mesmo backend precisam carregar a mesma versão corrigida.
- Utilitários Python de execução avulsa usam o interpretador escolhido pelo terminal.
  scripts/certify_local_ledger.py lê SQLite em mode=ro, além de gerir sidecars privados
  em ações próprias. Alembic em backend/database/migrations/env.py abre engine online
  para migrações. create_admin, seed/reset e database/create_db.py são escritores
  potenciais. database/validate_schema.py também contém INSERT/DELETE/commit. Esses
  utilitários entram no mapa de exclusão da janela e jamais servem de smoke seguro.
- backend/integrations/ai/sqlite_audit.py lê/escreve stores de auditoria isolados em
  rollback-journal. planning_gemini_lab.py lê/escreve o journal isolado de uso único.
  Podem compartilhar a DLL do processo backend ou de demonstração, com contratos de
  dados próprios. Seu tratamento no inventário de runtime preserva autorizações,
  retenção e claims existentes.
- Demos, conftest.py, tests/e2e/goal_budget_context_demo.py e o bootstrap
  tests/sqlite_candidate_runtime.py abrem bancos descartáveis. O bootstrap é uma
  ferramenta experimental com bloqueio de acesso operacional. Evidência anterior
  inclui os dois conjuntos SQLAlchemy 2.0.44/2.0.51 e aiosqlite 0.22.1.
- requirements.txt inclui APScheduler 3.11.3. A busca no backend encontrou nenhuma
  composição de scheduler/job registrada. asyncio.create_task no adaptador Ollama
  coordena chamada do provider. O subprocesso nvidia-smi pertence à instrumentação
  sintética de GPU. Os usos examinados têm essa finalidade específica.
- scripts/start_dev.sh é uma entrada alternativa por PATH, com Uvicorn --reload e
  processo filho. Sua existência exige conferir uso real na futura janela. O script
  Windows e README.md são a entrada local recomendada. O frontend Next/Node comunica
  com HTTP. scripts/start_mcp.ps1 inicia cliente Node remoto, fora das conexões SQLite
  identificadas. A investigação desta tarefa ficou no código desses entry points.

A última medição nativa no checkpoint 3b0acc0 confirmou Python 3.14.0 x64, SQLite
3.50.4 e a mesma sqlite3.dll na base Python314 para o runtime padrão do launcher e
o .venv. Suas dependências diferem em SQLAlchemy, respectivamente 2.0.44 e 2.0.51.
Um novo venv que reutilize essa base também pode conservar a DLL antiga. O processo
experimental carregou 3.54.1 de diretório descartável, com prova por consultas reais.
Essas evidências mostram bibliotecas diferentes por contexto de execução e base
compartilhada entre os dois ambientes normais.

Pendências do inventário são PIDs/handles atuais, overrides de interpretador em uso,
terminais manuais, reload/workers introduzidos fora dos launchers, tarefas agendadas,
serviços Windows, ferramentas de banco e aplicações externas que abram o mesmo arquivo.
Também depende de confirmação o alcance de outros usuários da instalação Python314.
O código permite identificar entradas potenciais. A prontidão da janela depende de
confirmar os consumidores efetivamente ativos, seus bancos e suas bibliotecas.

### Estratégia escolhida para preparação futura

Preparar runtime completo em diretório versionado lado a lado, com base Python,
_sqlite3.pyd e DLL próprias, usando o artefato oficial 3.54.1 já validado e o conjunto
de dependências do launcher. Verificar independência de sys.base_prefix e resolução
de DLL antes da adoção. A montagem desse candidato completo faz parte da próxima
execução autorizada. A evidência do preload experimental cobre a compatibilidade
testada, e a instalação final precisará de sua própria verificação.

Todos os escritores autorizados do banco deverão usar o runtime corrigido antes de
retomar concorrência. Ferramentas externas com biblioteca própria exigem versão
corrigida comprovada ou encerramento durante o acesso ao banco. O FINANALYTICS_PYTHON
existente permite selecionar o candidato no launcher. Scripts avulsos e tarefas
devem usar seu executável explicitamente. Caminhos antigos precisam de controle
operacional para impedir reinício acidental durante a janela e após a adoção.

### Pré-condições para a janela autorizada

1. Autorizar expressamente escopo de runtime, processos, janela, responsável,
   verificações operacionais permitidas, efeitos automáticos do fechamento SQLite
   e estratégia de reversão.
2. Revalidar integridade do ZIP oficial 3.54.1 x64 pelo SHA3-256 registrado na seção
   de validação isolada. Artefato temporário ausente exigirá obtenção oficial com
   o controle de permissão da ferramenta aplicável.
3. Preparar candidato independente e validar versão, caminho nativo, source_id,
   conexão sqlite3/Core/aiosqlite e testes pertinentes em dados descartáveis.
   Reutilizar as 260 execuções/12 E2E como baseline, repetindo apenas verificações
   justificadas pela montagem final ou por falha concreta.
4. Completar o inventário vivo dos consumidores do banco e da base Python, com
   executáveis, bibliotecas e meios de parada/reinício. Identificar todos os escritores.
5. Confirmar procedimento consistente de recuperação disponível e aplicável ao
   estado corrente. Reaproveitar evidência/artefato existente quando adequado.
   Qualquer nova proteção/cópia necessária depende do escopo operacional autorizado.
6. Registrar os caminhos/seletores de inicialização anteriores e os artefatos de
   runtime anteriores preservados. Estabelecer critérios de abortar e responsáveis.

### Implantação futura, por ordem

1. Abrir a janela aprovada e suspender novas requisições mutantes, imports, tarefas
   e comandos avulsos relacionados ao banco. Identificar cada árvore de processo.
2. Drenar requisições/transações e encerrar graciosamente processos leitores e
   escritores envolvidos. Confirmar término dos filhos, reloads, threads e pools.
   Coordenar os fechamentos após cessar commits concorrentes. O fechamento do último
   escritor pode executar checkpoint/limpeza automáticos pelo SQLite, incluídos no
   escopo da janela a aprovar. Essa etapa ainda ocorre no runtime antigo e exige
   controle dos demais escritores para evitar concorrência vulnerável.
   Confirmar fechamento de handles do banco/WAL/SHM e exclusão de escritores externos.
   Ausência de listener sozinha é insuficiente para essa confirmação. Handles
   desconhecidos ou processo que reinicie exigem interrupção da implantação.
3. Proteger o estado por procedimento consistente aprovado na janela. Preservar
   a associação entre banco e WAL/SHM presentes. A existência de WAL/SHM isoladamente
   também ocorre após fechamento anormal. O diagnóstico exige os demais controles.
4. Finalizar a montagem offline do candidato e selecionar os executáveis corrigidos
   em todos os entry points envolvidos. Instalações anteriores ficam disponíveis
   para reversão. Substituição de DLL em uso é proibida. A base compartilhada antiga
   exige atenção mesmo quando os nomes dos ambientes virtuais forem diferentes.
5. Provar, em cada novo contexto de processo, sys.executable/base_prefix, caminho
   efetivo da DLL, versão 3.54.1/source_id e SELECT sqlite_version() pelas interfaces
   utilizadas. Usar memória/dados descartáveis antes de qualquer conexão operacional.
   A prova precisa representar o processo que abrirá o banco e incluir cada writer.
6. Reabrir o backend por entrada explícita, inicialmente com tráfego operacional
   suspenso. Fazer smoke de inicialização e versões. Executar apenas consultas
   de integridade/regressão operacional especificamente autorizadas, com saída
   sanitizada. Migrações, seeds, resets e importação de teste ficam excluídos.
7. Retomar consumidores já autorizados de forma coordenada, depois de conferir
   todos os escritores. A flag Health continua desligada enquanto seus gates próprios
   estiverem pendentes. Reabertura do serviço segue as permissões vigentes de cada
   consumidor, com decisão própria para atividades financeiras adicionais.
8. Monitorar erros de DLL/ABI, autorizações, integridade, busy/locked, divergências
   de snapshot e reinícios em runtime antigo. Confirmar estado de cada processo ao
   final da janela e registrar resultados sanitizados e eventuais incidentes.

### Interrupção e reversão planejadas

Interromper se integridade do artefato divergir, DLL/versão efetiva diferir, algum
writer conservar runtime vulnerável, handles permanecerem desconhecidos ou testes
de compatibilidade/integridade/autorização falharem. Crescimento de busy/locked,
restarts inesperados e comportamento auxiliar fora do perfil aceito exigem avaliação
antes da retomada. O ponto de parada mantém bloqueados os acessos afetados.

Para reverter, suspender novamente o tráfego, drenar e encerrar a árvore candidata,
confirmar ausência de conexões e restaurar os seletores dos executáveis anteriores
registrados, com as instalações antigas preservadas. Conferir biblioteca/versão
efetivas e saúde do processo após reinício controlado. Como o runtime anterior usa
3.50.4, sua reversão exige decisão expressa sobre o risco conhecido antes de retomar
escritores concorrentes. Falha na adoção pode exigir manter o serviço suspenso até
correção, preservando o estado para recuperação.

Reversão de runtime e recuperação de dados são operações distintas. Gravações
autorizadas ocorridas depois da retomada precisam ser consideradas na análise do
estado corrente. Suspeita de corrupção exige preservar evidências e arquivos
relacionados, interromper escritores e acionar o procedimento de recuperação
financeira especificamente autorizado. Recuperação de banco principal com WAL de
outro momento é incompatível com essa estratégia. Verificações pós-reversão incluem
versão/DLL, encerramento de processos candidatos, integridade no escopo permitido,
autorizações e registro da decisão de retomada.

### Gates Health e estado da entrega

1. Certificado operacional registrado como válido na pré-ativação, sem capacidade
   health.goal_budget.read. Sua validade temporal precisa de revalidação no momento
   de eventual uso.
2. Revisão privada existente, com atualidade financeira pendente de confirmação.
3. Titularidade e universo operacional atuais pendentes de confirmação.
4. Guards do consumidor e do emissor Health ainda restritos a ambiente descartável.
5. Flag Health desligada.
6. Atualização SQLite operacional pendente de autorização e execução coordenada.

Os itens acima estão registrados com base nas evidências anteriores. A tarefa
atual consultou código/configurações versionadas e Git, sem nova inspeção privada
ou do banco. A alteração compreende apenas os três documentos canônicos. Revisão
de consistência e git diff --check são as verificações desta entrega. As suítes
e o Playwright do checkpoint 3b0acc0 continuam como evidência histórica validada.
Próxima autorização necessária é executar o pacote coordenado de runtime descrito
acima, delimitando a janela e as verificações permitidas. A habilitação Health
depende de pacote próprio para seus gates de certificado/revisão/guards.

## 2026-11-11 — obtenção oficial e validação isolada SQLite 3.54.1

Estado EXPERIMENTAL VALIDATION PASSED / OPERATIONAL RUNTIME UNCHANGED /
SHM POLICY STILL PROPOSED. Baseline develop 2530f0d87c2eb16bb4e8e6e3cedee796913477ad,
sem alterações versionadas preexistentes. A nova autorização permitiu solicitar e
receber aprovação da ferramenta para o download; não houve contorno da recusa da
tarefa anterior. Nenhuma ativação Health ou adoção operacional foi autorizada.

### Origem e integridade

Obtido diretamente de https://www.sqlite.org/2026/sqlite-dll-win-x64-3540100.zip,
com TLS padrão e recusa de redirect para domínio não oficial. SHA3-256 calculado
do ZIP COMPLETO e idêntico ao publicado, antes da extração:
c2d09c8babb9399277055c057c97a53f1ffd7c5f11d0c1f2118ffdfa39f2daa4.
Somente sqlite3.dll foi extraída; PE machine=0x8664 confirmou Windows x64.
SHA-256 adicional da DLL (não substitui o SHA3 do ZIP):
4b59d3cded9dc1608544160f3b4b10ac974c6ac0d6ffc23064e5f4c8dbd05aea.
Arquivo e DLL somente em %LOCALAPPDATA%/Temp/finanalytics-disposable-1okim0a5,
raiz com prova descartável criada pelo mecanismo existente. Não são versionados.
Manifesto experimental é temporário, sem chaves ou certificados financeiros.

### Isolamento e prova da biblioteca efetiva

tests/sqlite_candidate_runtime.py exige Windows, Python -I -S, nenhum sqlite3
previamente importado, ZIP com checksum fixo e DLL exatamente igual à do ZIP.
Preload por caminho absoluto com WinDLL ocorre antes de _sqlite3.pyd; não copia
arquivos para instalações Python, não modifica PATH e não executa site initialization.
Após carregar, identifica sqlite3.dll com GetModuleHandleW/GetModuleFileNameW e
confirma que o caminho é o candidato descartável. As dependências existentes são
adicionadas ao sys.path somente desse processo e lidas sem escrita de bytecode.
Não é uma nova instalação Python nem substituição permanente da extensão DBAPI.

Não bastou ctypes: SELECT sqlite_version() retornou 3.54.1 em sqlite3, conexão Core
SQLAlchemy e aiosqlite. O novo test_sqlite_runtime_interfaces repete isso usando
SQLite WAL real, incluindo health_read_only_session. O processo de teste exige
FINANALYTICS_EXPECTED_SQLITE_VERSION=3.54.1; fallback silencioso para 3.50.4 falharia.
source_id devolvido pela conexão:
2026-10-16 14:45:20 555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76,
correspondente ao histórico oficial. Python 3.14.0 x64, aiosqlite 0.22.1 e as duas
versões SQLAlchemy existentes (2.0.44 do launcher, 2.0.51 do .venv) foram exercitados.

Audit hook do experimento limita conexões SQLite a raízes descartáveis verificadas
ou memória e rede a loopback. Cada pytest cria sua própria raiz; a API demonstrativa
também aloca banco/certificados sintéticos próprios. Não houve acesso a certificados
privados, SQLite operacional ou alteração de credenciais/configurações persistentes.

### Comparação executada — mesmos casos

- SQLite 3.50.4 / SQLAlchemy 2.0.51: 65 aprovados, zero falhas/erros.
- SQLite 3.50.4 / SQLAlchemy 2.0.44: 65 aprovados, zero falhas/erros.
- SQLite 3.54.1 / SQLAlchemy 2.0.51: 65 aprovados, zero falhas/erros.
- SQLite 3.54.1 / SQLAlchemy 2.0.44: 65 aprovados, zero falhas/erros.

São 65 casos distintos e 260 execuções nesta tarefa. Seleção:
test_sqlite_runtime_interfaces, test_health_shm_phases, test_health_read_only_wal e
test_health_read_only. Em ambas as versões: mode=ro/query_only/authorizer preservados,
leitura de commits do WAL, snapshots consistentes durante commit/checkpoint PASSIVE
do escritor sintético, nova sessão observando atualização, exceção/cancelamento e
fechamento seguro. INSERT/UPDATE/DELETE/DDL/TEMP/ATTACH/PRAGMAs proibidos recusados;
mode=ro foi testado sem as outras camadas somente no teste. Banco ausente não criado,
auxiliares ausentes/invalidade detectável/inacessibilidade recusados. Login sem
last_login, certificados sintéticos, titularidade, token restrito e desligamento
também preservados. Sem immutable/nolock, manutenção pelo leitor ou alteração de Engines.

Em todas as quatro combinações, medição por fase com escritor ocioso identificou
apenas offset 104 modificado no primeiro SELECT: read-mark[1] de 0 para 1. Abertura,
BEGIN, fechamento e três sessões repetidas não acrescentaram mudanças. Banco/WAL
mantiveram hashes; SHM manteve tamanho mas mudou hash. Mtime não detectou a mudança
SHM nessa medição. Writer/commit/checkpoint foram medidos separadamente, sem atribuir
suas alterações ao leitor. Não houve tracing de locks do kernel ou prova universal
de invariância física. Não foi observada diferença relevante nesses critérios entre
3.50.4 e 3.54.1. A diferença de correção WAL-reset se apoia na versão efetivamente
carregada e no histórico oficial, não em reprodução dessa corrida rara nos testes.

### Integração HTTP e evidências

Backend descartável real iniciado sob o bootstrap com SQLite 3.54.1 e dependências
do launcher (SQLAlchemy 2.0.44). Playwright existente em modo HEALTH_E2E_SMOKE=true
percorreu 12 fluxos: seis por viewport 798x676 e 390x844. Login inválido/restrito,
certificado sintético válido, Health real sobre WAL, cópia/edição USER_OVERRIDE,
negativa do token em outras APIs, logout/limpeza, ausência de overflow/rede externa.
Cálculo R6.5 A/B aprovado em sessão convencional sintética SEPARADA; nenhum escopo
foi ampliado no token restrito. Os casos de certificado insuficiente/desligamento
ficaram na seleção unitária/HTTP, sem repetir a bateria integral do navegador.
O modo completo do runner permanece o padrão. Capturas/resultados são sintéticos,
não representam aceitação humana ou dados financeiros reais.

Relatórios JUnit registram hashes/metadados por fase; ZIP/DLL/manifesto/bancos e
certificados não integram o Git. Compilação Python, node --check e git diff --check
aprovados. Frontend de produto inalterado: TypeScript/ESLint/build Next não repetidos.
Avisos JWT/Starlette preexistentes permanecem. Processos demonstrativos encerrados.

Reprodução com manifesto temporário válido e dependências existentes:
python -I -S tests/sqlite_candidate_runtime.py --manifest MANIFESTO_TEMPORARIO
--dependencies SITE_PACKAGES_EXISTENTE pytest TESTES -q -p no:cacheprovider.
O bootstrap falha se o checksum/arquitetura/caminho/versão não corresponder. O manifesto
não concede acesso operacional. Para navegador, ação e2e usa o harness descartável
existente com HEALTH_CONTEXT_WAL/HEALTH_CONTEXT_READ_ONLY_LOGIN=true e controles
de teste; o runner usa HEALTH_E2E_SMOKE=true, mantendo o procedimento já documentado.

### Estado final e decisão mínima

Runtime normal preservado em SQLite 3.50.4, DLL no Python314 base. Nenhum pacote foi
instalado ou ambiente virtual principal modificado. Flag Health permanece false,
guards descartáveis intactos, zero acesso ao banco/certificados operacionais, LIVE,
dispatch, permits, importações, Engines, push ou deploy. A distribuição temporária
não foi configurada para startup/serviço nem adotada pelo launcher.

A proposta B ganha evidência em runtime corrigido, mas continua NÃO APROVADA.
Próxima decisão concreta: aceitar/rejeitar explicitamente B; se A for obrigatória,
avaliar C separadamente. Depois, autorizar pacote próprio de adoção controlada do
runtime, sem antecipar certificado Health, revisão vigente, extensão de guards ou
leitura financeira. Nada disso é executado automaticamente por esta entrega.
Referências: [download e SHA3](https://www.sqlite.org/download.html),
[histórico](https://www.sqlite.org/changes.html),
[WAL-reset](https://www.sqlite.org/wal.html#the_wal_reset_bug),
[read-marks](https://www.sqlite.org/walformat.html).

## 2026-11-10 — SQLite corrigido e proposta WAL/SHM

Estado PARTIAL / CURRENT RUNTIME REGRESSIONS PASSED / FIXED CANDIDATE BLOCKED /
SHM POLICY PROPOSED, NOT APPLIED. Baseline develop
44f4b174141970c1d02e2855397134e64fcde208, sem alterações versionadas preexistentes.
Autorização exclusiva para ambiente descartável e proposta; nenhuma atualização
operacional, consulta financeira ou aplicação de política foi autorizada.

### Inventário técnico pontual, sem abrir banco operacional

scripts/start_dev.ps1 escolhe por padrão o Python em
%LOCALAPPDATA%/FinAnalytics/runtimes/sec-dep-c-py314-0803511/Scripts/python.exe,
salvo override FINANALYTICS_PYTHON; não se iniciou backend operacional para verificar
processo ativo. Esse executável e .venv/Scripts/python.exe reportaram Python 3.14.0
x64, SQLite 3.50.4 e aiosqlite 0.22.1. SQLAlchemy: 2.0.44 no runtime do launcher
(também pinado em requirements.txt), 2.0.51 no .venv. Não se reconciliou essa diferença
fora do escopo. Nenhum PATH, pacote ou executável instalado foi alterado.

_sqlite3.pyd e sqlite3.dll efetivos ficam no diretório DLLs do Python314 base.
GetModuleHandleW/GetModuleFileNameW identificaram a biblioteca nativa carregada.
SQLAlchemy usa sqlite3.dbapi2 e aiosqlite.core.sqlite3 é o mesmo módulo stdlib.
Não foram encontrados apsw/pysqlite3 no .venv nem wrappers alternativos na configuração
de banco examinada. Isso não é inventário de SQLite embutido em aplicativos alheios
ao backend. Nenhuma versão de pacote foi tratada como prova da versão nativa.

### Candidato selecionado, ainda NÃO TESTADO

A documentação oficial lista a correção WAL-reset em 3.51.3 e posteriores, com
backports 3.50.7 e 3.44.6. 3.52.0 aparece como withdrawn. Selecionado 3.54.1, release
estável oficial disponível em DLL Windows x64 com checksum publicado, evitando build
local/fornecedor terceiro. Não é a menor diferença funcional em relação a 3.50.4;
o motivo é disponibilidade verificável do binário oficial atual, condicionada a
testes de compatibilidade Python/C API/SQLAlchemy e não a adoção operacional.

Origem planejada https://www.sqlite.org/2026/sqlite-dll-win-x64-3540100.zip.
SHA3-256 PUBLICADO, não medido sobre arquivo baixado:
c2d09c8babb9399277055c057c97a53f1ffd7c5f11d0c1f2118ffdfa39f2daa4.
Uma raiz descartável foi alocada pelo mecanismo existente. A tentativa de download
no sandbox falhou com WinError 10013. Uma tentativa autorizada encontrou incompatibilidade
de verificação da identidade do diretório entre contextos de execução, antes de baixar.
A execução solicitada para alocar/baixar no mesmo contexto foi recusada pela ferramenta
(rejected by user). Não houve nova tentativa após essa negativa, download concluído,
DLL carregada, pacote instalado ou substituição de biblioteca. O bootstrap provisório
não validado foi removido; não integra a entrega. A comparação entre SQLite antigo e
corrigido continua BLOQUEADA. Não se declara checksum verificado nem runtime preparado.

Próxima execução exige liberar a obtenção oficial em diretório descartável no mesmo
contexto de identidade, verificar SHA3 antes de extrair/carregar e confirmar o caminho
e versão nativa no processo Python isolado antes dos testes. O isolamento planejado
usa processo independente e DLL absoluta, sem trocar DLLs instaladas ou PATH global.
Esse método ainda precisa ser demonstrado, sem presumir que preload funcione.

### Testes e caracterização SHM no runtime atual

Nova instrumentação tests/unit/test_health_shm_phases.py, reaproveitando fixtures
certificadas sintéticas e o leitor existente. Captura existência, tamanho, SHA-256 e
mtime de banco/WAL/SHM nas etapas: antes de abrir, após abrir o driver, após BEGIN,
após SELECT, após fechar e após três sessões repetidas. O writer de setup permanece
aberto e ocioso durante essa medição; writer/commit/checkpoint são medidos em teste
separado. Os dados dos snapshots são registrados em propriedades JUnit, sem conteúdo
financeiro operacional, credenciais ou certificados.

Na observação Windows/SQLite 3.50.4, abertura e BEGIN não mudaram bytes. Primeiro
SELECT mudou somente offset 104 de SHM, com read-mark[1] de 0 para 1. Fechamento e
novas sessões não acrescentaram mudanças. Banco 69632 bytes, WAL 4152 bytes e SHM
32768 bytes conservaram tamanho; banco/WAL conservaram hash. Mtime do SHM permaneceu
igual apesar da mudança de bytes: não serve sozinho para verificar imutabilidade.
O formato oficial coloca read-mark[1] em 104..107. Não houve instrumentação de locks
do kernel; ausência de mudanças em bytes de locks não significa ausência de locking.
O teste limita as diferenças observadas à região de read-marks, sem transformar
esse comportamento de uma versão/VFS em garantia universal.

Em teste separado, commit do writer mudou WAL e regiões SHM de índice/checksums;
checkpoint PASSIVE do writer mudou banco e offsets 96/104/128 do SHM. Essas mudanças
não foram atribuídas ao leitor. As asserções financeiras/de integridade continuam
baseadas no SQLite e nas fixtures, sem outro cálculo financeiro.

Seleção test_health_shm_phases + test_health_read_only_wal + test_health_read_only:
64 passaram no .venv/SQLAlchemy 2.0.51 e 64 passaram no launcher/SQLAlchemy 2.0.44,
ambos SQLite 3.50.4. São os mesmos 64 casos em dois ambientes, não 128 casos distintos.
Incluem SELECT, proibições SQL, mode=ro isoladamente, ausência/inacessibilidade de
auxiliares, snapshots com writer/checkpoint, nova sessão, exceção/cancelamento,
autenticação sem escrita e negativas de certificado/escopo antes das fontes.
As duas medições SHM foram repetidas no .venv após adicionar evidência JUnit: 2 passaram.
Nenhum teste corrigido foi executado. Ausência de falha em regressão comum não prova
eliminação da corrida rara; a evidência futura exige também versão nativa corrigida.
Avisos JWT/Starlette/Pydantic e cache pytest não impediram aprovação dos testes.

Compilação Python e git diff --check aprovados. Sem alteração funcional do backend
ou frontend, sem candidato novo carregado: E2E/TypeScript/ESLint/build não repetidos.
Os 18 fluxos anteriores pertencem ao checkpoint 44f4b17, não são nova evidência desta
tarefa. Não se iniciou frontend ou servidor HTTP nesta execução.

### Decisão mínima pendente

Comparação e recomendação A/B/C pertencem exclusivamente à seção proposta de política
WAL/SHM de SECURITY_AND_GOVERNANCE.md. Recomenda-se B apenas condicionalmente a runtime
corrigido validado e aprovação expressa dos efeitos auxiliares/limites de enforcement.
Se A for exigida, avaliar C separadamente. Nenhuma política foi aplicada. O próximo
passo técnico é destravar a obtenção/verificação do candidato e repetir a seleção
existente nas duas combinações de dependências; ainda não é ativação.

Flags, guards descartáveis, certificados e runtime operacional preservados.
Certificado Health, revisão vigente e extensão operacional continuam pendentes e
não foram inspecionados novamente. Zero banco financeiro real, WAL/SHM operacional,
certificados privados, LIVE, dispatch, permits, Pierre, Engines, push ou deploy.

## 2026-11-10 — remediação WAL read-only Health/Planning

Estado IMPLEMENTED / DISPOSABLE WAL TESTED / OPERATIONAL ACTIVATION BLOCKED.
Autorização exclusiva para código/testes descartáveis, sobre develop em
9952af1a7ac8d0e3d618724981c810b03a88da25. Nenhuma alteração versionada preexistente.
O leitor existente é o único caminho estendido; API, autenticação, certificado,
allowlist GOAL/HEALTH_SAVINGS_AMOUNT e Engines financeiros não foram ampliados.
Contrato de segurança na seção WAL read-only Health em bancos descartáveis de
SECURITY_AND_GOVERNANCE.md. Registros anteriores abaixo são evidência histórica.

### Condições e limites comprovados

Rollback-journal continua suportado sem auxiliares. WAL exige WAL e SHM existentes
e legíveis no mesmo escopo descartável, sem links/redirecionamento, com cabeçalho
WAL e tamanhos mínimos compatíveis. Ausência/inacessibilidade/truncamento detectável
é recusado antes de aiosqlite.connect. O banco inexistente não é criado. A identidade
dos arquivos e o formato são conferidos antes/depois da abertura; isso não substitui
proteção do filesystem contra remoção/substituição concorrente. WAL vazio após
TRUNCATE é recusado; não há retry, criação de fallback, checkpoint ou conversão.

Testes com SQLite 3.50.4: leitura recupera commit presente no WAL; escritor confirma
durante um snapshot sem alterar a visão do leitor; nova sessão vê o commit. Checkpoint
PASSIVE pelo único escritor sintético preserva a leitura antiga e a integridade.
Exceção e cancelamento fecham a conexão, sem reutilizar o snapshot. Uma alteração
concorrente de identidade e valor após resolve_scope não contaminou a resposta
autorizada anterior; requisição posterior recusou a identidade obsoleta.

Na experiência isolada, sem ações do escritor durante a medição, hashes do arquivo
principal e WAL ficaram iguais, mas SHM mudou ao ler/fechar. Não se atribuem ao leitor
as mudanças do escritor nos testes concorrentes. Em experiência nativa separada,
mode=ro com auxiliares ausentes criou WAL/SHM: por isso o consumidor nega antes de
conectar. Inacessibilidade foi exercitada por handle Windows sem compartilhamento,
sem depender de mocks ou chmod ineficaz. Arquivos truncados/cabeçalho WAL inválido,
desligamento e erros HTTP controlados também foram cobertos.

Não há garantia de zero alteração auxiliar nem de compatibilidade operacional.
A documentação oficial informa que o WAL-reset bug afeta versões anteriores às
correções 3.51.3/3.50.7/3.44.6, em concorrência específica de escritores/checkpoints.
O teste usou um escritor controlado, não certifica ausência dessa falha nem todos
os padrões concorrentes. Não se alterou o runtime. Referências consultadas:
[WAL e read-only](https://www.sqlite.org/wal.html#read_only_databases),
[isolamento](https://www.sqlite.org/isolation.html),
[URI e immutable](https://www.sqlite.org/uri.html),
[WAL-reset](https://www.sqlite.org/wal.html#the_wal_reset_bug).

### Verificações e demonstração reproduzível

218 testes backend passaram, nas seleções test_health_read_only_wal,
test_health_read_only, test_goal_budget_certified_scope, test_goal_budget_context
e test_planning_goal_budget_api. Incluem proteção física mode=ro com query_only e
authorizer removidos somente no teste, INSERT/UPDATE/DELETE/DDL/TEMP/ATTACH,
PRAGMAs de escape, login sem last_login, token restrito, negativas antes das fontes
e regressões de contrato. Um teste novo inicialmente apontava para uma rota
inexistente; foi corrigido para a rota registrada, e a seleção final passou.
39 testes frontend GoalBudgetCapability passaram. Compilação Python, node --check
do runner e git diff --check passaram. Sem mudança no frontend de produto,
TypeScript/ESLint/build Next não foram repetidos. Avisos JWT/Pydantic preexistentes.

Playwright real: 18 fluxos, nove por viewport 798x676 e 390x844. Login inválido,
login restrito válido, Health real sobre WAL, cópia/USER_OVERRIDE, recusa de outras
APIs, certificado insuficiente/ausente, desligamento, logout/limpeza e responsividade.
Sem interceptação dos fatos Health; backend e SQLite WAL reais e descartáveis.
R6.5 A/B foi exercitado em sessão convencional sintética separada: o token restrito
continua sem acesso ao cálculo/listagem. O desligamento retorna 503 com código
BUDGET_CONTEXT_DISABLED; o cliente atual mostra erro controlado genérico, pois sua
allowlist não preserva esse código. Nenhuma referência antiga permanece copiável.
Nenhum overflow ou request externo observado. Capturas sintéticas desktop/mobile
foram conferidas pelo agente; isso não constitui nova aceitação humana.

Para reproduzir, usar tests/e2e/goal_budget_context_demo.py em processo novo, com
PYTHONPATH na raiz, HEALTH_CONTEXT_WAL=true, HEALTH_CONTEXT_READ_ONLY_LOGIN=true,
HEALTH_CONTEXT_CERTIFICATE_MODE_FILE e HEALTH_CONTEXT_TEST_MODE_FILE apontando para
controles de teste locais certificate-mode/source-mode inicialmente valid/ready.
O harness cria seu próprio banco/certificados descartáveis e mantém uma conexão
escritora sintética ociosa para conservar os auxiliares. Iniciar frontend com
NEXT_PUBLIC_API_URL=http://127.0.0.1:8083/api/v1 em 127.0.0.1:3003. Executar node
tests/e2e/health_wal_acceptance.cjs DIRETORIO_DOS_CONTROLES com Playwright disponível
em NODE_PATH; PLAYWRIGHT_CHROMIUM_EXECUTABLE pode apontar para Chromium já instalado.
O runner não instala dependências. Gera results.json e capturas exclusivamente
sintéticas nesse diretório. Encerrar os dois processos ao terminar.

### Próxima ação mínima — não executada

Manter ativação bloqueada. Deliberar separadamente sobre efeitos auxiliares SHM
e runtime corrigido, além dos impedimentos anteriores de certificado Health,
revisão vigente e extensão operacional limitada dos guards. A nova compatibilidade
descartável não resolve nem revalida esses itens. Não é mais necessário converter
um banco para rollback para estes testes; nenhum modo operacional foi consultado.
Flag Health permanece default false; nenhum arquivo operacional/certificado privado
foi aberto, nenhuma configuração persistente foi alterada. Zero LIVE, dispatch,
permits, escrita operacional, Pierre, Engines, push ou deploy. Processos de teste
encerrados ao final da demonstração, sem ativação persistente.

## 2026-11-10 — pré-ativação operacional controlada Health/Planning

Autorização exclusiva para verificar certificados/revisões privados e metadados
técnicos, sem fatos financeiros ou ativação. Baseline develop
724483e34157af96daec2a1d9ddada1124bbfef4, sem alterações versionadas preexistentes.
Observação em 2026-11-10, aproximadamente 22:52–22:54 America/Bahia
(2026-11-11 UTC). Estado C — BLOQUEADO POR CONDIÇÃO OPERACIONAL, com B — NECESSITA
CERTIFICADO OU REVISÃO também aplicável. Nenhuma condição pendente foi promovida
a prontidão.

### Certificados e revisão — evidência sanitizada

- Candidato certificate.json na raiz privada: formato V1 e assinatura HMAC válidos;
  emitido em 2026-11-01 07:49 UTC e expirado em 2026-11-08 07:49 UTC. Capacidade
  health.goal_budget.read ausente. Marcador de revogação false e geração compatível
  não anulam a expiração. O verificador existente recusa o candidato.
- Caminho configurado: existe nesta observação, ao contrário do registro anterior.
  É um certificado distinto dentro da área privada esperada. Não se investigou nem
  se atribuiu a causa dessa diferença. O read_certificate V1 existente passou:
  assinatura válida, emissão em 2026-11-01 19:31 UTC, expiração em 2026-12-01 19:31 UTC,
  instalação, geração e conexão configuradas compatíveis, sem revogação indicada.
  A capacidade health.goal_budget.read também está ausente. Validade Pierre não
  autoriza este consumidor.
- A identidade técnica do arquivo configurado coincide com o vínculo de ambos os
  certificados, usando a função V1 database_identity com somente URL e stat, sem
  Engine/conexão. Isso não verifica a identidade dos usuários armazenados ou as contas.
- Uma revisão adjacente ao certificado configurado corresponde ao digest assinado,
  usuário declarado, instalação, geração, banco, conexão, referências de contas e
  confirmações documentais. Não há marcador explícito de obsolescência nos documentos
  examinados. A revisão antiga da raiz não corresponde ao inventário assinado; isso
  não é evidência de adulteração. A atualidade financeira de qualquer revisão permanece
  NÃO CONFIRMADA: nenhum inventário, contagem, usuário ou conta operacional foi lido.

A verificação do candidato reutilizou o código do verificador V1 com uma cópia
de configuração somente na memória do processo de inspeção; settings efetivos,
ambiente persistente e arquivos privados não foram alterados. Não foram impressos
assinaturas, chaves, identidades, referências de contas ou conteúdo das revisões.

### SQLite e quiescência

Arquivo configurado existente, acessível e com assinatura SQLite reconhecida.
Somente os primeiros 20 bytes foram lidos por acesso binário ao arquivo: versões
de leitura/escrita 2/2 indicam formato WAL. WAL e SHM presentes; journal auxiliar
de rollback ausente. Nenhuma conexão SQLite, PRAGMA ou leitura de páginas financeiras.
O leitor atual recusa esse estado, inclusive WAL sem auxiliares; desligar escritores
não garante por si só compatibilidade com o formato exigido.

Na amostra de processos não apareceram Python, sqlite3 ou a ferramenta SQLite
procurada, nem listeners nas portas locais usuais do projeto verificadas. Processos
Node com referência ao repositório foram observados sem comprovação de acesso ao
banco. Essa amostra não enumera todos os handles nem prova ausência de escritores,
serviços, tarefas agendadas ou ferramentas externas. Quiescência NÃO CONFIRMADA.
Nenhum processo foi encerrado.

Uma futura janela exige identificar e interromper escritores conhecidos sob
autorização própria, impedir seu reinício e controlar acesso externo durante toda
a sessão. Ainda será necessário resolver a incompatibilidade WAL por um procedimento
separadamente autorizado; não há autorização aqui para checkpoint, conversão de
journal, exclusão de auxiliares ou adaptação do leitor. Não se propõe abertura
immutable para ignorar WAL. A verificação pontual não elimina a corrida entre
inspeção e uma leitura futura.

### Ações mínimas pendentes — nenhuma executada

1. Delimitar e autorizar a correção operacional do impedimento WAL e a janela de
   exclusão de escritores, preservando os requisitos de ausência de escrita do piloto.
2. Autorizar separadamente a extensão operacional limitada: emissor V1, resolve_scope,
   dependência HTTP e sessão read-only ainda exigem SQLite descartável. Não basta
   trocar caminho ou ligar flag; os guards continuam intactos e não devem ser removidos
   sem substituição por limites explícitos de endpoint, identidade, banco e contas.
3. Depois de resolver os limites anteriores, obter autorização específica para uma
   revisão atual mínima e emissão V1 com health.goal_budget.read, curta validade e
   escopo aprovado, preservando certificados anteriores. O emissor atual não permite
   essa capacidade para banco operacional. Não emitir nem renovar nesta tarefa.
4. Somente em tarefa própria de piloto, revalidar titularidade/universo atual, usar
   autenticação restrita sem escrita e habilitação temporária com desligamento.

### Verificações desta inspeção

Assinatura/schema/validade e vínculos privados foram verificados com os mecanismos
existentes, sem resolver escopo operacional ou executar consultas. Hashes locais
dos documentos privados inspecionados e da configuração foram comparados antes/depois
de cada inspeção e permaneceram iguais; hashes não foram publicados. Tamanho e mtime
do banco/WAL/SHM permaneceram iguais durante a observação. São evidências limitadas,
sem afirmação de hash integral do banco ou de ausência de mudança em metadados de
acesso do sistema operacional. Nenhuma operação de escrita foi executada nesses arquivos.

Flag Health permanece false, ambiente development, ledger já habilitado na configuração
preexistente; nenhuma configuração persistente foi alterada. Testes históricos e
Playwright não repetidos: não houve alteração funcional. Validação desta entrega é
revisão documental e git diff --check. Zero fatos financeiros lidos, emissão/renovação,
manutenção SQLite, ativação, LIVE, dispatch, permits, importação Pierre, Engines,
push ou deploy. O piloto real continua NÃO EXECUTADO.

## 2026-11-10 — remediação técnica Health/Planning read-only

Estado IMPLEMENTED / DISPOSABLE VALIDATION / REAL PILOT NOT STARTED.
Autorização do proprietário limitada a remediar conexão e autenticação, com testes
descartáveis e inspeção de nomes/metadados privados. Baseline em develop
b07e60e832a8990ed0c74950ded5b2ac917f679a, sem alterações versionadas preexistentes.

Solução no owner SECURITY_AND_GOVERNANCE.md, seção remediação Health read-only
descartável. GET /planning/goals/budget-context mantém seu DTO, B7 get_goal_context,
GOAL e HEALTH_SAVINGS_AMOUNT. O novo POST /planning/goals/budget-context/session
verifica a senha com o caso de uso existente e autoriza o certificado V1 na mesma
sessão read-only. Não atualiza last_login_at, não emite refresh e limita o access
token a scope health.goal_budget.read e até 15 minutos. O login convencional fica
inalterado. Tokens restritos recebem 403 em outras APIs.

Flag PLANNING_HEALTH_READ_ONLY_ENABLED=false por padrão e cliente loopback exigido.
As sessões HTTP deste
consumidor são próprias, sem pool compartilhado, com mode=ro e query_only=ON.
O authorizer bloqueia inclusive DDL temporário e ATTACH. BEGIN conserva o snapshot
de autenticação, certificado e fonte. O fechamento dispõe o engine por request.
Nenhuma mudança na configuração geral dos Engines do aplicativo.

WAL e SHM, cabeçalho WAL mesmo sem auxiliares, ou journal de recuperação implicam
recusa. Não se usa immutable para ignorar WAL. O banco precisa estar em modo
rollback-journal sem auxiliares e quiescente. A checagem pré/pós-abertura não elimina
uma corrida contra mudança externa de modo; futura operação real deve assegurar
essa condição antes de habilitação. Nenhum modo do banco operacional foi consultado
ou alterado nesta tarefa. A restrição descartável continua protegendo o caminho.

Inspeção privada de metadados em %LOCALAPPDATA%/FinAnalytics/security/personal-ledger
encontrou certificate.json, 5841 bytes, modificado em 2026-11-01, além do marcador
de instalação e um arquivo de revisão com nome compatível. O caminho configurado
aponta para um certificado ausente em um subdiretório de ativação. Nenhum conteúdo
privado foi aberto, copiado, validado ou alterado. Não se atribui validade ou escopo
ao candidato somente por ele existir. Não houve emissão/renovação operacional.

Demonstração existente em tests/e2e/goal_budget_context_demo.py. Na raiz, definir
PYTHONPATH para a raiz e HEALTH_CONTEXT_READ_ONLY_LOGIN=true antes de executá-la.
O harness aloca SQLite/certificados sintéticos, ativa a flag apenas no processo e
direciona o transporte do formulário de login ao novo endpoint real. Senha, JWT,
certificado e leitura não são simulados nesse fluxo. Sem essa opção, o login de
demonstração anterior continua convencional. O frontend é iniciado no procedimento
descartável já documentado, com API 127.0.0.1:8083/api/v1 e porta 3003.

A sessão restrita permite o cartão Health, cópia explícita e USER_OVERRIDE, mas
não autoriza listagem de metas, cálculo R6.5 ou outros laboratórios. O Planning
existente exibe os respectivos estados de acesso indisponível. O frontend de
produção não recebeu um novo seletor de login. Uma futura entrada de UX específica
deve preservar essa separação. O fluxo convencional de Planning continua coberto
pelas regressões R6.5 e do componente.

Verificações finais, 317 testes backend e 39 testes do componente frontend passaram,
com TypeScript, ESLint direcionado, compilação Python e git diff --check aprovados.
O frontend não foi alterado e o build Next não foi repetido por esse motivo.
Permanecem os avisos de depreciação JWT datetime.utcnow e Pydantic já existentes.
Testes de driver verificam SELECT e recusas de INSERT/UPDATE/DELETE/DDL/TEMP/ATTACH,
query_only não desabilitável por SQL e impossibilidade física de escrita mesmo
removendo authorizer/query_only apenas no teste descartável. Banco ausente não é
criado. Hashes dos arquivos sintéticos, incluindo WAL/SHM quando presentes, são
preservados nas leituras/recusas. Não há afirmação sobre metadados de acesso do SO.
O engine convencional ainda escreve na fixture após encerramento da sessão read-only.

Autenticação válida preserva last_login_at e bytes dos arquivos. Senha inválida,
usuário inexistente, token expirado, escopo inválido, certificado insuficiente,
flag desligada, cliente externo e produção são recusados. As regressões do certificado cobrem ainda
revogação, expiração, assinatura, usuário, banco, geração e universo divergentes,
com spies confirmando negativa antes de GOAL/Health/Goals.

Playwright real percorreu seis fluxos por viewport, 798x676 e 390x844, total 12.
Senha inválida, login restrito e leitura/cópia/edição, certificado insuficiente,
certificado ausente, desligamento e logout/limpeza foram verificados. Larguras
783/798 e 375/390 sem overflow da página. Transporte de login direcionado somente
no harness, nenhuma interceptação dos fatos Health. Capturas sintéticas no registro
da execução. Nenhuma credencial real foi usada.

Próxima ação mínima para retomar o piloto real, sob autorização própria de acesso
privado e financeiro. Validar o candidato existente e sua revisão vigente, definir
o certificado específico sem sobrescrever anteriores, confirmar o modo/quiescência
SQLite e delimitar habilitação temporal read-only e entrada autenticada. Esta tarefa
não inicia essa execução. Nenhum teste acessa o SQLite operacional. Zero LIVE,
dispatch, permits, escrita financeira operacional, importação, alterações em Engines,
push ou deploy. A configuração persistente do proprietário foi preservada.

## 2026-11-09 — preparação do piloto local read-only Health

O proprietário autorizou preparar e executar um piloto local temporário do endpoint
GET /api/v1/planning/goals/budget-context, capacidade health.goal_budget.read,
finalidade GOAL e fato HEALTH_SAVINGS_AMOUNT, somente no universo proprietário
certificado. Escrita, outros endpoints financeiros, IA LIVE, permits, importação,
produção, push e deploy permanecem proibidos. Baseline verificado em develop,
fb5d09105751f6ad96e2c11a798339a30d696d8a, sem alterações versionadas preexistentes.

Estado da execução REAL PILOT BLOCKED / NO OPERATIONAL ACTIVATION.

A inspeção foi limitada a configuração e metadados privados necessários. O caminho
configurado para certificado é absoluto, mas o arquivo não existe. O marcador de
instalação existe e contém JSON legível; seus identificadores não foram divulgados.
A ausência impediu validar assinatura, expiração, capacidades, usuário e contas.
Foi solicitado ao proprietário somente o caminho do certificado ou da revisão
privada vigente, sem segredos ou conteúdo. Não houve procura indiscriminada por
arquivos privados, nova revisão de inventário ou atribuição presumida de titularidade.
Nenhuma emissão, cópia ou substituição de certificado ocorreu.

Verificação pontual do código confirma que a capacidade é reconhecida pelo V1,
mas emissão, verificação e endpoint continuam recusando banco não descartável.
Esses guards não foram alterados. O emissor V1 já usa conexão SQLite mode=ro e
criação exclusiva de arquivos privados. Seu menor prazo atual é um dia; nenhuma
validade operacional foi emitida nesta execução. Uma eventual janela de processo
deve ser delimitada explicitamente e pode terminar antes da expiração do certificado.

A infraestrutura HTTP atual usa conexões SQLite comuns. BEGIN estabelece snapshot
de leitura, mas não impõe read-only ao driver. AuthenticateUserUseCase.execute
também chama update_last_login. Por isso o login operacional normal não foi
executado. Uma futura execução precisa usar sessões efetivamente mode=ro para
autenticação/escopo/fonte, reutilizar autenticação válida existente e delimitar o
acesso ao endpoint autorizado. Não se deve fabricar token ou ignorar get_current_user.
A concessão temporária deve iniciar desligada, expirar e ser desabilitável antes
das fontes. Nenhuma flag persistente, serviço ou bypass foi criado nesta tarefa.

Continuidade mínima depende da referência privada solicitada. Depois de validar
seu escopo, a emissão específica deve reutilizar revisão atual do universo aprovado
e o emissor V1, sem sobrescrever certificados ou mudar instalação/generation.
Se não houver revisão vigente suficiente, exigir apenas a revisão concreta das
contas/conexão necessária ao contrato. Somente então preparar e testar a habilitação
temporária read-only e o desligamento em dados descartáveis, antes de qualquer
consulta real. O usuário já autorizou esse piloto limitado; falta comprovar os
pré-requisitos, sem inferir uma nova autorização financeira geral.

Regressões desta execução, 40 testes backend de certificação/contexto passaram.
Playwright utilizou exclusivamente o harness descartável existente em 127.0.0.1,
com auth, certificado sintético e contrato Health reais sobre transações fictícias.
Sete fluxos passaram, autorizado/cópia/edição/R6.5, ausência e negativa sem certificado
em cada viewport 798x676 e 390x844, mais logout/limpeza no mobile. A ausência de fonte
foi controlada no harness. Larguras de página 783/798 e 375/390, sem overflow.
Os valores exibidos pertencem apenas à fixture e não são evidência operacional.
Nenhum pytest ou Playwright foi executado contra o banco operacional.

O desligamento operacional é NOT APPLICABLE / NEVER ENABLED. A recusa após retirada
do certificado foi observada somente no ambiente descartável. Os dois processos de
teste foram encerrados e seus controles temporários removidos. O processo preexistente
em 127.0.0.1:8082 foi preservado; não foi usado para consultar dados operacionais.
ENVIRONMENT=development e LOCAL_LEDGER_ENABLED=true eram valores preexistentes e
permaneceram inalterados. Essa flag genérica não libera este consumidor operacional.

Nenhuma conexão operacional foi aberta, portanto não houve comparação de hashes,
leitura de WAL/SHM, backup, restauração ou exame de conteúdo financeiro. Não se declara
integridade operacional revalidada por uma leitura que não ocorreu. Código e runtime
não foram alterados. git diff --check passou; TypeScript/build não foram repetidos
porque houve somente registro documental. Zero LIVE, dispatch, permits, escrita
financeira operacional, importação Pierre, alteração de Engines, push e deploy.

## 2026-11-09 — integração descartável Health/Planning ao escopo certificado

Estado IMPLEMENTED / DISPOSABLE CERTIFIED READ / OPERATIONAL ACTIVATION BLOCKED.
O proprietário aprovou a interface Health → orçamento no escopo demonstrado,
sujeito a revisões futuras. Autorizou separadamente esta integração com certificados
e dados exclusivamente descartáveis. Baseline fddd620cf743ca1b43f28f955b02fd0edd37ede6,
branch develop e sem alterações versionadas preexistentes.

A capacidade V1 aditiva health.goal_budget.read autoriza exclusivamente o consumidor
GET /api/v1/planning/goals/budget-context, finalidade GOAL e saída mínima
HEALTH_SAVINGS_AMOUNT. read genérico não satisfaz essa exigência. O emissor existente
exige escolha explícita e recusa destino não descartável para a nova capacidade.
Os certificados antigos conservam suas capacidades. Política de segurança no
owner SECURITY_AND_GOVERNANCE.md, seção Health/Planning GOAL certified disposable reader.

Fluxo efetivo, autenticação existente → validação do banco descartável da sessão →
BEGIN de leitura → resolve_scope com capacidade específica → B7 get_goal_context →
B5 e fontes próprias → DTO existente. O guard de ambiente/engine permanece antes
das sessões. Certificado, banco, instalação, geração, conexão, usuário, validade,
revogação e universo de contas são verificados pelo mecanismo existente. O banco
da sessão é conferido antes de abrir a transação e novamente pelo verificador.
Não há mudança em Engines, titularidade B5, allowlists ou semântica CLOSED_PERIOD.

Na negativa, não há chamada ao contexto GOAL nem às fontes de Goals/Health.
401/403 mantêm mensagem segura e removem a referência consultada e a cópia.
O orçamento já escolhido pelo mesmo usuário continua sendo hipótese editável,
com origem inicial explícita. Logout/troca de sessão remove hipótese, origem e
contexto anteriores. Nenhuma interface administrativa de certificados foi criada.

A demonstração tests/e2e/goal_budget_context_demo.py mantém os comandos da seção
de implementação original. Agora provisiona uma instalação/certificado sintéticos
na raiz descartável já protegida, uma conta e transações CLASSIFIED fictícias para
09/10/11 de 2026. No cenário normal, HealthFinancialQuery e os serviços reais
produzem 150.00 a partir de 1000.00/850.00; a fonte Health não é substituída nesse
fluxo. A emissão é preparação isolada autorizada pelo proprietário para testes.

HEALTH_CONTEXT_CERTIFICATE_MODE_FILE é um controle privado opcional do harness.
Conteúdo valid fornece o certificado específico, missing remove apenas a cópia
sintética e insufficient fornece certificado com read genérico. other-user prepara
uma segunda identidade de teste no login, preservando o primeiro usuário e a FK da
meta. A conta adicional é definida no próprio harness e usa a senha demonstrativa
existente. Com duas identidades, o guard single-user recusa a leitura. Esses modos
não são endpoints e não se aplicam ao ambiente operacional. Reiniciar o harness
cria uma instalação descartável nova. HEALTH_CONTEXT_TEST_MODE_FILE continua
disponível para ausência, zero e erro controlados. Não há fallback de autorização.

Verificações direcionadas, 40 testes de contexto/certificação, incluindo 24 novos,
e 399 regressões do mecanismo ledger/R6.5/titularidade passaram, total 439 testes
backend distintos. Cobrem assinatura, ausência, expiração, revogação, geração,
instalação/conexão/banco divergentes, capacidade genérica/desconhecida/combinação
desconhecida, ledger desligado, identidade divergente, segundo usuário e universo
de contas alterado. Spies confirmam zero chamadas às fontes nas negativas;
comparação integral do SQLite sintético confirma ausência de escrita nos requests.
Casos positivos exercitam a query Health real, proveniência, zero e null.

39 testes do componente frontend passaram, incluindo remoção da referência após
renovação negada, cópia, edição USER_OVERRIDE e limpeza de identidade. Playwright
no navegador real verificou oito fluxos complementares, três por viewport
(válido/cópia/edição/R6.5, certificado ausente e capacidade insuficiente), mais
logout e segunda identidade no mobile. Viewports 798x676 e 390x844, larguras da
página 783/375, sem overflow. A navegação existente mantém rolagem interna.
Não houve interceptação do contrato backend no cenário autorizado. O controle
de certificados é exclusivo do harness. Capturas visuais estão no registro da
execução. A primeira preparação de troca de identidade encontrou FK e foi
corrigida no harness, sem desabilitar restrições.

TypeScript, ESLint, compilação Python, build padrão Next/Turbopack de 38 rotas e
git diff --check passaram. O build precisou ser repetido fora da sandbox para
obter a fonte Inter oficial; o aviso Recharts de prerender existente é não fatal.
O arquivo gerado .next/dev/types/routes.d.ts
estava truncado; foi regenerado pelo Next sem alteração em configuração ou fontes
da aplicação. Nenhum pacote foi instalado.

Próxima candidata, mediante autorização separada, delimitar a habilitação local
read-only deste consumidor no escopo financeiro real. Exigirá decisão explícita
sobre o ambiente e capacidade a emitir, validade/revogação e aplicação dos guards
existentes ao universo aprovado. O significado temporal de CLOSED_PERIOD precisa
continuar explícito. A inspeção/emissão privada real e remoção dos bloqueios
descartáveis não foram autorizadas nem executadas aqui. Produção segue desabilitada.
Zero LIVE, dispatch, permits, leitura/escrita SQLite operacional, importação Pierre,
alteração de Engines, push e deploy.

## 2026-11-09 — aceitação preparada e prontidão Health avaliada

Estado HUMAN ACCEPTANCE PENDING / OPERATIONAL READ BLOCKED. A autorização desta
tarefa cobre demonstração descartável, textos e avaliação pontual. O baseline
verificado é 8893dc33cbe49fa7b701a4187e3bacc92d41878b, em develop e sem alterações
versionadas preexistentes. A aceitação anterior de R4-G.1–R4-G.8 conserva seu escopo.

### Experiência e roteiro do proprietário

O cartão agora explica que o mês foi encerrado no calendário e que a referência
não atesta conciliação dos registros. Elegibilidade, cópia, titularidade e cálculo
permanecem inalterados. O procedimento descartável da seção seguinte continua
válido. Executar o backend na raiz e o frontend dentro de frontend, em terminais
separados. A conta de teste está definida em planning_explanation_ui_demo.py.
Não utilizar credenciais operacionais. Os processos desta verificação foram
encerrados, portanto devem ser iniciados novamente para a avaliação humana.

Em http://127.0.0.1:3003/wealth-intelligence/planning, abrir Objetivo → Meta
cadastrada → Distribuir orçamento. Marcar a meta sintética. Abrir Data-base e
convenções e informar 28/10/2026. Preencher orçamento 100,00, horizonte 12 e retorno
0. Conferir referência 150,00, competência 10/2026, origem e aviso de substituição.
Copiar explicitamente e editar para 175,00. Informar aportes A/B de 50,00 e clicar
Comparar cenários. Esperado em cada distribuição, 125,00 não alocados e projeção
600,00. Alterar a data para 09/11/2026 demonstra competência aberta sem cópia;
o orçamento manual é preservado e o resultado anterior deixa de ser exibido.

Para estados opcionais da demonstração, definir HEALTH_CONTEXT_TEST_MODE_FILE
para um arquivo local de teste antes de iniciar o backend. Conteúdo zero retorna
zero legítimo, missing retorna ausência e error produz falha controlada. Sem esse
arquivo, o modo é ready. Após alterar seu conteúdo, trocar a data-base ou consultar
novamente explicitamente. Esse controle é privado do harness, sem API adicional.

Checklist a responder pelo proprietário, sem marcação automática

- Clareza. Entendo a natureza histórica, competência e origem, sem garantia futura.
- Controle. A cópia é explícita, a substituição é compreensível e a edição mostra
  USER_OVERRIDE preservando a origem inicial.
- Disponibilidade. Distingo referência elegível, competência aberta, zero e
  Indisponível. Entendo fechamento temporal e a ausência de atestado de conciliação.
- Usabilidade. Consigo calcular e interpretar A/B, com leitura adequada em desktop
  e mobile. Posso voltar ao exemplo preenchendo novamente os dados acima.

### Prontidão futura e classificação das pendências

Contrato de dados compatível. GOAL B7 delega a B5, sua allowlist inclui
HEALTH_SAVINGS_AMOUNT e o DTO público filtra exclusivamente essa referência.
HealthSmartContextSource → PlanningHealthReadAdapter → HealthFinancialQuery →
HistoricalFinancialMetricsService conserva a autoridade dos serviços existentes.
Valores são Decimal/string, zero e null distintos. O consumidor não recalcula
poupança. R6.5 continua recebendo uma hipótese escolhida pelo usuário.

Titularidade atual. get_current_user autentica; SingleTenantUserScopeGuard.resolve
precede as fontes B5 e recusa identidade divergente, zero ou múltiplos usuários.
GoalBudgetSession é recriado por identidade/token; GoalBudgetReference cancela e
descarta consultas antigas. Não há cache financeiro compartilhado nesse fluxo.
Testes cobrem a troca de identidade e de data-base. E2E mantém uma conta descartável,
conforme o guard single-user existente.

Bloqueio material para futura habilitação. HealthFinancialQuery agrega o ledger
consolidado sem filtro de usuário/conta certificada. O guard single-user verifica
a identidade local, mas esse caminho não chama resolve_scope/CertifiedLedgerScope
nem verifica o certificado do ledger. SECURITY_AND_GOVERNANCE.md e ADR-031 delimitam
que a autorização pessoal-local Pierre não se estende automaticamente a Health,
Planning ou R2. Remover require_disposable_budget_context seria insuficiente.
É necessária decisão explícita sobre a ponte de leitura desse escopo consolidado
para este consumidor GOAL, seguida de integração ao mecanismo existente, antes
de qualquer habilitação operacional. Não é proposta uma nova arquitetura de
permissões, certificação financeira ou cálculo.

Certificados ausentes, expirados ou inválidos. Atualmente o endpoint recusa banco
operacional com 503 BUDGET_CONTEXT_DISABLED antes das sessões deste consumidor,
independentemente do certificado. O verificador existente do ledger contém recusa
para ausência, assinatura inválida, expiração, revogação e vínculos inconsistentes,
mas não integra este caminho Health. Seu estado privado atual não foi consultado.
A futura ponte deve provar essas recusas antes da leitura financeira, na mesma
sessão/snapshot autorizado, com fixtures descartáveis. Um certificado válido só
será reutilizável se seu escopo aprovado cobrir a consulta consolidada.

Competência. CLOSED_PERIOD representa fechamento temporal da leitura até o último
dia; o consumidor ainda exige mês passado no relógio do servidor. Datas de meses
passados são normalizadas ao fim daquele mês. Não existe evidência de fechamento
contábil neste contrato. as_of_date seleciona a competência econômica com fatos
governados disponíveis no momento da leitura, sem replay do conhecimento histórico.
O uso futuro desse mesmo significado requer confirmação do proprietário. Exigir
conciliação formal demandaria contrato específico, sem regra inventada nesta tarefa.

Ajuste necessário identificado e realizado. A interface esclarece fechamento
temporal para evitar interpretação de conciliação certificada. Nenhum outro ajuste
funcional impeditivo foi observado no fluxo descartável.

Melhorias futuras opcionais. As abas de intenção existentes mantêm rolagem interna
no mobile; a página não transborda. Um E2E multiusuário simultâneo demandaria escopo
diferente do guard atual; os testes de troca de sessão já cobrem a limpeza local.

Próxima ação mínima proposta, ainda sem autorização de implementação. Após a
avaliação humana, aprovar um pacote limitado de integração da leitura Health ao
escopo certificado existente, preservando GOAL, DTO mínimo e hipótese explícita.
Validar ausência/expiração/revogação/assinatura, usuário e universo de contas com
dados descartáveis. Não remover o bloqueio operacional nesta tarefa. Acesso real
posterior exige autorização própria, sem mudanças em Engines ou tabelas financeiras.

### Verificação complementar

20 testes backend de contexto/titularidade e 38 testes do componente passaram.
Playwright via navegador real verificou quatro fluxos complementares, principal
e ausência no desktop 798x676, principal e competência aberta no mobile 390x844.
O fluxo principal exercitou cópia, aviso de substituição, edição USER_OVERRIDE e
cálculo R6.5 real no backend descartável. A ausência foi controlada no harness;
o restante reutilizou auth, compositor, endpoint e Engines existentes. Os screenshots
desktop/mobile estão no registro desta execução. Larguras de página 783/798 e
375/390, sem overflow horizontal. Isso não constitui aceitação humana.

TypeScript, ESLint direcionado e build padrão Next/Turbopack passaram, com 38 rotas.
O aviso Recharts de dimensões durante prerender já existente permanece não fatal.
git diff --check passou. Nenhuma suíte histórica integral foi repetida.
Zero LIVE, dispatch, permits, leitura/escrita SQLite operacional, importação Pierre,
alteração de Engines, ativação operacional, push ou deploy.

## 2026-11-09 — referência mensal Health implementada em ambiente isolado

A autorização expressa do proprietário cobre a implementação e validação com dados
sintéticos/descartáveis do pacote Referência mensal Health no orçamento de metas.
Estado IMPLEMENTED / ISOLATED TESTS PASSED / HUMAN ACCEPTANCE PENDING.

GET /api/v1/planning/goals/budget-context?as_of_date=YYYY-MM-DD exige autenticação,
reutiliza SmartContextConsumerFoundation.get_goal_context e expõe somente
HEALTH_SAVINGS_AMOUNT. O compositor B5 verifica titularidade antes das fontes.
O DTO mínimo contém valor decimal string/null, BRL, competência, data-base pedida,
data da leitura, fonte, semântica DERIVED, escopo seguro, disponibilidade,
frescor, elegibilidade e motivo estável. Parâmetros adicionais são recusados.
Fonte, dono, tipo monetário, semântica, política e escopo devem corresponder ao
Health permitido. Erros de titularidade retornam 403 com mensagem segura.

A cópia exige referência disponível não negativa e centesimal, período compatível,
SUGGESTED_REFERENCE, USE_AS_REFERENCE e CLOSED_PERIOD da fonte, além de competência
anterior ao mês corrente do servidor. A fonte Health vigente define fechamento
temporal por leitura até o último dia da competência. Datas-base em competências
passadas são normalizadas ao fim desse mês para obter essa referência mensal.
CLOSED_PERIOD vem do compositor existente. Meses correntes, metadados ausentes,
referências obsoletas e proveniência inválida ficam inelegíveis. A regra é aplicada
no backend. Zero é elegível quando os demais critérios se cumprem. Null permanece
indisponível. Ausência do item é REFERENCE_ABSENT, enquanto ausência de fato na
fonte é SOURCE_UNAVAILABLE.

A proteção de ativação permite somente development com engine SQLite reconhecido
pela capacidade descartável existente. Produção e banco operacional recebem
503 BUDGET_CONTEXT_DISABLED antes de abrir sessão para este consumidor. A leitura
operacional continua dependente de autorização específica futura. A allowlist,
os guards e os Engines existentes conservam suas autoridades.

No Planning, Objetivo → Meta cadastrada → Distribuir orçamento mostra o cartão
Referência de poupança mensal. O valor é histórico e a advertência sobre os meses
futuros é visível. Carregar contexto preserva o orçamento preenchido. Usar como
referência no orçamento copia mediante clique e avisa quando substituirá entrada
existente. A origem inicial conserva competência e valor. Edição posterior é
identificada como USER_OVERRIDE. Cópia e edição preservam o cálculo R6.5 por ação
explícita. Troca de data-base recria o cartão e cancela respostas antigas, mantendo
origem/competência da hipótese já escolhida. Troca de sessão limpa o formulário.
Erros removem elegibilidade e oferecem nova consulta explícita.

A expectativa explícita de OpenAPI da regressão R6.5 foi reconciliada manualmente
com os endpoints R4 existentes e a nova consulta contextual.

Validação final com 243 testes backend de contexto, B5/B7, titularidade e R6.5,
53 testes frontend de componente/formulário, TypeScript, ESLint, compilação Python,
12 fluxos Playwright e build padrão Next/Turbopack de 38 rotas aprovados. O build
preserva o aviso Recharts de dimensão durante prerender já existente. Playwright
usou 798x676 e 390x844, com seis casos por viewport. Verificou referência → cópia →
edição → cálculo real A/B, competência aberta, zero, ausência, erro e troca rápida
de datas. Não houve overflow da página. As abas existentes possuem rolagem interna
no mobile. A troca de identidade foi validada por testes de componente e backend
com guard real. O ambiente E2E usa uma única identidade descartável, compatível
com o guard single-user vigente.

A demonstração reproduzível está em tests/e2e/goal_budget_context_demo.py.
Na raiz, definir PYTHONPATH para a raiz e executar

```powershell
$env:PYTHONPATH=(Get-Location).Path
.\.venv\Scripts\python.exe tests/e2e/goal_budget_context_demo.py
```

No frontend, em outro terminal

```powershell
$env:NEXT_PUBLIC_API_URL='http://127.0.0.1:8083/api/v1'
npm.cmd run dev -- --hostname 127.0.0.1 --port 3003
```

Abrir http://127.0.0.1:3003/wealth-intelligence/planning. A conta descartável é a
definida no módulo planning_explanation_ui_demo.py, reutilizado pelo harness.
Selecionar a meta sintética, data-base 28/10/2026, horizonte 12 e retorno zero.
A referência de 150.00 é produzida pelo serviço Health existente a partir de
1000.00 de entrada e 850.00 de saída sintéticas. Copiar, editar o orçamento para
175,00, alocar 50,00 em A/B e comparar. R6.5 retorna 125.00 não alocados e projeção
600.00 em cada distribuição. O harness substitui apenas a leitura Health, mantém
auth/guard/Goal reader/compositor/endpoint/Engine reais e bloqueia geração e rede
externa. SQLITE é restrito a raízes descartáveis. Encerrar com Ctrl+C.

Evidência minimizada em evidence/HEALTH_GOAL_BUDGET_CONTEXT_2026-11-09.json.
A aceitação humana desta funcionalidade está pendente. A aprovação anterior do
piloto simulado R4-G conserva seu escopo. Próxima candidata é avaliação desta
experiência e, mediante autorização específica, avaliação de prontidão da leitura
operacional. Esta tarefa realizou zero LIVE, dispatch, permits, escrita financeira
operacional, importação Pierre, alteração de Engines/SQLite operacional ou push/deploy.

## 2026-11-09 — encerramento do piloto simulado e próximo pacote funcional

O proprietário aceitou o escopo demonstrado R4-G.1–R4-G.8 e a consolidação visual
em c77c0c7da28a7d9a546830077ecf25008c11f2ae, sujeito a revisões futuras. A declaração
está em AI_AND_LLM.md. O ciclo de demonstrações simuladas está encerrado e aceito.
R4-G completo permanece NOT COMPLETE e LIVE/produção permanecem NOT AUTHORIZED.
Propostas históricas de novas fixtures ficam superadas pela prioridade funcional
abaixo. Evidências anteriores conservam seus registros datados.

### Referência mensal Health no orçamento de metas

**Estado** IMPLEMENTED / ISOLATED TESTS PASSED / HUMAN ACCEPTANCE PENDING.
O contrato abaixo preserva a delimitação aprovada e deve ser lido com o registro
de implementação de 2026-11-09 acima.
**Enquadramento** Primeira fatia delimitada da Journey B Health–Smart Context–
Planning prevista nesta fila. Seleção de prioridade baseada na preferência de
produto do proprietário nesta tarefa. Reutiliza a Journey A R6.5 entregue e aceita.

#### Problema e resultado visível

Ao distribuir aportes entre metas, o proprietário informa um orçamento sem uma
referência mensal contextual nessa experiência. Entregar em Planning → Objetivo →
Meta cadastrada → Distribuir orçamento um cartão de poupança realizada do período,
com fonte, competência, classificação DERIVED e completude/frescor. Uma ação
explícita Usar como referência copia o valor elegível para o orçamento editável.
O valor copiado torna-se uma hipótese do cenário com proveniência preservada.
O proprietário pode alterá-lo manualmente e calcular A/B pelo serviço R6.5 atual.

Poupança realizada é um resultado passado do Health. A interface deve explicar
esse significado e manter a capacidade sustentável e as projeções futuras como
questões distintas. Aporte, retorno e inflação conservam sua semântica de
premissas explícitas. O orçamento continua editável e a divulgação de excesso
segue D3 do contrato R6.5.

#### Base existente verificada

- R6.1–R6.5 já fornecem seleção de metas próprias, preview conjunto e orçamento A/B.
- R6.5-C já integra a distribuição ao Planning e foi aceito. Este pacote acrescenta
  a referência contextual à experiência existente.
- SmartContextConsumerFoundation.get_goal_context delega ao compositor R2 B5/B7.
- FEATURE_ALLOWLISTS[GOAL] já inclui HEALTH_SAVINGS_AMOUNT. O compositor o produz
  como SUGGESTED_REFERENCE / USE_AS_REFERENCE, com proveniência e período.
- FEATURE_ALLOWLISTS[PLANNING] contém patrimônio de investimentos e premissas.
  Consumir o contexto GOAL corresponde ao orçamento de metas desta entrega.
- SingleTenantUserScopeGuard.resolve é executado pelo compositor antes das fontes.
  A query Health isolada opera em escopo consolidado. O consumidor deve respeitar
  a fronteira de titularidade do compositor e as restrições operacionais aplicáveis.
- ExplainCertifiedPlanningScenario já existe, é Fake-only e recusa processamento
  remoto de Planning. O laboratório Gemini sintético e o cache também existem.
  Integração consultiva com modelos reais permanece uma autorização posterior.

#### Contratos reutilizados e limite funcional

Reutilizar SMART_FINANCIAL_CONTEXT_CONTRACT.md, a fundação B7, os tipos SmartValue,
GOAL_BUDGET_PREVIEW_CONTRACT.md D1–D3 e as regras de Planning em PLANNING_UX_CONTRACT.md.
Este é um contrato proposto de consumidor, condicionado à aprovação específica.
O conjunto de fatos exposto fica restrito a HEALTH_SAVINGS_AMOUNT da allowlist GOAL.
Campos de renda declarada, descrições de transações e detalhes bancários continuam
fora do DTO desse cartão. O DTO conserva Decimal como string ou null, estado,
semantic_type, owner/source, scope seguro, reference_period, freshness e reason.

Reutilizar a data-base do formulário de orçamento como as_of_date do contexto.
Validar data civil válida e até a data atual do servidor. Meses anteriores usam
seu fim de mês para a leitura mensal conforme o contrato da fonte. O período
parcial atual permanece explicitamente marcado. A ação de cópia fica disponível
apenas para referência monetária presente, elegível e de período fechado.
Valores zero elegíveis continuam visíveis como zero e podem ser copiados.
Estados parciais, ausentes, obsoletos ou inelegíveis exibem o motivo e preservam
a entrada manual. Alterar data-base invalida a referência anterior e exige nova
leitura. Valores de orçamento já editados conservam sua identificação de origem
e o período original até nova escolha explícita. A resposta tardia de um período
ou identidade anterior deve ser descartada.

#### Fatia técnica mínima

1. Acrescentar ao router Planning uma leitura autenticada proposta
   GET /api/v1/planning/goals/budget-context?as_of_date=YYYY-MM-DD. Identidade vem
   exclusivamente da autenticação. Resolver pelo get_goal_context existente,
   retornar somente a referência Health permitida e seus metadados seguros.
   Confirmar os mapeadores existentes antes de introduzir um novo DTO.
2. Reutilizar sessão de leitura e tratamento de erros do projeto. Titularidade
   inválida deve recusar a leitura antes de acessar fontes. Avaliar o custo das
   leituras internas existentes do compositor e evitar expor dados adicionais.
3. Integrar o cartão no GoalBudgetCapability, usando os formatadores pt-BR e o
   cliente HTTP atual. Copiar apenas mediante clique. Marcar edição posterior como
   USER_OVERRIDE. Usar os mesmos contratos de cálculo e apresentação A/B atuais.
4. Implementar e testar em ambiente descartável. A execução contra dados
   operacionais exige autorização específica de leitura e escopo de titularidade
   vigente. A implementação isolada pode ser avaliada com fixtures de teste
   existentes e transporte controlado.

Módulos previstos

- backend/application/services/smart_context_consumer_foundation.py e
  smart_financial_context_service.py como fronteiras existentes.
- backend/application/services/smart_context_sources.py e
  single_tenant_user_scope.py como autoridades reutilizadas.
- backend/api/routers/planning.py, backend/api/dependencies/planning.py,
  backend/application/dtos/planning_dto.py e backend/api/planning_mapping.py,
  somente onde o contrato HTTP exigir adaptação.
- frontend/src/lib/planning.ts e os componentes GoalBudgetCapability.tsx,
  GoalBudgetResults.tsx sob frontend/src/app/wealth-intelligence/planning/components/.

#### Critérios de aceitação e validação prevista

- Cartão apresenta valor exato, período, proveniência, significado e estado.
- Visita inicial mantém o orçamento manual até uma ação explícita de cópia.
- Cópia elegível e edição manual mantêm origem e semântica distintas.
- Parcial, ausente, obsoleto, erro e acesso recusado têm estados compreensíveis.
- Zero legítimo permanece zero. Null permanece indisponível.
- Troca de usuário, logout ou data-base elimina contexto obsoleto da interface.
- Payloads de cálculo A/B preservam os valores e o contrato R6.5 vigente.
- Testes backend direcionados a DTO, autenticação, titularidade com duas
  identidades, allowlist, períodos e leitura. Provar recusa antes das fontes.
- Testes de componente para estados, cópia, override, erros e respostas tardias.
- E2E com backend real sobre dados descartáveis, desde seleção da meta até
  referência → cópia → edição → cálculo → resultado, em 798x676 e 390x844.
- Regressões pertinentes R2 B5/B7 e R6.5, TypeScript, ESLint, build e diff-check.

#### Riscos materiais e autorização necessária

O risco principal é tratar referência histórica como capacidade futura ou aceitar
um escopo financeiro sem titularidade verificada. Preservar os rótulos semânticos
e a recusa do guard existente. A disponibilidade operacional dos dados Health
precisa ser verificada apenas dentro de uma autorização de leitura válida.

A implementação desta nova capacidade requer aprovação específica deste pacote,
incluindo o endpoint proposto e a regra de cópia somente de período fechado.
Ativação e leitura operacional serão decisões explícitas. O pacote pode começar
com implementação/testes descartáveis, mantendo as políticas operacionais atuais.
O escopo é integração de referências certificadas no Planning. Modelos locais,
Gemini, permits, persistência financeira e expansão de allowlists conservam seus
gates próprios. Nenhuma implementação substancial foi iniciada nesta tarefa.

#### Prompt técnico sugerido para autorização

Autorizar a implementação isolada do pacote Referência mensal Health no orçamento
de metas descrito nesta seção. Entregar o cartão em Objetivo → Meta cadastrada →
Distribuir orçamento, com origem, período, elegibilidade e cópia explícita para
orçamento editável. Reutilizar o contexto GOAL B5/B7 e HEALTH_SAVINGS_AMOUNT,
guards existentes, R6.5 e componentes atuais. Aplicar as regras de período fechado,
zero/null, override, data-base e limpeza de sessão deste contrato. Implementar o
endpoint autenticado proposto com DTO mínimo, sem dados arbitrários do cliente.
Executar testes direcionados e E2E real com armazenamento descartável nos dois
viewports. Manter execução de IA e escrita financeira em zero, sem acesso ao
SQLite operacional, push ou deploy. Criar um único commit local após validação.
Solicitar autorização separada para ativação e leitura de dados reais.

## R4-G.8 — restricted priority-transition slice delivered, 2026-11-05

The owner authorized only the same-Goal synthetic priority transition. Existing
R6.5 defensive domain semantics allow TARGET_MISSING to become CURRENT_AMOUNT_MISSING
when only a valid target is supplied. The Goal remains unavailable and no
calculation is fabricated. The existing comparison endpoint/panel now shows that
transition with structured rejection cases; prior fixtures and production guards
remain intact. 280 backend / 97 frontend tests, 36 desktop/mobile Playwright flows,
static checks and standard build passed. Human acceptance pending. Contract and
evidence: AI_AND_LLM.md and `evidence/R4_G_8_BLOCKER_TRANSITION_2026-11-05.json`.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE, with no LIVE or permits.
Recommended next work: consolidate the current visual experience and obtain human
acceptance before additional fixtures. No R4-G.9 implementation or authorization.

## R4-G.7 — restricted owner grant and partial recovery delivered, 2026-11-05

The owner authorized only a deterministic simulated partial-recovery case. The
R6.5 per-Goal contract supports one Goal recovering while another remains
unavailable, with one precedence-selected reason per Goal. The existing comparator
and Planning panel expose that distinction without changing financial authority,
previous fixtures, permits or Gemini cache. 264 backend / 89 frontend tests,
36 desktop/mobile Playwright flows, static checks and standard build passed;
human acceptance remains pending. Contract/evidence: AI_AND_LLM.md and
`evidence/R4_G_7_PARTIAL_RECOVERY_2026-11-05.json`. Full R4-G remains EXECUTION
NOT AUTHORIZED / NOT COMPLETE. No LIVE or permits. A same-Goal reason-precedence
transition is a candidate only, subject to defensive fixture scope and separate
authorization. No R4-G.8 execution is authorized or implemented.

## R4-G.6 — restricted owner grant and recovery slice delivered, 2026-11-04

The owner authorized only a fixed synthetic before/after availability transition
through the existing R6.5 service. Planning now displays the supplied 10.00 source
fact, recovered comparison, resolved missing-current impediment and remaining
nulls, separate from A/B and offline/online. Prior G.1–G.5 oracles are preserved.
244 backend / 80 frontend tests, 34 real local HTTP Playwright flows, static checks
and standard production build passed; human acceptance is pending. Contract and
evidence: AI_AND_LLM.md and `evidence/R4_G_6_RECOVERY_2026-11-04.json`.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE. No LIVE or permits.
A further independent-premise availability case is a candidate only, subject to
existing contract support and separate owner authorization. No R4-G.7 execution.

## R4-G.5 — restricted owner grant and nullable-result slice delivered, 2026-11-04

The owner expressly authorized only simulated unavailable-Goal handling: preserve
actual service nulls, legitimate zero and budget allocations, with closed rejection
cases and the existing Planning comparison UI. The test fixture does not create
new formal certification. Prior oracles, Gemini cache and financial data are intact.
227 backend / 71 frontend tests and 28 desktop/mobile local-contract E2E flows
passed. TypeScript/ESLint/Python/diff checks passed; cached-font Webpack production
build passed. Default Turbopack build is externally blocked at Google Fonts; no
production font configuration was changed. Human visual acceptance remains pending.
Contract/evidence: AI_AND_LLM.md and `evidence/R4_G_5_UNAVAILABLE_2026-11-04.json`.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE, with no LIVE or permits.
Next proposed case, separately gated: fixed synthetic before/after availability
with valid supplied facts enabling calculation, without an operational Goal write.
No next slice was implemented or authorized automatically.

## R4-G.4 — restricted owner grant and redistribution slice delivered, 2026-11-04

The owner expressly authorized only simulated read-only effects per Goal from
distinct A/B distributions through the unchanged R6.5 service. The existing
comparison endpoint/panel now separates financial distributions and Engine effects
from adapter outputs, with closed nested factual/structural rejection cases.
The new test fixture uses existing redistribution evidence; no new formal
certification, model ranking or financial authority is claimed. Prior fixtures
are preserved. 191 backend / 66 frontend tests, 52 desktop/mobile Playwright
scenario flows and static/build checks passed; human acceptance remains pending.
Contract/evidence: AI_AND_LLM.md and `evidence/R4_G_4_EFFECTS_2026-11-04.json`.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE. No LIVE or permits.
The formerly proposed unavailable-Goal case is covered only by the restricted
R4-G.5 grant above. No broader R4-G execution is authorized.

## R4-G.3 — restricted owner grant and second fixture delivered, 2026-11-03

The owner expressly authorized the second certified synthetic R6.5 fixture and
closed fixture selection only. The existing comparator/panel now distinguishes
required contribution (R6.4) from budget distribution/excess (R6.5), with exact
certified values, appropriate claim rules, A/B equality diagnostics and no ranking.
162 backend / 62 frontend tests and 30 desktop/mobile Playwright scenario flows
plus static/build checks passed. Human visual acceptance remains pending.
Contract/evidence: AI_AND_LLM.md and `evidence/R4_G_3_R65_2026-11-03.json`.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE. No LIVE or permits.
The formerly proposed per-Goal redistribution slice is covered only by the
restricted R4-G.4 grant above. No broader R4-G execution is authorized.

## R4-G.2 — restricted owner grant and delivered rejection slice, 2026-11-03

The current owner prompt explicitly authorizes simulated structural/factual
rejections and unsupported-claim diagnostics only. This slice extends G.1's
read-only endpoint/panel with seven closed scenarios, preserves its certified
R6.4 oracle and valid editorial comparison, and withholds unapproved content.
63 backend / 51 frontend tests and desktop/mobile Playwright plus static/build
checks passed. Details/evidence are owned by AI_AND_LLM.md and
`evidence/R4_G_2_REJECTIONS_2026-11-03.json`. Human acceptance is pending.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE; no LIVE or permits.
The formerly proposed second R6.5 fixture is covered only by the restricted
R4-G.3 grant above. Real-model execution remains unauthorized.

## R4-G.1 — restricted owner grant and delivered slice, 2026-11-03

The owner explicitly authorized and this checkpoint implements only the simulated
comparison slice: one R6.4 certified-solver/oracle fixture, identical input to two
pure adapters, structured editorial difference, authenticated read-only endpoint
and Planning cards. Tests and desktop/mobile E2E passed; no LIVE or permits.
This supersedes the earlier proposal-only state for this slice, not the general
R4-G execution gate below. Full R4-G is neither AUTHORIZED nor COMPLETE.
The canonical contract/evidence is in AI_AND_LLM.md and
`evidence/R4_G_1_SIMULATED_2026-11-03.json`.
The formerly proposed invalid-output slice is now covered by the restricted
R4-G.2 grant above. A real benchmark remains unauthorized.

## Bounded functional maintenance — Planning recovery deadline

The existing Planning-04 contract received a visible expiry correction: remove
the displayed response at its indicated deadline and offer manual retrieval,
without automatic inference. This independent maintenance does not authorize
R4-G. The next proposed R4-G slice requires an explicit implementation grant:
one certified synthetic R6.4/R6.5 fixture, simulated adapter results and a
read-only comparison view with explicit simulation/validation outcomes, no model
ranking or LIVE calls. This is a proposal, not an approved queue item or a new phase.

## Planning recovery continuity — 2026-11-03

Planning-04's existing process-memory implementation is governed initially by
`CACHE_LOCAL_BEST_EFFORT`, defined in AI_AND_LLM.md. Automatic recovery acceptance
uses the existing evidence plus the bounded independent-worker regression; human
acceptance is pending owner confirmation. No R6-AI-PLANNING-05 is created.

The existing queue's next AI delivery remains the R4-G equivalent local/online
pilot specification and its applicable safety prerequisites. Its protocol,
fixtures, comparative acceptance and operational policy decisions are not
authorized implicitly by Planning recovery acceptance. The completed bounded
Gemini fixture observations do not close R4-G or approve real-data transmission.
There is no queued, independently authorized small follow-on AI Planning feature
to execute automatically in this continuity task. A concrete next feature needs
an explicit bounded work package; existing approved decisions need not be repeated.

## Abertura da estabilização funcional — 2026-11-23

**FUNCTIONAL STABILIZATION AUTHORIZED BY OWNER — 2026-11-23**

Priorizar a triagem de FIN-01 a FIN-12 antes da expansão funcional. A primeira
etapa trata integridade dos dados financeiros e a segunda, estabilidade
operacional. A revisão geral de UX/UI permanece adiada e a homologação
integrada depende das etapas anteriores e de autorização futura.

**FIN-01 — IMPLEMENTED / VALIDATED / REAL ACTIVATION COMPLETED / ACCEPTED BY OWNER / CLOSED**.
As decisões D1–D10 foram aprovadas em 24/11/2026. A normalização centralizada
foi ativada para a conta revisada e homologada em leitura nos recortes
afetados, inclusive no Health. Aceite funcional e encerramento foram
registrados em 24/11/2026. A primeira renovação assistida confirmou a
continuidade e preservou a ACL. O certificado vence em 24/12/2026 às
21h15min06s (America/Bahia). As próximas renovações continuam manuais.
O seletor global BRL/USD fica no backlog futuro de apresentação.
[Evidências e acompanhamento](CURRENT_STATE.md#2026-11-23--abertura-da-estabilização-funcional).

**FIN-02 — Alterações sobrescritas na reimportação Pierre — NEXT FUNCTIONAL STABILIZATION PRIORITY**.
**FIN-02 — RECORTE A IMPLEMENTED / VALIDATED / ACCEPTED BY OWNER**.
Sincronismo de metadados de conta nos dois endpoints, aceito com base na
implementação `029b5023786be376eef7a4a3cddbf9ffc52180df` e nos 97 testes direcionados.
**FIN-02 — CLOSED / ACCEPTED BY OWNER**.
D1–D12 aprovadas. Descrição e categoria persistentes, auditoria, revisão
otimista, consultas históricas em leitura e substituição da referência legada
de Transações implementadas. A revisão corretiva `a8c42e0f135d` sucedeu
`19ae237d6c44` no banco real em 25/11/2026 e passou a admitir o evento de
personalização no CHECK da auditoria. O fluxo foi validado em HTTP e navegador
isolados, com dados e auditoria reais preservados na aplicação da migration.
O proprietário homologou o salvamento em produção local e confirmou
“Funcionou, aprovado” no baseline `f998f4451985871da5592d7f65aa610c3ece4c91`,
schema `a8c42e0f135d`.
Gerenciamento híbrido de categorias próprias adiado.
[Correção e validação](DEFERRED_ISSUES_AND_UX_REVIEW.md#correção-do-http-500--2026-11-25).

Proposta de execução para autorizações futuras. Diagnóstico, implementação,
testes proporcionais e validação operacional seguem na mesma tarefa quando
os contratos vigentes forem suficientes. Impedimentos materiais e ampliações
de escopo continuam sujeitos a decisão do proprietário. A numeração oficial
é preservada. O bloco 1 está encerrado. FIN-06 e FIN-08 foram aceitos pelo
proprietário em 26/11/2026. FIN-03 e FIN-04 avançaram até a cobertura
MyProfit observada, conforme D1–D12 aprovadas. A consolidação e a
reconstrução dependem de fontes conciliadas e cobertura suficiente.
No baseline `cf607a33c231e689950fdb1c0c52225482689357`, o proprietário aceitou
as entregas parciais FIN-03/04 e encerrou FIN-09/11/12. A frente seguinte
tratou FIN-05/07/10 e delimitou as observações manuais e a conciliação
patrimonial.

FIN-07 e FIN-10 foram encerrados pelo proprietário. **FIN-05 — CLOSED /
ACCEPTED BY OWNER WITH EXTERNAL PROVIDER LIMITATION** após HTTP 429 nas
tentativas públicas anteriores. A obtenção de preços reais e a avaliação
de fontes alternativas permanecem no backlog operacional.
O Registro Patrimonial Governado está ativo com D1–D36 na revisão real
`8f6fa1b2c49e`. A aquisição SGS 1 e a valoração histórica USD/BRL foram
verificadas; o primeiro salvamento em BRL ou USD e o aceite de FIN-03 e
FIN-04 ficam com o proprietário.
[Evidências da ativação](DEFERRED_ISSUES_AND_UX_REVIEW.md#ativação-cambial-real-e-encerramento-do-fin-05--2026-11-26).

1. FIN-02 — correção e homologação.
2. FIN-03, FIN-04, FIN-06 e FIN-08 — dependências e autoridades patrimoniais.
3. FIN-05 — dados de mercado e desempenho.
4. FIN-07 e FIN-10 — integrações, permissões e disponibilidade.
5. FIN-09, FIN-11 e FIN-12 — estabilidade do frontend.

[Evidências da entrega](DEFERRED_ISSUES_AND_UX_REVIEW.md#conclusão-patrimonial-e-estabilidade-do-frontend--2026-11-26).
[Mercado, integrações e disponibilidade](DEFERRED_ISSUES_AND_UX_REVIEW.md#mercado-integrações-e-disponibilidade--2026-11-26).

O item 4 mantém sua posição na fila oficial, sujeito aos gates operacionais.
[Diagnóstico complementar](DEFERRED_ISSUES_AND_UX_REVIEW.md#fin-01--normalização-em-brl)
 · [Seletor futuro](DEFERRED_ISSUES_AND_UX_REVIEW.md#seletor-global-de-moeda-de-apresentação).

## Bounded checkpoint — R6-AI-PLANNING-03-LIVE, 2026-11-03

The existing Gemini synthetic laboratory passed 17 Playwright E2E checks and one
real generation through its authenticated UI/endpoint, with exact fixture validation,
durable final audit, HMAC reopen and persistent single-use consumption. No application
code changed. This closes the initial checkpoint's missing LIVE evidence only;
no operational activation or phase advancement follows. Fresh authorization/permit
is required for another generation. Personal Planning remains Fake-only and real
financial data remains unauthorized. Canonical details: AI_AND_LLM.md and
`evidence/R6_AI_PLANNING_03_LIVE_2026-11-03.json`.

## Authorized increment — R6-AI-PLANNING-03 (2026-11-03)

Independent Gemini synthetic Planning laboratory implemented and tested with
the existing R4 runtime, fixed fixture, explicit consent and persistent one-use
authorization. Scoped visual simulation passed; LIVE blocked on current private
account/permit conditions. No production AI activation, Copilot/Advisor delivery,
R4-F closure or real-data Gemini permission is implied. Next bounded work:
provision and verify a current private lab permit/account condition, then execute
one separately bounded UI LIVE validation. Operational activation remains gated.
Contract/evidence: AI_AND_LLM.md and evidence/R6_AI_PLANNING_03_2026-11-03.json.

**Status:** `ACTIVE QUEUE — R6.5-A CONTRACT APPROVED / R6.5-B COMMITTED — PUSHED / R6.5-C USER ACCEPTED — COMMITTED — PUSHED / JOURNEY A FUNCTIONALLY ACCEPTED — PUBLISHED / R4 SEPARATELY GATED — SEQUENCED / R7 NOT STARTED`
**Date:** 2026-11-01 — R4-D.3 implementation evidence reconciled

---

## Single delivery queue — 2026-10-28 realignment

This is the only execution queue. The project owner authorized this documentary
reconciliation and R6.5's functional objective on 2026-10-28, then separately
authorized R6.5-B backend implementation/publication and the separate R6.5-C
frontend integration on 2026-10-29. Existing
accepted ADRs and locked contracts remain binding. The phase inventory below
is dependency/history context, not a competing queue. One main task runs at a
time; an unmet gate stops that task rather than silently selecting another phase.

### Emenda de sequenciamento — 26/11/2026

**Aceite e execução de 27/11/2026.** O proprietário aceitou esta emenda.
Watchlist 10.6 mínima foi ativada com a revisão real `4da15f80c7e2`.
Segurança SEC-P01–P10 e orçamento mensal Fase 13/UC-24 têm código e
migrations isoladas (`29ba531c8e74`, `63e2a147bf90`), mas aguardam
autorização específica para aplicar essas revisões ao banco real. 10.5-B
avançou na evidência de arquivos originais e na precisão de `total_atual`
no staging futuro; promoção certificada e Read Model continuam condicionados
ao contrato financeiro. Assinaturas são o próximo incremento funcional
independente candidato, seguido da capacidade sustentável de aporte sob
contrato próprio. R7 não foi encerrado por esta exceção de sequenciamento.

A [emenda ADR-026/027](DECISION_LOG.md#emenda-adr-026027--desenvolvimento-determinístico--26112026)
separa precedência de fila de dependência técnica, financeira ou de segurança.
R4-F, C2, R7, IA LIVE e os controles sob seus respectivos contratos mantêm
os gates. R7 continua aberto e bloqueado. A validação de segurança aplicável
aos read models de carteira continua obrigatória.

- Segurança e Configurações avançam de forma independente. A política
  [SEC-SESSION](SECURITY_AND_GOVERNANCE.md#sec-session--alteração-de-senha)
  foi aceita e implementada; ativação aguarda a migration real específica.
- A Watchlist mínima da 10.6/Jornada E independe de 10.5, IA e mercado externo.
  O recorte foi ativado localmente após a revisão SQLite `4da15f80c7e2`.
  O restante da Jornada E conserva requisitos próprios.
- 10.5-B/Jornada D retomada a partir da auditoria 10.5-A. Promoção de valor
  por posição e read models certificados dependem da aprovação e das evidências
  em [10.5-B](PORTFOLIO_POSITION_VALUATION_CONTRACT.md).
- O **orçamento mensal determinístico** foi iniciado com escopo, competência
  e fontes certificados; ativação aguarda as migrations próprias. Assinaturas
  e capacidade sustentável de aporte vêm em seguida, cada qual com seus
  requisitos. Validação de tipos de lançamento, qualidade de dados,
  monitoramento e rebalanceamento determinísticos podem ter recortes próprios.
- Learning permanece condicionado à finalidade, consentimento, minimização,
  retenção, privacidade, titularidade, auditoria e R4-H. Validação de tipos de
  lançamento e qualidade dos dados independem de treinamento. FIN-03/04
  continuam ativos e aguardam aceite funcional. Revisão de UI/UX documental.

### Cinco entregas do checkpoint de realinhamento de 28/10

| Order | Existing ID / bounded work package | Deliverable and exit | State / next action |
|---:|---|---|---|
| 1 | R6.5-A — contract definition | D1–D3 approved; exact equal-total A/B nominal budget contract in `GOAL_BUDGET_PREVIEW_CONTRACT.md` | `CONTRACT APPROVED`; documentary gate complete; backend subsequently implemented and published |
| 2 | R6.5-B — backend | One transient orchestration of owned Goals, explicit equal-total allocations, budget accounting, and certified per-Goal scenario effects | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` at `b59e2af63fbc6a093bafa4a50a375571a1877ab6`; 192 new / 946 relevant regression tests were passed before publication; no deploy |
| 3 | R6.5-C — product integration | Select Goals → distribute budget → compare effects → review transient result in Objetivo → Meta cadastrada | `IMPLEMENTED / AUTOMATED GATES PASSED / USER ACCEPTED / COMMITTED / PUSHED` at `0ac08c11ba4a05342641c0c9365977c9d2c727e6`; Journey A `FUNCTIONALLY ACCEPTED / PUBLISHED`; 69 focused and 292 complete frontend tests, TypeScript/ESLint/build passed previously |
| 4 | R4-C/F activation prerequisites + R4-G pilot specification | Complete the bounded operational contract and applicable provider/pilot gates over the existing audit mechanisms | R4-C `CLOSED`; F1/P1–P5 `IMPLEMENTED / VALIDATED IN ISOLATION`, including approved P4 retention/capacity and P5 preservation; commits and historical tests in CURRENT_STATE.md. Operational custody/reference/deployment, O1–O5 decisions and applicable R4-G gates remain pending; operational AI blocked |
| 5 | R4-D / D.3 — local adapter and bounded offline validation | One provider-neutral Ollama adapter; matched load, compact fixture and raw timings | `ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`; `VALIDATION ATTEMPTS SUSPENDED BY OWNER — 2026-11-22`. R2 failed exact-value validation. The resident round ended with `COMPACT FIDELITY INCONCLUSIVE / RESIDENT PREFILL TIMEOUT`. [Evidence](AI_AND_LLM.md#r4-d3--suspensão-das-validações-qwen--2026-11-22). |

**Item 4, Marco C1 (21/11/2026) — CONTRATO APROVADO.** O proprietário
aceitou o contrato lógico de `0213f2cd0a18f3a0903030c0dd69af5d9f3beb62`,
com segundo dispositivo local sob administração segregada como arquitetura
preferencial. O Marco C2 permanece não autorizado e não iniciado.
**PERFIL C — MARCO C2: BLOCKED BY INFRASTRUCTURE AVAILABILITY.**
Em 21/11/2026, o proprietário informou a indisponibilidade de um segundo
equipamento. O item 4 mantém sua posição. Para retomar C2, é necessário
dispor de equipamento segregado e obter autorização de provisionamento.
A ativação permanece não autorizada, O1–O5 seguem pendentes e R4-F
operacional continua bloqueada. Tarefas que independem de P5 permanecem
sujeitas aos respectivos contratos e autorizações. Avançar um item
posterior exige repriorização expressa e delimitada.
[Aceite e ficha de infraestrutura](SECURITY_AND_GOVERNANCE.md#2026-11-21--aceite-do-marco-c1-do-perfil-c).

**Planning — cenários salvos V1 (21/11/2026).**
O proprietário aprovou o contrato com D1–D4 e autorizou expressamente a
implementação delimitada na mesma data. Estado **IMPLEMENTADA / VALIDADA /
ACEITA PELO PROPRIETÁRIO EM 21/11/2026** para o commit
`63a2af5f12ab6963625023d4956c9fccd120058d`. A proteção Simular → FIRE
após retomada e edição foi confirmada conforme
[evidência dirigida](CURRENT_STATE.md#2026-11-21--cenários-salvos-de-planning-v1).
O recorte determinístico de premissas declaradas independe de P5 e Perfil C.
No checkpoint de 21/11, a migração foi exercitada em SQLite descartável.
A revisão `6fd2e1b4a9c7` foi depois aplicada na sequência real do FIN-02.
[Evidência de aplicação](DEFERRED_ISSUES_AND_UX_REVIEW.md#ativação-real-do-recorte-b--2026-11-25).
O encerramento é delimitado à V1. A ordem da fila, as APIs transitórias e os gates
vigentes permanecem.
[Contrato D1–D4](PLANNING_SAVED_SCENARIOS_V1_PROPOSAL.md).

The separately authorized TSK-SEC-JWT-01 reproduced access/refresh confusion
and malformed-identity HTTP 500; the bounded correction is `IMPLEMENTED /
VALIDATED / COMMITTED / PUSHED` at `1684ecc57dd66ff0280a31bb6d5688645b26c503`.
Evidence and transitional
legacy-token policy belong to
`SECURITY_AND_GOVERNANCE.md`. The remaining security queue is preserved:
SEC-DEP (dependency advisories/compatible fixes), SEC-BOOT (administrative
bootstrap/default credentials), SEC-CORS (origins by environment), SEC-SESSION
(global stale-401 handling/session storage), and SEC-REPO (branch protection,
CI and historical secret checks). These remaining leads are not confirmed
exploitable vulnerabilities without their own applicability evidence.
At SEC-DEP-A's checkpoint, `PARTIALLY REMEDIATED / LOCAL UNCOMMITTED CHANGE`, the vulnerable
multipart manifest pin is corrected and tested on an isolated installed-stack
replica; manifest resolution and additional dependency findings remain open.
SEC-DEP-B attempted that continuation and recorded `BLOCKED / REQUIRES DECISION`:
full clean Python 3.14 installs are blocked by the old pandas build, and the
declared SQLAlchemy version separately fails import. Framework-only Starlette
limit tests pass on 1.3.1, but no full-manifest checkpoint is validated. Review
the runtime/build/scientific/test-dependency matrix in the existing security
owner before expanding pins; no automatic stack alignment or new phase follows.
The owner then retained ordinary Python 3.14 and authorized SEC-DEP-C's bounded
pandas 2.x / SQLAlchemy 2.0.x / test-dependency reconciliation, including a
separate pytest 9.0.3 approval. C is now `VALIDATED / CHECKPOINT PENDING`: complete
clean-manifest installation and pip check passed, Starlette 1.3.1 limits passed,
133 focused tests and the exact 51-file/1243-test regression passed with no
failures/errors/skips, and the full OpenAPI matches. Main venv remains unchanged.
Next approval is a controlled local checkpoint review, followed only under
separate authorization by publication/environment rollout. SEC-DEP overall
remains `PARTIALLY REMEDIATED / LOCAL CHANGES`; the prior 122-match inventory and
candidate ecdsa/python-jose/bootstrap-pip residuals require their own triage.
SEC-JWT-LEGACY remains `REMOVAL PENDING`. No new phase, security-global approval,
main-env update or R4 activation follows from the dependency tests.
Detailed version,
advisory and safe-probe evidence belongs to `SECURITY_AND_GOVERNANCE.md`.
Applicable security assessment precedes public deployment;
this record authorizes none of these follow-on remediations or provider execution.

Within the original AI and transversal scope: R4-E Gemini adapter (mocks first) → R4-F guarded dispatch
and approved durable audit implementation → R4-G equivalent offline/online
pilot → bounded R6 Health/Smart Context and contextual AI integration → R7
independent closure. For deterministic features, the 26/11 amendment above
governs queue exemptions. Market/news, conditions and Copilot/10.9 briefing
retain the dependencies in their milestones.
Each arrow requires the preceding applicable gates and a bounded authorization.
Online pilot execution follows its safety gates; it is not postponed until
Portfolio Intelligence and cannot bypass R4-F just to satisfy a calendar.
R4-D/E mocked adapter work can prepare without operational dispatch.

The desired earlier AI tests after the R6.5 UI are represented by items 4–5:
the real safety prerequisites, not another financial feature, are next. R4-G's
protocol can be specified at item 4, but live comparison waits for its eligible
adapters/guard. No R6.6/R6.7 or new R7 feature number is invented. Named work
packages under an existing phase are not new normative phases.

### Original vision → verified delivery matrix

Historical 10.x mapping comes from the preserved phase records and product
specification; Rn mapping denotes composition/dependencies, not equivalence or
blanket authorization. Repository paths are relative to the repository root.

| Original objective | Original phase | Current correspondence | Existing capability | Implementation evidence | Real gap | Dependency | Canonical status | Next delivery milestone |
|---|---|---|---|---|---|---|---|---|
| Metas: create and follow objectives | 10.1 | R6.1–R6.5 | CRUD, context/deep link, progress, overview, contribution preview and budget A/B UI | `backend/api/routers/goals.py`; `backend/domains/planning/goal_budget.py`; `frontend/src/app/wealth-intelligence/planning/components/GoalBudgetCapability.tsx` | Cadastral progress is not synchronized investments | R6.5 contract and authorized C task | R6.1–R6.5-B `COMMITTED/PUSHED`; C `USER ACCEPTED/COMMITTED/PUSHED` | A / `FUNCTIONALLY ACCEPTED / PUBLISHED` |
| Saúde Financeira: understand receipts, spending and surplus | 10.2 | R2 + R6 | Observed cashflow, history, trends, anomalies | `backend/domains/health/service.py`; `backend/api/routers/financial_health.py` | Historical surplus does not certify future affordability | ADR-028; 10.3.7-A decision | Core `IMPLEMENTED/VALIDATED`; capacity `CONTRACT REQUIRED` | B / context presentation, then separate capacity decision |
| Planning: test contribution alternatives | 10.3 | R6.1/R6.4/R6.5 | Five certified POSTs, R6.4 inverse solve and R6.5 budget preview/UI | `backend/api/routers/planning.py`; `backend/domains/planning/goal_budget.py`, `scenario_comparison.py`; `frontend/src/app/wealth-intelligence/planning/components/GoalBudgetResults.tsx` | Later composition remains separately contracted | ADR-020/021/023/024; approved R6.5 microcontract | Core closed; A approved; B committed/pushed; C `USER ACCEPTED/COMMITTED/PUSHED` | A / `FUNCTIONALLY ACCEPTED / PUBLISHED` |
| FIRE: understand independence conditions | 10.4 | R5 + R6 | Summary, projected date, required contribution; transient Home result | `backend/api/routers/fire.py`; `frontend/src/app/wealth-intelligence/fire/page.tsx`; `FIRE_CONTRACT.md` | No approved Goal wealth linkage or Health-inferred retirement spending | ADR-025; explicit separate amendment before financial linkage | Core `VALIDATED/CLOSED` | B / contextual navigation and explicit assumptions only |
| Smart Context: reuse known facts | Later realignment; not an original numbered 10.x capability | R2 → R6/R4 | B5/B7 purpose-limited composition and consumer methods | `backend/application/services/smart_financial_context_service.py`, `smart_context_consumer_foundation.py`; related unit tests | Consumer foundations do not create effective solver inputs | ADR-028; consumer-specific contract | R2 `CLOSED` | B / source-aware context, no generic context API |
| External Context: sourced economic references | 10.7 foundation | R3 → R6/Market | BCB/SGS ingestion/store and point-in-time reference service | `backend/domains/external_context/`; `backend/application/services/external_reference_context.py`; `tests/unit/test_external_reference_context.py` | No activated Market consumer; Focus deferred; yfinance remediation gated | ADR-029 purpose matrix; R3-G before yfinance admission | Foundation independently approved; later scope gated | E / approved Market consumer, never auto-return input |
| IA local: usable private interpretation | 10.8 | R4-D/F/G | Local Ollama adapter, fake, tools/audit; compact synthetic demo | `backend/integrations/ai/ollama_provider.py`; `tests/unit/test_ollama_provider.py`; R2 execution record in `AI_AND_LLM.md` | Slow prefill and compact exact-value failure; guard/audit mechanisms exist in isolation, operational composition remains blocked | ADR-030; operational R4-F contract and applicable provider gates | `ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`, no operational dispatch | C / bound the operational contract; Qwen backlog, no automatic rerun |
| IA online: governed remote option | 10.8 | R4-E/F/G | Single google-genai adapter and existing guard/audit; owner-confirmed key/project and Free Tier | `gemini_provider.py`; U1 minimized evidence; 40 affected tests passed | U1: 3 real synthetic attempts, 2 WORKING, 3.8 HTTP 503; one call/model | Scoped lab permit only; operational audit/key/recovery and real-data policy remain gated | `BOUNDED LIVE SYNTHETIC VALIDATION COMPLETED; OPERATIONAL AI DISABLED` | C / define the first certified read-only use case and its operational gates under a separate task |
| Portfolio Intelligence: understand composition/concentration | 10.5-A/B | 10.5-B deterministic work reprioritized | Operational Investments, certified aggregate investment wealth | 10.5-A audit and 10.5-B position contract | Position valuation completeness/reconciliation; no certified portfolio-analysis service | Evidence for ownership, amount, currency, date, scope and reconciliation | 10.5-B `CONTRACT RESUMED / FINANCIAL APPROVAL PENDING` | Resolve the evidence gap for the first certified cohort |
| Watchlist: track chosen assets | 10.6 | Journey E, minimum deterministic scope | Owned persistent list | `/wealth/watchlist`; `/api/v1/watchlist` | Legacy detail requires safe identity and ownership | Additive SQLite migration for activation | `IMPLEMENTED / ACTIVATION PENDING` | E / conditions and market retain their gates |
| Mercado e notícias: sourced events and context | 10.7 | R3 foundation; later Market product | Existing yfinance and BCB/reference foundations, not news runtime | `backend/domains/external_context/`; ADR-006/012/029 | News acquisition, rights, sanitization, relevance and consumer contract | 10.5 completion for historical 10.7 product; R3-G only if yfinance admitted | Foundation exists; product `CONTRACT REQUIRED` | E / 10.7 |
| Alertas: surface an explicit condition | 10.6, later 10.9 scheduling | Monitor after dependencies, no Rn invented | Health anomalies and Goal data flags only | Health service; `backend/domains/planning/goal_monitoring.py` | No persistent alert rules, delivery or acknowledgement lifecycle | Sourced facts; rule/lifecycle contract | `NOT STARTED` alert product | E / objective UI conditions before push/scheduler |
| Copilot: ask and explain certified results | 10.8–10.10 vision | R4 foundation + bounded R6 entry; full product later | Five internal read-only tools; no conversational product | `backend/application/services/read_only_ai_tools.py`, `minimal_ai_context.py`; `tests/unit/test_ai_runtime_tools.py` | Adapter/guard, approved result/tool schema and user experience | R4 security/quality gates; domain capability must exist | `NOT STARTED` product | F / one bounded explanation before full Copilot |
| Briefing: periodic attributable synthesis | 10.9 | Later Copilot/Monitor, no Rn invented | No generator/scheduler; legacy schema is scaffolding | `AI_AND_LLM.md`; R4-C audit boundary | Authorized sources, delivery, retention, staleness and schedule | R4 + accepted product scopes; 10.5 for portfolio briefing | `CONTRACT REQUIRED / NOT STARTED` | F / on-demand sourced briefing before scheduling |

### Milestone cards and closure criteria

Future implementation cards below are **planned work**, not authorization.
R6.5-A's contract is approved; R6.5-B is published. Separately authorized R6.5-C
is implemented, automated-tested, user accepted and committed/pushed; Journey A
is `FUNCTIONALLY ACCEPTED / PUBLISHED` (checkpoint in `CURRENT_STATE.md`).
`READY` requires its named contract, dependencies, and explicit task approval.
`TESTED` requires recorded commands/results; `USER ACCEPTED` records actual
scope of manual acceptance; `COMMITTED/PUSHED` requires separate Git evidence.
No percentage of completion is used. Existing test reports are historical
evidence, not tests rerun by this realignment.

#### R6.5 — Journey A / contract, backend, then product

- **User objective / concrete delivery:** allocate a limited explicit monthly
  budget across selected Goals and compare certified effects; deliver the entry
  contract below, bounded backend orchestration, then the existing minimal UI.
- **Prerequisites / source / contract:** published R6.1–R6.4; owned Goal facts
  plus user assumptions; approved D1–D3 and `GOAL_BUDGET_PREVIEW_CONTRACT.md`.
  No Health or portfolio source.
- **Main implementation:** existing batch reader and the R6.5-B orchestrator; compare
  distributions per Goal through `ScenarioComparisonEngine`. No engine rewrite.
- **Tests / manual validation:** budget arithmetic oracle, null/zero, ownership,
  comparison equivalence, no writes/N+1, route compatibility; manually select two
  Goals, edit allocations, exceed budget, compare, cancel edits and switch user.
- **Acceptance / AI / state / next action:** exact certified results and visible
  budget states with no recommendation or real-Goal changes; no AI dependency;
  `R6.5-A CONTRACT APPROVED / B COMMITTED — PUSHED / C USER ACCEPTED — COMMITTED — PUSHED`;
  Journey A is `FUNCTIONALLY ACCEPTED / PUBLISHED`.
  Manual pass was user-reported, not agent-observed.

#### R6 — Journey B / Health–Smart Context–Planning–FIRE composition

- **User objective / delivery:** inspect observed monthly facts beside explicit
  planning assumptions and navigate to FIRE without retyping eligible context.
- **Prerequisites / source / contract:** R6.5 journey accepted; Health source
  period/completeness, R2 B5/B7 allowlists and single-user guard; consumer contract
  required. 10.3.7-A remains deferred; source expansion needs explicit approval.
- **Implementation:** offer eligible facts through existing authorities, never
  infer an effective budget, retirement spending or `GOAL_CURRENT_AMOUNT` for
  FIRE. A Goal–FIRE financial link requires a separate ADR-025 reconciliation.
- **Tests / manual:** partial/closed months, gross-vs-observed income, stale and
  missing data, source switching, explicit Use/override, two identities; verify
  that a reference is never represented as guaranteed forward affordability.
- **Acceptance / AI / state / next:** provenance and assumptions remain distinct,
  with no AI required. The owner approved bounded functional closure of the
  nine accepted increments on 2026-11-20. The Health operational boundary remains
  open. See CURRENT_STATE.md for the approved scope and preserved evidence.
  R6 remains open. Further consumers require bounded approval, and sustainable
  capacity and Goal → FIRE financial linkage remain separately gated.

**10.R6 — GOAL → FIRE — ALTERNATIVE A — IMPLEMENTED / VALIDATED / ACCEPTED BY OWNER — 2026-11-23**
Após a consolidação contratual em `2b1e25ae3013d512abd9d8a76f283beeba2c33bb`,
o proprietário aceitou a implementação `985cafeec1731849720ddac93dfa44daa5549bbe`
em 23/11/2026, com base na validação técnica e nas sete capturas. O
encerramento limita-se à navegação contextual da Alternativa A, conforme
D1–D5 e as dez invariantes do FIRE_CONTRACT §24.1. A R6 continua aberta.
As alternativas B e C, a ordem oficial da fila e os gates preservam seus estados.
[Evidências no estado atual](CURRENT_STATE.md#2026-11-23--goal--fire-contextual-implementado)
 · [Contrato FIRE §24.1](FIRE_CONTRACT.md#241-goal--fire)
 · [Proposta e histórico da decisão](GOAL_TO_FIRE_CONTRACT_RECONCILIATION_PROPOSAL.md).

#### R4-C/F prerequisite — Journey C / operational safety contract

- **User objective / delivery:** provider/tool execution can be refused safely
  before data leaves the authorized boundary; define durable audit and HMAC
  operations, retention, access, deletion, and recovery before choosing storage.
- **Prerequisites / source / contract:** closed R4-A/B/C and ADR-030;
  `MAT-R4C-01` and `INF-R4C-01`; separate persistence approval if needed. A
  volatile test sink and legacy `ai_runs` are not an approved durable design.
- **Implementation / tests:** the isolated R4-F guard uses the existing audit
  port. Historical failure tests cover sink outage, authorization/key failure
  and cancellation. Operational composition still requires its own approval.
- **Manual / acceptance / AI / state / next:** R4-C original is closed;
  F1/P1–P5 contracts and mechanisms are implemented/validated in isolation.
  Operational storage/reference custody and composition remain unapproved.
  Inspect sanitized refusal evidence before live operational use. O1–O5 options
  require a deployment/threat-model decision, with no inherited Windows-service
  requirement. See AI_AND_LLM.md and CURRENT_STATE.md.

#### R4-D and D.3 — Journey C / local runtime candidate

- **User objective / delivery:** explain a supplied certified synthetic result
  offline through one Ollama adapter, with explicit unavailability on failure.
- **Prerequisites / source / contract:** R4-A/C, approved assisted D checklist;
  Qwen 3.5 4B initial baseline, exact runtime/digest/config verified at execution;
  no installed-state assumption from old reports or automatic downloads.
- **Implementation / tests:** adapter over `AIProvider`, bounded health/discovery,
  generation/cancellation/closure; mocked errors and authorized offline fixture
  replay, schema/numeric/source validation, resource and latency measurements.
- **Manual / acceptance / AI / state / next:** verify cloud disabled/loopback and
  operation offline; acceptance is a tested adapter and explicit limitations,
  not real-data approval. R4-F still gates operational dispatch. Under the
  2026-11-01 TSK-R4-D.3 authorization the adapter and synthetic demo are now
  `IMPLEMENTED / MOCK TESTED`. R2 matched warmup/generation options and removed
  reload: the compact call completed (320 input tokens / 45.55993s prefill;
  178 output tokens / 5.347156s generation) but failed strict fixture-value
  validation. JSON/schema/sources passed; no financial explanation was accepted.
  The full call was skipped, with no retry or limit increase. Ollama restarted
  externally as 0.40.13 during preparation; no agent update/install occurred.
  Evidence and limitations are owned by `AI_AND_LLM.md`, R4-D.3 execution record.
  Advance R4-F guard/durable-audit prerequisites under a separate scope; do not
  repeat this adapter implementation or claim live model quality as passed.
  **Performance backlog / validation suspended by owner (2026-11-22):** the
  approved model loaded in 28.309 s, but prefill exhausted the compact request's
  60 s deadline with that runner resident. No output token reached the client.
  The adapter and original acceptance criteria remain in place. Any resumption
  requires separate owner authorization. Item 4 keeps its queue position and
  operational gates. [Suspension record](AI_AND_LLM.md#r4-d3--suspensão-das-validações-qwen--2026-11-22).

#### TSK-R6-AI-PLANNING-02 — development Planning explanation HTTP/UI

- **Delivered:** existing projection/Planning UI integration, authenticated
  explanation POST, backend-only calculation-to-reference handoff, bounded
  owner/digest/expiry store, existing R4 factual/audit gates and fake provider.
- **Gate:** disabled by default; development AND explicit flag, manual-only
  USER_PROVIDED_SCENARIO, LOCAL_ONLY, no real data/provider activation or migration.
- **Visual evidence:** direct browser observation of valid explanation, BRL
  formatting, premises/sources/limitations, edit invalidation and controlled audit
  failure, using disposable auth/audit. Scope/commands/results: `AI_AND_LLM.md`.
- **Next separately authorized delivery:** review this demonstration's UX and
  result-transfer lifecycle, then contract a validated provider and purpose-bound
  consent/ownership boundary. Operational audit policy and multi-process reference
  lifecycle remain prerequisites; no implicit Gemini/Qwen/Advisor activation.

#### TSK-R6-AI-PLANNING-01 — bounded certified Planning explanation

- **Delivered:** internal read-only `ExplainCertifiedPlanningScenario`, typed
  synthetic ADR-020 projection receipt, exact Portuguese representation and
  evidence validator integrated before R4 final audit; no second runtime.
- **Validation:** valid and adulterated demo passed; 36 focused + 149 affected
  R4 + 116 Planning regressions = 301 tests passed. Remote generations zero.
- **Boundary:** fake-only LOCAL_ONLY; explicit absent/denied/bound grant consent
  semantics, with all remote Planning still disabled; no operational DB, UI,
  endpoint, Engine changes, automatic insights or R4-F closure.
- **Next separately authorized delivery:** Planning explanation UI/API contract
  with a trusted server transfer of the selected calculation result, visible
  assumptions/limitations/validation and explicit consent/error states. Real-data
  source ownership and operational audit policy remain prerequisites.
- **Owner:** `AI_AND_LLM.md`; Planning source authority in
  `DATA_AND_SOURCE_OF_TRUTH.md`. Gemini originals represent two distinct rounds,
  with 503 then 504 for 3.8; neither authorizes real financial transmission.

#### R4-E — Journey C / online adapter

- **User objective / delivery:** an explicit Gemini option, never automatic
  fallback from offline mode; one adapter, not another Advisor architecture.
- **Prerequisites / source / contract:** R4-A/C, remote policy, authorized
  server-side configuration; official SDK/model/policy verification at execution.
  Free-tier access never authorizes real financial data; no OpenAI default.
- **Implementation / tests:** one `google-genai` adapter; mocked 429/quota/503,
  deadline, cancellation, invalid output and SDK retry accounting. Live synthetic
  calls require explicit budget/quota permission and applicable audit gates.
- **Manual / acceptance / AI / state / next:** verify consent and provider identity,
  no key in UI/logs; compatible strict response with safe failure; AI-specific;
  `IMPLEMENTED / SDK TESTED / BOUNDED LIVE-U1 COMPLETED`; owner-confirmed key/project
  and Free Tier, initial round: 3 attempts / 2 WORKING / 1 HTTP 503. An explicitly
  authorized repeat made 3 additional attempts / 2 WORKING / 1 HTTP 504/TIMEOUT;
  unchanged strict validators and verified audit pairs, no retries or operational
  activation. Latest evidence and scoped comparison are in `AI_AND_LLM.md`.

#### R4-F — Journey C / guarded dispatch and optional hybrid routing

- **User objective / delivery:** predictable selection, bounded failures, and no
  silent remote transmission; `LOCAL_ONLY` default and `HYBRID` opt-in.
- **Prerequisites / source / contract:** D/E capability evidence, approved durable
  audit implementation, pre-execution guard and policy; evidence registries, not
  a model ranking guessed from lab pass totals.
- **Implementation / tests:** one retry controller, deadlines/budgets, approved
  read-only tools and mode gates; test consent/isolation, no provider fallback in
  local mode, durable-sink failure before dispatch and no financial writes.
- **Manual / acceptance / AI / state / next:** deliberately disable a provider
  and audit sink and inspect safe refusal; security gates passed before live
  product use; `BLOCKED` on prerequisites; implement only under a scoped task.

#### R4-G — Journey C / comparative offline and online evidence

- **User objective / delivery:** know which eligible configuration can faithfully
  explain certified results; one comparable synthetic pilot, not endless audits.
- **Prerequisites / source / contract:** approved call/token/cost ceilings and
  stop rules; D/E adapters and F gates for runtime-path tests; reuse immutable
  lab evidence and the test plan in `AI_AND_LLM.md`, not lab verdicts as certification.
- **Implementation / tests:** equivalent versioned fixtures/expected outputs,
  bounded runner and separate quality/security/availability/performance results;
  use backend-certified synthetic R6.4/R6.5 outputs after R6.5 is tested.
- **Manual / acceptance / AI / state / next:** review explanations blind where
  useful, without overriding numerical failures; complete reproducible pilot or
  explicit failed/inconclusive stop, never fabricated ranking. `BOUNDED SYNTHETIC
  SLICES IMPLEMENTED / VISUAL SLICE USER ACCEPTED / FULL R4-G NOT COMPLETE`;
  scoped Gemini rounds and Fake UI acceptance are recorded above. Further
  execution requires its applicable safety/provider/task gates; no new LIVE
  authorization follows from the visual acceptance.

#### R6 bounded AI entry and R4-H boundary — Journeys C/F

- **User objective / delivery:** ask for an explanation of a selected certified
  analysis, not a second chat per page or automatic financial recommendation.
- **Prerequisites / source / contract:** accepted R4 safety and pilot evidence,
  task-specific data approval, minimum certified result/source schema. R4-B's
  five read tools do not currently authorize a Planning/FIRE calculation tool;
  any registry extension requires its own contract. Historical Advisor proposals
  remain proposals, including the zero-tool interpretation option.
- **Implementation / tests:** one bounded contextual entry after authorization;
  exact source/numeric fidelity, abstention, injection, identity clearing,
  unavailable providers; no automatic scenario execution or persistence.
- **Manual / acceptance / AI / state / next:** user verifies cited results and
  limitations; `PRODUCT INTEGRATED` only after acceptance. `CONTRACT REQUIRED`;
  R4-H personalization/memory is not implicitly activated and needs its own
  disposition before declaring the selected R4 closure scope complete.

#### R7 — transversal closure, not Portfolio implementation

- **Journey / user objective / delivery:** A–C and bounded F; a coherent accepted
  baseline with one fresh-context independent validation report.
- **Prerequisites / source / contract:** R1–R6 closure evidence; operational R4
  blockers resolved or an explicit separately approved scope/gate amendment.
  A contract, lab pilot or endpoint alone never closes a product journey.
- **Implementation / tests / manual:** no feature implementation; review financial
  authority, context/provenance, auth/privacy, AI gates, regression evidence and
  the agreed responsive/accessibility/manual matrix without inventing coverage.
- **Acceptance / AI / state / next:** explicit closure decision with unresolved
  blockers visible; R4 validation is required, full future Copilot/Portfolio is
  not a circular prerequisite. `BLOCKED / NOT STARTED`; define the bounded
  closure checklist after the preceding accepted journeys.

#### 10.5-B and contracted 10.5 delivery — Journey D

- **User objective / delivery:** understand certified composition/concentration;
  first lock the preserved 10.5-A valuation and temporal contract, then implement
  its separately approved MVP.
- **Prerequisites / source / contract:** `total_atual` direction and
  deferred performance decision remain resolved; complete position valuation,
  ownership, currency and aggregate reconciliation rules still need contract.
- **Implementation / tests / manual:** governed read model only after approval;
  completeness, date mismatch, Decimal and ownership tests; manually inspect
  source/unavailable disclosures. No inferred Goal allocation or double counting.
- **Acceptance / AI / state / next:** source-backed composition without calling
  wealth evolution performance. Contract resumed under the 26/11 amendment.
  See [10.5-B](PORTFOLIO_POSITION_VALUATION_CONTRACT.md) for the pending decisions.

#### 10.6 and 10.7 — Journey E / watchlist, market and alerts

- **User objective / delivery:** follow chosen assets and sourced events; show
  the exact condition, time and facts behind an alert. Separate bounded tasks
  for watchlist, condition evaluation and Market/news; no bulk authorization.
- **Prerequisites / source / contract:** the minimum Watchlist uses the 26/11
  amendment and its additive schema. For further increments, apply R3
  purposes/freshness, R3-G before eligible yfinance use, approved source rights,
  watchlist/rule lifecycle and notification contracts. Focus remains deferred.
- **Implementation / tests / manual:** reuse providers/read boundaries, no second
  yfinance system; test stale/missing data, source attribution, ownership, news
  injection and rule determinism; inspect UI-only conditions before any schedule.
- **Acceptance / AI / state / next:** factual conditions, no invented causes or
  trading advice; deterministic core has no AI dependency, summaries do;
  Watchlist minimum implemented, pending local migration. Further increments
  require their own contracts.

#### Copilot / 10.9 briefing / conditional 10.10 — Journey F

- **User objective / delivery:** explain what changed across certified domains,
  then an on-demand sourced briefing; scheduled delivery is a later bounded task.
- **Prerequisites / source / contract:** accepted R4 and bounded R6 entry, domain
  availability (10.5 for portfolio claims), Market for news claims; explicit
  aggregation/minimization, retention, delivery and scheduling contracts.
- **Implementation / tests / manual:** reuse one runtime and approved capabilities;
  no arbitrary SQL or financial recomputation; test traceability, abstention,
  permissions, injection, outages, freshness, and no unauthorized tool calls;
  user checks explanation usefulness and cited evidence.
- **Acceptance / AI / state / next:** attributable answer, no unsupported figures
  or recommendation; AI required; `CONTRACT REQUIRED / NOT STARTED`. No scheduler
  or memory by implication. 10.10 remains conditional on demonstrated need,
  not the default way to build Copilot.

### R6.5 approved contract and next executable task

TSK-R6.5-A expressly approved D1–D3, adding exact equal allocated totals in A/B.
The phase-specific owner is
[`GOAL_BUDGET_PREVIEW_CONTRACT.md`](GOAL_BUDGET_PREVIEW_CONTRACT.md), including
the complete R6.5-B implementation/test inventory. Its contract is compatible
with the existing Planning boundaries: one owned batch read and one certified
scenario comparison per Goal; no Engine changes. Separately authorized R6.5-B
now implements that boundary and passed 192 new domain/API tests plus a
946-test relevant regression selection (including those 192), on 2026-10-29.
Its status is now `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED`:
functional `754a9dedf3fe57590c0af3f524573a14b6dfe961`, documentary
`b59e2af63fbc6a093bafa4a50a375571a1877ab6`, with real remote SHA confirmed in
the preceding controlled push. The implementation-only no-commit/no-push
statements remain historical evidence in the dated phase record.
R6.5-C's separately authorized frontend integration is implemented and passed
69 focused / 292 complete frontend tests, TypeScript, affected ESLint and the
38-route build. The owner accepted it on 2026-10-29; Journey A is functionally
accepted/published at `0ac08c11ba4a05342641c0c9365977c9d2c727e6`. R4's already
sequenced safety/audit and local/online gates follow
acceptance; no R4 or R6.6+ execution is authorized by this task.

#### Historical R6.5 entry proposal — superseded by the approved microcontract

The following proposal is preserved from the preceding realignment, not an
active specification or pending approval request. The approved microcontract
supersedes its provisional names, missing equal-total restriction and optional
inverse-solve baseline. In particular, R6.5 projects chosen contributions;
it does not execute the R6.4 required-contribution solve. Historical
`PROPOSED / PENDING` wording below describes only the earlier decision point.

**Authority:** objective and restrictions approved by the owner in
TSK-PRODUCT-ROADMAP-REALIGNMENT. The details below are `PROPOSED / PENDING D1–D3`,
not a locked API contract or permission to code. This section carries the entry
decision in the existing owner; no competing roadmap or architecture file is
created. After approval, the implementation task can lock a phase microcontract
and link here rather than duplicating this proposal.

**Reuse verified before choosing an API:** `GoalBatchContributionPreviewService`
uses `RequiredContributionSolver` and deliberately accepts no allocated
contribution: the inverse solver replaces its template contribution. Adding a
budget to that request would not evaluate a distribution. The existing
`POST /planning/scenarios/compare` accepts an optional **single shared target**;
it cannot compare several different Goals as if they were that same target.
Its `ScenarioComparisonEngine.compare` can, however, be invoked **once per
Goal**, comparing reference/alternative allocations for that same Goal and
preserving its certified deltas and target-achievement statuses.

The inspected public APIs have no limited-budget response. Proposed additive
endpoint: `POST /api/v1/planning/goals/budget-preview`; proposed DTOs:
`GoalBudgetPreviewRequestDTO` / `GoalBudgetPreviewResponseDTO`. This is one
orchestration, not another progress/context endpoint. Keep all R6.1–R6.4 and
five original Planning contracts unchanged; use direct services, no internal HTTP.

**Proposed bounded request:** ordered `goal_ids` (1–20 unique owned UUIDs),
`monthly_budget`, shared explicit R6.4 assumption fields (`as_of_date`,
`expected_return_rate`, `return_type`, `output_mode`, conditional
`inflation_rate`, `horizon_months` 1–1200, `rate_basis=EFFECTIVE_ANNUAL`,
`contribution_timing=END_OF_MONTH`), explicit `target_value_basis`, two ordered
scenarios with unique `scenario_id`, explicit `reference_scenario_id`, and one
`scenario_monthly_contribution` per selected `goal_id` per scenario. No target,
current wealth, portfolio selector, or provenance supplied by the client.
The rate is a finite Decimal annual fraction greater than -1, never an implicit
percentage/default. Missing/extra/duplicate allocations reject the request;
budget and allocations are finite nonnegative cent-scale Decimal strings,
including explicit zero. Null is invalid for required assumptions.

**Proposed output / arithmetic:** each scenario echoes its budget and ordered
allocations and returns `allocated_monthly_amount = sum(explicit allocations)`,
`remaining_monthly_amount = monthly_budget - allocated_monthly_amount` (signed),
`available_monthly_amount = max(remaining, 0)` and
`exceeded_monthly_amount = max(-remaining, 0)`, all Decimal strings. These are
budget-accounting identities, not a new projection engine. The total includes
allocations to an owned Goal whose projection is unavailable, so intended
spending is never hidden. No Goal `current_amount`, projected wealth, or required
contribution is summed into a portfolio/affordability total.

Each Goal returns cadastral source/provenance, availability/impediment, R6.4's
required contribution under the common assumptions, and each scenario's
certified final wealth, target status/time and same-Goal deltas from the existing
comparison result. No aggregate wealth ranking or automatic redistribution.
Unavailable Goal target/current facts retain R6.4's reasons; projection values
remain null, not zero. Missing or foreign IDs fail the whole request with the
same non-enumerating 404. Invalid collection/assumptions yield 422; unexpected
errors stay generic. Status/type facts do not acquire a new lifecycle rule.

**Orchestration and cost:** one `get_goals_by_ids` SQL ownership-filtered read;
reuse `current_amount_as_initial_wealth`; one R6.4 service invocation for the
required-contribution baseline and one comparison invocation per calculable
Goal. The proposed two-scenario cap bounds comparison work at 40 scenario
evaluations for 20 Goals (solvers may perform additional projections), in
addition to bounded inverse solves; it is a processing limit,
not financial policy. Preserve source precision, local Decimal context and
engine rounding; no formula duplication, writes, caches, migrations or external
calls. `target_date` is not a horizon. Initial wealth is only each Goal's own
`GOAL_CURRENT_AMOUNT`, never a combined Goal balance or MyProfit.

**Material decisions to approve before code:**

- **D1 — scenario envelope:** recommend exactly two distributions (reference
  and alternative), same Goal set, monthly budget, as-of, horizon, return and
  output basis; only allocation varies. More scenarios or per-Goal premises
  require an explicitly bounded contract, not an implementation default.
- **D2 — budget value basis:** recommend nominal-only V1 (`NOMINAL` return,
  output and target basis; no inflation input), preserving constant nominal
  allocations. If real output is required now, first define whether the budget
  and contributions are fixed purchasing power or nominal cashflows and their
  compatibility with the unchanged engine. Do not silently transform them.
- **D3 — excess budget:** recommend returning an over-budget scenario and its
  certified effects with explicit excess, rather than rejecting it or reducing
  allocations automatically. It remains a hypothetical comparison, not a claim
  of financial feasibility. Zero budget is valid and exposes any excess.

**Health/capacity decision:** no automatic Health-derived budget in R6.5.
The user's budget is an `ASSUMPTION`, not Profile gross income or certified
sustainable capacity. 10.3.7-A remains `DEFERRED — INSUFFICIENT CONTRACT / DATA`:
window, minimum history, partial months, deficits, anomalies, statistic,
currency and missing/zero rules require separate approval. Journey B can first
expose eligible references with provenance and explicit choice under its own
consumer contract; it cannot quietly bypass R2's allowlists or ADR-025.

**Acceptance tests:** independent Decimal budget oracle (under/equal/over,
zero budget, cents and large values); equivalence to existing R6.4/comparison
results per Goal; null/zero/unavailable facts; no cross-Goal target reuse;
reference equality; duplicate/missing IDs/allocations; two-user isolation and
uniform 404; rate/basis/horizon/collection limits; one Goal query; no writes,
MyProfit, persistence or new engine; OpenAPI and all prior routes unchanged.
The future UI must preserve edits/identity cleanup and transient result semantics,
show exact backend values, and await explicit execution. No frontend arithmetic
becomes financial authority. No LLM dependency, optimization or advice.

## Foundation and phase inventory (not a second execution queue)

| Order | Phase | Outcome | Status | Hard dependency |
|---:|---|---|---|---|
| — | 10.R2 | Smart Financial Context: Profile persistence, declared context, observed recurring-income candidates, human decisions, feature-specific composition, provenance | `IMPLEMENTED / VALIDATED / CLOSED` | R1 locked; ADR-028 and R2 contract |
| 1 | 10.R3 | External Context Layer: adapters, normalization, observation store/cache, semantic class, freshness/status, macro/reference provider foundations | `R3-C CLOSED / R3-D CLOSED / R3-E1 CLOSED / R3-E2 CLOSED / R3-E3 CLOSED / R3-E4 INDEPENDENTLY APPROVED / R3-F1 CLOSED / R3-I INDEPENDENTLY APPROVED` | R2 taxonomy and context boundary; ADR-029 |
| 3 | 10.R4 | AI Runtime Foundation: provider abstraction, approved read-only tools, privacy, auditability, errors/timeouts/cost telemetry, minimal surface | `R4.0 CONTRACT APPROVED / R4-A CLOSED / R4-B CLOSED / R4-C CLOSED / LATER OPERATIONAL INCREMENTS GATED` | R2 + R3 context semantics and deterministic tools; ADR-030 |
| 4 | 10.R5 | Design, navigation, and theme: semantic tokens, System/Light/Dark, shell/IA, responsive analytical and interactive patterns | `IMPLEMENTED / AUTOMATED GATES PASSED / TECHNICAL CHECKPOINT COMMITTED / PUSHED / USER VISUAL ACCEPTANCE APPROVED FOR CURRENT BASELINE / CLOSED` | R1 IA; R2/R3 context presentation requirements |
| 5 | 10.R6 general gate | Experience recomposition: Wealth Home, Goals, Planning, FIRE, and appropriate Profile/Settings integration | `SEQUENCING GATE SATISFIED / READY FOR EXPLICITLY CONTRACTED INCREMENTS` | R5 closed; relevant R2/R3 foundations available; operational AI still requires remaining R4 gates; every increment needs its own contract and authorization |
| 5.1 | 10.R6.1 | Goals → Planning integration governed by `PLANNING_GOAL_CONTEXT_READ_MODEL_PROPOSAL.md` | `IMPLEMENTED / AUTOMATED GATES PASSED / USER MANUAL ACCEPTANCE REPORTED / COMMITTED / PUSHED` | Historical project-owner sequencing exception; approved microcontract; all financial/security/auth/ownership/test gates preserved |
| 5.2 | 10.R6.2 | Deterministic Goal Progress read model governed by `GOAL_PROGRESS_READ_MODEL_CONTRACT.md` | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` | R5 closed; R6 gate satisfied; explicit project-owner authorization; existing owned Goal reader |
| 5.3 | 10.R6.3 | Consolidated Goal Monitoring read model governed by `GOAL_MONITORING_OVERVIEW_READ_MODEL_CONTRACT.md` | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` | R6.2 published; explicit project-owner authorization; existing owned Goal batch reader and certified R6.2 calculation |
| 5.4 | 10.R6.4 | Joint Goal contribution preview governed by `GOAL_BATCH_CONTRIBUTION_PREVIEW_CONTRACT.md` | `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED` | Published at `40a23566b3b068e26cb8bd3ae94bc7ed060ec4b0` |
| 5.5 | 10.R6.5-A/B/C | Limited monthly budget across owned Goals | A `CONTRACT APPROVED`; B `IMPLEMENTED / FOCUSED TESTS PASSED / COMMITTED / PUSHED`; C `IMPLEMENTED / AUTOMATED GATES PASSED / USER ACCEPTED / COMMITTED / PUSHED` | `GOAL_BUDGET_PREVIEW_CONTRACT.md`; Journey A `FUNCTIONALLY ACCEPTED / PUBLISHED` |
| — | Later R6 increments | Remaining bounded recomposition | `NOT AUTHORIZED` | Explicit contract and scoped task; no authorization inherited from R6.5 |
| 6 | 10.R7 | Fresh-context independent product, architecture, contract, privacy, UX, and regression validation | `NOT STARTED` | R1–R6 complete |
| 7 | 10.5-B | Portfolio Intelligence position valuation contract | `RESUMED / FINANCIAL APPROVAL PENDING` | Preserve 10.5-A; prove ownership, valuation and reconciliation |

R2 must not become an AI feature. R3 must not silently implement the final
Explore product. R4 is infrastructure, not the complete Copilot. R5 cannot
rewrite financial engines. R6 composes validated capabilities and may change
their interaction/presentation only within explicit contracts. R7 decides
realignment closure.

The user explicitly approved the bounded R5 contract on 2026-10-24. R5 reuses
the W2–W4.2 product increments as baseline evidence and implements only design,
navigation, theme, accessibility, responsive, and localization stabilization.
Its technical checkpoint is committed and pushed at
`1fae590fb316b4f9d9584aad23cdde4fe8f3af9b`. On 2026-10-27 the project owner
accepted the current visual baseline and deferred later UI/UX improvements to
backlog without claiming an exhaustive browser, viewport, state, or manual
accessibility matrix. R5 is closed and the general R6 gate is satisfied. This
does not satisfy the R7 gate or authorize 10.5-B.

The main implementation path follows the single delivery queue above. Published
deterministic R6 capabilities do not prove operational R4 completion. R4's
remaining adapter/security/test gates must be addressed before R7 closure;
research cannot change an authorization or dependency gate.

**R5 → R6 sequencing exception (2026-10-25):** the project owner explicitly
authorized only R6.1 Goals → Planning to begin before R5 visual acceptance. The
authorization is a sequencing exception, not R5 closure. R6.1 is now
`IMPLEMENTED / AUTOMATED GATES PASSED / USER MANUAL ACCEPTANCE REPORTED /
COMMITTED / PUSHED`. The acceptance report covers the experience tested by the
user and does not claim a complete manual matrix or independent R6 closure. On
2026-10-27 the later R5 visual acceptance resolved the general sequencing gate;
the exception remains historical evidence of why R6.1 began earlier. The
exception changes no
financial, Decimal, security, authentication, ownership, test, certification,
or R5 regression requirement, and no later phase or increment inherits it.

**R6.2 authorization (2026-10-27):** after the closure review established that
the placeholder itself authorized no implementation, the project owner supplied
the missing bounded task and approved `GOAL_PROGRESS_READ_MODEL_CONTRACT.md`.
R6.2 implements only nominal cadastral Goal progress through an authenticated,
owned, read-only endpoint over the existing Planning Goal reader. It uses
Decimal for signed gap and uncapped percentage, performs no writes or portfolio
reads, and changes no engine, persistence, legacy Goals contract, or Planning
POST. Focused tests passed and its checkpoint is committed/pushed at
`7828f64a2d8d0a25605bcb2c459775e176f99292`.

**R6.3 authorization (2026-10-27):** the project owner explicitly approved the
bounded `GOAL_MONITORING_OVERVIEW_READ_MODEL_CONTRACT.md`. R6.3 reuses the
existing owned batch Goal reader and certified R6.2 calculation to expose one
authenticated, ordered, read-only overview. It classifies each Goal exactly
once, emits factual data-quality flags, and aggregates counts only—never Goal
money, portfolio wealth, or contributions. Focused Goals/Planning tests pass;
its checkpoint is published at `1f743b297449d17064d68376891edab88432e1d2`.

**R6.4 authorization (2026-10-27):** the project owner explicitly approved the
bounded `GOAL_BATCH_CONTRIBUTION_PREVIEW_CONTRACT.md`. R6.4 accepts 1 through 20
unique owned Goal IDs plus an explicit horizon and rate assumptions, loads the
selection in one ownership-filtered query, and delegates each calculable item
to the certified Required Contribution solver using only
`GOAL_CURRENT_AMOUNT`. It returns ordered individual previews and factual
unavailable states, with no Goal-date horizon inference, Goal-wealth
aggregation, portfolio/MyProfit read, recommendation, persistence, migration,
or frontend. Focused Goals/Planning tests pass; its checkpoint is published at
`40a23566b3b068e26cb8bd3ae94bc7ed060ec4b0`. The later 2026-10-28 task authorizes
R6.5's objective and contract definition only, as recorded above.

R2 implementation is decomposed in
`SMART_FINANCIAL_CONTEXT_IMPLEMENTATION_PLAN.md` as B1 declared-context
persistence/ownership, B2 declared Profile API, B3 recurrence evidence engine,
B4 decision state/API, B5 feature-specific composition, B6 Profile experience,
B7 consumer foundations, and B8 stabilization/independent validation. B1 through
B7 are `IMPLEMENTED / VALIDATED`; B6 remediation is independently approved
with M1–M5 closed and no blocking or material findings. B7 adds only typed,
read-only consumer boundaries that delegate to B5 and leave effective inputs,
engines, public APIs, and product experiences unchanged. The active next task
was `10.R2-B8 — Stabilization & Independent Validation`, which is independently
approved. MR1 diagnosed the physical-schema/Alembic-version drift; MR2 removed
the runtime `create_all` root cause, made Alembic authoritative, and isolated
tests from the active database, then passed independent review. MR3 reconciled
the active Alembic bookkeeping to `2d6b4f8a9c1e`, verified `upgrade head` as a
no-op, and preserved schema and financial data. R2 is closed. R3 is in progress
through the closed R3-C and R3-D foundations; operational R3 persistence exists,
and R3-E2 now supplies a persistence-free provider path. R3-A completed the
source/architecture
audit. R3-B produced
`EXTERNAL_CONTEXT_CONTRACT.md`, `EXTERNAL_SERIES_REGISTRY.md`,
`EXTERNAL_CONTEXT_IMPLEMENTATION_PLAN.md`, and accepted ADR-029. R3-B.1
remediated SQLite decimal storage, revision/reversion identity, bitemporal
commit semantics, and refresh/freshness/acquisition separation. They are
approved and locked after independent review and explicit user approval on
2026-10-09. R3-B.2 closes the normative `content_fingerprint_v1` formula and
was independently verified on 2026-10-10 with 0 blocking, 0 material, 0 minor,
and 2 informational findings. R3-C implements and validates the pure domain,
strict normalization, executable allowlist, economic identity, typed errors,
and Content Fingerprint V1 boundary. Its independent implementation review
also returned 0 blocking, 0 material, 0 minor, and 2 informational findings.
R3-C is `IMPLEMENTED / VALIDATED / INDEPENDENTLY APPROVED / CLOSED`. The user
explicitly approved the R3-D.1 registry-version and UTC logical knowledge-time
decisions on 2026-10-10. Gemini 3.8 Flash High independently approved the
eight-document amendment delta (0 blocking, 0 material, 0 minor, 2
informational). R3-D.1 is `CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED
/ VERSIONED`. R3-D is implemented, validated on SQLAlchemy 2.0.21 and 2.0.51,
and independently approved by Gemini 3.8 Flash High (0 blocking, 0 material,
0 minor, 2 informational). Its migration, transaction, concurrency, and
regression gates used only disposable SQLite databases; the active database was
untouched. R3-D is `CLOSED / PUSHED` at baseline
`d62012413f7ec956b070c0fe21420be1f29403ff`. The user explicitly approved the
R3-E.0 decisions on 2026-10-11 and the Deferred Ingestion & Acquisition
Finalization V1 remediation on 2026-10-12. Gemini 3.8 Flash High approved the
targeted remediation review with 0 blocking, 0 material, 0 minor, and 2
informational findings. The amendment is `CONTRACT APPROVED / INDEPENDENTLY
VERIFIED / LOCKED / CHECKPOINT AUTHORIZED`; `MAT-R3E0-01`, `MIN-R3E0-01`,
`MIN-R3E0-02`, and `INF-R3E0-01` are resolved, with the latter retained as a
governed limitation. `INF-R3E0-02` (scalar discontinuous coverage) and
`INF-R3E0-03` (no persistent acquisition journal) remain explicit V1 risks.
Gemini 3.8 Flash High approved the R3-E1 independent adversarial code review
with 0 blocking, 0 material, 0 minor, and 3 informational findings:
`INF-R3E1-01` scalar durable coverage, `INF-R3E1-02` no persistent
journal/distributed idempotency, and `INF-R3E1-03` the unchanged
Investments/MagicMock baseline. `INF-R3D-01` and `INF-R3D-02` remain preserved.
R3-E1 is `CLOSED / PUSHED`. R3-E2 is `CLOSED / PUSHED`: it owns deterministic
DAILY multichunk planning, bounded sequential mocked-transport execution, strict SGS certification, and
typed external partial results without persistence. R3-E3 is `CLOSED / PUSHED`
at `686d64b49731a44a56e0d7fd8b44752ee1b663d8`: it adds only the internal application
orchestrator that binds explicit acquisition intent to the existing R3-E2
provider and R3-E1 deferred-ingestion/finalization boundary. R3-E4 now adds the
internal-only explicit trigger, pure eligibility policy, short-lived read-only
sync-state boundary, and typed manual result while delegating all acquisition
and finalization to R3-E3. It is `IMPLEMENTED / TESTED / INDEPENDENTLY APPROVED
/ IMPLEMENTATION CHECKPOINT`. No live BCB data has been acquired.

The R3-E.0 approval checkpoint is preserved. R3-E1 implements only its approved
store compatibility increment and its independent adversarial review is
approved. Gemini 3.8 Flash High independently approved R3-E2 with 0 blocking,
0 material, 0 minor, 2 new informational findings, and 5 preserved findings.
R3-E3 implementation and local validation are independently approved by Gemini
3.8 Flash High: 0 blocking, 0 material, 0 minor, 0 new informational findings,
and 7 preserved informational findings. Its controlled Git checkpoint is
published. Gemini 3.8 Flash High independently approved the R3-E4 adversarial
code review with 0 blocking, 0 material, 0 minor, 1 new informational finding,
and 7 preserved informational findings. `INF-R3E4-01` remains open: a future
authenticated caller exposing typed historical reconciliation must enforce
specific administrative authorization, validate intent/interval, and prevent
anonymous or cooldown-bypassing access. R3-E4 itself remains internal-only and
introduces no endpoint or RBAC change; it is ready for its implementation
checkpoint.

R3-F.0 decisions D1-D6 were explicitly approved on 2026-10-14 and are now
documented. They close the purpose enum to Market interest-rate, inflation, and
FX reference reads; restrict each purpose to its approved Registry V1 series;
and reserve consumption for a future internal Market context composer. The
contract requires explicit economic-date and UTC knowledge-time cuts, point
lookup only, deterministic bitemporal `reference_replay`, a separate current
`operational_state_snapshot`, conservative policy-derived freshness, explicit
absence, exact Decimal, provenance, and preservation of the original economic
period. R3-F1 is `CLOSED / PUSHED`: its
internal read-only service delegates only to the certified Store reads, has no
runtime consumer, and reports `28 passed` focused plus `100 passed` with the
minimal Registry/Store regression selection. Its published checkpoint is
`30c4df058fd80923c37243252f4ee8fc6fa76dce`, and independent review reported
0 blocking, 0 material, and 0 minor findings.

### 10.R3 locked microphase sequence

| Task | Outcome | Status | Dependency |
|---|---|---|---|
| R3-A | External Context architecture/source audit | `AUDIT COMPLETE / APPROVED` | R2 closed |
| R3-B | Contract, official series registry, temporal/persistence decisions, implementation plan | `CONTRACT APPROVED / LOCKED` | R3-A |
| R3-B.1 | Pre-lock Decimal/revision/freshness contract remediation | `REMEDIATED / INDEPENDENTLY APPROVED` | R3-B remediated contract |
| R3-B.2 | Content Fingerprint V1 contract amendment | `APPROVED / LOCKED / VERSIONED` | explicit user approval and independent delta review |
| R3-C | Domain, strict normalization, executable allowlisted registry, Content Fingerprint V1 | `CLOSED / LOCKED` | R3-B.2 locked; independent implementation review approved |
| R3-D.1 | Registry Version V1 and UTC logical knowledge-time contract amendment | `APPROVED / LOCKED / VERSIONED` | explicit user approval and independent delta review on 2026-10-10 |
| R3-D | Bitemporal observation store, sync state, cache/freshness | `CLOSED / PUSHED` | baseline `d62012413f7ec956b070c0fe21420be1f29403ff`; deployment remains separately gated |
| R3-E.0 | Deferred Ingestion & Acquisition Finalization V1 remediation of the pending amendment | `CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / VERSIONED / PUSHED` | Gemini 3.8 Flash High targeted remediation approval; documentation only |
| R3-E1 | Store Compatibility Adapter | `CLOSED / PUSHED` | Gemini 3.8 Flash High: 0 blocking/material/minor; three informational findings preserved |
| R3-E2 | BCB Provider | `CLOSED / PUSHED` | Gemini 3.8 Flash High: 0 blocking/material/minor; `INF-R3E2-01` and `INF-R3E2-02` preserved; baseline `2ae5114` |
| R3-E3 | Governed Ingestion | `CLOSED / PUSHED` | checkpoint `686d64b49731a44a56e0d7fd8b44752ee1b663d8`; seven findings preserved |
| R3-E4 | Manual Refresh | `IMPLEMENTED / TESTED / INDEPENDENTLY APPROVED / IMPLEMENTATION CHECKPOINT` | Gemini 3.8 Flash High: 0 blocking/material/minor; `INF-R3E4-01` open and seven prior informational findings preserved |
| R3-F.0 | Purpose Contract Definition | `CONTRACT APPROVED / DOCUMENTED` | user approval of D1-D6 and three mandatory refinements on 2026-10-14 |
| R3-F1 | Point-in-time External Reference Read Boundary | `CLOSED / PUSHED` | checkpoint `30c4df058fd80923c37243252f4ee8fc6fa76dce`; independent review 0 blocking/material/minor; no runtime consumer |
| R3-G | Existing market/yfinance boundary remediation under ADR-006 | `PARTIAL / SOURCE ADMISSION CLOSED` | focused impact reviewed; field rights and explicit legacy-compatibility strategy pending before yfinance admission |
| R3-H | Focus expectations | `FOCUS DEFERRED / NOT IMPLEMENTED` | separate activation decision |
| R3-I | Independent stabilization | `INDEPENDENTLY APPROVED / DOCUMENTATION RECONCILED` | 234 transversal tests passed; no new code finding; eight historical informational findings preserved |

The reordering from the R3-A draft places persistence/freshness before live
provider ingestion so knowledge-time, revision, deduplication, and
last-known-good semantics exist before network data becomes operational. This
order is locked by ADR-029. Mandatory BCB-only closure scope is R3-C/D/E/F/I.
R3-G requires separate legacy-impact approval and is
mandatory before yfinance admission, not before a BCB-only closure. R3-H stays
deferred and cannot be reported as implemented.

R3-I technically approved the activated BCB-only scope, and its documentation
is reconciled; R3-I is not yet `CLOSED / PUSHED`. R3-G was not
activated, R3-H remains deferred, and the current roadmap defines no R3-F2.

### 10.R4 planned increment sequence

R4.0 approved the architecture contract and decomposition without automatically
authorizing every increment. R4-A is closed and pushed at
`bea92edb18872bd3e3603dc10ebc62bed8de8100`. R4-B is closed and pushed at
`8149e3d27a75c76ed6cc7f46fab60aabebd96396` after independent approval with
`84 passed` and `0 BLOCKING / 0 MATERIAL / 0 MINOR` new findings. R4-C has an
independently approved no-persistence implementation and is closed/pushed at
checkpoint `14cb65db1cddd5466523eefdca54c78affb3eca7`. Independent review records `77 passed`, `0 BLOCKING`, and `0
MATERIAL` active findings. Historical `MAT-R4C-01` is adjudicated
`INFORMATIONAL / FUTURE ACTIVATION BLOCKER`: R4-F must integrate and validate a
pre-execution audit guard before any operational provider or tool dispatch; a
`VOLATILE` sink never meets the required `DURABLE` guarantee. `INF-R4C-01`
preserves the future HMAC key-configuration/rotation/key-ID governance gate.
R4-D.3 now has an implemented, mock-tested local adapter. The final R2 compact
call completed but failed exact-value validation; performance/fidelity are
backlog with no automatic next Qwen round. TSK-R4-CF subsequently implements and
tests only the isolated fake-provider guard/durable mechanism, as specified in
`AI_AND_LLM.md`. R4-E now has the official async adapter, SDK mock validation and
real model discovery. LIVE-U1 subsequently completed the owner-authorized Free
Tier round: three synthetic calls, two strict fixture passes and one HTTP 503,
without retries. Later bounded R4-G synthetic/pilot work and its accepted Fake
visual integration are recorded above; full R4-G is not complete. R4-H and the
operational R4-F router remain unimplemented and gated.

| Task | Planned outcome | Current status | Hard dependency or gate |
|---|---|---|---|
| R4-A | Provider-Neutral Contracts | `CLOSED / PUSHED` | checkpoint `bea92edb18872bd3e3603dc10ebc62bed8de8100`; internal application service and deterministic fake only |
| R4-B | Authorization, Tools & Minimal Context | `CLOSED / PUSHED` | checkpoint `8149e3d27a75c76ed6cc7f46fab60aabebd96396`; exact five-tool read-only registry over R2; `84 passed`; 0 new blocking/material/minor findings |
| R4-C | Audit & Telemetry Boundary | `CLOSED / PUSHED` | checkpoint `14cb65db1cddd5466523eefdca54c78affb3eca7`. Original scope excluded persistence/retention implementation. Later F1/P1–P5 authorizations belong to R4-F. The pre-dispatch activation gate remains distinct from R4-C closure |
| R4-D | Ollama Local Adapter | `ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED` | R2: Ollama 0.40.13 LOCAL_ONLY after external restart, unchanged Qwen digest; compact call JSON/schema/source PASS, exact-value FAIL; no operational dispatch or model certification |
| R4-E | Gemini Resilient Adapter | `IMPLEMENTED / TESTED; LIVE-U1 BOUNDED ROUND COMPLETED` | Official SDK, existing guard/audit, ephemeral owner-attested permit; 3 synthetic calls, 2 WORKING and 3.8 HTTP 503; no paid authorization or real financial transmission; see AI_AND_LLM.md |
| R4-F | Evidence-Based Hybrid Router | `F1/P1–P5 IMPLEMENTED / VALIDATED IN ISOLATION; OPERATIONAL ROUTER NOT AUTHORIZED` | Approved P4 retention/capacity and P5 preservation retain isolated scope; operational custody/reference/deployment, provider eligibility and guarded product integration remain pending; O1–O5 unapproved; `LOCAL_ONLY` default |
| R4-G | Benchmark Harness | `BOUNDED SYNTHETIC SLICES IMPLEMENTED / VISUAL SLICE USER ACCEPTED / FULL R4-G NOT COMPLETE` | scoped pilot and visual evidence above; further work retains applicable safety, provider-call and budget gates; no operational activation |
| R4-H | Personalization & Memory Contract | `PLANNED / NOT AUTHORIZED` | authorized preferences and certified retrieval first; any persistence or training requires a separate gate |

R4-D contains an assisted internal checklist rather than new normative phases:

| Checklist | Scope | Current status |
|---|---|---|
| R4-D.0 — Hardware & Environment Preflight | Read-only OS, CPU, RAM, GPU, VRAM, driver, disk, and candidate-fit evidence | `COMPLETE / HARDWARE READY` |
| R4-D.1 — Assisted Ollama Installation | Current official instructions, service/PATH/version, cloud disabled, loopback and exposure checks | `0.40.5 INSTALLED / USER-OBSERVED LOCAL_ONLY` |
| R4-D.2 — Local Model Setup | Hardware-based selection, separately authorized download, digest/license/quantization and offline structured-output validation | `USER-OBSERVED VALIDATION RECORDED / TECHNICAL CANDIDATE / NOT PRODUCTION CERTIFIED` |
| R4-D.3 — Performance & Adapter Validation | Matched load options, compact synthetic fixture and separate prefill/generation timings | `ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`; 144 tests pass; one R2 compact call completed in 51.085s but exact-value validation failed; full call skipped; no automatic next Qwen round; R4-G not run |

The project must provide exact commands, expected evidence, side effects, and
objective success/stop criteria at each assisted R4-D gate. R4.0 authorizes no
installation, download, provider call, benchmark, expense, persistence,
endpoint, frontend, scheduler, or migration. Proposed models, retention
periods, circuit-breaker thresholds, and budgets are not operational settings.

The user-approved candidate order for the R4-D.2/R4-D.3 work
is Qwen 3.5 4B `Q4_K_M` first, Qwen 3.5 9B `Q4_K_M` second, and PrismML Bonsai
8B GGUF `Q1_0` third as an experimental candidate. Bonsai is Qwen3-8B-based,
not Qwen 3.5; its published approximately 8.19B parameters, 1.16 GB file, and
Apache 2.0 license do not prove total VRAM, quality, or Ollama `0.40.5`
compatibility. A compatible llama.cpp may require a separate gate, and adverse
external tool-calling evidence must be tested locally. The 9B candidate must be
evaluated for full-GPU fit versus CPU/GPU offload. The host's four declared
8 GB DDR4-2400 modules imply at most 76.8 GB/s theoretical bandwidth if
effective quad-channel operation is verified. Equivalent, entirely offline
synthetic financial tasks must compare Portuguese and financial interpretation,
structured JSON, Decimal/provenance preservation, tool selection, abstention,
grounding/hallucination, RAM, VRAM, GPU/CPU layer placement, latency, tokens/s,
context consumption, and quality; no candidate wins without evidence. Ollama
is the initial runtime and direct llama.cpp remains a future comparison. The
earlier candidate-planning update itself authorized no model download,
execution, runtime installation, or benchmark; subsequent actions remained
subject to their own explicit gates.

R4-D.2 user-observed evidence records Ollama `0.40.5` in `LOCAL_ONLY` mode,
Qwen 3.5 4B `Q4_K_M` model ID `d8b0f5e9760c`, CUDA execution on the RTX 5060
with `33/33` layers on GPU, context `4096`, and concurrency `1`. Thinking-off
synthetic tests produced syntactically valid JSON at approximately `80-84
tokens/s` warmed and approximately `3.5-4.9 seconds` for the tested warmed
responses. Source fidelity is not yet established; the model is a technical
candidate only and is not production certified.

Thinking on is `NOT APPROVED IN TESTED CONFIGURATION`: JSON with `1800` tokens
ended with no final answer and `done_reason=length`; without JSON and with
`3000` tokens, the final answer was partial with the same completion reason,
while generation remained near `81 tokens/s`. This result neither expands the
token budget automatically nor establishes a universal model defect. Initial
loads also showed intermittent GPU-discovery timeouts before successful
initialization. Future gated work must validate empty and partial responses,
sources, grounding, and financial conclusions rigorously. It must not activate
operational integration before R4-F integrates and validates the mandatory
pre-execution guard with `DURABLE` audit.

## Closed and preserved baseline

| Phase | Status |
|---|---|
| 10.1 Goals | `IMPLEMENTED / VALIDATED` |
| 10.2 Financial Health | `IMPLEMENTED / VALIDATED` |
| 10.3 Planning | `VALIDATED / CLOSED` |
| POST-10.3 UX | `VALIDATED / CLOSED` |
| 10.4 FIRE | `VALIDATED / CLOSED` |
| 10.5-A Portfolio audit | `AUDIT COMPLETE / USER DECISIONS RESOLVED` |
| 10.R0 | `AUDIT COMPLETE` |
| 10.R1 | `ARCHITECTURE / DOCUMENTATION LOCKED` |
| 10.R2 | `IMPLEMENTED / VALIDATED / CLOSED` |

The former 10.6–10.12 sequence is `SUPERSEDED / HISTORICAL` as an active queue.
Its useful intentions are represented by R2–R7 or remain post-10.5 candidates;
it does not independently authorize implementation.

## Historical roadmap overview (non-authorizing)

| Phase | Name | Status | Depends On | Est. Scope |
|-------|------|--------|-----------|------------|
| 10.0 | Architecture & Product Design | **COMPLETE** | — | Documentation only |
| 10.1 | Goal Domain Foundation | IMPLEMENTED / VALIDATED | 10.0 | DB migration, Goal model enrichment, CRUD, basic UI |
| 10.2 | Financial Health Intelligence | **COMPLETED / MERGED — 10.2.10-C VALIDATED** | 10.1 | Expense analytics, savings rate, spending trends |
| 10.3 | Planning & Projection | **VALIDATED / CLOSED.** 10.3.7-A remains deferred; 10.3.8 automated validation passed with Swagger smoke deferred; 10.3.10A contract locked; 10.3.10B complete; 10.3.11–10.3.12 validated. | 10.1, 10.2 | Generic deterministic projections, target solvers, Goals integration, explicit scenarios |
| 10.4 | Retirement & Financial Independence (FIRE) | **VALIDATED / CLOSED** — A/B/C complete; D1–D5 implemented/validated; D6 validated/stabilized; D7 validated/closed | 10.3 | Deterministic real-basis FIRE semantics over reusable 10.3 engines |
| 10.R0 | Wealth OS Product Realignment Audit | **AUDIT COMPLETE** | 10.4, 10.5-A | Cross-product evidence, target IA, ownership and dependency order |
| 10.R1–R7 | Wealth OS Realignment | R2 and R5 CLOSED; R3 foundation independently approved; R4-A/B/C CLOSED, operational R4 gated; R6.1–R6.5-B COMMITTED/PUSHED; R6.5-A APPROVED, C USER ACCEPTED/COMMITTED/PUSHED; Journey A FUNCTIONALLY ACCEPTED/PUBLISHED; R7 NOT STARTED | 10.R0 | Actual execution order is owned by the single delivery queue above |
| 10.5 | Portfolio Intelligence | **10.5-A COMPLETE; 10.5-B PAUSED / PENDING WEALTH OS REALIGNMENT** | existing Investments, 10.4, 10.R7 before resumption | Certified composition and concentration facts; exact MVP pending contract lock |
| 10.6 | Rebalancing & Watchlist | NOT_STARTED | 10.5 | Target allocation, watchlist |
| 10.7 | External Market Intelligence | NOT_STARTED | 10.5, BCB/News research | BCB, news, fundamentals |
| 10.8 | LLM Provider Foundation | NOT_STARTED | 10.7 | LLMProvider abstraction, Ollama + Gemini |
| 10.9 | Wealth AI Briefing | NOT_STARTED | 10.8, 10.4, 10.5 | Context builder, structured insights, briefing UI |
| 10.10 | Advanced Orchestration | NOT_STARTED | 10.9 — **CONDITIONAL** | Only if single-LLM approach proves insufficient |
| 10.11 | Docker & Operations | NOT_STARTED | All backend phases | Containerization, compose, ops guide |
| 10.12 | Global UX / Visual Polish | NOT_STARTED | All UI phases | Design system, typography, final visual pass |

The legacy 10.6–10.12 sequence remains historical planning input. R1 reconciled
its duplicated external-data, AI, and UX responsibilities into R2–R7; the
legacy sequence no longer authorizes implementation independently.

### R5 execution checkpoint

| Increment | Proven state | Evidence |
|---|---|---|
| R5-0 — routes and baseline | `VALIDATED` | five canonical Wealth Intelligence routes, tested `/goals` redirect, active hierarchy, month propagation, direct/deep-link normalization |
| R5-1 — tokens and themes | `IMPLEMENTED / AUTOMATED VALIDATED` | System/Light/Dark provider and bootstrap; appearance-only `fin_theme` persistence; semantic shell, status, financial, chart, focus, and surface tokens |
| R5-2 — Planning ADR-024 | `VALIDATED` | exactly `Simular`, `Objetivo`, and `Comparar`; nested `Quando alcanço?`, `Quanto aportar?`, and `Meta cadastrada`; five existing deterministic capabilities preserved |
| R5-3 — stabilization | `IMPLEMENTED / AUTOMATED VALIDATED / USER VISUAL ACCEPTANCE APPROVED FOR CURRENT BASELINE` | semantic Wealth surfaces, responsive controls, reduced motion, keyboard/focus-safe Goals dialogs, pt-BR regressions, accessible states and chart alternatives |

Validation on 2026-10-24: frontend Vitest `218 passed`; focused backend
Wealth Home/Goals/Planning/FIRE contracts `219 passed`; TypeScript and focused
ESLint passed; the 38-route Next.js production build passed. The build retains
the documented Recharts SSR dimension warning in the legacy
`/wealth/asset/[ticker]` route. Final visual acceptance across desktop, tablet,
and mobile is intentionally assigned to the user's local-browser review. No
backend implementation, engine, DTO, migration, database, R6, Portfolio
Intelligence, Advisor, provider, deployment, commit, or push was introduced.
The technical checkpoint was subsequently committed and pushed at
`1fae590fb316b4f9d9584aad23cdde4fe8f3af9b`. The project owner supplied the
separate current-baseline visual acceptance on 2026-10-27; it does not claim an
exhaustive manual matrix. The earlier R6.1 sequencing exception does not
retroactively classify any R6 implementation as part of R5.

---

## Historical execution records (non-authorizing)

The remainder of this file preserves completed phase contracts and former
10.6–10.12 proposals as historical evidence. Old `next` or `not started` labels
are point-in-time records and do not override the Active queue above.

### W2–W4.2 local product increments

The current worktree implements and tests a composed `/wealth-intelligence`
experience: the authenticated `wealth-home-v2` read model; monthly Health and
ADR-023 investment-wealth facts; current owned Goals; canonical nested routes;
month propagation to Health; five deterministic Planning flows; three explicit
FIRE modes; and one validated result selected into memory for the Home. The
state is not persisted and is cleared on refresh, logout, token change, or
identity change. No Portfolio Intelligence, operational Advisor, scenario
persistence, migration, or new financial engine is introduced.

This record reconciles repository reality without designating R5 or R6 as
started or closed. The traceability matrix and exact validation evidence are in
`audits/W2_W4_2_RECONCILIATION_2026-10-24.md`.

### Post-10.3 Planning UX implementation

This sequence is contract-preserving refinement, not a reopening of Phase 10.3
and not the start of FIRE. ADR-024 and `PLANNING_UX_CONTRACT.md` are authoritative.

| Microtask | Scope | Status |
|---|---|---|
| UX-B1 | pt-BR exact financial input/output adapters, field errors, executable parser/formatter tests | VALIDATED |
| UX-B2 | Minimal Planning/Health page chrome, copy reduction, three intentions | VALIDATED |
| UX-B3 | Submit-time context defaults, visible nominal standard state, Advanced options | VALIDATED |
| UX-B4 | Scenario Comparison shared context with per-scenario differentiators | VALIDATED |
| UX-B5 | Answer-first result hierarchy, chart formatting, compact provenance | VALIDATED |
| UX-B5-R1 | Quiet Financial OS static visual reconciliation | VALIDATED |
| UX-B6 | Skeletons, restrained microinteractions, responsive/accessibility stabilization | VALIDATED |
| UX-B7 | Independent validation and stabilization | VALIDATED / CLOSED |

Optional portfolio preview, assumption references, and Goal-derived presets are
separate backend mini-contracts and do not block UX-B1–UX-B7.

---

## Preserved phase records and historical scopes

The records below retain accepted core contracts and historical proposals.
They are **not another execution queue**. For 10.6 onward, scope lists and
dependency/package suggestions are historical inputs requiring a current
contract before implementation. In particular, the old 10.8 provider list,
automatic Ollama-to-Gemini fallback, and raw `ai_runs` reuse proposals are superseded
by ADR-030 and `AI_AND_LLM.md`; 10.9 does not authorize scheduling/persistence.
The 26/11 amendment governs the sequencing of deterministic 10.5-B work. Locked financial contracts remain authoritative.

---

### PHASE 10.1 — Goal Domain Foundation

**Entry Criteria:**
- 10.0 documentation reviewed and approved
- `position_snapshots` schema conflict investigated and resolved
- `requirements.txt` updated with missing dependencies (P2 fix)

**Scope:**
- Add DB migration (018_goals_enriched.sql): current_amount, priority, monthly_contribution, linked_account_id, assumptions_json to goals table
- Add new GoalType values: WEALTH_TARGET, INVESTMENT_TARGET, DIVIDEND_INCOME, FINANCIAL_INDEPENDENCE
- Update GoalModel ORM to include new fields
- Update GoalCreateDTO, GoalResponseDTO
- Update GoalRepository: update_goal, get_goal_by_id
- Add PUT /api/v1/goals/{id} endpoint
- Add DELETE /api/v1/goals/{id} endpoint
- Replace /goals frontend stub with functional Goal cards + create/edit modal
- Add goal progress display (current_amount / target_amount)

**Out of Scope:**
- Goal projections (Phase 10.3)
- Retirement engine (Phase 10.4)
- AI integration
- Existing investments/wealth pages

**Files expected to change:**
- `database/migrations/017_goals_enriched.sql` [NEW]
- `backend/infrastructure/persistence/models/goal.py` [MODIFY]
- `backend/domain/enums/goal_type.py` [MODIFY]
- `backend/application/dtos/goal_dto.py` [MODIFY]
- `backend/infrastructure/persistence/repositories/goal_repository.py` [MODIFY]
- `backend/application/use_cases/goal/` [MODIFY + ADD]
- `backend/api/routers/goals.py` [MODIFY]
- `backend/core/container.py` [MODIFY — add new use case factories]
- `frontend/src/app/goals/page.tsx` → moved to `/wealth-intelligence/goals/page.tsx`
- New navigation item in `frontend/src/config/navigation.ts`

**Tests:**
- Unit: GoalModel fields, GoalType enum
- Unit: goal_repository CRUD
- Integration: POST, GET, PUT, DELETE /api/v1/goals
- Integration: user isolation (goal of user A not visible to user B)

**Acceptance Criteria:**
- User can create a goal with all new fields
- User can view goal list with progress displayed
- User can edit and delete goals
- User isolation enforced
- All new tests pass

---

### PHASE 10.2 — Financial Health Intelligence (Micro-Process Execution Plan)

**Entry Criteria:** 10.1 COMPLETE and validated
**Execution Strategy (ADR-016):**
- **Mode A (Sonnet):** May execute a coherent group of micro-processes sequentially if validation gates pass.
- **Mode B (Gemini):** Must execute **one micro-process at a time**. Stop, report (IMPLEMENTED, TESTS, REGRESSIONS, FILES CHANGED, LIMITATIONS, VALIDATION REQUIRED, NEXT), and await explicit user approval.
- **No Guessing Rule:** If existing data does not support a metric exactly, stop and report. DO NOT invent fields or logic.

#### Quality Gates
- **GATE A:** Repository / Architecture conformity (Source of Truth strictness).
- **GATE B:** Automated tests pass.
- **GATE C:** Regression verification (Pierre, Investments, Goals unharmed).
- **GATE D:** Manual validation (Frontend only).
- **GATE E:** Documentation / Handoff updated.

---

#### 10.2.0 — Contract and Data Audit
- **Status:** COMPLETED.
- **Objective:** Finalize the Financial Health data contract and validate provisional hypotheses. No code changes.
- **Scope:** Validate Pierre models, Governance (PENDING/CLASSIFIED/ENTRADA/SAIDA/IGNORAR), Dates, account boundaries, and query patterns.
- **Resolution status:** The operational baseline is three continuous closed months. The Spending Anomaly Engine contract is locked in ADR-015; API route naming remains reserved for 10.2.6.
- **Completed conclusions:** only `CLASSIFIED` transactions are eligible; `PENDING` and `IGNORAR` are excluded; `ENTRADA` and `SAIDA` aggregate using `abs(amount)` and `transactions.date`; scope is consolidated across all eligible accounts in the local tenant. The operational baseline is the three continuous closed months preceding the analysed month. The local SQLite architecture remains single-tenant and `transactions` has no `user_id`.

#### 10.2.1 — Financial Health Read Query Foundation
- **Status:** IMPLEMENTED / VALIDATED.
- **Objective:** Extend `GovernedFinancialQuery` (or create `HealthFinancialQuery`) to retrieve required certified data.
- **Data Dependencies:** `transactions` (`governance_status == 'CLASSIFIED'`).
- **Implementation:** Query aggregates total income/expense, historical baseline (period locked in 10.2.0), and handles `IGNORAR`/`PENDING` omissions. No persistence.
- **Automated Tests:** consolidated account scope, classified-only, ignored omissions, date boundaries.
- **Validated implementation:** `HealthFinancialQuery` provides `get_cashflow`, `get_monthly_totals`, and `get_category_expenses` using `[start_date, end_date)` boundaries. Automated tests cover classified-only, PENDING/IGNORAR exclusion, absolute values, date boundaries, category aggregation, and consolidated multi-account scope. SQL validation reproduced the September/2026 cashflow totals.

#### 10.2.2 — Cashflow Metrics Engine
- **Status:** IMPLEMENTED / VALIDATED.
- **Objective:** Calculate deterministic Net Cashflow, Savings Amount, and Savings Rate.
- **Implementation:** `CashflowMetricsService` receives certified cashflow and monthly totals from the read layer and returns `CashflowSummaryDTO`; it does not query transactions or the database.
- **Metric Contract:** `net_cashflow = total_income - total_expense`; `savings_amount = net_cashflow`; `savings_rate = savings_amount / total_income`, or `None` when total income is zero. Monthly averages are calculated only from the supplied collection; an empty collection returns `None` averages.
- **Precision:** `HealthFinancialQuery` normalizes SQLite `SUM(ABS(amount))` aggregates to `Decimal` at the certified `NUMERIC(12,2)` transaction scale before supplying the Engine. Monetary values then remain exact `Decimal`; rates are fractional analytical `Decimal` values (for example, `0.4` = 40%) without cent quantization.
- **Trend:** The contract was absent when 10.2.2 was implemented. ADR-018 later locked deterministic month-over-month semantics, now implemented by `FinancialTrendService` in 10.2.10-B.
- **Automated Tests:** Positive, deficit, zero-income, zero-value, equal-value, single/multiple-month, empty-month collection, and Decimal precision scenarios.

#### 10.2.3 — Historical Financial Metrics
**Status:** VALIDATED.
- **Objective:** Provide a deterministic, typed series of certified monthly Financial Health metrics.
- **Implementation:** `HistoricalFinancialMetricsService` receives certified monthly totals, applies `CashflowMetricsService` to each supplied month, and returns chronological `MonthlyFinancialMetricsDTO` records. The series neither queries SQLite nor fills absent months.
- **Contract:** `reference_month` uses `YYYY-MM`; explicit zero-value months remain records; empty input returns an empty series; duplicate reference months raise `ValueError` rather than being silently aggregated. The caller remains responsible for selecting closed-month baselines and may include a current partial month when explicitly supplied.
- **Acceptance extension:** ADR-018 defines consecutive closed-month comparisons, directions, deltas, and insufficient-data behavior, implemented in 10.2.10-B. Rolling averages remain outside the locked acceptance contract.
- **Automated Tests:** chronological ordering, monthly metrics, deficit and zero-income behavior, empty history, gap preservation, explicit zero month, Decimal precision, and duplicate-month rejection.

#### 10.2.4 — Category Expense Intelligence
**Status:** VALIDATED.
- **Objective:** Provide deterministic expense-distribution metrics from certified category totals.
- **Implementation:** `CategoryExpenseIntelligenceService` receives pre-consolidated `CategoryExpenseTotalDTO` values, calculates total expense and analytical shares, and returns ranked `CategoryExpenseMetricDTO` values with a deterministic top category. It does not query SQLite or alter labels.
- **Contract:** `total_expense` is the exact sum of supplied category totals. Categories are ordered by expense descending and then lexicographically by their received label; ranks are sequential. Empty input returns total `Decimal('0.00')`, no categories, and no top category. Explicit zero categories remain records with `share_of_expenses = None`. Duplicate category input raises `ValueError`.
- **Precision and labels:** expense totals remain cent-scale `Decimal`; shares remain analytical `Decimal` without presentation rounding. Governed labels, including `Uncategorized`, are preserved exactly.
- **Acceptance extension:** ADR-018 exact-label category trends are implemented in 10.2.10-B and can later support factual budget-pressure composition. Extra concentration scores, category normalization, and aliases remain outside scope; anomaly semantics remain separately locked by ADR-015.
- **Automated Tests:** ranking, shares, total consistency, top category, unordered input, stable ties, empty input, zero total, Decimal precision, uncategorized preservation, and duplicate rejection.

#### 10.2.5 — Spending Anomaly Engine
**Status:** VALIDATED.
- **Objective:** Implement the approved deterministic anomaly contract in ADR-015. No ML/LLM.
- **Locked rules:** Require three continuous closed baseline months. A category with presence in at least two baseline months uses the arithmetic mean of certified present values (explicit zero is present) as its baseline; it is eligible for `SPIKE` only when the baseline is `>= Decimal('50.00')` and current expense is strictly greater than baseline times `Decimal('1.5')`. A category absent in all three baseline months is `NEW_EXPENSE` only when current expense is `>= Decimal('100.00')`.
- **States:** `NORMAL`, `SPIKE`, `NEW_EXPENSE`, `INSUFFICIENT_HISTORY`, `BELOW_BASELINE_FLOOR`, `NEW_EXPENSE_BELOW_THRESHOLD`, and global `INSUFFICIENT_BASELINE`. Only `SPIKE` and `NEW_EXPENSE` are anomalies.
- **Implementation:** `SpendingAnomalyService` consumes only prepared `CategoryExpenseMonthDTO` values. It has no SQLite, transaction, RAW, Pierre, persistence, API, or AI access; `SpendingAnomalySummaryDTO` exposes global status, evaluations, and only `SPIKE`/`NEW_EXPENSE` signals in `anomalies`.
- **Automated Tests:** all rule boundaries, two-of-three versus one-of-three history, explicit-zero versus absence, empty current/baseline, multiple categories, exact category matching, and Decimal precision.
- **Real-data validation:** September/2026 against June-August/2026 independently reproduced every category evaluation; `Transferências` and `Serviços` were the only `SPIKE` signals.

#### 10.2.6 — Financial Health API
**Status:** VALIDATED.
- **Objective:** Expose certified Financial Health results through authenticated FastAPI endpoints without financial calculations in the router.
- **Endpoints:** `GET /api/v1/financial-health/cashflow`, `/history`, `/categories`, and `/anomalies`, each requiring `reference_month=YYYY-MM`; there are no account filters.
- **Implementation:** The read-only router orchestrates `HealthFinancialQuery` and existing deterministic services, then serializes typed Pydantic responses. `Decimal` values are JSON strings; domain `None` values serialize as JSON `null`.
- **Automated Tests:** authentication, valid/invalid reference month, Decimal serialization, historical gaps/null rate, categories/ranking, anomaly results, and insufficient baseline.
- **Historical live reconciliation:** The authenticated API, `HealthFinancialQuery`, and independent SQLite Decimal aggregation reconciled when 10.2.6 was validated. Those September/2026 values and signals were point-in-time evidence, not fixtures. The later 10.2.10-A audit supersedes the incomplete-classification assumption: the current database has no `PENDING` transactions and its current totals must always be read live.

#### 10.2.7 — Financial Health Frontend Foundation
**Status:** VALIDATED.
- **Route and integration:** `/wealth-intelligence/health` uses the existing authenticated `fetchFromAPI` helper to load the four Financial Health API endpoints with an explicit `reference_month=YYYY-MM` selector. The configured API base already contains `/api/v1`; endpoint paths do not duplicate it.
- **Foundation states:** typed Decimal-string responses, local month selection, loading placeholders, retryable error state, empty history/categories/anomalies states, and `INSUFFICIENT_BASELINE` are implemented. The browser only formats certified values and does not calculate financial metrics, shares, ranks, or anomaly rules.
- **Intentional limitation:** the page uses simple lists and summary values only. Charts, visual comparisons, refined responsive behavior, and analytical polish remain in 10.2.8.
- **Manual Validation:** Completed with the real backend and frontend. Authentication, month selection, all four API-backed sections, consolidated values, anomaly signals, UTF-8 labels, and Wealth Intelligence navigation were confirmed in the browser.

#### 10.2.8 — Financial Health Analytical UI
**Status:** VALIDATED.
- **Objective:** Present the certified Financial Health data with useful hierarchy, visual context, and responsive analytical sections.
- **Implementation:** The route now uses reusable summary, history, category, and anomaly components. Summary cards include the API-provided recent averages; the Recharts history view uses independent monthly bars so gaps are not visually bridged and retains an exact-value table; category shares are represented as proportional ranked bars; anomaly cards expose current value, baseline reference, analytical ratio, and months used, with non-anomaly evaluations available as secondary detail.
- **States and accessibility:** Layout-shaped skeletons, retryable error messaging, empty sections, and `INSUFFICIENT_BASELINE` are retained and refined. Semantic headings, table headers/caption, form labeling, focus styles, textual legends, and non-color status labels provide basic accessible interpretation.
- **Constraint:** The frontend formats and visualizes API-certified values only. It does not recalculate financial totals, averages, shares, ranks, baselines, statuses, or thresholds; no AI/LLM was introduced.
- **Technical Validation:** Targeted ESLint and `npx tsc --noEmit` pass. The production Next.js build passes; the existing repository-wide Recharts SSR dimension warning remains non-blocking.
- **UI Polish (10.2.8-A):** The chart displays the latest six returned records while the table retains the complete returned history. Anomaly metadata reflows without overlap, long labels are protected, the Health TopNav marker follows the established color-dot pattern, and the Wealth Intelligence hub card uses a consistent icon.
- **Manual Validation:** Completed successfully for September/2026, another populated month, an empty certified month, chart/table windows, anomaly-card reflow, long labels, TopNav, hub icon, and browser console. No backend change was required.

#### 10.2.9 — Integration and Stabilization
**Status:** VALIDATED.
- **Objective:** Final code quality checks.
- **Integration audit:** Governed transactions flow through the certified query boundary, Decimal normalization, deterministic metrics/history/category/anomaly services, authenticated read-only API, typed frontend client, and analytical UI without responsibility leakage. Backend response models and frontend types match field by field.
- **Freshness:** Health endpoints query the current classified ledger on every request; the frontend uses `cache: "no-store"`. New governance classifications are reflected on the next request without snapshots, rebuild, reimport, or restart.
- **Frontend stabilization:** Rapid reference-month changes now use request sequencing so an older four-request batch cannot overwrite a newer month. History remains complete in the API/table and limited to the latest six returned records only in the chart.
- **Validation:** 47 Health tests pass. The general unit suite has 118 passes and only the two historical Investments mock/timeline failures. TypeScript, targeted Health lint, production build, authenticated real-data HTTP smoke, and OpenAPI route checks pass.
- **Known non-blockers:** ADR-014 Alembic FK mismatch, global mobile responsiveness debt, repository-wide lint debt, and the existing Recharts SSR dimension warning remain outside Financial Health stabilization.

#### 10.2.10 — Acceptance Completion and Final QA
**Status:** COMPLETED.
- **10.2.10-A — Financial Trend, Stability Readiness & Acceptance Contract Lock:** `VALIDATED`. The read-only ledger audit confirmed 1,420/1,420 transactions classified, `PENDING = 0`, and 17 continuous calendar months (`2025-05` through partial `2026-09`). ADR-018 locks global/category trend semantics, factual budget pressure, the Health/Planning boundary, and stability readiness. No code or data changed.
- **10.2.10-B — Deterministic Global & Category Trend Engine:** `VALIDATED`. Independent read-only SQLite plus Python `Decimal` reconciliation on 2026-09-15 matched all four Jul→Aug/2026 global facts and the complete 24-category union, including cross-year, insufficient-data, gap, zero, negative, invalid-input, and duplicate-input checks. `FinancialTrendService` consumes certified `MonthlyFinancialMetricsDTO` and `CategoryExpenseMonthDTO` collections without DB access. It exposes separate global/category summaries, resolves a requested current partial month to the previous closed month using an explicit caller-supplied current reference, requires the exact preceding calendar month, and returns valid empty `INSUFFICIENT_DATA` summaries rather than skipping gaps.
- **Global implementation:** income, expense, net cashflow, and savings-rate comparisons expose exact Decimal current/previous values, absolute and percentage deltas, and ADR-018 directions. Previous zero yields no percentage; an undefined savings rate yields metric-level `INSUFFICIENT_DATA` and no artificial zero.
- **Category implementation:** exact-label union with `INCREASED`, `DECREASED`, `UNCHANGED`, `NEW`, and `DISAPPEARED`; explicit zero remains presence. Target-present categories are ordered by current expense descending then label, followed by disappeared categories ordered by previous expense descending then label. This is deterministic presentation order, not a new financial ranking.
- **Validation:** 13 new tests cover the 22 required global/category/precision behaviors. The full Health suite passes (`60 passed`). Read-only production-query versus independent SQLite Decimal validation reconciled all four Jul→Aug metrics and all 24 categories in the union; Dec/2025→Jan/2026 and insufficient 2025-05 also passed. General baseline remains `118 passed, 2 failed`, exclusively the known Investments timeline mocks.
- **Stability:** `NOT IMPLEMENTED — CONTRACT PENDING`. No stability fact, variability calculation, or score was added.
- **10.2.10-C — Trend Exposure and Stability Decision:** `VALIDATED`. Authenticated `GET /api/v1/financial-health/trends?reference_month=YYYY-MM` exposes the already validated ADR-018 global and category facts using Decimal JSON strings/null. The router builds only certified history/category inputs, supplies the local current month at the API boundary, and delegates all trend arithmetic to `FinancialTrendService`. The Health UI fetches the endpoint in its existing race-protected batch. The UX polish consolidates temporal context, turns global/category trends into compact visual KPIs, and paginates the existing history array at 12 months per page with the latest records shown first. M-01 corrected the visual period direction to chronological `comparison_month → trend_target_month`. No API/UI layer recalculates financial facts.
- **Final manual QA:** completed. Functional browser validation and the independent release review found no blockers or HIGH findings; the verdict was `PASS WITH NON-BLOCKING NOTES` with LOW release risk.
- **Gate:** satisfied. Phase 10.2 is `COMPLETED` after explicit user sign-off and M-01 validation.

**Phase boundary:** Financial Health owns observed facts, realized surplus/deficit, comparisons, trends, distribution, and anomalies. Sustainable contribution capacity is deferred to Planning; investment capacity is deferred to Planning/Portfolio Intelligence; composite financial stability remains deferred until a deterministic contract is approved. These are planned boundaries, not Phase 10.2 failures. The root product specification is high-level vision, while ADR-018 is the executable trend contract.

---

### PHASE 10.3 — Planning & Projection

**Status:** `VALIDATED / CLOSED`. `10.3.0–10.3.6 = VALIDATED`; `10.3.7-A = DEFERRED — INSUFFICIENT CONTRACT / DATA`; `10.3.8-A = API CONTRACT LOCKED / PERSISTENCE DEFERRED`; `10.3.8-B–E = VALIDATED`; `10.3.8-F = AUTOMATED VALIDATION PASSED`; Swagger manual smoke is `DEFERRED BY USER`; `10.3.9–10.3.10 = VALIDATED`; `10.3.10A = CONTRACT LOCKED`; `10.3.10B1–B4 = VALIDATED`; `10.3.10B = VALIDATED / COMPLETE`; `10.3.11 = VALIDATED / STABILIZED`; `10.3.12 = VALIDATED / CLOSED`. ADR-024 governs the post-closure Planning UX refinement: `UX-B1–UX-B7 = VALIDATED`; POST-10.3 UX is `VALIDATED / CLOSED`. Planning now remains the reusable projection/solver authority under the locked Phase 10.4 FIRE contract.

**Entry Criteria:** 10.1 and 10.2 are complete, validated, merged, and available as certified inputs. Satisfied by PR #2 merge commit `b7ce8b8`.

**Responsibility:** Planning combines certified current facts, user-governed Goals, and explicit user assumptions to produce generic deterministic forward projections, future wealth, target dates, required contributions, scenario comparisons, inflation-aware nominal/real results, Goal timing facts, and other conditional Planning results. Projections are conditional outputs, never guaranteed returns.

**Out of Scope:** FIRE/retirement-specific target wealth, withdrawal rates, retirement income sustainability, asset selection, portfolio rebalancing, trades, market forecasts, recommendation engines, and LLM calculation. Phase 10.4 owns FIRE/retirement semantics; Phase 10.5 owns portfolio intelligence. A future LLM may explain certified Planning results but never calculate them.

#### Verified Reuse Baseline

| Existing Component | Reuse in Planning | Read-only? | Notes |
|---|---|---:|---|
| Goals model/repository/API | Target amount/date, current amount, planned contribution, type, status, priority | Yes | Persisted `Numeric` values are currently converted to `float` by Goal entity/repository/DTOs. Planning must establish a Decimal-safe boundary and must not execute opaque `assumptions_json` without a new contract. |
| `HealthFinancialQuery` | Certified classified monthly income/expense facts | Yes | Reuse through an application/read boundary, not router SQL duplication. |
| `HistoricalFinancialMetricsService` | Realized net cashflow and savings facts over supplied months | Yes | Historical realized surplus is context; it is not sustainable contribution capacity. |
| `FinancialTrendService` | Closed-month factual direction/context | Yes | Useful as context only; trends are not return or contribution forecasts. |
| Health categories/anomalies | Optional factual spending context | Yes | Not a default projection input and never a source of automatic advice. |
| `PortfolioSnapshotModel` | Candidate current investment wealth and monthly investment history | Yes | `patrimonio` is MyProfit investment-portfolio wealth, not proven consolidated net worth. Current Investments endpoints return dynamic dictionaries and convert values to `float`; Planning needs a typed Decimal read boundary if this source is approved. |
| `PositionSnapshotModel` + asset valuations | Reconciliation or scoped investment facts | Yes | Do not sum positions inside Planning when an approved portfolio total exists. Current value freshness and account scope must be contracted. |
| `IncomeEventModel` | Historical dividend context | Yes | Not guaranteed future income. Future-dated rows require explicit semantics before use. |
| Portfolio snapshot benchmarks | Historical CDI/IPCA/IBOV context | Yes | Historical external facts must not become future return/inflation assumptions automatically. |
| `MarketDataService` / yfinance | Current external quote context | Yes | External and cached; not a projection-rate authority. |
| Existing Goals/Health/Investments APIs | Contract reference for frontend integration | Yes | Backend Planning orchestration must reuse repositories/services, not call its own HTTP endpoints. |

#### Planning Data Lineage

```text
Certified investment wealth + certified Health facts + user-governed Goals
                              + explicit user assumptions
                                      ↓
                         Planning input/read boundary
                   (source, as-of date, scope, Decimal)
                                      ↓
                    Deterministic Planning engines
                                      ↓
                 Typed Planning results and provenance
                                      ↓
                           Authenticated API
                                      ↓
                         Read-only frontend UI
                                      ↓
                 Future LLM interpretation only
```

#### Locked Contract Summary

ADRs 019–023 are the detailed source of truth. The approved implementation constraints are:

1. **Typed inputs:** initial wealth declares exactly one origin (`GOAL_CURRENT_AMOUNT`, `INVESTMENT_PORTFOLIO_SNAPSHOT`, or `USER_PROVIDED_SCENARIO`) with scope/as-of/provenance; sources are never summed automatically. MyProfit `patrimonio` is investment wealth, not consolidated net worth.
2. **Decimal boundary:** 10.3.1 must bypass the existing Goal float path through read-only Decimal adapters. No projection math belongs in 10.3.1.
3. **Monthly math:** period zero is `as_of_date`; the next complete calendar month is period one; contributions use `END_OF_MONTH` timing.
4. **Rates:** explicit finite effective annual Decimal rates accept every value `> -1`, with no arbitrary positive cap. Monthly conversion is compound-equivalent, never annual/12.
5. **Nominal/real:** the approved matrix applies inflation exactly once when converting nominal return to real output. `REAL` return to `NOMINAL` output is unsupported initially. Goal integration must declare `target_value_basis`.
6. **Horizon and precision:** exactly one horizon selector; 1–1,200 full months; month-level target dates; 34-digit context; monthly rate with at least 18 decimal places; cent-scale `ROUND_HALF_EVEN` monetary recurrence.
7. **Solvers:** both reuse the Forward Projection Engine. Required contribution uses monotonic cent-based binary search and returns the smallest satisfying cent value.
8. **Scenarios:** archetypes are editable labels without hardcoded rates; historical data is never an automatic forecast; scenarios are transient first.
9. **Boundaries:** sustainable contribution capacity remains deferred in 10.3.7; Retirement/FIRE is Phase 10.4; Portfolio Intelligence is Phase 10.5.

#### Microprocess Roadmap

| ID | Name | Objective | Depends On | Produces Code? |
|---|---|---|---|---:|
| 10.3.0 | Planning Contract & Data Audit | **VALIDATED.** Domain/data audit completed and contracts locked by ADRs 019–022. No engine. | 10.1, 10.2 | No |
| 10.3.1 | Planning Read Foundation | **VALIDATED.** Immutable typed facts; Decimal-safe owned Goal reads; explicit-account latest portfolio snapshot reads; certified Health query/service reuse; typed source/scope/as-of/provenance; no automatic source selection or aggregation. No projection math. | 10.3.0 | Yes |
| 10.3.2 | Projection Assumptions Boundary | **VALIDATED.** Immutable typed assumptions enforce Decimal-only contribution/rates, the nominal/real matrix, explicit constants, and one calendar-month horizon source. Independent validation confirmed strict boundaries without rate conversion, Fisher calculation, or projection math. | 10.3.0, 10.3.1 | Yes |
| 10.3.3 | Deterministic Forward Projection Engine | **VALIDATED.** Pure immutable Decimal engine with magnitude-derived adaptive local precision, effective annual → monthly equivalent conversion, one-time Fisher when applicable, `END_OF_MONTH` contributions, cent-scale monthly `ROUND_HALF_EVEN`, month-end timeline, provenance, and exact cumulative totals. Independent V2 revalidation matched an 800-digit oracle across extreme and cross-mode cases and proved both sides of the former precision bug are regression-protected. No solver or Goal coupling. | 10.3.2 | Yes |
| 10.3.4 | Target & Required Contribution Solvers | **VALIDATED.** `10.3.4-A = VALIDATED`: strict target input, period-zero semantics, first crossing, conservative `UNREACHABLE`, output-basis neutrality, provenance, immutability, and Decimal magnitude. `10.3.4-B = VALIDATED`: independent cent-grid and 500-digit oracles proved template-contribution independence, monotonicity including negative `ROUND_HALF_EVEN` ties and near-`-1`, the constructive target upper bound, logarithmic integer-cent search, and exact `C`/`C - 0.01` minimality without sustainability semantics. | 10.3.3 | Yes |
| 10.3.5 | Goal Planning Integration | **VALIDATED** (TSK-10.3.5-V3). Final independent validation confirmed ACTIVE-only positive eligibility, applicability before target basis/output, Goal-current-amount provenance, and deadline validation, zero solver calls for non-projectable Goals, strict ACTIVE validation, and separation between lifecycle `ACHIEVED` and mathematical `ALREADY_ACHIEVED`. 63 tests. | 10.3.1, 10.3.3, 10.3.4 | Yes |
| 10.3.6-A | Scenario Comparison Contract & Architecture Lock | **CONTRACT LOCKED.** Explicit unique scenario/reference IDs; BASE is not automatic reference; minimum two ordered scenarios; shared as-of/resolved horizon/output mode/timing; optional shared target; certified engine reuse; exact delta/month semantics; atomic prevalidation; transient, non-advisory output. | 10.3.3, 10.3.4, 10.3.5 | No |
| 10.3.6-B | Scenario Comparison Engine Implementation | **VALIDATED.** Independent contract/code/oracle validation confirmed immutable pure-domain comparison over `ForwardProjectionEngine` and `TargetAchievementSolver`, explicit references, atomic comparability validation, optional shared target, exact Decimal deltas, certified-result preservation, and no second financial math, persistence, Goal auto-integration, Required Contribution automation, ranking, or advice. Focused suite: `37 passed`; all Planning/Goals/Health regressions passed; general unit: `403 passed, 2 historical Investments/MagicMock failures`. | 10.3.6-A | Yes |
| 10.3.7-A | Sustainable Contribution Capacity Contract Decision | **DEFERRED — INSUFFICIENT CONTRACT / DATA.** Certified Health provides realized history, not recurring forward affordability. No approved window, minimum history, partial-month, deficit, anomaly/outlier, statistic, negative-result, currency, or missing/zero policy supports the word `sustainable`. No formula or implementation was created. | 10.3.0, validated Health facts | No; implementation remains gated |
| 10.3.8-A | Planning API & Scenario Persistence Contract Audit | **API CONTRACT LOCKED / PERSISTENCE DEFERRED — TRANSIENT API FIRST.** Five authenticated capability endpoints are locked under `/api/v1/planning`; request facts cannot impersonate certified sources; Goal ownership is enforced server-side; portfolio API sourcing is deferred because snapshot accounts lack user ownership; JSON money/rates are strings; persistence lacks lifecycle/versioning/provenance/staleness contracts. | 10.3.3–10.3.6; 10.3.7-A decision | No |
| 10.3.8-B | Planning API Foundation | **VALIDATED.** Independent review confirmed the empty registered `/planning` router, existing-JWT and synchronous-reader dependency annotations, real-JSON strict Decimal strings, secure selectors, pure builders/mappers, local error translation, and OpenAPI/startup safety. No financial endpoint, engine call, persistence, or portfolio source was added. | 10.3.8-A | Yes |
| 10.3.8-C | Generic Planning Calculation Endpoints | **VALIDATED.** Independent HTTP validation confirmed exactly three authenticated transient routes, strict Decimal-string request/response fidelity, server-owned Goal-current-amount resolution and 404 non-enumeration, exact engine delegation, domain-status preservation, local errors, OpenAPI scope, and no financial recomputation, write, persistence, or out-of-scope endpoint. Focused suite: `25 passed`; general unit: `465 passed, 2 historical Investments/MagicMock failures`. | 10.3.8-B | Yes |
| 10.3.8-D | Goal Planning Endpoint | **VALIDATED.** Final independent validation proved the pure preflight and evaluate path share one lifecycle/type authority across all real status/type pairs. Non-projectable Goals do not consume selected Goal current amount; ACTIVE eligible Goals still return `422` when that fact is required and absent. No dummy wealth, DB access in domain, or router eligibility duplication. Focused suite: `39 passed`; Goal Planning domain: `101`; general unit: `546 passed, 2 historical Investments/MagicMock failures`. | 10.3.8-B, 10.3.8-C | Yes |
| 10.3.8-E | Scenario Comparison Endpoint | **VALIDATED.** Independent HTTP/domain/OpenAPI validation confirmed explicit scenario/reference IDs, input-order preservation, metadata-only archetypes, server-owned Goal resolution, atomic source failure, resolved-horizon equivalence, ReturnType variation, target-pair strictness, one Comparison engine call, certified delta mapping, and no ranking/recommendation/persistence/portfolio source. Focused HTTP suite: `42 passed`; Planning domain regressions: `323 passed`; Goals `65`; Health `68`; general `585 passed, 2 historical Investments/MagicMock failures`. | 10.3.8-B, 10.3.8-C | Yes |
| 10.3.8-F | API Integration & Independent Validation | **AUTOMATED VALIDATION PASSED.** Cross-endpoint validation confirms exact authenticated OpenAPI route set, strict Decimal/source consistency, Goal ownership, read-only dependency boundaries, D/E regressions, deterministic 1,200-month serialization, and no persistence/advice/math duplication. Swagger Authorize manual smoke is deferred by user. | 10.3.8-C–10.3.8-E | Validation/fixes only |
| 10.3.9 | Planning Frontend Foundation | **VALIDATED.** Manual smoke passed for Nominal→Nominal, Real→Real, Nominal→Real, and unavailable Real→Nominal. | 10.3.8 | Yes |
| 10.3.10 | Planning Analytical UI | **VALIDATED.** Five certified capabilities share string-only assumptions/source inputs; certified results and chart-only period visualizations are displayed without browser financial calculation or persistence. Technical and manual validation passed; broader visual/UX refinements were deferred by the user. | 10.3.9 | Yes |
| 10.3.10A | Investment Portfolio Source Contract & Ownership Audit | **CONTRACT LOCKED.** ADR-023 formalizes guarded single-tenant ownership, one canonical MyProfit scope, source-only request shape, no-look-ahead as-of selection, Decimal/BRL/provenance boundaries, all-five-endpoint coverage, and no migration for this constrained mode. | 10.3.10 | No |
| 10.3.10B1 | Investment Portfolio Source Resolver & Reader Foundation | **VALIDATED.** Internal read-only ADR-023 resolver validates the exact one-user tenant invariant, semantic UUID ownership, complete MyProfit scope/run provenance, deterministic zero/one/many outcomes, strict `YYYY-MM` buckets, and latest-eligible-as-of Decimal fact construction without a fabricated `observed_at`. No public selector, router, frontend, engine, migration, or persistence was added. | 10.3.10A | Yes |
| 10.3.10B2 | Planning API Portfolio Source Integration | **VALIDATED.** The strict source-only public selector is wired through Projection, Target Achievement, Required Contribution, Goal Planning after domain preflight, and Scenario Comparison before its atomic engine call. B1 remains the only portfolio resolver; source errors are safe `422`; no frontend, migration, schema, engine, or write path was added. | 10.3.10B1 | Yes |
| 10.3.10B3 | Planning Frontend Portfolio Source Integration | **VALIDATED.** The shared Planning UI sends source-only portfolio requests and renders certified amount/month/provenance without preview, account selection, client-certified facts, or UI financial math. User smoke passed for all five capabilities. | 10.3.10B2 | Yes |
| 10.3.10B4 | Planning Portfolio Source Independent Validation | **VALIDATED.** Adversarial end-to-end validation confirmed ownership, temporal, Decimal, trust, read-only, API, frontend, and documentation gates. Macro `10.3.10B = VALIDATED / COMPLETE`. | 10.3.10B3 | No |
| 10.3.11 | Integration & Stabilization | **VALIDATED / STABILIZED.** Five APIs/capabilities, all approved sources, Decimal, provenance, auth, source switching, status/error/loading states, static boundaries, and regressions reconciled without a new Planning contract or production fix. | 10.3.5–10.3.10B | Yes, fixes only |
| 10.3.12 | Manual Validation & Phase Closure | **VALIDATED / CLOSED.** Consolidated accepted manual evidence with proportional final backend/frontend/OpenAPI/static checks; no production fix, feature, or contract change required. Do not start 10.4 automatically. | 10.3.11 | Documentation/validation only |

#### 10.3.10B Locked Implementation Order

A. **Schema/migration:** no migration in the ADR-023 single-tenant mode; verify the locked invariant at runtime rather than introducing a partial ownership schema.
B. **Reader/resolver:** add an ownership-aware application resolver plus an as-of-aware, read-only Decimal portfolio reader.
C. **Domain/API selector:** expose only the portfolio source discriminant; reuse the existing source, scope, fact, and public provenance contracts.
D. **Endpoint integration:** wire the selector into Projection, Target Achievement, Required Contribution, Goal Planning after applicability preflight, and atomically into Scenario Comparison.
E. **Tests:** execute the ADR-023 ownership, cardinality, temporal, Decimal, provenance, endpoint, atomicity, and existing-source regression matrix.
F. **Frontend source selector:** add the explicit portfolio option to existing Planning contracts and controls without accepting or calculating an amount in the browser.
G. **Focused UI integration:** display only the returned certified amount and provenance dates; do not add a preview endpoint or broader UX redesign.
H. **Independent validation:** adversarially validate the complete boundary before advancing to 10.3.11.

#### Acceptance Question Ownership

| User Question | Owner | Required Engine | Microtask |
|---|---|---|---|
| Quanto terei em 5, 10 e 20 anos? | Planning | Forward projection | 10.3.3 |
| Quando atinjo R$ 1 milhão? | Planning | Target-date solver | 10.3.4 |
| Quanto preciso investir por mês para atingir minha meta? | Planning | Required-contribution solver | 10.3.4 generic capability; explicit invocation only, not a 10.3.5 timing side effect |
| Se aumentar meu aporte em R$ 500, o que muda? | Planning | Scenario comparison | 10.3.6 |
| Minha meta está no caminho certo? | Planning + Goals | Goal integration over projection/solver facts | 10.3.5 |
| Quanto posso aportar de forma sustentável? | Planning, contract-gated | Sustainable capacity engine only if approved | 10.3.7 |
| Quanto preciso para viver de renda? | Phase 10.4 FIRE | FIRE target/withdrawal-income contract | 10.4, not 10.3 |

#### Test Strategy Gate

- Known-output unit tests for zero contribution/return, positive return, supported negative return, zero initial wealth, target already achieved, impossible/invalid targets, cross-year and long horizons.
- Exact Decimal, rate-conversion, timing, quantization, solver-tolerance, deterministic-repeatability, scenario-equality, and scenario-delta tests.
- Missing/stale source facts, account scope, provenance, Goal eligibility/integration, auth/user isolation, JSON string/null serialization, and transient/persisted scenario lifecycle tests as applicable.
- Independent spreadsheet or separate Decimal oracle validation for projection and inverse-solver cases; the production engine cannot be its own oracle.
- Frontend contract/type/build/lint validation plus proof that the browser does not recalculate projections.

**Execution Gate:** Phase 10.3 is `VALIDATED / CLOSED`. 10.3.7-A remains `DEFERRED — INSUFFICIENT CONTRACT / DATA`; `10.3.8-F = AUTOMATED VALIDATION PASSED` and Swagger Authorize manual smoke remains `DEFERRED BY USER`; `10.3.10A = CONTRACT LOCKED`; macro `10.3.10B = VALIDATED / COMPLETE`; `10.3.11 = VALIDATED / STABILIZED`; `10.3.12 = VALIDATED / CLOSED`. Persistence remains prohibited until a separate owner/lifecycle/versioning/provenance/staleness contract is approved. ADR-024 governs the separate UX-B1–UX-B7 implementation sequence.

---

### PHASE 10.4 — Retirement & Financial Independence (FIRE)

**Entry Criteria:** 10.3 COMPLETE

**Status:** `VALIDATED / CLOSED`

| Microtask | Scope | Status |
|---|---|---|
| 10.4-A | FIRE contract and source-of-truth audit | AUDIT COMPLETE |
| 10.4-B | FIRE contract lock and ADR-025 | CONTRACT LOCKED |
| 10.4-C | Implementation decomposition | IMPLEMENTATION PLAN COMPLETE |
| 10.4-D1 | FIRE Domain Core | IMPLEMENTED / VALIDATED — pure Decimal summary core; 27 focused tests passed |
| 10.4-D2 | FIRE Application Orchestration | IMPLEMENTED / VALIDATED — one wealth resolution, canonical target handoff, REAL Planning composition, provenance continuity |
| 10.4-D3 | FIRE API | IMPLEMENTED / VALIDATED — authenticated discriminated endpoint, strict Decimal strings, safe mapping/OpenAPI |
| 10.4-D4 | FIRE Frontend Foundation | IMPLEMENTED / VALIDATED — typed client, strict builders, pt-BR form inputs, mode disclosure, minimal entry points |
| 10.4-D5 | FIRE Results & UX | IMPLEMENTED / VALIDATED — target-first presentation, provenance, living result states, accessibility, and string-safe rendering |
| 10.4-D6 | Integration & Stabilization | VALIDATED / STABILIZED — consolidated backend/frontend, OpenAPI, authority, read-only, and regression evidence |
| 10.4-D7 | Independent Validation & Closure | VALIDATED / CLOSED — fresh-context contract, implementation, oracle, regression, OpenAPI, frontend, and boundary review passed |

**Authority:** ADR-025 and `FIRE_CONTRACT.md`.

**Locked MVP boundary:** FIRE is a thin deterministic orchestration layer over Planning. It constructs a real FIRE target from explicit monthly retirement spending and an explicit assumed annual withdrawal rate, reports summary progress and conditional withdrawal capacity, and delegates projected date and required contribution to the existing Planning solvers. It accepts exactly one of the certified portfolio selector or a user-provided Planning wealth scenario. Investment wealth is not net worth.

The one future authenticated endpoint has three contracted modes: `SUMMARY`, `PROJECTED_DATE`, and `REQUIRED_CONTRIBUTION`. Output is real; return input may be real, or nominal with explicit inflation and one Planning-owned Fisher conversion. Health inference, dividends, external income, Goal linkage, persistence, taxes, longevity, Monte Carlo, FIRE variants, scenario comparison, and portfolio advice are outside the MVP.

`FIRE_IMPLEMENTATION_PLAN.md` remains the decomposition authority for D1–D7. `10.4-D1` through `10.4-D5` are implemented and validated; D6 is validated/stabilized; D7 independently validated and closed the phase without reopening locked semantics. Phase 10.5-A subsequently completed its audit; 10.5-B is paused by the Wealth OS realignment gate.

---

### PHASE 10.5 — Portfolio Intelligence

**Entry Criteria:** 10.4 COMPLETE, existing Investments stable

**Status:** `10.5-A AUDIT COMPLETE / USER DECISIONS RESOLVED; 10.5-B PAUSED / PENDING WEALTH OS REALIGNMENT`

| Microtask | Scope | Status |
|---|---|---|
| 10.5-A | Portfolio Intelligence contract and source-of-truth audit | AUDIT COMPLETE / USER DECISIONS RESOLVED |
| 10.5-B | Portfolio Intelligence contract lock | PAUSED / PENDING WEALTH OS REALIGNMENT |

**Approved boundary only (ADR-022):** Future allocation, concentration, diversification, attribution, rebalance analysis, portfolio quality, and asset-level intelligence. Planning does not select assets, recommend investments, or infer future returns from portfolio composition/history.

The 10.5-A evidence is preserved in `PORTFOLIO_INTELLIGENCE_CONTRACT_AUDIT.md`. It found a certified aggregate monthly investment-wealth fact, but no currently reconciled position-valuation authority and no locally certified portfolio-performance engine. No Portfolio Intelligence implementation is authorized before 10.5-B locks the source, temporal, precision, ownership, and MVP metric contracts. Existing `/wealth` remains unchanged by 10.5-A.

**Tests:** To be locked in 10.5-B; no attribution or performance test contract is accepted by 10.5-A.

---

### PHASE 10.6 — Rebalancing & Watchlist

**Entry Criteria:** 10.5 COMPLETE

**Scope:**
- TargetAllocation model (user defines % per asset class)
- Rebalancing engine (deviation calculation)
- Rebalancing UI (target editor + deviation table)
- Watchlist model + CRUD endpoints
- Watchlist frontend page
- Basic threshold alerts (not push notifications — display in UI only)

---

### PHASE 10.7 — External Market Intelligence

**Entry Criteria:** 10.5 COMPLETE, bcb and news research validated

**Scope:**
- BCBAdapter: CDI, SELIC, IPCA from BCB/SGS API
- NewsService: Google News RSS retrieval + sanitization
- brFinance adapter (isolated): CVM fundamentals for BR stocks
- Technical indicators service: RSI, SMA, EMA from yfinance history
- Market Radar frontend page
- News & Events frontend page
- All external data labeled with timestamps and source

**Dependency additions:** python-bcb, feedparser (or requests+lxml), pandas-ta
**Tests:** BCB integration tests (mock HTTP), news sanitization tests (injection patterns)

---

### PHASE 10.8 — LLM Provider Foundation

**Entry Criteria:** 10.7 COMPLETE, Ollama installed on host

**Scope:**
- LLMProvider Protocol + OllamaProvider + GeminiProvider + OpenAIProvider
- LLMProviderFactory (reads AI_PROVIDER env var)
- Structured output with Pydantic schema enforcement
- InsightResponse model + validation pipeline
- Prompt injection sanitization utility
- ai_insights DB table (new migration)
- Fallback chain: Ollama → Gemini (if local unavailable)
- Observability: ai_runs integration with new provider

**Environment variables added (to .env.example):**
- AI_PROVIDER, AI_MODEL, AI_OLLAMA_BASE_URL, AI_TEMPERATURE, AI_MAX_TOKENS, AI_TIMEOUT_SECONDS, AI_FALLBACK_PROVIDER

**Tests:** Unit tests for each provider (mocked HTTP), structured output validation tests, prompt injection tests

---

### PHASE 10.9 — Wealth AI Briefing

**Entry Criteria:** 10.8 COMPLETE, 10.4 COMPLETE, 10.5 COMPLETE

**Scope:**
- WealthContextBuilder: aggregates portfolio, cashflow, goals, market, news into structured context
- BriefingService: DAILY, WEEKLY, PORTFOLIO, GOAL, EXPENSE insight generation
- APScheduler jobs: daily briefing at 7AM (configurable)
- Wealth AI frontend page: briefing display, historical list, data freshness indicators
- All AI content labeled with violet accent + generated_at timestamp

**Tests:** Context builder unit tests, briefing validation tests (schema), scheduling tests, prompt injection defense tests

---

### PHASE 10.10 — Advanced Orchestration [CONDITIONAL]

**Entry Criteria:** 10.9 COMPLETE + demonstrated quality gap
**Status:** Only start this phase if single-LLM briefings are demonstrably insufficient.

If started:
- Evaluate sequential agent approach for specific insight types
- Document quality delta vs single LLM
- No external agent framework (custom orchestration only)

---

### PHASE 10.11 — Docker & Operations

**Entry Criteria:** All backend phases stable

**Scope:**
- Dockerfile for backend
- Dockerfile for frontend (Next.js production build)
- docker-compose.yml (backend + frontend + optional services)
- Environment variable documentation
- Startup guide for `docker compose up`
- CORS configuration for production
- Ollama native setup guide

---

### PHASE 10.12 — Global UX / Visual Polish

**Entry Criteria:** All functional phases complete

**Scope:**
- Google Fonts integration (Inter or Plus Jakarta Sans)
- Expanded color system
- Typography scale standardization
- Consistent card hierarchy
- Animation/transition review
- Mobile responsiveness audit
- Accessibility audit (aria labels, keyboard navigation)
- Visual consistency pass across all pages (existing + new)

---

## Risk Register

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|-----------|
| position_snapshots schema conflict | HIGH | HIGH | Must verify and fix BEFORE 10.1 migration |
| Ollama model doesn't fit in 8GB VRAM | MEDIUM | MEDIUM | Test before committing, use quantized models |
| yfinance rate limiting at scale | MEDIUM | LOW | Persistent cache in future |
| brFinance maintenance/reliability | MEDIUM | LOW | Wrap in adapter, fallback to yfinance.info |
| BCB API changes | LOW | MEDIUM | Version API calls, document series IDs |
| Google News RSS access removed | MEDIUM | LOW | Have alternate news source |
| requirements.txt incomplete | HIGH | MEDIUM | Fix immediately (P2) |
| GoalModel missing fields | HIGH | HIGH | Phase 10.1 migration |
