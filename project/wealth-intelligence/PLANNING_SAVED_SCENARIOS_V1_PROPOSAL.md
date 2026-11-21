# Planning — Cenários salvos V1

**PLANNING — CENÁRIOS SALVOS V1 — IMPLEMENTADA / VALIDADA / ACEITA PELO PROPRIETÁRIO EM 21/11/2026.**

Em 21/11/2026, o proprietário aprovou expressamente, com D1–D4, o contrato
da proposta registrada em `581ba84a6f32a1b187feb06b658db1d55480e5d9`.
A repriorização inicial abrangeu apenas o contrato. Em autorização
expressa posterior de 21/11/2026, o proprietário liberou a implementação
delimitada. A decisão
original da ADR-021 e de 10.3.8-A,
`PERSISTENCE DEFERRED — TRANSIENT API FIRST`, fica preservada no histórico.
O aceite prevê um recurso separado de persistência futura. As APIs de
cálculo continuam transitórias e o contrato de UX vigente conserva seu
escopo. [ADR-021 e 10.3.8-A](DECISION_LOG.md#adr-021-planning-scenario-semantics-and-lifecycle)
 · [Planning UX §23](PLANNING_UX_CONTRACT.md#23-persistence).

## 1. Escopo e contrato executável

Em **Planning → Simular**, o usuário salva expressamente um conjunto completo
de premissas de projeção com patrimônio inicial declarado. Em outra sessão
autenticada, lista seus cenários, seleciona um e carrega as premissas em um
formulário editável. O salvamento pode ocorrer antes de qualquer cálculo.
Calcular continua sendo uma ação distinta, via `POST /api/v1/planning/projection`.

O contrato parte de `ProjectionAssumptionsRequestDTO`,
`UserProvidedInitialWealthRequestDTO` e da validação de domínio em
`ProjectionAssumptions`. O backend reconstruirá o seletor declarado e
validará as premissas com as regras existentes antes de salvar e ao retomar,
sem invocar o Engine para validar uma gravação. Os limites de patrimônio
inicial já verificados pelo Engine devem ser reutilizados na fronteira de
validação, com uma regra compartilhada ou reconciliada antes da implementação.
O salvamento valida entradas. Um resultado só existe depois da execução.
[DTOs](../../backend/application/dtos/planning_dto.py)
 · [Premissas](../../backend/domains/planning/assumptions.py)
 · [Validação patrimonial](../../backend/domains/planning/projection.py)
 · [API de projeção](../../backend/api/routers/planning.py).

## 2. Dados, semântica financeira e fontes

- **Identidade e estado.** O servidor atribui UUID estável, `owner_id` da
  identidade autenticada, `contract_version = 1`, `revision` iniciada em 1
  e datas UTC de criação e atualização. Nome obrigatório após retirar
  espaços nas extremidades. Limite de 120 caracteres, com repetição
  permitida. Nome é rótulo editável. Lista ordenada por atualização mais
  recente, com UUID como desempate. Não há categorias nem estados de
  rascunho persistido, arquivado ou ativo.
- **Premissas.** Um seletor `USER_PROVIDED_SCENARIO` com `amount` e
  `observed_at`, mais `as_of_date`, `horizon_months`,
  `scenario_monthly_contribution`, `expected_return_rate`, `return_type`,
  `output_mode` e `inflation_rate` quando aplicável. O tipo de operação
  é implícito no recurso de projeção. Unidade monetária fixa BRL,
  `EFFECTIVE_ANNUAL` e `END_OF_MONTH` são constantes da versão e podem
  ser reemitidas na API para repor a forma canônica. O formulário atual
  aceita horizonte em meses, então a V1 restringe o salvamento a esse
  seletor. A API de cálculo preserva sua opção `target_date`. [Formulário](../../frontend/src/app/wealth-intelligence/planning/components/planningForm.ts).
- **Validação financeira.** Valores monetários BRL são Decimal finito,
  não negativo, com até duas casas, incluindo zero. Taxas são frações
  anuais Decimais finitas maiores que `-1`. Recomenda-se armazenar e
  serializar valores como strings decimais exatas, sem float, novo teto
  de taxa ou arredondamento no salvamento.
  Frações de centavo são rejeitadas. Mantêm-se nominal→nominal ou
  real→real sem inflação e nominal→real com inflação explícita. Real→nominal
  permanece inválido. A conversão e o arredondamento das saídas continuam
  no Engine conforme a ADR-020. [ADR-020](DECISION_LOG.md#adr-020-planning-mathematical-contract).
- **Tempo.** `as_of_date` é data ISO de período zero, inclusive no
  passado. O primeiro ciclo é o próximo mês civil completo e o horizonte
  continua em 1–1.200 meses. Se o usuário aceitar o preenchimento
  inicialmente vazio, o salvamento resolve data-base e instante declarado
  pelos adaptadores vigentes uma única vez e apresenta os valores efetivos.
  `observed_at` é o instante declarado para a hipótese patrimonial,
  distinto de `as_of_date` e dos timestamps de escrita. Guardar de forma
  que a retomada preserve o mesmo instante, mesmo quando a sessão seguinte
  usa outro fuso. Datas e valores restaurados que não façam ida e volta
  exata pelo formulário devem ser bloqueados como incompatíveis. Alterar
  a base ou o horizonte exige edição explícita. Preservar o passado na
  retomada e avisar da data-base salva, inclusive se todo o horizonte
  estiver no passado.
- **Proveniência.** O servidor classifica o patrimônio e os demais
  parâmetros financeiros do cenário como `ASSUMPTION` escolhida pelo
  usuário. O patrimônio permanece declarado, sem se tornar saldo atual,
  observação de fonte externa ou fato patrimonial certificado. O servidor
  constrói a proveniência da hipótese pela fronteira vigente de Planning.
  A V1 conserva a hipótese independente de Goals, conta MyProfit, ledger
  ou fonte viva.
  O usuário pode confirmar expressamente uma hipótese numérica que adotou
  de um contexto já permitido no formulário, dentro da origem patrimonial
  declarada. Isso conserva a natureza hipotética. A proveniência numérica
  de uma mera cópia nunca deve ser exibida como digitação manual verificada,
  como observação verificada ou como vínculo sincronizado. [Autoridade e origem](DATA_AND_SOURCE_OF_TRUTH.md#planning-api-source-boundary-tsk-1038-a).
- **Referências externas (D4).** A Selic consultada e adotada pelo usuário
  torna-se hipótese fixa do cenário. Guardar a premissa aceita e a sua
  classificação, sem guardar observação, versão, competência, frescor ou
  certificado de Selic/IPCA. O fluxo Selic atual entrega ao formulário
  a taxa adotada, sem gravar uma linhagem certificada na premissa. Se houve
  adoção conhecida nesta sessão, informar antes de salvar que será fixa
  como hipótese e sem vínculo histórico persistido. Na retomada, o rótulo
  geral é “Hipótese salva”, sem inferir origem manual ou Selic vigente.
  Retomar preserva Selic adotada, retorno, inflação, data-base e horizonte
  e não consulta nem atualiza Selic ou IPCA automaticamente.
  As consultas continuam independentes. Uma nova consulta é explícita e
  explica o frescor da observação retornada. Adotar outra Selic exige
  ação explícita e usa as regras vigentes de elegibilidade. IPCA continua
  informativo. Qualquer alteração da hipótese persistida exige novo
  salvamento. [Selic, IPCA e nomenclatura](PLANNING_UX_CONTRACT.md)
  · [Integração no formulário](../../frontend/src/app/wealth-intelligence/planning/components/ProjectionCapability.tsx).

Não compõem o registro timeline, deltas, resultados anteriores, referências
de explicação, snapshots de patrimônio, metadados de execução ou dados de
outros contextos. O modelo é um registro próprio da aplicação com
persistência no backend. `goals.assumptions_json`, `localStorage` e
`sessionStorage` ficam fora desse caminho.

## 3. Titularidade, ciclo de vida e concorrência

Todas as operações reutilizam a autenticação de Planning com
`get_current_user`. Criação deriva o proprietário da identidade verificada.
Lista filtra por proprietário. A leitura, atualização e exclusão localizam
simultaneamente o titular e o UUID. A identidade do titular é imutável e
fica fora do payload de entrada. A API rejeita propriedades extras, fontes
vedadas, formato inválido, payload parcial e valores incompatíveis. ID
inexistente, excluído e pertencente a outra identidade recebem o mesmo
`404`. Não há via de compartilhamento ou exceção por ser instalação
mono-usuário. [Fronteira de autenticação](../../backend/api/dependencies/planning.py)
 · [Precedente de titularidade em Goals](PLANNING_GOAL_CONTEXT_READ_MODEL_PROPOSAL.md#3-authentication-ownership-and-errors).

- **Criar, consultar e retomar.** O cenário é salvo atomicamente após
  validação. Abrir o detalhe para retomar é uma leitura. O cliente só
  aplica as premissas no formulário depois de receber o conjunto inteiro
  compatível. Versão desconhecida ou premissa que deixou de ser aceita
  deixam o item visível pela sua identificação e permitem exclusão pelo
  titular. A retomada informa incompatibilidade e preserva os dados em
  edição. Migração de versão exige contrato próprio e descarta coerção
  silenciosa ou perda parcial.
- **Atualizar e renomear (D3).** A mesma operação substitui o conjunto
  explícito ou muda o nome, sempre com `expected_revision`. Comparar e
  gravar na mesma transação. Cada alteração confirmada incrementa a
  revisão. Revisão antiga retorna `409` sem alteração. O cliente explica
  que o cenário mudou desde a última leitura, preserva o rascunho e exige
  nova leitura e decisão consciente antes de reaplicar. Não há merge
  automático. A revisão do recurso é independente da versão de contrato.
- **Excluir (D1).** A exclusão individual é definitiva na V1 e exige
  confirmação explícita do titular e revisão esperada atual. A verificação
  da revisão e a remoção ocorrem na mesma transação. A V1 dispensa
  arquivamento, lixeira, restauração de cenário e expiração automática.
  Cenário inexistente, excluído ou de outro titular recebe o mesmo `404`.
- **Ciclo de vida da conta (D1).** Encerramento de sessão e desativação
  de conta preservam os cenários. A exclusão definitiva da identidade
  deverá abranger seus cenários e registros auxiliares conforme a
  política governada de eliminação de dados associados. A revisão
  da fronteira de identidade não encontrou fluxo de exclusão definitiva
  de conta. Integrar essa eliminação é obrigação futura do fluxo
  governado de exclusão de identidade. A V1 fica sem mecanismo de
  exclusão de contas. [Autenticação vigente](../../backend/api/dependencies/auth.py).
- **Retenção e auditoria.** A exclusão remove as premissas da base ativa.
  A trilha de auditoria, as fontes e os backups seguem suas regras
  próprias. A retenção-alvo P4 de 24 meses civis pertence ao sink de
  auditoria de IA, sem extensão às premissas. A revisão não identificou
  conflito com a exclusão individual de cenário. A regra de eliminação
  da identidade deverá respeitar a retenção aplicável a backups e
  evidências de auditoria. [Retenção P4](AI_AND_LLM.md#r4-f--p4--retenção-e-admissão-de-escritas--2026-11-16).

**Estratégia de versão aprovada (D3).** A atualização direta com revisão
otimista guarda um único conteúdo atual. Tem baixo volume e fornece autoria,
timestamps e detecção de concorrência, sem recuperar versões sobrescritas.
Revisões imutáveis permitem auditoria de conteúdo e recuperação, ao custo
de duplicação, retenção e política de eliminação. Um híbrido de conteúdo
atual com histórico limitado facilita desfazer alterações recentes, mas
adiciona regras de corte e restauração. Os contratos vigentes não exigem
histórico financeiro para a V1.

## 4. API de cenários salvos

Base `/api/v1/planning/saved-scenarios`, separada de cálculo
e de `/scenarios/compare`. Payload completo de gravação é
`name` e `projection` (subconjunto declarado de `ProjectionRequestDTO`).
Resumo inclui `id`, nome, revisão, versão e timestamps. O detalhe também
inclui as premissas canônicas. Respostas com cenários são privadas e sem
cache compartilhado. Nenhum endpoint recebe resultado certificado.

- **POST na coleção (D2).** Cada intenção de criar usa uma
  `Idempotency-Key` explícita, opaca e única por proprietário
  autenticado e operação de criação. A primeira criação válida grava
  atomicamente cenário e comprovante mínimo de criação e retorna
  `201`. O comprovante identifica o cenário, a revisão inicial e o
  instante de criação. A janela de 24 horas começa no primeiro commit
  bem-sucedido e não se renova com reenvios.
- **Equivalência da criação (D2).** Comparar o payload completo validado
  em forma canônica, incluindo nome aparado, moeda e valores Decimal
  exatos, enums, opção de inflação ausente ou nula quando inaplicável,
  data-base, instante equivalente e horizonte. Ordenação de chaves JSON
  e zeros decimais não significativos após validação não alteram a
  equivalência. Campos inválidos, frações de centavo e fontes vedadas
  são recusados antes da normalização. Data-base e instante efetivos são
  fixados na primeira intenção e repetidos no reenvio.
- **Reenvio (D2).** Dentro das 24 horas, mesma chave e mesmo payload
  canônico retornam `200` com o comprovante da criação original,
  inclusive se o cenário foi editado. O cliente usa GET para o conteúdo
  atual. Mesma chave com payload diferente retorna `409`. Uma nova
  chave permite nova criação com o mesmo nome e as mesmas premissas.
  Se a criação original foi excluída, o reenvio equivalente retorna o
  mesmo `404` de cenário ausente e não recria o cenário.
- **Retenção do comprovante (D2).** Manter somente escopo da operação,
  proprietário, chave, identificador, revisão inicial, instante de
  criação, prazo e o
  comparador autenticado do payload original. A implementação usa
  HMAC com chave derivada da configuração de autenticação e segregada
  por finalidade, sem guardar cópia das premissas ou depender do P5.
  Em rotação da raiz de autenticação, comprovante antigo cujo HMAC
  não puder ser verificado recebe conflito, sem criar outra linha.
  O comparador permanece válido durante
  a janela mesmo após edição ou exclusão individual. Expirado o prazo,
  o comprovante perde efeito e é eliminado na próxima criação bem-sucedida.
  A chave anterior
  deixa de proteger contra duplicação. O cliente consulta o estado em
  caso de dúvida e só usa nova chave por nova intenção explícita.
- **GET na coleção.** `200` com resumos próprios ordenados. Lista vazia
  retorna lista vazia. **GET por ID** retorna `200` com detalhe para
  retomada ou `409` com código de incompatibilidade após verificar
  titularidade. O detalhe jamais retorna resultados de projeção antigos.
- **PUT por ID.** Recebe o mesmo payload completo mais
  `expected_revision`, com resposta `200` de detalhe confirmado.
  Revisão desatualizada retorna `409`. Registro ausente/inacessível
  retorna `404`. Atualização nunca cria um cenário.
- **DELETE por ID.** Recebe `expected_revision` como parâmetro da
  operação para impedir remoção de uma versão que o usuário não revisou.
  Sucesso `204`. Revisão divergente `409`. Registro ausente ou
  inacessível `404`. O recibo de criação, se ainda necessário, expira
  pela sua janela própria.

Reusar as respostas de autenticação existentes. UUID malformado e entrada
inválida retornam `422`. Falhas inesperadas retornam `500` genérico,
sem expor corpo financeiro ou banco. Falhas entre validação e commit,
incluindo falha do banco, revertem toda a transação. Após timeout, o
cliente mantém as edições e reconcilia o estado pela lista ou detalhe.
Bloquear duplo clique e reutilizar a chave em reenvio da mesma intenção
dentro da janela. Após a janela ou recarga com resultado incerto, consultar
a lista antes de uma nova criação explícita. Sem retry automático tardio.
Após perda da resposta de PUT/DELETE, reler antes de decidir nova ação,
sem repetir por cima de uma revisão mais recente.

## 5. Retomada, compatibilidade e gates

Reutilizar **Simular**, o formulário e seus adaptadores de Decimal/data.
Oferecer ações distintas **Salvar cenário**, **Retomar** e **Executar
projeção**. Mostrar nome e data-base carregados, revisão ou horário de
salvamento e alterações ainda não salvas. Confirmar perda de edição ao
retomar outro cenário e exclusão de dados. Tratar lista vazia, erro,
conflito e incompatibilidade. Recarga pode descartar edição não salva.
Logout ou troca de usuário limpa cenários, edições e requisições pendentes.
Respostas tardias só se aplicam à mesma sessão e seleção.

Retomar invalida o resultado anterior (D4) e a elegibilidade de suas transferências
em **Simular**, inclusive se as premissas carregadas coincidirem. A operação
aplica premissas, sem disparar nova projeção, referências externas,
publicação na Visão Geral ou transferência automática. Uma nova execução
explícita bem-sucedida passa pelos mesmos controles de resultado vigente
e de transferência já aceitos. Cenários de comparação e FIRE seguem em
memória. Goals → Planning, Solver → Simular, Simular → Comparar/FIRE,
Comparar → FIRE, revisão integrada, Selic, IPCA e prévia MyProfit conservam
suas origens, titularidade e comportamentos.
[FIRE e ADR-025](FIRE_CONTRACT.md)
 · [Comparação transitória](DECISION_LOG.md#adr-021-planning-scenario-semantics-and-lifecycle)
 · [Contexto de sessão](../../frontend/src/app/wealth-intelligence/TransientAnalysisContext.tsx).

ADR-021/10.3.8-A e a rota `/projection` mantêm o cálculo determinístico
independente de IA. A V1 proposta adicionaria apenas persistência de
hipóteses autenticadas e reutilizaria essa rota no clique de execução.
P5 e Perfil C protegem capacidades cujo dispatch/publicação exige auditoria
durável. A proposta não conecta salvar, carregar ou calcular a esse fluxo.
Assim, a V1 fica independente de Perfil C, P5, R4-F operacional, IA,
provedores externos, R7 e Portfolio Intelligence. C1 aprovado, C2 bloqueado
por infraestrutura, O1–O5 pendentes e gates existentes seguem vigentes.
Esta repriorização é documental e mantém a fila oficial.
[Proteção de operações condicionadas a P5](SECURITY_AND_GOVERNANCE.md#indisponibilidade-e-evidência-administrativa).

## 6. Incremento e validação

Após autorização expressa de implementação, um único incremento
entregou persistência local com migração, repositório e APIs próprios,
isolamento por titular e transações, mais salvar/listar/retomar/editar/excluir
em Simular. Excluem-se persistência de Comparar/FIRE, compartilhamento,
importação/exportação, agendamento, cálculo em segundo plano e criação
assistida por IA.

**Critérios de aceitação, com dados sintéticos em SQLite descartável**

1. Salvar premissas, sair e retomá-las em outra sessão do mesmo usuário,
   preservando Decimal, nominal/real, data-base, instante, horizonte e
   origem hipotética. Verificar zero e limites de escala e horizonte.
2. Listar e operar somente sobre registros do titular. Testar autenticação,
   validação de payload, resposta indistinguível para IDs de outra conta
   e exclusão com confirmação e revisão. Encerramento de sessão e conta
   desativada preservam os registros (D1).
3. Provar ausência de duplicação em reenvio dentro da janela, conflitos
   concorrentes, rollback transacional e recuperação de resposta perdida,
   sem ressurreição de item excluído no prazo de reenvio. Cobrir reenvio
   equivalente após edição, conflito por payload diferente, nova chave
   com payload idêntico, expiração e revisão obsoleta em PUT e DELETE.
4. Recusar versão/premissa incompatível sem preencher parcialmente o
   formulário. Troca de sessão e respostas tardias não expõem dados.
5. Retomar e editar sem executar nem mostrar resultado de outro cenário.
   Calcular somente no clique explícito e verificar o resultado certificado
   com o Engine inalterado. Confirmar zero I/O de IA e provedores externos
   no fluxo de salvar/retomar/calcular a premissa declarada. Preservar
   Selic adotada sem atualizar retorno, inflação, data-base ou horizonte.
6. Regressões de ADR-020 e transferências da Jornada B, com testes unitários,
   integração de API e validação visual em desktop e celular.

**Estado.** Implementação delimitada na migração `6fd2e1b4a9c7`,
com validação de regressão e navegador registrada em
[CURRENT_STATE.md](CURRENT_STATE.md). A integração com exclusão definitiva
da identidade fica vinculada ao respectivo fluxo governado futuro.
O aceite visual e formal do proprietário foi confirmado após a
[verificação da proteção FIRE](CURRENT_STATE.md#2026-11-21--cenários-salvos-de-planning-v1).
