from pathlib import Path
sections={
'CURRENT_STATE.md':'''## 2026-11-13 — continuidade determinística Planning → FIRE implementada

O proprietário autorizou a repriorização delimitada de 10.R6 e a implementação
neste incremento, sobre develop fce9ae7e5868fa44662f8233f0d9021badedcd55.
A ação Continuar análise no FIRE valida o cenário declarado atual e navega
com uma proposta tipada, mantida apenas no TransientAnalysisContext existente.
Nenhum resultado projetado participa da construção da proposta.

Contrato de transferência deste consumidor

- Origem exclusiva USER_PROVIDED_SCENARIO. Patrimônio inicial e aporte mantêm
  as strings decimais validadas pelos parsers atuais, sem aritmética financeira JS.
- Aporte mensal, END_OF_MONTH; retorno EFFECTIVE_ANNUAL, preservando REAL/NOMINAL;
  horizonte de projeção entre 1 e 1200 meses; data-base explícita ou resolvida
  no instante da proposta. O horizonte conserva significado de projeção.
- Inflação só acompanha retorno nominal quando explicitamente presente na
  combinação NOMINAL/REAL do Planning. Caso ausente, FIRE exige entrada manual.
  A aplicação mantém a saída REAL do FIRE e sua conversão financeira existente.
- Patrimônio final, taxas derivadas, Goal, carteira e Health ficam fora da proposta.
  Gastos de aposentadoria e taxa de retirada continuam entradas exclusivas FIRE.

No FIRE a revisão mostra campos, unidades, ausências e entradas atuais que serão
substituídas. Confirmar aplica uma vez na modalidade Previsão de alcance, preserva
os campos exclusivos e permite edição manual. Cancelar descarta a proposta.
O cálculo exige clique próprio. As três modalidades e seus validadores permanecem.
Identidade/token diferentes, logout e expiração descartam contexto e formulário
FIRE da sessão. Refresh/reinício perde a proposta; sair do FIRE descarta a revisão
pendente. Valores não entram em URL, storage, cookies ou persistência backend.

A extensão reutiliza React Context já instalado no layout comum. Query strings
exporiam dados, variável de ambiente não representa sessão e Zustand/Redux
acrescentariam infraestrutura para um fluxo transitório já atendido pelo Context.
A data-base participa de ProjectionSession, proposta, revisão FIRE e fireForm;
permanece independente do mês do contexto patrimonial. O endpoint reutilizado é
POST /api/v1/fire/analysis. Não houve mudança de endpoints financeiros ou Engine.

Validação e resultados deste incremento constam no registro final abaixo.
A implementação e o E2E usam exclusivamente identidades e valores sintéticos.
Aceitação visual humana deste novo fluxo permanece pendente.

''',
'IMPLEMENTATION_ROADMAP.md':'''## 2026-11-13 — exceção delimitada 10.R6 Planning → FIRE

O proprietário repriorizou expressamente esta continuidade determinística antes
do fechamento operacional R4-C/F. O consumidor implementado propõe somente
premissas USER_PROVIDED_SCENARIO, em memória, com revisão e confirmação no FIRE.
CURRENT_STATE.md registra o contrato de campos, validação e limitações.
O status funcional é implementado, com aceitação visual humana pendente.

Esta exceção conserva a ordem e os gates restantes. R4-C/F operacional continua
pendente, R7 permanece sem liberação e 10.5-B permanece pausado. A próxima tarefa
oficial continua vinculada aos pré-requisitos R4-C/F e sua autorização específica.
Nenhuma fase ou identificador novo foi criado. Avaliação humana do fluxo entregue
é o próximo passo de aceitação, com cenários sintéticos.

''',
'SECURITY_AND_GOVERNANCE.md':'''## 2026-11-13 — transferência transitória de cenário declarado Planning → FIRE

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

'''}
for name,section in sections.items():
 p=Path('project/wealth-intelligence')/name
 s=p.read_text(encoding='utf8'); title,rest=s.split('\n',1)
 p.write_text(title+'\n\n'+section+rest.lstrip('\n'),encoding='utf8',newline='')
p=Path('project/wealth-intelligence/FIRE_CONTRACT.md');s=p.read_text(encoding='utf8').replace('**Implementation status:** NOT STARTED','**Implementation status:** IMPLEMENTED — existing FIRE service, endpoint and three-mode UI.\nPlanning → FIRE declared-scenario continuity added under the bounded 10.R6 authorization of 2026-11-13.\nCurrent validation and acceptance evidence is owned by CURRENT_STATE.md.');p.write_text(s,encoding='utf8',newline='')
