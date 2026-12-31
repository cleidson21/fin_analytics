# Security, Privacy & AI Governance

## 14/12/2026 — D3 por domínio e implantação futura de D1

Com `WEALTH_SCOPE_ENABLED=true`, Monitor MACRO usa Wealth e pode ser consultado
por `domain=MACRO` sem certificado Pierre. Monitor BUDGET_PERCENT e consultas
`domain=BUDGET|ALL` mantêm `read` Pierre; mutações e avaliação que possam
produzir ocorrências de orçamento exigem `governance.write` Pierre após a
trava de escrita, além de Wealth. Mudança de tipo de regra exige os dois
domínios quando um deles é orçamento. Importações `source_domain=MYPROFIT`
exigem Wealth, enquanto `PIERRE` exige `history` Pierre; `ALL` combina ambas.
Sem filtro, `ALL` é explícito para evitar ocultar runs bancários em silêncio.
No detalhe e no staging, a autorização é resolvida após identificar o run do
titular: MyProfit usa `wealth.read` quando ativado; Pierre continua a exigir
`history` Pierre e não herda autorização Wealth.
Com a flag desligada, o contrato Pierre anterior continua vigente.

O certificado Wealth deve ser emitido apenas por
`scripts/certify_wealth_scope.py` com banco, titular, conta e evidência
explicitamente revisados, arquivos privados novos fora do Git, prazo e
capabilities mínimas. A emissão não ativa a flag. Antes de qualquer implantação
da revisão `c28e7b51d492`, o operador deve usar exclusivamente
`scripts/Invoke-GuardedMigration.ps1`: diagnóstico, escritores suspensos e
identificados, backup SQLite consistente com SHA-256, restauração e ensaio em
cópia, cadeia direta desde `9f3c7d21a6b4`, comparação lógica anterior/posterior,
integridade e FKs. Falha incerta conserva marcador e backup para recuperação
manual, sem sobrescrever a origem automaticamente. Nenhuma dessas operações
foi executada no banco real nesta tarefa.


**12/12/2026 — correções do escopo financeiro.** As rotas patrimoniais legadas
validam titularidade e conta efetiva, e a edição direta de posição está
bloqueada porque não tem contrato de revisão e auditoria. Histórico de
transações, categorias próprias e recorrências exige capability `history`;
leitura sem ela retorna histórico vazio no detalhe. Login devolve erro genérico
para credenciais inválidas, inclusive usuário inativo/não verificado, rejeita
senhas acima do limite bcrypt em bytes UTF-8, usa `no-store` e limitação local
por IP. Esse limitador é por processo, não constitui política distribuída.
Certificados continuam lidos e verificados a cada chamada; não há cache por
mtime/tamanho/inode. Nenhum segredo ou certificado foi alterado.

**Bloco C, 08/12/2026 — correções locais delimitadas.** O backend principal
permite CORS credenciado apenas a `localhost:3000` e `127.0.0.1:3000`;
produção e origens adicionais exigem contrato/configuração próprios. A API
descarta respostas 401 de requisições vinculadas a token anterior mesmo sem
AbortSignal, removendo token e usuário local ao expirar a sessão ativa.
O bootstrap legado não cria mais um novo admin com senha pública fixa: somente
uma instalação sem admin e com `FINANALYTICS_BOOTSTRAP_PASSWORD` explícita de
12–72 bytes pode criar o usuário. Admin já existente e senha real não foram
alterados. Diagnósticos de banco e reconciliação exigem JWT e certificado de
leitura e não oferecem SQL arbitrário ou operações de manutenção.
O `.gitignore` agora usa âncoras válidas para `/backups/` e `/data/raw/`;
`git check-ignore` confirmou esses caminhos, `.env` e `_temp/`. Backups privados
continuam fora da árvore como política operacional; Git ignore não substitui
controle de acesso ou inspeção do staging.

## Ativação OPS e fontes públicas — 03/12/2026

Teste descartável do marcador bloqueou três tentativas consecutivas de
reinício por `start_dev.ps1`; o teste de importação `backend.main` também
recusou arranque. A revisão real `5a42c9d1e730` foi aplicada apenas pelo
`Invoke-GuardedMigration.ps1`, após diagnóstico sem listeners/workers,
backup WAL privado, restauração, ensaio e comparação de todas as tabelas
anteriores. A ausência de listener é evidência pontual, não prova universal de
ausência de escritores futuros; a trava de manutenção e as verificações do
script compõem a proteção durante a janela.

`BRAPI_API_KEY` permanece segredo de configuração backend. O header Bearer é
enviado apenas a `brapi.dev`; URLs, respostas e logs não carregam a chave.
O probe manual autenticado usa um símbolo demonstrativo público e retorna
somente estado. A CVM recebe apenas URL de arquivo público allowlisted, sem
carteira, ticker pessoal, posição, transação, identificador do titular ou
credenciais. Income V1 exige autenticação, certificado de leitura financeira,
invariante MyProfit única ADR-023 e coerência de runs antes de expor eventos.

## OPS-01–OPS-10 — manutenção de migrations, 02/12/2026

`scripts/Invoke-GuardedMigration.ps1` é diagnóstico por padrão. O modo
`-Apply` exige banco, revisão exata e PID do listener quando ativo. Faz
inventário de IPv4/IPv6, comando, descendentes e workers, trava o arranque de
`start_dev.ps1` e `backend.main`, comprova porta fechada e acesso exclusivo
SQLite no instante da checagem, cria backup via API SQLite após suspensão,
restaura para ensaio, valida cadeia Alembic direta, integridade, FKs e linhas
das tabelas anteriores. Falha incerta retém a trava e o backup para recuperação
manual; nunca restaura automaticamente por cima da origem. Verificação de
acesso exclusivo é pontual, não garantia contra processos externos que ignorem
a trava. Na presença de supervisor, worker ou escritor não identificável, a
operação deve abortar. Nenhuma migration real foi executada neste bloco.

## GOV-01–GOV-16 — leitura de qualidade, 01/12/2026

