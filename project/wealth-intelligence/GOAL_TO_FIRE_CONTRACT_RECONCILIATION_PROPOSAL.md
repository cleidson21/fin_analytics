# 10.R6 — Goal → FIRE

**ALTERNATIVE A APPROVED BY OWNER — 2026-11-23**

**10.R6 — GOAL → FIRE — ALTERNATIVE A — IMPLEMENTED / VALIDATED / ACCEPTED BY OWNER — 2026-11-23**

O proprietário aprovou D1–D5 em 23/11/2026. A proposta original está
preservada em `136ba13e49a2096da28b8aae73d20a43ef429197`, sobre o baseline
`develop` de `386b8be7b681ff4ee16223501b430a9ce2769d15`. A decisão oficial
está no [adendo ADR-025](DECISION_LOG.md#adr-025-addendum--goal--fire-contextual--2026-11-23)
e o [FIRE_CONTRACT §24.1](FIRE_CONTRACT.md#241-goal--fire) governa o recorte,
consolidado em `2b1e25ae3013d512abd9d8a76f283beeba2c33bb`.

**A — APROVADA**, contexto sem valores. **B — NÃO APROVADA**, revisão com
transferência de hipóteses ou premissas de Goals. **C — NÃO APROVADA**,
transferência monetária condicionada. Qualquer expansão exige decisão própria.

## 1. Regras vigentes e lacuna

- A **ADR-025** define FIRE como composição determinística. O alvo FIRE é
  derivado do gasto mensal desejado e da taxa anual de retirada, ambos
  explícitos. A saída é real, e Planning aplica Fisher uma única vez quando o
  retorno informado é nominal. A análise usa uma única fonte patrimonial,
  `INVESTMENT_PORTFOLIO_SNAPSHOT` ou `USER_PROVIDED_SCENARIO`.
  `GOAL_CURRENT_AMOUNT` está expressamente excluído.
  [ADR-025, linhas 521–551](DECISION_LOG.md#adr-025-fire-deterministic-contract-and-planning-composition).
- O **FIRE_CONTRACT** mantém três modos, `SUMMARY`, `PROJECTED_DATE` e
  `REQUIRED_CONTRIBUTION`, no POST autenticado e transitório
  `/api/v1/fire/analysis`. O §5.3 veda saldo de meta, agregação e fallback
  entre origens. O §10 exige aporte de cenário explícito e exclui sua
  derivação do aporte de Goals. O §11 proíbe campos incompatíveis com o
  modo, o §12 distingue a data-base da data desejada e do horizonte, e
  os §§23–24 vedam inferência automática, `goal_id` no POST, leitura ou
  escrita de Goals na capacidade FIRE, sincronização e persistência.
  A integração financeira dessas categorias permanece fora do escopo.
  O §24.1 acrescenta somente a navegação contextual aprovada.
  [FIRE §§3–5, linhas 78–136](FIRE_CONTRACT.md#3-public-capability-and-authentication)
   · [FIRE §§10–12, linhas 220–255](FIRE_CONTRACT.md#10-contribution-semantics)
   · [FIRE §§23–24, linhas 489–508](FIRE_CONTRACT.md#23-double-counting-and-inference-gates).
  O DTO da API confirma as duas origens e rejeita campos extras.
  [DTO FIRE, linhas 22–39](../../backend/application/dtos/fire_dto.py#L22).
- Goals possui seu cadastro, e Planning pode ler uma meta própria em
  Decimal para o uso contratado. O seletor `GOAL_CURRENT_AMOUNT` em
  Planning preserva escopo de uma meta e ausência de valor. Esse uso
  específico não concede elegibilidade para FIRE.
  [ADR-019, linhas 269–285](DECISION_LOG.md#adr-019-planning-input-and-source-boundary)
   · [Contexto Goals → Planning, linhas 15–104](PLANNING_GOAL_CONTEXT_READ_MODEL_PROPOSAL.md#1-scope-and-existing-authority)
   · [Autoridade das fontes, linhas 330–346](DATA_AND_SOURCE_OF_TRUTH.md#planning-data-boundary-10311036-validated-1037-a-deferred--insufficient-contract--data).
- **Simular → FIRE** e **Comparar → FIRE** permitem propostas transitórias a
  partir de premissas compatíveis de cenários declarados, com revisão,
  confirmação, cancelamento e uma ação posterior para calcular. A revisão
  integrada vincula apenas os resultados aceitos pelo seu contrato.
  Cenários Salvos V1 preserva premissas próprias de Planning. Esses aceites
  não estendem a seleção patrimonial a Goals nem estabelecem associação
  entre uma meta e um resultado FIRE.
  [Simular → FIRE, linha 1725](CURRENT_STATE.md#2026-11-13--continuidade-determinística-planning--fire-implementada)
   · [Comparar → FIRE e revisão, linhas 11–67](PLANNING_UX_CONTRACT.md#r6--jornada-b--revisão-integrada-de-comparar-e-fire--2026-11-20)
   · [Cenários Salvos V1, linhas 248–281](PLANNING_SAVED_SCENARIOS_V1_PROPOSAL.md#5-retomada-compatibilidade-e-gates).

A lacuna original era a navegação contextual e a vida útil da seleção.
O adendo da ADR-025 e o §24.1 delimitam essa extensão. O POST FIRE e as
exclusões do §24 permanecem vigentes.
O roadmap prevê a reconciliação na R6, e o encerramento da Jornada B ficou
limitado aos fluxos anteriormente aceitos.
[Roadmap, cartão da Jornada B, linha 3055](IMPLEMENTATION_ROADMAP.md#r6--journey-b--healthsmart-contextplanningfire-composition)
 · [Encerramento delimitado, linhas 128–164](CURRENT_STATE.md#2026-11-20--encerramento-funcional-delimitado-da-jornada-b).

## 2. Campos reais e semântica

Os campos vêm do cadastro de Goals. A persistência monetária usa `Numeric`.
O DTO legado e o repositório convertem dinheiro para `float`. Planning possui
leitor Decimal separado, filtrado por proprietário. O contrato atual de Goals
não contém coluna de moeda, base nominal/real por valor ou instante financeiro
de observação por campo. BRL é o contexto de Planning/FIRE auditado. O aporte
planejado tem referência mensal BRL no microcontrato de cópia nominal de
Planning. Esse uso autorizado não prova equivalência com um aporte real FIRE.
[Modelo de Goals, linhas 17–62](../../backend/infrastructure/persistence/models/goal.py#L17)
 · [DTO legado, linhas 88–135](../../backend/application/dtos/goal_dto.py#L88)
 · [Leitor Decimal, linhas 42–78](../../backend/domains/planning/readers.py#L42)
 · [Cópia nominal, linhas 228–246](PLANNING_UX_CONTRACT.md#r6--jornada-b--aporte-planejado-da-meta--2026-11-19).

| Campo efetivo | Natureza, unidade e temporalidade | Uso no recorte aprovado e limites |
|---|---|---|
| `id`, `user_id` | UUID da meta e titular do cadastro. Sem unidade ou data-base. | `id` seleciona contexto em memória por ação explícita e releitura autenticada. O servidor deriva a titularidade da sessão. `user_id` fica fora do contexto de apresentação. 401, 404 ou troca de sessão descartam o vínculo. |
| `name`, `description` | Textos declarados. Podem conter informação pessoal. Sem data-base financeira. | Exibir o nome como texto, com origem Goals. Omitir descrição. Alteração do nome na releitura invalida o contexto confirmado até nova seleção. |
| `goal_type` | Categoria declarada, sem unidade ou data-base. | `RETIREMENT` e `FINANCIAL_INDEPENDENCE` são as únicas categorias de A. Identifica finalidade cadastrada e não comprova elegibilidade patrimonial. Troca do tipo invalida o contexto. |
| `status` | Estado cadastral `ACTIVE`, `ACHIEVED`, `PAUSED` ou `CANCELLED`. | A elegibilidade exige `ACTIVE`. `ACHIEVED` não equivale a independência financeira, ainda que o valor cadastrado tenha atingido o alvo. Mudança de estado exige revisão do contexto. |
| `target_amount` | Valor monetário declarado, de escala centesimal, com base de valor ausente no cadastro. É objetivo, não recurso disponível. | Omitir no recorte A. O alvo FIRE vem de gasto e retirada. Usar o alvo de Goals como alvo ou gasto FIRE exigiria outra decisão e semântica financeira. Omitir até existir contrato. |
| `current_amount` | Valor atual manual, opcional, decimal no armazenamento. Pode refletir recursos já contidos no patrimônio escolhido. Sem observação financeira própria por campo. | Fora do contexto A e dos payloads FIRE. `GOAL_CURRENT_AMOUNT` é inelegível. Ausência não vira zero. Confirmação de interface não valida elegibilidade, disponibilidade ou não sobreposição. |
| `target_date` | Data civil opcional do objetivo cadastrado. Não traz data-base da análise. | Omitir no A. Uma data genérica não vira `as_of_date`, `desired_fire_date` ou horizonte. Uma hipótese revisável exigiria novo contrato e validação de modo e semântica mensal. |
| `monthly_contribution` | Valor monetário opcional e planejado, sem evidência de aporte efetivo, disponibilidade futura ou poder de compra na data-base FIRE. | Omitir no A. A eventual adoção em `PROJECTED_DATE` exigiria decisão explícita de período e base econômica, revisão e descarte após mudança da proposta. O campo permanece proibido nos outros modos. |
| `linked_account_id` | Referência textual opcional, sem FK para conta. Sem saldo, moeda, data-base ou identificação de ativos ou lotes. | Descartar. Não usar como prova de titularidade, vínculo patrimonial, reserva ou ausência de dupla contagem. |
| `assumptions_json`, `priority` | JSON opaco do cadastro e prioridade opcional de 1 a 5. Sem equivalência validada em FIRE. | Omitir. O JSON não é contrato executável nem um cenário FIRE. Prioridade não altera execução, aporte ou elegibilidade. |
| `created_at`, `updated_at` | Instantes técnicos de cadastro e edição. Qualquer edição aplicável pode mexer em `updated_at`. | Omitir do contexto. Comparar os campos permitidos na releitura. Esses instantes não são `observed_at`, `as_of_date` ou frescor de dinheiro. |
| `progress_pct` | Percentual derivado no DTO de Goals a partir de valores cadastrados. Ausente quando falta valor atual. | Omitir. Não usar para preencher o progresso, o status ou qualquer resultado FIRE, que têm alvo e patrimônio próprios. |

Tipos existentes: `EMERGENCY_RESERVE`, `RETIREMENT`, `TRAVEL`, `PURCHASE`,
`CUSTOM`, `WEALTH_TARGET`, `INVESTMENT_TARGET`, `DIVIDEND_INCOME` e
`FINANCIAL_INDEPENDENCE`. A seleção usa as categorias e o estado aprovados
em D1 apenas para o contexto da navegação.
[Cadastro, linhas 12–30](../../backend/domain/entities/goal.py#L12)
 · [Tipos, linhas 4–16](../../backend/domain/enums/goal_type.py#L4)
 · [Estados, linhas 3–7](../../backend/domain/enums/goal_status.py#L3)
 · [Atualização técnica, linhas 107–119](../../backend/infrastructure/persistence/repositories/goal_repository.py#L107).

## 3. Risco patrimonial e invariantes

`current_amount` é preenchido por declaração no cadastro. O leitor de
Planning converte o campo em fato de **escopo da meta** quando esse seletor
é permitido. Seu uso de `goal.updated_at` como âncora nesse domínio não
prova instante de avaliação financeira em FIRE. Nos caminhos examinados,
nenhum dado associa a declaração a posições, parcelas identificáveis de
uma conta ou à composição do snapshot de investimento.
[Gravação do cadastro, linhas 20–32](../../backend/application/use_cases/goal/create_goal.py#L20)
 · [Resolução de Planning, linhas 131–149](../../backend/domains/planning/readers.py#L131)
 · [Proveniência FIRE, linhas 429–442](FIRE_CONTRACT.md#19-provenance).

No exemplo sintético, os R$ 80 mil da meta podem estar dentro dos R$ 200 mil
de patrimônio consolidado. Somá-los produziria dupla contagem nesse caso.
Mesmo sem sobreposição, patrimônio consolidado, reserva de uma meta e
`eligible_investment_wealth` têm escopos distintos. O valor-alvo de R$ 500 mil
também não demonstra o gasto, a taxa de retirada ou o alvo FIRE.

**Síntese das invariantes de A (INV-01–INV-10 no FIRE_CONTRACT §24.1)**

1. `goal_id`, valor atual, alvo, aporte, prazo e metadados de Goals ficam
   fora do request FIRE. Mesmo com `current_amount` preenchido ou coincidente
   com um saldo de carteira, o pedido idêntico sem contexto produz as mesmas
   entradas de cálculo e a mesma origem patrimonial.
2. FIRE continua a escolher exatamente uma fonte existente. Sem soma,
   subtração, substituição, conversão em declaração manual ou fallback de Goals.
   Ausência de fato permanece ausência. Nenhuma coincidência de valores
   prova identidade de recursos.
3. O usuário mantém gasto, taxa de retirada, retorno, inflação, data-base e
   demais premissas no formulário FIRE dentro das regras do modo. O Engine
   conserva o alvo, os estados e a autoridade sobre resultados. Sem
   recálculo frontend, certificação implícita ou escrita de progresso em Goals.
4. O indicador de origem descreve apenas a meta de partida. Identidade da meta
   e fontes realmente usadas no cálculo permanecem separadas na apresentação
   e na proveniência. O resultado FIRE é independente da meta.

## 4. Alternativas

| Alternativa | Benefício e escopo | Custo, risco e compatibilidade | Validação e efeito nos aceites |
|---|---|---|---|
| **A — Contexto sem valores (aprovada)** | Abre FIRE por ato explícito a partir de uma meta elegível e identifica a origem. Premissas permanecem do usuário e do fluxo FIRE. | Baixa complexidade relativa. A implementação requer autorização separada. O vínculo e a releitura fazem parte do contrato aprovado. Dispensa novos dados, fontes, Engines e mudanças no POST. Risco principal é a interface sugerir um vínculo financeiro inexistente. | Verificar isolamento de sessão, titularidade, descarte e igualdade dos requests/resultados com e sem o contexto. Mantém Simular, Comparar e a revisão integrada separados. |
| **B — Contexto com revisão de hipóteses (não aprovada)** | Poderia reduzir redigitação em casos definidos, por exemplo apresentar aporte planejado ou prazo como referências a revisar. | O passo adicional depende de regra de equivalência e adoção expressa por campo, modo, data e base. O contrato atual não aprova cópia a partir de Goals. O saldo permanece excluído. Risco de transformar referência nominal em hipótese real ou confundir prazo da meta com data FIRE. | Testar confirmação por campo, incompatibilidade de modo/base, nulidade, revalidação e invalidação. Pode reutilizar revisão e Engines após contrato próprio, sem herdar o aceite de Planning → FIRE. |
| **C — Transferência numérica condicionada (não aprovada)** | Futuramente poderia reduzir entrada manual para um recurso que comprovadamente satisfaça os critérios de patrimônio elegível. | Alta complexidade e risco. Exige fonte governada, contrato patrimonial, identidade do recurso, escopo, moeda, data de avaliação e granularidade de composição que as fontes atuais não demonstram. Dispensa novo solver apenas se o contrato futuro conseguir entregar um fato compatível ao resolvedor vigente. | Futuro aceite exige prova de sobreposição e de exclusão, ownership do recurso, confirmação, expiração, dados faltantes e regressões de fontes certificadas. Alteraria a fronteira de origem aceita e fica fora do primeiro recorte. |

Para C, a decisão futura precisaria definir um recurso ou conjunto identificável,
auditar elegibilidade para FIRE e titularidade, congelar a base temporal da
composição e provar a interseção com o patrimônio já selecionado. Também
precisaria definir confirmação explícita, invalidação por edição, revogação,
mudança de escopo ou data-base, e recusa sem fallback se houver lacuna. Somar
ou substituir a fonte atualmente selecionada exigiria nova aprovação expressa
da regra de origem. As fontes examinadas não permitem demonstrar esse caso.

## 5. Jornada aprovada e segurança

1. Em Goals, selecionar uma meta própria `ACTIVE` de Aposentadoria ou
   Independência Financeira e acionar **Continuar no FIRE**.
2. Reler a meta com autenticação e verificar titularidade, categoria e estado
   atuais. A identificação fica pendente até a releitura.
3. Exibir nome e categoria separados das premissas. Reter em memória apenas
   `goal_id`, `name`, `goal_type` e `status`. Descartar valores e os demais
   campos do DTO cadastral na composição.
4. Revisar as premissas pelo formulário FIRE existente. Navegar e exibir o
   contexto preservam o formulário. Calcular apenas pela ação de execução.
5. Revalidar antes de enviar com contexto ativo. Em caso de ausência, perda
   de acesso, inelegibilidade, alteração relevante ou erro, descartar o
   contexto e permitir FIRE avulso mediante nova ação. O resultado anterior
   permanece válido enquanto suas premissas continuam iguais.

Reutilizar o padrão em memória de `TransientAnalysisContext` na sessão
Wealth Intelligence. A origem Goal fica separada do contexto de Simular,
Comparar e da revisão integrada. Logout, expiração, troca de identidade ou
sessão, recarga e saída descartam o contexto e respostas tardias. O ID fica
fora da URL e do storage do navegador.
[Layout e provider, linhas 1–7](../../frontend/src/app/wealth-intelligence/layout.tsx#L1)
 · [Estado da sessão, linhas 59–118](../../frontend/src/app/wealth-intelligence/TransientAnalysisContext.tsx#L59)
 · [Execução explícita FIRE, linhas 79–103](../../frontend/src/app/wealth-intelligence/fire/page.tsx#L79).

Reusar `GET /api/v1/goals/{goal_id}`. A leitura existente deriva a identidade
autenticada e busca por meta e proprietário. Ausência e titular distinto
recebem o mesmo 404. Esse reúso é cadastral e limitado à navegação. O
cálculo FIRE continua sem leitura de Goals.
[Rota de Goals, linhas 47–63](../../backend/api/routers/goals.py#L47)
 · [Filtro por titular, linhas 72–79](../../backend/infrastructure/persistence/repositories/goal_repository.py#L72).

## 6. Matriz de decisões

A matriz abaixo preserva os cenários anteriores ao aceite. As indicações da
última coluna são históricas. Os estados vigentes de A, B e C constam do
[adendo ADR-025](DECISION_LOG.md#adr-025-addendum--goal--fire-contextual--2026-11-23).

| Decisão | Regra vigente | Alternativas | Recomendação | Exige aprovação? |
|---|---|---|---|---|
| Identidade da meta | FIRE sem `goal_id` no POST. | Contexto em memória ou vínculo financeiro. | ID somente na seleção autenticada e no contexto transitório, restrito às duas categorias ativas propostas. | Sim, recorte A. |
| Tipo de transferência | Sem integração direta Goals → FIRE. | A, B ou C. | A, contexto sem valores. | Sim. |
| Valor-alvo | Alvo FIRE derivado de gasto e retirada. | Omitir ou propor futuro uso semântico. | Omitir `target_amount` do contexto de destino e do cálculo. | Exclusão vigente. Mudança exige aprovação. |
| `GOAL_CURRENT_AMOUNT` | Origem excluída. | Exclusão ou nova regra patrimonial. | Preservar exclusão, inclusive de cópia para origem manual. | Exclusão vigente. Mudança exige aprovação. |
| Aportes | Hipótese explícita de `PROJECTED_DATE`. | Entrada no FIRE ou adoção futura sob regra própria. | Manter entrada FIRE, sem copiar a meta. | Regra vigente. Cópia exige aprovação. |
| Datas e horizonte | Data-base civil, data desejada e horizonte pertencem ao modo FIRE. | Manter ou discutir equivalência futura. | Manter os campos FIRE e omitir prazo de Goals. | Regra vigente. Mapeamento exige aprovação. |
| Premissas FIRE | Gasto e retirada explícitos. Retorno e inflação conforme modo e base. | Preservar ou abrir contrato de premissas. | Preservar os campos e o POST. | Preservação vigente. |
| Proveniência | FIRE identifica fontes realmente usadas. | Origem de navegação segregada ou vínculo de cálculo. | Exibir Goal como contexto cadastral em memória. | Sim, apresentação e escopo de leitura. |
| Titularidade | Goals consulta por meta e identidade autenticada. | Reutilizar GET ou criar serviço novo. | Reutilizar GET com 404 uniforme, sem confiar em titular informado pelo cliente. | Regra vigente. Reúso contextual faz parte do aceite A. |
| Atualização da meta | FIRE não sincroniza Goals. | Revalidar, manter cópia congelada ou sincronizar. | Revalidar nos pontos definidos e descartar contexto obsoleto. | Sim, ciclo visual proposto. |
| Invalidação de resultado | Edição de premissas relevantes invalida o resultado vigente. | Invalidar por meta ou separar associação visual e resultado. | Mudança da meta invalida só contexto. Mudança de premissa aplica a regra FIRE. | Sim, ciclo visual. Invalidação financeira vigente. |
| Gatilho de cálculo | POST somente mediante execução explícita. | Manter ou calcular na abertura/confirmação. | Preservar execução manual. | Regra vigente. |
| Persistência | FIRE transitório. Cenários Salvos V1 restrito a Planning. | Memória ou associação persistida. | Memória de sessão, sem esquema ou vínculo persistido. | Aceite A para o contexto. Persistência exige contrato próprio. |

## 7. Testes de aceite futuros

1. Meta própria `ACTIVE` nas duas categorias permitidas abre contexto.
2. Categoria inelegível e estado diferente de `ACTIVE` impedem o contexto.
3. Meta inexistente, removida entre navegação e releitura ou de outro
   titular recebe o mesmo `404` de Goals. Falhas de autenticação e releitura
   também descartam o contexto, sem expor dados de terceiros ou calcular.
4. Alteração relevante após criar o contexto invalida a origem na releitura.
   Troca de seleção ou sessão, logout, expiração, recarga e saída descartam
   a seleção e ignoram respostas tardias. Alterar só um campo financeiro da
   meta preserva o contexto cadastral.
5. Somente dados cadastrais permitidos são exibidos. Meta com saldo ausente,
   zero, valor manual ou valor já no patrimônio certificado não muda o
   cálculo. Valores, prazo, `GOAL_CURRENT_AMOUNT` e `goal_id` ficam fora do POST.
6. Para as mesmas premissas, comparar os pedidos e resultados dos três modos
   com e sem contexto. Preservar valor e origem patrimonial, aporte, horizonte,
   demais premissas, proveniência e precisão Decimal.
7. Entrar em FIRE, reler e exibir contexto não executam análise. Somente a
   ação de cálculo existente envia o POST. Falha na releitura de envio exige
   nova ação para seguir pelo FIRE avulso.
8. Descartar contexto preserva um resultado com premissas iguais. Alterar
   premissas FIRE aplica as regras vigentes de invalidação.
9. Confirmar ausência de escrita, ID na URL, storage e persistência adicional.
   Preservar
   Simular → FIRE, Comparar → FIRE, revisão integrada e Cenários Salvos V1,
   além dos Engines e contratos de API.

## 8. Aceite e limites

O proprietário autorizou separadamente a implementação da Alternativa A
em 23/11/2026. O incremento implementa a navegação, a releitura autenticada,
a confirmação e o descarte de contexto previstos no
[FIRE_CONTRACT §24.1](FIRE_CONTRACT.md#241-goal--fire). A implementação
é frontend e reutiliza as APIs existentes e o estado transitório da sessão.
Em 23/11/2026, o proprietário aceitou expressamente a implementação
`985cafeec1731849720ddac93dfa44daa5549bbe` após avaliar o relatório técnico e
as sete capturas. O encerramento cobre a Alternativa A sob D1–D5 e as dez
invariantes do §24.1. A R6 continua aberta.
[Registro do aceite e evidências](CURRENT_STATE.md#2026-11-23--goal--fire-contextual-implementado).

B e C permanecem fora do escopo. A ordem da fila, os aceites anteriores e
os gates continuam sob seus respectivos contratos.
