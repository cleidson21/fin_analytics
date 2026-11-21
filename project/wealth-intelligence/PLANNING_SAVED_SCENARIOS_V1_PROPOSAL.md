# Planning — Cenários salvos V1

**PLANNING — CENÁRIOS SALVOS V1 — CONTRATO PROPOSTO — IMPLEMENTAÇÃO NÃO AUTORIZADA.**

Em 21/11/2026, o proprietário autorizou a repriorização apenas para elaborar
esta proposta. A ADR-021 e o recorte 10.3.8-A mantêm
`PERSISTENCE DEFERRED — TRANSIENT API FIRST`. A API certificada de cálculo
continua transitória. Esta proposta trata da decisão futura sobre um recurso
separado de persistência. O contrato de UX já existente está bloqueado no
escopo que exclui persistência e continua vigente. [ADR-021 e 10.3.8-A](DECISION_LOG.md#adr-021-planning-scenario-semantics-and-lifecycle)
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
  espaços nas extremidades. Recomenda-se 1 a 120 caracteres, com repetição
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
- **Referências externas.** Como V1, guardar a premissa aceita e a sua
  classificação, sem guardar observação, versão, competência, frescor ou
  certificado de Selic/IPCA. O fluxo Selic atual entrega ao formulário
  a taxa adotada, sem gravar uma linhagem certificada na premissa. Se houve
  adoção conhecida nesta sessão, informar antes de salvar que será fixa
  como hipótese e sem vínculo histórico persistido. Na retomada, o rótulo
  geral é “Hipótese salva”, sem inferir origem manual ou atualidade externa.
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
- **Atualizar e renomear.** A mesma operação substitui o conjunto
  explícito ou muda o nome, sempre com `expected_revision`. Comparar e
  gravar na mesma transação. Cada alteração confirmada incrementa a
  revisão. Revisão antiga retorna conflito, preserva o rascunho no
  cliente e oferece releitura e reaplicação explícita. Não há merge
  automático. A revisão do recurso é independente da versão de contrato.
- **Excluir.** Recomenda-se exclusão física do cenário por confirmação
  do titular e revisão esperada, seguida de `404` para leitura e mutação.
  A V1 dispensa arquivamento, lixeira, restauração de cenário e expiração
  automática. A alternativa de arquivamento reversível retém dados e
  exige estados, política de retenção e fluxo de restauração próprios.
  A exclusão remove as premissas da base ativa e não altera fontes de
  origem, outras entidades, backups sujeitos à política já aplicável
  ou trilhas de auditoria existentes. As premissas ficam retidas enquanto
  o cenário existir, sujeito à política de ciclo de vida da conta a
  aprovar. Nenhum registro de histórico de conteúdo é necessário.

**Estratégia de versão recomendada.** A atualização direta com revisão
otimista guarda um único conteúdo atual. Tem baixo volume e fornece autoria,
timestamps e detecção de concorrência, sem recuperar versões sobrescritas.
Revisões imutáveis permitem auditoria de conteúdo e recuperação, ao custo
de duplicação, retenção e política de eliminação. Um híbrido de conteúdo
atual com histórico limitado facilita desfazer alterações recentes, mas
adiciona regras de corte e restauração. Os contratos vigentes não exigem
histórico financeiro para a V1. Recomenda-se começar com atualização direta.

## 4. API futura proposta

Base candidata `/api/v1/planning/saved-scenarios`, separada de cálculo
e de `/scenarios/compare`. Payload completo de gravação é
`name` e `projection` (subconjunto declarado de `ProjectionRequestDTO`).
Resumo inclui `id`, nome, revisão, versão e timestamps. O detalhe também
inclui as premissas canônicas. Respostas com cenários são privadas e sem
cache compartilhado. Nenhum endpoint recebe resultado certificado.

- **POST na coleção.** Grava e retorna `201` com detalhe. A criação usa
  `Idempotency-Key` opaca por intenção, única no escopo do titular. Um
  recibo mínimo local (chave, titular, ID e prazo) é gravado atomicamente
  com o cenário.
  Durante a janela proposta de 24 horas, repetir com a mesma chave e
  payload validado equivalente retorna o mesmo recurso (`200` se ainda na
  revisão inicial). Chave reutilizada com entrada distinta ou recurso
  já alterado retorna `409`. Se o cenário já foi excluído, retorna `404`
  sem recriá-lo. O recibo não contém nome, dados financeiros ou hash das
  premissas e tem retenção limitada ao prazo de reenvio a aprovar.
  Essa janela delimita a garantia de deduplicação.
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

Retomar invalida o resultado anterior e a elegibilidade de suas transferências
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

## 6. Incremento futuro e aprovações

Após aceite do contrato e autorização específica, um único incremento
entregaria persistência local com migração, repositório e APIs próprios,
isolamento por titular e transações, mais salvar/listar/retomar/editar/excluir
em Simular. Excluem-se persistência de Comparar/FIRE, compartilhamento,
importação/exportação, agendamento, cálculo em segundo plano e criação
assistida por IA.

**Aceitação futura, com dados sintéticos em SQLite descartável**

1. Salvar premissas, sair e retomá-las em outra sessão do mesmo usuário,
   preservando Decimal, nominal/real, data-base, instante, horizonte e
   origem hipotética. Verificar zero e limites de escala e horizonte.
2. Listar e operar somente sobre registros do titular. Testar autenticação,
   validação de payload, resposta indistinguível para IDs de outra conta
   e exclusão com confirmação e revisão.
3. Provar ausência de duplicação em reenvio dentro da janela, conflitos
   concorrentes, rollback transacional e recuperação de resposta perdida,
   sem ressurreição de item excluído no prazo de reenvio.
4. Recusar versão/premissa incompatível sem preencher parcialmente o
   formulário. Troca de sessão e respostas tardias não expõem dados.
5. Retomar e editar sem executar nem mostrar resultado de outro cenário.
   Calcular somente no clique explícito e verificar o resultado certificado
   com o Engine inalterado. Confirmar zero I/O de IA e provedores externos
   no fluxo de salvar/retomar/calcular a premissa declarada.
6. Regressões de ADR-020 e transferências da Jornada B, com testes unitários,
   integração de API e validação visual em desktop e celular.

**Decisões do proprietário.** Aprovar separadamente o recorte de
premissas declaradas e horizonte em meses, a regra de data-base congelada,
o tratamento de referências como hipóteses sem linhagem externa persistida,
os nomes repetíveis e o limite proposto, revisão otimista, exclusão direta
sem arquivo, destino dos cenários no ciclo de vida da conta e a janela
proposta de reenvio. A aprovação do contrato e a autorização do incremento
funcional são decisões explícitas. Nenhuma etapa de implementação ou
validação funcional foi executada neste recorte documental.