`GET /api/v1/governance/data-quality/monthly/{month}` exige JWT válido e
escopo pessoal certificado `read`. O motor avalia apenas transações do ledger
governado em lote mensal, sem gravar RAW, decisões, treinamento ou auditoria
paralela. A evidência da API usa códigos de regra e a identidade composta para
abrir o detalhe governado; não exporta dataset de correções. Competência
anterior é recomputação atual, não snapshot histórico preservado. [Critérios e
denominadores](DATA_AND_SOURCE_OF_TRUTH.md#qualidade-governada-por-competência--gov-01gov-16-01122026).

Os backups da ativação de 01/12 estão fora do repositório em diretório privado
de AppData local, com ACL para proprietário, SYSTEM e Administradores. O backup
anterior foi copiado e conferido por SHA-256; original e arquivos associados
foram preservados e tiveram ACL restrita. `_temp/` é ignorado pelo Git e não
compõe o build Next de `frontend/`.

## SEC-SESSION — Alteração de senha

**Política aprovada pelo proprietário em 27/11/2026 (SEC-P01–P10).**
Autenticação e senha atual são obrigatórias (P01); a senha nova é validada
no backend com 12–72 bytes UTF-8, confirmação e diferença da atual (P02).
Bcrypt é o único valor de credencial persistido (P03). A revisão
`29ba531c8e74` acrescenta versão de sessão por titular. Login emite `sv` em
access e refresh; cada rota autenticada compara `sv` com a versão persistida.
A troca incrementa a versão e invalida inclusive a sessão corrente e os
refresh tokens emitidos (P04–P06). Tokens legados sem `sv` são recusados após
a migration: seu efeito inicial é exigir novo login em todos os dispositivos.
O evento append-only guarda somente titular, tipo e instante (P07).
Troca de hash, incremento de versão e evento são uma transação SQLite com
comparação otimista do hash anterior (P08/P10). Tentativas de troca têm limite
persistente por titular: cinco em quinze minutos (P09). A API responde 503 e
o formulário permanece indisponível na instalação sem a revisão de segurança.
Em 27/11/2026 o proprietário autorizou e a revisão real
`29ba531c8e74` foi aplicada após backup consistente, restauração e ensaio.
A política está operacional. Nenhuma senha real foi alterada pelo agente;
tokens legados sem `sv` exigem novo login.

O texto de 26/11 abaixo é histórico e foi superado por esta decisão.

Em 26/11/2026, a confirmação simulada foi removida de Configurações.
JWT HS256 exige expiração e usuário ativo, mas a validação não vincula o
token à versão da credencial. O login usa bcrypt e retorna access/refresh,
sem rota de refresh ou mecanismo geral de revogação montado. O logout atual
limpa a sessão no cliente. Uma troca que alterasse apenas `users.hashed_password`
recusaria a senha anterior em novos logins, enquanto access JWTs já emitidos
continuariam válidos até expirar sob as regras existentes.

**Decisão indispensável.** Aprovar a continuidade dos access JWTs até expirar
ou exigir invalidação por usuário na troca, definindo se a sessão corrente
reautentica ou recebe um token novo. A segunda opção exige contrato de versão
de credencial e transição para tokens legados. O fluxo real fica bloqueado por
essa decisão. O recorte futuro exige senha atual, confirmação, política de
nova senha compatível com o limite de bytes do bcrypt, gravação atômica e
respostas/validação sem credenciais. SEC-SESSION, 2FA e recuperação preservam
seus escopos.

## Watchlist mínima — 10.6

`GET/PUT /api/v1/watchlist` e `DELETE /api/v1/watchlist/{market}/{symbol}`
usam a sessão JWT geral. Todas as operações vinculam a lista ao UUID
autenticado e o banco exige referência a `users.id`. A chave da lista combina
titular, mercado e código no namespace fixo de símbolos listados por bolsa,
com B3, Nasdaq, NYSE e NYSE Arca neste incremento. A declaração do titular
identifica o interesse. O catálogo legado usa ticker único sem mercado
verificado e seu detalhamento ainda requer validação de identidade e
titularidade da consulta financeira antes de ser vinculado à Watchlist.

Inclusões e remoções são idempotentes e confirmadas após commit SQLite.
A revisão aditiva `4da15f80c7e2` é requisito para ativação. Instalações na
revisão anterior recebem `WATCHLIST_SCHEMA_PENDING` após autenticação.

## 2026-11-21 — Aceite do Marco C1 do Perfil C

**FINANALYTICS V3 — R4-C/F — MARCO C1 — CONTRATO LÓGICO OPERACIONAL DO PERFIL C APROVADO PELO PROPRIETÁRIO — PROVISIONAMENTO NÃO AUTORIZADO.**

Em 21/11/2026, o proprietário aprovou expressamente o contrato lógico
documentado em `0213f2cd0a18f3a0903030c0dd69af5d9f3beb62`. O segundo
dispositivo local, sob domínio administrativo segregado, é a arquitetura
preferencial. A aprovação abrange custódia independente da referência P5,
chave privada Ed25519 sob controle do custodiante, distribuição autenticada
da chave pública por canal independente e continuidade monotônica da ponta
aceita. Abrange também verificação de atualidade, rollback, replay e
divergência, bootstrap confiável, rotação e recuperação controladas.
Operações condicionadas a P5 ficam bloqueadas sempre que a atualidade da
referência não puder ser comprovada. Os riscos residuais e as provas
previstas permanecem os do Marco C1. A validação operacional exigirá
evidências da implantação antes de qualquer ativação.

Disponibilidade do segundo dispositivo e segregação efetiva ainda são
desconhecidas. O Marco C2 permanece **não iniciado e não autorizado**.
O Perfil C segue sem custodiante provisionado, O1–O5 continuam pendentes
e R4-F operacional permanece bloqueada. A ADR-030 conserva seu escopo.
[Proposta aceita](#2026-11-20--marco-c1--contrato-operacional-proposto-do-perfil-c).

### Ficha de infraestrutura do Marco C2

Ficha para avaliar um candidato e delimitar futura autorização de
provisionamento isolado. A escolha do dispositivo, do sistema operacional,
dos mecanismos de implantação e dos responsáveis continua pendente.

**Hardware e sistema**

- **Processamento e memória.** O custodiante precisa manter o estado
  confirmado e pendente, serializar transições, calcular resumos
  criptográficos, assinar com Ed25519 e responder a consultas autenticadas.
  São operações de CPU. O papel de custodiante dispensa GPU, modelo de IA,
  frontend e Engines financeiros. CPU e RAM devem sustentar o pico de
  publicação e consulta previsto, a manutenção do estado e a verificação
  de integridade após reinício. Fixar mínimos depois de medir a composição
  candidata com histórico representativo. O protótipo descartável confere
  o inventário e relê evidências, de modo que o custo observado em uma
  cadeia curta não dimensiona uma cadeia longa.
- **Armazenamento.** Exigir persistência local privada com confirmação
  durável de escrita e capacidade para histórico de aceites, transições
  pendentes, material de custódia protegido e registros administrativos,
  com espaço para verificação e recuperação. Dimensionar pelo volume
  observado de eventos, tamanho de evidências, retenção aprovada,
  crescimento e espaço de trabalho para cópias. A quota e a
  retenção-alvo de P4 pertencem ao sink. Orçamento, retenção e frequência
  de backup do custodiante continuam decisões próprias. A validação deverá
  comprovar a durabilidade após interrupção e a contenção com espaço esgotado.
- **Sistema operacional.** Windows é candidato com evidência isolada da
  fronteira P3/P4/P5, inclusive o limite de mesmo SID. Linux também é
  candidato e precisa demonstrar os controles de custódia, isolamento,
  escrita durável e reabertura na composição escolhida. Avaliar sistema
  com manutenção de segurança viável, identidades segregáveis e controles
  de acesso verificáveis. A plataforma de B pode diferir da plataforma de A.
  Serviço Windows, DPAPI, pipes e Docker conservam seu estado no roadmap.
- **Disponibilidade e rede local.** O custodiante deve estar alcançável
  durante publicação, confirmação e consulta atuais. Disponibilidade
  contínua só será necessária se a janela de operação aprovada exigir
  essas operações a qualquer momento. O dispositivo precisa demonstrar
  retomada segura ao ligar e após suspensão, perda de energia ou de conexão.
  Delimitar os participantes (publicador, custodiante e verificador), os
  fluxos autenticados de publicação/consulta e o acesso administrativo
  separado. Uma rede local com autenticação entre os domínios pode bastar.
  A operação sem internet depende de manter esses fluxos, a referência de
  tempo, as credenciais e a manutenção de modo local. Sem canal local
  verificável, o requisito P5 fica insatisfeito durante a interrupção.
- **Relógio.** Registrar UTC para emissão, decisões administrativas e
  diagnóstico. Definir fonte de tempo confiável e viável na rede candidata,
  inclusive sem internet, e como detectar perda de confiança no relógio
  após reinício ou longos períodos desligado. A ordem decorre da sequência
  e do predecessor. A atualidade exige resposta vinculada à consulta
  autenticada e posição mínima preservada, conforme C1. Horário plausível
  sozinho é insuficiente. Se a atualidade ficar inconclusiva, manter o
  bloqueio.
- **Backup e recuperação.** Preservar fora dos estados sujeitos à mesma
  perda ou restauração as evidências da instalação, do pin, das transições
  e da ponta mais recente aceita. Delimitar cópia protegida, acesso,
  retenção, responsabilidade, frequência e reconciliação de aceites após
  a última cópia. Validar recuperação primeiro em cópia, também para perda
  ou troca do dispositivo. Uma cópia íntegra sem prova da ponta mais
  recente tem valor histórico e mantém o bloqueio. A política de proteção
  de chaves deve definir continuidade por recuperação controlada ou
  transição aprovada de chave, segundo os limites de C1.

**Fronteira e administração**

- **Separação física.** O custodiante B deve ficar fora do host principal A
  e da imagem restaurável de A na arquitetura preferencial. Avaliar também
  falhas correlacionadas, como restauração compartilhada ou perda conjunta
  de equipamento e cópias.
- **Separação de credenciais.** Designar administração própria para A e para
  B. Usar identidades administrativas segregadas e credenciais de serviço
  separadas das administrativas. A identidade de A recebe apenas
  permissão de solicitar publicação no vínculo autorizado e consultar o
  estado necessário. O administrador de B controla o provisionamento futuro.
  Bootstrap, rotação, revogação e recuperação exigem autorização humana e
  trilha externa a A. O mesmo proprietário pode exercer os dois papéis com
  identidades distintas. Sessão ou credencial privilegiada acessível pelos
  dois ambientes volta a acoplar a autoridade. Comprometimento simultâneo
  dos domínios fica fora da garantia.
- **Separação de autoridade.** O publicador pode propor o sucessor.
  Somente B aceita e confirma a mudança. A e o caminho cotidiano de B
  ficam sem poder de exclusão, reescrita retroativa ou reinicialização
  unilateral da cadeia. A recuperação usa papel administrativo excepcional,
  evidência independente e autorização. O uso de dois equipamentos deixa
  a independência pendente até que os poderes efetivos sejam comprovados.
- **Separação da verificação.** O verificador C precisa de execução e
  configuração fora do controle de A, leitura autorizada da evidência e
  credencial de consulta restrita em B. O pin e o limite mínimo confiável
  são introduzidos por via independente. Evidência futura deverá comprovar
  os acessos permitidos, as recusas sob A e a impossibilidade de A modificar
  a âncora de C, inclusive após reinício e restauração.

**Chaves e operação**

- **Chaves.** A chave privada Ed25519 fica no domínio B, acessível somente
  pelo custodiante autorizado conforme o mecanismo de proteção a aprovar.
  Excluir acesso pelo processo principal, pela credencial do publicador e
  por backups sob controle de A. Identificar a chave pelo fingerprint
  `verification_key` no envelope P5 e pelo vínculo confiável da instalação.
  O futuro bootstrap autenticará a chave pública por canal independente.
  Rotação preservará histórico e transição verificável. Revogação bloqueará
  uso futuro da chave afetada e exigirá delimitação da última ponta
  comprovada. A política deve delimitar quem autoriza, quem executa e qual
  evidência permite recuperar ou trocar a chave.
- **Ciclo futuro.** Aprovar identidade da instalação e ponto inicial em
  bootstrap segregado. Receber a solicitação de avanço, confirmar aceitação
  durável, consultar a ponta atual e confrontá-la com a trilha e o pin em C.
  Em falha ou indisponibilidade, preservar a última ponta e eventuais
  pendências, recusar operação protegida e recuperar somente após
  reconciliação verificável. Registrar somente metadados técnicos
  necessários de bootstrap, publicação, aceite, consulta, recusa,
  interrupção, rotação e recuperação. Os cenários de teste e critérios de
  prontidão do C1 seguem aplicáveis.

**Cenários para avaliação**

- **Computador secundário já disponível.** Se houver candidato, verificar
  quem pode administrá-lo, acessos e cópias compartilhados, suspensão,
  disponibilidade no horário de uso e armazenamento independente.
- **Equipamento dedicado de baixo consumo.** Verificar durabilidade da
  mídia, reinício seguro, atualização do sistema, relógio e possibilidade
  de recuperação. Baixo consumo pode ajudar na disponibilidade. A compra
  e a capacidade suportada dependem da avaliação.
- **Dispositivo Linux segregado.** Verificar identidade, permissões reais,
  isolamento do estado, persistência e recuperação em seu sistema de
  arquivos. A portabilidade lógica sustenta a candidatura. A composição
  operacional nessa plataforma ainda requer evidência própria.
- **Outra implantação.** Avaliar somente mediante decisão explícita que
  preserve as quatro separações exigidas, a integridade fora da restauração
  de A e a atualidade verificável. Manter a preferência por avaliar primeiro
  um segundo dispositivo local comprovadamente segregável, se houver.
  O critério de escolha é controle verificável da autoridade, persistência,
  recuperação e disponibilidade local.

**Condições para autorizar C2**

1. Identificar o dispositivo candidato, suas características e uso atual.
2. Confirmar o sistema operacional e a capacidade de mantê-lo.
3. Designar responsáveis pela administração de A e B e pela verificação C.
4. Delimitar como comprovar separação de identidades, credenciais e poderes.
5. Aprovar a política de bootstrap e distribuição autenticada do pin.
6. Aprovar proteção, rotação e revogação das chaves.
7. Aprovar backup, responsabilidade e política de recuperação.
8. Delimitar conectividade local, acesso administrativo, janelas de
   funcionamento e operação sem internet.
9. Autorizar explicitamente os testes isolados, com dados e chaves sintéticos.
10. Definir critérios de interrupção e de rollback do provisionamento
    isolado. Se houver escopo compartilhado, falha de segregação, perda
    de confirmação durável ou incerteza sobre a ponta, interromper e
    preservar as evidências. Desfazer somente recursos criados para a
    fase isolada, dentro do escopo autorizado e sem retroceder referência
    aceita ou promover estado de teste a operacional.
11. Obter autorização expressa para iniciar o provisionamento isolado.

Para a decisão, o proprietário deverá informar se há candidato, qual é
seu sistema, capacidade e uso atual, quem o administra e como poderá
mantê-lo disponível na rede local. Também deverá indicar onde seriam
custodiadas as cópias e quem teria autoridade para recuperar. A avaliação
prescinde do envio de senhas, chaves, tokens ou endereços sensíveis.
[Base P3/P4/P5 e portabilidade](AI_AND_LLM.md).

## 2026-11-20 — Marco C1 — contrato operacional proposto do Perfil C

**Estado da proposta em 20/11/2026: CONTRATO PROPOSTO.** O proprietário autorizou a
delimitação documental da custódia independente P5. A aprovação de 17/11/2026
abrange o Perfil C como arquitetura-alvo. A implantação, O1–O5, o provisionamento
e a ativação dependem de decisões específicas. O item 4 da fila oficial conserva
sua posição. [ADR-030](DECISION_LOG.md#adr-030-addendum--perfil-c-de-confiança-p5--2026-11-17)
 · [Fila oficial](IMPLEMENTATION_ROADMAP.md).

### Base verificada e limites

- R4-C está encerrada em seu escopo original. R4-F/F1 e P1–P5 têm contratos
  documentados e mecanismos implementados e validados em isolamento.
  P1/P2 delimitam a custódia local das chaves HMAC. P3 fixa a identidade da
  raiz privada, arquivos e handles, com mutex entre escritores cooperantes e
  SQLite transacional. P4 aplica a admissão e a reserva para RESULT, com
  1 GiB, alerta de 80% e retenção-alvo de 24 meses civis. Falha de observação
  impede admissão. [Contratos de IA](AI_AND_LLM.md).
- O sink isolado autentica com HMAC-SHA-256 a gênese, cada evento e o selo
  da ponta. O domínio de evento vincula store, sequência, IDs de evento e
  requisição, etapa INTENT/RESULT, ID da chave, MAC anterior e payload
  canônico. A releitura valida o vínculo INTENT/RESULT e confirma o commit.
  HMAC comprova integridade sob a chave simétrica. A custódia dessa chave
  pode também produzir MACs, e uma cópia integral antiga pode ser válida.
  [Sink e cadeia](../../backend/integrations/ai/sqlite_audit.py).
- Em P5, Ed25519 autentica o corpo canônico, com domínio, versão e finalidade,
  de CHECKPOINT, PREPARED e manifesto de backup. A autoridade emite sob chave
  própria. A verificação recebe a chave pública por fora da evidência e
  compara o checkpoint com o prefixo HMAC, a ponta confirmada e o cache.
  Assinatura válida comprova origem e integridade sob o pin confiável.
  Atualidade requer leitura autenticada e fresca da ponta. Continuidade
  exige vínculo com o predecessor e uma posição confiável preservada.
  [Implementação isolada](../../backend/integrations/ai/audit_preservation.py).
- A autoridade descartável usa processo separado, avanço por comparação
  com a ponta esperada, arquivos gravados de forma exclusiva com fsync e
  âncora do proprietário fora da port para reabertura. Todos os processos
  da prova Windows compartilham o SID. A prova cobre separação lógica,
  troca de banco/cache, fork, perda de resposta e recuperação em cópia
  sob aquela âncora. A independência de administrador, chave, continuidade
  após perda do ambiente e autenticidade do canal operacional seguem
  pendentes. O piloto sintético R4-G tem escopo próprio.
  [Fixture](../../tests/unit/p5_reference_fixture.py) · [Testes existentes](../../tests/unit/test_ai_audit_preservation.py).

### Fronteira, papéis e credenciais propostas

O critério é que controlar o banco, os arquivos e as credenciais do
FinAnalytics não permita modificar a ponta aceita, emitir pela chave do
custodiante, trocar o pin do verificador ou reinicializar a instalação
sob a mesma identidade. A aplicação ainda pode interromper o fluxo ou
propor novos estados usando suas permissões legítimas. A custódia prova
continuidade de posições aceitas. A veracidade de eventos novos permanece
sujeita aos controles do produtor, do runtime e da finalidade.

- **A, FinAnalytics. Produtor:** o sink cria e confirma INTENT/RESULT sob
  P1–P4. Usa o material HMAC conforme a custódia existente e escreve apenas
  no escopo da trilha primária e do cache autorizado. Perdeu acesso, suspende
  a capacidade e solicita recuperação sob P1/P2. Sua autoridade exclui
  emissão Ed25519, alteração de referências aceitas e administração de B/C.
- **A, publicador:** papel lógico que pode compartilhar o processo do
  produtor. Usa credencial de cliente limitada à instalação, a solicitar
  preparo/confirmação e ler o estado necessário. Envia somente compromissos
  e metadados mínimos. Sua credencial exclui exportação de chaves, reset,
  escrita retroativa, avanço fora do protocolo e acesso a outras instalações.
  Perda ou comprometimento exige suspensão, revogação e reemissão com
  vinculação à ponta sobrevivente.
- **B, custodiante e assinante:** identidade de serviço segregada com a
  chave privada Ed25519 e posse do estado confirmado. Autoriza o publicador
  pelo vínculo de instalação e aceita somente o sucessor válido. Mantém
  aceites, histórico verificável e estado pendente durável. Pode consultar
  metadados do próprio domínio. Seu acesso exclui o banco primário, dados
  financeiros, chaves HMAC e poderes rotineiros de exclusão ou retroação.
  Recupera a partir de evidência preservada fora de A e sob decisão humana.
- **C, verificador:** execução e configuração confiáveis fora do controle
  administrativo de A. Usa pin introduzido por via independente e credencial
  de leitura restrita em B, com acesso somente leitura à evidência primária
  de auditoria em cópia/snapshot consistente. Deve validar HMAC por um
  verificador autorizado sob P1/P2 e vincular essa validação à mesma cópia,
  sem delegar o laudo a um processo sob controle do publicador.
  Se o caminho de verificação de HMAC exigir nova concessão, reconciliar a
  custódia antes de provisionar. A chave simétrica tem poder de emissão
  equivalente quando acessível. O papel de verificação exclui publicar,
  assinar, editar a origem e reancorar. Na recuperação, reinstala configuração
  e pin a partir de evidência preservada fora de A, com validação humana.
- **Administrador de confiança:** o proprietário aprova bootstrap, vínculos,
  revogação, rotação e recuperação. A identidade administrativa usada
  para essas operações é distinta da identidade da aplicação. Entra de
  forma excepcional, com aprovação e trilha verificável fora de A.
  A função permite gerir credenciais e autorizar transições, preservando
  histórico, pin e limites de sequência. Administrador privilegiado de
  B/C continua no modelo de confiança. Um único proprietário pode exercer
  funções distintas se mantiver credenciais e poderes segregados.

### Alternativas de implantação

As alternativas descrevem lugares de implantação. Os Perfis A/B/C da
ADR-030 descrevem propriedades de confiança. O Perfil C exige a propriedade
acima em qualquer implantação. O Perfil B continua sem autorização como
substituto. A ADR-030 deixa o meio em aberto.

- **Mesmo dispositivo, identidades segregadas.** Pode isolar credenciais,
  escrita e verificação do processo comum e do SID/UID da aplicação se
  permissões e administração realmente impedirem acesso cruzado. Favorece
  operação sem rede e tem baixo custo material. Exige controles nativos
  Windows/Linux, testes sob a identidade real de A e recuperação que
  preserve a âncora fora do estado restaurável de A. Administração
  compartilhada e restauração integral podem eliminar a independência.
  Pasta, tabela, conta ou processo adicional sozinho é evidência insuficiente.
- **Outro dispositivo local, com administração e credenciais segregadas
  — recomendado condicionalmente.** B permanece sob controle do proprietário,
  fora do sistema restaurável e das credenciais de A. C consulta B por caminho
  autenticado e conserva seu pin e limite mínimo confiáveis fora de A. A
  reescrita no host principal deixa evidência verificável mesmo após rollback
  integral daquele host. Rede local autenticada pode bastar para o fluxo
  ativo. Sem canal verificável, operações protegidas param. Exige dispositivo,
  acesso segregado, manutenção, respaldo e ensaio de recuperação. Portabilidade
  depende da interface lógica e dos controles comprovados em cada host.
  Perda de B, ataques privilegiados contra B/C e comprometimento conjunto
  de suas credenciais continuam riscos. C exige bootstrap independente mesmo
  quando executado em ambiente administrativo de confiança junto de B.
- **Custódia externa.** Domínio administrativo, chave e histórico fora do
  dispositivo podem atender ao Perfil C se o cliente for restrito, o
  avanço monotônico verificável e o operador incapaz de reescrever o
  histórico pelo fluxo normal. Verificação precisa de canal, pin e evidência
  de continuidade recuperável independentemente da aplicação. Exige avaliação
  de fornecedor, jurisdição, retenção/saída de metadados, revogação, recuperação,
  custos recorrentes e disponibilidade. Aumenta a dependência de rede e de
  terceiros. Nenhum fornecedor ou envio de dados faz parte desta proposta.

O contrato lógico reaproveita a semântica de `ReferencePort`. A mediação do
canal e do bootstrap exigirá reconciliação explícita se a port atual for
insuficiente. Em Windows já há evidência isolada de custódia P1/P2, P3 e
medição nativa P4. O núcleo da política P4 é portável. Linux precisa de
provas próprias de identidade, permissões, proteção contra substituição de
arquivos, locking, flush, SQLite e custódia/medição. Contêineres ficam em
10.11, com avaliação futura de privilégios, volumes, secrets e separação
  em relação à administração do host. Socket, DPAPI, pipe, serviço ou
contêiner é uma decisão de implantação e exige evidência própria.
Nenhuma plataforma recebeu nova certificação nesta etapa.

### Referência mínima e aceitação durável

- **Contratado:** CHECKPOINT V1 usa `format`, `kind`, `store_id`,
  `chain_id` da gênese, `sequence`, `chain_mac`, `key_id` HMAC,
  `epoch` da autoridade, `previous` como digest do checkpoint anterior,
  `issued_at` UTC e `verification_key` como fingerprint. A assinatura
  está no envelope. O digest SHA-256 dos bytes do checkpoint é seu
  identificador de conteúdo. PREPARED vincula alvo, base anterior, época,
  ID de transição e emissão. `ReferenceAnchor` associa chave pública,
  digest/inventário do ledger, checkpoint e pendência na prova isolada.
  O manifesto de backup vincula snapshot, digest/tamanho e checkpoint.
- **Necessário na operação, pendente de contrato de implantação:** vínculo
  autenticado entre instalação, store/cadeia/época, autoridade e pin
  inicial. Evidência recuperável da aceitação durável em B vinculada à
  transição e ao digest confirmado. Leitura autenticada e fresca, vinculação
  da resposta à consulta (ou garantia equivalente do canal), estado de
  rejeição/incerteza consultável e limite mínimo confiável fora de A.
  A sequência e o predecessor determinam continuidade. Timestamps sozinhos
  são insuficientes. Se a emissão assinada e o registro de commit de B
  comprovarem a aceitação, dispensar timestamp de aceite duplicado. Se forem
  instantes distintos, registrar a aceitação autenticada no custodiante.
  A identidade do custodiante pode residir no vínculo confiável, sem ser
  repetida no checkpoint. A posição mínima e a prova de aceites posteriores
  ao último backup devem sobreviver aos modos de perda para os quais se
  reivindicar recuperação. O desenho posterior precisa demonstrar como
  essa prova persiste, inclusive após reinício e perda de resposta. Esta
  proposta define propriedades da evidência, sem adotar um novo schema
  ou algoritmo.
- **Opcionais:** ID opaco de correlação administrativa, classificadores
  mínimos de falha e versão da política de verificação, desde que úteis
  para recuperação e auditáveis. **Excluídos:** prompts, respostas, saldos,
  posições, IDs pessoais desnecessários, credenciais, chaves privadas,
  material HMAC e caminhos sensíveis.

Sob as verificações P3/P4, o publicador pede PREPARED a B, condicionado ao
digest atual, mesma instalação/cadeia/época e sucessor exato. B persiste
o preparo exclusivo. A produz o evento, confirma SQLite e relê em conexão
nova. B conclui o preparo, grava o estado aceito com durabilidade comprovada
e retorna evidência vinculada àquela transição. A grava o cache e verifica
a posição. Só então o sink confirma o recibo durável. Uma gravação local,
um PREPARED ou a mera posse do checkpoint assinado não substituem o
aceite durável e atual de B.

Publicação futura deve reconhecer a mesma transição e o mesmo compromisso
sem criar novo avanço. Na ausência de resposta, o cliente bloqueia e, sob
procedimento de reconciliação, consulta o estado autenticado. Falha antes
do aceite conserva a última ponta confirmada e a possível pendência. Falha
depois do aceite recupera a evidência já aceita pela mesma identidade de
transição. Falhas parciais entre SQLite, B e cache mantêm contenção. Um
ack fora de ordem ou conflitante não autoriza publicação nem recuo.
Predecessor errado, fork, lacuna e regressão são recusados e auditados
em B. Nenhum caso autoriza replay de dispatch, forjar RESULT, apagar
PREPARED ou resolver incerteza automaticamente. A idempotência consultável
do protocolo operacional é requisito futuro. O canal descartável atual se
invalida diante de resposta incerta e `complete` exige o preparo pendente.

### Verificação, bootstrap e recuperação

1. **Verificar.** C obtém evidência primária consistente e verifica schema,
   integridade SQLite, HMAC e vínculo dos eventos pela fronteira aprovada.
   Consulta B por um canal fora do controle de A. Autentica a origem e
   confere instalação, chave, época, atualidade e posição mínima. Confere
   finalidade, assinatura, predecessor/histórico, sequência, compromisso
   local e cache sobre um estado consistente. Guarda
   diagnóstico externo à trilha examinada. Um verificador cujo software
   ou pin esteja comprometido não produz evidência confiável.
2. **Interpretar o diagnóstico existente.** `VERIFIED` exige coincidência
   nas verificações aplicáveis. `DIVERGED` cobre cadeia incompatível ou
   compromisso divergente. `ROLLBACK_DETECTED` cobre histórico primário
   inferior ao confirmado. `CHECKPOINT_INVALID` cobre evidência de
   checkpoint inválida. `INCOMPLETE` cobre pendência, avanço sem conclusão
   ou cache faltante quando a ponta restante coincide. `REFERENCE_UNAVAILABLE`
   cobre falha de leitura, ausência ou autenticação indisponível. Uma ponta
   recebida abaixo do limite confiável deve ser recusada, registrando a causa
   de anti-rollback sem substituir a ponta. `RECOVERY_REQUIRED` conserva
   a semântica existente de recuperação, inclusive backup antigo íntegro.
   Incerteza e indisponibilidade têm diagnóstico distinto de adulteração
   comprovada. O adaptador operacional deverá preservar as causas seguras
   sem criar códigos de estado nesta etapa.
3. **Bootstrap futuro.** O proprietário verifica, fora de A, identidade da
   instalação, domínio custodiante, chave pública por canal independente e
   evidência de que é primeira instalação. Aprova a gênese HMAC verificada
   em sequência zero. B registra vínculo, época, âncora e início aceito.
   C recebe pin e estado mínimo por canal separado da evidência examinada.
   Preservar registro da decisão e da ponta fora de A, com cópia de recuperação
   também separada. Instalação cadastrada, registro de origem inconsistente,
   diretório anterior sem âncora ou evidência incompleta interrompem a
   adoção. O vínculo entre instalação, cadeia e autoridade permite recusar
   cadeia paralela assinada para outra instalação. A port cotidiana não
   tem bootstrap.
4. **Rotacionar e revogar.** Aprovada pelo proprietário, a rotação preserva
   sequência, digest anterior, vínculo da instalação e chaves públicas
   históricas, com transição verificável e novo pin estabelecido fora de A.
   A rotação HMAC segue P1/P2, mantendo verificabilidade histórica. Em
   suspeita de comprometimento, bloquear o emissor e delimitar a última
   ponta independentemente comprovada, com evidência de época e revogação.
   Validar a transição por autoridade independente da credencial suspeita.
   Sem delimitação confiável, congelar o intervalo afetado. Perda de
   credencial de cliente exige revogação e reemissão, preservando a ponta.
5. **Recuperar.** Restaurar primeiro em cópia. Verificar manifesto, cadeia,
   ponto e pendência diante da âncora independente mais recente comprovável.
   Um backup anterior permanece evidência histórica. Se B for perdido,
   recuperar somente quando for possível comprovar a ponta aceita mais
   recente e a continuidade usando evidências preservadas fora do ambiente
   perdido. Uma cópia íntegra com intervalo posterior incerto tem valor
   histórico e deixa o gate fechado. Troca de dispositivo ou migração Windows→Linux exige
   aprovação de vínculo, provas da custódia no destino e validação antes
   de qualquer substituição. Se a continuidade for insanável, preservar a
   trilha antiga e a incerteza. Somente autorização humana pode iniciar
   uma cadeia identificada separadamente, sem atestar continuidade anterior.
   Preservar recusa de recuperação automática de journal e de replay de
   INTENT/RESULT. [Protocolo de preservação e recuperação](AI_AND_LLM.md#r4-f--p5--preservação-backup-e-recuperação-isolados--2026-11-16).

### Indisponibilidade e evidência administrativa

- Consultas comuns e Engines determinísticos seguem seus próprios gates.
  Consultas de evidências antigas podem apresentar a posição e a data da
  última verificação com a limitação explícita. Uma cópia local conserva
  valor diagnóstico. A leitura como atual exige confirmação independente.
- Com B ou rede indisponível, referência faltante/antiga, acesso recusado,
  assinatura inválida, divergência, pendência ou falta de aceitação, o
  requisito P5 fica insatisfeito. Recusar a operação protegida que depende
  dessa verificação, bloqueando dispatch quando o INTENT não for confirmado
  e a publicação de sucesso se o RESULT não for confirmado. Preservar a
  incerteza se a execução já ocorreu. Retorno exige confirmação atual e
  revalidação dos demais gates. Ativação exige decisão humana específica.
- Registrar em B e, para verificação, em C, somente metadados necessários.
  Identificar operação (solicitação, aceite, rejeição, consulta, divergência,
  autenticação, rotação/revogação, recuperação, rollback, interrupção e
  retorno), resultado, papel/identidade técnica, vínculo, UTC, digest e
  posição indispensáveis. Preservar a evidência externa a A de eventos
  administrativos e limites de sequência. Se B estiver inalcançável, a
  observação de falha em C não certifica alteração em B. Usar allowlist
  e manter essas evidências fora de telemetria remota e de conteúdo pessoal.
  Retenção e capacidade de B/C, cópias e frequência de checagem são decisões
  operacionais pendentes. Os limites P4 se aplicam ao sink existente.

### Ameaças e evidências futuras

Cada item delimita ativo e adversário, controle existente, exigência operacional,
evidência esperada e limite residual. A evidência existente é isolada.

1. **Evidência primária.** Escrita indevida sobre evento. HMAC e selo P3
   detectam mutação. C valida cópia pelo ponto independente. Alteração
   sintética deve ser recusada. Novos eventos sob credencial válida continuam
   sujeitos aos controles do produtor.
2. **Exclusão de checkpoint.** Escritor apaga cache ou tenta apagar B.
   P5 detecta cache/inventário incompleto. Só B administra sua persistência.
   Testar remoção detectada e exclusão recusada sob A. Disponibilidade
   pode ser afetada.
3. **Checkpoint anterior.** Atacante substitui cache por envelope válido
   antigo. P5 consulta ponta fora do cache. C mantém posição mínima e prova
   frescor. Reapresentar checkpoint antigo deve falhar. Perda de todas as
   âncoras confiáveis impede provar atualidade.
4. **Reescrita da trilha.** Atacante restaura banco ou produz fork com HMAC.
   P5 compara prefixos. B preserva ponta fora de A. Replay de snapshot e
   fork devem dar rollback/divergência. A garantia alcança posições ancoradas.
5. **Replay de assinatura.** Interceptador reapresenta envelope genuíno.
   Domínio, finalidade, predecessor e assinatura restringem seu uso.
   Resposta fresca vinculada e limite preservado são obrigatórios.
   Repetição antiga não deve liberar verificação ou duplicar avanço.
6. **Substituição de B.** Atacante injeta autoridade ou raiz alternativa.
   Fixture reabre com âncora exata. Fixar vínculo, pin e estado mínimo fora
   de A. Uma instância alternativa deve ser recusada. Comprometimento
   conjunto de autoridade e bootstrap fica além da garantia.
7. **Credencial da aplicação comprometida.** Cliente autorizado pode
   solicitar avanço válido. A port exclui bootstrap e chave privada.
   Escopos e revogação limitam leitura/escrita à instalação. Testar recusa de
   administração, assinatura arbitrária, reset e escopo alheio.
   Persistem negação de serviço e propostas de novos eventos.
8. **Chave de assinatura comprometida.** Atacante pode forjar autenticidade.
   Ed25519 e pin pressupõem custódia. Preservar trilha, histórico de
   transições, revogação e âncora independente. Provar recusa de novos
   aceites sob chave revogada. Intervalo sem evidência independente permanece
   incerto.
9. **Verificador comprometido.** Atores locais tentam trocar código, pin ou
   laudo. O teste existente injeta chave confiável. C exige configuração e
   execução segregadas. Alteração sob identidade de A deve ser recusada.
   Comprometimento de C invalida o laudo de C.
10. **Arquivos/SQLite locais.** Processo pode alterar caminhos, journal ou
    raiz. P3 usa identidade, handles, journal e mutex. Validar sob a
    identidade de implantação e correlacionar com B. Testar substituição
    e recuperação contida. Privilégio no host A pode comprometer evidência
    local e impedir o serviço.
11. **Rede indisponível ou interceptada.** Perda/atraso de resposta ameaça
    certeza de aceite. Canal de fixture invalida resposta incerta. Exigir
    canal autenticado com recusa segura. Interrupção e retorno devem
    impedir dispatch indevido e exigir revalidação. Latência afeta operação.
12. **Perda de B.** Falha ou destruição do dispositivo ameaça a ponta.
    P5 valida backup em cópia e âncora conhecida. Exigir recuperação
    independente e atual. Perda simulada deve conter e recuperar somente
    com prova suficiente. Sem posição confiável, a continuidade fica bloqueada.
13. **Rollback de B.** Operador tenta restaurar estado assinado obsoleto.
    Fixture requer âncora exata na reabertura. Preservar posição mínima fora
    do domínio restaurado. Reabertura antiga deve ser recusada. Perda conjunta
    das cópias e do limite confiável impede a confirmação.
14. **Bootstrap incorreto.** Erro humano ou ator troca pin/instalação em
    primeira adoção. Fixture exige gênese zero para bootstrap explícito.
    Validar histórico e canal fora de A. Chave trocada, registro existente
    ou evidência incompleta devem interromper adoção. A primeira vinculação
    depende da confiança no procedimento humano.
15. **Instalação alheia.** Atacante usa evidência autêntica de outro contexto.
    P5 compara store e cadeia. Autenticação deve vincular instalação, port,
    pin, época e credencial. Testar recusa cruzada com assinaturas válidas.
    Erro na identificação inicial requer reconciliação.
16. **Ordem e relógio.** Ator reordena checkpoint, modifica emissão ou relógio.
    P5 assina metadados e usa sucessor e predecessor esperados. Exigir
    proteção contra respostas fora de ordem e tempo inconclusivo. Testar
    lacuna, divergência de digest e atraso, sem aceitar avanço ou sucesso.
    Um relógio isolado não prova atualidade.

### Plano futuro e decisão do proprietário

Antes de nova execução, confirmar recurso de custódia, responsável
administrativo, isolamento de identidades, credenciais por finalidade,
canal de publicação/leitura, inicialização verificável e recuperação
independente. Após autorização específica, preparar ambiente descartável,
realizar bootstrap sintético, publicar referência e verificar de C.
Exercitar adulteração, indisponibilidade, rollback, restauração e isolamento.
Só depois avaliar os gates aplicáveis. Parar se A controlar B ou o pin de C,
se não houver ponta durável e fresca comprovável, se houver conflito de
instalação/época, se restauração retroceder ou se qualquer capacidade
protegida prosseguir sob falha. Nenhuma etapa do plano foi executada.

**Aceitação futura em isolamento.** A lista identifica as provas mínimas
e o resultado esperado em cada caso.

1. Referência válida coincide com trilha, histórico e cache, resultando em `VERIFIED`.
2. Assinatura inválida é recusada com evidência de falha criptográfica.
3. Checkpoint alterado é recusado por assinatura, digest ou inconsistência do cache.
4. Evento primário alterado falha na validação da cadeia.
5. Referência independente alterada falha no pin, assinatura, âncora ou vínculo.
6. Referência ausente impede verificação atual, com diagnóstico distinguível.
7. B indisponível impede verificação atual, com evidência de interrupção.
8. Credencial de leitura inválida recebe recusa, sem exposição de metadados.
9. Escrita sem escopo recebe recusa e deixa a ponta confirmada inalterada.
10. Tentativa de reescrita retroativa recebe recusa auditável e não muda a ponta.
11. Referência antiga é recusada diante da posição mínima confiável.
12. Ordem incorreta ou resposta fora de ordem não avança a ponta.
13. Repetição idêntica recupera o mesmo aceite, sem novo avanço; conflito é recusado.
14. Falhas parciais antes/depois do commit ou aceite preservam o estado verificável, sem recibo de sucesso indevido.
15. Rotação autorizada preserva o histórico e comprova a transição.
16. Revogação bloqueia uso futuro da chave afetada, preservando prova histórica.
17. Recuperação em cópia preserva a última posição comprovável, sem promover backup antigo.
18. Troca de instalação exige vínculo e validação explícitos, com a trilha antiga identificável.
19. Produtor/publicador não podem usar a chave B, apagar história, editar pin ou reancorar.
20. Reabertura preserva verificação da cadeia e a posição mínima.
21. Contexto de outra instalação é recusado, ainda que assinado corretamente.
22. Falhas deixam os gates fechados e mantêm zero dispatch/publicação indevidos. Funções independentes seguem seus contratos.

**Prontidão, em ordem.** `CONTRATO PROPOSTO` era o estado em 20/11/2026.
`CONTRATO APROVADO` exige aceite explícito do desenho e dos riscos.
`PROVISIONAMENTO AUTORIZADO` exige escopo e permissão próprios.
`PROVISIONADO` exige configuração efetiva sob esse escopo.
`VALIDADO EM ISOLAMENTO` exige revisão das evidências acima.
`PRONTO PARA ANÁLISE DE ATIVAÇÃO` exige custódia, operação, recuperação,
gates R4-C/F e requisitos de finalidade/provedor comprovados.
`ATIVAÇÃO AUTORIZADA` exige nova decisão expressa e gates aplicáveis
satisfeitos. Evidência sintética e aceite contratual mantêm estados distintos.

**Decisão recomendada em 20/11/2026.** Aprovar o contrato lógico com B em dispositivo local
distinto, condicionado à confirmação de recurso, administração e credenciais
segregadas. Confirmar responsável pelo bootstrap, rotação/revogação, cópias e
recuperação, acesso de C e manutenção. Aprovar publicação monotônica com
aceite durável verificável, verificação fresca e recusa durante indisponibilidade.
Aceitar explicitamente custo do dispositivo, manutenção e risco residual
de perda e privilégio em B/C, antes de definir um provisionamento isolado em
autorização própria. A disponibilidade de outro dispositivo ou domínio
administrativo ainda não está confirmada. Na sua ausência, conservar o
bloqueio. Avaliar segregação no mesmo dispositivo somente se o proprietário
confirmar o modelo de ameaça e houver prova de isolamento suficiente para a
ADR-030. Qualquer redução da garantia exige reconciliação específica.

R4-F operacional segue bloqueada, Perfil C permanece sem provisionamento,
R7 e Portfolio Intelligence continuam bloqueados e as políticas de IA LIVE
permanecem vigentes. P1–P5, Engines, backlog FIN-01 a FIN-12 e o encerramento
delimitado da Jornada B conservam seus registros. A proposta e as referências
foram revisadas documentalmente, sem teste novo ou mudança operacional.

## 2026-11-18 — R4-G, fronteira Gemini simulada reconciliada

Autorização expressa restrita à composição certificada offline. A factory exige
MockTransport exato e credencial fictícia, sem permit. A validação verifica os
clientes reais do SDK, transporte e mounts, além do tipo exato do adapter.
O consumidor exige P5, recibo opaco e consentimento vinculado. Apenas contexto
certificado sintético completo, com fontes/versionamento aprovados, pode usar
INTERNAL no laboratório. Contextos manuais ou outra identidade são recusados.

O runtime mantém INTENT antes da tentativa, preservação antes do SDK, validação
canônica e factual obrigatória e RESULT antes da publicação. A linguagem do
resumo é finita e derivada dos fatos. Texto novo/contraditório, garantia ou conselho
não passa por ter campos estruturados corretos. AI_AND_LLM.md contém o contrato.
Os testes bloqueiam transportes externos e consultam somente storage descartável.

O caminho LIVE existente conserva sua fixture e seus permits próprios. Nenhuma
autorização operacional, conta, segredo ou dado financeiro foi utilizado.
Custódia P1/P2, P3/P4/P5, Perfil C ainda não provisionado, R7 e 10.5-B conservam
os gates. SDK simulado não comprova qualidade, disponibilidade, preço ou privacidade
de um serviço real. A autorização LIVE futura exige vinculação explícita desse
contexto ao contrato laboratorial, preservando o bloqueio financeiro operacional.

## 2026-11-17 — Perfil C aprovado como arquitetura-alvo

O proprietário aprovou expressamente o Perfil C de custódia independente para
futura operação de IA com dados pessoais. O adendo ADR-030 em DECISION_LOG.md
formaliza referência monotônica, assinatura sob custódia independente, proteção
contra substituição conjunta pela aplicação, continuidade, atualidade e recusa.
A escolha permanece portável. Perfil B conserva seu estado não aprovado.
Serviço, identidade adicional, DPAPI, pipe, Docker, chaves e autoridade operacionais
continuam sem provisionamento autorizado. O1–O5 concretas permanecem pendentes.

A autorização separada R4-G abrange somente preparação e SDK/transporte simulado.
O consumidor de Planning e o runtime com P5 continuam Fake-only. O adapter
Gemini continua vinculado à fixture compacta anterior. Seus guards foram
exercitados e preservados. O validador factual atual exige representação fechada,
inclusive prosa. A aceitação futura de paráfrases exige reconciliação explícita
desse contrato. Nenhuma dessas limitações foi removida para produzir um dry-run.

Foram usadas somente chaves fictícias, fixtures descartáveis, rede externa
bloqueada nos testes e documentação pública do fornecedor. Credenciais privadas,
permits operacionais, bancos financeiros, ACLs operacionais, Engines e certificados
foram preservados. R4-F operacional, R4-G LIVE, R7 e 10.5-B conservam seus gates.

## 2026-11-17 — proposta de ameaça proporcional e confiança P5

Esta proposta pertence a R4-F / Jornada C e depende de decisão do proprietário.
O produto permanece mono-usuário/local-first. A classificação abaixo distingue
o que foi exercitado em fixtures do que exige custódia operacional independente.

| Classe de ameaça | Proteções e evidências existentes | Risco residual e consequência |
|---|---|---|
| Falhas acidentais, interrupção, corrupção, I/O, backup antigo, perda de resposta ou chaves | SQLite transacional/FULL, HMAC, INTENT/RESULT, PREPARED, checkpoint Ed25519, backup verificável e recusa de estados inconclusivos. Reabertura e perda de resposta exercitadas sinteticamente. | Dispatch e publicação dependem da evidência obrigatória. Perda de chave/âncora impede continuidade. INTENT sem RESULT conserva incerteza e exige reconciliação. Reinicialização real da máquina não foi validada nesta tarefa. |
| Processo comum fora das identidades autorizadas, substituição de banco/cache e rollback | P1/P2 verificam custódia Windows. P3 fixa identidades/handles. P5 compara cadeia com referência preservada. Banco antigo com HMAC válido e cache antigo foram recusados em fixtures. | A garantia depende de conservar a referência e sua autoridade fora do alcance desse processo. Processos hostis sob a identidade autorizada pertencem à classe seguinte. |
| Comprometimento da identidade do aplicativo e material acessível | Referência e chave de assinatura sob custódia independente podem proteger a posição já confirmada e impedir seu retrocesso. ReferencePort exclui bootstrap/reset e chave privada. | Processo separado sob o mesmo SID não comprova esse isolamento. Substituição conjunta de banco, checkpoint e âncora confiável não é detectável apenas por assinaturas locais. Um cliente autorizado comprometido ainda pode provocar indisponibilidade ou propor novos estados. Perfil B exige aceitação expressa dessa limitação e reconciliação P5 antes de uso pessoal. |
| Administrador hostil, host integralmente comprometido ou restauração completa | P1/P2 reconhecem SYSTEM/Administrators como exceções privilegiadas. Uma referência confiável preservada fora do estado comprometido pode permitir diagnóstico posterior. | A proposta local não promete resistência absoluta a essa classe. Sem referência independente preservada, a atualidade do histórico não pode ser reconstruída por assinatura. Recuperação permanece contida. Nenhuma solução externa/hardware foi imposta. |

Perfil C é o alvo mínimo recomendado para conservar integralmente a garantia
P5 de referência fora da autoridade do writer na operação com dados pessoais.
O alvo define uma propriedade de confiança, sem escolher serviço Windows, conta,
TPM, transporte, contêiner ou fornecedor. O mecanismo operacional continua pendente.
Perfil B oferece proteção condicional contra falhas e alterações enquanto sua
âncora for preservada, com a ameaça da mesma identidade explicitamente residual.
Sua adoção depende de aprovação específica de risco e compatibilidade contratual.
Os testes Fake não aprovam B ou C para operação. O1–O5 conservam seus estados.

O laboratório sintético de modelo real tem contrato próprio em
R6-AI-PLANNING-03/R4-E e protocolo R4-G. Ele mantém auditoria durável, finalidade,
permit laboratorial delimitado, consentimento e fixture fixa. A composição P5 de
Planning continua Fake-only. A custódia operacional C é um gate do uso pessoal
desse perfil. A avaliação sintética separada conserva seus próprios gates,
conforme AI_AND_LLM.md, sem autorização LIVE nesta execução.

## 2026-11-17 — fronteira P4 de observação e avaliação

O desacoplamento autorizado conserva a custódia P1/P2, leases/mutex P3, reserva
INTENT/RESULT P4, HMAC, referência P5 e guards do sink. Observações tipadas são
metadados de medição, sem autoridade para liberar uma raiz ou um dispatch.
Ausência/falha de observador válido produz recusa e UNAVAILABLE no sink.
Dois cenários sintéticos comprovaram zero dispatch Fake nessa condição.
As verificações nativas mantiveram custódia, arquivos auxiliares e concorrência.
ACLs alteradas nos testes ficaram exclusivamente nas fixtures temporárias próprias.

A política pura foi exercitada com APIs nativas e I/O proibidos. Essa evidência
não certifica backend Linux, contêiner, persistência operacional ou independência
da autoridade P5 sob o mesmo SID. O perfil mono-usuário proposto conserva esses
gates, O1–O5 sem aprovação e operação de IA bloqueada. Nenhum provedor, permit
operacional, dado financeiro, chave real ou diretório operacional foi utilizado.

## 2026-11-16 — fronteira de implantação e propostas O1–O5

O proprietário reafirmou aplicação mono-usuário/local, com portabilidade futura
Windows/Linux. P1/P2 permanecem aprovadas para o backend Windows existente.
Serviço dedicado, SID adicional, ProgramData, named pipe, DPAPI e novos orçamentos
O1–O5 continuam propostas. A recomendação anterior não é aprovação de implantação.
AI_AND_LLM.md registra as lacunas concretas de portabilidade e os gates de IA.

Monousuário conserva autenticação, titularidade, auditoria durável e falha fechada.
P5 continua condicionada à referência independente confiável. Alterar o modelo
de ameaça ou reduzir essa garantia exige decisão explícita. O amadurecimento de
adaptadores Windows não cria dependência geral de serviço Windows para as
funcionalidades determinísticas. Docker permanece no escopo futuro de 10.11.
R4-F operacional, R7 e Portfolio Intelligence conservam seus gates. Nesta revisão,
as mudanças são exclusivamente documentais, sem testes ou ações operacionais.

## 2026-11-16 — P5, preservação e recuperação sintéticas

O proprietário autorizou P5 em armazenamento descartável, com checkpoints,
manifestos, backup consistente e diagnóstico. AI_AND_LLM.md detém o contrato.
O signer e a âncora da autoridade ficam separados do writer por uma port restrita
e chave pública fixada. Os testes usam outro processo e domínios de diretório
distintos. O inventário autenticado da âncora inclui ponta e PREPARED.

Uma cópia local de certificado não concede continuidade. Comparação com a
referência confiável detecta rollback e divergência. A confirmação externa,
cache durável e revalidação precedem o recibo. Falha de transição, referência,
custódia ou confirmação impede dispatch. P5 recusa journal preexistente antes
da abertura SQLite e preserva evidências. Não existe reparação ou replay automático.

56 testes distintos passaram. SQLite backup, integrity_check, HMAC, SHA-256 por handle e
manifesto Ed25519 foram exercitados. Backup antigo íntegro não autoriza retorno
à posição anterior. Restauração cria uma cópia contida, mantendo INCOMPLETE ou
RECOVERY_REQUIRED e a necessidade de reconciliação/promoção explícita.
Nenhuma rotina remove histórico, material HMAC ou registros por idade.

Limpeza restrita às nove raízes sintéticas comprovadas por manifestos exclusivos,
identidade e hash do marcador, mais o runner desta execução. As 29 raízes antigas,
.pytest_tmp e artefatos preexistentes foram preservados.

A independência demonstrada é lógica, com autoridade viva em outro processo.
Mesmo SID, host comprometido, perda da âncora atual e substituição de toda a
autoridade permanecem limitações. Custódia, transporte e durabilidade operacionais
dependem de decisão específica. Zero LIVE, permits operacionais, dados financeiros
reais ou alterações de ACL operacional. Certificados e Engines foram preservados.
Provisionamento real, R4-F operacional, R7 e Portfolio Intelligence continuam
bloqueados. Esta autorização não aprovou arquivamento/descarte operacional.

## 2026-11-16 — P4, retenção e capacidade em armazenamento sintético

O proprietário aprovou retenção-alvo de 24 meses civis, limite de 1 GiB e alerta
de 80%, com preservação de eventos/chaves e tratamento posterior em P5.
AI_AND_LLM.md possui o contrato de configuração V2, admissão, reserva e limites.
Configurações V1 conservam o contrato anterior. P4 exige P3 explícita e continua
restrita às capacidades descartáveis. Nenhuma existência de pasta habilita IA.

O controle mede arquivos/alocação/volume, aplica a janela SQLite e reserva
RESULTs sob o mesmo mutex/transação. Reservas derivam de INTENTs HMAC pendentes.
Falha anterior à confirmação conserva zero Fake dispatch. Falha final após
execução sintética conserva o INTENT e recusa sucesso confirmado. Nenhum fallback,
replay, remoção de evidência ou descarte de chave foi introduzido. O alerta
de ocupação é independente da autorização e não contorna insuficiência de reserva.

59 testes distintos passaram. A restauração excessiva de mocks numa fixture foi
corrigida, com bloqueio do socketpair local pelo audit hook na tentativa inicial.
Execuções finais tiveram zero rede inesperada. Os testes usaram chaves fictícias,
sem LIVE, permits operacionais, leitura financeira ou alteração de ACL real.
Nove raízes desta execução foram verificadas e removidas por manifestos exclusivos,
com preservação das 29 raízes históricas e .pytest_tmp. Material de rotação foi
gerado aleatoriamente nas fixtures, sem chave constante acrescentada ao repositório.
P1/P2, P3, certificados, Health/Pierre, Engines e configuração operacional foram
preservados. O diretório real permaneceu sem provisionamento por esta execução.
P5, habilitação operacional, R7 e Portfolio Intelligence mantêm os gates.

## 2026-11-14 — P3, fronteira privada validada em isolamento

O proprietário autorizou modelar %LOCALAPPDATA%\FinAnalytics\security\ai-audit,
implementar validação read-only e testar provisionamento somente em fixtures.
AI_AND_LLM.md é o proprietário do contrato de armazenamento, herança, handles,
journal e limites. P1/P2, SID efetivo, SYSTEM, Administrators e Authz foram
reutilizados. O carregador privado V1 conserva custódia e chaveamento existentes.
A raiz P3 é exclusiva para banco de auditoria e seu journal DELETE, com chaves
em diretório separado. A composição explícita mantém a exigência de capacidade
descartável e não pode habilitar o caminho real.

101 casos distintos passaram. Testes nativos incluem junction, herança efetiva,
handles contra rename, hardlinks, journal e coordenação por mutex entre processos.
Erros de espaço/I/O e alguns estados de owner/filesystem foram injetados.
INTENT confirmado continua obrigatório antes do dispatch sintético. Nenhum
fallback de armazenamento, replay ou reparo foi introduzido. HMAC local conserva
a limitação de rollback integral. Administradores, processos hostis do mesmo SID
e ataques privilegiados permanecem fora da garantia.

Manifestos exclusivos identificaram dez raízes próprias, removidas com prova
de identidade e hash de marcador. As 29 raízes anteriores foram preservadas.
Não houve provisionamento/inspeção do diretório operacional, alteração de ACL
real, leitura financeira, chamada LIVE ou permit operacional. Health/Pierre,
certificados, Engines e configuração persistente foram preservados. P4/P5,
provisionamento real, dispatch operacional, R7 e Portfolio Intelligence mantêm
os respectivos gates. Esta etapa não encerra R4-F operacional.

## 2026-11-14 — validação Gemini isolada, sem ativação operacional

O proprietário autorizou instalar o SDK declarado e dependências estritamente
necessárias em venv descartável. Isolamento explícito desabilitou .env e removeu
credenciais ambientais dos provedores apenas no processo de testes. JWT e dados
de configuração foram sintéticos. Configurações operacionais permaneceram intactas.
O plugin opcional de pytest bloqueia HTTPTransport real, DNS e sockets; audit hook
também recusa conexão que escape dos mocks. Socketpair de wakeup Windows é a única
exceção local síncrona. Tentativa inesperada torna a execução malsucedida.

43 testes Gemini, 29 Planning Gemini e um F1 direcionado passaram. Os guards
nativos continuaram ativos, inclusive com recusa de custódia antes das chaves
e zero dispatch no caso negativo. As ACLs provisionadas pertencem às fixtures.
Zero chamadas LIVE ou uso de permits operacionais. Nenhuma alteração de produção.
Limpeza verificada removeu venv e 63 raízes manifestadas. Outras 29 raízes ficaram
preservadas após perda do primeiro manifesto durante diagnóstico, conforme
CURRENT_STATE.md. .pytest_tmp e artefatos preexistentes foram preservados.
P3/P4/P5, dispatch operacional, R7 e Portfolio Intelligence mantêm seus gates.

## 2026-11-14 — P1/P2 e validador Windows read-only

O proprietário aprovou SID efetivo do processo, SYSTEM e Administrators como
lista de confiança, verificação nativa de direitos efetivos e testes de ACL em
fixtures temporárias próprias. O carregador passa a exigir custódia antes de ler
chaves e repete a verificação nas operações existentes de assert_current.
AuthzAccessCheck avalia direitos, grupos e deny; ACEs de semântica não suportada
falham fechado. AI_AND_LLM.md é o proprietário do perfil técnico e suas limitações.

A leitura mantém handles sem share-delete, arquivo sem share-write, verifica
reparse/identidade/caminho e reavalia descritores antes de devolver bytes.
Não há função de alteração de ACL no código de produção. A preparação de ACL
fica somente nos testes, protegida pela capacidade de raiz descartável existente.
Arquivo, diretório privado protegido e pai imediato são avaliados; ancestrais
superiores permanecem fixados durante a leitura, sem promessa de custódia global.
Administradores e processos hostis do mesmo SID estão fora da garantia.

191 testes da seleção nativa/F1/CF/R4 passaram. A integração comprovou recusa
antes de decodificar chaves e zero dispatch quando a ACL deixa de satisfazer o
perfil, mesmo mantendo o conteúdo. As regressões SDK adicionais continuam
pendentes por ausência de google-genai, sem rede, LIVE ou instalação de pacotes.
P3/P4/P5, armazenamento e recuperação operacionais continuam sem aprovação.
ACLs e artefatos operacionais, certificados, Health/Pierre e Engines preservados.
R4-F operacional e os gates R7/10.5-B permanecem bloqueados.

## 2026-11-13 — transferência transitória de cenário declarado Planning → FIRE

Autorização expressa limitada à repriorização determinística de 10.R6 e testes
sintéticos. O contexto reutiliza o provider React comum, associado ao usuário e
ao token da sessão. Troca de identidade/token, logout e expiração descartam a
proposta. O formulário FIRE é recriado por identidade e removido na expiração.
Refresh perde o estado. Sair do FIRE descarta proposta pendente.

A transferência exige origem USER_PROVIDED_SCENARIO e confirmação antes de aplicar.
A revisão informa substituições e modalidade de destino. Não há gravação backend,
valores na URL, armazenamento browser da transferência ou cálculo automático.
O backend mantém toda validação financeira e autenticação existentes.
Certificados Health/Pierre, ledger, configurações operacionais, Engines, R4,
LIVE, dispatch, permits, importações, push e deploy permaneceram fora da execução.
O E2E utiliza harness com SQLite restrito à raiz descartável e navegador isolado,
com destinos permitidos apenas no frontend3004/backend8082 sintéticos.

Na demonstração manual de 13/11/2026, o mesmo harness existente restringiu SQLite
à raiz descartável. Identidade e premissas foram exclusivamente sintéticas.
O proprietário navegou e autenticou manualmente, confirmou a revisão e relatou
resultado com edição do aporte preservada. Classificação expressa ACEITO COM
AJUSTES ESTÉTICOS FUTUROS, registrada como evidência manual do proprietário.
Nenhum navegador pessoal foi controlado ou inspecionado pelo agente.
Serviços temporários 3004/8082 encerrados e 8084 sem listener. Configuração de
processo manteve Health/emissão false. Sem alterações produtivas, certificados,
Engines, banco operacional ou novas permissões. Não houve nova instrumentação
de contagem HTTP ou SQL. Os gates R4-C/F, R7 e 10.5-B conservam seu estado.

## 2026-11-13 — nova janela autorizada com um único GET financeiro

O proprietário confirmou ausência de clique na janela anterior e autorizou uma
nova ativação imediata, sob os mesmos limites. O preflight V1 bloqueou conexão
SQLite por audit hook. A sessão usou o CLI e o observador existentes, com ambiente
temporário antes dos imports, autenticação manual e certificado exclusivo Health.

Um POST 200 e um GET 200 foram recebidos. Quatorze HEADs e um OPTIONS não
acrescentaram GET financeiro. A referência transcrita pelo proprietário ficou
indisponível por INVALID_AMOUNT. Não foram capturados credenciais, JWT, valores
pessoais ou corpo financeiro. CURRENT_STATE.md registra duração e proveniência.

Após a observação, parada graciosa encerrou o processo e fechou a autorização
em menos de cinco minutos. HEAD 503 foi observado durante o encerramento e TCP
foi recusado após a saída. Certificados Health/Pierre, instalação e configuração
mantiveram hashes. Flags persistentes Health/emissão false e seleção Health ausente.
Mode=ro, query_only, authorizer e autenticação sem update_last_login preservados.
Total_changes e last_login_at não receberam medição operacional adicional.
O proprietário confirmou a remoção da referência, o estado desligado sem cópia
e a aceitação visual desta demonstração. Evidência manual relatada, sem inspeção
do navegador pelo agente. A aceitação cobre o cenário INVALID_AMOUNT apresentado.
Nenhuma configuração persistente, certificado ou geração foi alterado.

## 2026-11-13 — encerramento da única janela autorizada sem tráfego Health

A confirmação manual de interface e data precedeu a única ativação operacional
do observador corrigido. O preflight V1 utilizou audit hook proibindo conexão
SQLite. O filho recebeu flags temporárias antes dos imports e passou pelos guards
do CLI oficial. CURRENT_STATE.md contém horários e evidências sanitizadas.

O prazo automático encerrou a janela sem força e fechou a autorização. Os recibos
registraram zero HEAD, POST e GET nos endpoints Health. Não houve JWT, referência,
consulta financeira ou escrita financeira produzida pelo fluxo desta sessão.
Não houve nova leitura financeira para provar ausência de escrita. A preservação
de last_login_at não foi medida, pois não ocorreu autenticação Health.

Hashes de Health, Pierre, instalação e configuração local coincidiram antes/depois.
Validação V1 posterior permaneceu aceita. Flags persistentes Health/emissão false,
seleção Health ausente, porta 8084 sem listener e conexão TCP recusada. O conteúdo
privado e os recibos temporários permaneceram fora do Git. Nenhuma configuração
persistente foi alterada. A avaliação visual humana continua pendente.

Esta autorização de tentativa terminou com o encerramento. Uma nova ativação real
exige autorização específica. O relato manual da ausência de tráfego é a próxima
evidência pendente, sem pressupor falha de CORS, autenticação ou transporte.

## 2026-11-13 — supervisão temporária com configuração anterior aos imports

A autorização cobre correção do observador, prova sintética com socket real e
uma única tentativa operacional condicionada ao gate humano. O procedimento
separa supervisor externo e filho dedicado. O pai usa biblioteca padrão e define
o ambiente transitório antes de iniciar Python. O filho chama o CLI oficial, sem
substituir autenticação, verificador, guards ou configuração persistente.

Certificado é selecionado por ambiente. Senhas, JWTs e conteúdo de certificados
não entram em argumentos ou recibos. A camada de contagem não lê corpos HTTP ou
headers privados. Conta todo GET recebido ao endpoint, inclusive negativas,
e interrompe duplicidade ou data diferente de 2026-11-12. HEAD/OPTIONS não são GET.

O prazo é supervisionado fora do processo HTTP e pelo próprio filho. Parada
graciosa ocorre com margem antes do limite. A contingência de término de árvore
é exclusiva do processo criado e só se aplica se a parada graciosa falhar. Os
testes com socket real demonstraram encerramento automático sem essa contingência.

Em testes, a prova de raiz descartável é herdada e toda abertura SQLite é
restrita a essa raiz. Identidade, certificado, autenticação e janela foram reais
no mecanismo V1, com dados exclusivamente fictícios. O HEAD não abriu SQLite,
POST não fez GET, e uma consulta explícita produziu apenas um GET. A configuração
persistente permaneceu preservada. Os gates operacionais e a avaliação humana
continuam descritos em CURRENT_STATE.md, sem ativação automática por esta correção.

## 2026-11-12 — recusa de startup preservada na tentativa visual manual

O proprietário autorizou nova tentativa com navegação e senha manuais, sem
Computer Use, uma janela de cinco minutos e um único GET Health. A preparação
de serviços convencionais foi realizada antes do gate. O login convencional foi
relatado como ação manual do proprietário e pode ter atualizado last_login_at.
Sua ausência de escrita não foi presumida ou atribuída ao fluxo Health.

O observador transitório do agente antecipou a importação de Settings, antes de
o CLI existente definir a habilitação local. O guard recusou o startup com Health
desligado em memória. Não houve janela Health, listener 8084, autenticação Health,
JWT ou consulta financeira. A configuração persistente não foi alterada.

O procedimento transitório foi corrigido para respeitar a ordem do CLI e testado
com configuração fictícia e servidor sem socket. Não houve alteração de emissor,
guarda, autenticação, certificado, geração ou código produtivo. A recusa encerrou
a tentativa. Não foi usada nova invocação operacional para testar a correção.

Os serviços temporários iniciados pelo agente foram encerrados. Health e emissão
convencionais permanecem false e a seleção Health persistente ausente. As evidências
e os limites da validação pertencem a CURRENT_STATE.md. Nova execução real requer
autorização própria e preflight atualizado. A aceitação visual humana segue pendente.

## 2026-11-12 — disponibilidade por HEAD e consulta financeira explícita

O proprietário autorizou corrigir a separação de sondagem e leitura, com código
e testes descartáveis. Demonstração real, certificados operacionais, dados reais,
emissão e ativação persistente ficaram fora desta etapa. Resultados exatos e estado
final pertencem a CURRENT_STATE.md.

### Contrato da disponibilidade

HEAD /api/v1/planning/goals/budget-context possui handler próprio na aplicação
dedicada. Consulta somente o objeto HealthOperationalSession em memória, seus
prazos UTC/monotônico e as condições de configuração já existentes. Não abre
SQLite, lê certificados, autentica usuário, emite JWT, consulta fontes ou renova
a janela. Não encaminha para o handler GET. POST e GET conservam integralmente
as verificações financeiras e criptográficas existentes.

O HEAD retorna 204 e X-Health-Session na janela ativa. O identificador público
mantém sua semântica de janela e não constitui credencial. Inatividade ou pré-condição
indisponível retorna 503, sem identificador. Cliente fora do loopback ou Origin
fornecido fora das duas origens locais retorna 403. Todas as respostas HEAD têm
corpo vazio e no-store. HEAD sem token pode revelar somente disponibilidade e
identificador da janela. Não confirma a titularidade ou autoriza consulta financeira.

CORS admite HEAD/GET/POST e o middleware trata OPTIONS de preflight. A allowlist
continua http://127.0.0.1:3000 e http://localhost:3000, com exposição de
X-Health-Session. O bind permanece loopback. Não foram introduzidos wildcard,
proxy, cookies de sessão, redirecionamento ou novos destinos.

### Contagem e ação financeira

Conectar, polling e verificação de janela anterior à cópia utilizam HEAD.
O prazo conhecido é aplicado pelo timer local e a expiração da janela é respeitada
também pelo handler HEAD.
A autenticação de senha por POST não dispara GET. O usuário precisa acionar
Consultar referência Health. Uma ref local impede execução duplicada antes do envio.
Render e falha não repetem a consulta. GETs não têm retry automático.
Troca de contexto, encerramento e remontagem exigem conexão/autenticação explícitas
antes de qualquer nova ação. Nenhum limite global permanente foi criado.

O harness descartável conta HTTPs recebidos antes dos guards, inclusive GET 401/403/503,
sem filtrar Authorization ou sucesso financeiro. O contador não faz parte do serviço
operacional. Recibos guardam apenas totais por método e marcos de teste sanitizados.
Os testes comprovam que HEAD e POST não incrementam GET e que a consulta explícita
incrementa exatamente uma vez, mantendo o total durante polling e encerramento.

JWT Health continua somente em memória, vinculado à janela, sem refresh e com prazo
máximo de quinze minutos limitado pela janela ativa. Login convencional e Pierre
conservam suas fronteiras. INVALID_AMOUNT mantém null, zero legítimo permanece
distinto, cópia segue elegibilidade e confirmação, e USER_OVERRIDE/R6.5 continuam
sob comando do usuário. Nenhum Engine ou Read Model foi alterado.

HEAD informa liveness da janela. A autorização completa permanece no POST e GET.
Detecção externa depende do intervalo de cinco segundos, timeout de dez segundos
e agendamento do navegador. Primeira negativa descarta token e referência. A limpeza
do navegador não é apresentada como revogação do JWT ou encerramento do servidor.
As flags reais continuam false e o caminho Health persistente ausente. Certificados,
geração e configurações operacionais foram preservados. Nova demonstração real
depende de autorização própria e preflight, mantendo a avaliação humana pendente.

## 2026-11-12 — limite HTTP da demonstração visual aplicado no preflight

A autorização específica da primeira demonstração visual real limitou a execução
a uma sessão de cinco minutos e no máximo um GET ao endpoint Health, contando
também respostas de erro. O preflight respeitou essa definição antes de ativar
qualquer processo dedicado. Evidências e resultados pertencem a CURRENT_STATE.md.

O transporte atual usa GET ao endpoint financeiro tanto para sondagem sem JWT,
esperando 401/X-Health-Session, como para leitura autenticada. A interface também
repete sondagens enquanto conectada. A ausência de acesso às fontes no 401 está
preservada, mas não exclui esse HTTP GET da contagem autorizada desta demonstração.
O fluxo atual ultrapassaria o limite ao tentar obter a referência após a sondagem.

O bloqueio ocorreu antes de autenticação, consulta ou ativação. A verificação V1
do certificado autorizado aconteceu em processo isolado de preflight, sem abrir
SQLite ou ligar Health. Não houve envio de credenciais, JWT, acesso a fatos ou
escrita financeira. Configurações persistentes, certificados, geração e serviços
foram preservados. Health e emissão permanecem desligados. Não foi feita alteração
de código para contornar a falha, supressão ad hoc de sondagem no navegador ou
reclassificação de um GET 401 para escapar do limite expresso.

A remediação proposta para autorização separada é sondagem por método sem GET
financeiro, como HEAD dedicado, com validação da janela, origens locais e
X-Health-Session, sem consultas às fontes. Ela exige teste descartável de contagem
HTTP do fluxo completo antes de nova demonstração. A proposta não altera os guards
ou contratos vigentes nesta tarefa. Aceitação visual humana permanece pendente.

## 2026-11-12 — transporte visual Health e sessão em memória

O proprietário autorizou exclusivamente implementar e testar a integração visual
com armazenamento, identidades e certificados descartáveis. Nova leitura Health
operacional, emissão, revisão privada, geração e ativação persistente permanecem
fora desta autorização. Resultados e verificações pertencem a CURRENT_STATE.md.

### Fronteira do navegador

O cliente Health usa destino fixo http://127.0.0.1:8084 e expõe somente funções
para POST /api/v1/planning/goals/budget-context/session e GET
/api/v1/planning/goals/budget-context com data validada. Não aceita URL do cliente,
não segue redirects, não encaminha cookies nem o JWT convencional. A página deve
estar em http://127.0.0.1:3000 ou http://localhost:3000. A allowlist CORS do servidor
dedicado continua limitada às mesmas origens, métodos GET/POST e headers
Authorization/Content-Type. Não foi criado proxy ou endpoint administrativo.

Senha é solicitada somente após ação de conexão e sondagem disponível. FormData
e campos são limpos ao enviar. O JWT Health fica em ref local, nunca em persistência
do navegador, cache global ou AuthContext. A resposta exige usuário correspondente,
refresh vazio, prazo máximo e claims de finalidade/sessão. A assinatura é autoridade
do backend. Requests usam credentials=omit, cache=no-store e redirect=error.
O servidor dedicado aplica no-store também às negativas.

### Vínculo da janela e autorização

O servidor dedicado exige o scope health.goal_budget.read e session_id exato.
JWT convencional é recusado nessa aplicação antes das fontes. A API convencional
mantém seu contrato fora da aplicação dedicada. O JWT restrito recebe expiração
limitada também pela janela real, sem refresh, preservando a autenticação de senha
e a ausência de atualização de last_login_at. Certificado V1, titularidade,
instalação, geração, conexão, identidade física e universo continuam nos guards
existentes, antes de Smart Context GOAL e HEALTH_SAVINGS_AMOUNT. Pierre mantém
certificado, configuração e capacidades separados.

A resposta 401 de disponibilidade expõe X-Health-Session, derivado do session_id
existente. Esse identificador público não concede autenticação. Ele permite
detectar a substituição da janela sem enviar JWT e sem ler fontes financeiras.
A sondagem conectada exige marcador correspondente, com recusa se ausente.
Somente esse header foi acrescentado aos headers de resposta expostos por CORS.
Não há campo financeiro novo, ampliação da allowlist ou relaxamento de certificado.

Uma sondagem a cada cinco segundos verifica disponibilidade enquanto conectado.
Na primeira negativa, token, referência e cópia são descartados. Timeout é de dez
segundos. Detecção externa depende de rede e agendamento do navegador. Cada cópia
exige nova sondagem da mesma janela. O prazo conhecido é validado por timer e no
clique. Alteração de identidade/data, logout, pagehide e ocultação da aba limpam
o contexto e cancelam respostas antigas. Fechar o cartão limpa somente o navegador.
Revogação efetiva da janela e fechamento do listener continuam responsabilidade
do processo dedicado. Um token limpo do navegador não é declarado revogado.

INVALID_AMOUNT mantém valor null e não fundamenta causa temporal presumida.
Zero legítimo, proveniência, competência e elegibilidade continuam contratuais.
Cópia exige ação expressa e confirmação de substituição, sem cálculo automático.
Uma hipótese já copiada voluntariamente preserva rastreabilidade e edição manual.
Não foram alterados Engines, Read Models ou regras de fechamento.

Testes sintéticos demonstram isolamento de tokens, CORS, recusa antes das fontes,
troca de janela, expiração, Pierre e R6.5. Não representam nova aceitação humana
ou demonstração operacional. Configurações persistentes, certificados privados e
SQLite operacional permaneceram fora das operações desta entrega. As duas flags
continuam false, a seleção Health persistente continua ausente e os servidores
descartáveis foram encerrados. Nova demonstração real exige autorização própria.

## 2026-11-12 — consulta Health real única aprovada com indisponibilidade legítima

O proprietário solicitou explicitamente nova tentativa após a autenticação 401
anterior. A execução manual reutilizou o certificado Health V1 exclusivo e o
emissor JWT existente. O POST read-only retornou HTTP 200, com scope específico,
vínculo à sessão temporária, prazo restrito e ausência de refresh. Os guards
certificados aceitaram a identidade, titularidade e universo nas requisições,
antes das fontes de contexto. Não houve fallback Pierre ou ampliação de capacidades.

Foi executado exatamente um GET Health em 127.0.0.1:8084, para as_of_date=2026-11-12,
finalidade GOAL e fato HEALTH_SAVINGS_AMOUNT. O retorno HTTP 200 apresentou a
referência como INCOMPLETE_OR_UNAVAILABLE, value=null, motivo INVALID_AMOUNT e
eligible=false. O contrato preservou a indisponibilidade e indicou cópia inelegível.
freshness=null não foi interpretado como fechamento temporal ou conciliação.
Não houve consulta adicional, substituição por zero, cópia de orçamento ou R6.5.

Observação passiva registrou context_reads=1, duas conexões mode=ro com
total_changes=[0,0], zero SQL de escrita e zero erros de observação. Dois snapshots
de usuário e last_login_at corresponderam. Esses dados demonstram ausência de
escrita pelo consumidor e mantêm a distinção da Política B para efeitos auxiliares
legítimos de SHM, sem garantir imutabilidade física perante escritores externos.
Hashes de certificados, instalação/geração e .env permaneceram iguais.

A sessão terminou em 3,384629 segundos, dentro dos cinco minutos autorizados.
Autorização fechada, processo nativo encerrado, ausência de processos/listeners
e conexão TCP não estabelecida após o término foram conferidos. Defaults Health
e emissão permanecem false e o caminho Health persistente permanece ausente.
Nenhum processo convencional foi reiniciado ou configuração de CORS alterada.

O valor financeiro exato permaneceu fora dos relatórios e das evidências persistidas.
Nenhuma senha, token ou conta foi registrada. Os horários e referências privadas
dos recibos pertencem a CURRENT_STATE.md. Esta é aprovação técnica do piloto
backend com referência indisponível. A consulta única foi consumida. Ativação
permanente, nova leitura real, diagnóstico financeiro adicional e integração
visual exigem decisões próprias. Não houve emissão, renovação, revogação,
alteração de Engine, importação, LIVE, dispatch, permits, push ou deploy.

## 2026-11-12 — primeira sessão real encerrada na recusa de autenticação

A autorização do piloto foi aplicada em uma sessão temporária localhost, iniciada
manualmente pelo proprietário após entrada local oculta das credenciais. O mecanismo
V1 aceitou o certificado Health exclusivo e os vínculos técnicos do preflight.
O processo utilizou a inicialização existente com --minutes 5 e --port 8084.

O único POST de autenticação retornou HTTP 401. A sessão foi encerrada imediatamente
em 2,535910 segundos, com zero GETs financeiros e zero chamadas ao serviço de contexto
Health. A condição de erro não desencadeou tentativa alternativa, busca operacional
de usuário, renovação de certificado, mudança de guard ou correção de código.

A mesma resposta pública cobre identificador não encontrado e senha inválida.
Sua interpretação permanece limitada a autenticação recusada. O login não emitiu
JWT utilizável. Titularidade e universo não chegaram à validação autenticada da
requisição, e nenhuma fonte Health foi acessada.

Os eventos passivos do processo registraram uma conexão mode=ro, total_changes=0
no fechamento e zero SQL de escrita. Não houve snapshots ORM de usuário para
comparar last_login_at. A comparação indisponível não foi tratada como divergência.
A ausência de escrita atribuível ao consumidor não equivale a imutabilidade
física global do banco, especialmente com escritores externos fora do piloto.

O encerramento do lifespan fechou a autorização. Processo nativo terminado,
ausência de processos/listeners e conexão TCP não estabelecida em 8084 foram
conferidos. Hashes de certificados, .env e instalação/geração permaneceram iguais.
Flags convencionais e de emissão continuam false, caminho Health persistente
ausente. Nenhuma credencial, token, conta, valor ou resposta integral foi registrado
em evidências públicas ou Git. Recibos e horários pertencem a CURRENT_STATE.md.

Retomada exige decisão específica de nova tentativa única após conferir localmente
o identificador de login. Esta autorização não permite retry automático nem
consultas adicionais de diagnóstico. A leitura financeira e a demonstração visual
real continuam pendentes, com o consumidor desligado por padrão.

## 2026-11-12 — autorização do primeiro piloto e bloqueio por entrada pendente

O proprietário autorizou o primeiro piloto real exclusivamente em 127.0.0.1:8084,
com duração máxima de cinco minutos, uma autenticação read-only e uma consulta
GOAL/HEALTH_SAVINGS_AMOUNT para 12/11/2026. A autorização mantém todas as proibições
de escrita financeira, emissão, geração, importação, Engines, LIVE e ativação
persistente. Não concede outros endpoints, períodos ou tentativas financeiras.

O preflight verificou o certificado Health existente pelo V1 e o vínculo físico
por metadados, sem conexão SQL operacional. Não houve fallback Pierre. A seleção
Health existiu somente no processo de preflight, encerrado, com flags convencionais
desligadas. A validade do certificado foi aceita sem emissão, renovação ou alteração.

Foi preparada entrada local de senha oculta antes de iniciar a janela Health.
A entrada de credenciais não foi concluída e nenhuma autenticação foi enviada. O agente
encerrou o controlador pendente. A tentativa terminou sem criar autorização
temporária Health, sem servidor, sem JWT e sem consulta financeira. O encerramento
dos dois processos de entrada ocorreu após Ctrl+C não finalizar o input, com
identidade dos processos e estado sem autenticação/consulta conferidos. Nenhum
processo convencional ou financeiro foi alvo dessa limpeza.

Observadores temporários passivos foram validados apenas em SQLite descartável,
sem substituir guards, emissor JWT ou mecanismo V1. Nenhuma medição operacional
de total_changes ou last_login_at foi produzida, pois não houve conexão de sessão.
Isso limita o resultado a preflight aprovado e execução bloqueada por credenciais,
sem caracterizar disponibilidade financeira ou aprovação do piloto.

Pós-verificação confirmou ausência de processos/listeners do piloto em 8084,
conexão TCP não estabelecida e defaults convencionais desligados. Certificados,
.env e geração permaneceram sem alteração por esta execução. Evidências e horários
pertencem a CURRENT_STATE.md. Nenhuma credencial, token ou resposta financeira
integral foi gravada nas evidências ou documentos versionados.

## 2026-11-12 — autorização temporária do consumidor Health preparada

O proprietário autorizou preparar os guards operacionais e a seleção privada,
com validação exclusivamente descartável. Ativação real, consulta Health
operacional, emissão, revisão privada e geração ficaram fora desta entrega.
O estado real final e as evidências de testes pertencem a CURRENT_STATE.md.

### Fronteiras de autorização

A aplicação normal conserva o default Health desligado e o caminho descartável.
Para admitir um banco operacional, a requisição precisa da HealthOperationalSession
instalada explicitamente na aplicação temporária pelo operador local. Esse objeto
fica em app.state e acompanha a mesma sessão SQL por session.info. Não pode ser
fornecido por JSON, header, query string ou variável de development isolada.
O factory padrão recusa criação sem confirmação explícita. Não existe endpoint
administrativo de ativação nem instalação automática do objeto no backend normal.

A autorização exige development, ledger/Health habilitados no processo, emissão
desabilitada, SQLite 3.54.1, certificado V1 exclusivo, seleção separada do Pierre,
prazo finito e identidade física do banco correspondente. O verificador V1 mantém
assinatura, expiração, revogação, instalação, geração e conexão. A validação ocorre
antes de abrir o SQLite. O guard existente mantém titular ativo, usuário certificado
e universo exato antes de Smart Context/Health. Não altera capacidades anteriores.

O leitor conserva mode=ro, query_only=ON, authorizer e BEGIN por requisição,
NullPool e fechamento controlado. WAL/SHM existentes e válidos continuam obrigatórios,
com recusa de redirecionamento de auxiliares para outro caminho. A Política B
conserva o alcance de efeitos auxiliares legítimos e os limites de filesystem
confiável. Os checks de arquivo continuam sem equivaler a um lock atômico externo.

### Seleção, autenticação e desligamento

LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE é a única seleção Health. Destino ausente,
relativo, inacessível, compartilhado ou certificado inválido recusa acesso, sem
fallback. O comando temporário define o caminho somente em seu processo. A seleção
Pierre mantém seu campo e suas capacidades. O certificado Health não concede read,
import, governance.write ou history. GOAL e HEALTH_SAVINGS_AMOUNT continuam restritos
pelo consumidor existente. Respostas de referência bem-sucedidas recebem no-store.

O POST de sessão reutiliza validação de senha, usuário ativo/verificado e o emissor
JWT existente, sem atualizar last_login_at nem criar refresh token. O token restrito
inclui session_id da autorização temporária e tem até 15 minutos. Outra finalidade,
expiração ou session_id anterior é recusado. As APIs convencionais continuam
recusando o scope Health. A integração visual registrada em 12/11/2026 restringiu
a aplicação dedicada ao JWT Health vinculado à janela. O endpoint convencional
fora dessa aplicação conserva sua compatibilidade e o escopo certificado exigido.

A janela dura no máximo 15 minutos e termina também na expiração do certificado.
Clock UTC e monotônico limitam sua validade. Cada requisição verifica o estado,
e o timer fecha a autorização. close, perda da flag e encerramento do lifespan
invalidam novas consultas mesmo com JWT ainda válido. Requisições já admitidas
podem concluir seu snapshot de leitura. O encerramento do processo dedicado fecha
o listener. Uma sessão posterior usa outra identidade e recusa os tokens restritos
anteriores. Os objetos de autorização ficam separados por aplicação.

Settings é carregado e mantido em memória. Remover uma variável do terminal de
origem não desliga um processo já iniciado. O procedimento operacional é encerrar
o processo dedicado, conferir seu término e testar recusa. Enquanto houver processo
com autorização fechada/expirada, a recusa é 503. Após seu término, a conexão é
recusada. Nenhuma alteração persistente de .env ou scheduler é necessária.

O CLI serve somente GET/POST dos endpoints Health existentes em loopback, um worker,
sem reload, sem access log e sem endpoints convencionais de escrita. A implementação
preparada continua dependendo de autorização específica para qualquer uso real.

## 2026-11-12 — emissão Health autorizada e concluída, consumidor desligado

O proprietário confirmou expressamente a revisão
health-review-20261112T025305Z-0590bb3f, incluindo conexão, seis contas e colisões,
e autorizou exatamente um certificado V1 exclusivo health.goal_budget.read por
sete dias. O inventário atual, a prova HMAC de preparação e todos os vínculos
foram revalidados pelo leitor V1 read-only antes da emissão. A autorização desta
operação não concede ativação do consumidor. Validade e referência privada do
resultado pertencem à entrada correspondente de CURRENT_STATE.md.

### Registro da confirmação e preservação das evidências

O rascunho histórico aprovado foi preservado byte a byte. O V1 utiliza campos
declaratórios da própria revisão e confirmações CLI para registrar a decisão humana.
Foi usada uma cópia de trabalho privada com os mesmos fatos e a mesma prova de
preparação, preenchendo somente declarações humanas. A evidência atribui a frase
expressa ao proprietário e vincula o SHA-256 do artefato aprovado. As relações
de colisão já assinadas foram transferidas somente após igualdade exata de chaves,
nomes e universo, sob a aprovação atual dessas declarações. Esse procedimento
reutiliza o formato V1 e preserva a revisão original e os certificados históricos.

### Limites da emissão executada

Foi utilizado scripts.certify_local_ledger com --authorize-operational-health-issuance,
--confirm-reviewed-accounts, --confirm-reviewed-connection, --days 7 e capacidade
exclusiva Health. A aplicação já estava parada nas amostras imediatamente anteriores.
O opt-in LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=true existiu somente no subprocesso
emissor. O processo terminou e a configuração persistente permaneceu false.
O destino novo teve criação exclusiva e ACL proprietário/SYSTEM conferida antes
e depois da gravação. O verificador V1 foi executado em processo independente,
com emissão desabilitada, e confirmou assinatura, sete dias exatos, vínculos,
universo, revisão e estado não revogado.

read, import, governance.write e history permanecem exclusivos do certificado
Pierre selecionado anteriormente. A seleção Health foi usada apenas nos processos
encerrados de emissão e verificação. Não houve fallback entre consumidores, alteração
da configuração Pierre, rotação de geração ou revogação. Os hashes dos artefatos
anteriores e da configuração local permaneceram iguais.

O payload V1 conserva seu formato e a capacidade exclusiva Health. A finalidade
GOAL e a allowlist HEALTH_SAVINGS_AMOUNT pertencem ao contrato do consumidor,
que permanece desabilitado e protegido pelos guards descartáveis existentes.
Qualquer futura seleção persistente, adequação desses guards ou consulta real
exige autorização específica. A validade emitida permanece finita, sem renovação
automática. A Política B conserva os limites já aprovados para efeitos auxiliares
legítimos do SQLite WAL. Nesta operação, hashes do banco principal e WAL ficaram
iguais e as sessões de inventário mantiveram total_changes=0.

Os registros abaixo documentam estados históricos anteriores a esta emissão.

## 2026-11-12 — revisão privada e emissão Health V1 preparada, sem emissão real

Autorização restrita à criação de nova revisão e remediação do emissor/seleção.
O novo artefato está gerado/verificado, com confirmação humana pendente. Sua
referência privada e horário pertencem a CURRENT_STATE.md. Certificado Pierre,
instalação, geração e revisões históricas foram preservados, com comparação de hashes.
Nenhuma autorização de emissão operacional ou ativação Health decorre desta entrega.

### Revisão e integridade

O operador V1 prepara o rascunho com inventário existente, URI mode=ro,
query_only=ON, authorizer de colunas e uma transação BEGIN. O reader específico
de revisão reutiliza a política SQL restritiva e mantém a URL V1 para o binding
físico. Valores, descrições, senhas e payloads financeiros ficam bloqueados.
DB/WAL/SHM exigem identidades estáveis e auxiliares válidos, com fechamento por
requisição do operador. A Política B mantém seu alcance auxiliar legítimo.
O modo de preparo Health exige âncora certificada existente. O fluxo legado de
primeira revisão conserva a autoridade do operador para gerar somente rascunho
pendente antes do primeiro certificado. Esse bootstrap não autoriza emissão Health.

A extensão opcional preparation da revisão V1 contém versão, referência temporal,
digest original do inventário e prova HMAC de fatos/proveniência, sob domínio
local-ledger-review-preparation-v1. O segredo e o mecanismo fingerprint existentes
são reutilizados. Isso registra preparação, sem conceder capacidade ou aprovação.
Os campos declaratórios continuam separados e editáveis pelo proprietário.
O digest usado no certificado permanece calculado sobre o inventário V1 original.
Revisões legadas sem preparation continuam aceitas no fluxo Pierre.

Criar revisão usa destino exclusivo, preserva arquivos anteriores e verifica o
documento persistido. A publicação ocorre após validar e fechar o snapshot, impedindo
arquivo de revisão/certificado em caso de falha final da leitura. verify-review valida a prova em processo independente, sem
consulta financeira. Revisão íntegra ainda exige confirmação humana e comparação
com inventário atual no instante de emitir. PENDING OWNER REVIEW recusa emissão.
A nova pasta real recebeu ACL restrita ao proprietário/SYSTEM antes da gravação.

### Guard de emissão operacional

Health exige capacidade exclusiva health.goal_budget.read. O fluxo descartável
permanece disponível para testes. A via operacional exige cumulativamente

- Development, ledger habilitado e SQLite 3.54.1 efetivo.
- LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED=true e confirmação CLI explícita
  --authorize-operational-health-issuance, exclusiva da ação certify e dessa capacidade.
- Certificado V1 anterior válido como âncora de vínculos, titular ativo e mesmo
  banco/instalação/geração/conexão/universo. Essa âncora preserva a titularidade.
  A autorização Health resulta da decisão operacional específica e da nova revisão.
- Revisão com preparação íntegra, igualdade exata com o inventário atual, evidências
  humanas completas de contas/colisões/conexão e ambas as confirmações CLI existentes.
- Sessão query_only com snapshot ativo, prazo entre 1 e 30 dias e destino Health
  absoluto novo, diferente do certificado Pierre. Escrita exclusiva recusa sobrescrita.

A flag isolada mantém a exigência do destino descartável. A confirmação isolada
com flag desabilitada também recusa emissão. Capacidades mistas, desconhecidas,
revisão pendente/obsoleta e vínculos divergentes são recusados. A confirmação Health
não autoriza init/revoke ou capacidades Pierre. Não existe endpoint de emissão.
A configuração real permanece false e nenhum certificado Health real foi produzido.

### Seleção por consumidor

read_certificate recebe a capacidade do resolvedor. Health consulta exclusivamente
LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE e exige certificado apenas com sua capacidade.
Ausência, validade insuficiente ou escopo errado recusa, sem recorrer ao certificado
Pierre. Os consumidores antigos conservam LOCAL_LEDGER_CERTIFICATE_FILE e seus
controles existentes. A seleção não modifica settings ou certificados por requisição.
O verificador, HMAC, modelo V1 e revogação permanecem compartilhados.

Configuração Health específica permanece ausente. Flag do consumidor continua false.
Guards operacionais descartáveis de endpoint/reader/resolve_scope foram preservados.
Não houve alteração de certificados, geração, configuração real ou Engines, nem
escrita financeira, importação, LIVE, dispatch, permits, push ou deploy.

## 2026-11-11 — pré-certificação operacional Health, inspeção autorizada e limitada

O proprietário autorizou as leituras mínimas necessárias para validar vínculos,
universo de contas e compatibilidade da revisão na preparação da certificação Health.
Emissão, renovação, revogação, alteração da geração/revisão, ativação Health e execução do endpoint
operacional permaneceram fora da autorização. Esta inspeção conserva a aprovação
da Política B e a liberação da aplicação com SQLite 3.54.1.

A inspeção usou a autoridade explícita do operador offline V1. read_certificate
validou HMAC, datas, capacidades reconhecidas, flag revoked, instalação/geração,
declarações e fingerprint da conexão configurada. database_identity conferiu o
banco antes de abrir a conexão. SingleTenantUserScopeGuard confirmou o titular
certificado contra o único usuário armazenado, com verificação adicional de ativo.
O resultado combina vínculos certificados e revisão declaratória, preservando a
distinção entre titularidade, autenticação HTTP e autoria de importação. Nenhum
token, login ou identidade autenticada artificial foi produzido.

Um roteiro temporário de operador, separado do consumidor Health, abriu uma conexão
mode=ro com query_only=ON, authorizer existente reforçado por allowlist de colunas,
transação explícita e descarte da conexão. Foram permitidos users.id/is_active,
accounts.provider/external_id/name e os metadados exatos de identidade/referência
de transactions, categories e governance_audit_log exigidos pelo inventário V1.
Senhas, hashes, emails, last_login_at, valores, descrições, classificações financeiras
e payloads de auditoria ficaram bloqueados no authorizer.
Identidades físicas de DB/WAL/SHM foram conferidas antes/depois da abertura e ao
final, sem fallback de criação. Total_changes foi zero no mesmo snapshot.
Essa evidência se refere à sessão de inspeção. A Política B mantém sua permissão
para bookkeeping normal do SHM pelo SQLite. Não houve manipulação de auxiliares.

Os seis vínculos de contas conferiram com certificado e revisão, sem expansão de
universo. Comparações de identificadores, nomes e digests ocorreram em memória.
O digest base coincide nas revisões final e preparatória. Apenas a final corresponde
também às declarações assinadas atuais. Certificado, instalação e revisões mantiveram
seus hashes, com resultados versionados limitados a correspondência e contagem.

A revisão foi classificada B — DESATUALIZADA após comparação completa pelo
reviewed_inventory existente, no mesmo snapshot. Foram constatadas divergências
de contagens de transações/auditorias e do digest de identidades, sem divulgar
contagens financeiras ou digests. A coincidência documental entre revisão e
certificado foi distinguida da comparação com o estado atual. Uma nova revisão
confirmada é necessária antes da próxima emissão. Nenhuma causa das mudanças
ou alteração de valor financeiro foi inferida.

O guard do emissor issue_certificate recusa health.goal_budget.read fora de banco
descartável antes de reviewed_inventory. A extensão operacional desse guard exige
autorização técnica delimitada, preservando o padrão de recusa e as proteções de
leitura consistente. Os guards do endpoint, leitor e resolve_scope permanecem
intactos. GOAL e HEALTH_SAVINGS_AMOUNT são restrições
do consumidor. V1 representa a autorização Health pela capacidade específica.

O caminho de certificado configurado é compartilhado pelos consumidores V1.
Uma seleção futura de certificado exclusivo Health nesse caminho reduziria as capacidades
Pierre disponíveis. O plano em IMPLEMENTATION_ROADMAP.md preserva o certificado
anterior e exige decisão explícita antes de qualquer seleção ou combinação de
capacidades. O comando de revogação atual gira a geração e afeta todos os certificados
da instalação. Não houve rotação, revogação ou mudança de configuração nesta tarefa.

## 2026-11-11 — manutenção SQLite autorizada e concluída

O proprietário confirmou a janela de manutenção iniciada em 11/11/2026 para esta
execução contínua, incluindo a adaptação mínima da proteção fria e a seleção
reversível do candidato. Os gates históricos de janela e proteção abaixo foram
satisfeitos nesta execução. O resultado técnico e as referências estão em
IMPLEMENTATION_ROADMAP.md.

A dependência maintenance_common foi recuperada com hash de proveniência válido.
Sua composição inclui reconciliação financeira histórica. A execução atual reutilizou
somente primitivas físicas verificadas de evidence_format.py em roteiro específico,
preservado no pacote privado. Um audit hook recusa conexões SQLite fora da cópia
de verificação. A origem operacional foi acessada como arquivos sob handles de
leitura Windows que recusam abertura concorrente para escrita ou exclusão.
DB/WAL/SHM foram preservados conjuntamente, com ACL restrita ao proprietário/SYSTEM,
criação exclusiva, hashes SHA-256 e verificação estrutural independente da cópia.

Os handles permaneceram ativos até concluir seleção e smoke público. A comparação
final confirmou a preservação física da origem, exceto metadados de acesso excluídos
expressamente da comparação. Nenhum SQL financeiro foi executado na origem.
Nenhum checkpoint, truncamento, remoção de auxiliares, migração, seed ou restauração
operacional foi executado. O guard temporário foi liberado após validação.
As amostras de processos e Restart Manager têm cobertura temporal. Os handles
foram a proteção efetiva contra escritores durante a intervenção.

O runtime independente SQLite 3.54.1 foi selecionado após proteção COMPLETE /
VERIFIED. A base anterior permaneceu intacta. O launcher exige a versão validada,
inclusive em overrides, e a configuração padrão do editor foi alinhada. PATH global e
variáveis persistentes ficaram inalterados. Reversão financeira ou restauração
continua dependente de avaliação e autorização específica. Após possíveis escritas,
o retorno automático a SQLite 3.50.4 permanece proibido.

A Política B mantém seus limites. Health continua desligado e respondeu 503 antes
das fontes. Certificado health.goal_budget.read, revisão atual, titularidade/universo
e restrições descartáveis permanecem gates separados para futura habilitação.
Esta atualização permite o uso normal da aplicação com runtime corrigido.
Ativação Health real continua fora da entrega. Certificados, revisão, Engines e
credenciais foram preservados, com zero LIVE, dispatch, permits, importação,
push e deploy.

## 2026-11-11 — referência histórica da proteção localizada

O proprietário indicou dois pacotes privados de backup. A conferência dos registros
recuperou o procedimento de 20261101 e seu escopo documental de proteção/validação,
com hashes textuais consistentes. Dependências externas, baselines financeiros
fixos e consultas de reconciliação na origem requerem resolução antes de reutilizar
o procedimento na atualização de runtime. As referências e os critérios recuperados
estão em IMPLEMENTATION_ROADMAP.md. O gate de proteção segue bloqueado e a janela
exige confirmação própria. A investigação se limitou a registros, scripts como
texto e metadados dos dois pacotes.

## 2026-11-11 — gates da execução coordenada SQLite

Autorização do proprietário cobre preflight e preparação lado a lado. Parada de
processos, proteção financeira, alteração de seletores e retomada dependem da janela
expressamente confirmada. A confirmação da janela foi solicitada e está pendente.
O procedimento verificável de proteção DB/WAL/SHM usado anteriormente também foi
solicitado. O registro histórico de backup frio, isoladamente, é insuficiente para
declarar concluída a verificação do procedimento exigido pela autorização atual.

Preflight usou metadados de processos/módulos, serviços, tarefas e recursos de arquivo
via RmStartSession/RmRegisterResources/RmGetList/RmEndSession. A consulta de Restart
Manager foi encerrada sem acionar suas funções de parada/reinício. A observação
temporal de zero usuários identificados exige rechecagem antes de intervenção.
O processo de inspeção resolveu o caminho configurado sem abrir conexão SQLite.

O candidato completo possui base Python e DLL próprias em diretório novo e está
preparado para seleção posterior. Artefato 3.54.1 teve SHA3-256 novamente verificado.
Hashes de python.exe, _sqlite3.pyd e sqlite3.dll da base de origem foram comparados
antes/depois da preparação e permaneceram iguais. As bibliotecas copiadas para o
candidato foram validadas com pip check, consultas e testes descartáveis. Essa
preparação representa o gate técnico do candidato, com adoção operacional pendente.

A Política B aprovada continua com os controles da seção abaixo. A atualização
Health real depende ainda de certificado, revisão vigente, titularidade/universo,
guards e autorização própria. Relatório detalhado em IMPLEMENTATION_ROADMAP.md.

## 2026-11-11 — POLÍTICA B — APROVADA para Health/Planning

O proprietário aprovou expressamente a leitura financeira estritamente read-only,
admitindo exclusivamente efeitos auxiliares normais e necessários do wal-index/SHM
produzidos pelo mecanismo legítimo SQLite WAL. A decisão tem alcance arquitetural
e de governança. A ativação operacional exige autorização específica posterior.
Este é o estado vigente da política. As seções datadas de avaliação e proposta
abaixo preservam a sequência histórica da decisão.

Condições obrigatórias do consumidor aprovado

1. Proibição de SQL de escrita financeira e das rotas de escape de escrita já
   bloqueadas pelo leitor.
2. Conexão SQLite aberta com mode=ro.
3. PRAGMA query_only=ON durante a sessão.
4. Authorizer restritivo preservado.
5. Autenticação efetiva e titularidade verificadas antes das fontes.
6. Certificado V1 válido com capacidade explícita health.goal_budget.read.
7. Vínculos verificados de usuário, banco, instalação, geração, conexão e universo
   de contas, conservando GOAL e a allowlist HEALTH_SAVINGS_AMOUNT.
8. Snapshot consistente por requisição, compartilhado entre identidade, escopo
   certificado e fontes.
9. Proibição de checkpoints, migrações e manutenção SQLite pelo consumidor.
10. Proibição de immutable=1 sobre banco operacional mutável e de nolock como
    contorno da coordenação WAL.
11. Runtime SQLite com correção WAL-reset validada e biblioteca efetiva identificada.
12. Mecanismo de desligamento que recuse novas leituras antes das fontes.
13. Evidências sanitizadas, com mínimo de contexto e proteção de segredos.
14. Autorização específica para cada habilitação operacional delimitada.

Os efeitos auxiliares admitidos decorrem do próprio SQLite. Manipulação direta ou
arbitrária de SHM/WAL, alterações financeiras e modificação do banco principal pelo
consumidor permanecem proibidas. A alteração do byte 104 em read-mark[1] é uma
observação do cenário medido. Outras mudanças legítimas dependem do estado WAL,
da concorrência e da implementação SQLite/VFS. A autorização se refere à função
auxiliar legítima, com os controles acima, em vez de uma lista universal de offsets.
O authorizer controla SQL e oferece a proteção demonstrada pelos testes. Seu
alcance sobre bookkeeping interno e os limites da instrumentação estão registrados
nas evidências técnicas abaixo.

Aprovação de B e atualização coordenada dos runtimes têm gates próprios. A janela
futura precisa abranger todos os processos escritores do mesmo banco. Atualizar
apenas o leitor Health deixaria risco nos escritores que conservassem SQLite
vulnerável. O plano de implantação/verificação/reversão pertence à seção de
atualização coordenada em IMPLEMENTATION_ROADMAP.md.

Nesta entrega houve inspeção estática e documentação. Execução de atualização,
substituição de DLL instalada, acesso financeiro real, emissão/renovação de
certificado, revisão privada, alteração de guards e ativação da flag dependem dos
respectivos escopos expressamente autorizados. A Política B alcança exclusivamente
o consumidor Health/Planning. Capacidades Pierre conservam sua semântica própria.

## 2026-11-11 — evidência SQLite corrigido; Política B ainda NÃO APROVADA

Registro histórico da validação experimental, anterior à aprovação acima.

Autorização exclusiva de obtenção oficial e validação descartável. O ZIP SQLite
3.54.1 x64 teve SHA3-256 verificado antes da extração e da execução. O bootstrap
experimental revalida ZIP/DLL/arquitetura, exige Python -I -S antes de importar
sqlite3 e verifica caminho nativo e versões devolvidas por conexões reais. Não
substitui biblioteca instalada nem altera PATH global. Audit hooks limitam SQLite
a raízes descartáveis/memória e conexões de rede a loopback durante a experiência.
Não há novo wrapper no backend produtivo, mudança de guard ou leitura financeira real.

Nos dois conjuntos de dependências existentes, os mesmos 65 testes passaram com
3.50.4 e com 3.54.1. O bootstrap/native source_id e o histórico oficial sustentam
a presença da correção WAL-reset; testes comuns não reproduzem nem provam por si
só a eliminação da rara corrida. Evidências de integridade/reprodução estão em
IMPLEMENTATION_ROADMAP.md. Nenhum runtime operacional foi atualizado.

A medição isolada em 3.54.1 também mudou somente byte 104, read-mark[1], durante
o primeiro SELECT. Abertura/BEGIN/fechamento/sessões repetidas não acrescentaram
mudança observada; banco e WAL mantiveram seus hashes. Writers/checkpoint têm
medições próprias. Atualizar SQLite não satisfaz a Política A de imutabilidade
absoluta. O resultado fortalece a fundamentação da proposta B, preservando limites
de enforcement e ausência de tracing de locks descritos abaixo. A/B/C continuam
PROPOSTAS; nenhuma permissão para modificar SHM operacional decorre desses testes.

Próxima decisão de produto: aceitar ou recusar explicitamente B; se A for exigida,
avaliar C em escopo próprio. Cutover de runtime, certificado health.goal_budget.read,
revisão vigente e extensão operacional delimitada dos guards seguem exigindo
autorização própria. Flag default false e bloqueio operacional preservados. As
afirmações de candidato não obtido nos registros de 2026-11-10 são históricas.

## 2026-11-10 — proposta de política WAL/SHM, NÃO APROVADA

Estado PROPOSED / OWNER DECISION REQUIRED / NOT APPLIED. A autorização desta tarefa
cobre identificação de runtimes e testes descartáveis; não permite substituir DLL
instalada, ler banco financeiro real ou alterar a política operacional. O candidato
SQLite corrigido não foi obtido: sua compatibilidade permanece NÃO DEMONSTRADA.
Resultados e bloqueio de execução em IMPLEMENTATION_ROADMAP.md.

### A — imutabilidade física absoluta

Proíbe mudança em banco, WAL, SHM e demais arquivos operacionais. O leitor direto
atual não satisfaz essa garantia: um SELECT mode=ro alterou read-mark do SHM sintético.
Hashes iguais em outro ensaio não provariam imutabilidade universal. A é simples
como regra de negativa, mas incompatível com a leitura direta demonstrada; não
autoriza immutable/nolock sobre arquivo mutável. Se este requisito for escolhido,
manter negativa de leitura direta e avaliar C separadamente.

### B — leitura financeira, com alterações auxiliares controladas

Proposta: permitir apenas bookkeeping normal do WAL-index/locking do SQLite
verificado, distinguindo-o de escrita SQL/financeira. Não permitir manutenção pelo
consumidor, inicialização deliberada de auxiliares ou fallback permissivo. Preservar
mode=ro, query_only, authorizer, proibição de DDL/TEMP/ATTACH/PRAGMAs de alteração,
autenticação sem last_login, certificado health.goal_budget.read, titularidade,
vínculo ao banco/universo, GOAL/HEALTH_SAVINGS_AMOUNT, snapshot e desligamento.

É a alternativa de menor impacto na arquitetura existente, com dados atualizados
por nova transação e convivência com escritores. Exige runtime corrigido realmente
carregado, filesystem local confiável, auxiliares saudáveis previamente existentes,
tratamento fail-closed de indisponibilidade e avaliação da concorrência real. Sua
manutenção inclui revalidar comportamento quando SQLite/VFS/OS mudar. O authorizer
não é um firewall de escritas internas no SHM; a instrumentação atual observa bytes,
não impõe uma allowlist física por offset nem detecta todo reparo interno. A medição
de read-marks não aprova genericamente reconstrução/recovery do WAL-index. Esses
limites precisam ser aceitos ou resolvidos antes da habilitação. A proposta B não
concede agora permissão para alterar SHM operacional.

### C — leitura de snapshot independente

Descrever, sem implementar, um snapshot consistente preparado por procedimento
explicitamente autorizado. Se obtido sob contrato adequado e tornado estável, permite
isolar o banco de origem e avaliar leitura fisicamente imutável da cópia. Não equivale
a copiar somente o arquivo principal de um WAL ativo. Exige comprovar consistência,
proveniência, titularidade, proteção/retensão/descarte e freshness do snapshot, com
custos de I/O, espaço, atualização e operação. A identidade de arquivo muda: não se
pode reutilizar silenciosamente o certificado do banco de origem para autorizá-lo.
Há maior complexidade e defasagem temporal, mas menor acoplamento aos escritores
durante a consulta. Nenhum backup, cópia, sincronização ou novo mecanismo certificado
foi implementado nesta tarefa.

### Recomendação condicional e decisão pendente

Preferir B como direção de produto, somente após testar a distribuição corrigida e
decisão expressa sobre seus efeitos auxiliares e limites de enforcement. Se o
proprietário exigir A, escolher a avaliação específica de C, mantendo leitura direta
negada. Nenhuma alternativa foi aprovada/aplicada. A política efetiva permanece
bloqueio operacional com guards descartáveis e flag default false. Certificado,
revisão vigente e extensão limitada dos guards continuam decisões independentes.

Base técnica: [WAL-index e read-marks](https://www.sqlite.org/walformat.html),
[read-only WAL e WAL-reset](https://www.sqlite.org/wal.html). Na medição isolada
atual, somente o primeiro SELECT alterou byte 104 (read-mark[1], 0 para 1); isso não
alterou registros financeiros sintéticos. Abertura, BEGIN, fechamento e três novas
sessões não produziram mudança adicional observada. O ensaio separado de writer/
checkpoint demonstra mudanças diferentes, sem atribuí-las ao leitor. Não houve
tracing dos locks do kernel nem prova de que todo cenário futuro altera só esse byte.

## 2026-11-10 — WAL read-only Health em bancos descartáveis

Autorização limitada à remediação técnica e testes descartáveis. O leitor aceita
formato WAL somente com WAL/SHM já existentes, legíveis, arquivos regulares sem
redirecionamento e com tamanho/cabeçalho mínimo compatível. Esses testes preliminares
não são um verificador integral de corrupção: SQLite continua responsável pela
leitura/locking. Auxiliares ausentes, inacessíveis ou evidentemente inválidos são
recusados antes da conexão; journal de recuperação também é recusado. Erros de
SQLite seguem o 503 sanitizado existente, sem retry ou conexão mais permissiva.

Continuam obrigatórios mode=ro, query_only=ON, authorizer restritivo, transação e
conexão próprias por request, certificado específico e titularidade. Não há
immutable, nolock, criação deliberada de auxiliares, manutenção ou mudança de modo.
O snapshot é estabelecido pelo primeiro SELECT após BEGIN (autenticação no HTTP),
e permanece o mesmo para autorização e fontes. Novas requisições revalidam o estado.
Certificados privados externos ao banco continuam sujeitos ao verificador V1;
a transação SQLite não transforma esses arquivos em parte de seu snapshot.

WAL permite escritores concorrentes com isolamento de snapshot. Isso não assegura
arquivos auxiliares imutáveis: no teste isolado o leitor modificou SHM, preservando
banco e WAL. O mode=ro nativo também criou auxiliares ausentes numa experiência
descartável; o consumidor recusa esse estado. Checks pré/pós-abertura não são uma
trava atômica contra substituição/remoção externa de arquivos ou mudança de modo.
Truncamento/checkpoint concorrente pode causar recusa controlada. Nenhuma garantia
de zero alteração física universal é oferecida, nem elegibilidade operacional.

Guards descartáveis, produção desabilitada e flag default false preservados. O
runtime testado usa SQLite 3.50.4, anterior à correção do WAL-reset descrita pelo
SQLite: futura avaliação operacional precisa resolver o runtime e a política de
efeitos SHM. Não houve atualização de dependências nem acesso a banco/certificados
operacionais. Evidências, referências oficiais e reprodução em IMPLEMENTATION_ROADMAP.md.

## 2026-11-10 — pré-ativação Health, limites preservados

A autorização posterior permitiu verificar o candidato privado pelo V1 e ler
somente metadados técnicos/cabeçalho SQLite, sem consulta financeira. O candidato
é assinado, mas expirado; o certificado configurado agora existe e é válido pelo
V1. Ambos carecem de health.goal_budget.read. A revisão correspondente ao certificado
configurado foi identificada documentalmente, sem confirmar inventário atual.
WAL/SHM presentes e quiescência não comprovada impedem o leitor atual.
Classificação C, com impedimento adicional B. Evidências e ações mínimas estão na
seção de pré-ativação em IMPLEMENTATION_ROADMAP.md. Nenhum certificado, configuração
ou arquivo operacional foi alterado. Flag desligada e guards descartáveis preservados;
nenhuma extensão operacional, emissão, manutenção ou ativação foi autorizada por
esta inspeção. Os registros anteriores abaixo preservam sua observação histórica.

## 2026-11-10 — remediação Health read-only descartável

Autorização restrita à implementação/testes descartáveis e inspeção de nomes,
caminhos e metadados privados. Nenhuma leitura do SQLite operacional ou emissão
de certificado operacional foi autorizada nesta tarefa.

O consumidor Health usa agora uma AsyncSession própria por request, NullPool,
conexão URI mode=ro, query_only=ON e authorizer que recusa escrita, DDL, ATTACH e
alteração de PRAGMAs. Identidade, certificado e fontes compartilham o snapshot
iniciado por BEGIN. O URL original preserva a identidade do arquivo para o V1.
As conexões/Engines gerais do aplicativo permanecem com seus contratos anteriores.

PLANNING_HEALTH_READ_ONLY_ENABLED é false por padrão. Exige development, cliente
loopback (127.0.0.1 ou ::1) e SQLite descartável reconhecido. Seu desligamento
recusa novas requisições antes das fontes. Nenhuma variável operacional persistente
foi alterada.

POST /api/v1/planning/goals/budget-context/session reutiliza senha, estado ativo/
verificado, repositório, emissor JWT e certificado existentes. O caso de uso pula
update_last_login somente quando chamado explicitamente para a sessão restrita.
Emite access token com scope=health.goal_budget.read, validade máxima de 15 minutos
e refresh_token vazio. A resposta usa no-store/no-cache e só é liberada após
resolve_scope. A consulta GET
aceita esse token, revalida o certificado e preserva GOAL/HEALTH_SAVINGS_AMOUNT.
Dependências convencionais recusam tokens com scope, evitando reutilização em
outras APIs. Login convencional mantém update_last_login e seus tokens normais.

WAL, SHM e qualquer journal auxiliar presente são recusados antes de conectar.
O cabeçalho deve representar rollback-journal. Não se usa immutable=1, checkpoint,
VACUUM ou mudança de journal_mode no leitor. Testes descartáveis com WAL aberto e
WAL fechado confirmam recusa e preservação dos bytes de todos os arquivos presentes.
O fechamento de writers ocorre apenas na preparação/limpeza sintética dos testes.
Filesystem confiável e ausência de mudança concorrente de modo são pré-requisitos.
As verificações pré/pós-abertura detectam mudança, sem constituir trava atômica
de filesystem/SQLite. Garantir quiescência ou proteção adequada de arquivos é uma
condição a resolver antes de qualquer futura habilitação real. Bancos WAL não são
suportados por este caminho, e não se afirma ausência universal de efeitos auxiliares
do SQLite apenas por mode=ro.

Na inspeção privada autorizada, o arquivo configurado permanece ausente, mas foi
localizado o candidato %LOCALAPPDATA%/FinAnalytics/security/personal-ledger/certificate.json.
Foi observado apenas nome, tamanho e modificação, sem leitura de conteúdo, assinatura,
validade ou revisão financeira. Candidato não implica certificação válida.
Testes/evidência e próximos requisitos estão em IMPLEMENTATION_ROADMAP.md.
Piloto real, emissão/renovação privada e produção permanecem bloqueados.

## 2026-11-09 — Health/Planning GOAL certified disposable reader

The owner explicitly approved the demonstrated Health budget-reference interface,
subject to future review, and authorized this bounded certificate integration on
synthetic/disposable data. Operational financial reading remains unauthorized.

`health.goal_budget.read` is an additive, explicitly signed V1 certificate
capability for GET /api/v1/planning/goals/budget-context only. Existing `read`
keeps its Pierre meaning and grants no Health context access. The new capability
grants no import, governance mutation, history, general Health API, other R2
consumer or AI execution permission. Known capabilities may be combined only by
explicit issuance. Unknown capabilities invalidate verification and issuance.
No existing certificate acquires this capability automatically.

The existing local_ledger_scope verifier and certify_local_ledger issuer are
reused. For this capability, both issuance and verification require recognized
file-backed disposable SQLite. The endpoint also preserves development-only and
disposable-engine checks before opening consumer sessions, then checks the actual
session binding before BEGIN. Authentication precedes certified consumer access.
An explicit SQLite read transaction shares identity/inventory authorization and
the B5/B7 GOAL sources in the same session/snapshot. The public DTO still exposes
only HEALTH_SAVINGS_AMOUNT and its existing metadata. Engines and formulas are
unchanged.

The reused V1 checks signature, lifetime, revoked flag, installation/generation,
connection binding, exact user, file identity and complete reviewed account
universe. No private owner file was inspected or changed. Signed revoked=true
and generation rotation remain the existing invalidation mechanisms. The
application-stop rule for real operator certificate/revocation changes remains
in force. This task adds no live revocation daemon or new permission system.
Absence/invalidity/insufficient scope is safe 403 BUDGET_CONTEXT_FORBIDDEN before
GOAL/Health/Goal source calls. Disabled environment is 503 BUDGET_CONTEXT_DISABLED;
database failure is safe 503 BUDGET_CONTEXT_UNAVAILABLE. Authentication retains 401.

This is the sole disposable extension to the historical Pierre-only boundary
described below. General Health/Planning/R2 operational surfaces retain their
existing contracts and receive no implicit authorization. Future operational
enablement requires an explicit task, approval of this consumer's real scope,
and a valid deliberately issued capability for that authorized environment.
It cannot be achieved merely by enabling LOCAL_LEDGER_ENABLED. No new general
financial certification, migration, production activation or real-data acceptance
is claimed. Implementation and test evidence are in IMPLEMENTATION_ROADMAP.md.

## R6-AI-PLANNING-03-LIVE — current bounded evidence

On 2026-11-03 the owner currently confirmed visual project/key matching, Free Tier,
no known paid-billing change and quota, then authorized one free synthetic call.
This is owner-reported evidence; neither account UI nor invoice was independently
observed by the agent. A fresh private 25-minute permit was explicitly provisioned
after authorization and consumed once through the real authenticated Planning endpoint.
Unchanged R4 guard, exact fixture validators and both durable audit gates passed.
HMAC integrity and consumed state passed an independent read-only reopen after shutdown.
No real financial data or production activation is approved by this result. Existing
audit ACL/key/retention/recovery and operational provider-policy gates remain pending.
The prior Planning-03 blocked state below is preserved as historical checkpoint evidence.
See AI_AND_LLM.md and `evidence/R6_AI_PLANNING_03_LIVE_2026-11-03.json`.

## R6-AI-PLANNING-03 — synthetic online pilot boundary

The independent authenticated Planning Gemini laboratory is development-only,
default-off, requires private server principal allowlisting and explicit
purpose/versioned consent, and accepts no client financial data or prompts.
One fixed model/fixture and zero-cost policy traverse the existing R4 durable
INTENT and final-audit gates. A separately provisioned persistent transactional
one-use journal prevents automatic retry/replay after failure, cancellation or
restart; loss/corruption refuses execution. No automatic permit renewal/reset
exists. Private owner attestations do not replace account/billing verification.
No current permit was configured in this task; LIVE remained blocked.
Only SDK MockTransport and disposable auth/audit SQLite were exercised.
The operational Fake-only Planning prohibition is unchanged. Production
ACL/key/retention/recovery and real-data authorization remain unapproved.
See AI_AND_LLM.md for the single canonical HTTP/privacy contract and reproduction.


**Status:** `ACTIVE OWNER — CURRENT RISKS + LOCKED DIRECTION`

**Date:** 2026-10-31

## 1. Current verified state

- Authentication uses JWT and server environment configuration.
- The current frontend stores the access token and user JSON in
  `localStorage`; this is known browser-exposure debt.
- CORS is broad for local development and is not production hardening.
- Profile intentionally persists only display name, occupation, company, and
  tax regime in a browser record; CPF, phone, birthdate, income, and employment
  start are transient.
- Existing ownership models vary by domain. Planning's MyProfit source relies on
  the explicit ADR-023 guarded single-user/single-tenant invariant; it is not a
  general account-ownership relation.
- There is no production AI runtime, provider tool registry, or AI scheduler.

Do not infer universal endpoint protection or multi-tenant isolation from the
local deployment model. Every new contract must verify its own authentication,
ownership, and scope behavior.

### TSK-SEC-LEDGER-OWNERSHIP-A-RESTORE — 2026-10-31

The owner explicitly approved Alternative A in this task: a certified personal
local Pierre scope. Alternative C remains the automatic denial policy without
valid certification; Alternative B remains future multi-user work. This approval
does not certify existing financial accounts, activate the local installation,
approve multi-user isolation, or authorize deployment. ADR-031 records only the
architectural direction; ADR-023 remains limited to MyProfit/Planning.

**Local implementation:** `SEC-LEDGER-OWNERSHIP-A = COLLISION FIX COMMITTED LOCALLY / OPERATIONAL CERTIFICATION PENDING`.
**Import acceptance:** `PIERRE IMPORT = SYNTHETICALLY VALIDATED / REAL ACCEPTANCE PENDING`.
**Local route policy:** `SEC-AUTH-LEGACY-ROUTES = CONDITIONAL ACCESS ONLY / OWNERSHIP REQUIRED`.
The owner separately authorized a local checkpoint in
TSK-SEC-LEDGER-A-MINOR01-CHECKPOINT, with no publication or activation. Independent
review approval/conditions are owner-reported; MINOR-02 remains deferred and
nonblocking by that decision. No real certificate, provider call, import, login,
database migration, or operational acceptance occurred in these tasks.

#### Certification contract and trust boundary

`local_ledger_scope.py` owns the bounded certificate verification, using the
existing `SingleTenantUserScopeGuard` for user identity/count checks. The
certificate grants capabilities, not a second login or an ownership model for
other domains. `get_current_user`, token issuance/validation and the inactive-user
policy are unchanged. `LOCAL_LEDGER_ENABLED` defaults to false. Development mode
and explicit personal-local configuration are mandatory; loopback alone is not
ownership proof.

V1 is a private, versioned, signed sidecar outside the financial database. It
binds the operator-reviewed user UUID, installation UUID/generation, actual
SQLite file identity (resolved path, filesystem device/file ID), Pierre connection
fingerprint, exact account keys, per-account evidence, connection evidence,
reviewed inventory digest, capabilities, issue time and expiry. Certificate and
connection HMACs are domain-separated using the existing server secret; neither
that secret nor the provider key is persisted in the certificate or sent to the
frontend. Rotation invalidates the binding and requires review again.

The complete local ledger must be Pierre-only and internally consistent: every
transaction resolves to a reviewed account, every governance event resolves to a
transaction, and all category providers belong to the same local Pierre context.
Both historical writer namespaces (`pierre` and `PIERRE`) are accepted exactly
as stored, without case normalization or identity rewriting. Account identity is
always `(provider, external_id)`. Repeated account external IDs across namespaces
are inventoried completely and require the signed collision review below;
coincidence alone grants no authorization. Duplicate **transaction** external IDs
across namespaces remain denied because the upstream transaction identifier is
unqualified; resolving that different ambiguity requires a separate contract.
Names, bank labels, run authors and the mere existence of one user never assign
financial ownership. Existing historical authors remain unknown where absent.

Each HTTP operation authenticates first and checks the required capability:
`read`, `import`, `governance.write` or `history`. Reads share the checked SQLite
snapshot with their handler. Mutations recheck the certificate and complete
inventory under `BEGIN IMMEDIATE`, and recheck before commit. Missing, expired,
revoked, forged, wrong-user, wrong-file, wrong-connection, ambiguous or incomplete
certification denies access. Generation rotation revokes earlier certificates.
The filesystem/configuration and operator account remain trusted; this is not
protection from an administrator able to replace files and server secrets.
The application must be stopped for operator certification/revocation changes.

#### Shared import and financial preservation

Both `POST /api/v1/pierre/import` (the existing frontend button) and
`POST /api/v1/dashboard/import-pierre` delegate to the same certified
`PierreImportPipeline`. The former keeps its success/count response and the
latter keeps `SyncResultDTO`. The old application service/adapters are no longer
reachable through either mounted import endpoint. They were not substituted
for the RAW pipeline because their conversion loses RAW fields and their commits
are independent.

The shared importer authorizes before constructing the connector, completes the
fetch, validates the entire response/account set and rejects explicit partial,
paginated, inconsistent, conflicting-duplicate or invalid monetary input before
financial writes. It cannot infer provider completeness when the upstream omits
all completeness metadata; real provider compatibility remains an operational
gate, not evidence supplied by synthetic tests.

The existing RAW mapper/repositories are reused. Incoming numeric JSON is parsed
as Decimal; finite cent-scale amounts are validated without float conversion.
Transactions retain their existing exact provider/external identity; new rows
use the reviewed account namespace. Account reassignments are permitted only
between reviewed accounts within the same exact namespace in this one certified
context. Import cannot move history across account namespaces, even when the
owner declares financial equivalence. Unknown accounts are
rejected, not silently enrolled. Existing optional RAW attributes are preserved
when omitted. MINOR-01 also treats explicit null as omission for account_name,
account_type, category and original_description. Existing reviewed account values
are the only fallback for name/type; new transactions may retain nullable RAW
category/original_description, while required missing values are rejected.
Supplied non-null RAW corrections remain updates. Governance fields
are never imported, historical audit rows are not rewritten, and new transactions
start PENDING. Repeated imports do not duplicate financial transactions.

Account/category/transaction effects and the successful `SyncLogModel` run commit
in one existing SQLite transaction. The run records authenticated actor,
certificate/version, connection, counts and an identity/action effect journal
without amounts/descriptions. Failure rolls back all ledger/run effects; no
partial run is advertised as success. This uses existing tables/JSON metadata,
not schema changes. The schema's existing Numeric(12,2) monetary boundary remains
unchanged; no new engine or general precision certification is claimed.

#### Personalização governada FIN-02

O PATCH `/api/v1/governance/transactions/{provider}/{external_id}/customization`
usa `governance.write` com a identidade composta da transação, conta, titular,
certificado e conexão da ADR-031. O servidor valida categoria por chave exata no
catálogo certificado. Campo omitido preserva o estado vigente, `null` remove o
override correspondente e entrada inválida é rejeitada. A alteração efetiva
incrementa `customization_revision` por UPDATE condicional sobre `expected_revision`
e grava um evento `UPDATE_CUSTOMIZATION` no mesmo commit. Conflito retorna 409
sem escrita. Somente `history` dá acesso aos novos eventos, inclusive no detalhe.
O rollback de classificação aceita somente eventos desse fluxo. Importações,
classificação, notas, vínculos e rollback de classificação escrevem em campos
disjuntos da personalização. [Decisões D1–D12](DEFERRED_ISSUES_AND_UX_REVIEW.md#fin-02--recorte-b--contrato-aprovado).

#### Route coverage and remaining boundaries

The four legacy reads, monthly Dashboard reads, classification/detail/history,
summary and global governance audit now require the certified context. New
classification/rollback events record the authenticated actor and remain atomic.
Category responses remain a flat private catalog, adding scoped label transaction
counts for the existing admin presentation; its hook now consumes the actual DTO.
No aggregate is reclassified as certified wealth or investment performance.

Import-run list/statistics are restricted to the authenticated run author.
Access to Pierre runs additionally requires the certified history capability;
run authorship alone never grants account ownership. Run-specific routes return
404 for another author. These operational checks do not certify MyProfit account
ownership. Other MyProfit financial surfaces and Health/Planning/R2 contracts are
not covered or silently changed by this certificate.

Pierre upload through the generic file endpoint is refused. Pierre run rollback
returns 409: the existing endpoint does not reverse financial effects, and must
not mark a committed import discarded. Governance rollback remains separately
available with its capability. The installments proxy remains 403 even with a
valid certificate: its provider-global aggregates lack an approved account-scoped
payload contract. No provider request occurs on that proxy.

HTTP: existing credential failures remain 401, inactive users remain 400,
uncertified/unauthorized financial access is 403, missing/foreign identified
resources are 404, invalid import data is 422, and unsuccessful fetch/persistence
is a sanitized non-success response. An authorization error never becomes an
empty catalog or zero balance. The frontend ledger client propagates failures,
keeps sessions on 403, hides denied/stale financial results and shows authorization
pending. The existing button updates its last-success time only after an explicit
successful import response, and refreshes data after success.

#### Operator activation procedure — pending, never run against real data here

Stop the application first. Use the approved external Python from the repository
root. In the operator's own PowerShell session, set private absolute sidecar paths
outside the repository (restrict the directory ACL to the operator/service):

```powershell
$Py = Join-Path $env:LOCALAPPDATA 'FinAnalytics/runtimes/sec-dep-c-py314-0803511/Scripts/python.exe'
$LedgerPrivate = Join-Path $env:LOCALAPPDATA 'FinAnalytics/security/personal-ledger'
$env:LOCAL_LEDGER_INSTALLATION_FILE = Join-Path $LedgerPrivate 'installation.json'
$env:LOCAL_LEDGER_CERTIFICATE_FILE = Join-Path $LedgerPrivate 'certificate-v1.json'
$LedgerReview = Join-Path $LedgerPrivate 'review-v1.json'
# First installation only; skip init when installation.json already exists.
& $Py -m scripts.certify_local_ledger init
& $Py -m scripts.certify_local_ledger prepare --review $LedgerReview
```

`prepare` opens the configured existing SQLite file read-only; it never creates
tables or calls Pierre. In that private review file, verify the user UUID,
installation/database identity, connection binding, every exact account key/name
and historical inventory counts. Independently confirm the provider connection
and accounts in the owner's own records/provider interface. Replace every
`PENDING OWNER REVIEW` evidence field, including `connection_evidence`, with a
brief non-secret basis for that confirmation. Do not put credentials, CPF,
financial amounts or copied provider payloads into evidence. Do not share the
review with the agent or commit it. If anything is unknown or ambiguous, stop;
no automatic historical attribution or cleanup is authorized.

For colliding account IDs, also complete `account_collision_confirmations` as
specified below. An existing installation must **not** run `init` again. To resume
the interrupted preparation, keep its marker and private certificates untouched,
choose a new private review filename and run only `prepare`, with the application
stopped and the intended existing SQLite configuration verified by the operator.

For the already initialized installation in TSK-SEC-LEDGER-A-COLLISION-CHECKPOINT,
the following is an instruction for the operator's later execution, not an
action performed by the checkpoint. Use the same approved configuration/session
for the operational database, server secret and Pierre connection; verify its
database target privately without displaying credentials. With the application
already stopped, run from PowerShell:

```powershell
Set-Location -LiteralPath '<caminho-do-checkout>\fin_analytics_v2'
$Py = Join-Path $env:LOCALAPPDATA 'FinAnalytics/runtimes/sec-dep-c-py314-0803511/Scripts/python.exe'
$LedgerPrivate = Join-Path $env:LOCALAPPDATA 'FinAnalytics/security/personal-ledger'
$env:LOCAL_LEDGER_INSTALLATION_FILE = Join-Path $LedgerPrivate 'installation.json'
if (-not (Test-Path -LiteralPath $env:LOCAL_LEDGER_INSTALLATION_FILE -PathType Leaf)) {
    throw 'Existing installation marker not found; stop without running init.'
}
$LedgerReview = Join-Path $LedgerPrivate ('review-collisions-' + [guid]::NewGuid().ToString('N') + '.json')
& $Py -m scripts.certify_local_ledger prepare --review $LedgerReview
if ($LASTEXITCODE -ne 0) { throw 'Prepare failed; stop without certifying or activating import.' }
$LedgerReview
```

`review-v1.json` was not successfully created according to the owner; this
procedure neither depends on it nor overwrites any existing review. Exclusive
file creation also refuses a destination that already exists. `prepare` opens
the existing SQLite with `mode=ro`, inventories every account (seven keys and
three repeated-ID pairs for the reported unchanged operational baseline), and
writes only the new private review file. It neither emits a certificate nor
activates any capability. Actual seven-key/three-pair output must be checked by
the operator; the checkpoint does not claim to have observed the real inventory.

Preserve the generated inventory/identity fields and account order. In
`account_confirmations`, retain each exact `provider`, `external_id`, and `name`,
and replace its `evidence` placeholder with individual owner evidence (1–500
characters, nonblank). Replace top-level `connection_evidence` with the owner's
nonblank connection evidence (1–500 characters). No evidence may remain
`PENDING OWNER REVIEW`. In each of the three generated
`account_collision_confirmations` entries retain its actual `external_id` and
complete `relationship`, `evidence` and, before requesting import,
`import_provider` exactly as defined below. The reported equivalent groups 1 and
2 correspond to `SAME_FINANCIAL_ACCOUNT`; the reported distinct group 3
corresponds to `DISTINCT_FINANCIAL_ACCOUNTS`. The operator must identify the actual
IDs privately and independently confirm the routing namespace; this document
does not assign IDs or select `pierre`/`PIERRE` for any real pair. There is no
additional distinct-account boolean or CLI collision flag. Future certification
requires the existing `--confirm-reviewed-accounts`,
`--confirm-reviewed-connection` and explicit `--capability` flags. None is needed
for prepare, and no certification or activation command is executed here.

After that human review, explicitly issue only the capabilities intended:

```powershell
& $Py -m scripts.certify_local_ledger certify --review $LedgerReview --days 30 `
  --confirm-reviewed-accounts --confirm-reviewed-connection `
  --capability read --capability import --capability history --capability governance.write
$env:LOCAL_LEDGER_ENABLED = 'true'
```

All CLI exit codes must be 0 before proceeding. Existing installation, review
and certificate files are never overwritten by init/prepare/certify; choose new
review/certificate filenames for renewal and retain prior evidence privately.
Start the unchanged launcher from this same configured session; persist these
non-secret settings only through the owner's separately reviewed local setup.
Neither the launcher nor `.env` was edited by this task. The configured existing
server credentials are read internally; no credential is requested as CLI input.
Lifetime is 1–30 days. To revoke, stop the application, run:

```powershell
& $Py -m scripts.certify_local_ledger revoke
```

This rotates the installation generation without modifying SQLite. Reissuing
requires fresh review. A changed database file, connection, account set, new
application user or unreviewed namespace collision requires review again. V1 deliberately
does not provision previously unknown financial accounts. That requires a later
bounded enrollment/reconciliation task, not manual edits to the financial DB.
Before the first real import: verify backup/recovery arrangements, private ACLs,
the intended configured database/runtime, certificate validity and then conduct
the owner's separately supervised operational acceptance. No real-import success
is claimed here. R4, deploy, JWT legacy sunset and global security remain gated.

#### Synthetic evidence

Mounted FastAPI tests keep real JWT and financial guard dependencies; only the
database boundary points to disposable synthetic SQLite. Fake Pierre and mocked
HTTP transport prevent external calls. The suites cover both import endpoints,
idempotence, Decimal, partial/provider/persistence failures, rollback of all
effects, retained governance/audit, user/capability/revocation/expiry/integrity
denials, namespace compatibility, adjacent routes, run access and offline review.
Frontend tests exercise the rendered import button and private catalog hooks.
Exact final validation results are recorded in CURRENT_STATE.md. No historical
1339-test ritual, real database access by tests, or provider call is evidence here.

#### Account identity collision compatibility — 2026-10-31

TSK-SEC-LEDGER-A-ACCOUNT-IDENTITY-COLLISIONS reconciles the prior global account-ID
uniqueness requirement with the existing composite schema. `inventory()` no
longer rejects accounts merely because their external IDs coincide. Composite
uniqueness, allowed namespaces, exact transaction-to-account references, category
namespace checks and exact audit-to-transaction references remain enforced.
The importer's former last-wins map by account ID was unsafe once this inventory
restriction was removed; it now constructs an unambiguous signed binding.

Every stored account still requires individual evidence in
`account_confirmations`, including zero-history rows and similarly named rows.
In addition, `prepare` emits one pending `account_collision_confirmations` entry
for each external ID present under both exact namespaces. Each entry binds that
ID to **both** keys already listed in the complete account inventory and requires:

- `relationship`: `SAME_FINANCIAL_ACCOUNT` or `DISTINCT_FINANCIAL_ACCOUNTS`;
- `evidence`: the owner's non-secret basis for that specific relationship;
- `import_provider`: exactly `pierre` or `PIERRE`, selecting the stored account
  represented by this certified connection's unqualified `account_id`. This is
  mandatory when requesting `import`; it may remain null for a read-only review.

Missing, pending, repeated, extraneous or invalid collision decisions deny
issuance and runtime validation. All decisions and routing selections are inside
the HMAC-signed certificate. This is an additive V1 field: preexisting certificates
without account collisions remain compatible; a certificate covering colliding
accounts without all decisions is refused. No private sidecar is upgraded or
rewritten automatically. Changes require a fresh offline review and issuance.

Equivalence records a human assertion only: both keys, RAW rows, classifications
and audit history remain independent and preserved. Distinct accounts require
the same individual proof and routing decision. Neither names nor existing
transaction volume select a namespace. The seventh similarly named account with
a different external ID remains individually reviewed, with no inferred
equivalence to any pair. Unconfirmed pair relationships block certification;
unconfirmed routing blocks import capability. If the provider uses the same
unqualified ID for two genuinely distinct accounts within this connection, this
format cannot safely import both: stop and establish a separately governed,
qualified upstream identity contract. Do not use a routing choice to conceal
unresolved upstream ambiguity.

For an existing transaction, the importer retains its exact transaction key and
refuses a different destination account namespace before any write. Reads expose
`account_provider` alongside `account_external_id`; the governance account filter
accepts an explicit pair and returns 422 for an ambiguous ID-only filter. The
existing account-name lookup and transaction classification/history/rollback
repositories already use composite identities. The mapper's default `pierre`
is replaced only by the certified binding, never by a caller-supplied namespace.
Category normalization concerns labels only, not account/provider identity.
The older application import service/adapters still use their historical fixed
namespace, but neither mounted import route invokes them; no new authority is
granted to those paths. Their future reuse would require explicit scope review.

Operational evidence supplied by the owner (seven accounts, 1,533 transactions,
51 categories, 1,579 audit events, one active user; two equivalent pairs, one
distinct pair and an additional account with an uncertified relationship) is
**USER-REPORTED MANUAL PASS — NOT DIRECTLY OBSERVED BY AGENT** for the reported
inspection only. It is not signed certification or real-import acceptance. This
task did not open the operational database or private certification files, call
Pierre, run migrations, or perform any operational CLI action. Synthetic fixtures
use seven keys and deliberately reduced history counts, preserving both empty
uppercase accounts and lowercase historical/audit links. Verification and the
remaining operational gate are recorded in CURRENT_STATE.md.

### TSK-SEC-AUTH-LEGACY-ROUTES — 2026-10-30 (historical containment)

#### Isolated publication reconciliation

When remote `develop` confirms the commit containing this reconciliation, the
state is `PARTIALLY MITIGATED / INDEPENDENTLY REVIEWED / COMMITTED / PUSHED / OWNERSHIP PENDING`.
Until that confirmation, publication remains pending. The isolated publication
line reapplies the two security commits with provenance, as
`13fc8fa8f216021939d519739c1c80d74617f734` and
`e90e58571fd47d70a7496157b3664b2bfb54d0a3`, directly on base
`0803511d490dfc9746e0792ddc899f1abbbc9c8d`. Their seven blobs matched original
checkpoint `85783071068b86f5150298bd5c722c8213a70cf4` before this documentation
reconciliation. The reapplied SHAs differ from the original local commits.
Original local `develop` and its checkpoint remain intact; launcher commit
`b754e6e3665bb0a644d7c06edd1cb79473633468` is not in this publication line.
These two histories require a separately authorized future reconciliation.

The independent approval and three informational findings reported by the owner
remain as recorded below. Ownership is not certified; all five operations
remain blocked for authenticated users, and adjacent routes in
`INF-SEC-LEGACY-01` still require treatment. Publication does not imply deploy
or global multi-user security approval. No deploy was performed in this task.

**SEC-AUTH-LEGACY-ROUTES = PARTIALLY MITIGATED / OWNERSHIP PENDING.**
Local authentication and fail-closed containment are implemented and validated;
safe authenticated operation is not enabled. No global security approval follows.

#### Independent review and checkpoint

The project owner reports that Gemini 4 Argon independently reviewed this
containment and returned **APPROVED WITH INFORMATIONAL FINDINGS** and
**APPROVED FOR LOCAL CHECKPOINT**: **0 BLOCKING, 0 MATERIAL, 0 MINOR,
3 INFORMATIONAL**. The review also confirmed structural OpenAPI equivalence to
the baseline after removing the five intentional OAuth2 requirements. This is
the owner's report of the review; the review artifact and auditor-generated
file hashes were not supplied in this checkpoint session.

- **INF-SEC-LEGACY-01:** Adjacent authenticated routes can still read or modify
  legacy-ledger data without certified ownership. This preexisting risk is outside
  the five-route containment and blocks global multi-user isolation certification;
  it does not invalidate the approved local containment.
- **INF-SEC-LEGACY-02:** Expired tokens are covered by the shared JWT suite.
  Adding them directly to the five-route parameterized matrix is optional
  complementary coverage, not a demonstrated failure.
- **INF-SEC-LEGACY-03:** Frontend handling can turn a 403 into a generic empty
  state, limiting UX and diagnosis. No fabricated balance or improper financial
  write was evidenced by this finding.

The intended state after both authorized local commits succeed is
`PARTIALLY MITIGATED / INDEPENDENTLY REVIEWED / COMMITTED LOCALLY / PUBLICATION PENDING / OWNERSHIP PENDING`.
Until both commits exist, the checkpoint is not complete. This does not reopen
the five operations, certify their ownership or approve global security. The
earlier preflight and validation below describe their original point in time.

#### Preflight and actual exposure

Branch `develop`, HEAD `b754e6e3665bb0a644d7c06edd1cb79473633468`, local
`origin/develop` ref `0803511d490dfc9746e0792ddc899f1abbbc9c8d`, empty index,
one local commit ahead of that ref. No live remote refresh was performed.
HEAD contains only README.md and scripts/start_dev.ps1 changes. The only
preexisting dirty path was scripts/start_dev.ps1: no textual diff, Git reports
`i/lf w/mixed`, and warns about LF-to-CRLF conversion. Its SHA-256 before and
after this task is
`390ddb77d74a623da9b2025f5e636f78409f1e472d00a2eb299f1fd87d68dd1c`.
The launcher and README were not edited; no line-ending correction was made.

`backend/main.py` actually mounts these five operations under `/api/v1`:

- `GET /accounts`, `/transactions`, `/categories`, `/dashboard`: owned by
  `backend/domains/pierre/read_router.py`.
- `POST /pierre/import`: owned by `backend/domains/pierre/router.py`.

The separate `backend/api/routers/accounts.py` and `transactions.py` are not
mounted by this app. Their authenticated signatures do not protect the mounted
legacy handlers. They were inspected but neither substituted nor modified.
Dashboard subpaths belong to a separate router; this task does not change them.

Before the fix, real TestClient requests to all five mounted operations returned
**200 both without Authorization and with an invalid Bearer**: ten expected
credential-gate failures (`10 failed, 44 deselected, 36 warnings`). All data
was synthetic. For POST, the real pipeline class was replaced at its router
binding with a fake async pipeline returning empty counts; no real import ran.
The pre-fix OpenAPI also had no `security` requirement on those five operations.

#### Authentication risk A and ownership risk B

Risk A was absent authentication on the two legacy routers. Risk B is independent:
`AccountService`, `TransactionService` and `CategoryService` call repository
`list_all`, which executes unfiltered table reads. Dashboard counts accounts
and categories and aggregates the whole transactions table. No handler received
an authenticated data scope. Legacy Account is keyed by `(provider, external_id)`;
Transaction links to that composite account key; Category is keyed by
`(provider, name)`. None has `user_id` or a certified user-to-account relation.
The audit log's reserved `changed_by` field is not ownership.

The real `PierreImportPipeline` fetches through `PierreConnector`, maps rows,
then calls account save, category save-if-absent and transaction save. Those
services commit independently; the endpoint therefore has financial-write
potential, including partial persistence on a later error. This was established
by code inspection only; no provider, real pipeline or financial import ran.

ADR-023 certifies a guarded MyProfit snapshot source, not Pierre raw account
ownership. R2's locked contract section 19 authorizes the single-user bridge
for observed income; it does not authorize these raw lists, aggregates or writes.
ADR-017's consolidated Health semantics likewise cannot grant these routes
ownership. No applicable explicit single-tenant authorization was found for
these five operations. Counting one user, checking role or accepting a provider
identifier cannot establish ownership here.

#### Implemented containment and pending decision

Both routers now require the shared
`backend/api/dependencies/legacy_financial.py::require_certified_legacy_financial_scope`.
It first depends on the existing `get_current_user`, then unconditionally
denies the uncertified financial scope with a generic **403**. It does not
inspect financial tables, construct services/pipelines, assign ownership or
create a second JWT validator. Request handlers and financial DTOs are unchanged.

For each of the five operations: missing/invalid Bearer, refresh-as-access and
nonexistent user return **401** with `WWW-Authenticate: Bearer`; inactive users
retain the existing authentication dependency's **400** denial. Valid typed
and transitional untyped access tokens authenticate and then receive **403**.
Even a database containing exactly one application user remains denied.
This intentionally makes these capabilities unavailable to authenticated users.

**Decision required before reopening:** approve a route-specific, enforceable
local-tenant contract (including import authorization and failure conditions),
or separately design certified account/transaction/category ownership and
import scope, with explicit authorization for any schema/migration work. No
such domain or schema change was made here. `SEC-JWT-LEGACY — REMOVAL PENDING`
remains independent; its policy and token issuance were not changed.

#### Frontend consumers and availability impact

Source inspection excluded `frontend/src/all_files.txt`, which is a snapshot:

- `/accounts`: `useAccounts.ts` feeds `app/accounts/page.tsx`;
  `app/transactions/page.tsx` also loads account filter options.
- `/categories`: transaction filter options and `useCategoriesAdmin.ts`, used
  by `CategoriesTab.tsx` under `app/governance/data/categories/page.tsx`.
- `/transactions`: category drilldown in `app/categories/page.tsx` and period
  drilldown in `components/dashboard/DashboardPage.tsx`. `useTransactions.ts`
  is an unused stub, not an active API consumer.
- `/dashboard`: no direct request to the exact legacy aggregate path was found
  in current executable frontend source. DashboardPage uses `/dashboard/*`
  subpaths and `/governance/transactions`, which are distinct operations.
- `/pierre/import`: DashboardPage's explicit import action on `app/page.tsx`.

The four legacy GET handlers declare no query parameters. Accounts, transactions
and categories return flat arrays of AccountOut, TransactionOut and CategoryOut;
dashboard returns total_accounts/categories/transactions/amount. Frontend filters
such as is_active/type, dates/category and limit/offset do not create server
scope; the legacy handlers ignore them. The category admin consumer's expected
paginated envelope is also an existing mismatch. POST accepts only optional
start_date/end_date and returns success/counts, not an ownership selector.
No frontend fix is included. `lib/api.ts` already sends Bearer when present,
redirects on 401 and handles other failures as API errors/null through
fetchFromAPI. The new 403 can therefore appear as unavailable/empty lists,
filters, drilldowns or failed import. Human visual acceptance was not performed.

#### Local validation, OpenAPI and reproducibility

Runtime: the existing approved external
`%LOCALAPPDATA%/FinAnalytics/runtimes/sec-dep-c-py314-0803511/Scripts/python.exe`,
CPython 3.14.0 AMD64. No runtime, .venv or dependencies were modified.
All pytest commands ran from repository root. Root conftest selects isolated
SQLite before application imports. New HTTP fixtures additionally create their
own disposable SQLite database with real persisted synthetic users, accounts,
categories and transactions, real async user repository and real JWT dependency.
Financial scopes are intentionally not attributed to the synthetic users.

The new 54 tests cover the five-operation credential matrix, two active users,
current/legacy access tokens, single-user denial, import bodies, and OAuth2
metadata. For blocked requests, service and pipeline constructors are not called
and the fake pipeline is never awaited. SQL is limited to user SELECTs; SQLite
query_only and statement checks prohibit writes, and complete before/after
synthetic database dumps match. Real connector construction and external
create_connection calls are tripwired. Per-user financial isolation cannot be
certified without ownership; denial for both users proves containment only.

Focused: **120 passed, 104 warnings** (54 new + 66 JWT).
Expanded: **1339 passed, 218 warnings**, 56 files, 36.80 seconds, zero
failures/errors/skips, in one process. Selection: the prior 51-file JWT /
Planning / Goals / Profile / observed income / Smart Context / FIRE / Wealth
Home / bootstrap / multipart / Health selection plus this new file, Pierre
client/import-service, Starlette limits and Python 3.14 compatibility tests.
Providers in regression tests are mocked. Synthetic persistence/rollback tests
in the wider suite do not imply a real financial import; new route HTTP tests
write no financial rows after fixture seeding. Warnings remain visible:
Pydantic Config, datetime/dateutil, Goals AsyncMock, multipart and
Starlette/HTTPX/AnyIO deprecations. No full backend-suite claim is made.

OpenAPI remains **61 paths / 65 operations**. Parsed complete JSON comparison
proves the only delta is `security: [{"OAuth2PasswordBearer": []}]` added to
the five operations; schemas, operation IDs, response metadata and other paths
are identical. No identical-hash gate is imposed on this authorized change:
before `99bd6b774646a55fb84c30b36c21ac840fe79d5b5a865612bfdd43cd254d2176`,
after `588c7f974f3e1cba17a82a129d0118f81e5f74131125155c3669ced07621dc4d`.

Artifacts (synthetic only) are retained outside the repository under
`%TEMP%/finanalytics-sec-auth-legacy-b754e6e`: pre/post OpenAPI JSON,
disposable pytest directories, regression file list and output. The earlier
`.pytest_tmp/tsk_sec_jwt_retry` evidence was preserved. Reproduce final coverage:

```powershell
$legacyPython = Join-Path $env:LOCALAPPDATA 'FinAnalytics/runtimes/sec-dep-c-py314-0803511/Scripts/python.exe'
$legacyRunRoot = Join-Path $env:TEMP ('finanalytics-sec-auth-legacy-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $legacyRunRoot -ErrorAction Stop | Out-Null
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:JWT_SECRET = 'synthetic-legacy-regression-secret-only'
$env:TEST_DATABASE_URL = 'sqlite+aiosqlite:///' + (Join-Path $legacyRunRoot 'regression.db').Replace('\','/')
$legacyJwtFiles = @(rg --files tests/unit | Where-Object { $_ -match 'test_(jwt_|planning_|goal|profile_context_api|income_candidate_api|fire_|wealth_home_|smart_context_|smart_financial_context_|recurring_income_|database_bootstrap_safety)' } | Sort-Object)
$legacyRegressionFiles = @($legacyJwtFiles) + @('tests/unit/test_multipart_security_compatibility.py') + @(rg --files backend/tests/domains/health | Where-Object { $_ -match '\.py$' } | Sort-Object) + @('tests/unit/test_legacy_financial_route_security.py', 'tests/unit/test_pierre_client.py', 'tests/unit/test_pierre_import_service.py', 'tests/unit/test_starlette_form_limits.py', 'tests/unit/test_python314_dependency_compatibility.py')
& $legacyPython -m pytest @legacyRegressionFiles -q -p no:cacheprovider "--basetemp=$legacyRunRoot/regression-pytest"
```

Changed scope: three production files (shared containment dependency and the
two legacy routers), one HTTP test file, and this owner plus CURRENT_STATE and
CHANGELOG. Index remains empty; HEAD and the preexisting launcher bytes are
preserved. No staging, commit, push, deploy, migration, personal data, Engine,
frontend, CORS/session work, R4 or product-model execution. Other exposed
routers were not remediated or globally certified by this bounded task.
Independent security review is recommended for the dependency ordering,
scope decision and consumer availability impact before any reopening/publication.

### TSK-SEC-JWT-01 — published remediation (2026-10-29)

At published baseline `0ac08c11ba4a05342641c0c9365977c9d2c727e6`, a
synthetic, correctly signed refresh token returned HTTP 200 from the real
Profile context router using the real `get_current_user`. A valid access token
also returned 200; a signed `sub="not-a-uuid"` returned 500. The pre-fix run was
`1 passed, 2 failed, 2 warnings`. Root cause: shared HS256 validation checked
signature/expiry but not token purpose, and UUID parsing errors escaped the
credential boundary. No personal user/token or live service was used.

The local correction adds `type="access"` to newly issued access tokens;
refresh tokens retain `type="refresh"`. Existing claims, lifetimes, HS256, configured
secret, `IJWTService`, login response and `AuthTokenDTO` remain unchanged.
The HTTP dependency alone owns the access-purpose policy after verified decode:
explicit `access` is allowed; refresh, unknown, null and other invalid types
return the existing uniform credential HTTP 401 with `WWW-Authenticate: Bearer`.
Expiration is required and verified. Invalid/missing/non-UUID subjects return
401, and UUID parsing cannot escape as 500. Missing tokens keep OAuth2's
existing 401; nonexistent users keep 401 and inactive users keep the existing
400 denial. No financial response or JWT payload is included in these errors.
The generic JWT verifier still verifies both token kinds; it is not access
authorization. No unverified claims grant access.

`SEC-JWT-LEGACY — REMOVAL PENDING`: transitional compatibility accepts an absent
`type` only through the same signature, required expiration, UUID and active-user
checks. An explicit null or refresh type cannot enter this branch. No compatibility configuration was
added. This branch does not switch off automatically: remove it in a bounded
follow-up after publication/deployment and the maximum configured lifetime of
the last pre-change access token (default 60 minutes), once all old issuers
have stopped. Existing legitimate sessions need no mass invalidation. This is
not a permanent promise to support untyped tokens.

Checkpoint regression on 2026-10-29 reran the same 43-file selection in a
single process: **1161 passed, 121 warnings, 0 failed, 0 errors, 0 skipped**
in 28.29 seconds. It used the repository virtualenv, a new dedicated parent
under the OS temporary directory, a new `pytest` child as `--basetemp`, and a
dedicated disposable SQLite `TEST_DATABASE_URL`. The warnings were the same
Pydantic, `datetime.utcnow()` and Goals AsyncMock categories described below.
No production database, network, or model was used. Reproducible PowerShell:

```powershell
$jwtTempParent = Join-Path $env:TEMP ('finanalytics-sec-jwt-checkpoint-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $jwtTempParent -ErrorAction Stop | Out-Null
$jwtTempBase = Join-Path $jwtTempParent 'pytest'
$jwtTestDbPath = (Join-Path $jwtTempParent 'isolated-test.db').Replace('\','/')
$env:TEST_DATABASE_URL = 'sqlite+aiosqlite:///' + $jwtTestDbPath
$jwtRegressionFiles = @(rg --files tests/unit | Where-Object { $_ -match 'test_(jwt_|planning_|goal|profile_context_api|income_candidate_api|fire_|wealth_home_|smart_context_|smart_financial_context_|recurring_income_|database_bootstrap_safety)' } | Sort-Object)
.\.venv\Scripts\python.exe -m pytest @jwtRegressionFiles -q -p no:cacheprovider "--basetemp=$jwtTempBase"
```

Two focused files (`tests/unit/test_jwt_service.py` and
`tests/unit/test_jwt_auth_boundary.py`) cover issuance/expiry/jti/signatures,
purpose and malformed claims, expired/absent/invalid/tampered/wrong-algorithm
tokens, legacy access, absent/inactive users, login and DTO parity. Production
Planning, Profile and Financial Context routes run through real authentication
with mocked infrastructure; the Planning projection uses its certified engine.
Captured DEBUG logs and error canaries contain no tested secret/token/password
or private financial/identity payload. This is bounded test evidence, not a
global logging or authentication security certification.

Executed from repository root, using the existing Python 3.14 virtualenv:

```powershell
# Before correction, this file contained only the three reproduction cases:
.\.venv\Scripts\python.exe -m pytest tests/unit/test_jwt_auth_boundary.py -q -p no:cacheprovider --basetemp=.pytest_tmp/tsk_sec_jwt_before
# Final focused coverage: 66 passed, 11 warnings
.\.venv\Scripts\python.exe -m pytest tests/unit/test_jwt_service.py tests/unit/test_jwt_auth_boundary.py -q -p no:cacheprovider --basetemp=.pytest_tmp/tsk_sec_jwt_focused_final
# Expanded regression selection, including the 66 new cases:
$jwtRegressionFiles = @(rg --files tests/unit | Where-Object { $_ -match 'test_(jwt_|planning_|goal|profile_context_api|income_candidate_api|fire_|wealth_home_|smart_context_|smart_financial_context_|recurring_income_|database_bootstrap_safety)' } | Sort-Object)
.\.venv\Scripts\python.exe -m pytest @jwtRegressionFiles -q -p no:cacheprovider --basetemp=.pytest_tmp/tsk_sec_jwt_regression
```

The expanded run returned `1156 passed, 121 warnings, 5 errors`; all errors were
`tmp_path` setup `WinError 3` because `.pytest_tmp` did not yet exist. Created
that parent directory, then reran exactly the five affected nodes:

```powershell
New-Item -ItemType Directory -Path .pytest_tmp -Force | Out-Null
.\.venv\Scripts\python.exe -m pytest tests/unit/test_database_bootstrap_safety.py::test_engine_uses_canonical_configured_database_url tests/unit/test_database_bootstrap_safety.py::test_runtime_engines_enable_sqlite_foreign_keys tests/unit/test_database_bootstrap_safety.py::test_backend_main_import_does_not_mutate_schema tests/unit/test_database_bootstrap_safety.py::test_backend_main_import_never_calls_create_all tests/unit/test_smart_context_migration.py::test_b1_migration_upgrade_downgrade_and_metadata_sync -q -p no:cacheprovider --basetemp=.pytest_tmp/tsk_sec_jwt_retry
```

Retry: `5 passed`, no warnings; all 1,161 distinct selected cases passed across
these two runs, not a single 1,161-pass run. Observed warnings were existing
Pydantic class-config deprecations, `datetime.utcnow()` deprecations and Goals
AsyncMock unawaited-coroutine warnings. The first plain `python -m pytest`
attempt selected system Python 3.12 without pytest; no dependency was installed.
An intermediate focused run was `64 passed, 2 failed, 11 warnings` due solely
to new tests using `nominal_final_wealth` instead of the existing `final_wealth`;
the assertions were corrected before the final 66-pass run. Immediately after
the production fix, the original three cases passed (`3 passed, 2 warnings`).

Status: vulnerability reproduced, correction implemented and selected tests
passed; remediation **IMPLEMENTED / VALIDATED / COMMITTED / PUSHED**.
Functional commit `79c7280ce6eb6a8ab362759ac4d884264b4be8ff` and documentary
commit `1684ecc57dd66ff0280a31bb6d5688645b26c503` were published to `develop`
and confirmed by the prior controlled push's real `git ls-remote` response.
Publication does not imply deployment; legacy compatibility remains pending.
No active database, internet, new migration/dependency, frontend, financial
Engine, secret rotation, refresh endpoint/rotation, revocation or AI change.
The existing security follow-up queue remains in `IMPLEMENTATION_ROADMAP.md`;
global system security is not approved by this remediation.

### SEC-DEP-C - 2026-10-30: VALIDATED / CHECKPOINT PENDING

The owner explicitly retained ordinary CPython 3.14 on Windows and authorized
the bounded pandas 2.x / SQLAlchemy 2.0.x / test-dependency reconciliation.
Preflight: develop, HEAD `1684ecc57dd66ff0280a31bb6d5688645b26c503`, five modified
files, two untracked tests, empty index. All seven paths were snapshotted before
C; the A/B evidence and both prior parser test modules are preserved. Main venv
still has the same 117 distribution name/version pairs, including pandas 3.0.3,
SQLAlchemy 2.0.51, Starlette 1.1.0 and multipart 0.0.32. It was not upgraded.

#### Selected manifest and rationale

- FastAPI 0.103.2 -> **0.139.2**, Pydantic 2.4.2 -> **2.13.4**, new explicit
  **Starlette 1.3.1**; settings **2.14.2** retained. This adopts B's investigated
  framework basis, resolves settings' Pydantic >=2.7 requirement and FastAPI's
  old Starlette <0.28 constraint. Current metadata and the real resolver accept
  the combination; it is not an arbitrary override with --no-deps.
- pandas 2.1.1 -> **2.3.3**. Its [official release notes](https://pandas.pydata.org/docs/whatsnew/v2.3.3.html)
  explicitly support Python 3.14 and [PyPI](https://pypi.org/pypi/pandas/2.3.3/json)
  supplies a cp314 Windows AMD64 wheel. Series 2.x is retained; no pandas 3.x
  migration. Direct backend imports of pandas were not found: the actual
  DataFrame consumer is YFinanceProvider through yfinance. MyProfit CSV parsing
  uses stdlib csv and existing legacy numeric conversions; Pierre uses its own
  normalization/Decimal path. Neither parser nor any financial calculation changed.
- SQLAlchemy 2.0.21 -> **2.0.44**. This is the authorized initial compatible
  2.0-series floor; [upstream's changelog](https://docs.sqlalchemy.org/en/20/changelog/changelog_20.html#change-2.0.44)
  records Python 3.14/greenlet installation support. The resolver uses a pure
  Python wheel plus greenlet 3.5.6's native wheel; a native SQLAlchemy cp314
  Windows wheel is not required for this selected distribution. Imports and
  real sync/async SQLite transactions now work; no ORM/Core conversion or DDL
  change to application models was needed.
- pytest 7.4.2 -> **9.0.3**, explicitly separately authorized in the user's
  reply, plus new **pytest-asyncio 1.4.0**. [Plugin metadata](https://pypi.org/pypi/pytest-asyncio/1.4.0/json)
  supports Python 3.14 and requires pytest >=8.4,<10. 9.0.3 is the first fixed
  version for [GHSA-6w46-j5rx-g56g / CVE-2025-71176](https://github.com/advisories/GHSA-6w46-j5rx-g56g),
  rather than adopting main's 9.1.1 just for alignment. The advisory describes
  UNIX temporary-directory handling; Windows exploitation was not reproduced.
  The existing single requirements.txt already contains pytest, so the plugin
  stays there; no new packaging/development-requirements system was created.
- **python-multipart 0.0.31** is preserved unchanged from A. Every other direct
  pin is retained, including HTTPX 0.28.1, aiosqlite 0.22.1, yfinance 0.2.31,
  bcrypt 4.0.1, python-jose 3.5.0 and the existing Google SDK. No provider/model
  was executed. Settings itself did not need another update.

The two alternatives in B remain historical evidence. C's single selected
combination resolves the specific blockers without promoting pandas 3.x,
SQLAlchemy 2.1, every installed package, or other direct dependency families.

#### Clean installation and actual resolution

Runtime: **CPython 3.14.0, MSC v.1944 64 bit (AMD64), Py_GIL_DISABLED=0**;
SQLite **3.50.4**. A new `clean-final` venv was created with stdlib
`venv.EnvBuilder(with_pip=True).create(root / 'clean-final')`, using the main
interpreter only to create it. No installed packages were copied. The complete
candidate manifest was its first dependency installation, not a framework-only
probe. Installation exited **0**, all **77 resolved distributions used wheels**,
and `pip check` returned **No broken requirements found**. Including bootstrap
pip 25.2, the fresh environment has **78 distributions**. No compiler or global
configuration was installed. The final repository requirements match the
installed candidate's entries and comments (ignoring blank lines/line endings).

Resolved transitives (direct pins are in requirements.txt; pip is venv bootstrap):

```text
Mako==1.4.3 MarkupSafe==3.0.4 Pygments==2.21.0 annotated-doc==0.0.5
annotated-types==0.8.0 anyio==4.15.1 appdirs==1.4.4 beautifulsoup4==4.15.0
certifi==2026.10.23 cffi==2.1.1 charset-normalizer==3.5.2 click==8.5.0
colorama==0.4.6 cryptography==50.0.2 ecdsa==0.19.2 frozendict==2.5.0
google-ai-generativelanguage==0.6.15 google-api-core==2.25.2
google-api-python-client==2.201.0 google-auth==2.62.0 google-auth-httplib2==0.4.4
googleapis-common-protos==1.75.0 greenlet==3.5.6 grpcio==1.85.0
grpcio-status==1.71.2 h11==0.16.0 html5lib==1.1 httpcore==1.0.9 httplib2==0.32.1
idna==3.20 iniconfig==2.3.1 lxml==6.1.3 multitasking==0.0.13 numpy==2.5.4
packaging==26.3 peewee==4.5.3 pluggy==1.7.0 proto-plus==1.28.2 protobuf==5.29.6
pyasn1==0.6.5 pyasn1-modules==0.4.2 pycparser==3.12 pydantic-core==2.46.4
pyparsing==3.3.3 python-dotenv==1.2.4 pytz==2026.6 rsa==4.9.1 six==1.17.0
soupsieve==3.0.4 tqdm==4.70.1 typing-inspection==0.4.4 typing-extensions==4.16.0
tzdata==2026.6 tzlocal==5.4.5 uritemplate==4.2.0 urllib3==2.8.0 webencodings==0.6.1
```

Compared with main's 117-distribution snapshot, 73 names overlap, five are newly
resolved (appdirs, frozendict, html5lib, lxml, webencodings), and 44 main-only
distributions are absent. Of the shared names, 45 versions differ. Important
differences include main/candidate: pandas 3.0.3/2.3.3, SQLAlchemy 2.0.51/2.0.44,
Starlette 1.1.0/1.3.1, multipart 0.0.32/0.0.31, pytest 9.1.1/9.0.3, yfinance
1.5.1/0.2.31, uvicorn 0.51.0/0.23.2, bcrypt 3.2.0/4.0.1, dateutil
2.9.0.post0/2.8.2, NumPy 2.4.6/2.5.4, greenlet 3.5.1/3.5.6, AnyIO
4.13.0/4.15.1, cryptography 49.0.0/50.0.2, Mako 1.3.12/1.4.3 and urllib3
2.7.0/2.8.0. Direct pins outside the approved families were retained even when
main differs; the transitive inventory above records the actual resolver result.
No claim of identical environments or a complete transitive lock follows:
this proves a clean install with the recorded public index state, not immutable
future resolution. Later installations must recheck transitives/advisories.

#### Compatibility, contracts and current test evidence

All commands ran from the repository root, using `clean-final`'s Python,
synthetic fixtures, separate temporary SQLite URLs and new basetemp children.
Application lifespan, FastAPI TestClient, pandas, yfinance, bcrypt, SQLAlchemy,
pytest and asyncio plugin imports passed. No public application was contacted.

- **Focused:** nine named files, **133 passed, 26 warnings**, 0 failed/errors/
  skipped. Includes the unchanged **9 Starlette limit tests**, **14 multipart
  tests**, **66 JWT tests**, market-data, MyProfit, Pierre client/import tests
  and four new Python-runtime compatibility canaries. These verify exact
  Decimal storage/compiled binding plus commit/rollback through sync and async
  SQLite sessions, and real pandas DataFrame date/order/numeric/empty-history
  consumption by the existing provider with Yahoo mocked. No financial expected
  result or validation assertion was relaxed.
- **Extended:** the exact documented **51-file** A selection, in one process:
  **1243 passed, 125 warnings, 0 failed, 0 errors, 0 skipped**, 33.39 seconds.
  This is a new C execution, not the earlier A result. It exercises JWT/login,
  Planning strict Decimal strings/UUID/dates/null/errors/ownership/A-B budget,
  Goals, Profile/Financial Context, Health, FIRE, Wealth Home and bootstrap safety.
  Starlette's nine tests and the new runtime canaries ran separately in focused
  coverage; they were not substituted for any of those 51 files.
- Warnings were visible: Pydantic class Config deprecations, utcnow/old dateutil
  utcfromtimestamp, existing Goals AsyncMock warning, legacy multipart import,
  Starlette HTTPX fallback and AnyIO BlockingPortal alias deprecations. HTTPX
  remains 0.28.1; no HTTPX2 upgrade or warning suppression was used. No unknown
  asyncio marker or skipped async test concealed missing plugin support.
- **OpenAPI:** fresh main baseline and candidate both have **61 paths / 65
  operations**. Parsed complete JSON objects are equal, covering schemas,
  operation IDs, HTTP errors, nullable/enums and field constraints, not just
  counts. Same canonical sorted compact JSON SHA-256:
  `99bd6b774646a55fb84c30b36c21ac840fe79d5b5a865612bfdd43cd254d2176`.
  Candidate `/openapi.json` through real TestClient also equals the baseline.
  No DTO, endpoint, authentication/ownership, Engine or LOCKED contract changed.

#### Post-resolution security and residual risks

OSV queried all **78 public distribution/version pairs**, including bootstrap
pip. It returned **16 alias records across 3 packages**, resolving to **8 GHSA
records**: ecdsa 0.19.2 (one HIGH), python-jose 3.5.0 (one CRITICAL), pip 25.2
(five MODERATE, one LOW). These were already present in A's inventory; none is
a new critical vulnerability introduced by the changed families. All selected
FastAPI/Starlette/Pydantic/settings/pandas/SQLAlchemy/multipart/pytest/plugin
versions and the other newly resolved transitives returned no matches on this
query. Absence of database matches is not universal security approval.

- Starlette GHSA-82w8-qh3p-5jfq / CVE-2026-54283 is **FIXED AND TESTED in the
  candidate**: 1.3.1 enforces the small urlencoded fields/size limits and retains
  multipart behavior (400 on excess, 200 on exact/below boundaries). Main's
  unchanged 1.1.0 remains affected until a separately authorized environment
  rollout. The B reproduction (7 pass / 2 fail) is retained below.
- python-jose GHSA-3qf3-8w2g-rqmx / CVE-2026-85394 remains **RESIDUAL /
  APPLICABILITY CONDITIONAL**: DER asymmetric public-key/HMAC confusion requires
  a different key setup from the explicit HS256 shared-secret boundary inspected
  here. No patched release is listed; no exploit against this configured path
  is established and JWT policy was not changed.
- ecdsa GHSA-wj6h-64fc-37mp / CVE-2024-23342 remains **RESIDUAL** in the
  distribution inventory; its P-256 signing/timing predicate is not the active
  HS256 JWT signing path. Other hypothetical consumers are not certified safe.
- pip's six GHSA records are **RESIDUAL / CONDITIONAL** installer risks involving
  crafted archives, indexes, URLs or entry points. The venv bootstraps pip 25.2;
  no global/main installer upgrade or untrusted-package experiment was performed.
  Details, severities, ranges and fixes remain in A's per-package inventory.

The previous **122 installed-version GHSA matches** retain their original
versions/severities/applicability below. They are historical main-environment
triage, not 122 proven exploits or a new candidate count. SEC-DEP overall remains
**PARTIALLY REMEDIATED / LOCAL CHANGES** with follow-up security triage; C's
authorized clean-install blockers are resolved. `SEC-JWT-LEGACY = REMOVAL PENDING`,
SEC-JWT-01 remains COMMITTED/PUSHED, Journey A accepted/published, R4 separately
gated and R7 not started. Next step is a separately authorized local checkpoint
review; no stage/commit/push/deploy or main-venv rollout is implied.

Actual commands/evidence paths (temporary root is disposable, outside repo):

```powershell
$depCRoot = Join-Path $env:TEMP 'finanalytics-sec-dep-c-0910887dffc84dde831193a6be0f897e'
$depCPython = Join-Path $depCRoot 'clean-final\Scripts\python.exe'
& $depCPython -m pip --isolated install --prefer-binary --index-url https://pypi.org/simple --report "$depCRoot\final-install-report.json" -r "$depCRoot\candidate-final-requirements.txt"
& $depCPython -m pip check
# PYTHONPATH = repo root; child DATABASE_URL points to final-openapi.db under depCRoot.
& $depCPython "$depCRoot\validate_runtime.py" $depCRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:JWT_SECRET = 'synthetic-sec-dep-c-tests-only'
$env:TEST_DATABASE_URL = 'sqlite+aiosqlite:///' + $depCRoot.Replace('\','/') + '/focused.db'
& $depCPython -m pytest tests/unit/test_starlette_form_limits.py tests/unit/test_multipart_security_compatibility.py tests/unit/test_python314_dependency_compatibility.py tests/unit/test_market_data.py tests/unit/test_myprofit_proventos_parser.py tests/unit/test_pierre_import_service.py tests/unit/test_pierre_client.py tests/unit/test_jwt_service.py tests/unit/test_jwt_auth_boundary.py -q -x -p no:cacheprovider "--basetemp=$depCRoot\focused-pytest"
$jwtRegressionFiles = @(rg --files tests/unit | Where-Object { $_ -match 'test_(jwt_|planning_|goal|profile_context_api|income_candidate_api|fire_|wealth_home_|smart_context_|smart_financial_context_|recurring_income_|database_bootstrap_safety)' } | Sort-Object)
$depRegressionFiles = @($jwtRegressionFiles) + @('tests/unit/test_multipart_security_compatibility.py') + @(rg --files backend/tests/domains/health | Where-Object { $_ -match '\.py$' } | Sort-Object)
# Assert Count == 51 before invoking pytest.
$env:JWT_SECRET = 'synthetic-sec-dep-c-regression-only'
$env:TEST_DATABASE_URL = 'sqlite+aiosqlite:///' + $depCRoot.Replace('\','/') + '/regression.db'
& $depCPython -m pytest @depRegressionFiles -q -x -p no:cacheprovider "--basetemp=$depCRoot\regression-pytest"
.\.venv\Scripts\python.exe "$depCRoot\audit_final.py"
```

The install report, 78-name/version inventory, OSV responses/GHSA details,
baseline/candidate OpenAPI JSON, main-env comparison, focused/regression logs
and initial seven-file snapshots remain under that temporary root, unversioned.
Audit sends only public package names/versions; no secret, private payload or
financial data was sent. Installation used public PyPI and its normal resolver.

### SEC-DEP-B - 2026-10-29: BLOCKED / REQUIRES DECISION (historical checkpoint)

SEC-DEP-A's six authorized pending paths, multipart 0.0.31 pin, test module,
inventory and 122 installed-version GHSA matches are preserved. Preflight was
`develop`, HEAD `1684ecc57dd66ff0280a31bb6d5688645b26c503`, five modified paths,
one untracked multipart test and an empty index. The six files were snapshotted
under a unique OS-temporary directory before this continuation; the principal
venv remains Python 3.14.0 with the same 117 distribution versions. No framework
or scientific pin has been promoted into repository requirements.txt in B.

#### Framework candidates and metadata

Both temporary full-manifest candidates preserve every other existing pin,
including pandas 2.1.1, SQLAlchemy 2.0.21, pytest 7.4.2, HTTPX 0.28.1 and the
prior multipart 0.0.31 correction. Candidate files and environments live outside
the repo. Only two existing framework pins differ plus one new Starlette pin:

- **A, minimum viable framework line:** FastAPI 0.133.1, Starlette 1.3.1,
  Pydantic 2.12.5, pydantic-settings 2.14.2, python-multipart 0.0.31.
  Its framework-only normal `pip install --dry-run --ignore-installed` resolves
  successfully on Python 3.14; pydantic-core resolves to 2.41.5. FastAPI's first
  minor line permitting Starlette 1.3.1 among the checked 0.120-0.139 releases
  is 0.133; A uses that line's patch release rather than 0.133.0.
- **B, validated-environment framework basis with fixed Starlette:** FastAPI
  0.139.2, Starlette 1.3.1, Pydantic 2.13.4, settings 2.14.2, multipart 0.0.31.
  Its framework-only fresh install and `pip check` pass; core is 2.46.4.
  B is the better-supported diagnostic basis because its real parser tests ran,
  but is NOT an approved full-manifest selection: its complete install fails.

Official metadata confirms [FastAPI 0.133.1](https://pypi.org/pypi/fastapi/0.133.1/json)
requires Starlette >=0.40.0 / Pydantic >=2.7.0, while
[0.139.2](https://pypi.org/pypi/fastapi/0.139.2/json) requires Starlette >=0.46.0 /
Pydantic >=2.9.0. Neither has an upper Starlette bound blocking 1.3.1. Both
support Python >=3.10. The original FastAPI 0.103.2 instead requires Starlette
>=0.27.0,<0.28.0 and cannot simply accept the patched 1.3.1 pin.
[Settings 2.14.2](https://pypi.org/pypi/pydantic-settings/2.14.2/json) requires
Pydantic >=2.7.0. The original 2.4.2/settings contradiction was reproduced as
`ResolutionImpossible` with a metadata-only dry-run targeting Python 3.12
wheels; that target avoids attempting to build old pydantic-core on Python
3.14 and is not a change to the runtime used for installation/tests.
[Pydantic 2.12](https://pydantic.dev/articles/pydantic-v2-12-release) introduced
Python 3.14 support; both candidates' core versions have cp314 Windows wheels.
No version was chosen simply because it was latest: current PyPI metadata
reported newer FastAPI/Pydantic/Starlette releases, which were not adopted.

#### Real-parser regression and TestClient semantics

Added `tests/unit/test_starlette_form_limits.py`: nine self-contained unittest
HTTP cases using real Starlette Request.form(), a tiny local ASGI test route,
max_fields=2, max_part_size=4, and bodies below 512 bytes. Both media types test
excess fields, excess size, valid exact boundaries and valid below-boundary
inputs; missing multipart boundary returns 400. No financial app, personal
input, database, public server, request flood or parser monkeypatch is involved.

- **Before, main Starlette 1.1.0:** the final module returned 7 passed,
  2 failures, 0 errors. Too many urlencoded fields and an oversized urlencoded
  field returned 200 instead of 400. Existing multipart limits already worked.
- **After, isolated Starlette 1.3.1 framework probe B:** the same final module
  returned 9 passed, 0 failures/errors/skips. Rejected inputs returned 400;
  accepted boundary inputs returned 200 with unchanged fields. This mitigates
  [GHSA-82w8-qh3p-5jfq / CVE-2026-54283](https://github.com/advisories/GHSA-82w8-qh3p-5jfq)
  in the probe only. The project's main 1.1.0 is still CONFIRMED affected.
- An initial new assertion assumed the urlencoded size limit counted only the
  value. The first 1.3.1 probe consequently had one boundary-test failure.
  Inspection of actual on_field_name/on_field_data callbacks established that
  urlencoded counts encoded name + value, while multipart counts part data.
  The new exact-boundary examples were corrected accordingly, then all nine
  passed. No existing financial or multipart assertions were relaxed.
- One StarletteDeprecationWarning was emitted: TestClient supports HTTPX 0.28.1
  as a deprecated fallback and prefers HTTPX2. The fallback preserves the tested
  status/field behavior; no HTTPX2 dependency or test monkeypatch was introduced.
  These runs were direct unittest diagnostics, not a claimed pytest application
  regression. The new test still fails twice on the intentionally unchanged main
  environment and is not marked skipped or xfailed to hide the vulnerability.

#### Gate A: complete clean installs failed

Created two additional empty Python 3.14 venvs (A/B), without copying any of the
117 main distributions. Each ran normal `pip --isolated install --index-url
https://pypi.org/simple --report <temporary-report> -r <candidate-manifest>`,
without --no-deps or a binary-only restriction. **Both returned exit 1** before
a full environment was installed. The common failure was pandas 2.1.1 source
metadata/build through Meson 1.2.1:

```text
ERROR: Could not find ... Microsoft Visual Studio/Installer/vswhere.exe
error: metadata-generation-failed
```

PyPI has no cp314 wheel for that pandas release. The package therefore entered
a native build, and this host lacks the detected Visual Studio toolchain.
This is the observed failure, not proof that source compilation could never
work on another configured host. No compiler was installed or machine config
changed. Framework-only pip check success cannot satisfy this failed gate;
pip check on a bootstrap-only failed-install venv would not be meaningful.

The remaining runtime/test decision matrix is concrete:

- **pandas 2.1.1:** both complete candidate installs fail as above. A separately
  evaluated wheel-bearing version or an explicit supported-runtime/build choice
  is needed. [Pandas 2.3.3](https://pandas.pydata.org/docs/whatsnew/v2.3.3.html)
  documents Python 3.14 compatibility and its metadata has a cp314 Windows wheel;
  it was NOT installed, audited as a replacement, or selected here.
- **SQLAlchemy 2.0.21:** installing this unchanged declared pin separately in
  the disposable diagnostic venv succeeds (greenlet 3.5.6 resolves), but merely
  `import sqlalchemy` fails on Python 3.14: SQLCoreOperations/TypingOnly raises
  AssertionError over __static_attributes__ and __firstlineno__. No database was
  opened. A compiler alone does not address this independent import failure.
  [SQLAlchemy's changelog](https://docs.sqlalchemy.org/en/20/changelog/changelog_20.html)
  records later 3.14 work, including 2.0.44's greenlet installation change;
  no newer ORM version was installed or selected as an implicit solution.
- **Test manifest:** pytest 7.4.2 is declared, while pytest-asyncio used by the
  prior environment is absent from requirements. Installed plugin 1.4.0's
  official metadata requires pytest >=8.4,<10. A clean, supported test-runner/
  plugin selection needs evaluation; no pytest failure count is invented here,
  because full application tests were not reached. No testing pin was changed.

This extends the necessary decision beyond the four framework packages into
data/runtime and test reproducibility. Under this task's multi-package scope
stop rule, no final combination is promoted. Decide whether to authorize a
bounded Python 3.14 pandas/ORM/test-dependency reconciliation with independent
financial regressions, or explicitly select another supported Python runtime
and validate the whole manifest there. Neither automatic alignment to 117
installed packages nor a system toolchain installation is authorized by this
blocked result. No SQLAlchemy or pandas upgrade was silently implemented.

#### Partial resolution/audit evidence and pending gates

Before the separate old-SQLAlchemy import diagnostic, the B framework probe
contained 17 runtime distributions plus bootstrap pip 25.2: FastAPI 0.139.2,
Starlette 1.3.1, Pydantic 2.13.4/core 2.46.4, settings 2.14.2, multipart 0.0.31,
HTTPX 0.28.1, AnyIO 4.15.1, certifi 2026.10.23, idna 3.20, HTTPcore 1.0.9,
h11 0.16.0, python-dotenv 1.2.4, typing-extensions 4.16.0,
typing-inspection 0.4.4, annotated-doc 0.0.5 and annotated-types 0.8.0.
The A framework dry-run resolved the same common dependency versions except
FastAPI 0.133.1, Pydantic 2.12.5 and core 2.41.5. These are real subset
resolutions, not final transitive versions for the failed whole-manifest runs.

OSV queried 21 public package/version pairs from these resolutions: no matches
for the 20 runtime pairs; pip 25.2 returned 12 alias records for its previously
registered findings. Target framework versions also had zero matches in the
pre-selection query. No new critical runtime match was found in these subsets.
The full manifest/transitive audit is UNRESOLVED because installation failed;
the 122 prior installed-version matches below remain RESIDUAL and unaltered.
No general NOT APPLICABLE or system-security claim follows from zero matches.

Gate B's full environment comparison, application startup/import, financial
DTO/ownership/Decimal checks, OpenAPI schema/operation comparison and the
51-file regression were **NOT RUN / UNRESOLVED** after Gate A failed. Prior
61-path/65-operation and 1,243-pass results are SEC-DEP-A evidence only, not a
new result for B. Component success is MITIGATED in the isolated probe, not
deployed or validated for the complete application. Checkpoint is not recommended.

Reproduction commands (all candidate paths are under one unique OS-temp root;
the two full venvs were empty; the resolver venv was used only for diagnostics):

```powershell
.\.venv\Scripts\python.exe tests/unit/test_starlette_form_limits.py -v
& ($depBRoot+'\resolver\Scripts\python.exe') -m pip --isolated install --index-url https://pypi.org/simple -r ($depBRoot+'\candidate-B-framework.txt')
& ($depBRoot+'\resolver\Scripts\python.exe') tests/unit/test_starlette_form_limits.py -v
& ($depBRoot+'\resolver\Scripts\python.exe') -m pip check
& ($depBRoot+'\resolver\Scripts\python.exe') -m pip --isolated install --dry-run --ignore-installed --index-url https://pypi.org/simple --report ($depBRoot+'\framework-A-resolution.json') -r ($depBRoot+'\candidate-A-framework.txt')
# Execute once for each label A and B, against its separate initially empty venv:
& ($depBRoot+'\candidate-'+$label+'\Scripts\python.exe') -m pip --isolated install --index-url https://pypi.org/simple --report ($depBRoot+'\full-'+$label+'-report.json') -r ($depBRoot+'\candidate-'+$label+'-requirements.txt')
# Additional diagnostic uses the OLD declared SQLAlchemy pin, not an upgrade:
& ($depBRoot+'\resolver\Scripts\python.exe') -m pip --isolated install --index-url https://pypi.org/simple sqlalchemy==2.0.21
& ($depBRoot+'\resolver\Scripts\python.exe') -c "import sqlalchemy; print(sqlalchemy.__version__)"
```

No installation touched the principal venv. Existing requirements and the
previous multipart test are preserved byte-for-byte. No auth, financial Engine,
frontend, migration, personal database, staging, commit, push, deploy, provider
or model action occurred. SEC-JWT-01 stays PUSHED, SEC-JWT-LEGACY REMOVAL PENDING,
Journey A accepted/published, R4 separately gated and R7 not started.

### SEC-DEP - 2026-10-29: PARTIALLY REMEDIATED, local/uncommitted

The only production-manifest change is `python-multipart==0.0.6` ->
`python-multipart==0.0.31`. No main-virtualenv package was installed, removed or
upgraded. The existing virtualenv already has 0.0.32 and is NOT AFFECTED by the
nine multipart advisory ranges below. This change prevents a future manifest
install from selecting known-vulnerable 0.0.6; it is not a repair performed on
the running environment. Candidate 0.0.31 is FIXED AND TESTED for this scope.
SEC-DEP remains PARTIALLY REMEDIATED because manifest and other library findings
remain open. No system-wide security certification follows.

#### Inventory and resolution boundaries

- Preflight: clean `develop`, empty index, HEAD
  `1684ecc57dd66ff0280a31bb6d5688645b26c503`; no unrelated work was changed.
- Main environment: Python 3.14.0, pip 25.2, 117 distributions; `pip check`
  returned `No broken requirements found`. This checks dependency metadata,
  not security. Eighteen direct pins exist; ten differ from the installed
  versions. The distribution-only snapshots below contain no URLs, credentials,
  local installation paths or private metadata.
- Real framework stack: FastAPI 0.139.2, Starlette 1.1.0, Pydantic 2.13.4,
  pydantic-settings 2.14.2, HTTPX 0.28.1, pytest 9.1.1 and pytest-asyncio 1.4.0.
  The declared FastAPI 0.103.2 requires Starlette >=0.27.0,<0.28.0; that old
  declared stack was not substituted for the installed stack in this task.
- A fresh `venv` outside the repo received a copy of the installed
  `site-packages`, excluding bytecode caches. No system-site-packages inheritance
  was enabled. Import paths were checked to exclude the main `.venv`.
  Comparing all 117 distributions proves the sole candidate delta is multipart
  0.0.32 -> 0.0.31; `pip --isolated install --no-deps` made no transitive changes.
  Candidate `pip check` passed. This is an installed-stack replica, not evidence
  that requirements.txt resolves cleanly. The main 117 versions and multipart
  file fingerprint were rechecked unchanged after the candidate tests.
- Official [PyPI 0.0.31 metadata](https://pypi.org/pypi/python-multipart/0.0.31/json)
  declares Python >=3.10, no runtime dependencies and a non-yanked release.
  Canonical `python_multipart` and legacy `multipart.multipart` imports work.
  FastAPI/Starlette's actual form parser and the upload route work without a
  framework change. Version 0.0.31 is the lowest release outside all nine current
  advisory ranges. Installed 0.0.32 is also unaffected; its additional
  [partial-boundary scan optimization](https://github.com/Kludex/python-multipart/releases/tag/0.0.32)
  is not a tenth advisory or a required fix in these records.
- `SEC-DEP-MANIFEST`: [settings 2.14.2 metadata](https://pypi.org/pypi/pydantic-settings/2.14.2/json)
  requires Pydantic >=2.7.0. The two-pin dry-run and full-manifest dry-runs
  before and after the multipart pin edit failed with `ResolutionImpossible`
  against Pydantic 2.4.2. Commands
  used `pip --isolated install --dry-run --ignore-installed --only-binary=:all:
  --python-version 3.12 --index-url https://pypi.org/simple`, first with the two
  pins, then `-r requirements.txt`. Python 3.12 wheel targeting isolates the
  logical conflict from old binary wheels unavailable on Python 3.14; no
  Pydantic package was installed or changed. An unsatisfiable subset proves the
  original and multipart-corrected manifests cannot install as a whole.
  The isolated current-stack validation is therefore useful but does not close
  clean-install reproducibility. A separately authorized reconciliation should
  evaluate aligning declared Pydantic to the already-used 2.13.4, or selecting
  an independently verified compatible settings pin, with framework/DTO/Decimal
  regressions; neither proposal is approved or implemented here.
- Eighteen declared packages do not account for all installed packages. The
  other 99 include transitive runtime dependencies and unrelated local tools.
  GitPython and Pillow are required by installed Streamlit; Soup Sieve by
  BeautifulSoup4; Mako by Alembic; ecdsa by python-jose. PyJWT, passlib,
  Streamlit and PDF tooling are not declared here, and no matching operational
  backend imports were found for those tool surfaces. APScheduler and
  google-generativeai are declared but have no operational scheduler/provider
  consumer in the inspected backend. These are dependency-hygiene leads, not
  authorization to remove packages or activate AI.

#### Multipart advisory assessment

All nine entries come from the [maintainer advisory list](https://github.com/Kludex/python-multipart/security/advisories)
and GitHub's reviewed package API, cross-checked with OSV on 2026-10-29.
Each lists the old declared 0.0.6 as CONFIRMED VULNERABLE VERSION according to
its published range; current installed 0.0.32 is NOT AFFECTED, and candidate
0.0.31 is FIXED AND TESTED. Version matching is not a claim of exploitation on
the currently installed stack. The real entry is authenticated
`POST /api/v1/governance/imports/upload`, using FastAPI Form/File parameters.
No arbitrary-file-write configuration or direct library `parse_form` call was
found in backend code. The nine per-entry applicability conditions follow.

- [CVE-2024-24762 / GHSA-2jv5-9r88-3w3p](https://github.com/advisories/GHSA-2jv5-9r88-3w3p): HIGH / CVSS 7.5; vulnerable `<= 0.0.6`, fixed `0.0.7`. APPLICABILITY CONDITIONAL: crafted Content-Type parsed on the Form/File boundary; no costly ReDoS payload executed.
- [CVE-2024-53981 / GHSA-59g5-xgcq-4qw3](https://github.com/advisories/GHSA-59g5-xgcq-4qw3): HIGH / CVSS 7.5; vulnerable `< 0.0.18`, fixed `0.0.18`. APPLICABILITY CONDITIONAL: malformed multipart boundary/preamble processing; only small finite canaries used.
- [CVE-2026-24486 / GHSA-wp53-j4wj-2cfg](https://github.com/advisories/GHSA-wp53-j4wj-2cfg): HIGH / CVSS 8.6; vulnerable `< 0.0.22`, fixed `0.0.22`. APPLICABILITY CONDITIONAL: requires non-default UPLOAD_DIR, UPLOAD_KEEP_FILENAME=True and a disk flush. Those options are absent from the project; Starlette owns the upload tempfile.
- [CVE-2026-40347 / GHSA-mj87-hwqh-73pj](https://github.com/advisories/GHSA-mj87-hwqh-73pj): MEDIUM / CVSS 5.3; vulnerable `< 0.0.26`, fixed `0.0.26`. APPLICABILITY CONDITIONAL: attacker-controlled multipart preamble/epilogue reaches this parser; only short finite input tested.
- [CVE-2026-42561 / GHSA-pp6c-gr5w-3c5g](https://github.com/advisories/GHSA-pp6c-gr5w-3c5g): HIGH / CVSS 7.5; vulnerable `< 0.0.27`, fixed `0.0.27`. APPLICABILITY CONDITIONAL: unbounded multipart part headers on old parser versions; default count/size rejection tested with <5 KB.
- [CVE-2026-53537 / GHSA-vffw-93wf-4j4q](https://github.com/advisories/GHSA-vffw-93wf-4j4q): LOW / CVSS 3.7; vulnerable `< 0.0.30`, fixed `0.0.30`. APPLICABILITY CONDITIONAL: upstream inspectors and backend must disagree on extended disposition names/filenames; no WAF differential deployment is assumed.
- [CVE-2026-53538 / GHSA-6jv3-5f52-599m](https://github.com/advisories/GHSA-6jv3-5f52-599m): LOW / CVSS 3.7; vulnerable `< 0.0.30`, fixed `0.0.30`. APPLICABILITY CONDITIONAL: semicolon form parsing can differ from an upstream inspector; safe route canary preserves the semicolon inside a value.
- [CVE-2026-53539 / GHSA-5rvq-cxj2-64vf](https://github.com/advisories/GHSA-5rvq-cxj2-64vf): HIGH / CVSS 7.5; vulnerable `< 0.0.30`, fixed `0.0.30`. APPLICABILITY CONDITIONAL: urlencoded semicolon-separated input reaches QuerystringParser; no large or concurrent DoS request tested.
- [CVE-2026-53540 / GHSA-v9pg-7xvm-68hf](https://github.com/advisories/GHSA-v9pg-7xvm-68hf): LOW / CVSS 3.7; vulnerable `< 0.0.31`, fixed `0.0.31`. APPLICABILITY CONDITIONAL: requires direct parse_form plus negative Content-Length; no backend caller found. A tiny stream proves rejection before read.

OSV version queries returned 18 records for 0.0.6 and 14 for 0.0.18 (including
GHSA/PYSEC aliases, not 18/14 independent vulnerabilities), zero for 0.0.31 and
zero for 0.0.32. A fresh post-pin query of 0.0.31 returned zero again. This is
absence of matches in the queried current records, not absence of every
possible future or undisclosed issue. No audit tool was installed in the main
venv; direct OSV queries were the audit equivalent. Only public distribution
names/versions were sent, never source, environment variables, JWTs or data.

#### Tests and public-contract checks

Added `tests/unit/test_multipart_security_compatibility.py` with 14 bounded
cases: both import names; plain-vs-extended disposition filename; negative
Content-Length before read; default header count/size limits; real CSV upload
bytes/filename/owner; urlencoded semicolon; quoted boundary, short preamble and
epilogue with streamed chunks; missing boundary, wrong Content-Type, missing
source and missing input; startup and secured upload OpenAPI shape. The real
upload router is used with synthetic user and mocked session/use-case; no
import record is persisted. Existing JWT tests continue to exercise real auth.

- Focused multipart plus JWT: `80 passed, 12 warnings` in 21.13 seconds,
  0 failed/errors/skips.
- Expanded candidate run: same 43 files and 1,161 cases as the JWT checkpoint,
  plus 14 multipart cases and 68 Health cases in seven files: **1243 passed,
  122 warnings, 0 failed, 0 errors, 0 skipped** in 29.63 seconds / 51 files.
- Warnings: the 121 baseline Pydantic/utcnow/Goals AsyncMock categories plus
  one intentional legacy multipart import PendingDeprecationWarning; none hidden.
- Canonically serialized baseline and candidate OpenAPI are byte-identical:
  61 paths, 65 operations, SHA-256
  `99bd6b774646a55fb84c30b36c21ac840fe79d5b5a865612bfdd43cd254d2176`.
  App imports used synthetic JWT settings and disposable SQLite paths. No
  application server was exposed publicly and no provider/model was called.
- No pytest.ini, pyproject.toml, setup.cfg or tox.ini config was found in scope.
  Root `conftest.py` sets the isolated SQLite URL before app imports and refuses
  the active database; installed pytest plugins are retained in the clone.
  Commands run from repository root with cacheprovider disabled and fresh
  dedicated basetemp children, not existing user/project/data directories.

The candidate venv path is assigned to `$depRoot\candidate`, with `$depRoot`
a unique directory under `%TEMP%`. Real commands (paths generalized for privacy):

```powershell
# Only this install occurred, in the disposable clone:
& ($depRoot+'\candidate\Scripts\python.exe') -m pip --isolated install --no-deps --index-url https://pypi.org/simple python-multipart==0.0.31
& ($depRoot+'\candidate\Scripts\python.exe') -m pip check
$env:TEST_DATABASE_URL='sqlite+aiosqlite:///' + ($depRoot + '\focused-test.db').Replace('\','/')
$env:JWT_SECRET='synthetic-sec-dep-focused-secret'
& ($depRoot+'\candidate\Scripts\python.exe') -m pytest tests/unit/test_multipart_security_compatibility.py tests/unit/test_jwt_service.py tests/unit/test_jwt_auth_boundary.py -q -p no:cacheprovider "--basetemp=$depRoot\focused-pytest"
$env:TEST_DATABASE_URL='sqlite+aiosqlite:///' + ($depRoot + '\regression-test.db').Replace('\','/')
$env:JWT_SECRET='synthetic-sec-dep-regression-secret'
$jwtRegressionFiles = @(rg --files tests/unit | Where-Object { $_ -match 'test_(jwt_|planning_|goal|profile_context_api|income_candidate_api|fire_|wealth_home_|smart_context_|smart_financial_context_|recurring_income_|database_bootstrap_safety)' } | Sort-Object)
$depRegressionFiles=@($jwtRegressionFiles)+@('tests/unit/test_multipart_security_compatibility.py')+@(rg --files backend/tests/domains/health | Where-Object { $_ -match '\.py$' } | Sort-Object)
& ($depRoot+'\candidate\Scripts\python.exe') -m pytest @depRegressionFiles -q -p no:cacheprovider "--basetemp=$depRoot\regression-pytest"
```

#### Residual priority and approval boundary

`SEC-DEP-STARLETTE`: [GHSA-82w8-qh3p-5jfq / CVE-2026-54283](https://github.com/advisories/GHSA-82w8-qh3p-5jfq),
HIGH, affects >=0.4.1,<1.3.1. APPLICABILITY CONFIRMED for the current form-parser
limit bypass, not for a destructive production attack: with only 11 input bytes,
`Request.form(max_fields=1,max_part_size=1)` accepted two urlencoded fields and
a five-character second value on Starlette 1.1.0. The real upload route accepts
that media type. This is independent of multipart's semicolon fix and is NOT
resolved by this pin. No request flood or large payload was executed. Its
metadata fix floor is Starlette 1.3.1, but a framework upgrade is outside this
task and needs explicit scope plus tests. This finding and the unsatisfiable
manifest prevent declaring SEC-DEP closed.

OSV scanned 117 installed names/versions and the 18 declared pins, then fetched
all 132 unique GHSA detail records across those sets and multipart candidates;
0 detail retrieval failures and 0 withdrawn records were observed. The installed
snapshot has 122 unique GHSA matches across 13 distributions. PYSEC/CVE aliases
are not counted again. Most version matches have not had their exploit
preconditions established in this product; they remain REQUIRES INVESTIGATION
or APPLICABILITY CONDITIONAL as specified below, not silently confirmed attacks.
The declaration-only pytest issue and nine multipart records account for the
remaining ten unique records. This audit does not cover NPM, every optional
extra, binary OS dependencies, licenses, or unknown vulnerabilities. The
declaration scan checks the 18 direct pins only: an unresolved manifest cannot
provide a complete resolved transitive-version audit for a clean install.

The existing roadmap remains the sole queue. Next bounded SEC-DEP continuation
should reconcile the manifest and assess the Starlette fix under separate
Pydantic/framework authorization; no additional direct pin was changed here.
SEC-BOOT/CORS/SESSION/REPO and SEC-JWT-LEGACY stay separately scoped. R4 remains
SEPARATELY GATED, LOCAL_ONLY default and R7 NOT STARTED. The current multipart
manifest correction and canaries are local, unstaged and uncommitted.

<details>
<summary>Declared versus installed inventory (pre-fix declarations; public names/versions only)</summary>

- fastapi: declared `0.103.2`; installed `0.139.2`; DRIFT.
- uvicorn: declared `0.23.2`; installed `0.51.0`; DRIFT.
- sqlalchemy: declared `2.0.21`; installed `2.0.51`; DRIFT.
- pydantic: declared `2.4.2`; installed `2.13.4`; DRIFT.
- pydantic-settings: declared `2.14.2`; installed `2.14.2`; MATCH.
- pandas: declared `2.1.1`; installed `3.0.3`; DRIFT.
- python-dateutil: declared `2.8.2`; installed `2.9.0.post0`; DRIFT.
- python-multipart: declared `0.0.6`; installed `0.0.32`; DRIFT.
- pytest: declared `7.4.2`; installed `9.1.1`; DRIFT.
- yfinance: declared `0.2.31`; installed `1.5.1`; DRIFT.
- apscheduler: declared `3.11.3`; installed `3.11.3`; MATCH.
- requests: declared `2.34.2`; installed `2.34.2`; MATCH.
- httpx: declared `0.28.1`; installed `0.28.1`; MATCH.
- google-generativeai: declared `0.8.6`; installed `0.8.6`; MATCH.
- aiosqlite: declared `0.22.1`; installed `0.22.1`; MATCH.
- python-jose: declared `3.5.0`; installed `3.5.0`; MATCH.
- alembic: declared `1.18.5`; installed `1.18.5`; MATCH.
- bcrypt: declared `4.0.1`; installed `3.2.0`; DRIFT.

Installed snapshot (117 distributions; 99 outside the direct manifest are not all runtime dependencies):

```text
aiosqlite==0.22.1
alembic==1.18.5
altair==6.1.0
annotated-doc==0.0.4
annotated-types==0.7.0
anyio==4.13.0
APScheduler==3.11.3
attrs==26.1.0
bcrypt==3.2.0
beautifulsoup4==4.15.0
blinker==1.9.0
cachetools==7.1.4
certifi==2026.5.20
cffi==2.0.0
charset-normalizer==3.4.7
click==8.4.1
colorama==0.4.6
coverage==7.14.1
cryptography==49.0.0
curl_cffi==0.15.0
ecdsa==0.19.2
et_xmlfile==2.0.0
fastapi==0.139.2
flatbuffers==25.12.19
gitdb==4.0.12
GitPython==3.1.50
google-ai-generativelanguage==0.6.15
google-api-core==2.25.2
google-api-python-client==2.198.0
google-auth==2.56.0
google-auth-httplib2==0.4.0
google-generativeai==0.8.6
googleapis-common-protos==1.75.0
greenlet==3.5.1
grpcio==1.82.1
grpcio-status==1.71.2
h11==0.16.0
httpcore==1.0.9
httplib2==0.32.0
httptools==0.8.0
httpx==0.28.1
idna==3.16
iniconfig==2.3.0
itsdangerous==2.2.0
Jinja2==3.1.6
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
Mako==1.3.12
markdown-it-py==4.2.0
MarkupSafe==3.0.3
mdurl==0.1.2
multitasking==0.0.13
narwhals==2.21.2
networkx==3.7
numpy==2.4.6
onnxruntime==1.31.0
openpyxl==3.1.5
packaging==26.2
pandas==3.0.3
passlib==1.7.4
peewee==4.2.4
pillow==12.2.0
pip==25.2
platformdirs==4.10.0
pluggy==1.6.0
proto-plus==1.28.1
protobuf==5.29.6
psutil==7.2.2
pyarrow==24.0.0
pyasn1==0.6.4
pyasn1_modules==0.4.2
pycparser==3.0
pydantic==2.13.4
pydantic-settings==2.14.2
pydantic_core==2.46.4
pydeck==0.9.2
Pygments==2.20.0
PyJWT==2.13.0
pymupdf==2.0
pymupdf4llm==2.0
pymupdf_layout==2.0
pyparsing==3.3.2
pypdf==6.21.2
pytest==9.1.1
pytest-asyncio==1.4.0
pytest-cov==7.1.0
python-dateutil==2.9.0.post0
python-dotenv==1.2.2
python-jose==3.5.0
python-multipart==0.0.32
pytz==2026.2
PyYAML==6.0.3
referencing==0.37.0
requests==2.34.2
rich==15.0.0
rpds-py==0.30.0
rsa==4.9.1
six==1.17.0
smmap==5.0.3
soupsieve==2.8.4
SQLAlchemy==2.0.51
starlette==1.1.0
streamlit==1.57.0
tabulate==0.10.0
tenacity==9.1.4
toml==0.10.2
tqdm==4.68.4
typing-inspection==0.4.2
typing_extensions==4.15.0
tzdata==2026.2
tzlocal==5.4.4
uritemplate==4.2.0
urllib3==2.7.0
uvicorn==0.51.0
watchdog==6.0.0
websockets==16.0
yfinance==1.5.1
```

</details>

<details>
<summary>Residual version matches: each advisory, severity, affected interval and published fix floor</summary>

All package groups below inherit status CONFIRMED VULNERABLE VERSION from the
OSV installed-version query, plus the separately stated applicability status.
No group is fixed by this task. A published fix floor is metadata, not an
approved/tested compatible upgrade. Individual titles identify the relevant
operation/format; source links provide its full exploit conditions. Intervals
use OSV event notation: introduced inclusive, fixed exclusive, last_affected
inclusive. The common usage/status/installed/declaration fields on each package
group apply to every record in that group.

**anyio** - installed `4.13.0`, declared `not directly declared`. Runtime ASGI/HTTP dependency. TLS IDNA issue needs an internationalized hostname and redirected connection; process-pool stderr issue needs noisy process workers. APPLICABILITY CONDITIONAL; those predicates were not demonstrated.

- [GHSA-5p39-cfhj-2xmp](https://osv.dev/vulnerability/GHSA-5p39-cfhj-2xmp); CVE-2026-64847; MODERATE; affected `introduced=0, fixed=4.14.2`; fix floor `4.14.2`. AnyIO process-pool workers can block indefinitely on undrained stderr.
- [GHSA-82r6-8w77-94w6](https://osv.dev/vulnerability/GHSA-82r6-8w77-94w6); CVE-2026-63374; CRITICAL; affected `introduced=0, fixed=4.14.2`; fix floor `4.14.2`. AnyIO: TLSStream IDNA 2003 host name encoding enables potential TLS certificate spoofing.

**certifi** - installed `2026.5.20`, declared `not directly declared`. Requests/HTTP TLS trust. Compromised CA-chain trust is a conditional outbound-network risk; no interception was attempted. APPLICABILITY CONDITIONAL.

- [GHSA-6q48-6c7w-9gw2](https://osv.dev/vulnerability/GHSA-6q48-6c7w-9gw2); no CVE assigned; CRITICAL; affected `introduced=2019.03.09, fixed=2026.10.18`; fix floor `2026.10.18`. certifi bundles emSign root CAs with compromised intermediate CA keys.

**cryptography** - installed `49.0.0`, declared `not directly declared`. Used transitively by python-jose. This finding concerns PKCS7 EnvelopedData decryption; no such backend consumer was found. APPLICABILITY CONDITIONAL, not established for current HS256 JWT.

- [GHSA-g6cj-pr64-35w5](https://osv.dev/vulnerability/GHSA-g6cj-pr64-35w5); CVE-2026-69247; HIGH; affected `introduced=44.0.0, fixed=50.0.0`; fix floor `50.0.0`. cryptography: PKCS#7 EnvelopedData decryption exposes a Bleichenbacher oracle through distinguishable errors and timing.

**ecdsa** - installed `0.19.2`, declared `not directly declared`. python-jose transitive package. Finding needs P-256 signing/timing observations; configured JWT uses explicit HS256 with a shared secret. NOT AFFECTED for that specific configured signing path; other consumers REQUIRES INVESTIGATION.

- [GHSA-wj6h-64fc-37mp](https://osv.dev/vulnerability/GHSA-wj6h-64fc-37mp); CVE-2024-23342; HIGH; affected `introduced=0`; fix floor `none published`. Minerva timing attack on P-256 in python-ecdsa.

**GitPython** - installed `3.1.50`, declared `not directly declared`. Installed through Streamlit, not declared and no operational backend GitPython import found. REQUIRES INVESTIGATION of local tooling, untrusted repositories and per-record preconditions; no removal authorized.

- [GHSA-239g-whfq-7xj9](https://osv.dev/vulnerability/GHSA-239g-whfq-7xj9); CVE-2026-87817; HIGH; affected `introduced=0, fixed=3.1.60`; fix floor `3.1.60`. GitPython: Repository content can impersonate the git directory, leading to arbitrary code execution.
- [GHSA-23mf-xhv8-69c2](https://osv.dev/vulnerability/GHSA-23mf-xhv8-69c2); CVE-2026-110859; HIGH; affected `introduced=0, fixed=3.2.0`; fix floor `3.2.0`. GitPython: arbitrary file read via attacker-controlled branch name in Head.checkout() (incomplete fix of CVE-2026-78679).
- [GHSA-284h-m62q-gf8w](https://osv.dev/vulnerability/GHSA-284h-m62q-gf8w); CVE-2026-78676; CRITICAL; affected `introduced=0, fixed=3.1.59`; fix floor `3.1.59`. GitPython: Dormant multi-line git-config values are corrupted into live injected directives (e.g. core.hooksPath) on any unrelated GitConfigParser write, enabling RCE.
- [GHSA-2f96-g7mh-g2hx](https://osv.dev/vulnerability/GHSA-2f96-g7mh-g2hx); CVE-2026-67325; HIGH; affected `introduced=0, fixed=3.1.51`; fix floor `3.1.51`. GitPython: Command Injection via git long-option prefix abbreviation bypass of CVE-2026-42215 blocklist.
- [GHSA-3f7w-8rr8-f37f](https://osv.dev/vulnerability/GHSA-3f7w-8rr8-f37f); CVE-2026-73620; HIGH; affected `introduced=0, fixed=3.1.57`; fix floor `3.1.57`. GitPython: Unguarded git option forwarding in IndexFile.checkout() and TagReference.create() enables arbitrary file overwrite and arbitrary file read.
- [GHSA-3rp5-jjmw-4wv2](https://osv.dev/vulnerability/GHSA-3rp5-jjmw-4wv2); CVE-2026-69097; HIGH; affected `introduced=0, fixed=3.1.53`; fix floor `3.1.53`. GitPython: git-config section-name injection enables arbitrary config directives (core.sshCommand RCE).
- [GHSA-3wxw-xv34-2frg](https://osv.dev/vulnerability/GHSA-3wxw-xv34-2frg); CVE-2026-78679; MODERATE; affected `introduced=0, fixed=3.1.59`; fix floor `3.1.59`. GitPython: TagReference.create positional reference bypasses kwargs-only --file guard, enabling arbitrary file read (incomplete fix of 3af0c251).
- [GHSA-4gmw-gg2m-w46p](https://osv.dev/vulnerability/GHSA-4gmw-gg2m-w46p); CVE-2026-76219; HIGH; affected `introduced=0, fixed=3.1.58`; fix floor `3.1.58`. GitPython: Unguarded git read-tree option forwarding in IndexFile.from_tree/reset/merge_tree enables arbitrary file overwrite.
- [GHSA-539m-9xh6-q6rr](https://osv.dev/vulnerability/GHSA-539m-9xh6-q6rr); CVE-2026-73619; MODERATE; affected `introduced=0, fixed=3.1.57`; fix floor `3.1.57`. GitPython: Incomplete unsafe_git_archive_options denylist omits --add-file / --add-virtual-file, enabling arbitrary file read via Repo.archive().
- [GHSA-59cr-6r3x-644w](https://osv.dev/vulnerability/GHSA-59cr-6r3x-644w); CVE-2026-100689; MODERATE; affected `introduced=0, fixed=3.1.62`; fix floor `3.1.62`. GitPython submodule update path traversal can write outside the repository.
- [GHSA-5xxx-qhh7-9287](https://osv.dev/vulnerability/GHSA-5xxx-qhh7-9287); CVE-2026-78678; MODERATE; affected `introduced=0, fixed=3.1.59`; fix floor `3.1.59`. GitPython: Incomplete unsafe_git_revision_options denylist omits --contents/-S, enabling arbitrary file read via Repo.blame().
- [GHSA-6p8h-3wgx-97gf](https://osv.dev/vulnerability/GHSA-6p8h-3wgx-97gf); CVE-2026-73623; HIGH; affected `introduced=0, fixed=3.1.54`; fix floor `3.1.54`. GitPython: Incomplete unsafe_git_clone_options denylist omits --template enabling arbitrary command execution via clone hooks.
- [GHSA-7833-fr7j-v32q](https://osv.dev/vulnerability/GHSA-7833-fr7j-v32q); CVE-2026-78675; HIGH; affected `introduced=0, fixed=3.1.59`; fix floor `3.1.59`. GitPython: Arbitrary local file content disclosure via [include] directive in untrusted .gitmodules (SubmoduleConfigParser never disables merge_includes).
- [GHSA-83vg-56qc-22m7](https://osv.dev/vulnerability/GHSA-83vg-56qc-22m7); CVE-2026-114145; HIGH; affected `introduced=0, fixed=3.2.1`; fix floor `3.2.1`. GitPython validates a submodule's ".git" path only after cloning into it (RCE).
- [GHSA-8mcc-hrx5-hvxc](https://osv.dev/vulnerability/GHSA-8mcc-hrx5-hvxc); CVE-2026-78677; HIGH; affected `introduced=0, fixed=3.1.59`; fix floor `3.1.59`. GitPython: clone_from()/clone() omit --separate-git-dir from unsafe_git_clone_options, enabling arbitrary git-directory creation outside the destination.
- [GHSA-94p4-4cq8-9g67](https://osv.dev/vulnerability/GHSA-94p4-4cq8-9g67); CVE-2026-73622; HIGH; affected `introduced=0, fixed=3.1.55`; fix floor `3.1.55`. GitPython: Environment-variable exfiltration via Repo.create_remote() / Remote.add() URL (incomplete fix of GHSA-rwj8-pgh3-r573).
- [GHSA-956x-8gvw-wg5v](https://osv.dev/vulnerability/GHSA-956x-8gvw-wg5v); CVE-2026-67323; HIGH; affected `introduced=0, fixed=3.1.51`; fix floor `3.1.51`. GitPython: command injection via unguarded Git options in Repo.archive(), git.ls_remote(), and arbitrary file overwrite via Repo.iter_commits() / Repo.blame().
- [GHSA-9rj7-rf2p-w77r](https://osv.dev/vulnerability/GHSA-9rj7-rf2p-w77r); CVE-2026-76218; HIGH; affected `introduced=0, fixed=3.1.58`; fix floor `3.1.58`. GitPython: Unguarded git option forwarding in Repo.init enables arbitrary command execution via --template clone hooks.
- [GHSA-f9j4-qggq-h239](https://osv.dev/vulnerability/GHSA-f9j4-qggq-h239); CVE-2026-110858; HIGH; affected `introduced=3.1.30, fixed=3.2.0`; fix floor `3.2.0`. GitPython Remote.pull() refspec bypasses the --upload-pack unsafe-option guard, enabling arbitrary command execution.
- [GHSA-fjr4-x663-mwxc](https://osv.dev/vulnerability/GHSA-fjr4-x663-mwxc); CVE-2026-73624; HIGH; affected `introduced=0, fixed=3.1.54`; fix floor `3.1.54`. GitPython: Arbitrary file overwrite via git diff --output argument injection in Diffable.diff (key- and value-controlled).
- [GHSA-fx3j-rwgx-fr94](https://osv.dev/vulnerability/GHSA-fx3j-rwgx-fr94); CVE-2026-110855; MODERATE; affected `introduced=0, fixed=3.2.0`; fix floor `3.2.0`. GitPython: separate_git_dir leaks env vars via crafted .gitmodules submodule name.
- [GHSA-g5vv-9gxw-82hx](https://osv.dev/vulnerability/GHSA-g5vv-9gxw-82hx); CVE-2026-87819; HIGH; affected `introduced=0, fixed=3.1.60`; fix floor `3.1.60`. GitPython: Denial of Service via catastrophic backtracking (ReDoS) in Actor.name_email_regex — commit author/committer field parsing.
- [GHSA-gq48-pqfc-9p58](https://osv.dev/vulnerability/GHSA-gq48-pqfc-9p58); CVE-2026-110860; MODERATE; affected `introduced=0, fixed=3.2.0`; fix floor `3.2.0`. GitPython: Submodule.move() follows an attacker-committed intermediate symlink outside the worktree.
- [GHSA-hh9p-6wh2-4mfc](https://osv.dev/vulnerability/GHSA-hh9p-6wh2-4mfc); CVE-2026-76217; MODERATE; affected `introduced=0, fixed=3.1.58`; fix floor `3.1.58`. GitPython: Arbitrary file read via --pathspec-from-file in IndexFile.remove() and Head.checkout().
- [GHSA-hmq2-w58f-27jc](https://osv.dev/vulnerability/GHSA-hmq2-w58f-27jc); CVE-2026-76222; HIGH; affected `introduced=0, fixed=3.1.58`; fix floor `3.1.58`. GitPython: Arbitrary Git Repository Creation Outside the Working Tree via Unvalidated .gitmodules Submodule Name in GitPython.
- [GHSA-jm78-9fvv-mhgr](https://osv.dev/vulnerability/GHSA-jm78-9fvv-mhgr); CVE-2026-76221; HIGH; affected `introduced=0, fixed=3.1.58`; fix floor `3.1.58`. GitPython: git-config OPTION-name injection via =/#/whitespace bypasses name validator, enabling forged core.sshCommand/hooksPath (RCE).
- [GHSA-m64x-33q8-m5h7](https://osv.dev/vulnerability/GHSA-m64x-33q8-m5h7); CVE-2026-110856; HIGH; affected `introduced=0, fixed=3.2.0`; fix floor `3.2.0`. GitPython parse_actor_and_date() is vulnerable to quadratic backtracking on malformed identity lines.
- [GHSA-p538-c434-8v24](https://osv.dev/vulnerability/GHSA-p538-c434-8v24); CVE-2026-73621; MODERATE; affected `introduced=0, fixed=3.1.56`; fix floor `3.1.56`. GitPython: Arbitrary file truncation via git rev-list --output argument injection in unguarded Commit.count.
- [GHSA-r9mr-m37c-5fr3](https://osv.dev/vulnerability/GHSA-r9mr-m37c-5fr3); CVE-2026-73625; HIGH; affected `introduced=0, fixed=3.1.54`; fix floor `3.1.54`. GitPython: Unsafe git option guard bypass via single-character kwarg value token smuggling enables arbitrary command execution.
- [GHSA-rwj8-pgh3-r573](https://osv.dev/vulnerability/GHSA-rwj8-pgh3-r573); CVE-2026-67322; HIGH; affected `introduced=0, fixed=3.1.52`; fix floor `3.1.52`. GitPython: Environment-variable exfiltration via os.path.expandvars() on Repo.clone_from() URL.
- [GHSA-v396-v7q4-x2qj](https://osv.dev/vulnerability/GHSA-v396-v7q4-x2qj); CVE-2026-67324; HIGH; affected `introduced=3.1.50, fixed=3.1.51`; fix floor `3.1.51`. GitPython unsafe clone option gate bypass through joined short options.
- [GHSA-w8jc-g24h-crhw](https://osv.dev/vulnerability/GHSA-w8jc-g24h-crhw); CVE-2026-110857; HIGH; affected `introduced=0, fixed=3.2.0`; fix floor `3.2.0`. GitPython command wrappers omit unsafe protocol and option checks.
- [GHSA-wvpp-8hx9-p66j](https://osv.dev/vulnerability/GHSA-wvpp-8hx9-p66j); CVE-2026-76220; HIGH; affected `introduced=0, fixed=3.1.58`; fix floor `3.1.58`. GitPython: Unsafe git option guard bypass via split_single_char_options=False short-option token smuggling enables command execution.

**Mako** - installed `1.3.12`, declared `not directly declared`. Alembic dependency; Windows TemplateLookup with attacker-controlled drive-letter URI is conditional. No public template-URI input found. APPLICABILITY CONDITIONAL.

- [GHSA-5639-2j2p-m4mx](https://osv.dev/vulnerability/GHSA-5639-2j2p-m4mx); CVE-2026-102991; MODERATE; affected `introduced=0, fixed=1.4.2`; fix floor `1.4.2`. Mako: Path traversal via drive-letter URI on Windows in TemplateLookup.

**pillow** - installed `12.2.0`, declared `not directly declared`. Installed through Streamlit; no operational backend image parser found. REQUIRES INVESTIGATION for the listed decoder/format conditions and any external tooling consumers.

- [GHSA-22hg-r758-rrw9](https://osv.dev/vulnerability/GHSA-22hg-r758-rrw9); CVE-2026-112390; HIGH; affected `introduced=7.2.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Infinite loop in MIC n_frames when the embedded TIFF.
- [GHSA-24rc-8hj2-v98c](https://osv.dev/vulnerability/GHSA-24rc-8hj2-v98c); CVE-2026-96638; MODERATE; affected `introduced=9.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: BMP RLE decoder memory-amplification DoS via unbounded delta escape / absolute mode.
- [GHSA-254f-3936-288h](https://osv.dev/vulnerability/GHSA-254f-3936-288h); CVE-2026-112391; MODERATE; affected `introduced=5.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: PdfParser can recurse without limit in get_value() and linearize_page_tree().
- [GHSA-27h8-gf7j-v5hc](https://osv.dev/vulnerability/GHSA-27h8-gf7j-v5hc); CVE-2026-112392; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: NULL dereference in ImagingExpand via rank filters on zero-size images.
- [GHSA-332p-7hrc-92wf](https://osv.dev/vulnerability/GHSA-332p-7hrc-92wf); CVE-2026-112393; CRITICAL; affected `introduced=2.0.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Heap buffer overflow in _tiffWriteProc when saving TIFF to BytesIO.
- [GHSA-3j72-p6qg-6xp7](https://osv.dev/vulnerability/GHSA-3j72-p6qg-6xp7); CVE-2026-96642; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: TarIO negative size field causes infinite CPU-spin loop.
- [GHSA-4558-3h8r-v8xp](https://osv.dev/vulnerability/GHSA-4558-3h8r-v8xp); CVE-2026-112394; MODERATE; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: P;2L and P;4L decoders may read 1 to 3 bytes past the passed buffer size.
- [GHSA-45hq-cxwh-f6vc](https://osv.dev/vulnerability/GHSA-45hq-cxwh-f6vc); CVE-2026-55379; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow BdfFontFile: Image.new() called without _decompression_bomb_check() — bomb protection bypass via font loading.
- [GHSA-462x-pgg6-55fp](https://osv.dev/vulnerability/GHSA-462x-pgg6-55fp); CVE-2026-112395; MODERATE; affected `introduced=8.2.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow tiled-TIFF decoder reads past tile buffer in copy4 (Unpack.c:1290).
- [GHSA-4rm8-3hmm-39fg](https://osv.dev/vulnerability/GHSA-4rm8-3hmm-39fg); CVE-2026-96641; MODERATE; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Reachable undefined behavior in native integer operations, potentially leading to denial of service or logic integrity compromise.
- [GHSA-4rr5-89j8-mwwm](https://osv.dev/vulnerability/GHSA-4rr5-89j8-mwwm); CVE-2026-112396; MODERATE; affected `introduced=11.3.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Heap use-after-free when encoding TIFF to an in-memory buffer.
- [GHSA-4x4j-2g7c-83w6](https://osv.dev/vulnerability/GHSA-4x4j-2g7c-83w6); CVE-2026-55798; MODERATE; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: WindowsViewer.get_command() OS command injection via unescaped shell path.
- [GHSA-58r4-6rv3-gfh8](https://osv.dev/vulnerability/GHSA-58r4-6rv3-gfh8); CVE-2026-112397; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Out-of-bounds access in _imagingmorph on a zero-width image.
- [GHSA-5x8w-8jj5-q52h](https://osv.dev/vulnerability/GHSA-5x8w-8jj5-q52h); CVE-2026-112398; CRITICAL; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Heap buffer overflow in FlashPix (FPX) JPEG decoding leads to code execution.
- [GHSA-5x94-69rx-g8h2](https://osv.dev/vulnerability/GHSA-5x94-69rx-g8h2); CVE-2026-54060; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: FontFile.compile(): Image.new() called without _decompression_bomb_check().
- [GHSA-5xm2-6676-qcp9](https://osv.dev/vulnerability/GHSA-5xm2-6676-qcp9); CVE-2026-112399; HIGH; affected `introduced=8.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: APNG background disposal allocates full canvas before decompression bomb check.
- [GHSA-62p4-gmf7-7g93](https://osv.dev/vulnerability/GHSA-62p4-gmf7-7g93); CVE-2026-54058; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: Out-of-bounds read via attacker-controlled row stride on Pillow's mmap path (McIdas AREA files).
- [GHSA-654x-cwwv-5j9c](https://osv.dev/vulnerability/GHSA-654x-cwwv-5j9c); CVE-2026-114501; MODERATE; affected `introduced=11.2.1, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Arrow export leaks stale heap memory when PILLOW_ALIGNMENT > 1.
- [GHSA-65qm-jvmh-6pqg](https://osv.dev/vulnerability/GHSA-65qm-jvmh-6pqg); CVE-2026-112400; HIGH; affected `introduced=9.2.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: GIF seek keeps rejected size after DecompressionBombError, allowing DoS.
- [GHSA-6r8x-57c9-28j4](https://osv.dev/vulnerability/GHSA-6r8x-57c9-28j4); CVE-2026-59199; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: Heap out-of-bounds write Image.paste() / Image.crop() via signed coordinate overflow.
- [GHSA-74r2-7ff9-mjj2](https://osv.dev/vulnerability/GHSA-74r2-7ff9-mjj2); CVE-2026-112401; MODERATE; affected `introduced=5.4.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Quadratic GIF comment concatenation allows DoS in Image.open().
- [GHSA-78g4-xqwv-q3g8](https://osv.dev/vulnerability/GHSA-78g4-xqwv-q3g8); no CVE assigned; HIGH; affected `introduced=11.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Bundled libopenjp2 2.5.4 in all wheels since 11.1.0 carries OSV-2025-219 heap-buffer-overflow write reachable from Image.open().load().
- [GHSA-7mwm-ghpf-9vrm](https://osv.dev/vulnerability/GHSA-7mwm-ghpf-9vrm); CVE-2026-112402; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Double free in ImagingScaleAffine on calloc failure via Image.transform.
- [GHSA-8g5g-8vmr-9782](https://osv.dev/vulnerability/GHSA-8g5g-8vmr-9782); CVE-2026-112403; CRITICAL; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Heap buffer overflow in ImagingJpegDecode.
- [GHSA-8v84-f9pq-wr9x](https://osv.dev/vulnerability/GHSA-8v84-f9pq-wr9x); CVE-2026-54059; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow PcfFontFile._load_bitmaps(): Image.frombytes() called without _decompression_bomb_check() — bomb protection bypass via PCF font loading.
- [GHSA-9hw9-ch79-4vh6](https://osv.dev/vulnerability/GHSA-9hw9-ch79-4vh6); CVE-2026-59205; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: Controlled heap out-of-bounds write in Pillow ImageCmsTransform.apply() via output mode mismatch.
- [GHSA-9v9v-9qvf-h2hj](https://osv.dev/vulnerability/GHSA-9v9v-9qvf-h2hj); CVE-2026-96644; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Heap over-read in WMF/EMF rendering via 16-bit dimension truncation (Windows builds).
- [GHSA-c6hw-5grf-ff96](https://osv.dev/vulnerability/GHSA-c6hw-5grf-ff96); CVE-2026-112404; HIGH; affected `introduced=8.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: OOB read in TiffDecode.c tile and RGBA paths leaks heap memory into pixels.
- [GHSA-cp9v-662q-vvx9](https://osv.dev/vulnerability/GHSA-cp9v-662q-vvx9); CVE-2026-112405; HIGH; affected `introduced=12.0.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: NULL pointer dereference in Image.merge via an unvalidated band 0.
- [GHSA-f2g6-542v-9j58](https://osv.dev/vulnerability/GHSA-f2g6-542v-9j58); CVE-2026-112406; HIGH; affected `introduced=5.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Infinite loop in PdfParser.rewrite_pages on page tree Parent cycle.
- [GHSA-fc9g-5qg7-mf45](https://osv.dev/vulnerability/GHSA-fc9g-5qg7-mf45); CVE-2026-112891; MODERATE; affected `introduced=9.2.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Quadratic GIF comment copying during save.
- [GHSA-fj7v-r99m-22gq](https://osv.dev/vulnerability/GHSA-fj7v-r99m-22gq); CVE-2026-59198; MODERATE; affected `introduced=5.2.0, fixed=12.3.0`; fix floor `12.3.0`. Pillow TGA RLE encoder can serialize up to ~57 KB of adjacent heap data into generated images.
- [GHSA-g4qv-2jxx-769h](https://osv.dev/vulnerability/GHSA-g4qv-2jxx-769h); CVE-2026-96643; HIGH; affected `introduced=11.0.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: PNG eXIf chunk makes EXIF parsing run in quadratic time.
- [GHSA-g7cr-3p24-7wf7](https://osv.dev/vulnerability/GHSA-g7cr-3p24-7wf7); CVE-2026-96778; HIGH; affected `introduced=9.4.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Heap buffer overflow writing JPEG comment after ICC profile fills buffer.
- [GHSA-g842-9rc4-69pw](https://osv.dev/vulnerability/GHSA-g842-9rc4-69pw); CVE-2026-96637; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Decompression bomb check bypass in SpiderImagePlugin.seek() leads to unbounded allocation DoS.
- [GHSA-gg2r-wvfm-q9rx](https://osv.dev/vulnerability/GHSA-gg2r-wvfm-q9rx); CVE-2026-112892; HIGH; affected `introduced=4.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: MSP RLE decoder expands a tiny file into unbounded memory.
- [GHSA-j4m9-6w36-pw47](https://osv.dev/vulnerability/GHSA-j4m9-6w36-pw47); CVE-2026-112893; HIGH; affected `introduced=10.0.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Invalid free in FreeType glyph rendering when a stroker is active.
- [GHSA-jg86-v3jv-hrpm](https://osv.dev/vulnerability/GHSA-jg86-v3jv-hrpm); CVE-2026-112894; HIGH; affected `introduced=5.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Quadratic-time DoS in PDF save_all (PdfParser.next_object_id).
- [GHSA-jjj6-mw9f-p565](https://osv.dev/vulnerability/GHSA-jjj6-mw9f-p565); CVE-2026-59200; HIGH; affected `introduced=5.1.0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: Decompression Bomb DoS via PdfParser.PdfStream.decode().
- [GHSA-mrfp-p49p-3hf2](https://osv.dev/vulnerability/GHSA-mrfp-p49p-3hf2); CVE-2026-96640; HIGH; affected `introduced=5.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow PDF append accepts malformed shared page-tree DAG causing resource exhaustion.
- [GHSA-p4wg-p73j-c528](https://osv.dev/vulnerability/GHSA-p4wg-p73j-c528); CVE-2026-112895; HIGH; affected `introduced=5.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Unbounded recursion parsing a PDF page tree or trailer chain (incomplete fix for CVE-2026-42310).
- [GHSA-p8hx-v2p6-rp84](https://osv.dev/vulnerability/GHSA-p8hx-v2p6-rp84); CVE-2026-96636; MODERATE; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Decompression-bomb protection bypass via multi-frame seek() in MPO and DCX (MpoImageFile.seek / DcxImageFile.seek).
- [GHSA-pchr-8j38-3x4p](https://osv.dev/vulnerability/GHSA-pchr-8j38-3x4p); CVE-2026-112896; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: TIFF encoder ColorMap plane-size mismatch causes a heap out-of-bounds read.
- [GHSA-pg7v-jwj7-p798](https://osv.dev/vulnerability/GHSA-pg7v-jwj7-p798); CVE-2026-59203; MODERATE; affected `introduced=12.0.0, fixed=12.3.0`; fix floor `12.3.0`. Pillow EpsImagePlugin negative %%BeginBinary byte count causes infinite loop denial of service.
- [GHSA-phj9-mv4w-65pm](https://osv.dev/vulnerability/GHSA-phj9-mv4w-65pm); CVE-2026-55380; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow GdImageFile._open(): image dimensions accepted without _decompression_bomb_check().
- [GHSA-q45j-58j2-45rg](https://osv.dev/vulnerability/GHSA-q45j-58j2-45rg); CVE-2026-112897; HIGH; affected `introduced=5.3.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: TiffDecode returns uninitialized memory as pixels for short JPEG strips.
- [GHSA-rfgq-q3w2-pmv2](https://osv.dev/vulnerability/GHSA-rfgq-q3w2-pmv2); CVE-2026-112898; MODERATE; affected `introduced=9.1.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Image.quantize() with empty palette leaks uninitialized stack memory.
- [GHSA-v9pv-5gc8-w2m6](https://osv.dev/vulnerability/GHSA-v9pv-5gc8-w2m6); CVE-2026-96639; CRITICAL; affected `introduced=11.0.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow multi-frame loaders can reuse stale native image storage after mode transitions.
- [GHSA-vjc4-5qp5-m44j](https://osv.dev/vulnerability/GHSA-vjc4-5qp5-m44j); CVE-2026-59204; HIGH; affected `introduced=8.2.0, fixed=12.3.0`; fix floor `12.3.0`. Pillow JPEG2000 tiled decode retains a growing scratch buffer and can be used for denial of service.
- [GHSA-vx6w-vv9f-6gvg](https://osv.dev/vulnerability/GHSA-vx6w-vv9f-6gvg); CVE-2026-112899; MODERATE; affected `introduced=2.3.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: EPS load(scale) lets Ghostscript render past the decompression bomb limit.
- [GHSA-w889-685w-c8fh](https://osv.dev/vulnerability/GHSA-w889-685w-c8fh); CVE-2026-112900; CRITICAL; affected `introduced=2.6.0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Argument Injection in Ghostscript call, potentially leading into RCE.
- [GHSA-xgh8-jp6q-p5x8](https://osv.dev/vulnerability/GHSA-xgh8-jp6q-p5x8); CVE-2026-112901; MODERATE; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: ReDoS in XbmImagePlugin: 512-byte file stalls Image.open() for minutes.
- [GHSA-xj96-63gp-2gmr](https://osv.dev/vulnerability/GHSA-xj96-63gp-2gmr); CVE-2026-59197; HIGH; affected `introduced=0, fixed=12.3.0`; fix floor `12.3.0`. Pillow: Heap out-of-bounds write in ImageFilter.RankFilter via integer overflow in ImagingExpand.
- [GHSA-xvh5-g6gv-559v](https://osv.dev/vulnerability/GHSA-xvh5-g6gv-559v); CVE-2026-112902; HIGH; affected `introduced=0, fixed=13.0.0`; fix floor `13.0.0`. Pillow: Memory disclosure and segfault in libtiff encoder via crafted TIFF tags.

**pip** - installed `25.2`, declared `not directly declared`. Packaging tool, not a request handler. Archive/index/link/symlink conditions vary per advisory. APPLICABILITY CONDITIONAL; only a public prebuilt wheel was installed in a disposable environment.

- [GHSA-4xh5-x5gv-qwph](https://osv.dev/vulnerability/GHSA-4xh5-x5gv-qwph); CVE-2025-8869; MODERATE; affected `introduced=0, fixed=25.3`; fix floor `25.3`. pip's fallback tar extraction doesn't check symbolic links point to extraction directory.
- [GHSA-58qw-9mgm-455v](https://osv.dev/vulnerability/GHSA-58qw-9mgm-455v); CVE-2026-3219; MODERATE; affected `introduced=0, fixed=26.1`; fix floor `26.1`. pip has an interpretation conflict due to handling both concatenated tar and ZIP files as ZIP files.
- [GHSA-6vgw-5pg2-w6jp](https://osv.dev/vulnerability/GHSA-6vgw-5pg2-w6jp); CVE-2026-1703; LOW; affected `introduced=0, fixed=26.0`; fix floor `26.0`. pip Path Traversal vulnerability.
- [GHSA-jp4c-xjxw-mgf9](https://osv.dev/vulnerability/GHSA-jp4c-xjxw-mgf9); CVE-2026-6357; MODERATE; affected `introduced=0, fixed=26.1`; fix floor `26.1`. pip Vulnerable to Inclusion of Functionality from Untrusted Control Sphere.
- [GHSA-qwm4-qh6w-59xr](https://osv.dev/vulnerability/GHSA-qwm4-qh6w-59xr); CVE-2026-13346; MODERATE; affected `introduced=0, fixed=26.2.0`; fix floor `26.2.0`. pip would incorrectly handle doubly-encoded package URLs from indexes.
- [GHSA-wf93-45jw-7689](https://osv.dev/vulnerability/GHSA-wf93-45jw-7689); CVE-2026-8643; MODERATE; affected `introduced=0, fixed=26.1.2`; fix floor `26.1.2`. pip: Path traversal in console_scripts/gui_scripts entry point names allows installing scripts outside of target directory.

**PyJWT** - installed `2.13.0`, declared `not directly declared`. Installed but not declared and no backend import found; actual JWT implementation imports jose. REQUIRES INVESTIGATION of separate JWKS/decoding consumers and each advisory prerequisite.

- [GHSA-2gx3-rcp4-g85q](https://osv.dev/vulnerability/GHSA-2gx3-rcp4-g85q); CVE-2026-101917; MODERATE; affected `introduced=0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: PyJWKClient still amplifies unauthenticated JWKS fetches on unknown kid values (incomplete fix of CVE-2026-48524).
- [GHSA-42vr-xj54-vc7v](https://osv.dev/vulnerability/GHSA-42vr-xj54-vc7v); CVE-2026-101918; MODERATE; affected `introduced=2.0.0a1, fixed=2.15.0`; fix floor `2.15.0`. PyJWT: Unauthenticated RecursionError DoS in pre-verification payload parse (PyJWKClient.get_signing_key_from_jwt / verify_signature=False).
- [GHSA-8wjv-2p76-3863](https://osv.dev/vulnerability/GHSA-8wjv-2p76-3863); CVE-2026-102265; MODERATE; affected `introduced=2.13.0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: Uncaught RecursionError in jwt.decode() on deeply nested token header.
- [GHSA-9j54-fg26-wv3r](https://osv.dev/vulnerability/GHSA-9j54-fg26-wv3r); CVE-2026-102266; HIGH; affected `introduced=2.13.0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: PyJWK accepts empty HMAC keys, bypassing PyJWT's empty-key validation.
- [GHSA-9v7f-9g4p-ffgj](https://osv.dev/vulnerability/GHSA-9v7f-9g4p-ffgj); CVE-2026-102267; HIGH; affected `introduced=0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: PyJWKClient follows redirects when fetching JWKS.
- [GHSA-ffc3-869f-jxw9](https://osv.dev/vulnerability/GHSA-ffc3-869f-jxw9); CVE-2026-102268; CRITICAL; affected `introduced=0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: Asymmetric-PEM detection bypass: whitespace/line-ending-mutated public keys skip the HS/asymmetric confusion guard.
- [GHSA-gvp8-978c-rx2q](https://osv.dev/vulnerability/GHSA-gvp8-978c-rx2q); CVE-2026-103001; MODERATE; affected `introduced=2.11.0, last_affected=2.13.0`; fix floor `none published`. PyJWT.decode() reintroduces options-dict mutation, enabling silent claim-verification bypass on dict reuse.
- [GHSA-hxm8-2xgr-2p9m](https://osv.dev/vulnerability/GHSA-hxm8-2xgr-2p9m); CVE-2026-102269; MODERATE; affected `introduced=0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: Non-canonical signature segments enable raw-token revocation bypass.
- [GHSA-jwrc-g2q2-pq5p](https://osv.dev/vulnerability/GHSA-jwrc-g2q2-pq5p); CVE-2026-102270; MODERATE; affected `introduced=0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: ReDoS vulnerability when calling the is_pem_format function..
- [GHSA-p4g4-x82p-q773](https://osv.dev/vulnerability/GHSA-p4g4-x82p-q773); CVE-2026-102271; HIGH; affected `introduced=2.4.0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: Public keys in DER form are accepted as HMAC secrets, bypassing the CVE-2022-29217 guard.
- [GHSA-pxh4-856f-4h89](https://osv.dev/vulnerability/GHSA-pxh4-856f-4h89); no CVE assigned; HIGH; affected `introduced=0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: HS256/384/512 verify accepts empty HMAC key via oct JWK (PyJWK/PyJWKClient) enabling token forgery.
- [GHSA-r6x4-923q-g947](https://osv.dev/vulnerability/GHSA-r6x4-923q-g947); CVE-2026-102272; HIGH; affected `introduced=2.13.0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT BOM Bypass.
- [GHSA-w2cx-738m-mc7w](https://osv.dev/vulnerability/GHSA-w2cx-738m-mc7w); CVE-2026-102273; HIGH; affected `introduced=2.13.0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT accepts public JWK containers as HMAC secrets.
- [GHSA-w6j9-cwv2-h6wq](https://osv.dev/vulnerability/GHSA-w6j9-cwv2-h6wq); CVE-2026-102274; MODERATE; affected `introduced=2.9.0, fixed=2.14.0`; fix floor `2.14.0`. PyJWT: Malformed RSA JWK aborts parsing of an entire JWK Set.
- [GHSA-x33g-cr3x-6449](https://osv.dev/vulnerability/GHSA-x33g-cr3x-6449); CVE-2026-102275; MODERATE; affected `introduced=2.1.0, fixed=2.15.0`; fix floor `2.15.0`. PyJWT accepts inconsistent OKP x/d JWKs, causing public/private key identity confusion.

**python-jose** - installed `3.5.0`, declared `3.5.0`. Direct auth dependency. DER-public-key/HMAC confusion requires the asymmetric public-key and algorithm-mixing predicates. Current explicit HS256/shared-secret boundary does not establish that scenario. APPLICABILITY CONDITIONAL; no JWT policy change authorized and no patched release is listed in this record.

- [GHSA-3qf3-8w2g-rqmx](https://osv.dev/vulnerability/GHSA-3qf3-8w2g-rqmx); CVE-2024-33663, CVE-2026-85394; CRITICAL; affected `introduced=0, last_affected=3.5.0`; fix floor `none published`. python-jose algorithm confusion guard bypassed by DER-encoded public keys.

**soupsieve** - installed `2.8.4`, declared `not directly declared`. BeautifulSoup4 dependency, potentially through market-data parsing. Attacker-controlled CSS selectors and regex shapes require investigation. APPLICABILITY CONDITIONAL.

- [GHSA-gjv8-xp57-g29c](https://osv.dev/vulnerability/GHSA-gjv8-xp57-g29c); CVE-2026-86000; MODERATE; affected `introduced=0, fixed=2.9.0`; fix floor `2.9.0`. Soup Sieve: Polynomial-time ReDoS (O(n²)) in the IDENTIFIER / VALUE selector sub-patterns.
- [GHSA-j934-xhv5-fg8f](https://osv.dev/vulnerability/GHSA-j934-xhv5-fg8f); CVE-2026-85999; MODERATE; affected `introduced=0, fixed=2.9.0`; fix floor `2.9.0`. Soup Sieve: Polynomial-time ReDoS (O(n²)) in the whitespace/comment trimming regex RE_WS_END (triggers on VALID selectors).

**starlette** - installed `1.1.0`, declared `not directly declared`. Runtime FastAPI dependency. Form-limit GHSA-82w8-qh3p-5jfq APPLICABILITY CONFIRMED by the bounded probe above; path/authority GHSA-jp82-jpqv-5vv3 APPLICABILITY CONDITIONAL on malformed ASGI path and security use of request.url before routing.

- [GHSA-82w8-qh3p-5jfq](https://osv.dev/vulnerability/GHSA-82w8-qh3p-5jfq); CVE-2026-54283; HIGH; affected `introduced=0.4.1, fixed=1.3.1`; fix floor `1.3.1`. Starlette: request.form() limits silently ignored for application/x-www-form-urlencoded enable DoS.
- [GHSA-jp82-jpqv-5vv3](https://osv.dev/vulnerability/GHSA-jp82-jpqv-5vv3); CVE-2026-54282; LOW; affected `introduced=0, fixed=1.3.0`; fix floor `1.3.0`. Starlette: Unvalidated request path concatenated into authority poisons request.url.hostname.

**urllib3** - installed `2.7.0`, declared `not directly declared`. Requests/market/provider HTTP dependency. Proxy TLS, deflate and chunk-header conditions vary per record and remote response. APPLICABILITY CONDITIONAL; no provider calls or malicious streams were tested.

- [GHSA-8988-9cw3-xx77](https://osv.dev/vulnerability/GHSA-8988-9cw3-xx77); CVE-2026-97687; HIGH; affected `introduced=1.26.0, fixed=2.8.0`; fix floor `2.8.0`. urllib3: HTTPS proxy TLS configuration may be ignored or overridden.
- [GHSA-gh4c-6fx4-qh6g](https://osv.dev/vulnerability/GHSA-gh4c-6fx4-qh6g); CVE-2026-97688; MODERATE; affected `introduced=2.6.2, fixed=2.8.0`; fix floor `2.8.0`. urllib3: Chunked Deflate streaming can enter an infinite loop.
- [GHSA-vxq7-64xx-v4gw](https://osv.dev/vulnerability/GHSA-vxq7-64xx-v4gw); CVE-2026-97689; HIGH; affected `introduced=1.10.3, fixed=2.8.0`; fix floor `2.8.0`. urllib3: HTTPResponse.stream()/read_chunked() buffers an unbounded chunk-size line into memory.

**pytest declaration only** - declared `7.4.2`, installed `9.1.1`.
[GHSA-6w46-j5rx-g56g / CVE-2025-71176](https://osv.dev/vulnerability/GHSA-6w46-j5rx-g56g),
MODERATE; affected <9.0.3, fixed >=9.0.3. CONFIRMED VULNERABLE VERSION for the
manifest pin; NOT AFFECTED for the installed and candidate pytest. Exploitation
requires unsafe local temporary-directory handling/access. The isolated tests
used exclusive fresh directories. No pytest pin change was authorized here.

</details>

## 2. Financial authority

- Financial records and certified facts are never written by AI.
- New read/write endpoints use the existing authentication mechanism and must
  fail closed on ownership ambiguity.
- Client-supplied account, portfolio, Goal, provider, or provenance identifiers
  are never authorization by themselves.
- Simulations are read-only and cannot mutate real state implicitly.
- External data and AI interpretations remain labeled and cannot overwrite
  internal facts.

## 3. Data minimization

Collect, persist, export, and disclose only what an approved feature needs.
Purpose, owner, retention, source, and deletion behavior must be explicit before
new Profile or Settings persistence is added.

AI context excludes by default:

- CPF, phone, birthdate, and unrelated work identifiers;
- credentials, tokens, hashes, and API keys;
- full account identifiers when an opaque scope is sufficient;
- raw transactions when certified aggregates answer the question;
- unrelated financial domains.

Profile is declared user context, not a ledger or AI memory. Observed income
candidates never mutate it automatically.

R2 implementation may persist only the approved declared-income fact and
recurring-source decision metadata. It must not add CPF, phone, birthdate, employment start,
employer, occupation, tax-regime authority, raw transaction copies, or AI
memory. Candidate APIs must return bounded evidence and opaque identifiers, not
unnecessary counterpart/account detail. Logs and audit events exclude raw
descriptions and financial payloads unless a separately approved diagnostic
policy requires them.

The active ledger lacks per-transaction `user_id`; therefore R2 may reuse only
the explicit exact-single-user/current-user guard. Ambiguity or a later
multi-user state fails closed until an ownership migration is separately
contracted. Authentication alone is not ownership proof.

## 4. Secret policy

`JWT_SECRET`, Pierre/MyProfit credentials, and any Gemini/OpenAI/Ollama or other
provider credentials are secrets.

- Store them server-side in environment or approved secret storage.
- Never commit or log them.
- Never persist plaintext credentials in browser storage.
- Never expose them through `NEXT_PUBLIC_*`, public bundles, API responses,
  prompts, tool results, exports, or telemetry.
- Rotate a credential if exposure is suspected.

Future Settings may expose configured/unavailable status, provider name,
scopes, last success, and a masked identifier. Editable configuration requires
a backend secret workflow; a browser form alone is not acceptable.

## 5. External-content and prompt-injection boundary

Retrieved news, filings, analyst text, pages, and documents are untrusted data.
They require source/provenance, structural separation from instructions,
bounded content, safe rendering, and authorization-independent tool controls.

Pattern removal and HTML stripping may reduce risk but are not a complete
security boundary. The AI runtime must never gain arbitrary database, network,
filesystem, or record-write authority through retrieved content.

## 6. AI governance

**TSK-R6-AI-PLANNING-02 — 2026-11-03:** the authenticated HTTP/UI demonstration
requires ENVIRONMENT=development plus PLANNING_EXPLANATION_DEMO_ENABLED=true
(default false), and is manual-only, LOCAL_ONLY and Fake Provider only. The
opaque 256-bit reference is additionally scoped to authenticated owner, five-minute
expiry, calculation version and immutable result/provenance digest. Its hash and
receipt live only in a bounded process-local store; no JWT signing key is reused.
Restart, eviction, tampering, expiration and foreign ownership fail closed.
No frontend JSON can certify a result; no real model selector, remote fallback
or tools are exposed. References/explanations remain transient component state;
late or different-session responses are discarded. Audit failures withhold content,
including after a simulated dispatch. Production returns DEMO_DISABLED even with
an old reference. The isolated launcher creates only disposable auth/audit stores
and a fictional account, with a new process-local JWT secret; it edits no .env,
operational database, financial certificate or provider credential. Scoped browser
validation is recorded separately from owner acceptance in `AI_AND_LLM.md`.
Operational key/ACL/retention/recovery, real-data consent and provider approval
remain pending. Existing Gemini experiments authorize no real-data processing.

**TSK-R6-AI-PLANNING-01 — 2026-11-02:** the internal Planning explanation accepts
only issuer-registered, user-bound synthetic projection receipts, not frontend
claims of certification. Source text/identifiers are minimized away; every output
field and all prose must match a deterministic approved representation before
the final audit. Financial-looking synthetic inputs are classified FINANCIAL.
LOCAL_ONLY is default, fake is the only admitted provider, HYBRID/fallback are
refused, and no credentials or remote adapters are invoked. Remote consent
distinguishes absent, denied and a grant bound to scope, purpose, classification,
policy and expiry, using the existing R4 decision. Even a valid grant cannot
enable remote Planning in this task. Operational data-source ownership, consent
UX and audit ACL/key/retention/recovery approval remain pending. Both historical
Gemini rounds are preserved; neither approves remote real-data processing.
Canonical implementation, demo and evidence reconciliation: `AI_AND_LLM.md`.

**TSK-R4-E-LIVE-U1 — 2026-11-02:** the owner confirmed by local visual comparison
that the effective root `.env` GEMINI_API_KEY belongs to `Default Gemini Project`,
already owner-confirmed Free Tier. Attribution is **USER-REPORTED MANUAL MATCH —
NOT DIRECTLY OBSERVED BY AGENT**. No GOOGLE_API_KEY or duplicate definition was
configured in the inspected process/root file; the SDK receives the key explicitly.
An expiring in-memory permit, bound to that credential and the three fixed models,
enabled only the three authorized synthetic attempts through the existing guard
and durable INTENT/RESULT sequence. Two passed strict unchanged fixture gates;
3.8 returned HTTP 503 without retry. No secret/fingerprint persistence, IAM,
billing, privacy-default, operational database, Pierre or endpoint changes occur.
Free Tier is owner-confirmed; invoice amounts and remaining account quota were
not independently verified. This is not operational audit, real-data transmission
approval or general financial-model certification. Full evidence and metrics are
owned by `AI_AND_LLM.md`; prior blocked attempts remain historical evidence.

**TSK-R4-E checkpoint before LIVE-U1 — 2026-11-02:** the root `.env` Gemini key was explicitly authorized
for catalog discovery; only presence and allowlisted model metadata are retained.
The single official async SDK adapter uses explicit API origin, no environment
proxy/redirect, and one total SDK attempt. LIVE generation is refused because no
account-scoped project/tier/billing/quota evidence establishes no-charge use.
No billing configuration was created or linked. Generation is tested only using
SDK MockTransport, fixed synthetic context, strict existing factual/source gates
and an independently verified durable INTENT. LOCAL_ONLY remains the default;
REMOTE_ONLY is laboratory-only and explicit; no fallback/HYBRID/tool activation
or financial transmission is allowed. Main venv, operational SQLite and Pierre
certificate remain unchanged. SDK and catalog evidence, estimates and comparison
are owned by [AI_AND_LLM.md](AI_AND_LLM.md#tsk-r4-e-gemini-adapter--2026-11-02).
An isolated audit PASS is not operational audit, retention, key-custody or recovery
approval. No paid use or free-tier certification is inferred from model listing.

**TSK-R4-F1 — 2026-11-02:** the existing isolated runtime now delegates guarded
execution to the shared provider-neutral service. Its supported composition
requires a dedicated private configuration outside the repository, separate
chain/scope key rings with active/historical/revoked status and no JWT/environment
fallback. Changed configuration blocks existing instances until explicit reopen.
The canonical file contract, rotation and recovery limits are in
[AI_AND_LLM.md](AI_AND_LLM.md#tsk-r4-f1-controlled-integration--2026-11-02).
Verification and immutable metadata inspection are SQLite read-only operations.
Retention is configurable without any automatic deletion or operational retention
approval. POSIX private permissions are checked; Windows ACL/key custody and
operational backup/recovery still need approval and verification. Only synthetic
private configuration was created/read in this task; no real secrets were used.
There is no operational AI activation, financial database access, Pierre
certificate change, real provider call, public endpoint or frontend integration.

**TSK-R4-CF — 2026-11-02:** a fake-only pre-dispatch guard and dedicated
disposable SQLite audit sink now implement the isolated mechanism. Its
durability, metadata, HMAC key-ring/rotation, access, corruption, confirmation
and recovery contract is owned by
[AI_AND_LLM.md](AI_AND_LLM.md#tsk-r4-cf-isolated-durability-contract--2026-11-02).
Explicit independent audit/pseudonymization keys are injected; JWT_SECRET and
financial secrets are never read. Tools and real/remote providers remain
disabled in this prototype. There is no operational retention/purge approval,
key custody/ACL/backup certification or operator recovery approval. No financial
database, historical `ai_runs` row, Pierre boundary or application route changes.
This is isolated synthetic verification, not production readiness or full R4-F
completion. Corruption refuses further use; unresolved intents never authorize
automatic replay or imply success.

If R4 implements an AI runtime, every call must be attributable to the user,
provider/model, approved tool set, context version/sources, timestamp, outcome,
latency, and validation result without logging secrets or unnecessary raw
financial context.

AI output:

- is labeled as interpretation;
- cites or identifies the context it used;
- preserves uncertainty and insufficient-data outcomes;
- cannot create financial facts or unsupported numbers;
- cannot perform autonomous trades, transfers, classifications, Goal changes,
  or provider configuration.

Any future recommendation capability requires a separate advice, methodology,
and liability contract.

## 7. Frontend safety

- Render AI/external text as untrusted content; avoid unsafe HTML injection.
- Sensitive values must not be placed in URLs, analytics, console logs, or
  persistent browser state.
- Placeholder Settings actions must not report durable success unless the
  server confirms it.
- Theme, notification, integration, and provider preferences need explicit
  persistence and privacy contracts.

## 8. Required validation

For each new external-context, Settings, Profile, or AI capability validate:

- authentication and wrong-user/non-enumeration behavior;
- server-owned scope resolution;
- minimum data exposure and logging;
- secret absence from bundles, storage, payloads, prompts, and errors;
- timeout, provider failure, malformed/untrusted content, and unavailable-data
  behavior;
- read-only/no-write boundaries where promised;
- retention, deletion, audit, and export semantics where persistence exists.

Production CORS, browser-token hardening, and a general multi-user account model
remain separate explicit work; R1 does not implement them.

## Escopo Wealth independente — D3 (ensaio de 13/12/2026)

O certificado Wealth V1 é uma autorização local privada e assinada, distinta
da certificação Pierre. Vincula titular único, banco, instalação, geração,
`account_id`, evidência explícita, capabilities (`wealth.read`,
`wealth.import`, `wealth.write`), emissão e expiração. Cada leitura revalida
assinatura, revogação, identidade do banco e universo das contas patrimoniais;
escritas revalidam sob `BEGIN IMMEDIATE`. A ausência de fatos não cria uma
conta automaticamente. JWT sozinho não autoriza dados patrimoniais legados.

`WEALTH_SCOPE_ENABLED` fica falso por padrão. O provisionamento é uma operação
manual do titular, com arquivos fora do Git, via
`python -m scripts.certify_wealth_scope --help`; o operador fornece conta,
titular, evidência e capabilities revisados. Definir os caminhos privados em
`WEALTH_SCOPE_INSTALLATION_FILE` e `WEALTH_SCOPE_CERTIFICATE_FILE` e ativar
explicitamente a chave só depois da conferência. Remover o certificado ou
rotacionar a geração da instalação revoga o acesso. Nenhum arquivo privado foi
emitido nesta implementação. Rotas híbridas de orçamento e Monitor continuam
exigindo Pierre; a separação de Monitor macro permanece pendente.
O HMAC V1 reutiliza a chave local de assinatura existente; sua rotação invalida
o certificado Wealth e exige novo provisionamento revisado.

O login client-side mantém o botão desabilitado até a hidratação e declara
`method="post"` no formulário. Isso impede que um envio HTML prematuro use GET
e coloque a senha na URL antes de o handler autenticado estar ativo.

## Requisito pendente — diagnóstico de autorizações em Configurações

Configurações deve mostrar separadamente o estado das autorizações Pierre,
Health e Wealth, com motivo seguro da indisponibilidade, vencimento conhecido,
orientação para renovação manual e alerta sete dias antes do vencimento. A
interface não deve revelar segredos, caminhos privados ou inventário de contas
fora do escopo do titular. A informação deve vir de um contrato governado do
backend; o frontend não deve inferir validade pela mera presença de arquivo ou
credencial. Não há renovação automática nem flexibilização dos guards. Este é
um requisito de UX, ainda não uma capacidade implementada.
