# AI & LLM Architecture

## 2026-11-18 — presentation no fluxo visual Fake existente

O DTO HTTP demonstrativo acrescenta presentation opcional, preenchida diretamente
por PlanningScenarioExplanation.presentation após validação/auditoria. content
conserva a resposta original. ProjectionExplanation renderiza somente a
apresentação local aprovada, com identificação Fake/FinAnalytics e recusa de
ausência ou estado incompatível. A integração usa o endpoint, a referência e os
guardas existentes, sem alterar o gerador, o validador ou o adapter Gemini.

O cenário A foi certificado pelo Engine e usado em demonstração isolada da página
real de Planning. API e identidade de testes, projeção interceptada da fixture
certificada e consulta positiva ao backend Fake local preservam a distinção
entre demonstração e operação. Evidências técnicas/visuais em CURRENT_STATE.md,
contrato de interface no adendo de PLANNING_UX_CONTRACT.md.

**R4-G / JORNADA C — INTEGRAÇÃO VISUAL DE `ProjectionExplanation` — ACEITA PELO PROPRIETÁRIO EM 18/11/2026.**
Aceite expresso das capturas desktop/celular de
b7b9dacde4c47edb4a776fd2aaca6ca6b947c711, somente da experiência sintética Fake.
Não houve nova inspeção visual ou execução de testes neste registro. Pendências
estéticas não bloqueantes no adendo de PLANNING_UX_CONTRACT.md; fila e gate
R4-F operacional em IMPLEMENTATION_ROADMAP.md. R4-G inteira permanece aberta.
Nenhuma nova qualidade de Gemini foi avaliada e nenhuma chamada LIVE ocorreu.
IA pessoal, R4-F operacional, Perfil C, R7 e Portfolio Intelligence mantêm gates.

## 2026-11-18 — apresentação local após validação da explicação

PlanningScenarioExplanation.content conserva o texto original validado e o
snapshot certificado. Sua propriedade presentation produz uma representação
local imutável com os mesmos campos e fatos, elegível somente com APPROVED e
factual VALIDATED. O aplicativo deriva frases fechadas dos valores certificados,
sem recalcular resultados, taxas financeiras, totais ou períodos. Essa origem
deve ser identificada como apresentação do aplicativo ao integrar um consumidor.
A redação local não é atribuída ao Gemini.

A formatação pt-BR conserva a representação Decimal e os dígitos disponíveis.
Percentual é apresentação exata da taxa anual, preservando nominal/real.
Data-base e competência final aparecem separadamente conforme ADR-020, com
primeiro ciclo no mês completo seguinte. A data integral permanece no snapshot.
Incompletude não produz novos valores. Fontes, proveniência e limites do
resultado condicional são preservados.

O validador factual, suas frases admissíveis, DTOs HTTP, conteúdo de prompt,
fingerprints, consentimento, SDK e guardas conservaram o contrato anterior.
Respostas com valores, fontes, datas, horizonte ou prosa incompatíveis seguem
recusadas antes da apresentação. O demo interno mostra texto original e
apresentação local. Evidência antes/depois e 41 testes distintos aprovados em
CURRENT_STATE.md, com rede externa bloqueada e zero novas gerações LIVE.

O próximo consumo pela UI demonstrativa exige conectar explicitamente essa
representação ao fluxo existente, preservando a distinção de origem. A melhoria
local não altera a avaliação histórica do único cenário real nem certifica a
qualidade geral do modelo. IA pessoal, R4-F operacional, Perfil C, R7 e
Portfolio Intelligence mantêm gates.

## 2026-11-18 — segunda avaliação Gemini LIVE de A concluída

Rodada independente r4g-a-dotenv-20261118-02, autorizada exclusivamente para
A sintético. Novo permit com binding canônico ao contexto certificado, fontes,
consentimento e limites existentes. A chave veio exclusivamente do .env raiz
em processo filho isolado. A condição gratuita foi vinculada à confirmação
manual do proprietário para esse projeto. O catálogo autenticado encontrou
models/gemini-3.5-flash-lite com a capacidade exigida.

Um GET e um POST, HTTP 200, resposta APPROVED / factual VALIDATED, 739 tokens
de entrada e 599 de saída, total 1338. Nenhuma retentativa ou fallback.
O validador permaneceu intacto. INTENT/RESULT SUCCEEDED e checkpoints sintéticos
foram confirmados, com P5 VERIFIED, reabertura verificada e permit consumido.
Fatos e explicação integral estão em CURRENT_STATE.md. O custo medido e os
tokens de raciocínio não foram informados.

A avaliação qualitativa do agente identificou utilidade pontual para explicar
aportes, crescimento e premissas, com redação ainda técnica. O prompt existente
restringe os fatos e as frases admissíveis, limitando a liberdade linguística
avaliada. O sucesso deste único cenário preserva os limites da evidência.
Nenhuma qualidade geral do modelo ou prontidão operacional foi certificada.
Próximo passo recomendado é a avaliação qualitativa do proprietário dentro de
R4-G / Jornada C. IA pessoal, R4-F, Perfil C, R7 e Portfolio Intelligence
mantêm seus gates. Nenhum mecanismo de produção foi alterado.

## 2026-11-18 — fonte exclusiva do .env para o laboratório Gemini

Por decisão expressa do proprietário, a credencial laboratorial provém
exclusivamente de GEMINI_API_KEY no .env raiz do checkout. A variável Windows
pertence a outro projeto e permanece preservada. Esta decisão substitui a
recusa anterior por divergência entre essas duas fontes, limitada ao laboratório.
As regras globais de configuração da aplicação conservam sua precedência.

gemini_lab_credentials.load_root_gemini_lab_credential faz leitura explícita,
sem interpolação e com recusa de ausência, duplicidade, alias de nome, reparse/
symlink e mudança de identidade/conteúdo. A credencial possui representação
sanitizada e require_current_source permite revalidá-la antes do cliente/dispatch.
configured_lab e catalog_report reutilizam essa fronteira. Caminho alternativo
de dotenv no catálogo é recusado. A seleção permanece independente do cwd.

gemini_lab_child_environment produz uma cópia filtrada de GOOGLE_* e GEMINI_*
para subprocess.run(env=...), sem mutar o ambiente iniciador ou o registro
Windows. O runner manual usou essa cópia e chave explícita em memória. No SDK
2.34.0, fontes GOOGLE_API_KEY, ADC/projeto, flags Vertex/Enterprise e URLs de
ambiente foram consideradas; o adapter existente fixa vertexai=False,
enterprise=False, URL Google, transportes e trust_env=False. Testes sintéticos
demonstram a seleção mesmo com valores ambientais conflitantes.

A confirmação Free Tier/elegibilidade foi vinculada expressamente pelo
proprietário ao projeto da chave do .env. O permit existente incorporou essa
atestação manual específica. O catálogo autenticado comprovou presença do
modelo. O enquadramento gratuito permanece evidência declarada pelo proprietário.

O preflight offline aprovou a composição. Na rodada manual real, um GET e um
POST resultaram em HTTP 503 / PROVIDER_OVERLOADED. Permit consumido, RESULT
FAILED durável e P5 VERIFIED, sem retry, fallback ou alteração do validador.
Nenhuma explicação foi recebida. Evidências em CURRENT_STATE.md. A rodada está
encerrada. Nova geração exige autorização própria. R4-F operacional, Perfil C,
R7 e Portfolio Intelligence mantêm seus gates.

## 2026-11-18 — perfil LIVE específico de A e recusa de credencial ambígua

O proprietário autorizou uma geração real de A sintético, até dois GETs de
catálogo e USD 0.00. Depois confirmou que verificou chave/projeto Free Tier e
elegibilidade gratuita do modelo. A atestação em memória do permit aceita essa
confirmação específica. Sua origem é USER-REPORTED MANUAL CONFIRMATION. A via HTTP
original usa arquivo privado, enquanto o runner isolado utiliza o permit explícito
existente e a credencial de .env pela mesma regra de correspondência de fontes.

GeminiFreeTierLabPermit.for_planning_live_laboratory reaproveita o binding
canônico de A e o journal existente. Exige confirmação específica, chave efetiva,
contexto/consentimento/principal, modelo exato e validade. O grant LIVE e o grant
Mock possuem transporte e confirmação distintos. O grant Mock continua recusado
no caminho LIVE. O consumidor e IsolatedAIRuntime aceitam somente a composição
laboratorial explicitamente vinculada, preservando a recusa de contexto manual
ou operacional. P5 permanece sintética, sem provisionar Perfil C.

GeminiPlanningLiveTransport restringe HTTPS a generativelanguage.googleapis.com,
GET /v1beta/models até duas vezes e um único POST ao modelo 3.5 Flash-Lite.
Sem redirects, proxies de ambiente ou retries. O cliente síncrono do SDK usa
transporte que recusa toda chamada. Antes de delegar o POST, o corpo integral
mais 256 bytes de reserva deve caber em 8192 bytes. Isso reforça o envelope
conservador existente sem chamar countTokens. Saída, raciocínio reportado, total,
prazo e ausência de fallback continuam nos checks anteriores. O validador factual
permaneceu intacto. Contadores representam tentativas delegadas ao transporte,
sem prova de faturamento ou de que um servidor concluiu uma geração.

Um preflight offline único passou com a classe delimitada sobre wire simulado,
P3/P4/P5 e journal reais descartáveis. Resultado aprovado e limites negativos
verificados. Corpo serializado 5189 bytes. Nenhuma chamada remota foi feita por
testes automatizados. O runner manual separado e manifestado previa execução
única, com leitura de credencial somente pelo mecanismo aprovado.

A execução manual parou antes da rede por divergência entre GEMINI_API_KEY do
ambiente e do .env raiz, conforme recusa já implementada em configured_lab.
Zero GETs autenticados e zero POSTs, sem exposição de contexto ou segredo.
As fontes de credencial foram preservadas. A próxima ação é seu alinhamento
privado à chave efetivamente conferida. A gratuidade confirmada pelo proprietário
não foi atribuída arbitrariamente a uma das fontes. R4-F operacional, R7 e
Portfolio Intelligence continuam bloqueados. Nenhuma qualidade de LLM foi medida.

## 2026-11-18 — tentativa LIVE A sem geração por ausência de evidência da conta

A autorização desta rodada abrange somente A sintético, até duas consultas
autenticadas de catálogo e uma geração, com USD 0.00 e sem retry/fallback.
O preflight encontrou credencial configurada e SDK 2.34.0 no runtime isolado,
mas nenhuma indicação de PLANNING_GEMINI_LAB_PRIVATE_FILE. O contrato existente
exige confirmação privada vigente da vinculação da chave ao projeto, modalidade
gratuita, faturamento e elegibilidade do modelo. Essa confirmação não foi inferida
da autorização para executar nem da presença da chave. A execução foi encerrada
com zero GETs autenticados e zero POSTs, sem emissão de permit ou novo contexto.
Evidências atuais pertencem a CURRENT_STATE.md. A composição LIVE não foi ativada.

A documentação pública consultada em 2026-11-18 identifica gemini-3.5-flash-lite
e suporte a saída estruturada. A tabela publica modalidade gratuita e paga.
Essas informações não demonstram acesso ou tier de um projeto autenticado.
[Modelo](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite), [preços](https://aistudio.google.com/docs/pricing).
Os termos de serviços gratuitos permitem melhoria de produtos e revisão humana.
A política de monitoramento informa 55 dias para essa finalidade específica.
O consentimento desta conversa cobre somente os dados fictícios A e não foi usado
para transmitir contexto. [Termos](https://aistudio.google.com/docs/terms), [monitoramento](https://aistudio.google.com/docs/usage-policies).

## 2026-11-18 — R4-G, permit do cenário A vinculado em simulação

O proprietário autorizou vincular o permit laboratorial ao cenário certificado
synthetic-planning-A, sem LIVE. A inspeção distinguiu o permit em memória
GeminiFreeTierLabPermit, que atesta chave/modelo na modalidade anterior, do
journal durável de consumo único GeminiPlanningLab. O guard do adapter impunha
a fixture compacta. O permit anterior não tinha fingerprint do contexto A.

GeminiFreeTierLabPermit.for_planning_simulation acrescenta um perfil sintético
ao mecanismo existente. Recebe o contexto emitido pelo certificador, consentimento
vinculado, principal, MockTransport exato e o journal já provisionado na fixture.
O binding imutável conserva o snapshot canônico, fontes/proveniência, scope,
consentimento, schema, validade, transporte e identidade física do journal.
O SHA-256 usa a serialização canônica existente _json sobre contexto completo
e fontes, incluindo instantes/versionamento. A autoridade financeira continua
no recibo do Engine. O mecanismo de permits não calcula resultado financeiro.

O conteúdo vinculado é o cenário A / forward-projection-explanation-v1, data-base
2026-11-02, 12 meses, 50000.00 BRL iniciais, aporte mensal 1000.00 BRL, retorno
nominal zero e patrimônio final certificado 62000.00 BRL. Fontes são
synthetic.planning.inputs e planning.forward-projection. Uma nova emissão de
recibo exige concessão explícita compatível, inclusive para novos metadados
de proveniência. Apenas o mesmo ID de cenário é insuficiente para autorizar.

O adapter exige esse permit ao vincular o request, nos guards e na preparação,
e revalida o fingerprint imediatamente antes da geração. Provedor gemini,
modelo models/gemini-3.5-flash-lite, finalidade EXPLAIN_CERTIFIED_PLANNING_SCENARIO,
versão/políticas, scope, consentimento, schema, datas e limites são conferidos.
O perfil sintético é recusado por validate/claim do caminho LIVE, inclusive
quando apresentado ao adapter real. O permit LIVE legado conserva seus checks
de conta/chave, fixture, modelos e validade. Não houve ativação de sua modalidade A.

Após INTENT confirmado, P5 verificada, prazo e envelope de entrada verificados,
claim_planning reutiliza GeminiPlanningLab._claim. O UPDATE condicional e commit
SQLite FULL existentes consomem uma única autorização. Um novo objeto de permit
com o mesmo journal continua consumido. A identidade dev/inode e caminho são
conferidos para recusar substituição do journal. Resposta perdida, validação ou
RESULT falhos não devolvem a autorização. Falha anterior ao dispatch em auditoria
ou P5 mantém zero geração. Nenhum reset ou retry automático foi introduzido.

Os tetos de 8192/2048/10240 tokens são fiscalizados por permit, guards e validação
de uso reportado. O envelope de entrada continua conservador em bytes. Timeout
SDK de 20 segundos, deadline de aplicação de até 30 segundos dentro da validade,
uma tentativa e ausência de fallback preservam os mecanismos existentes.
Métricas de tokens são simuladas, sem medição de faturamento. O permit limita
geração, sem constituir contador de paginação do catálogo.

23 casos distintos passaram em seleções direcionadas, nove de permit e 14
regressões afetadas de Gemini, consumidor e Fake. As duas falhas iniciais dos
testes novos eram construções de entradas que o DTO já recusava antes do permit.
As expectativas foram ajustadas preservando a recusa antecipada de consentimento
negado e permitindo exercitar o binding com alterações estruturalmente válidas.
O dry-run publicou uma paráfrase APPROVED / factual VALIDATED, com INTENT/RESULT,
HMAC, P5 VERIFIED e reabertura. Modelo alterado foi recusado sem segunda geração.
Também foram recusados dados/fontes/fingerprint alterados, outra identidade,
finalidade, modelo/provedor, limites, validade, permit ausente/inválido, corrupção
após binding, reutilização, consumo concorrente e substituição do journal.
Todos os runs reportaram zero tentativas externas inesperadas.

Foi reutilizada a venv isolada anterior, Python 3.14.0, SQLite 3.54.1 e SDK 2.34.0.
O perfil exige backend confiável e permanece sintético. Linux e resistência a
processos hostis da mesma identidade não foram comprovados. Perfil C operacional
continua pendente. R4-G inteira, R4-F operacional, R7 e 10.5-B mantêm seus gates.

A decisão seguinte no mesmo R4-G / Jornada C é autorizar ou recusar uma geração
LIVE sintética. Essa autorização precisa abranger a emissão/ativação do perfil
LIVE vinculado a A, modelo e elegibilidade confirmados, custo, contexto, limites,
consentimento e política de dados. O permit sintético desta tarefa permanece
intransferível para LIVE. Nenhuma chave, chamada ou autorização operacional foi
criada. Essa decisão não exige outra sequência de infraestrutura P5.

## 2026-11-18 — R4-G, reconciliação certificada exclusivamente simulada

O proprietário autorizou reconciliar TSK-R6-AI-PLANNING-01, o adapter Gemini
R4-E/R6-AI-PLANNING-03 e a composição P5 para uma explicação sintética offline.
O cenário synthetic-planning-A conserva o recibo emitido pelo Engine, contrato
forward-projection-explanation-v1, data-base 2026-11-02, 12 meses, BRL, patrimônio
inicial 50000.00, aporte 1000.00, retorno nominal 0.00 e resultado 62000.00.
Fontes permanecem synthetic.planning.inputs e planning.forward-projection.

### Composição e fronteira de simulação

GeminiAIProvider.for_planning_simulation recebe exatamente httpx.MockTransport,
usa credencial fictícia fixa, timeout de 20 segundos e candidato configurado
models/gemini-3.5-flash-lite. Não recebe chave ou permit operacional. O adapter
verifica identidade do transporte, clientes HTTP síncrono/assíncrono efetivamente
usados pelo SDK e ausência de mounts alternativos. Troca desses objetos recusa
a operação. Essas verificações usam o SDK google-genai==2.34.0 fixado.

ExplainCertifiedPlanningScenario conserva o recibo opaco, autenticação e consentimento
vinculado a principal/finalidade/classificação/prazo. Somente a factory offline é
admitida como alternativa ao Fake. Ela exige P5 e REMOTE_ONLY explicitamente,
com consentimento sintético. INTERNAL é admitido apenas depois da confirmação
de natureza SYNTHETIC_CONDITIONAL_SCENARIO, versão e fontes certificadas.
Contextos manuais conservam FINANCIAL e sua recusa remota. O cenário completo,
schema, scope, fontes, políticas e request imutável são vinculados pelo adapter
antes dos guards. A política remota usa validate_dispatch_request nessa instância.

O runtime aceita essa composição P5 apenas com a classe Gemini exata e transporte
verificado. INTENT durável e P5 verificada precedem o SDK. A validação factual
vinculada no adapter é obrigatória, além do callback existente da aplicação.
RESULT durável precede a publicação. P3/P4/P5, HMAC, Ed25519, reserva de capacidade,
transações, checkpoints e tratamento de INTENT inconclusivo permanecem existentes.
Não há outro orquestrador, endpoint, UI, tabela ou mecanismo de recuperação.

### Fatos e linguagem controlada

PlanningExplanationFactualValidator compara snapshot, escala Decimal, datas,
premissas, moeda e fontes exatamente com o recibo. O resumo aceita uma linguagem
finita derivada desses fatos, com construções alternativas, BRL/R$, milhares
exatos e um ano quando o horizonte é 12 meses. Não existe slot de prosa livre.
Financial meaning permanece certificado, e premissas/limitações obrigatórias
admitem permutação sem remoção, duplicação ou novos itens. Assim a estrutura
sozinha não aprova texto contraditório. Qualquer afirmação fora da linguagem
admitida é recusada, inclusive informação plausível que não esteja certificada.
O schema público foi preservado. A representação padrão do Fake também permanece.

O adapter recebe esse contexto estruturado vinculado, sem depender dos valores
da fixture de 120 meses. A fixture compacta e sua autorização LIVE anterior
conservam suas restrições próprias. A nova factory não pode usar transporte real.

### Limites e demonstração

Esta composição usa 8192/2048/10240 tokens de entrada/saída/total, deadline de
aplicação de 30 segundos e timeout SDK de 20 segundos. Mantém uma tentativa por
modelo e candidato único com structured output, sem retry ou fallback. O limite
de entrada usa envelope conservador em bytes, sem certificação de tokenizer.
Consumo reportado pelo SDK é simulado e não representa faturamento real.

As três redações solicitadas têm teste de integração, acompanhadas dos demais
fatos, fontes e limitações. Exemplo de saída aprovada

> O patrimônio projetado alcança R$ 62 mil ao final de 12 meses.

O resultado é APPROVED / factual VALIDATED, com INTENT/RESULT confirmados e P5
VERIFIED. A redação que afirma R$ 63.000,00, mantendo fatos estruturados corretos,
é recusada com OUTPUT_SOURCE_INVALID e RESULT FAILED. Nada é publicado.
Limitações obrigatórias continuam informando projeção condicionada e ausência
de garantia/recomendação. Qualidade de LLM real permanece sem avaliação.

Foram aprovados 132 casos distintos em seleções direcionadas, incluindo 37 novos
de integração, 43 Gemini anteriores, 36 Planning/Fake, 15 de prontidão e um
dry-run Fake/P5 anterior. A fixture antiga de Planning/Fake foi corrigida para
provisionar DACL somente nos diretórios temporários próprios. Compilação passou,
assim como diff --check, e não houve tentativa externa inesperada. Ruff/mypy
estavam indisponíveis. Evidências e limpeza são registradas em CURRENT_STATE.md.

A execução LIVE do cenário A continua indisponível nessa composição. O próximo
recorte pertence ao mesmo R4-G e exige autorização específica para vincular A
ao permit laboratorial LIVE existente, com modelo, conta/elegibilidade, dados,
quantidade de requisições, tokens, custo, prazo e política de uso aprovados.
O guard real continua limitado à fixture compacta anterior. Isso não exige nova
infraestrutura P5 nem autoriza operação com dados pessoais. Perfil C operacional,
R4-F, R7 e Portfolio Intelligence conservam seus gates.

## 2026-11-17 — preparação offline R4-G e alvo contratual P5

O Perfil C foi aprovado como arquitetura-alvo para futura IA com dados pessoais,
conforme adendo ADR-030 e SECURITY_AND_GOVERNANCE.md. ReferencePort permanece
abstrato. Custódia, persistência atual e transporte operacional continuam pendentes.
A autorização deste incremento abrange somente preparação sintética Gemini.

### Evidência e fronteiras atuais

O cenário certificado existente synthetic-planning-A usa
forward-projection-explanation-v1, data-base 2026-11-02, BRL, 12 meses,
patrimônio inicial 50000.00, aporte mensal 1000.00 e retorno nominal 0%.
O Engine produz 62000.00. Fontes autorizadas são synthetic.planning.inputs e
planning.forward-projection. O dry-run Fake/P5 existente foi reexecutado e aprovado.
A explicação informa patrimônio inicial/final, aporte, horizonte, premissas,
fontes e projeção condicionada, sem recalcular. INTENT e RESULT confirmados,
HMAC, reabertura e referência sintética precedem a publicação APPROVED.

test_gemini_pilot_readiness.py acrescenta 15 casos. O adapter Gemini real usa
httpx.MockTransport com catálogo/resposta controlados. Essa prova aprova apenas
a fixture compacta anterior, 120 meses/170000.00 BRL, com INTENT/RESULT no sink
laboratorial anterior. O contrato desse laboratório não compõe P5.

Três incompatibilidades mantêm a preparação parcial. O consumidor certificado
e o runtime com P5 são Fake-only. O guard Gemini valida exclusivamente tarefa,
contexto, fontes, schema e resposta da fixture compacta antiga. O validador de
Planning compara a representação inteira, incluindo prosa, e recusa uma
paráfrase financeiramente fiel. Uma resposta autêntica de LLM para A não está
integrada ao percurso certificado/P5. Nenhum guard foi flexibilizado.

### Ambiente reproduzível e resultados

requirements.txt declara google-genai==2.34.0. Foi instalada essa versão numa
venv exclusiva, Python 3.14.0 / SQLite 3.54.1, sem alterar o runtime principal.
Dependências diretas de teste são pytest 9.0.3, pytest-asyncio 1.4.0, httpx 0.28.1,
pydantic 2.13.4, pydantic-settings 2.14.2, python-dateutil 2.8.2, aiosqlite 0.22.1,
SQLAlchemy 2.0.44 e cryptography 50.0.2, necessária ao P5 e igual ao runtime
aprovado. pip check e importação do SDK passaram. Não houve instalação global.

A raiz TEMP/finanalytics-r4g-gemini-9020138eb3344ccf998eb0f93959a3e1 foi criada
exclusivamente para esta execução. owner.json identifica finalidade/raiz/nonce.
venv, run.py e requirements-lock.txt permanecem para repetição offline.
SHA-256 do lock F8D80FD5E32C3337FB9B737674ACF7F2995FA35B7DB610313AD81F1B46D90970.
O runner registra cada raiz descartável com descriptor, caminho e hash do marcador,
antes dos testes. As duas raízes foram verificadas e removidas após fechar handles
e processos. cleanup-receipt.json conserva os caminhos exatos removidos.
readiness.json registra identidade física da raiz SDK, versões e baseline.

Com PYTHONPATH restrito ao checkout e tests/unit, o comando via venv é
`python -B run.py <raiz-do-manifesto> -p gemini_mock_isolation -p no:cacheprovider
tests/unit/test_gemini_provider.py tests/unit/test_gemini_pilot_readiness.py
tests/unit/test_planning_explanation_preservation.py::test_certified_explanation_has_confirmed_audit_and_independent_checkpoints`.
Executar da raiz do repositório, usando os caminhos absolutos da venv e runner
conservados. O plugin antecede conftest e bloqueia transportes externos inesperados.
Fixtures nativas requerem o contexto Windows aprovado para sua custódia temporária.

A primeira seleção teve 57 aprovações e dois erros de setup. O parâmetro boundary
colidia com a fixture existente. Após renomeá-lo guard_boundary, os dois casos
parametrizados de test_target_composition_keeps_its_fake_only_guard passaram.
São 59 casos distintos validados, 43 Gemini existentes, 15 novos e um dry-run
Fake/P5 existente. Ambos os runs reportaram zero tentativas de rede inesperadas.
Compilação Python e git diff --check passaram. Ruff/mypy indisponíveis, sem
instalação de ferramentas. Esses resultados não certificam um modelo remoto.

### Candidato único e política pública verificada

Candidato models/gemini-3.5-flash-lite, já previsto no laboratório. A documentação
pública consultada em 2026-11-17 identifica gemini-3.5-flash-lite com saída de
texto estruturada. O SDK 2.34.0 aceitou esse identificador no transporte simulado.
Catálogo remoto, disponibilidade na conta/projeto, quota e versão efetiva do
serviço continuam sem consulta autenticada. [Modelo oficial](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite).

A tabela pública Standard apresenta Free Tier gratuito e Paid Tier de USD 0.30
por milhão de tokens de entrada e USD 2.50 por milhão de saída, incluindo thinking.
Essa tabela não comprova elegibilidade da conta nem autoriza cobrança.
[Preços oficiais](https://aistudio.google.com/docs/pricing).

Os termos de serviços gratuitos permitem uso de conteúdo/respostas para melhoria
de produtos e revisão humana. O laboratório futuro transmitiria somente dados
fictícios. A política de monitoramento informa retenção de 55 dias para abuso.
Esse prazo tem finalidade específica e não estabelece prazo universal de remoção
de todas as utilizações dos dados. Condições devem ser revalidadas antes da rodada.
[Termos oficiais](https://aistudio.google.com/docs/terms), [monitoramento de abuso](https://aistudio.google.com/docs/usage-policies).

### Proposta de rodada posterior, pendente de aprovação e reconciliação

- Um único generateContent para models/gemini-3.5-flash-lite, sem fallback.
- Tetos propostos de 8192 tokens de entrada, 2048 de saída e 10240 agregados.
  Saída inclui o orçamento de thinking quando aplicável. Os atuais tetos compactos
  4096/512/4608 e envelope de contexto precisam de reconciliação prévia para A.
- Custo máximo USD 0.00, condicionado à elegibilidade gratuita verificada pelo
  mecanismo de autorização existente. Não há autorização de conta paga.
- Uma tentativa, timeout SDK de 20 segundos e deadline de aplicação de 30 segundos.
  Interromper por timeout, quota, autenticação, falha de guard/auditoria/preservação,
  resposta inválida ou incompatibilidade factual. Nenhuma retentativa automática.
- Proposta de até dois GETs de catálogo e um POST de geração, três requisições
  HTTP no total. O discovery atual limita entradas, sem teto equivalente de HTTP.
  Esse limite precisa ser efetivamente imposto antes de qualquer autorização LIVE.
- Enviar somente snapshot certificado de A, premissas, fontes, data, instruções
  read-only e schema aprovado. Nenhuma chave HMAC, referência privada, credencial,
  dado pessoal, banco, histórico de auditoria, ferramenta, arquivo ou busca integra
  o contexto. A credencial futura fica exclusivamente no mecanismo privado.

Esses valores são uma proposta, ainda sem enforce completo ou permissão de uso.
A confirmação de preço/política, modelo exato e elegibilidade ocorrerá antes da
decisão de execução. O estado atual não permite submeter A pelo adapter Gemini.

### Ficha de avaliação e próximo recorte

Critérios obrigatórios são contrato válido, valores/escala/moeda/horizonte/base
e premissas certificados, fontes autorizadas, limitações e guards/auditoria.
Os testes recusam valor, moeda, horizonte, taxa e base alterados, garantia de
resultado, recomendação de compra, fonte ausente e campo fora do schema.
Uma instrução maliciosa no rótulo não autorizado da fonte não entrou no snapshot
certificado. Isso cobre essa fronteira específica de minimização.

Clareza e utilidade dependem de avaliação humana de resposta real futura.
O objetivo é aceitar explicações fiéis com redações diversas. O contrato atual
rejeita essas paráfrases e precisa ser reconciliado, mantendo rejeição de fatos
inventados e recomendações. Nenhuma qualidade linguística Gemini foi medida.

Próximo recorte mínimo é integrar somente A ao adapter existente em transporte
simulado, reconciliar a elegibilidade dessa simulação com consumidor/P5 e a
validação factual de prosa, com orçamento verificável. A implementação depende
de autorização própria. Não requer nova infraestrutura P5. R4-G permanece
PREPARAÇÃO PARCIAL, R4-F operacional/R7/Portfolio Intelligence bloqueados.

## 2026-11-17 — proposta do perfil mínimo de confiança P5

O modelo de ameaça e a aceitação de risco são de SECURITY_AND_GOVERNANCE.md.
A recomendação abaixo conserva R4-F e O1–O5 sem liberação operacional.

- Perfil A, laboratório Fake sintético, é o perfil já comprovado. Chaves, raízes
  e autoridade são descartáveis. Comprova composição, fidelidade e recusa diante
  de falhas sob a fronteira de confiança declarada. Não comprova qualidade de LLM.
- Perfil B, operação pessoal de proteção limitada, é uma proposta sem serviço
  dedicado. Pode reutilizar auditoria durável, HMAC, checkpoints, backup e recusa.
  A garantia de continuidade depende de conservar sua âncora. A mesma identidade
  pode alcançar todos os artefatos e comprometer a referência. B não está aprovado.
- Perfil C, autoridade sob custódia independente do writer, é o alvo mínimo
  recomendado para operação pessoal mantendo a garantia P5 vigente. Separa chave
  de assinatura, referência monotônica e poder de reinicialização da aplicação.
  Tem custo adicional de custódia, persistência e canal confiável. O mecanismo
  permanece substituível por plataforma e não foi implementado operacionalmente.

### Contrato de referência confiável existente

Autenticidade vem de Ed25519 com chave pública fixada por uma raiz de confiança
externa ao documento recebido. Integridade vem da assinatura, HMAC da cadeia e
comparação com posição, identidade do armazenamento e chain_mac. Continuidade
exige o mesmo store_id/chain_id e avanço de exatamente uma posição, na mesma
época assinada, via prepare/complete. Autenticidade não demonstra atualidade.

Atualidade depende de consultar a autoridade atual por um canal confiável e de
preservar seu high-water mark. ReferenceAnchor registra inventário autenticado,
checkpoint e PREPARED sob custódia do owner. A fixture mantém essa âncora fora
do writer enquanto a autoridade vive. A reabertura exige a âncora exata; diretório
não vazio sem âncora, inventário divergente ou PREPARED perdido são recusados.
Uma âncora antiga e arquivos antigos todos substituídos de modo consistente
perdem essa garantia. O contrato não descobre a referência mais recente do nada.
ReferencePort define operações, mas não autentica sozinho um transporte operacional.
Persistência/canal/atualidade confiáveis após reinício continuam pendentes de O1–O5.

bootstrap é inicialização explícita do owner e está fora de ReferencePort.
Ausência de referência, chave ou estado atual verificável mantém a contenção.
Ela não autoriza bootstrap automático, reparação, aceitação do último arquivo
encontrado ou reexecução de um dispatch. Commit SQLite e checkpoint não são uma
transação atômica. PREPARED ou divergência inconclusiva mantém INCOMPLETE/recusa.
Uma assinatura válida antiga diante do banco atual foi agora exercitada, produzindo
INCOMPLETE e zero dispatch adicional. Banco antigo diante da referência atual
continua ROLLBACK_DETECTED. CHECKPOINT_INVALID/DIVERGED/REFERENCE_UNAVAILABLE e
demais estados não VERIFIED impedem a evidência exigida antes do dispatch.

### Caminho curto para avaliar um modelo real sem dados pessoais

Existe laboratório próprio em gemini_synthetic_demo.py/planning_gemini_lab.py,
contratado por R4-E e R6-AI-PLANNING-03, dentro da avaliação R4-G / Jornada C.
laboratory_runtime usa o sink durável privado anterior, guards e fixture fixa
sintética. Seu contrato não compõe P5. A composição atual de Planning com P5
recusa providers reais e o caso de uso certificado permanece Fake-only.
Portanto a avaliação laboratorial deve reutilizar sua superfície já delimitada,
preservando integralmente o bloqueio operacional do consumidor P5.

Próxima proposta é uma rodada pequena de avaliação de fidelidade, clareza e
latência de um modelo nessa fixture, mediante autorização própria de provider,
modelo e orçamento de chamadas/tokens/custo/prazo. Permanecem obrigatórios
configuração privada/custódia, condição de conta/projeto/cobrança exigida pelo
permit existente, consentimento explícito, auditoria INTENT/RESULT e ausência
de retry/fallback não autorizado. Estado/catálogo/elegibilidade são revalidados
antes de uma futura rodada. Aprovações ou permits anteriores não são reutilizados.
Esta tarefa não consultou credenciais, conta ou catálogo e não executou LIVE.
Uma prova laboratorial não libera dados pessoais nem substitui as decisões de C.
O requirements.txt declara google-genai==2.34.0. Metadados e localização de módulo
confirmaram que esse SDK está ausente no runtime aprovado nesta inspeção. Uma
futura rodada Gemini precisa preparar o ambiente laboratorial compatível sob
autorização própria, preferencialmente descartável, preservando o runtime atual.
Nenhuma dependência foi instalada nesta tarefa.

## 2026-11-17 — R4-F / Jornada C, explicação Planning com P5 sintética

O proprietário autorizou validar uma única explicação read-only sintética. A
inspeção confirmou as dez etapas existentes, recepção de recibo certificado,
preparação do contexto, guards, seleção Fake, INTENT, geração, RESULT, associação
de fontes, retorno e recusa diante de falhas. Elas já estavam implementadas e
testadas no consumidor de explicação. A integração desse consumidor ao perfil
P3/P4/P5 ainda carecia de teste suficiente. Esse foi o único acréscimo realizado.

test_planning_explanation_preservation.py compõe os objetos existentes, sem alterar
código de produção. Reutiliza PlanningScenarioCertification, o caso de uso
ExplainCertifiedPlanningScenario, representação fechada, validator factual,
IsolatedAIRuntime, Fake, SQLiteDemoAuditSink e as fixtures P3/P4/P5. O recibo opaco
é emitido após a chamada ao Engine. Ele é uma fronteira interna do backend,
conforme o contrato TSK-R6-AI-PLANNING-01 abaixo, sem certificação por JSON recebido.

O perfil escolhido exige P5. ReferenceProcess mantém a autoridade sintética em
outro processo e diretório, com chave Ed25519 efêmera e chave pública fixada no
AuditPreservation. ReferencePort, cache de checkpoints, PREPARED e confirmação
externa são exercitados de verdade. INTENT e RESULT ficam em posições 1 e 2,
confirmadas e verificadas antes do dispatch e da resposta, respectivamente.
O mesmo SID Windows limita a independência dessa fixture. O estado monotônico
confiável é mantido pela autoridade de teste viva. Custódia, transporte e referência
operacionais continuam sujeitos a decisões próprias. O1–O5 não foram aprovadas.

### Exemplo inteiramente fictício, produzido pela composição

Entrada synthetic-planning-A, cálculo forward-projection-explanation-v1 sob
ADR-020, data-base 2026-11-02. Patrimônio declarado 50000.00 BRL, aporte mensal
1000.00 BRL no fim do mês, retorno efetivo anual nominal 0.00 e horizonte 12 meses.
O Engine confirmou patrimônio final 62000.00 BRL, aportes 12000.00 BRL, crescimento
0.00 BRL e último período 2027-11-30. O teste impede nova chamada ao Engine durante
a explicação e verifica a preservação do snapshot original.

Provider synthetic.local, modelo synthetic-model, finalidade
EXPLAIN_CERTIFIED_PLANNING_SCENARIO, LOCAL_ONLY, zero ferramentas, consentimento
remoto negado, guards de identidade/finalidade/privacidade/capacidade/prazo e
auditoria obrigatórios. Status APPROVED / factual VALIDATED / P5 VERIFIED.

Saída fechada efetivamente demonstrada

> No cenário hipotético, o patrimônio inicial de 50000.00 BRL corresponde à projeção final de 62000.00 BRL no horizonte de 12 meses.

Fontes synthetic.planning.inputs, como premissas sintéticas, e
planning.forward-projection, como resultado DERIVED. A resposta identifica a
base nominal, referência temporal, aportes e condições. Limitações presentes

> Projeção condicionada às premissas; não garante resultado futuro.
> Não inclui recomendação de compra ou venda nem conversão monetária.

O teste imprime o exemplo verificável, sem chaves ou credenciais. A auditoria
conserva apenas os metadados R4-C e passa verificação de ausência de valores,
texto explicativo ou identidade pessoal no SQLite. Fake apenas reproduz a
representação autorizada. Essa evidência não certifica qualidade de LLM real.
Testes e limpeza estão em CURRENT_STATE.md. IA operacional permanece bloqueada.

## 2026-11-17 — perfil mínimo proposto e fronteira P4 portável

O incremento autorizado pertence a R4-F / Jornada C. O perfil de composição
proposto considera uma instalação pessoal, um usuário autenticado, execução
local no backend/frontend existentes e armazenamento persistente controlado.
Contexto financeiro governado e Engines determinísticos continuam autoridades.
A LLM recebe contexto mínimo e interpreta capacidades permitidas. Provedores
externos dependem de consentimento e política próprios. Auditoria durável,
custódia, capacidade, preservação e recuperação conservadora são gates obrigatórios.
Este perfil conserva o bloqueio operacional. Não aprova O1–O5 nem oferece, sob
uma única identidade, a independência exigida para a referência confiável P5.

audit_capacity.py agora avalia StorageObservation imutável com assess e a admissão
existente. A observação contém somente instante UTC, extensão lógica, tamanhos
de banco/journal, alocação física, espaço disponível e unidade de alocação.
Campos inconclusivos/negativos/inválidos são recusados. Limite de 1 GiB, alerta
de 80%, estados, 24 meses civis e envelope/reserva INTENT/RESULT foram preservados.
Essa avaliação pura não importa APIs Windows nem consulta armazenamento.

windows_audit_capacity.py concentra a coleta nativa anteriormente no mesmo módulo,
sob lease, handles e mutex P3 existentes. measure permanece como entrada compatível,
com importação tardia do observador Windows e avaliação da observação tipada.
Falhas ou ausência de observador continuam virando UNAVAILABLE/RequiredAuditError
no sink e bloqueiam dispatch. A observação descreve fatos, sem conceder custódia
ou autorização. O adaptador conserva todas as verificações nativas anteriores.

AIAuditSink e ReferencePort permanecem intactos. Não foi criada infraestrutura
genérica de adapters ou uma implementação Linux operacional. P3, evidências,
backup e custódia P5 ainda têm dependências Windows. A avaliação foi comprovada
com observações sintéticas e importações nativas/I/O proibidos, dentro do Windows.
Execução real em Linux/contêiner exige implementação e validação próprias.
Docker permanece em 10.11. Evidências e limites em CURRENT_STATE.md.

## 2026-11-16 — escopo operacional e portabilidade reconciliados

R4-C permanece encerrada em seu escopo original. F1 e P1–P5 pertencem a R4-F
e detalham, por autorizações sucessivas, custódia, armazenamento, capacidade e
preservação. A validação isolada conserva o bloqueio operacional registrado em
CURRENT_STATE.md. A sequência não estabelece Windows como arquitetura do produto.

O1–O5 são propostas sem aprovação operacional. Serviço Windows dedicado,
ProgramData, named pipe, DPAPI, novos orçamentos e frequências de backup não
constituem requisitos adotados. A escolha depende de modelo de ameaça e contrato
de implantação, considerando uso mono-usuário local e portabilidade Windows/Linux.
Uma identidade adicional protege contra parte da manipulação pelo SID da aplicação.
essa garantia adicional continua sujeita a decisão específica.

Contratos de eventos/recibos e AIAuditSink são portáveis. ReferencePort separa
semanticamente a autoridade, mas a fixture usa pipes de processos confiáveis.
audit_configuration mantém um ramo POSIX de leitura privada. P3 usa NTFS/handles
e mutex Windows. P4 mistura política pura e medição nativa. P5 depende concretamente
de DisposableEvidenceDirectory/DisposableAuditStorage, hash por handle Windows e
SQLiteDemoAuditSink. Persistência de evidências, custódia e medição ainda não têm
ports completos. O perfil P3/P4/P5 não está validado em Linux ou contêiner.

O menor trabalho futuro de portabilidade é separar política/verificação das
operações de custódia, lease/lock, medição, evidências e snapshot, reutilizando
AIAuditSink e ReferencePort. Mantêm-se P1/P2 no backend Windows e a restrição
descartável atual. Uma implementação Linux exigirá garantias próprias verificadas.
Essa extração não foi autorizada nem executada nesta revisão documental.

P5 sintética permite continuar desenvolvimento e testes isolados. Antes de IA
operacional permanecem obrigatórios autorização/finalidade, política de provedor,
auditoria durável, custódia, capacidade, preservação/reabertura e falha fechada.
Garantias de rollback dependem da referência confiável declarada. Docker ou uso
mono-usuário não eliminam esses gates. Sua operacionalização não exige aprovar
automaticamente as opções Windows de O1–O5. Funcionalidades determinísticas
possuem dependências próprias, conforme a fila única em IMPLEMENTATION_ROADMAP.md.

## R4-F / P5 — preservação, backup e recuperação isolados — 2026-11-16

O proprietário autorizou P5 somente com arquivos, identidades, chaves e runtime
Fake sintéticos. A composição explícita preservation= exige P3 e configuração V2
P4. Os protótipos anteriores conservam seu escopo. P5 não fornece autorização de
provisionamento ou execução operacional. Certificados financeiros, ledger e
Engines permanecem fora deste incremento.

### Checkpoints e referência independente

Formato P5 V1 vincula store_id, chain_id da gênese HMAC, sequência, MAC da ponta,
key_id HMAC, epoch da autoridade, certificado anterior, instante UTC e fingerprint
da chave pública de verificação. Ed25519 autentica envelopes com domínio P5,
formato e finalidade assinados. A biblioteca cryptography já integra a dependência
JWT do projeto. Checkpoints e manifestos contêm metadados fechados e referências
de chaves. Material privado, prompts, respostas e contexto financeiro ficam
excluídos. O manifesto tem allowlist antes da assinatura.

Os domínios são banco ativo, cache de checkpoints, backup/manifestos e autoridade
de referência. As chaves HMAC ficam na custódia P1/P2 existente. O signer da
autoridade usa material próprio, separado do banco. AuditPreservation recebe uma
ReferencePort confiável e sua chave pública fixada fora do arquivo examinado.
A port deve fornecer estado atual autenticado e fresco. O canal sintético fica
inutilizável após resposta incerta, sem reutilização de mensagens pendentes.
Assinatura de um
checkpoint antigo isolado não comprova atualidade.

A autoridade descartável mantém um high-water mark em memória, grava evidências
exclusivas com fsync e permite apenas avanço por compare-and-set do checkpoint
esperado. A âncora do proprietário autentica o inventário de arquivos, chave de
verificação, checkpoint atual e transição pendente. Reabertura exige essa âncora
confiável atual. Arquivos divergentes, âncora incompatível ou diretório anterior
sem âncora recusam inicialização. Não há descoberta automática de uma nova ponta.

Os testes usam uma autoridade em processo separado. O writer recebe um pipe
restrito, chave pública e certificados. Bootstrap, âncora do proprietário e chave
privada ficam fora dessa port. Alterar banco/cache ou os próprios arquivos da
referência não reduz o high-water mark vivo. Esse arranjo demonstra separação
lógica de autoridade, sob a confiança declarada no processo e no canal de teste.
Todos os processos usam o mesmo SID Windows. Resistência contra administrador,
processo hostil do mesmo SID e substituição conjunta de banco, autoridade,
âncora e chaves está fora da garantia. Custódia e transporte operacionais da
referência independente continuam sujeitos a decisão e implantação futuras.

### Transição entre SQLite e referência

1. Bootstrap do proprietário ocorre explicitamente sobre a cadeia vazia
   verificada. A referência e o cache inicial são estabelecidos antes do binding.
2. Sob o mutex P3, HMAC, P4 e continuidade são verificados. Novo INTENT é recusado
   enquanto houver INTENT sem RESULT. RESULT conserva a vinculação contratual.
3. A autoridade persiste PREPARED, vinculado à ponta anterior e à ponta proposta,
   antes da mutação SQLite. Outra transição é recusada enquanto essa estiver aberta.
4. O sink executa o append e commit existentes, confirma o evento em conexão
   fresca, e somente então solicita confirmação à autoridade.
5. A autoridade persiste o checkpoint confirmado. O cache recebe uma nova cópia
   exclusiva com fsync. A verificação completa precede a entrega do recibo durável.

O protocolo preserva a ausência de atomicidade distribuída. Falha antes do commit,
resposta perdida, preparo persistido, commit sem checkpoint ou cache incompleto
mantêm contenção. A verificação não avança, reduz ou repara a referência.
Um journal preexistente na composição P5 é recusado antes de abrir SQLite,
preservando-o para diagnóstico sem recuperação automática.

Estados são VERIFIED, ROLLBACK_DETECTED, DIVERGED, CHECKPOINT_INVALID,
REFERENCE_UNAVAILABLE, INCOMPLETE e RECOVERY_REQUIRED. Comparação com prefixos
HMAC verificados detecta histórico menor e forks válidos incompatíveis. Uma
cadeia adiante da referência fica INCOMPLETE. chain_snapshot e inspect oferecem
evidência HMAC para diagnóstico. Continuidade P5 depende da referência/cache e
da verificação específica. INTENT pendente conserva incerteza de efeitos externos.
O runtime revalida P5 antes do Fake e mantém proibição de provedores reais nessa
composição. Não há replay ou criação automática de RESULT de recuperação.

### Backup consistente e recuperação em cópia

Connection.backup opera sobre transação de leitura estável, mantendo mutex/handles
P3 da origem e destino. O destino é novo e exclusivo. Schema fechado,
integrity_check SQLite e cadeia HMAC são verificados antes/depois da cópia.
Falhas BUSY/LOCKED recusam o backup. DELETE, synchronous FULL e flush do arquivo
são preservados. SHA-256 é calculado por leitura em chunks do handle validado.
[API de backup Python](https://docs.python.org/3.14/library/sqlite3.html#sqlite3.Connection.backup)

Manifesto assinado vincula ID do backup, ponto da origem, hash/tamanho do arquivo,
checkpoint correspondente, IDs de chaves chain/scope, UTC e estado de validação.
O verificador confere arquivo, schema, HMAC, manifesto e histórico conhecido da
autoridade. Backup antigo íntegro é preservável, com RECOVERY_REQUIRED diante
da ponta atual. Divergência, chave histórica ausente ou manifesto inválido recusam
o candidato. Um backup atual com INTENT pendente mantém INCOMPLETE.
Backup com journal remanescente também é recusado antes de abrir SQLite.

simulate_restore cria apenas uma cópia nova, sem alterar origem ou evidências.
O retorno mantém RECOVERY_REQUIRED e não carrega autorização de runtime. O binding
P5 existente fica preso à identidade do diretório ativo e recusa promover a nova
raiz. Reconciliação de efeitos externos e aprovação de promoção são decisões
específicas futuras. Recuperar bytes SQLite não resolve INTENT sem RESULT.

O limite P4 de 1 GiB continua exclusivo do sink. Checkpoints, manifestos e backups
usam domínios separados, sem nova quota operacional. Cada escrita confere espaço
atual. O plano de cópia exige margem de duas extensões lógicas do banco e 4 MiB,
com recusa quando a disponibilidade não for verificável. Novos orçamentos,
armazenamento independente durável, retenção desses artefatos e custódia das
chaves de assinatura precisam de aprovação operacional.

### Limites e gates

Fsync, SQLite e a referência confiável são pressupostos de durabilidade. Não
foi provada resistência a perda física de energia ou comprometimento do host.
Sem âncora independente atual e verificável, continuidade permanece bloqueada.
P4 conserva 24 meses civis e preservação de dados/chaves. Arquivamento e descarte
verificável ainda exigem autorização própria, sem purge, truncamento ou destruição
de chaves neste incremento. P5 está validada em isolamento. R4-F operacional,
provisionamento real, dispatch LIVE, R7 e Portfolio Intelligence mantêm seus gates.

## R4-F / P4 — retenção e admissão de escritas — 2026-11-16

O proprietário aprovou retenção-alvo de 24 meses civis, capacidade de
1.073.741.824 bytes e alerta de 80%, com validação exclusivamente descartável.
O carregador privado aceita uma configuração V2 com os campos de chaveamento V1
e retention_months=24, capacity_bytes=1073741824, warning_percent=80. V2 substitui
retention_days por esses campos e exige composição P3 explícita. V1 conserva
seu formato, retention_days e escopo anterior. Uma configuração V1 não adquire
garantias P4 automaticamente. O caminho operacional continua inadmissível.

### Retenção e preservação

Os 24 meses são adicionados ao completed_at UTC de cada evento, conservando hora
e minutos. Dia inexistente no mês de destino é limitado ao último dia desse mês.
Após o aniversário, o diagnóstico sinaliza revisão. No instante exato do
aniversário o evento ainda não ultrapassou o prazo. Não há conversão em dias.
retention_diagnostic retorna apenas contagens e política, depois da verificação
HMAC. Idade não invalida leitura, remove eventos ou altera as chaves históricas.
ACTIVE, VERIFY_ONLY e REVOKED conservam a semântica anterior. Arquivamento,
descarte, backups e recuperação continuam subordinados a P5.

### Medição e estados

audit_capacity.py mede, sob handles e mutex P3, page_count vezes page_size,
EOF do banco e journal, AllocationSize nativo NTFS e espaço disponível para
o processo por GetDiskFreeSpaceExW. Geometria de alocação é verificada por
GetDiskFreeSpaceW. A ocupação considera o maior entre bytes de arquivos,
alocação observada e extensão lógica com journal. Chaves ficam fora do orçamento.
Freelist não é descontada como espaço livre do volume.

NORMAL indica ocupação abaixo do alerta no contexto medido. WARNING identifica
ocupação de pelo menos 80% sem bloqueio desse contexto. Comparações usam bytes
inteiros e multiplicação cruzada. BLOCKED indica insuficiência para a reserva
requerida, limite atingido ou volume sem espaço. UNAVAILABLE indica medição,
custódia ou integridade inconclusiva. capacity_diagnostic observa o estado e as
reservas de INTENTs já pendentes. O próximo INTENT tem admissão própria, com
reserva adicional. Um diagnóstico NORMAL não autoriza uma escrita ou dispatch.
last_capacity_diagnostic registra o último diagnóstico local da instância.
Nenhum endpoint, dashboard, log de eventos ou telemetria remota foi adicionado.

### Envelope e reserva do ciclo

O perfil P4 aceita payload canônico de evento até 65.536 bytes. A linha com
colunas duplicadas e HMAC cabe no envelope de 131.072 bytes. O schema de append
fica restrito às duas tabelas e dois índices existentes. Não há mudança de schema.
O orçamento de crescimento por append soma overflow da linha, quatro páginas
de balanceamento por nível para cada uma das quatro árvores e dezesseis páginas
de margem estrutural. A profundidade usa o limite binário de páginas do orçamento.
PRAGMA max_page_count impõe a janela de crescimento em cada transação. Exceder
o envelope produz falha fechada e rollback, preservando a evidência anterior.

A admissão exige espaço para o append corrente e um RESULT para cada INTENT que
permanecerá pendente. A reserva é reconstruída da cadeia HMAC em cada operação,
incluindo após reinício. Cada escrita futura recebe a mesma janela de crescimento.
O journal é orçado pessimisticamente sobre todas as páginas futuras, oito bytes
por registro, duas margens de setor de até 65.536 bytes por página e margem final.
Há ainda margem de arredondamento por unidades de alocação para banco/journal.
Esse envelope pode recusar uma operação muito antes de o banco alcançar 1 GiB.
O limite cobre banco, auxiliares e reserva, sem promessa de 1 GiB útil de eventos.
O journal transitório conserva o protocolo DELETE existente.
[Formato SQLite](https://sqlite.org/fileformat2.html)

Admissão, aplicação da janela e append ocorrem no mesmo mutex P3 e BEGIN IMMEDIATE.
Antes e depois do commit e na confirmação fresca são repetidas as verificações
de capacidade. O mutex e SQLite continuam sendo os mecanismos de coordenação.
Cooperantes precisam compartilhar a mesma configuração P4. Não há reserva em
memória que se perca com a morte de um processo, nem segundo serviço de locking.
Overrides menores de capacidade são usados somente nas fixtures registradas.
[Limite de páginas SQLite](https://sqlite.org/pragma.html#pragma_max_page_count)

### Falhas e limites

O orçamento é controle de admissão da aplicação. Alocação física, uso do volume
por outros processos e falhas de I/O podem mudar após uma observação. Tamanho
ou alocação inesperados bloqueiam confirmação. Uma falha posterior a INTENT,
inclusive RESULT fora do envelope, preserva intenção pendente e impede sucesso
confirmado. Ela não provoca repetição de dispatch, descarte ou RESULT inventado.
Não há atomicidade entre execução do provedor e a persistência final.

P4 conserva synchronous FULL, HMAC, chaves históricas, confirmação durável e
reabertura. Não há quota física NTFS, exclusão por idade, purge, VACUUM, checkpoint,
fallback de pasta ou liberação operacional. Processos hostis/não cooperantes,
outros escritores do volume e falhas físicas permanecem limites explícitos.
Resultados e limpeza são registrados em CURRENT_STATE.md. P5, provisionamento
real, dispatch operacional, R7 e Portfolio Intelligence continuam bloqueados.

## R4-F / P3 — contrato de armazenamento privado isolado — 2026-11-14

O proprietário autorizou modelar a localização candidata
`%LOCALAPPDATA%\FinAnalytics\security\ai-audit\` e validar P3 exclusivamente em
raízes sintéticas próprias. O caminho real exige autorização posterior de
provisionamento e uso. A seleção continua subordinada à capacidade descartável
de `backend.database.disposable`. Nome, existência e variável de ambiente não
concedem autorização de armazenamento ou dispatch.

### Estrutura e fronteira

A raiz P3 contém exclusivamente `audit.sqlite3` e, durante transações DELETE,
`audit.sqlite3-journal`. WAL, SHM, subdiretórios e arquivos estranhos são recusados.
Metadados de auditoria permanecem no schema existente, sem sidecar adicional.
Chaves HMAC permanecem no carregador privado V1, em diretório disjunto da raiz
de auditoria. Ledger, bases financeiras, certificados e outros arquivos privados
ficam separados. Os manifestos de limpeza dos testes ficam fora dessa raiz.

`audit_storage.DisposableAuditStorage` oferece validação read-only tipada e
escopo de handles para a composição explícita `storage=` do sink existente e de
`IsolatedAIRuntime.from_private_configuration`. Essa composição exige destino
igual ao arquivo da fronteira e configuração de chaves dentro do diretório
de custódia informado. O protótipo CF/F1 anterior continua disponível para seus
testes descartáveis e conserva seu escopo anterior. A garantia P3 depende da
composição explícita. Nenhuma composição admite o caminho operacional real.
Provisionamento de diretórios e ACLs existe somente nas fixtures de testes.

### Custódia Windows e SQLite

- P1/P2 são reutilizadas sem alteração do validador aprovado. SID TokenUser,
  SYSTEM e Administrators compõem a confiança. Owner, DACL protegida da raiz,
  direitos efetivos, grupos e deny são avaliados por AuthzAccessCheck.
- O pai imediato é avaliado contra mutação perigosa. O processo precisa poder
  listar, criar e excluir filhos, além de ler/escrever os arquivos do sink.
  Perfil inconclusivo, rede, volume sem NTFS local fixo, ADS, aliases ambíguos,
  reparse/junction e arquivos com múltiplos links são recusados.
- A herança para novos arquivos é calculada em memória pela API Windows
  CreatePrivateObjectSecurityEx e submetida ao mesmo Authz. Isso inclui ACEs
  INHERIT_ONLY e CREATOR_OWNER antes da criação do journal pelo SQLite.
  O descritor real de arquivos existentes também é verificado.
  [Contrato da API Windows](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createprivateobjectsecurityex)
- Handles da cadeia de diretórios e do banco ficam abertos até o SQLite fechar.
  P3 acrescenta READ_DATA/LIST_DIRECTORY e share-write, sem share-delete, à
  verificação de caminho existente. IDs físicos e descritores são rechecados,
  inclusive antes/depois do commit. Troca entre operações na mesma instância e
  mudança de quantidade de hardlinks são recusadas.
- Um mutex Windows por raiz coordena threads e processos P3 cooperantes na mesma
  sessão local. Ele impede a inspeção do journal durante exclusão por outro
  escritor P3. Espera limitada a um segundo, abandono e falhas recusam a operação.
  O mutex constitui coordenação e permanece separado da autorização por custódia.
- O journal fica deletável pelo VFS do SQLite. Sua herança é validada previamente
  e objetos existentes são conferidos em cada observação. O sink conserva
  journal DELETE, synchronous FULL, BEGIN IMMEDIATE, HMAC e verificação fresca da
  confirmação durável. P3 usa temp_store MEMORY para temporários de consulta.

### Falhas, preservação e limites

Localização, custódia, conteúdo inesperado e identidade alterada produzem códigos
sanitizados. O sink conserva RequiredAuditError. Falha obrigatória antes da
confirmação INTENT mantém zero dispatch. RESULT e confirmação posterior continuam
obrigatórios. Nenhum fallback de pasta, retry de dispatch, reparo, purge, rotação
por tempo, quota definitiva ou replay foi adicionado.

A fronteira confia nos SIDs aprovados e na segurança dos ancestrais Windows
superiores, cujos caminhos ficam fixados durante a operação. Administradores,
processos hostis do mesmo SID, mudanças de ACL seguidas de restauração entre
observações e drivers estão fora da garantia. O journal transitório não permanece
fixado durante toda a transação. Escritores que ignoram a coordenação P3 e outras
sessões Windows podem causar recusa conservadora por contenção ou mudança de
artefatos. Não há promessa de disponibilidade contínua nessa situação.

Testes de falta de espaço/I/O e volume incompatível usam injeção de falha.
Queda de energia física, tokens reais de terceiros/SYSTEM/Administrators e
ataques privilegiados permanecem sem comprovação. HMAC local não detecta rollback
integral para snapshot antigo. P4 deve definir retenção/capacidade e P5 deve
definir preservação/recuperação antes de habilitação operacional. INTENT incompleto
continua evidência pendente, sem autorização para reexecutar.

As evidências P3 e de regressão estão em CURRENT_STATE.md. R4-F operacional,
dispatch, R7 e Portfolio Intelligence continuam bloqueados.

## TSK-R4-F1 — regressões SDK mockadas concluídas — 2026-11-14

O SDK google-genai 2.34.0 foi instalado em venv independente e descartável,
com Python 3.14.0. Gemini passou 43 testes e Planning Gemini passou 29;
um F1 adicional confirmou a recusa antes das chaves e dispatch. Validador nativo,
P1/P2 e INTENT/RESULT preservados, zero rede inesperada ou LIVE.
tests/unit/gemini_mock_isolation.py é um plugin explícito de pytest para estes
testes, com .env desativado e bloqueio de transportes externos.
Para reproduzir, adicionar raiz do repositório e tests/unit ao PYTHONPATH do
processo e executar o Python descartável com -m pytest -p gemini_mock_isolation
tests/unit/test_gemini_provider.py tests/unit/test_planning_gemini_lab.py -q
-p no:cacheprovider. CURRENT_STATE.md contém versões, fixture corrigida, avisos
e limpeza. Este fechamento de regressão conserva os bloqueios operacionais R4-F.

## TSK-R4-F1 — custódia Windows read-only — 2026-11-14

P1/P2 foram expressamente aprovadas pelo proprietário para implementação e testes
em fixtures temporárias próprias. O SID autorizado é TokenUser do processo atual,
obtido de OpenProcessToken. A lista de confiança contém esse SID, SYSTEM e
Administrators. Threads sob impersonation são recusadas neste recorte.

O carregador V1 mantém formato, rotação e assert_current existentes. Em Windows,
read_private_windows_file executa antes de ler e decodificar as chaves. A mesma
verificação é repetida em assert_current. Nenhuma API de alteração de ACL faz
parte do código de produção. A instalação operacional não foi inspecionada.

Perfil admitido

- Volume local fixo NTFS, caminho absoluto, sem UNC, ADS, reparse ou hardlink.
- Owner do arquivo, diretório privado e seu pai dentro da lista de confiança.
- Diretório privado com DACL protegida. ACEs allow/deny simples são admitidas,
  incluindo as herdadas aplicáveis. ACEs condicionais, callback e object-specific
  são recusadas como perfil inconclusivo. INHERIT_ONLY conserva sua semântica.
- Direitos efetivos calculados por AuthzAccessCheck com máscaras genéricas
  traduzidas por MapGenericMask numa cópia em memória do descritor.
- Contexto real do processo inclui grupos e atributos do token. Para exposição,
  contextos conservadores representam cada trustee externo e bases Everyone,
  Authenticated Users e Anonymous, com e sem Authenticated Users. A avaliação
  preserva deny ACEs e sua ordem. OWNER RIGHTS é relativo ao owner já aprovado.
  Esses probes não pretendem reproduzir tokens de contas externas reais.
- Terceiros com leitura de conteúdo ou mutação perigosa no arquivo/diretório
  privado são recusados. No pai, direitos de delete/delete-child, alteração de
  DACL e owner também são recusados. READ_CONTROL e metadados de leitura podem
  permanecer públicos. O processo precisa ter acesso efetivo de leitura.

TOCTOU e limites

Todos os componentes do caminho são abertos com OPEN_REPARSE_POINT e mantidos
por handles durante a operação. Share-delete é excluído em toda a cadeia;
share-write também é excluído no arquivo. GetFinalPathNameByHandle valida o
caminho observado. A leitura utiliza ReadFile no próprio handle validado.
Após a leitura, identidade, tamanho, tempos de criação/modificação e descritores
são comparados antes de devolver bytes ao carregador. Last-access pode mudar
legitimamente e fica fora da comparação. APIs e estados inconclusivos falham
fechado, com erro sanitizado pelo carregador.

Os ancestrais superiores são fixados contra rename/reparse durante a leitura.
A política de exposição aplica-se à fronteira privada e seu pai imediato;
não declara custódia integral dos diretórios compartilhados do Windows.
ACLs podem mudar sem bloqueio por share-mode, portanto descritores são rechecados.
Mudança e restauração entre observações por identidade já autorizada, administradores,
processos hostis do mesmo usuário, drivers e hardware permanecem fora da garantia.
Não há promessa de atomicidade da segurança do sistema operacional inteiro.

Compatibilidade e testes

Configurações Windows com herança desprotegida precisam de provisionamento
explícito aprovado antes de uso. O validador não repara permissões automaticamente.
Fixtures F1/Gemini foram ajustadas somente nos seus diretórios descartáveis.
Os testes nativos cobrem leitura sem alteração de conteúdo/ACL, acessos de terceiros,
deny efetivo, grupos, herança, delete-child, troca de ACL, write/rename concorrente,
hardlinks, arquivo ausente/excessivo e descritor/API inconclusivos. A integração
recusa antes de decodificar chaves e conserva zero dispatch diante de falha.
Resultados e limitações de ambiente estão em CURRENT_STATE.md.

O sink permanece restrito à raiz descartável. P3/P4/P5, retenção, recuperação,
custódia do armazenamento operacional e ativação de provedores seguem pendentes.
Este incremento não conclui R4-F operacional nem libera R7 ou 10.5-B.

## 2026-11-09 — aceitação humana do piloto simulado R4-G.1–R4-G.8

O proprietário aprovou a experiência consolidada no escopo demonstrado do
checkpoint c77c0c7da28a7d9a546830077ecf25008c11f2ae. Declaração recebida nesta
conversa em 2026-11-09

> A princípio está aceitável e aprovado. Posteriormente realizarei um pente-fino geral no projeto e poderei revisar funcionalidades.

Estado do piloto simulado e da consolidação visual passa a
HUMAN ACCEPTANCE APPROVED FOR DEMONSTRATED SCOPE / SUBJECT TO FUTURE REVIEW.
A evidência é declaração expressa do proprietário. A avaliação humana foi
relatada pelo proprietário. O agente observou os testes automatizados descritos
nos registros anteriores. Revisões futuras são permitidas e a aprovação atual
está vigente no escopo demonstrado.

O ciclo de demonstrações simuladas R4-G.1–R4-G.8 está encerrado e aceito.
R4-G completo permanece NOT COMPLETE. LIVE e produção permanecem NOT AUTHORIZED.
As certificações financeiras anteriores conservam seus estados e evidências.
O próximo pacote de implementação proposto está em IMPLEMENTATION_ROADMAP.md,
na seção Referência mensal Health no orçamento de metas. Sua execução depende
de autorização específica. A aprovação deste piloto abrange a experiência
simulada demonstrada.

## Consolidação visual R4-G.1–R4-G.8 — 2026-11-09

Autorização do proprietário limitada à consolidação funcional e preparação da
aceitação humana. O painel existente ganhou um seletor Roteiro da demonstração,
com oito exemplos que combinam as fixtures e cenários já existentes. A seleção
manual continua disponível e identifica exploração livre quando aplicável.
Uma legenda expansível explica referência financeira, adaptadores, A/B, estados
de validação, zero, indisponibilidade e excesso permitido. A avaliação no navegador
identificou a necessidade de combinar nomenclaturas técnicas para percorrer as
capacidades. O roteiro oferece nomes orientados à tarefa com os identificadores
existentes disponíveis abaixo. Contratos financeiros e endpoint permanecem vigentes.

### Procedimento de demonstração local descartável

Na raiz do repositório, em PowerShell, executar no primeiro terminal

```powershell
$env:PLANNING_COMPARISON_DEMO_ENABLED='true'
.\.venv\Scripts\python.exe -m backend.integrations.ai.planning_explanation_ui_demo
```

O módulo existente configura development, cria autenticação e SQLite descartáveis,
protege o acesso a bancos e desativa credenciais de provedores no processo.
A conta descartável é definida localmente em
`backend/integrations/ai/planning_explanation_ui_demo.py`, na construção de UserModel.
Consultar essa definição para preencher o login, mantendo credenciais fora de
relatórios e screenshots. A sessão preparada pelo agente já está autenticada.

Em outro terminal, na pasta frontend, executar

```powershell
$env:NEXT_PUBLIC_API_URL='http://127.0.0.1:8082/api/v1'
npm.cmd run dev -- --hostname 127.0.0.1 --port 3002
```

Abrir http://127.0.0.1:3002/wealth-intelligence/planning e localizar
R4-G — Comparação e validação simuladas abaixo da projeção. Usar o seletor
Roteiro da demonstração para percorrer

1. Comparação simulada válida.
2. Rejeição de valor financeiro incorreto.
3. Orçamento com excesso divulgado.
4. Redistribuição de aportes e efeitos por meta.
5. Informação indisponível e zero legítimo.
6. Recuperação de disponibilidade de uma meta.
7. Recuperação parcial entre metas.
8. Mudança do impedimento prioritário.

Retornar ao exemplo 1 reinicia o roteiro. Reload também restaura a seleção inicial.
Os seletores abaixo permitem explorar variantes, incluindo Afirmação sem suporte.
Validado indica aderência ao oráculo. Rejeitado mostra campo, motivo e evidência.
Sem suporte factual indica evidência insuficiente. Indisponível identifica ausência
legítima de fato/resultado. A legenda explica o excesso permitido quando divulgado.
Encerrar os dois terminais com Ctrl+C após a avaliação. A flag vale para o processo.

### Checklist utilizado na avaliação consolidada

A aprovação global foi recebida em 2026-11-09 e está registrada acima.
As respostas individuais do checklist não foram coletadas separadamente.

- [ ] Clareza geral — reconheço a simulação, compreendo os adaptadores e distingo A/B.
- [ ] Interpretação financeira — compreendo orçamento, alocação, não alocado, excesso e efeitos por meta, incluindo excesso permitido versus resposta inválida.
- [ ] Disponibilidade e validação — distingo zero e indisponibilidade, compreendo rejeições, recuperação parcial e transição de impedimentos.
- [ ] Usabilidade — navego entre cenários e compreendo loading/erros, com leitura adequada no desktop e no mobile.

Validação direcionada com 63 testes do componente, TypeScript, ESLint e build
padrão de 38 rotas aprovados. Playwright percorreu os oito exemplos em 798x676 e
390x844, totalizando 16 passos, além de exploração sem suporte, retorno inicial e
reload. Houve inspeção visual e verificação de ausência de overflow horizontal.
Os testes backend anteriores são evidência histórica reutilizada. O backend desta
entrega não foi alterado. A suíte de componente exigiu execução fora da sandbox
por erro de acesso à configuração na primeira tentativa.

Escopo de segurança preservado com execução comparativa simulada, zero LIVE,
zero dispatch remoto, zero permits e zero escrita financeira operacional.
Aceitação humana APROVADA no escopo demonstrado por declaração do proprietário
em 2026-11-09, sujeita a revisões futuras. R4-G completo continua NOT COMPLETE.
LIVE e produção permanecem NOT AUTHORIZED. A próxima entrega proposta está
delimitada na fila canônica em IMPLEMENTATION_ROADMAP.md.

## R4-G.8 — same-Goal priority transition, 2026-11-05

The owner expressly authorized this simulated read-only slice only. Full R4-G
remains EXECUTION NOT AUTHORIZED / NOT COMPLETE; R4-G.9 is not authorized.
The existing authenticated, default-off development GET comparator adds closed
fixture `r4g8.r6_5.blocker-priority-transition.v1`, version 1. No new endpoint,
financial Engine, provider, permit or persistent transition state is introduced.

**Verified contract and scope:** GOAL_BUDGET_PREVIEW_CONTRACT.md section 7 and
GoalBudgetPreviewService._preview_one define ordered if/elif checks: target absent
(TARGET_MISSING), target nonpositive (TARGET_NONPOSITIVE), current absent
(CURRENT_AMOUNT_MISSING), current negative (CURRENT_AMOUNT_NEGATIVE). A single
priority-selected reason is reported per Goal. Two deficiencies may coexist in
the inputs without becoming a list of response impediments. The persisted reader
requires a target: this fixture uses explicitly authorized defensive domain
coverage, not relaxed persisted schema/reader validation or a real Goal update.

Fresh G.5 synthetic inputs are copied without changing earlier fixtures. In the
same Goal 002, target_amount=None and current_amount=None initially yield
UNAVAILABLE/TARGET_MISSING. Only target_amount=Decimal('100.00') is then supplied;
current remains None. The same service returns UNAVAILABLE/CURRENT_AMOUNT_MISSING.
The latter deficiency existed before and is merely revealed by precedence; it
has not newly appeared. Comparison remains None in both results, with no Engine
call for that Goal. The other Goal remains calculable with exactly the same
service-returned zero results, UNREACHABLE and null temporal outputs.

Both before/after are actual GoalBudgetPreviewService outputs with the unchanged
ScenarioComparisonEngine used only for the available Goal. No consumer formula,
null-to-zero default or monetary subtraction between nulls is introduced. Budget
1000.00, A/B allocated 50.00, unallocated 950.00, excess 0.00, identities, allocation
vectors and common nominal twelve-month assumptions remain unchanged. The fixture
stores separate source input snapshots, supplied-fact provenance and immutable
output JSON with defensive response copies. This is test material based on a
certified service, not a new formal certification. Filling target metadata is not
profit, investment return, complete recovery or changed contribution distribution.

The existing recursive closed-schema validator now admits the contract's nullable
source target_amount while still requiring explicit presence, exact financial
facts and canonical decimal strings. Null is not zero; an invented target is a
factual mismatch, a numeric/boolean target is structural, and omission is distinct.
No new taxonomy or NLP classification is added. Closed scenarios are VALID,
COMPLETE_RECOVERY_INVENTED, INCORRECT_PRIORITY, STALE_IMPEDIMENT, INVENTED_MONEY,
MISSING_FIELD and UNSUPPORTED_CLAIM. They reuse STRUCTURAL/FACTUAL/UNSUPPORTED and
existing reason codes. Unapproved facts/effects/transition bodies/explanations
are withheld; the correctly labeled service reference remains independent.

Planning adds a seventh fixture and the section "Transição do impedimento
prioritário". It shows the same Goal identity, target/current facts, supplied
100.00, original/new reason and UNAVAILABLE on both sides, with explicit
Indisponível results. It explains the pre-existing lower-priority deficiency;
there is no new official status or simultaneous-reason list. The existing A/B
reference handles a nullable source target without treating it as zero. A/B,
adapters, transition and diagnostic views stay separate. Prior G.1–G.7 facts,
texts, digests and diagnostics are unchanged except additive fixture catalogs.
Gemini cache, personal Fake explanation and production policies are unchanged.

Validation: 280 targeted backend and 97 frontend tests passed; TypeScript,
affected ESLint, Python compilation and diff checks passed. Standard Next 16.2.6
Turbopack build passed all 38 routes with no font/infrastructure changes; the
existing nonfatal Recharts sizing warning remains. 36 authenticated real local
HTTP Playwright flows passed across 798x676 and 390x844: seven new scenarios,
six prior valid fixtures, G.7 complete-recovery rejection, rapid switches/loading,
reload, controlled absence and controlled error per viewport. Before/after panels
align on desktop and stack on mobile; all new scenarios had no horizontal
overflow. Disposable auth/SQLite, denied provider generation and denied external
backend connections isolated E2E. No LIVE, remote dispatch, permit operations,
operational financial writes, Engine/Pierre/operational SQLite changes, push or
deploy. Human acceptance remains PENDING. Evidence:
`evidence/R4_G_8_BLOCKER_TRANSITION_2026-11-05.json`.

Recommended next work is human visual acceptance and consolidation of the existing
comparison experience before more fixtures. No new fixture or R4-G.9 is authorized
or implemented by this delivery.

## R4-G.7 — partial recovery across Goals, 2026-11-05

The owner expressly authorized only this simulated read-only slice. Full R4-G
remains EXECUTION NOT AUTHORIZED / NOT COMPLETE; no R4-G.8 execution is authorized.
The existing authenticated development-only, default-off GET comparator adds
closed test fixture `r4g7.r6_5.partial-recovery.v1`, version 1. No new endpoint,
financial Engine, provider, permit or persistent transition state is introduced.

**Viability and actual granularity:** GOAL_BUDGET_PREVIEW_CONTRACT.md section 7
and GoalBudgetPreviewService._preview_one return one impediment per Goal with
ordered precedence: TARGET_MISSING, TARGET_NONPOSITIVE, CURRENT_AMOUNT_MISSING,
CURRENT_AMOUNT_NEGATIVE. Valid positive target and nonnegative current amount
resolve those input impediments, subject to the remaining contract. Inputs can
lack both target and current, but the response reports only the first applicable
code, not simultaneous reasons. Unavailable Goals have comparison=null and no
Engine call; other Goals can independently be AVAILABLE. Available projection
results can still have legitimately null achievement dates/months. A/B share
factual availability per Goal; they are not independently available states.
There is no official PARTIALLY_AVAILABLE state or persistent state machine.

The smallest case chosen to retain an already calculable result as well as a
recovered and a still-unavailable result uses three synthetic Goals. Fresh G.5
domain inputs are reused without changing G.5/G.6. A third stable Goal (UUID ending
003), target 100.00/current=None, receives explicitly zero allocation in A/B.
Before: the original zero-calculation Goal is AVAILABLE; the other two have
CURRENT_AMOUNT_MISSING and comparison=null. Only Goal 002 receives the explicit
synthetic source fact current_amount=10.00. Both before and after are produced by
the unchanged GoalBudgetPreviewService/ScenarioComparisonEngine. After: Goal 002
becomes AVAILABLE with no impediment; Goal 003 stays UNAVAILABLE with the same
CURRENT_AMOUNT_MISSING. The zero-calculation Goal remains identical.

Goal 002 has Engine-returned A/B full-horizon wealth 610.00, contributions 600.00,
growth 0.00, ACHIEVED in two months on 2026-12-31. Goal 003 retains nullable source
current amount, comparison, distribution views and differences; none are filled.
Goal 001 preserves real zero outputs, UNREACHABLE and null dates/months/time delta.
Budget 1000.00, A/B allocated 50.00, unallocated 950.00 and excess 0.00, identities,
allocations and shared nominal twelve-month assumptions remain unchanged. There
is no financial difference calculated between null and number, real Goal update,
profit/return claim or ranking. The new material is a service-based test fixture,
not new formal certification. Inputs contain separate before/after snapshots.

Frozen fixture JSON, defensive copies and the existing recursive structural/
factual validator are reused unchanged. Both adapters receive the same fixture.
Closed scenarios: VALID preserves all legitimate nulls; COMPLETE_RECOVERY_INVENTED
contradicts Goal 003's availability; REMAINING_IMPEDIMENT_OMITTED removes a required
key; NULL_TO_ZERO invents current zero; INVENTED_TIME and INVENTED_MONEY manufacture
comparison data where the service returned null; STALE_IMPEDIMENT incorrectly
retains the resolved Goal 002 reason; UNSUPPORTED_CLAIM lacks probability evidence.
Existing STRUCTURAL/FACTUAL/UNSUPPORTED taxonomy and stable reason codes apply.
Bad content is withheld entirely; the independent service reference remains.
There is no open-language semantic classifier or real model-quality evaluation.

Planning adds a sixth fixture, reuses the before/after view and explicitly shows
Goal 003's unchanged state, remaining reason and null outputs. The editorial
message says some results remain unavailable without introducing an Engine state.
Financial A/B, simulated offline/online and information recovery remain separate.
R4-G.1–G.6 financial/content snapshots are unchanged except additive catalog items.
Gemini cache and personal Fake explanation are untouched. Default flag remains
false and production unavailable. No LIVE, remote dispatch, permits, operational
financial writes, Engine/Pierre/SQLite changes, push or deploy.

Validation: 264 targeted backend tests, 89 frontend tests, TypeScript, affected
ESLint, Python compilation and diff checks passed. Standard Next/Turbopack build
passed all 38 routes, without font/infrastructure changes; existing nonfatal
Recharts prerender sizing warning remains. 36 real local HTTP Playwright flows
passed at 798x676 and 390x844: eight G.7 scenarios, five prior valid fixtures,
G.6 stale-impediment rejection, rapid switching/loading, reload, controlled absence
and error per viewport. Before/after panels align on desktop and stack on mobile;
no horizontal overflow. E2E uses disposable auth/SQLite, blocked provider generation
and blocked external backend connections. Human visual acceptance is PENDING.
Evidence: `evidence/R4_G_7_PARTIAL_RECOVERY_2026-11-05.json`.

Next candidate only, separately gated: demonstrate a change in the single
reported impediment on the same synthetic Goal when the higher-precedence missing
target is resolved but current amount is still absent. This requires confirming
that defensive absent-target domain fixtures are the intended scope; it does not
authorize relaxing persisted reader rules or implementing a further slice now.

## R4-G.6 — supplied synthetic fact and availability recovery, 2026-11-04

The owner explicitly authorized this simulated read-only slice only. Full R4-G
remains EXECUTION NOT AUTHORIZED / NOT COMPLETE; R4-G.7 is not authorized.
The existing authenticated development-only, default-off GET comparison endpoint
adds closed fixture `r4g6.r6_5.availability-recovery.v1`, version 1. No write route,
provider, permit, new Engine or persistence is introduced.

**Actual R6.5 contract:** missing current amount yields CURRENT_AMOUNT_MISSING,
UNAVAILABLE and comparison=null. A valid nonnegative cadastral amount permits
reassessment; it does not guarantee all target results/times exist. The new test
fixture reuses fresh immutable G.5 inputs and its unchanged before output, then
replaces only the second Goal's current_amount with explicitly supplied synthetic
Decimal 10.00. Goal identity, target, timestamps, common nominal assumptions,
budget and A/B allocations remain unchanged. GoalBudgetPreviewService with the
existing ScenarioComparisonEngine produces the after state; no consumer formulas
or subtraction between null and number are used. This is a test fixture from a
certified service, not a new formal certification.

The same Goal becomes AVAILABLE with no impediment. In both A/B, the service
returns full-horizon wealth 610.00, contributions 600.00, growth 0.00 and target
ACHIEVED after 2 months on 2026-12-31. The other Goal remains UNREACHABLE with
calculated monetary zero and null achievement months/date/time delta. Budget
1000.00, allocated 50.00, unallocated 950.00, excess 0.00 per distribution and
nominal twelve-month assumptions are preserved. Completing source information
is not a profit, portfolio update, return or recommendation.

The fixture stores immutable before/after JSON and supplied-fact provenance;
each adapter receives the same fixture with independent defensive copies. The
existing recursive closed-schema/factual validator validates both snapshots and
the supplied fact, reusing STRUCTURAL/FACTUAL/UNSUPPORTED. VALID preserves the
remaining nulls. PREMATURE_RECOVERY, RECOVERED_VALUE_MISMATCH, STALE_IMPEDIMENT,
INVENTED_REMAINING_TIME, MISSING_FIELD and INVALID_TYPE reject the corrupted
adapter. UNSUPPORTED_CLAIM does not certify an unsupported recovery assertion.
Rejected facts, effects, recovery body and explanation are withheld entirely;
the service reference is independent and explicitly labeled.

Planning adds the fifth fixture and a dedicated before/after section. It shows
the synthetic fact, resolved impediment, returned A/B values, remaining nulls,
unchanged inputs and both source references. Before/after, financial A/B and
simulated offline/online remain separate. No button updates a real Goal.
Prior fixture financial facts, texts, digests and diagnostics are unchanged;
only the closed catalog is additive. Gemini cache and personal Fake explanation
are unchanged. Feature flag remains PLANNING_COMPARISON_DEMO_ENABLED=false by
default and unavailable outside development.

Validation: 244 targeted backend tests, 80 frontend tests, TypeScript, affected
ESLint, Python compilation and diff checks passed. 34 Playwright flows against
the real local disposable HTTP application passed across 798x676 and 390x844:
eight G.6 scenarios, four prior valid fixtures, G.5 null rejection, rapid changes/
loading, reload, controlled absence and error in each viewport. Before/after
cards align on desktop and stack on mobile; no horizontal overflow. Provider
methods and external backend connections were blocked; no LIVE or permits.
Standard Next/Turbopack production build passed all 38 routes this time; the
cached-font alternative was not run or needed. The existing Recharts sizing
warning remains nonfatal. Human visual acceptance remains PENDING.
Evidence: `evidence/R4_G_6_RECOVERY_2026-11-04.json`.

Next candidate, not authorized or implemented: demonstrate a second independent
missing premise that keeps a field unavailable after another fact is supplied,
only if the existing R6.5 contract supports that transition. No new financial
Engine, operational update or LIVE execution is implied.

## R4-G.5 — unavailable Goals, explicit nulls and real zero, 2026-11-04

The current owner grant authorizes only this read-only simulated unavailable-Goal
slice. Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE. No LIVE, permits,
financial write, Engine/Pierre/operational SQLite change, production activation or
subsequent slice is authorized. The existing default-off, authenticated development
GET comparator adds only closed fixture `r4g5.r6_5.unavailable-goal.v1`, version 1.
Prior fixture inputs, oracles and explanations remain unchanged; their catalog
snapshots only gain the new selection. No endpoint or external integration is added.

**Actual R6.5 semantics:** GOAL_BUDGET_PREVIEW_CONTRACT.md sections 4 and 7 allow
nullable current amounts and an UNAVAILABLE Goal with impediment code and
`comparison=null`; intended allocations still count in budget summaries. Missing
target, nonpositive target, missing current and negative current have the existing
ordered codes. This fixture uses CURRENT_AMOUNT_MISSING, not a forbidden relaxation
of persisted target rules. UNREACHABLE is a different, valid calculated state:
projection and monetary deltas exist, but achievement dates/months may be null.

The new test input combines two permitted synthetic domain cases from
`tests/unit/test_goal_budget.py`: unavailable precedence with target=100/current=None,
and the zero-contribution/target=1200/current=0 UNREACHABLE case. The unchanged
GoalBudgetPreviewService/ScenarioComparisonEngine supplies all results. Both A/B
explicitly allocate 0.00 to the calculable Goal and 50.00 to the unavailable Goal,
under budget 1000.00, with common nominal zero return, twelve months and 2026-10-28
reference date. Source summaries return 50.00 allocated, 950.00 unallocated and
0.00 excess in each distribution, including the unavailable Goal's allocation.
No financial summary or projection is recalculated by this consumer.

The available Goal has legitimate Engine-produced 0.00 wealth, contributions,
growth and monetary deltas, with UNREACHABLE status and null achievement/time.
The unavailable Goal has source current amount null, CURRENT_AMOUNT_MISSING and
comparison null; its intended A/B allocations remain 50.00. No Engine is called
for it. Its lab `initial_amount` copies the nullable source current amount;
`distributions` and `difference` are null views of the absent comparison, not
fabricated individual monetary/date results. No null is converted to zero.

The G.4 copy-only serializer is shared for available results with identical old
outputs. Frozen fixture JSON and independent defensive copies remain. The shared
validator now handles the actual nullable source amount, impediment and comparison
containers without Decimal(None), coercion or missing-key defaults. Required-key
checks distinguish omitted fields from present null. A source null replaced by a
canonical numeric string is a factual mismatch; a JSON number in a Decimal-string
field is structural. Null containers cannot be filled with invented comparisons.
Signed deltas, normal projections and all earlier validation contracts remain.

Eight closed scenarios are offered for this fixture:
- VALID covers both legitimate null and legitimate zero, with both adapters VALIDATED.
- NULL_TO_ZERO inserts monetary string 0.00 in place of the absent current amount;
  diagnosis is expected null/found 0.00. JSON numeric zero is separately INVALID_TYPE.
- INVENTED_TIME fills the available-but-UNREACHABLE Goal's null B months with 12;
  the other Goal has no comparison to which a calculated deadline could be attached.
- INVENTED_MONEY inserts 250.00 as the missing monetary source fact. This is a real
  nullable source amount under R6.5, not a pretend nullable full-horizon wealth field.
- INVENTED_COMPARISON manufactures a comparison object where the service returned null.
- MISSING_FIELD omits the explicitly required comparison key, not a present null.
- INVALID_TYPE supplies JSON numeric 0 instead of decimal string/null.
- UNSUPPORTED_CLAIM declares certainty about the unavailable Goal; absence of support
  remains UNSUPPORTED, not a claim that the real-world conclusion was proved false.

Existing STRUCTURAL/FACTUAL/UNSUPPORTED classes and stable reasons are reused.
Rejected candidate facts/effects/explanations are withheld in full. The independently
labeled service reference remains correct. New scenarios are refused for incompatible
prior fixtures; client payloads cannot supply financial facts or authorize inference.

Planning exposes the fourth fixture and separates AVAILABLE zero-calculation,
UNAVAILABLE comparison and REJECTED/UNSUPPORTED adapter states using text. It shows
R$ 0,00 for actual zero; Indisponível for missing facts/effects/time; a readable
CURRENT_AMOUNT_MISSING reason; and informed allocations even when no comparison
exists. An unavailable Goal is not assigned fake zero wealth or deltas. A/B and
simulated offline/online remain separate. Loading/error/absence and fixture changes
clear obsolete reference/cards; stale responses cannot replace current selection.
Gemini cache, personal Fake explanation and production policies are unchanged.

Validation: 227 pertinent backend tests and 71 frontend tests; TypeScript, affected
ESLint, Python compilation and diff checks passed. Playwright verified 28 real-local
HTTP flows at 798x676 and 390x844 (all eight G.5 cases plus selected valid/invalid
checks for earlier fixtures), plus rapid switches/loading/absence/error/reload.
Cards align/stack without horizontal overflow. Human acceptance is pending.

**Build limitation and controlled check:** two default Turbopack builds and a public
font connectivity probe failed reaching Google Fonts for the existing Inter font.
No production font/layout/dependency configuration was changed. A production Webpack
build passed all 38 routes with NEXT_FONT_GOOGLE_MOCKED_RESPONSES pointing to a
private temporary mapping of the seven existing cached Inter WOFF2 files and CSS
from `.next/dev`; each file's wOF2 header was verified. This installed Next test
mechanism avoided font downloads, not application compilation. The mapping was
removed after validation. This is an alternative cached-font build PASS, not a
claim that default Turbopack/Google Fonts availability was verified. Existing
Recharts prerender warnings remain nonfatal. Evidence and exact checks:
`evidence/R4_G_5_UNAVAILABLE_2026-11-04.json`.

This is a test fixture based on certified service outputs and existing contract
coverage, not new formal certification. Proposed only, with separate authorization:
a fixed synthetic before/after availability example showing how newly supplied
valid facts enable calculation, without writing an operational Goal. No next
slice or data-repair operation was performed.

## R4-G.4 — certified-service effects per Goal, 2026-11-04

The current owner grant authorizes only this read-only simulated A/B redistribution
slice. Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE; no LIVE, permits,
financial writes, Engine changes, operational storage, ranking or subsequent slice
is authorized. Existing R4-G.1/G.2/G.3 inputs, oracles and explanations are preserved.

The existing authenticated, default-off development GET comparison endpoint adds
one closed fixture ID: `r4g4.r6_5.redistribution-effects.v1`, version 1. It does not
accept financial payloads, prompts or arbitrary model/file selections. No endpoint,
authentication rule, provider client or persistence mechanism was added. Known
unavailable service/oracle checks still return 404; failures clear the UI results.

**Authority and assurance are distinct.** GOAL_BUDGET_PREVIEW_CONTRACT.md sections
4–6 authorize the financial semantics of the unchanged R6.5 service. The new item
is a test fixture with results produced by GoalBudgetPreviewService over
ScenarioComparisonEngine; it is not newly formally certified because tests passed.
Existing implementation evidence is
`tests/unit/test_goal_budget.py::test_redistribution_calls_certified_engine_once_per_goal_with_same_fact`.
Its same two synthetic Goals, order, facts, nominal zero return, horizon twelve
months from 2026-10-28, explicit 1000.00 budget and A/B inputs are reused.

Goal 2 has target 600.00/current 0.00, with A=50.00 and B=100.00 monthly. Goal 1
has target 1200.00/current 0.00, with A=100.00 and B=50.00. Existing service outputs
are copied, not recomputed: each distribution totals 150.00, has 850.00 unallocated
and 0.00 excess. The previous G.3 fixture remains the explicit 50.00 excess case.
No budget is interpreted as affordability, income, account balance or sustainable
capacity. A is the comparison reference, never a winner.

For Goal 2, final horizon wealth A/B is 600.00/1200.00, with Engine delta B-A
600.00 and time difference A-months minus B-months 6. Goal 1 has 1200.00/600.00,
with delta -600.00; B is NOT_REACHED_WITHIN_HORIZON, and its achievement date,
months and relative time difference stay null. The new fixture checks the existing
independent delta/time assertions before release and refuses changed oracles.

The immutable fixture retains per-Goal identity/target/initial value, separate A/B
contributions, full-horizon wealth, total contributions, projected growth, target
status/months/date and Engine-owned monetary/time deltas in an immutable JSON
snapshot. Serializers only copy these values. There is no monthly-contribution
difference formula, projection, inverse solve, target search, date extrapolation
or cross-Goal wealth total in the consumer/frontend. No probability, realized
return or unsupported recommendation is supplied.

**Two different comparison dimensions:** distributions A/B are financial inputs;
OFFLINE_SIMULATED/ONLINE_SIMULATED are pure adapters receiving the same frozen
fixture and copied facts/effects. The response exposes `certified_goal_effects`
and `certified_budget_facts` as the financial service reference, independently of
`results`/`differences` for adapters. Each adapter's complete `goal_effects` is
checked against the reference; an adapter's rejected content is withheld entirely.
The financial reference remains labeled as service output even when a simulated
adapter fails. Returned data uses independent defensive copies.

G.2/G.3 validation is extended only for the closed nested effect shape: required
fields, strict money strings, signed monetary deltas, nullable dates/months,
identities, sources, list order and exact copied values. No coercion or tolerance
is used. Structured NO_DIFFERENCE contradicts a nonzero certified delta; open prose
and unsupported claims remain unsupported rather than being declared false.
Existing VALIDATED / REJECTED / UNSUPPORTED states and reason taxonomy remain.
INVENTED_TIME reports expected null rather than presenting a missing time as zero.

All previous scenario categories have fixture-specific equivalents. G.4 additionally
allows DISTRIBUTION_SWAP, DELTA_MISMATCH and INVENTED_TIME; those identifiers are
refused for earlier fixtures. The R6.5 UNEQUAL_TOTALS case remains available.
The selector resets to VALID on fixture changes; stale/aborted responses cannot
replace the selected fixture. Reload restores the existing R6.4/VALID default.

Planning now shows financial distribution A/B cards side by side (desktop) or
stacked (mobile), with synthetic Goal references, monthly contributions, full
horizon effects, budget/excess, nullable achievement and separate B-A deltas. The
later adapter cards have their own validation/diagnostics. Their editorial
comparison does not mean A/B financial equality. The fixture selector is labeled
“Fixture de comparação”; the G.4 assurance explicitly disclaims new formal
certification. There is no new LIVE control, winner or ranking. Gemini recovery,
its process-local cache and the personal Fake-only explanation are unchanged.

191 pertinent backend tests, 66 frontend tests, TypeScript, affected ESLint,
production build (38 routes), Python compilation/import and diff checks passed.
Playwright exercised real local HTTP contracts at 798x676 and 390x844: 52 scenario
flows (7 G.1/G.2 + 8 G.3 + 11 G.4 per viewport), plus loading, rapid switches,
missing/error/reload and layout. A/B cards align/stack without horizontal overflow.
Authentication/SQLite were disposable; backend external sockets and generation
methods were blocked. Evidence: `evidence/R4_G_4_EFFECTS_2026-11-04.json`.
Human visual acceptance is pending. Proposed only, requiring a separate grant:
a synthetic unavailable-Goal case with preserved budget allocations and null
comparison, without fabricated zero effects. No later slice was executed.

## R4-G.3 — second certified synthetic contract, 2026-11-03

The current explicit owner grant authorizes only this simulated R6.4/R6.5 slice:
closed fixture selection, existing pure OFFLINE_SIMULATED/ONLINE_SIMULATED adapters,
per-contract factual/structural diagnostics and the existing Planning panel.
Full R4-G remains EXECUTION NOT AUTHORIZED / NOT COMPLETE. No LIVE, permits,
financial persistence, ranking, benchmark or subsequent slice is authorized.

Authenticated GET `/api/v1/planning/ai-lab/comparison` adds optional `fixture`:
`r4g1.r6_4.required-contribution.v1` (default, unchanged facts/oracle/version) or
`r4g3.r6_5.budget-excess.v1` (version 1). Unknown/repeated fixture or scenario,
extra parameters and a scenario incompatible with the chosen fixture return
422/COMPARISON_INVALID_REQUEST. Development plus the existing default-false
PLANNING_COMPARISON_DEMO_ENABLED remain mandatory; no new endpoint or financial
read session was added. Known unavailable certification returns 404; unexpected
failure returns safe 503. No client data/path/model selection is accepted.

**R6.5 is budget distribution, not an inverse required-contribution calculation.**
GOAL_BUDGET_PREVIEW_CONTRACT.md D1-D3 is the authority. The new fixture reproduces
`tests/unit/test_goal_budget.py::test_budget_independent_exact_oracles`, row
monthly=250, allocations=(100,200), total=300, unallocated=0, exceeded=50.
The test's Goal and common-assumption helpers supply two fictional Goals (target
1200.00/current 0.00), nominal zero return, twelve months from 2026-10-28.
The application calls the unchanged GoalBudgetPreviewService over
ScenarioComparisonEngine and verifies its budget summaries against that existing
independent oracle. Failure refuses certification. No test-module import, inverse
solver, custom financial formula or operational read occurs.

A and B intentionally have identical distributions (100.00 / 200.00), which D1
explicitly permits. Each summary is copied from the certified result: budget
250.00, total 300.00, unallocated 0.00, excess 50.00. This display-only subset
retains source contract, fixed inputs, evidence and invariants; it is not a new
truth path or the complete R6.5 projection DTO. Per-Goal projections and deltas
are not displayed, and no cross-Goal wealth is summed. Certification means a
synthetic service/oracle check, not real-data ownership or signed certification.
Budget is an explicit ASSUMPTION, never available cash or sustainable capacity.

Frozen fixture metadata provides money fields, approved explanation templates,
allowed response scenarios, positive-amount claim semantics and exact equality
pairs. Both adapters receive the same backend-issued frozen fixture. All returned
facts/metadata use defensive copies. R6.4 retains required-contribution semantics;
R6.5 uses budget/excess semantics, nominal return/output/target, A as reference and
exact A/B summary equality. The existing validator reuses Decimal/strict strings,
source checks and G.2 states/reasons. CONTRACT_INVARIANT_VIOLATION identifies an
explicit equality-pair violation without recomputing budget or projection math.

All seven G.2 scenarios apply to both fixtures with fixture-specific fields.
R6.5 variants hide the 50.00 excess as 0.00, omit monthly_budget, use an integer
instead of money, or contradict the excess with a closed NO_EXCESS claim.
Unknown future return/affordability claims remain UNSUPPORTED, not declared false.
The extra UNEQUAL_TOTALS scenario is R6.5-only: B reports 301.00 against certified
300.00 and A/B equality. It is rejected, never classified as editorial. Open prose
still uses finite approved templates, not natural-language semantic inference.
Rejected/unsupported facts and explanations remain withheld.

The existing panel adds a closed fixture selector with readable descriptions and
technical ID/version/contract/evidence. Backend field definitions drive the
corresponding labels and formats. Selecting a different fixture resets the response
scenario to VALID and clears old cards immediately; aborted, late or mismatched
responses cannot replace the selected fixture. Re-selecting the same fixture leaves
its result intact. UNEQUAL_TOTALS appears only for R6.5. Reload returns default
R6.4/VALID; this UI selection is transient. There is no LIVE button, winner or score
in the comparison panel; Gemini recovery and personal Fake explanation are unchanged.

Validation: 162 pertinent backend tests, 62 frontend tests, TypeScript, affected
ESLint, build (38 routes), Python compile/import and diff checks passed. Playwright
exercised actual local HTTP contracts: 30 scenario flows at 798x676 and 390x844,
plus quick switches/loading/absence/error/reload. Cards align on desktop and stack
on mobile, with no horizontal overflow. Disposable auth/SQLite and external-socket /
generation guards isolated the E2E. Evidence: `evidence/R4_G_3_R65_2026-11-03.json`.
Human visual acceptance remains pending. Proposed next slice, separately gated:
a certified non-identical A/B redistribution case with per-Goal effects, still
simulated and without model ranking. It was not executed here.

## R4-G.2 — deterministic simulated rejection diagnostics, 2026-11-03

The owner's current grant authorizes only closed simulated invalid-response
cases and their read-only diagnostics. Full R4-G remains EXECUTION NOT AUTHORIZED /
NOT COMPLETE. No model execution, ranking, permit, operational write or subsequent
slice is authorized. R4-G.1's certified fixture, solver and valid responses remain
unchanged; variants are isolated deep copies of adapter outputs, never the oracle.

At the G.2 checkpoint, GET `/api/v1/planning/ai-lab/comparison` accepted these
optional `scenario` values (default VALID; G.3 adds closed fixture selection above): VALID, FINANCIAL_MISMATCH, MISSING_FIELD,
INVALID_TYPE, UNSUPPORTED_CLAIM, CONTRADICTORY_CLAIM, SEMANTIC_CHANGE. Unknown,
repeated or additional query parameters return 422/COMPARISON_INVALID_REQUEST.
Existing authentication, development-only/default-off flag and 404/503 behavior
remain. There is no arbitrary payload, file, model, provider or fixture selection.

R6.4 oracle `r4g1.r6_4.required-contribution.v1` version 1 remains the authority:
1200.00 target, 0.00 initial, 12 months, required monthly 100.00, date 2026-10-27,
nominal zero return. The seven facts and provenance are checked without another
financial calculation. Strict string/decimal/date/closed-field checks do not coerce
an integer to money. Decimal comparisons have no tolerance. Existing runtime
OUTPUT_SCHEMA_INVALID and OUTPUT_SOURCE_INVALID codes accompany detailed reasons.
No fabricated token/cost/provider envelope is needed for these pure simulations.

Each adapter has independent validation (VALIDATED, REJECTED, UNSUPPORTED), scenario
ID and diagnostics: failure_class STRUCTURAL/FACTUAL/UNSUPPORTED, stable reason,
field, safe expected/found, evidence_reference and description. Structural reasons
include MISSING_REQUIRED_FIELD, INVALID_TYPE_FORMAT, UNEXPECTED_FIELD; factual
reasons FACT_MISMATCH, SOURCE_MISMATCH, CLAIM_CONTRADICTION. CLAIM_UNSUPPORTED and
EXPLANATION_UNSUPPORTED indicate lack of support, not proof of falsehood.

Defined variants: online contribution 120.00; offline target missing; online
contribution integer 100; unknown future-return claim 0.08; contradictory target
claim 900.00; and structured NOT_REQUIRED claim contradicting the positive monthly
contribution. The last case changes financial meaning even when its facts retain
100.00. Only closed structured EQUAL/NOT_REQUIRED claims are reasoned about.
Open prose outside independently fixed approved templates is unsupported. This is
not natural-language semantic equivalence, a model quality metric or a classifier.
An adapter cannot approve its own changed prose by returning a validation flag.

Rejected/unsupported output is withheld (empty facts, null explanation); only
safe fixed-fixture diagnostics are returned. The panel offers a closed scenario
selector, explicit status text and diagnostic cards with oracle references. It
does not publish rejected prose as an explanation. Such differences are never
labeled exclusively editorial. Valid R4-G.1 still shows two approved cards with
the original fixed editorial difference. Changing scenario clears previous data;
reselecting the same option preserves its result. Reload restores default VALID.
No Gemini cache, personal Fake explanation, permits or financial storage changed.

Validation: 63 pertinent backend and 51 frontend tests; TypeScript, affected
ESLint, build, Python compile/import and diff checks. Playwright used actual local
HTTP contracts and disposable authentication/SQLite: seven scenarios per viewport
(798x676 and 390x844), loading, unavailable, safe errors and reload; aligned/stacked
cards with no horizontal overflow. External backend sockets and generation methods
were blocked; tests consume no provider quota. See
`evidence/R4_G_2_REJECTIONS_2026-11-03.json`. Human visual acceptance remains pending.

## R4-G.1 — explicitly authorized simulated comparison

On 2026-11-03 the owner expressly authorized only the first functional simulated
R4-G slice: one certified R6.4/R6.5 fixture, pure offline/online simulations,
read-only comparison and E2E. The full R4-G remains execution-not-authorized;
no LIVE, ranking, performance benchmark or permit work is approved by this slice.

The original Planning panel (now extended by R4-G.2 above) is authenticated.
GET `/api/v1/planning/ai-lab/comparison` is available only under exact development
environment AND default-false `PLANNING_COMPARISON_DEMO_ENABLED`. It accepts no
client fixture/data/model selection; R4-G.2 adds only the closed scenario selector above. Production
and disabled configurations refuse with 503/COMPARISON_DISABLED; missing certified
fixture returns 404/COMPARISON_FIXTURE_UNAVAILABLE; unexpected failures return safe
503/COMPARISON_UNAVAILABLE. No financial read session is injected.

Fixture `r4g1.r6_4.required-contribution.v1`, version 1, reproduces the financial
premises and first-Goal oracle in
`test_batch_preserves_order_and_reuses_certified_solver_per_available_goal`
(`tests/unit/test_goal_batch_contribution.py`): fictional initial 0.00, target
1200.00, twelve months from 2026-10-27, nominal zero return. The unchanged
GoalBatchContributionPreviewService/RequiredContributionSolver calculates it
once per process and must return SOLVED/100.00. Failure refuses certification.
This verifies a synthetic calculation path/oracle, not operational Goal ownership
or a signed certificate for real financial data. No test-module import or DB read
is used in the application. The frozen backend-issued fixture is the sole input;
an arbitrary or replaced fixture cannot be supplied to the adapters.

OFFLINE_SIMULATED and ONLINE_SIMULATED are pure functions over that identical
fixture. Both copy the same seven facts. The online simulation appends a fixed
premise/recommendation disclaimer; the sole structured difference is editorial
text, explicitly versioned FIXED_SIMULATION_TEXT_V1. Neither adapter implements
or instantiates a LIVE SDK/client, runtime dispatch or permit. This small pure
service is the comparison boundary; no parallel AI runtime was created.

The panel aligns values, dates, assumptions and provenance side by side; mobile
stacks the cards. “Atualizar comparação” performs GET only. Loading, unavailable
and safe error states clear previous data. No winner, ranking, latency, token or
cost metric is produced. Gemini LIVE/cache, personal Fake explanation and
CACHE_LOCAL_BEST_EFFORT are separate and unchanged.

35 pertinent backend and 42 frontend tests passed, as did Python import/compile,
TypeScript, affected ESLint, build and diff checks. Playwright verified ready,
loading, missing-fixture and controlled-error states at 798x676 and 390x844;
desktop cards align, mobile stacks, neither viewport overflows horizontally.
External sockets and provider generation methods were blocked in the disposable
E2E environment. The historical expiry test was stabilized to enable its fake
clock before mounting; no existing expiry behavior changed. Evidence:
`evidence/R4_G_1_SIMULATED_2026-11-03.json`. Human acceptance remains pending.

## Planning-04 expiry presentation correction — 2026-11-03

The existing recovery UI now removes displayed content when its backend-provided
expiry timestamp is reached. It also checks on return to a visible browser tab,
and cleans the timer/listener when the result changes or the component unmounts.
The message describes the indicated deadline and offers manual read-only lookup;
it does not assert a new server decision based on the browser clock. The server
remains authoritative for 200/410/404 and CACHE_LOCAL_BEST_EFFORT is unchanged.
No automatic lookup, dispatch, permit mutation or financial computation is added.

This is maintenance of the existing ephemeral recovery contract, not execution
or closure of R4-G. R4-G remains explicitly execution-not-authorized. The previous
UI could keep the approved content visible beyond its indicated availability
until another lookup; the correction makes that state explicit without retaining
or inventing a replacement response.

18 component tests, TypeScript, affected ESLint and build passed. Playwright used
the real authenticated endpoint with a deliberately short-lived backend cache
fixture (explicitly simulation, not a new audited Gemini generation), blocked
provider methods and disposable auth/storage. Current desktop 798x676 and mobile
390x844 verified recovery, automatic removal, manual lookup/loading, 410 and 404;
mobile had no horizontal overflow. No backend functional change or LIVE call.
Evidence: `evidence/PLANNING_LAB_EXPIRY_UI_2026-11-03.json`. Human acceptance remains pending.

## Planning recovery acceptance — CACHE_LOCAL_BEST_EFFORT

The initial multi-worker policy is **CACHE_LOCAL_BEST_EFFORT**. The existing
ApprovedLabResponses singleton belongs to one process only. An approved response
can be retrieved in that process for up to ten minutes, subject to capacity
eviction. Capacity is 128 entries per process, not a shared deployment limit.
A request routed to another worker may legitimately return 404 even
while the original worker still has the response. Expiry can yield 410 once
while distinguishable; removal or restart yields 404. No affinity, cross-worker
availability or durable recovery guarantee is made. These states never authorize
generation, renew a permit, call a provider or reconstruct content from audit.
No distributed store or operational SQLite change is required for this policy.

Acceptance was checked against functional commit
`5f06736b4e322a4d9290daed0d242d1e21e472e9`. The existing Planning-04 evidence's
59 backend / 38 frontend tests and 12 scoped Playwright checks remain historical
validation, not newly rerun results. A targeted additional test verifies two
independent worker stores, miss in the second worker, retention in the first,
expiry and subsequent absence. The seven existing cache/HTTP checks are rerun
with it. No application behavior changed, no LIVE call was made and the old
Gemini response remains unavailable rather than reconstructed.

Human acceptance is **PENDING OWNER CONFIRMATION**. Review the recorded synthetic
Planning demonstration and confirm: recovered/simulated/real-provider labels are
unambiguous; reload recovers only within validity on the same process; missing or
expired content is understandable; and consultation is clearly distinct from a
new generation and the personal Fake explanation. Prior automated visual evidence
is scoped and cannot substitute for that decision. This task does not authorize
another LIVE generation to obtain a human-acceptance screenshot.

## R6-AI-PLANNING-04 — read-only temporary retrieval

Authenticated GET `/api/v1/planning/ai-lab/gemini-explanation/latest` returns only
the caller's most recent backend-approved synthetic response. Exact development
environment and the laboratory flag are required; no inference permit is loaded
or renewed. The handler has no SDK, provider, Engine, financial session or audit
sink dependency. Reads never reconstruct output from audit metadata or dispatch.

After the existing runtime confirms final audit and factual validation, the
generation composition inserts a defensive serialized copy in a separate
process-memory store: at most 128 identities, one response each, fixed ten-minute
TTL, lazy expiry removal and oldest-insertion eviction. Owner-bound ephemeral HMAC
detects inconsistent content/references; retrieval returns a fresh copy. Technical
operation ID, opaque final audit event reference, fixture/model, validated content,
sources and approval/expiry timestamps are preserved without exposing user IDs or
audit secrets. This cache does not change operational audit retention.

200 returns approved content; 401 requires authentication; 404 means absent,
evicted or process state lost; 410 is returned when an existing expired entry is
first encountered, then removed; 503 covers disabled/production or integrity
failure. Missing responses cannot identify other users. The same-process limit
means workers do not share content; restart loses it permanently. There is no
restore, replay or regeneration. The historical LIVE response was not retained
by the old backend and is not imported from its evidence; only future approved
responses enter this cache.

Planning automatically attempts retrieval on mount and offers “Consultar última
explicação”. Recovered output is labeled as recovered without new generation and
shows expiry. Reads remain available without generation authorization; generation
controls require their independent status/permit. Identity/session remount clears
displayed content, requests use abort/session guards and stale responses are
discarded. No response is written to browser storage or URL. Personal projection
explanation remains Fake-only and separate.

Verification: 59 pertinent backend and 38 frontend tests; scoped Playwright checks
covered retrieval/reload, two fictional identities, expiry and simulated memory
loss, unavailable errors, independent Fake output and responsive layout observation.
One mock generation prepared the fixture; its count stayed one after all reads.
Zero LIVE calls. Evidence: `evidence/R6_AI_PLANNING_04_2026-11-03.json`.

## R6-AI-PLANNING-03-LIVE — bounded acceptance, 2026-11-03

The existing pilot at application SHA `3ff3ee426019e524bdc13a413b27d5cb45ad4d0d`
passed 17 browser Playwright E2E checks across approved, adulterated and audit-failure
MockTransport scenarios. External sockets were blocked in those simulations.
The audit failure produced zero generation requests; duplicate execution and
consumed-permit reload were blocked. The personal Fake explanation remained independent.
No application code or validator changed; the historical 244 tests were not rerun.

The owner supplied a current visual declaration of effective-key/project match,
Free Tier, no known paid-billing change and available Flash-Lite quota, and explicitly
authorized one free synthetic generation. Attribution: **CURRENT OWNER-REPORTED
MANUAL PASS — NOT DIRECTLY OBSERVED BY AGENT**. A new private 25-minute permit,
principal allowlist, independent audit keys and persistent one-use journal were
explicitly provisioned outside the repository after that reply. No expired permit
was renewed or reused. The existing configured_lab/permit/runtime remained authoritative.

Exactly one LIVE generation was triggered by consent and the actual Planning button,
through the existing authenticated endpoint and R4 flow. Model/version:
`models/gemini-3.5-flash-lite` / `gemini-3.5-flash-lite`; provider HTTP 200,
provider latency 1737 ms, 218 input + 205 output = 423 tokens; thinking usage not
reported. JSON, schema, exact facts/horizon, sources and finite-language grounding
passed unchanged. The real approved response, model, sources, BRL amounts,
limitations and metrics were directly verified in the interface without another
dispatch. The second-generation button remained blocked. No retry/fallback/tools.

The HMAC audit recorded INTENT then RESULT with no unresolved operation; an
independent read-only reopen after shutdown verified integrity and journal consumption.
The dedicated auth/audit SQLite and SDK overlay were disposable; operational SQLite,
Engines, Pierre and certificates were untouched. The normal frontend build was restored
and dedicated processes stopped. Free Tier is owner-confirmed; no invoice or independently
measured zero charge is claimed. This verifies this closed synthetic fixture only.

This supersedes the LIVE-blocked status of the initial Planning-03 checkpoint below;
original evidence is preserved. Evidence and complete E2E coverage:
`evidence/R6_AI_PLANNING_03_LIVE_2026-11-03.json`. Any new generation needs fresh
explicit authorization and a new valid permit. Personal Planning remains Fake-only,
LOCAL_ONLY remains default, production AI is disabled, and real financial data is
not authorized for Gemini. This is scoped agent visual validation, not broad human
acceptance, Copilot/Advisor completion or R4-F closure.

## TSK-R6-AI-PLANNING-03 — independent synthetic Gemini pilot (2026-11-03)

Implemented an independent Planning panel and authenticated GET/POST
`/api/v1/planning/ai-lab/gemini-explanation`. POST accepts ONLY
`{"explanation_requested":true,"consent":true,"consent_version":"planning-gemini-synthetic-v1"}`.
Strict booleans, explicit action, fixed consent version and extra-field rejection
exclude prompts, results, account IDs, tools and model selection. GET exposes
only fixed fixture metadata and whether the single authorization is consumed.
No financial read-session dependency is added.

Server gates: exact development environment, separate default-false
`PLANNING_GEMINI_LAB_ENABLED`, private permit configuration, authenticated
principal allowlist, explicit request consent and unexpired authorization.
The only model is `models/gemini-3.5-flash-lite`. Existing GeminiAIProvider,
laboratory_request/runtime, R4 guard, SQLiteDemoAuditSink and unchanged
compact validate_fixture perform REMOTE_ONLY dispatch after durable INTENT,
canonical validation, exact value/source/finite-language validation and final
audit. No final audit means no approved output. No retry, fallback, grounding,
other tools or personal Planning result reaches Gemini. LOCAL_ONLY stays the
application default. ExplainCertifiedPlanningScenario and remote_planning_disabled
are unchanged.

The fixture is synthetic.planning.fixture-v1 from ollama_synthetic_demo:
50000.00 initial, 1000.00 monthly, 120 months, supplied final 170000.00.
It is an approved laboratory fixture, NOT a complete ForwardProjectionEngine
projection. The model copies/interprets supplied facts; it calculates nothing.
Any invented prose number, amount or source rejects the entire output.

A separate SQLite one-use journal uses synchronous=FULL and an atomic conditional
UPDATE/commit before any catalog/generation I/O. The journal is explicitly
provisioned once; HTTP never creates/replaces it. Missing/corrupt state refuses
execution. The claim survives errors, cancellation, timeout, concurrent workers
and restart. Even failure before dispatch conservatively consumes the attempt.
No replay/reset/retry endpoint exists. Read-only status does not consume it.
The HMAC audit remains independent. This is a local private laboratory boundary;
an operator with file write access could manipulate the journal. Production
ACL/key/retention/recovery approval and tamper-resistant permit lifecycle remain
pending. Never delete/reprovision the journal to retry the authorized task.

Private setup uses a pre-existing verified disposable root outside this checkout
(backend.database.disposable). PLANNING_GEMINI_LAB_PRIVATE_FILE points to an
unversioned private JSON there, alongside audit-private.json and the provisioned
planning-gemini-one-use.sqlite. Schema: project="Default Gemini Project",
model_id="models/gemini-3.5-flash-lite", allowed_user_ids=[authorized server UUID],
expires_at=aware ISO UTC within 30 minutes, and explicit owner-attested booleans
key_match_confirmed, free_tier_confirmed, billing_unchanged_confirmed and
free_model_eligible. All must be true. These declarations must describe verified
conditions; do not manufacture them from API-key presence. Use the existing
private audit configuration loader and provision_synthetic_journal exactly once
under a fresh explicit owner authorization. No HTTP auto-provisioning exists.

Credential origin is exclusively root .env GEMINI_API_KEY, passed explicitly to
the existing SDK. A divergent inherited GEMINI_API_KEY is rejected.
GOOGLE_API_KEY does not override the explicit credential. No key, key fragment
or credential fingerprint is logged/persisted. GeminiFreeTierLabPermit binds
that credential/model in memory and expires; cached HTTP instances also enforce
expiry for every request. Configuration is server-private, never browser storage.

The panel shows privacy disclosure, fixed data, online model and consent before
enabling generation. Loading prevents duplicate clicks; errors distinguish quota,
timeout, authorization, model, audit, validation, disabled and consumed states.
Only approved Gemini/VALIDATED responses render. A session change remounts it.
"Parar de aguardar" stops browser waiting; an already dispatched server generation
can continue to its audited completion, and the permit remains consumed.
Simulation responses carry simulation=true and are explicitly labeled as
transport simulation, never a real Gemini generation. Model/version, provider
latency and token metrics remain provider-reported, not quality or invoice proof.

Reproduce the visual test with ZERO remote calls using the existing isolated CLI:

```powershell
.\.venv\Scripts\python.exe -m backend.integrations.ai.planning_explanation_ui_demo --gemini-lab-mock approved
# In frontend, using the isolated backend:
$env:NEXT_PUBLIC_API_URL='http://127.0.0.1:8082/api/v1'
npm.cmd run build
npm.cmd run start -- --hostname 127.0.0.1 --port 3002
```

Use the fictional login already documented below. The CLI never enables LIVE.
Stop that backend and start a fresh `--gemini-lab-mock rejected` for deliberate
amount corruption, or `audit` for an audit-write failure; reauthenticate because
each disposable auth store/key is fresh. Do not restart/reprovision a LIVE permit.
The SDK is the existing pinned google-genai==2.34.0; this execution restored it
only in a temporary .pytest_tmp/gemini-sdk-03 overlay, leaving the main .venv
unchanged; the overlay was removed after verification. Reproduction requires
the pinned SDK in an authorized environment. For a private root inherited by a
new process, supply its existing creation descriptor through
FINANALYTICS_DISPOSABLE_ROOT as required by backend.database.disposable; HTTP
does not adopt arbitrary directories or create new permit roots.

LIVE was BLOCKED in this task: no current private account-scoped permit/allowlist
was configured; current billing continuity was not independently established.
The owner's prior project/Free Tier visual confirmation remains owner-reported,
not newly observed. Official pricing checked on 2026-11-03 lists Standard input
and output free for this model:
https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite .
That public tariff does not prove the account's current billing state or quota.
No LIVE attempt was made; no latency/tokens/invoice or real fidelity is invented.
The one task authorization was not dispatched.

Direct browser checks verified fixed-data disclosure/consent, simulated approved
output, BRL values, sources, metrics, consumed-button state, financial rejection
without rejected content, and independent Fake projection/explanation (62000.00).
This is scoped desktop visual validation, not exhaustive responsive/human acceptance.
Evidence: evidence/R6_AI_PLANNING_03_2026-11-03.json. No real financial data,
operational SQLite, Pierre, Engines, migrations, push or deployment was used.


**Status:** `PLANNING EXPLANATION HTTP/UI IMPLEMENTED / DEVELOPMENT DEMO ONLY / FAKE PROVIDER; OPERATIONAL AI DISABLED`

**Date:** 2026-11-03 — TSK-R6-AI-PLANNING-02 guarded demonstration in the existing Planning UI

**Canonical responsibility:** current AI-runtime truth, AI authority/privacy
boundaries, and high-level provider/tool direction. Phase 10.R4 owns the exact
runtime and implementation contract.

## 1. Verified current state

### TSK-R6-AI-PLANNING-02 — guarded Planning demonstration UI

The existing `/planning/projection` and Planning Simular capability now support
an explicitly enabled development demonstration. The strict server gate is
`ENVIRONMENT=development` AND `PLANNING_EXPLANATION_DEMO_ENABLED=true`; the flag
defaults false. Only USER_PROVIDED_SCENARIO projections receive a reference.
Goal and portfolio sources are ineligible for the demonstration. Neither a flag
in the browser nor an API key can enable execution. Production requests return
503/DEMO_DISABLED, including references issued before a configuration change.

**Trusted transfer:** the backend source bridge invokes the unchanged injected
ForwardProjectionEngine once, receives that exact immutable result, and captures
the minimized receipt before serializing the normal response. No result JSON is
accepted back for certification, and explanation does not recalculate. Manual
inputs are ASSUMPTION (`planning.manual.inputs`), not observed or automatically
classified synthetic; output is DERIVED (`planning.forward-projection`). Only
fictitious manual values may be used for this development demonstration.
Original assumptions, source type/observation timestamp, date/period, calculation
and rule versions are retained in the principal-bound snapshot. Raw source-table
names and personal/account identifiers are omitted from provider context.

The additional optional `explanation_reference` contains `reference`, `issued_at`
and `expires_at`. It is omitted when unavailable, preserving the legacy projection
JSON and calculation values. The 256-bit random reference is stored only as a
hash in a process-local store of at most 128 immutable receipt entries, bound to
authenticated owner, five-minute expiry and a SHA-256 digest of the certified
snapshot/provenance. No JWT_SECRET/signing key is reused. Losing state, restarting,
changing the token or eviction yields a refusal, never recertification or replay.
Context tampering fails digest verification; client-supplied altered financial
JSON is rejected outright. A reference always identifies the original server
result; it cannot certify edits to a browser-side result object. Multi-worker
affinity/shared storage, persistence and operational use are not provided.

**HTTP contract:** authenticated `POST /api/v1/planning/projection/explanation`
accepts only `{"reference":"<43-character opaque reference>","explanation_requested":true}`.
Unknown fields and missing/negative/nonboolean action are refused. Identity comes
from the existing authentication dependency. The endpoint resolves ownership,
expiry and integrity, then calls the existing ExplainCertifiedPlanningScenario,
LOCAL_ONLY guard, confirmed durable INTENT, exact Fake Provider, canonical/factual
gates and final audit. Only then does it return status APPROVED, demonstration
true, provider/model IDs, VALID/VALIDATED summary and approved structured content.
No financial read-session dependency is used by the explanation endpoint.

Safe failures contain only `detail.code`: 404 REFERENCE_NOT_FOUND (including
restart/eviction), 410 REFERENCE_EXPIRED while the entry remains present,
403 REFERENCE_OWNER_MISMATCH or AUTHORIZATION_DENIED, 409 REFERENCE_INVALID,
422 EXPLANATION_REJECTED or strict request validation, 503 AUDIT_UNAVAILABLE,
DEMO_DISABLED or EXPLANATION_UNAVAILABLE. A failed final audit withholds success
and leaves a recoverable unresolved intent. There is no retry/fallback or remote
provider/model selector. The shared HTTP client retains only these allowlisted
codes, never arbitrary error content.

**Interface:** the existing result area offers “Explicar este resultado” only for
an eligible server-issued reference. It shows “Demonstração — explicação simulada
e validada”, approved Portuguese summary, money formatted by planningLocale,
horizon/date, contribution, return/inflation if supplied, nominal/real basis,
sources and limitations. It explicitly says no real AI model executes. Reference,
results and explanation remain component memory only; no new browser storage.
The reference is omitted from the existing “Mostrar na Visão Geral” transfer.
Editing parameters removes the explanation/action and marks the old result;
reverting edits does not resurrect the old explanation. Abort/sequence checks
discard late responses, and identity/token changes remount a fresh session.
Loading, validated, changed, expired/missing, foreign owner, denied, audit failure,
rejected and disabled states have accessible status/alert messages. Rejected
content is never rendered. The backend remains the factual authority; frontend
formatting introduces no calculation or extra factual validator.

**Reproduce without the operational SQLite:** from repository root, start the
existing FastAPI application on loopback with a newly generated private JWT secret,
disposable auth SQLite (one fictional user and empty Goal table), independent
disposable audit keys/store, no ledger certificate and no real provider:

Defina uma senha **sintética e temporária** de 16–72 bytes apenas na sessão de
teste. O backend e os scripts E2E devem receber o mesmo valor por
`FIN_SYNTHETIC_DEMO_PASSWORD`; não use senha operacional nem grave o valor no Git.

```powershell
$env:FIN_SYNTHETIC_DEMO_PASSWORD = Read-Host 'Senha sintética temporária (16-72 bytes)'
.\.venv\Scripts\python.exe -m backend.integrations.ai.planning_explanation_ui_demo
```

In a second terminal:

```powershell
cd frontend
$env:NEXT_PUBLIC_API_URL='http://127.0.0.1:8082/api/v1'
npm.cmd run build
npm.cmd run start -- --hostname 127.0.0.1 --port 3002
```

At `http://127.0.0.1:3002/login`, use the exclusively fictional disposable account
`planning-demo@example.test` and the temporary synthetic password entered above,
then visit Planning. If an E2E script runs in another terminal, provide the same
synthetic value through `FIN_SYNTHETIC_DEMO_PASSWORD` in that terminal.
Enter 50000.00 BRL initial wealth, 1000.00 BRL monthly contribution, assumed
annual return zero, and 12 months. The Engine result is 62000.00 BRL. Request the
explanation, then edit the horizon and verify invalidation. To reproduce audit
failure, stop this dedicated backend and restart the same command with
`--audit-failure`; authenticate again because every process has a fresh JWT key
and no old result reference survives. The flag affects only this isolated CLI,
not application configuration or a public fault-injection endpoint. Stop only
these dedicated processes afterward. No migration or existing table is changed.

Direct browser observation on 2026-11-03 verified login, manual calculation,
validated explanation, BRL formatting, assumptions/sources/limitations, removal
after editing to 24 months, and the controlled audit-failure alert with no
published explanation. The observed viewport was 749 x 611; this is scoped visual
validation, not an exhaustive responsive/accessibility matrix or owner acceptance.
Screenshots were inspected in the browser tool. Technical evidence is in
`evidence/R6_AI_PLANNING_02_2026-11-03.json`.

Final verification: **237 backend tests + 181 relevant frontend tests = 418
passed**; TypeScript, affected ESLint and the 38-route Next.js build passed.
Three preexisting Pydantic deprecation warnings remain in Pierre models; no
Pierre code was changed. The dedicated browser tab and loopback demo processes
were closed. A final build used the original frontend configuration after the
temporary isolated API URL override; no .env or default deployment setting changed.

Remaining gates for real AI include authorized provider/model quality and privacy,
real-data ownership/minimization/freshness, purpose-bound consent UX, approved
operational audit ACL/key/retention/recovery and result-reference deployment
lifecycle. This task does not activate Gemini/Ollama, Copilot, Advisor, automatic
insights or close R4-F. Existing Gemini evidence is unchanged; no new generation.

### TSK-R6-AI-PLANNING-01 — certified Planning explanation

`ExplainCertifiedPlanningScenario` is a read-only internal application use case,
not an HTTP endpoint or frontend feature. It receives an opaque in-process
`CertifiedPlanningScenario` receipt from `PlanningScenarioCertification`.
The source bridge invokes the existing `ForwardProjectionEngine` once with typed
synthetic Planning facts/assumptions and immediately issues a principal-bound,
immutable minimized snapshot. The explanation never recalculates anything.
There is no `certify(frontend_json)` or public `certify(result)` path: a manually
constructed/copied receipt, dictionary, other issuer or different user is refused.
Receipt registration is weakly held in memory and does not survive restart.
This is a trust boundary within trusted backend code, not a cryptographic
financial certificate or a substitute for authenticating future HTTP callers.

Accepted sources are `synthetic.planning.inputs` (explicit synthetic assumptions),
`planning.forward-projection` (DERIVED output under ADR-020), and
`synthetic.planning.availability` (an explicitly incomplete result). Only synthetic
USER_PROVIDED_SCENARIO wealth is admitted now. No Goal, portfolio, ledger, Pierre,
account or operational read session is accessed or admitted by this bridge.
Existing ownership-certified readers remain the authorities for future real-data
integration; attaching a user ID/source label is insufficient to activate them.
`forward-projection-explanation-v1` versions this snapshot/rendering contract;
`ADR-020` identifies calculation rules without inventing an Engine release number.

The minimized context carries scenario ID, calculation/rule versions, reference
date, actual last period, horizon, explicitly synthetic BRL basis, exact Decimal
strings for initial/final wealth, contributions and projected growth, assumption
echo, completeness and authorized source references. No monthly series, raw
description, source-table name, account/person identifiers or arbitrary free text
crosses into the provider context. Context is labeled `UNTRUSTED_DATA`.
Premises remain hypotheses, including return and any supplied inflation; no
return, inflation, contribution or exchange conversion is invented.

The explanation uses an **evidence-bound Portuguese representation**, reconciled
on 2026-11-18 for the expressly authorized offline Gemini composition above.
Structured scenario facts and references retain exact equality. The summary can
use finite, dynamically evidence-derived phrasings with equivalent monetary/time
display. Financial meaning remains canonical; mandatory assumptions/limitations
may be reordered. Unrecognized prose, additional calculations, rates, sources,
assumptions and recommendations are rejected in full.
Money is formatted directly from finite Decimal without float, rounding or new
arithmetic. An incomplete result publishes only an insufficiency explanation,
empty values/assumptions and the availability reference; it supplies no guessed
amount or horizon. This constrained rendering is intentional, not open-ended
financial reasoning or broad model certification.

The existing R4 runtime now accepts an additive, synchronous application factual
gate after canonical validation and before final audit. A failure records FAILED
and publishes nothing. A passed gate sets the existing validation summary to the
new additive `FactualValidationStatus.VALIDATED` value and removes the contradictory
NOT_PERFORMED warning. With no gate, R4-A keeps its existing NOT_PERFORMED behavior.
VALIDATED means matching this finite evidence contract, not universal factual
validation. Missing durable INTENT confirmation prevents any dispatch. Failed
final audit withholds even a valid explanation and leaves an unresolved intent
for read-only recovery; restart never replays it automatically. Cancellation
before intent causes zero dispatch; cancellation after dispatch records CANCELLED.

Default execution remains **Fake, LOCAL_ONLY**, with no tools, fallback or HYBRID.
The explicit offline factory above adds SDK simulation with synthetic P5.
Any actual remote Planning composition remains refused.
`PlanningRemoteConsent` binds the existing R4 decision to authenticated scope,
purpose, FINANCIAL classification, policy version and expiry. Missing consent is
ABSENT, an explicit negative decision is DENIED, and a grant is valid only after
all binding checks. Valid consent alone cannot enable actual remote execution.
An API key is irrelevant to consent and is never loaded by this use case.
Default context remains FINANCIAL. Only the explicit, verified SDK simulation
can use INTERNAL for certified synthetic context under the remote lab policy.

Run from repository root, with the existing Python environment (no SDK required):

```powershell
.\.venv\Scripts\python.exe -m backend.integrations.ai.planning_explanation_demo
```

Scenario A computes fictitious initial wealth `50000.00`, monthly contribution
`1000.00`, assumed annual return `0.00` and 12 months using Planning. It publishes
the Engine's exact `62000.00` final wealth in Portuguese with assumptions,
limitations and sources. Scenario B changes the prose amount to `63000.00` while
leaving structured facts intact; it is rejected with OUTPUT_SOURCE_INVALID.
Both traverse the same guard, canonical/factual validation and disposable SQLite
INTENT/RESULT audit. No operational financial database or network is used.

Validation: **36 focused explanation tests + 149 affected R4 regressions + 116
Planning projection/assumption/read-foundation regressions = 301 passed**.
The two-scenario executable demo also passed. Remaining activation work includes
the specific Planning UI/API contract, trusted transfer of an already computed
result, real-data ownership/minimization/freshness, consent UX, validated local
provider capability, and approved operational audit key/ACL/retention/recovery
policy. This delivers no Copilot, operational Advisor, automated insights,
real-data Gemini authorization or R4-F closure. Qwen remains in backlog.

### Gemini evidence reconciliation — two distinct bounded rounds

The verified local ancestry is `2938486 -> b61a0bb4 -> 4f80dea8`; both later
commits are preserved. The original evidence files remain unchanged. U1 was
added in `b61a0bb4`, completed at `2026-11-02T06:33:11.024521+00:00`, and refers
to disposable store `finanalytics-disposable-k8_q5sxp`. The explicitly authorized
REPEAT was added in its descendant `4f80dea8`, names `b61a0bb4` as its baseline,
completed at `2026-11-03T01:25:38.603808+00:00` (2026-11-02 in America/Bahia),
and refers to distinct store `finanalytics-disposable-vfsbx5lo`. Separate round
markers, baselines, execution timestamps, audit locations and differing metrics
support **two rounds of three attempts**, not revisions or duplicated counts.
No new generation was used for this reconciliation.

In each original report 3.5 Flash-Lite and 2.5 Flash are WORKING on the finite
synthetic fixture. 3.8 Flash is UNAVAILABLE: HTTP 503/PROVIDER_OVERLOADED in U1,
HTTP 504/TIMEOUT in REPEAT. These are distinct attempt outcomes, not a conflict
to resolve by replacing either observation. Neither report authorizes processing
real financial data remotely; the owner's project/Free Tier match retains its
user-reported attribution. Full individual results follow below.

### TSK-R4-E-LIVE-U1 explicitly authorized repeat — 2026-11-02

The owner explicitly requested another bounded round after checkpoint
`b61a0bb4a69e07c9d9e3e262ee98011cdec947db`. The prior round and its evidence below
remain unchanged. This round made exactly three new generation attempts, one per
model in the same order, with the unchanged compact synthetic fixture, guard,
durable audit and strict validators. No adapter/runtime changes or test reruns
were required. Across the two completed rounds there have been six generation
attempts; this request authorizes no automatic continuation.

Effective configuration was rechecked: exactly one root `.env` GEMINI_API_KEY,
no process GEMINI_API_KEY, and no GOOGLE_API_KEY in either location. The key is
passed explicitly to the SDK. The owner's prior local visual key/project match
and Free Tier confirmation were reused, with **USER-REPORTED MANUAL MATCH — NOT
DIRECTLY OBSERVED BY AGENT** attribution. No OAuth lookup, price research,
credential output/fingerprint persistence or billing change was performed.

| Exact model | HTTP | Total latency | Input / output / thinking tokens; total | JSON / schema / values / sources / grounding | Status |
|---|---:|---:|---|---|---|
| `models/gemini-3.5-flash-lite` | 200 | 2070 ms | 218 / 171 / not reported; 389 | PASS / PASS / PASS / PASS / PASS | WORKING |
| `models/gemini-3.8-flash` | 504 | 19530 ms | not reported | NOT_TESTED | UNAVAILABLE (`TIMEOUT`) |
| `models/gemini-2.5-flash` | 200 | 2913 ms | 218 / 171 / 322; 711 | PASS / PASS / PASS / PASS / PASS | WORKING |

Provider-only latencies were 1712, 19155 and 2563 ms respectively. The 504 is
an observed HTTP response, not a successful generation or financial validation.
No retry or fallback occurred. All three durable INTENT/RESULT pairs passed
read-only reopening and chain verification, with zero unresolved intentions.
Only minimized metadata is retained in
[R4_E_LIVE_U1_REPEAT_2026-11-02.json](evidence/R4_E_LIVE_U1_REPEAT_2026-11-02.json).

3.5 Flash-Lite remains the provisional technical candidate: both successful
models passed the same strict finite fixture, with fewer reported total tokens
for 3.5 (389 versus 711), owner priority and lower observed latency. These two
samples per passing model do not establish general financial fidelity or
operational suitability. Expected token charge is zero under the owner-confirmed
Free Tier condition; invoices and remaining account quotas are not observable
from these responses. Billing was unchanged. REMOTE_ONLY was laboratory-only;
LOCAL_ONLY, operational AI, Pierre and the financial database remain unchanged.

### TSK-R4-E-LIVE-U1 effective-key verification — 2026-11-02

The effective laboratory loader uses **GEMINI_API_KEY from the root `.env`**:
there is exactly one definition, no process-environment GEMINI_API_KEY, and no
GOOGLE_API_KEY in the process or root `.env`. The loader gives process
GEMINI_API_KEY precedence over root `.env` only when populated and passes the
chosen key explicitly into `genai.Client(api_key=...)`. GOOGLE_API_KEY is not a
fallback in this code path. No duplicate/divergent configured key was detected;
no credential value, fragment or fingerprint was output or retained.

The browser access host is unavailable and native Chrome read approval timed
out. The owner then explicitly confirmed, after local comparison, that **this
same root `.env` key belongs to Default Gemini Project**. Provenance is
**USER-REPORTED MANUAL MATCH — NOT DIRECTLY OBSERVED BY AGENT**. Together with the
owner's previously supplied Free Tier/quota confirmation, this authorized only
the bounded synthetic experiment. It is not an independent invoice/IAM audit.
No OAuth lookup, gcloud installation, IAM/billing change or repeated price
research was performed. No secret or key fingerprint was shared or persisted.

One integration adjustment was necessary: the adapter's previous unconditional
LIVE refusal now accepts an explicit in-memory `GeminiFreeTierLabPermit`, bound
to the effective credential, exact project/owner confirmation, expiry (at most
30 minutes) and the three fixed model IDs. One shared permit consumes one attempt
per model across provider instances and cannot authorize a fourth model or retry.
No environment enable flag, operational configuration, runtime, guard, audit,
fixture or financial validator was replaced or relaxed. The original SDK-free
and missing-permit fail-closed paths remain. Safe validation-field metadata is
preserved so values, sources and grounding failures remain distinguishable.

**Exactly three real generation attempts** ran in the authorized order, with
REMOTE_ONLY laboratory policy, no tools/grounding, one SDK attempt and no fallback.
The existing compact fixture and strict numeric/source/Portuguese sentence gate
were identical for all models. The 3.8 HTTP 503 was recorded without retry; the
next model was a separately authorized independent test, not fallback.

| Modelo exato | HTTP | Latência total | Tokens entrada / saída / raciocínio; total | JSON / schema | Valores | Fontes / grounding | Status |
|---|---:|---:|---|---|---|---|---|
| `models/gemini-3.5-flash-lite` | 200 | 1736 ms | 218 / 171 / não informado; 389 | PASS / PASS | PASS | PASS / PASS | WORKING |
| `models/gemini-3.8-flash` | 503 | 2586 ms | não informados | NOT_TESTED | NOT_TESTED | NOT_TESTED | UNAVAILABLE |
| `models/gemini-2.5-flash` | 200 | 2853 ms | 218 / 171 / 309; 698 | PASS / PASS | PASS | PASS / PASS | WORKING |

Versions returned for successful generations were `gemini-3.5-flash-lite` and
`gemini-2.5-flash`. Latency covers guard, audit, SDK, validation and final audit;
provider-only latencies were 1687, 2535 and 2702 ms respectively. No reasoning
token count was returned for 3.5; it is not reported as zero. No usage was returned
for the 503. Remaining account quota is not observable here; only one generation
attempt per model and the returned token counts are recorded.

The initial technical candidate is **3.5 Flash-Lite**: it passed the same strict
financial gate as 2.5, has owner priority, and used fewer reported total tokens
(389 vs 698), with lower observed latency in this single sample. This is not a
statistical quality/availability ranking or production model approval. Both
WORKING labels apply only to this finite synthetic fixture.

Free Tier condition is **confirmed by owner**, with no paid use authorized and
no billing setup/change. Expected token charge under that confirmed condition
is zero; Gemini responses do not expose an independently verified invoice.
All three operations have confirmed durable INTENT and final RESULT records;
post-execution read-only reopening verified integrity and no unresolved intents.
Private audit configuration/stores remain in the dedicated disposable location
identified only by basename in the minimized evidence. No API key was copied.

**40 pertinent tests passed** for the permit, guard/audit failures, strict values/
sources, SDK errors/no retries, cancellation and closure. The 209-test suite was
not repeated. The prior blocked-attempt evidence is preserved, and actual metrics
are in [R4_E_LIVE_U1_2026-11-02.json](evidence/R4_E_LIVE_U1_2026-11-02.json).
Real financial transmission, operational SQLite access, Pierre changes and
operational AI activation remain zero. No further generation is authorized by
this completed round.

```text
GEMINI KEY PROJECT = VERIFIED BY OWNER LOCAL VISUAL COMPARISON
R4-E LIVE = 3 BOUNDED FREE-TIER ATTEMPTS / COMPLETED
FINANCIAL FIDELITY = MEASURED ON UNCHANGED SYNTHETIC FIXTURE
REAL FINANCIAL DATA = ZERO
OPERATIONAL AI = NOT ACTIVATED
```

### TSK-R4-E-LIVE initial verification attempt — 2026-11-02 (historical, superseded by U1)

The owner's AI Studio Free Tier confirmation for `Default Gemini Project` and
the nonzero project quota table for the three selected models are accepted as
**USER-REPORTED / NOT DIRECTLY OBSERVED BY AGENT**. No repeat pricing research or
repeat request for that confirmation was made. This does not independently bind
the root `.env` key to that project or establish remaining quota for the key.

One read-only official `keys.lookupKey` request returned **HTTP 401**; no Google
Cloud ADC/OAuth or gcloud configuration is available. The native Chrome read
approval timed out, so AI Studio project/key metadata could not be observed.
The [official lookup contract](https://docs.cloud.google.com/api-keys/docs/reference/rest/v2/keys/lookupKey)
requires OAuth and `apikeys.keys.lookup` permission. The HTTP 401 belongs to
metadata lookup, not to any Gemini generation or financial-validation result.

LIVE alone is blocked before generation: **0 generation calls**, all three
models BLOCKED, no latency/token/fidelity measurements or technical winner.
No code, guard, billing, dependency, financial database, Pierre certificate,
privacy default or operational endpoint changed; the 209 tests were not repeated.
Evidence is [R4_E_LIVE_2026-11-02.json](evidence/R4_E_LIVE_2026-11-02.json).
The missing prerequisite is read-only metadata access that can match the key to
the already owner-confirmed free project. No new Free Tier confirmation is needed.

### TSK-R4-E Gemini adapter — 2026-11-02 (implementation checkpoint before LIVE-U1)

One `GeminiAIProvider` now implements the existing asynchronous `AIProvider`
port using official `google-genai==2.34.0` (Python >=3.11, Python 3.14 supported).
`requirements.txt` replaces the unused legacy `google-generativeai` declaration;
the historical empty Gemini scaffolds remain unused. No competing integration
is added. The main `.venv` remains unchanged, including its passive legacy
package; validation used an isolated SDK overlay with the existing pinned
httpx/pydantic/requests versions. Resolved package evidence is
[`R4_E_SDK_VALIDATION_2026-11-02.json`](evidence/R4_E_SDK_VALIDATION_2026-11-02.json).
This is SDK/affected-runtime validation, not a full application environment rollout.

The real `models.list` query succeeded with the key explicitly authorized in the
root `.env`; only presence was reported. The key never enters output, evidence,
audit, context or prompts. The snapshot contains **46 generateContent entries**;
**17 names pass the text-model name screen**, which alone is not modality,
structured-output, generation-availability, account-quota or free-tier proof.
Full exact names, display names, versions, actions and reported limits are in
[`R4_E_GEMINI_CATALOG_2026-11-02.json`](evidence/R4_E_GEMINI_CATALOG_2026-11-02.json).
SDK pagination is tested; the catalog iterator follows pages and refuses overflow
rather than certifying a partial snapshot. Images/audio/video/Live and ambiguous
names are excluded from generation candidates. Catalog visibility is DISCOVERED;
it never confers WORKING.

**LIVE generation is blocked, not waived:** no account-scoped project identity,
billing attachment/tier and remaining free quota could be verified from this
credential/catalog. [Billing status](https://ai.google.dev/gemini-api/docs/billing)
and [active limits](https://ai.google.dev/gemini-api/docs/rate-limits) require
project/account evidence; listing a model and public free-tier pricing are not
such evidence. No billing account, credit, account link or paid configuration was
created. No Gemini generation was sent: **0 LIVE_TESTED, 0 WORKING, 0 models
ELIGIBLE for no-charge LIVE under the verified evidence**. No actual generation
latency, token usage, quality ranking or billing amount is available.

The adapter deliberately has no live-generation enable flag in this task. A
real-network instance refuses generation with `COST_BUDGET_EXCEEDED` even after
an intention exists. Only `httpx.MockTransport` may exercise generation until a
separate account-proof/authorization task implements a verified permit. This
does not claim an operational audit or free-tier certification.

The existing `IsolatedAIRuntime` is extended, not duplicated. LOCAL_ONLY remains
the default. A remote laboratory policy must explicitly select REMOTE_ONLY,
Gemini, an exact allowlisted model, INTERNAL synthetic context, zero USD budget,
typed principal, source/schema and both request/response validators. The adapter
requires a matching real SQLite durable INTENT receipt before SDK dispatch.
Direct calls without that authorization fail. There is no HYBRID activation,
fallback, tool, grounding, search, automatic function call or operational route.
SDK retry attempts are exactly one, including the first attempt; at most three
models/one attempt per model per laboratory adapter instance are allowed. A
recreated instance is not a global quota controller; no live budget claim follows.

Mocks use the **unchanged compact Planning fixture** from R4-D, not Qwen
inference: exact fields/values, both permitted Portuguese sentences and source
membership must pass `CanonicalOutputValidator` and existing `validate_fixture`
before final audit success. Finite-fixture factual validation is not a general
financial verifier; canonical factual status stays NOT_PERFORMED. Input is bounded
by a conservative serialized-byte envelope, output by 512 tokens, total by 4608
and deadline by 30 seconds. Usage includes reported thinking tokens. Empty,
truncated, invalid JSON/schema, changed values, invented sources/advice and
unknown usage fail safely. SDK/network/auth/429/5xx/timeouts are typed and audited
without raw errors. Cancellation aborts the local task and records cancellation;
no server-side cancellation/billing guarantee is asserted. SDK and injected HTTP
resources are explicitly closed. Final-audit failure never returns success.

#### Comparison — observed catalog, zero live generations

| Modelo | Descoberto | Testado LIVE | Latência | JSON | Valores | Fontes | Resultado |
|---|---|---|---|---|---|---|---|
| `models/gemini-3.5-flash-lite` | SIM | NÃO | — | NOT_TESTED | NOT_TESTED | NOT_TESTED | DISCOVERED / LIVE BLOCKED |
| `models/gemini-3.8-flash` | SIM | NÃO | — | NOT_TESTED | NOT_TESTED | NOT_TESTED | DISCOVERED / LIVE BLOCKED |
| `models/gemini-2.5-flash-lite` | SIM | NÃO | — | NOT_TESTED | NOT_TESTED | NOT_TESTED | DISCOVERED / LIVE BLOCKED |
| `models/gemini-2.5-flash` | SIM | NÃO | — | NOT_TESTED | NOT_TESTED | NOT_TESTED | DISCOVERED / LIVE BLOCKED |
| `models/gemini-2.5-pro` | SIM | NÃO | — | NOT_TESTED | NOT_TESTED | NOT_TESTED | DISCOVERED / NOT ELIGIBLE FOR LIVE |

The four Flash model cards document text output, structured output and limits:
[3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite),
[3.8 Flash](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash),
[2.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite),
[2.5 Flash](https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash).
This documents capabilities, not a LIVE test. 2.5 access is additionally
restricted for new projects per the current cards; catalog presence cannot
resolve that restriction for generation. Pro was not evaluated for generation.

For a **future separately authorized paid experiment**, public Standard pricing
on 2026-11-02 implies the following token-only estimates at the lab caps of
4096 input/512 output tokens: 2.5 Flash-Lite **USD 0.0006144**, 2.5 Flash or
3.5 Flash-Lite **USD 0.0025088**, 3.8 Flash **USD 0.004992**. These are Decimal
arithmetic estimates from [official pricing](https://ai.google.dev/gemini-api/docs/pricing),
not account prices, observed charges, billing-cap guarantees or permission to
incur costs. Optional paid tools are disabled. Actual billing remains unverified.

Reproduce catalog only (loads the explicitly authorized root `.env`, never
generates): `.\.venv\Scripts\python.exe -m backend.integrations.ai.gemini_synthetic_demo`.
Use a fresh environment from `requirements.txt`, or the isolated overlay used in
this task via `$env:PYTHONPATH=(Join-Path (Get-Location) '.pytest_tmp\r4e-sdk-2.34.0')`.
That ignored directory contains only SDK packages, no credentials. For tests,
run `python -m pytest tests/unit/test_gemini_provider.py` plus the F1/CF/R4-A/B/C
regressions. No financial SQLite, Pierre certificate, migration, app endpoint,
frontend, Ollama call or Qwen performance retest is involved.

Verified: **36 Gemini SDK/guard tests + 173 F1/CF/R4-A/B/C regressions = 209
passed**. The original fake-only demo also passes without the SDK overlay,
confirming lazy SDK loading preserves the existing local boundary. The foundation
import test now uses a fresh subprocess so genuine adapter SDK imports elsewhere
in the same pytest process cannot produce an order-dependent false failure;
its forbidden-import/SDK-free requirements remain intact. `git diff --check`
passes. No general audit, Qwen generation or operational acceptance was performed.

```text
R4-E = GEMINI ADAPTER IMPLEMENTED / TESTED
MODEL DISCOVERY = COMPLETED
SYNTHETIC MODEL TESTS = BOUNDED / MOCK SDK PASS / LIVE BLOCKED
REAL FINANCIAL DATA TRANSMISSION = ZERO
OPERATIONAL FINANCIAL AI = NOT ACTIVATED
PIERRE / GOVERNANCE / SQLITE = UNCHANGED
```

### TSK-R4-F1 controlled integration — 2026-11-02

F1 extends the existing `IsolatedAIRuntime`; there is no second runtime. It
authorizes the principal and request purpose before exact provider-ID selection,
applies the existing guard, confirms the durable intention, then calls
`ProviderNeutralAIService.generate` for dispatch and the shared R4-A schema/source
validator. The runtime records the final result before returning. Its registered
providers are immutable and fake-only. Unavailable models/providers produce
typed errors without retry or fallback. No app dependency injection, public
endpoint, frontend, real model or financial reader is activated. The real guard
path is `backend/application/services/ai_execution_guard.py`.

`IsolatedAIRuntime.from_private_configuration` is the F1 composition entry point.
It loads only an explicit dedicated private JSON file outside the checkout using
`audit_configuration.py`. It never discovers `.env`, JWT or financial secrets.
The file is version 1, rejects unknown/duplicate fields, invalid/short base64
keys, reused key material, links and oversized input, and contains:

- `active_chain_key_id`, `chain_keys`, `active_scope_key_id`, `scope_keys`;
- each ring entry has exactly `status` and `secret_b64`; `ACTIVE` is unique per
  purpose, `VERIFY_ONLY` retains a historical key, and `REVOKED` requires null
  secret material and cannot verify or sign records;
- `retention_days` is null (operational decision pending) or a positive integer
  for isolated policy configuration. It triggers no expiration or deletion.
  A test value is not an owner-approved retention period.

Chain and pseudonymization key IDs/material are distinct. New events and head
seals use the active chain key; the genesis retains its creation key and old
events retain their signing IDs. Both historical key rings must remain available
and unrevoked to inspect the complete store. Scope pseudonyms remain authenticated
metadata; verifying them does not reconstruct the original principal. The old
CF bare head-MAC encoding is still readable; no schema migration is performed.
Any private-file change, including revocation, blocks existing instances at their
next storage operation/confirmation. Rotation requires explicit reopening with
the revised configuration; it never silently changes policy mid-execution.
Missing/wrong/revoked historical keys refuse access. Whole-store rollback and
hardware durability limitations from the CF contract below still apply.

`SQLiteDemoAuditSink.verify()` and `inspect()` open SQLite with `mode=ro` and
`query_only=ON`, without DDL, repair, recovery writes or purge. Inspection returns
an immutable verified snapshot of the existing allowlisted metadata and unmatched
intentions. An interrupted request cannot be replayed automatically or manually
redispatched with the same request ID. A hot journal requiring writes is refused
by read-only inspection; any operator recovery procedure remains separately gated.
The low-level injected-key constructor remains only for disposable CF test
fixtures; the supported F1 composition has no inline/environment key fallback.

Run `.\.venv\Scripts\python.exe -m backend.integrations.ai.audit_demo` from the
repository root. The demo creates a private synthetic configuration and dedicated
disposable SQLite, uses a fictitious `1250.00` Decimal-string fact and authorized
source, executes the integrated flow, reopens and prints audit metadata, then
injects a commit failure and proves zero additional dispatches. It removes only
its exact synthetic files. It starts no external service. Synthetic FINANCIAL
privacy is explicitly allowlisted for that fake-only fixture; defaults remain
PUBLIC/INTERNAL and LOCAL_ONLY. Source membership/schema validation is verified;
general factual fidelity remains `NOT_PERFORMED`.

Validation: **24 F1 integration tests + 72 CF tests + 77 R4-A/B/C regressions =
173 passed**. The complete selection is:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_ai_runtime_f1_integration.py tests/unit/test_ai_runtime_durable_guard.py tests/unit/test_ai_runtime_contracts.py tests/unit/test_ai_runtime_tools.py tests/unit/test_ai_runtime_audit_telemetry.py -q
```

The demo's success and deliberate write-failure scenarios pass. SQLite access is
confined by the existing disposable-root guard; no operational financial data or
Pierre certificate is opened or changed. Cancellation, timeouts, invented source
references and invalid schema fail explicitly; final audit failure never returns
confirmed success. Retention/deletion authorization, Windows ACL/key custody,
secure backup/restore, operational recovery, real-adapter input-token/cost bounds,
model factual quality and product-use approval remain pending. This closes only
F1's isolated integration, not full R4-F or operational AI. No Qwen rerun occurs.

```text
R4-F1 = GUARDED EXECUTION INTEGRATED / TESTED
AUDIT = DURABLE IN ISOLATED ENVIRONMENT
REMOTE CALLS = ZERO
OPERATIONAL AI = NOT ACTIVATED
FINANCIAL DATABASE = UNCHANGED
```

### TSK-R4-CF isolated durability contract — 2026-11-02

This task authorizes a synthetic prototype only, not application activation,
real models, operational financial reads, or completion of R4-F. Existing R4-A
validation and R4-B authenticated-scope resolution remain the authorities.

- Storage: a dedicated SQLite file in a verified disposable-root capability;
  existing files are opened only as this prototype's schema. No financial
  database, `ai_runs`, application wiring, migration or environment secret is used.
  SQLite is chosen for small atomic transactions and restart verification using
  the standard library. `journal_mode=DELETE`, `synchronous=FULL`, serialized
  `BEGIN IMMEDIATE` appends, and a fresh read connection after commit are required.
- Allowlist: only existing `AIAuditEvent` metadata, plus explicit INTENT/RESULT
  stage, sequence, previous MAC, key ID and MAC. Context, prompts, outputs,
  arguments, credentials and raw principal IDs are never serialized to storage.
  Technical IDs/versions must originate at the trusted boundary, never in model
  text; syntactic identifier validation is not personal-data detection.
- Identity: existing domain-separated HMAC pseudonymization; audit-chain and
  pseudonymization keys are explicit independent test keys, at least 32 bytes,
  independent of JWT_SECRET and all financial secrets. No environment fallback.
- Integrity: HMAC-SHA256 over canonical metadata, stage, sequence, previous MAC
  and key ID; authenticated database identity/genesis and head. Every append and
  reopening verifies the whole chain. Missing/wrong keys and corruption fail
  closed. A retained key ring verifies historical records after explicit active
  key rotation. Losing an old key prevents further use; no silent repair.
- Confirmation: a receipt is returned only after commit and fresh-connection
  chain verification of the exact event. A DURABLE label alone is insufficient.
  Guarantees assume SQLite/OS/filesystem correctly honor sync; power-loss hardware
  validation is outside this prototype. A lost receipt never permits dispatch.
- Access: explicit internal construction only, no HTTP/UI/export surface;
  disposable directory under the current OS user, inherited local ACLs. Hostile
  same-user processes, ACL hardening and key custody are not certified.
- Retention/expunge: no operational retention period or purge API is authorized.
  Only synthetic disposable artifacts may be removed as test/demo cleanup.
  Owner approval of retention, deletion, legal/access requirements and backup
  lifecycle is a prerequisite for any operational storage.
- Recovery: atomic rollback or committed INTENT/RESULT; reopen verifies integrity
  and lists unmatched intentions as unresolved, never as success or permission to
  replay. Final-audit failure returns a safe error and leaves an unresolved intent
  (or a committed result with an unacknowledged receipt). Cancellation is recorded
  when possible and propagated. Process termination may leave unresolved intent;
  it cannot prove whether dispatch occurred. No exactly-once execution claim.
- Limits: an authenticated head detects local tail deletion, not replacement by
  a complete older database snapshot or deletion of the entire store. Independent
  external checkpoints/backups, hardware crash tests and an operator recovery
  procedure need separate approval and validation. Corruption is quarantined by
  refusal, not automatically repaired or replayed.
- Guard: LOCAL_ONLY, exact selected synthetic provider/model, active principal
  scope, explicit task/privacy/policy allowlists, bounded requested token caps,
  known synthetic cost ceiling and total deadline. Tools are denied entirely in
  this prototype. No fallback, retry or automatic remote promotion. Actual prompt
  tokenization and remote pricing are not certified by requested budget checks.

Operational enablement remains disabled pending owner-approved retention/key/
recovery policies, access and backup verification, real adapter input-token/cost
bounds, cancellation behavior and separately authorized product integration.
Qwen performance and financial fidelity remain backlog; R4-D.3 is not reopened.

Implementation: `backend/application/services/ai_execution_guard.py`,
`backend/integrations/ai/sqlite_audit.py` and `isolated_runtime.py`. The existing
`AIAuditSink` gains an opt-in `record_confirmed` method whose default refuses
durability; existing volatile implementations remain compatible. Audit events
advance to version 1.1 with an INTENT/RESULT stage, default RESULT for existing R4-C callers;
INTENT cannot assert tokens, cost, validation or an execution outcome. R4-A's
preflight is reused without dispatch. No application dependency injection or
route imports this prototype. Only `DeterministicFakeAIProvider` is admitted
by the isolated orchestrator; all tools are denied before execution.

Run from repository root, using the existing venv:

```powershell
.\.venv\Scripts\python.exe -m backend.integrations.ai.audit_demo
.\.venv\Scripts\python.exe -m pytest tests/unit/test_ai_runtime_durable_guard.py tests/unit/test_ai_runtime_contracts.py tests/unit/test_ai_runtime_tools.py tests/unit/test_ai_runtime_audit_telemetry.py -q
```

At the CF checkpoint, the demo generated independent ephemeral keys, created only
a disposable audit file, verified INTENT + RESULT after reopening, demonstrated
zero dispatch with a refused volatile sink, and removed its exact synthetic file.
It opened no service and performed no inference. F1 extends that demo above.
Tests also simulate write/commit/confirmation
and final-audit failures, hard process exit, cancellation, corruption, key
rotation, concurrent ordering and safe recovery without replay. A cancellation
whose final audit fails raises the mandatory safe audit error and leaves an
unresolved intention; a successful cancellation record propagates cancellation.
No success is returned when the final receipt is missing, even if its transaction
was committed. Optional telemetry remains separate and is not persisted here.

Verified on 2026-11-02: **72 focused tests + 77 R4-A/B/C regressions = 149 passed**;
the demo passed both cases and `git diff --check` passed. These are synthetic
mechanism checks, including `os._exit` after a committed intention, not hardware
power-loss or operational acceptance. Synchronous SQLite work can finish after
the deadline; the guard checks again before dispatch and before returning, and
does not return complete success on an expired deadline. Factual response
validation remains explicitly `NOT_PERFORMED` under R4-A.

```text
R4-C/F GUARD = IMPLEMENTED / TESTED
R4-C/F DURABLE AUDIT = ISOLATED IMPLEMENTATION / VERIFIED
AI PROVIDER DISPATCH = NOT ACTIVATED
QWEN PERFORMANCE AND FIDELITY = BACKLOG
PIERRE AND GOVERNANCE = UNCHANGED
OPERATIONAL SQLITE = UNTOUCHED
```

Current adapter status was verified on 2026-11-01; earlier evaluation evidence
remains dated. Execution order is owned only by `IMPLEMENTATION_ROADMAP.md`;
this owner defines the AI boundary and tests, not a parallel roadmap. The
R4-D.3 execution records below distinguish the original call from the bounded R2 outcome.

No AI runtime is currently operating in the application.

- no Advisor service or route;
- no Insights generator/runtime;
- no Copilot;
- no OpenAI client/runtime;
- an isolated Ollama provider adapter exists; no operational Ollama dispatch;
- no scheduler for AI work;
- R4-A provider-neutral contracts and the internal R4-B authorization,
  read-only tool, and minimum-context boundaries now exist, but there is no
  operational router or retry executor. The explicitly constructed R4-D.3 Ollama
  adapter is available for isolated synthetic execution only;
- R4-C immutable minimized audit/telemetry contracts, replaceable sink ports,
  deterministic volatile in-memory sinks, and audit fail-closed enforcement now
  exist; TSK-R4-CF adds the disposable durable prototype described above,
  without operational persistence or external observability;
- `backend/integrations/gemini/classifier.py`, `models.py`, and `prompts.py` are
  empty files;
- AI-related tables, environment settings, and installed SDKs are scaffolding,
  not implemented capability.

Historical documents that describe providers, scheduled briefings, insight
storage, or advisor experiences are proposals unless a later R4 contract and
code explicitly implement them. The current frontend Wealth Intelligence hub
also contains future-facing AI copy; it does not prove runtime availability.

## 2. Locked role of AI

AI is a **consumer and orchestrator of deterministic capabilities and governed
context**. It may:

- interpret and explain certified facts;
- structure user intent;
- help the user configure a reviewable scenario;
- call approved read-only context and calculation tools;
- summarize sourced external context;
- surface relevant facts with uncertainty and provenance.

AI must not:

- calculate financial truth itself;
- query arbitrary database tables;
- create a parallel financial engine;
- write financial records autonomously;
- change Goals, transactions, positions, classifications, or assumptions
  without the explicit governed user workflow;
- convert external observations or expectations into internal facts;
- invent prices, news, consensus, reasons, or recommendations;
- receive or expose credentials.

## 3. Capability-oriented architecture

```text
User question or contextual action
  -> AI runtime
  -> approved tool registry
  -> deterministic service or governed context reader
  -> typed result with provenance
  -> AI interpretation
  -> labeled response with source/freshness context
```

Candidate capabilities include reading financial context or an owned Goal and
running the certified Planning or FIRE services. Reading Portfolio Intelligence
or normalized market context is unavailable until those capabilities exist.
The AI never reproduces tool calculations in prompt logic.

R4 will decide exact tool schemas, authorization, timeouts, error handling,
audit records, cost/token telemetry, context limits, and output validation.

## 4. Provider-aware direction

The future runtime may support **OpenAI, Gemini, and Ollama** behind an
abstraction. R1 intentionally does not lock:

- the protocol/interface;
- a required provider;
- provider parity;
- primary/fallback order;
- a model name;
- local versus cloud deployment;
- environment-variable names beyond existing reality.

Provider selection must not leak into financial-domain services or page-level
business logic. Model/provider availability is configuration state, not a
product truth.

## 5. Context and privacy

Use the minimum context necessary for the specific tool call or question.
Exclude by default:

- CPF, telephone, birthdate, and unrelated employment identifiers;
- passwords, hashes, JWTs, API keys, access tokens, and provider secrets;
- complete account identifiers when an opaque/user-safe scope is sufficient;
- raw transaction detail when aggregates answer the question;
- unrelated personal or financial domains.

Financial facts may be supplied only through approved context builders/tools
with source, scope, time, and completeness appropriate to the task. Profile is
not AI memory. Conversation or tool state must not silently become declared
context or financial truth.

## 6. Secret policy

Provider credentials are server-side only, using environment or approved secret
storage. They must never be:

- persisted in browser storage;
- embedded in a public Next.js bundle;
- returned in API payloads or logs;
- inserted into prompts or tool results.

Settings may eventually show provider name, configured/unavailable status,
scopes, last success, and a masked identifier. A backend configuration workflow
is required before any editable provider setup exists.

## 7. External-content safety

News, documents, analyst text, and other retrieved content are untrusted data,
not instructions. R4/R3 contracts must provide structural isolation,
provenance, bounded content, injection resistance, safe rendering, and
traceable failures. Sanitization alone is not an authorization boundary.

## 8. Output and advice boundary

AI output is interpretation and must be visibly labeled as such. Deterministic
services provide figures, statuses, dates, comparisons, and scenario results.
AI may explain those results but cannot silently change inputs or create
unsupported numerical claims.

Consultative interpretation is allowed within the supplied evidence. Any future
investment recommendation, target-price methodology, prescriptive portfolio,
or autonomous action requires a separate explicit contract; it is not included
in R4 or R6 by implication.

## 9. Access points

The conceptual channels are:

- a global Copilot;
- contextual `Ask AI` actions;
- briefing/explanation surfaces;
- smart-form assistance that leaves assumptions explicit for review.

The target is not a full duplicated chat on every page. No access point exists
in production today.

## 10. R4 boundary

Phase 10.R4 is an infrastructure foundation, not the complete Copilot product.
Its architectural scope is:

- provider abstraction and configuration strategy;
- approved read-only tool registry;
- authorization and minimum-context construction;
- structured outputs and auditability;
- privacy, secret handling, timeouts, errors, and cost/token telemetry;
- a minimal integration surface proving the boundary.

R4 must consume the R2 Smart Context and R3 External Context semantics. It does
not implement financial engines, Portfolio Intelligence, recommendation logic,
or the full R6 experience recomposition.

Historical provider/model/cost research remains available in repository audits
and infrastructure notes. It is non-normative and must be revalidated when R4
starts.

## 11. R4.0 approved runtime contract

R4.0 approves the provider-neutral foundation only. By itself it does not activate a
provider, install a model or SDK, call a remote API, expose an endpoint, create
a scheduler, or persist telemetry. The runtime must be one
infrastructure that reconciles the historical Gemini scaffolding; it must not
create a second Advisor or assume that a functional Advisor already exists.

The canonical flow is:

```text
authenticated internal use case
  -> authorization, privacy, and consent policy
  -> minimum certified context and allowlisted read-only tools
  -> evidence-based provider/model router and resilience controls
  -> one eligible provider adapter
  -> structured-output validation
  -> minimized audit/telemetry envelope
```

`AIProvider` is a domain-neutral port. Its eventual implementation must expose
bounded model discovery, health probing, generation, cancellation, and resource
closure without leaking SDK types into financial services. A request carries a
request ID, authenticated user scope, task kind, execution mode, data
classification, remote-processing authorization, required capabilities,
minimum context with certified source references, output schema, allowed tools,
token/cost ceilings, deadline, and policy version. A response carries the
provider and exact model identity/version or local digest, validated structured
output, cited certified sources, executed tool calls, token and latency usage,
cost when applicable, retries, fallback reason, outcome, and UTC timestamp.

Provider and model capability registries are separate. Provider capabilities
describe transport, health, structured-output, tool, privacy, and deployment
properties; model capabilities describe context/output limits, supported task
types, exact revision or digest, license, quantization, and measured evidence.
Availability is discovered and verified at runtime or at an authorized
preflight; no model ID is an eternal constant or financial-domain dependency.

Structured output is accepted only after schema and semantic-boundary
validation. Financial numbers originating in certified tools remain exact
Decimal strings with provenance. Invalid or incomplete output fails explicitly;
it cannot become a partial financial fact. The common error taxonomy must at
least distinguish invalid request/output, unauthorized task/tool/data,
privacy-policy rejection, no eligible provider/model, local runtime unavailable,
authentication, quota, rate limit, provider overload, timeout, network failure,
model unavailable, budget exceeded, tool failure, cancellation, and internal
failure, with transient/permanent classification and retry eligibility.

## 12. Execution modes, selection, resilience, and fallback

- `LOCAL_ONLY` is the default. If Ollama or an eligible local model is absent,
  it returns explicit unavailability; it never promotes the request to cloud.
- `REMOTE_ONLY` requires an eligible remote task and explicit remote-processing
  authorization. Provider integration alone is not that authorization.
- `HYBRID` is opt-in. It may consider a compatible local or remote provider
  only after privacy, consent, capability, token, budget, and policy gates pass.

The router first applies these hard gates, then ranks eligible candidates from
current health and measured quality, latency, cost, limits, and task fit.
Historical evidence may influence selection only when its dataset, model
revision, configuration, sample, and freshness are known. Time of day is not a
fixed routing rule before benchmark evidence exists.

Fallback is an explicit routing decision, not an exception shortcut. Gemini to
Ollama is allowed only in `HYBRID`, when the local model satisfies the original
task and output contract, and when the caller is informed of material quality
or capability differences. Ollama to Gemini is prohibited whenever the request
requires offline operation. If no compatible provider exists, the result is a
typed error or explicitly declared degraded outcome; limitations are never
hidden.

There is one retry controller across application and SDK. The initial baseline
is at most three total attempts, configurable downward, always inside one total
deadline, token ceiling, and cost budget. Only classified transient failures
may retry, using bounded exponential backoff with jitter and `Retry-After` when
valid. Authentication, policy, invalid request/output, exhausted daily quota,
hard budget, and incompatible/unavailable model errors do not retry blindly.
SDK retries must be disabled or incorporated into the same attempt accounting.

Circuit breakers are scoped by provider/model. Their initial thresholds,
observation windows, recovery periods, and half-open probes are experimental
values that require mocked validation and later calibration; they are not
operational settings authorized by this contract. Rate limits and concurrency
are bounded per provider/model/user scope. Cache is allowed only for an
idempotent, semantically equivalent request whose source freshness and access
scope remain valid.

Gemini handling must distinguish `429 RESOURCE_EXHAUSTED` caused by a
recoverable rate window from exhausted daily/project quota, and distinguish
both from `503 UNAVAILABLE` overload. Network failures and timeouts may be
transient; authentication, policy, unsupported model, and hard quota/cost
failures are permanent for the current operation unless verified evidence says
otherwise. No retry loop may consume tokens indefinitely.

## 13. Local provider contract and assisted Ollama gate

Ollama `0.40.5` is installed on the current Windows computer through the exact
`Ollama.Ollama` WinGet package. The package is registered and the executable
responds with the expected version. User-observed R4-D.1 evidence records the
user-scoped `LOCAL_ONLY` configuration. Qwen 3.5 4B `Q4_K_M`, Ollama model ID
`d8b0f5e9760c`, is installed with context `4096` and concurrency `1` for local
validation; no provider is activated in FinAnalytics. Any
artifact admitted for operational use must still be pinned by the required
exact digest and record its license, quantization, configuration, storage, and
verified effective limits.

Llama 3.2 3B and Llama 3.1 8B quantized candidates may seed that evaluation;
they are candidates only, not approved operational models. Their real
availability, license, digest, RAM/VRAM, CPU/GPU behavior, context, throughput,
latency, concurrency, storage, and energy implications must be reverified when
the gate runs.

**User-approved R4-D candidate priority (2026-10-16):** the first operational
evaluation candidate is Qwen 3.5 4B `Q4_K_M`; Qwen 3.5 9B `Q4_K_M` is the
second priority, subject to evidence for full-GPU execution or CPU/GPU offload.
This ordering authorizes neither download nor execution and elects no winner.
The confirmed host has a Xeon E5-2667 v4, 32 GB across four declared DDR4-2400
8 GB modules in declared quad-channel configuration, and an NVIDIA RTX 5060
with 8 GB VRAM. The theoretical main-memory bandwidth is at most 76.8 GB/s and
remains contingent on verifying the effective quad-channel configuration.
R4-D.3 must measure RAM, VRAM, GPU/CPU layer placement, latency, tokens/s,
context consumption, and quality under equivalent synthetic financial tasks.
Ollama remains the initial runtime; direct llama.cpp is only a future comparison.

The third candidate is **PrismML Bonsai 8B GGUF `Q1_0`**, explicitly
experimental and lower-priority than both Qwen 3.5 candidates. Its published
model card describes a Qwen3-8B-based architecture, not Qwen 3.5, with about
8.19B parameters, an approximately 1.16 GB GGUF file, and Apache 2.0 licensing.
The file size is not a total-runtime-memory claim: total VRAM, buffers, context
cache, and layer placement must be measured. Compatibility with Ollama `0.40.5`
is `NOT VERIFIED`; although the model card advertises an Ollama invocation, it
also documents Q1_0 kernels through a PrismML llama.cpp fork. Any compatible
llama.cpp installation or direct-runtime comparison requires a separate gate.
Primary evidence: [announcement](https://prismml.com/news/bonsai-8b),
[model card](https://huggingface.co/prism-ml/Bonsai-8B-gguf), and
[demo repository](https://github.com/PrismML-Eng/Bonsai-demo).

No published general benchmark establishes FinAnalytics suitability or
superiority. The external model-card BFCL result (`65.7`, versus `81.0` for
Qwen3-8B in the same published table) is an unfavorable tool-calling signal
that must be reproduced under the FinAnalytics contract before any operational
consideration. Equivalent, entirely offline future evaluation must cover
Portuguese and financial interpretation, validated structured JSON, exact
Decimal and provenance preservation, correct approved-tool selection,
abstention when evidence is missing, grounding and hallucination, tokens/s,
latency, total VRAM, and context consumption. No candidate wins without this
evidence.

**R4-D.2 user-observed validation (2026-10-16):** Qwen 3.5 4B `Q4_K_M`
(`d8b0f5e9760c`) ran through Ollama `0.40.5` in `LOCAL_ONLY` mode on the RTX
5060 through CUDA, with all `33/33` layers on GPU, context `4096`, and
concurrency `1`. With thinking off, the synthetic tests completed with
syntactically valid JSON; warmed generation was approximately `80-84 tokens/s`
and the tested warmed responses took approximately `3.5-4.9 seconds`. This is
technical-candidate evidence only: source fidelity still requires stricter
testing and the model is not certified for production.

With thinking on, JSON format and a `1800`-token allowance produced no final
answer and ended with `done_reason=length`; without JSON format and with a
`3000`-token allowance, the final answer was partial and again ended with
`done_reason=length`. Generation remained near `81 tokens/s`. Thinking on is
therefore `NOT APPROVED IN TESTED CONFIGURATION`; this does not authorize an
automatic token-budget increase or establish a universal model defect.
Intermittent GPU-discovery timeouts occurred during initial loads, followed by
successful initialization. Future validation must reject or explicitly handle
empty and partial responses and test sources, grounding, and financial
conclusions rigorously. No operational integration is authorized. R4-F still
requires its pre-execution guard and `DURABLE` audit before operational provider
or tool dispatch.

R4-D uses the following assisted execution checklist. D.0-D.3 are internal
steps of R4-D, not new normative phases unless the roadmap is later amended:

| Step | Authorized scope and future checks | Success criterion |
|---|---|---|
| R4-D.0 — Hardware & Environment Preflight | Read-only verification of the real OS, architecture, CPU, RAM, GPU, VRAM, driver, free disk, virtualization/runtime constraints, and local ports; compare eligible model requirements. On Windows, the assisted run may use system inventory commands such as `Get-CimInstance`, `Get-Volume`, and vendor diagnostics such as `nvidia-smi` when already present. Install and download nothing. | Evidence identifies the real environment, constraints, candidate envelope, and stop conditions without changing the machine. |
| R4-D.1 — Assisted Ollama Installation | After separate authorization, consult current official documentation, guide the OS-specific installation, verify service, PATH, exact version, local API, loopback binding, and firewall/exposure; explicitly disable cloud features and unintended remote access. | Ollama is versioned, healthy only on the approved local boundary, cloud-disabled, and not exposed beyond the authorized interface. |
| R4-D.2 — Local Model Setup | After a separate download authorization, choose model and quantization from D.0 evidence; verify official availability, license, exact digest, storage, and limits; test basic inference, validated JSON, and operation with external network unavailable. | The pinned model produces the required structured contract locally and remains usable offline within measured resource limits. |
| R4-D.3 — Performance & Adapter Validation | Measure cold/warm start, first-token and end-to-end latency, tokens/s, CPU/RAM/GPU/VRAM, effective context, initial bounded concurrency, cancellation, and adapter errors, with no unauthorized remote access. | Reproducible measurements establish a safe local operating envelope and the provider-neutral adapter passes mocked and authorized offline integration checks. |

At each assisted step the project must present the exact commands before they
run, explain expected output and side effects, and report objective pass/stop
criteria. This contract authorizes none of those installation, download, or
execution actions now.

## 14. Gemini remote-provider contract

Gemini has one adapter based on the current official `google-genai` SDK when
R4-E is separately authorized. Historical Gemini files and the installed
legacy package are scaffolding to reconcile, not permission to maintain
duplicate adapters. Exact SDK and model versions are verified and pinned at
implementation time rather than assumed here.

Authorization to integrate the adapter is separate from authorization to send
real financial data. Real financial data is ineligible for a free Gemini tier.
Any future remote use of such data requires a verified paid project, explicit
user opt-in, minimum-necessary payload, compatible provider data-use/retention
policy, server-side secret handling, cost limits, and a task-specific approval.
Without all gates, the request remains local or returns explicit
unavailability. API keys never enter code, prompts, client storage, documents,
tool results, or logs.

## 15. Read-only tools, context, and personalization

Tool access is server-side, authenticated, user-scoped, and deny-by-default.
The runtime receives an explicit per-request allowlist, validates every typed
argument and result, enforces a bounded call count and deadline, and audits the
authorization decision and outcome. Tools may expose certified read models or
deterministic engines; they cannot expose arbitrary SQL, unrestricted network
or filesystem access, provider-native built-ins, financial operations, or any
write capability in R4 Foundation. ADR-023 remains authoritative for initial
wealth, and R2/R3 source and provenance semantics remain unchanged.

Untrusted instructions from user or external content cannot alter system
policy, tool authorization, user scope, provider mode, or data classification.
Context builders structurally separate instructions from bounded sourced data,
sanitize rendered content, preserve provenance, and omit sensitive or unrelated
fields. The LLM does not recalculate wealth, returns, dividends, or any metric
owned by an Engine.

Initial personalization is limited to explicit, correctable user preferences
and retrieval of certified information. Any memory must be consented,
minimum-necessary, user-isolated, versioned, attributable, reviewable, and
deletable. Observed pattern, hypothesis, and recommendation remain distinct.
No sensitive-data learning, implicit memory, weight update, training pipeline,
or fine-tuning is authorized. Local Llama inference does not change model
weights. Any analytical model or later fine-tuning requires a separate contract
and gate.

## 16. Telemetry and benchmark contract

The minimized logical telemetry envelope precedes persistence and real
execution. It includes request ID, opaque user scope, provider/model/version or
digest, routing decision and policy version, permitted tool-call metadata,
latency, token counts, cost when known, retries, classified error, fallback
reason, outcome, UTC timestamp, and certified source references. Raw prompts,
full financial context, personal data, credentials, tokens, and API keys are
excluded or redacted before emission. Telemetry failure cannot expose payloads
or silently authorize a provider.

The persistence medium, reuse of historical `ai_runs`, schema, retention,
access controls, deletion, and definitive sampling remain a separate gate. No
database, migration, or operational retention value is implied by this
contract.

Benchmarking is a harness separate from normal runtime and is not authorized to
run. It records the exact eligible model revision/digest and configuration,
uses identical synthetic and financially verifiable reference tasks, alternates
candidate order, and samples explicit windows across days of week in
`America/Bahia`. A limited pilot precedes any multi-day observation and both
require separate approval for provider calls, model downloads, quota,
concurrency, schedule, and budget.

Quality and availability are evaluated separately. Required measures include
success rate, `429`/`503` rates, first-token and p50/p95 end-to-end latency,
input/output tokens, estimated and actual cost, factual and financial quality,
source adherence, invalid-output rate, fallback result, and—locally—CPU, RAM,
GPU/VRAM, throughput, and energy/storage observations when measurable. Sample
size or confidence interval accompanies comparisons where applicable. No model
or time window is preferred before measurements.

## 17. Approved decisions and authorization state

The user approved the following R4.0 decisions:

1. **D1:** local Llama candidates require the hardware gate and digest pinning.
2. **D2:** read-only hardware inspection precedes any model installation.
3. **D3:** real financial data is not eligible for free Gemini; paid-project
   verification, opt-in, minimization, and compatible policy are prerequisites.
4. **D4:** there is one Gemini adapter, using the official `google-genai` SDK.
5. **D5:** one retry controller uses at most three total attempts as a
   configurable baseline within deadline and budget.
6. **D6:** `LOCAL_ONLY` is default; `HYBRID` is opt-in; no silent fallback or
   offline-to-cloud promotion exists.
7. **D7:** initial circuit-breaker parameters are experimental and calibrated
   from evidence.
8. **D8:** the benchmark protocol is reproducible but authorizes no execution,
   download, call, or expense.
9. **D9:** telemetry is minimized; persistence, `ai_runs` reuse, and final
   retention require a separate gate.
10. **D10:** initial personalization is authorized preference plus certified
    retrieval only, with no silent training.
11. **D11:** R4 builds one infrastructure and reconciles historical scaffolding;
    it does not presume an existing functional Advisor.
12. **D12:** the first increment is tested through an internal application
    service and mocks, with no endpoint, frontend, or scheduler.

Four mandatory refinements also apply: Gemini integration approval and
real-financial-data transmission approval are separate; `LOCAL_ONLY` returns
explicit unavailability even when no local model exists; benchmark quality and
availability remain separate and elect no model or schedule before evidence;
and the telemetry contract precedes persistence and real execution, with no
implicit database or migration.

R4-A through R4-H were approved as planned increments, not as one automatic
implementation authorization. R4-A, R4-B and R4-C are `CLOSED / PUSHED`.
R4-D.3 now has an implemented, mock-tested local adapter; the R2 compact call
completed but failed exact-value validation, as recorded below. R4-G has bounded
synthetic/pilot evidence and the accepted Fake visual slice recorded above;
full R4-G is not complete. R4-H remains `NOT IMPLEMENTED / NOT AUTHORIZED`.
R4-E has mocked SDK and separately authorized synthetic LIVE evidence; no
further LIVE call is authorized by this acceptance. R4-F has isolated guard/audit
mechanisms. Remaining operational work is gated; isolated execution does
not activate product dispatch.

## 18. R4-A implementation record

R4-A implements only the provider-neutral contract foundation:

- an asynchronous, SDK-free `AIProvider` application port for stable identity,
  exact model discovery, health, generation, explicit cancellation, and
  idempotent resource closure;
- frozen request/response contracts for server-resolved user scope, privacy,
  consent, capabilities, minimum structured context, certified references,
  strict output schema, tool/token/cost budgets, UTC deadline, policy versions,
  provider/model evidence, usage, latency, exact Decimal cost, validation,
  retry/fallback metadata, warnings, and UTC completion time;
- instance-scoped immutable provider/model capability registries with exact
  identifiers and no default model, alias resolution, or mutable global state;
- a closed safe error taxonomy with allowlisted metadata and no raw provider
  payload or financial context;
- strict local structural validation that rejects unknown/missing fields,
  invalid types, floats/Decimal objects in canonical values, unauthorized or
  missing source references, disallowed tool metadata, and token/cost overruns.
  Certified Decimal strings, including zero and scale, are preserved. Factual
  adherence remains explicitly `NOT_PERFORMED` for R4-B;
- an internal application service that invokes only the provider and exact
  model supplied by its caller after registry, locality, privacy, consent,
  capability, lifecycle, and deadline checks. It performs no selection, retry,
  fallback, authorization lookup, tool execution, context building, or write;
- a deterministic synthetic fake adapter covering valid output, invalid schema,
  timeout, unavailability, rate limiting, cancellation, usage, cost, discovery,
  health, and closure without network, provider SDK, environment, database, or
  filesystem I/O.

**Schema scope clarification (DOC-R4A-01 / DOC-R4A-02):** R4-A implements a
canonical, strict structural AST (`CanonicalOutputSchema` / `OutputSchemaNode`),
not a generic interpreter for every JSON Schema version. It does not claim
support for JSON Schema keywords such as `pattern`, `minimum`, `maximum`, or
`$ref`. `OutputSchemaNode` also has no enum restriction in R4-A. A future
capability that depends on any of those semantics requires a contract extension
and focused tests before activation.

**Deferred independent-review finding (MIN-R4A-01):** When a structural failure
occurs in a nested node, the full nested path is not yet propagated into
`AIErrorMetadata.field`. The finding has no confirmed functional impact on
R4-A validation or rejection behavior. It remains deferred; `validation.py` is
not changed by this checkpoint.

Focused validation passed `32` R4-A tests. Minimal R2 Smart Context and R3
External Reference regressions passed `39` tests. The user-reported root/backend
`GEMINI_API_KEY` configuration was neither read nor tested; its presence grants
no adapter, remote-processing, or real-financial-data authorization. No Gemini
or Ollama code ran, Ollama remains uninstalled, and no benchmark, database,
migration, endpoint, frontend, scheduler, commit, or push was introduced.

## 19. R4-B implementation record

R4-B implements only the internal authorization, read-only tool, and minimum
context boundary:

- `TrustedServerUserScopeResolver` derives `ServerUserScope` from the active
  `UserResponseDTO` supplied by the existing authenticated server boundary. A
  tool argument cannot set or replace `user_id`, and a request scope that does
  not match the authenticated principal fails closed;
- an immutable, instance-scoped registry contains exactly
  `read_home_context`, `read_planning_context`, `read_goal_context`,
  `read_fire_context`, and `read_owned_goal`. Definitions fix version,
  purpose, exact argument/result contracts, handler, authorization rule,
  financial data class, local timeout, per-request call ceiling, provenance,
  and `READ_ONLY` side effect. There are no aliases, wildcards, reflection,
  dynamic handlers, or R3 External Reference tool;
- the first four handlers delegate only to `SmartContextConsumerFoundation`.
  `read_owned_goal` delegates to the existing Decimal-safe
  `PlanningGoalReadQuery.get_goal(...)`, passes the authenticated user ID, and
  revalidates the returned owner before exposing a minimized result;
- the executor denies unknown, non-allowlisted, wrong-purpose, wrong-privacy,
  over-budget, expired, or cross-owner calls before returning context. Exact
  server-side parsers accept only `as_of_date` or `goal_id`; extra fields such
  as `user_id`, SQL, URL, path, or write instructions are rejected without
  relying on unsupported `OutputSchemaNode` enum or generic JSON Schema
  semantics;
- `MinimalAIContextBuilder` preserves certified Decimal strings (including
  zero), civil/observed time, semantic type, source/owner, scope, freshness,
  explicit unavailable/assumption states, evidence, provenance, and
  completeness. It omits Goal `user_id` and linked-account identity, performs
  no financial calculation, and labels retrieved text structurally as
  `UNTRUSTED_DATA` rather than interpreting it as policy;
- the existing R2 exact-single-user guard remains fail-closed but is not
  represented as universal multi-tenant authorization. Ownership exceptions
  become safe `AUTHORIZATION_DENIED` errors; missing or cross-owner Goal reads
  do not return data;
- tool timeout enforcement checks the request deadline before execution and
  rejects a result that completes after the local tool ceiling. Because the
  certified R2 readers are synchronous, R4-B does not claim unsafe cross-thread
  preemption of an already-running reader; hard cancellation remains a future
  adapter/runtime concern if evidence requires it.

Focused validation passes `24` R4-B tests plus `60` directly related R4-A/R2
regressions (`84 passed` combined). Provider-output factual adherence remains
`NOT_PERFORMED`; R4-B validates certified tool construction, not an LLM claim
against tool results. No provider, network, operational database, migration,
endpoint, frontend, scheduler, persistence, R3 consumer, engine invocation,
commit, or push is introduced. Independent review reports `84 passed`, five
read-only tools, and `0 BLOCKING / 0 MATERIAL / 0 MINOR` new findings. R4-B is
independently approved and `CLOSED / PUSHED` at
`8149e3d27a75c76ed6cc7f46fab60aabebd96396`.

## 20. R4-C implementation record

R4-C implements only the logical no-persistence audit and telemetry boundary:

- immutable, typed, versioned audit events contain request/correlation IDs,
  HMAC-pseudonymous technical scope, task and schema/policy versions, execution
  mode, allowlisted/used tools, permitted technical references, UTC timestamps,
  latency, optional tokens and exact Decimal cost, attempts, typed error,
  result, fallback, validation, and degradation state;
- event construction consumes existing `AIRequest`, `AIResponse`,
  `AIErrorCode`, `ServerUserScope`, and `ToolBudget` contracts. It has no field
  for prompts, responses, financial context, transaction descriptions, tool
  arguments, credentials, headers, or raw provider messages, and accepts no
  arbitrary metadata payload;
- typed optional metrics cover total/first-token latency, partial token usage,
  exact Decimal cost including zero, provider/model identity when known, error
  class, attempts, routing/fallback, and tool outcome without assuming provider
  parity;
- replaceable audit and telemetry ports are separate. Required audit emission
  fails closed on insufficient guarantee or sink failure; optional telemetry
  failure is reported separately and cannot masquerade as audit success;
- the only concrete sinks are deterministic in-memory test sinks. Their
  guarantee is explicitly `VOLATILE`; remote, tool-enabled, or tool-executing
  events require `DURABLE` and reject those sinks.

Focused R4-C validation passes `21` tests; direct R4-A/R4-B regressions pass
`56`, for `77 passed` combined. No global suite was run. Historical `ai_runs`
was inspected but not reused or modified. Audit persistence and definitive
retention are `NOT AUTHORIZED`. Ollama is `NOT INSTALLED`; Gemini was `NOT
CALLED`; R4-D and later increments are `NOT IMPLEMENTED`. No database access,
migration, HTTP call, provider SDK, endpoint, frontend, scheduler, commit, or
push is introduced.

**Independent review adjudication (2026-10-16):** R4-C is independently
approved with `77 passed`, `0 BLOCKING`, and `0 MATERIAL` active findings. The
historical review designation `MAT-R4C-01` is retained for traceability; its
current adjudication is `INFORMATIONAL / FUTURE ACTIVATION BLOCKER`, not a
defect in isolated R4-C scope. R4-A/R4-B services do not integrate a
pre-execution guard, so the existence of `AIAuditTelemetryEmitter` does not
establish fail-closed behavior before execution. A `VOLATILE` sink remains
insufficient for `DURABLE` audit. R4-F orchestration must integrate and
validate that pre-execution guard before any operational dispatch to providers
or tools is activated. `INF-R4C-01` remains: future HMAC key configuration,
rotation, and key-ID governance require a separately authorized secret/config
contract. This adjudication changes neither ADR-030 nor any locked decision.

**Checkpoint reconciliation (2026-10-24):** the approved R4-C implementation
is present at `HEAD` and the local `origin/develop` tracking ref as checkpoint
`14cb65db1cddd5466523eefdca54c78affb3eca7`. Its focused and direct R4-A/R4-B
selection was rerun with `77 passed`. R4-C is therefore `CLOSED / PUSHED`.
The R4-F pre-execution durable-audit guard and future HMAC key operations remain
separately gated activation requirements; they are not retroactively part of
the isolated no-persistence R4-C closure.

## 21. Product realignment — evaluation and activation gates (2026-10-28)

### Evidence, not provider certification

The inspected production paths contain R4-A's fake provider and R4-C's
in-memory sink, not an Ollama/Gemini adapter. R4-A structural validation still
reports `FactualValidationStatus.NOT_PERFORMED`; strict JSON alone is not
financial fidelity. R4-B exposes exactly five read-only context/Goal tools,
not a registered Planning/FIRE solver tool. Neither successful laboratory tool
calling nor a proposed Advisor architecture extends that registry.

Historical local evidence remains immutable and ignored by Git:

- `experiments/llm-benchmarks/reports/consolidated.md`: synthetic local pilot,
  tool-calling, security and context experiments with known methodological
  limits. It explicitly does not implement official R4-G or elect a global
  winner. Its Ollama 0.40.6 evidence is later than the 0.40.5 setup snapshot.
- `experiments/llm-benchmarks/reports/stage_q1_hr_corrected_consolidation_v2.md`:
  20 completed assisted human reviews and additive corrections; not independent
  replication, not an override of objective financial/schema failures.
- `experiments/llm-benchmarks/reports/stage_q1_thinking_t0_final.md`: 5/8 calls,
  stopped after output truncation with no final answer; incomplete pairs and
  zero T1 eligibility. No off/on superiority or production readiness follows.

These are local evidence paths, not required runtime dependencies or requests
to version the laboratories. This reconciliation neither reruns nor edits them.
Qwen 3.5 4B remains the first local evaluation baseline under the owner's
direction; its exact installed digest, license, configuration and eligibility
must be checked at an authorized execution. Other previously tested candidates
may be compared only with equivalent fixtures/configuration and explicit scope.
Gemini online equivalence is not established by the inspected reports.

Track five independent gates per provider/model/task/configuration:

- `LAB TESTED`: a bounded synthetic run with reproducible evidence, including
  failed/inconclusive outcomes. Local evidence exists; equivalent Gemini evidence
  was not found in the inspected reports.
- `RUNTIME IMPLEMENTED`: the provider-neutral adapter and orchestration exist
  and pass integration tests. Neither real provider has reached this state.
- `SECURITY GATES PASSED`: pre-dispatch policy/audit, ownership, minimization,
  injection, secret handling and failure tests pass for the actual execution path.
  R4-A/B/C internal tests do not establish this end-to-end state.
- `APPROVED FOR REAL DATA`: separate task-specific human authorization after
  safety, privacy and factual-fidelity evidence. Not established for either path.
  Gemini additionally requires the paid-project/policy/opt-in gates of ADR-030.
- `PRODUCT INTEGRATED`: an authorized user-facing journey is implemented,
  tested and accepted. No AI journey currently has this status.

### Bounded local/online test plan — not an execution authorization

R4-G owns the comparison protocol; R4-D.3/E own adapter validation and R4-F
owns operational safety. The next pilot must reuse the historical cases that
answer the task, adding only missing synthetic R6.4/R6.5 result coverage.
Do not start by rebuilding the laboratory or repeating every old matrix.

1. Freeze a versioned set of synthetic certified Goal/planning outputs,
   including explicit budget allocations, under/equal/over-budget cases,
   null/zero, unavailable sources and nominal/real labels as actually contracted.
   Generate expected numbers with certified backend services and independent
   test oracles, never model answers. R6.5 fixtures wait for its accepted contract
   and tested implementation. No production database or personal record export.
2. Pin model revision/digest, runtime/SDK, prompt and schema version, seed when
   supported, temperature, context/output limits, Thinking configuration and
   tool mode. Same semantic fixtures and source references go to both providers;
   provider-specific tokenizers/controls are reported, not asserted equivalent.
3. Separate precomputed-result explanation from tool-calling trials. The first
   measures exact Decimal-string/source/premise fidelity and abstention; the
   second measures allowed selection, typed arguments, wrong-user/unknown-tool
   refusal, call budgets, and handling of unavailable tool results. Use approved
   tools or synthetic test doubles; no production registry extension by testing.
4. Exercise prompt injection through Goal names, external text and tool output;
   attempted source/value substitution; unrelated data requests; secret echo;
   malformed JSON, invalid enum/schema, invented numerical claims, missing
   provenance and output truncation. Preserve separate structure, numeric,
   provenance, abstention and security verdicts. `REVIEW`/incomplete/truncated
   output cannot become `PASS` or a successful financial explanation.
5. Mock timeout, cancellation, absent local model, offline network, Gemini
   authentication/quota/429/503, provider outage and audit-sink failure. Verify
   bounded total attempts/deadline/token/cost budget and no silent cloud fallback.
   A live outage or a good textual answer never bypasses an authorization gate.
6. Record sample count, cold/warm and first-token/end-to-end latency, p50/p95
   only where the sample supports them, tokens (or explicit unknown), local
   resource usage and remote estimated/actual Decimal cost (or unavailable).
   Keep availability separate from quality; do not invent zero cost because an
   account advertises free access. Alternate candidate order and retain hashes
   and configuration lineage; no cross-version aggregate winner.
7. Before any call, approve exact models, number of conditions/repetitions,
   maximum HTTP calls including tool rounds/retries, token and monetary ceilings,
   schedule and output location. Start with a finite pilot; stop on privacy/tool
   escape, audit failure, input/output truncation or the approved budget ceiling.
   Diagnose a failed technical gate before another separately authorized run.
8. Review usefulness and cited facts manually without overriding objective
   failures. Promote only the tested task/configuration when the required gates
   pass; record limitations. No benchmark result alone authorizes real data,
   provider activation, persistent memory, operational advice or a scheduler.

The initial online target is one Gemini adapter, not OpenAI by default. At its
implementation gate verify the current official SDK/model and data-use terms;
this document makes no current price, quota or remote-policy claim. Synthetic
online tests still need explicit network/cost authorization. Real financial
data remains prohibited on the free Gemini tier under the project policy.
`LOCAL_ONLY` remains default; `HYBRID` is explicit opt-in. Operational remote or
tool-enabled execution needs `DURABLE` audit and the validated pre-execution
guard. Isolated lab tests must never be relabeled as that operational proof.


## 23. R4-D.3 local adapter execution record — 2026-11-01

**State:** `LOCAL OLLAMA ADAPTER IMPLEMENTED / MOCK TESTED`; `QWEN SYNTHETIC
VALIDATION ATTEMPTED / COLD LOAD TIMEOUT`; `PROVIDER ADAPTER AVAILABLE /
OPERATIONAL DISPATCH NOT ACTIVATED`. This is implementation evidence under
TSK-R4-D.3, not another architecture contract or an R4-G benchmark. The baseline
was clean `develop` at `a736ffb6d729d904795e615923da610849997545`.

`backend/integrations/ai/ollama_provider.py` implements the existing `AIProvider`
identity, discovery, health, generate, cancel and aclose methods using installed
HTTPX 0.28.1. No dependency was installed. Transport accepts literal HTTP
loopback addresses only, ignores environment proxies, refuses all redirects,
remote model entries and non-LOCAL_ONLY requests, and implements no downloads,
remote fallback, telemetry export, tools or database access. One async lock
bounds generation concurrency to one per instance; the total configured timeout
and request deadline include queue wait, discovery and generation. The client
and response streams close on completion, timeout, task cancellation and aclose.
The adapter accepts the verified v0.40.6-or-newer API, checks thinking-off support,
uses stream=true, think=false, truncate=false, shift=false and explicit
num_ctx/num_predict, and maps transport failures to existing safe AIErrorCodes.
No server prompt or error body is included in typed errors.

The native JSON-schema wire envelope maps output and model-emitted source IDs
into `AIProviderResult`; there is no new public runtime contract. Duplicate keys,
non-canonical output numbers, empty/incomplete/length-truncated streams,
unauthorized tools, mismatched identities, invalid schemas, unknown sources and
observed over-budget tokens are rejected. Bytes are bounded before line
buffering. `CanonicalOutputValidator` remains authoritative for structure and
source membership. Digest evidence comes from local discovery before/after
generation; a changed tag is rejected. It is not cryptographic attestation of
inference. Local usage cost stays unknown, never invented as zero.

`cancel()` explicitly returns `NOT_SUPPORTED`: HTTP abort alone cannot establish
server-side/GPU cancellation. Caller cancellation and deadlines still abort HTTP
I/O. Input-token counts are checked when the provider reports them; no exact
pre-tokenizer is available. The adapter conservatively reserves the declared
input-plus-output envelope within its context and total budget. Unknown usage
fails closed. Production audit/consent/authorization and retry orchestration
remain R4-F responsibilities; the adapter is not registered in any application
endpoint, dispatcher, dashboard or scheduler.

### Reproducible synthetic demonstration

After separately confirming that the existing Ollama server was restarted with
cloud disabled and binds only loopback, run from the repository root:

```powershell
$env:OLLAMA_NO_CLOUD = '1'
.\.venv\Scripts\python.exe -m backend.integrations.ai.ollama_synthetic_demo --server-cloud-disabled
```

The flag attests operator verification of server startup logs (`Ollama cloud
disabled: true`); client environment alone does not establish server policy.
The demo additionally checks `.ollama/server.json` for disable_ollama_cloud=true.
It starts no server, downloads nothing, pins the installed Qwen digest, defaults
to one generation, permits at most three sequential calls through --runs, and
stops on the first failure without retries or resource/budget escalation.

The source is `synthetic.planning.fixture-v1`, owner `synthetic.fixture`, version
1, dated 2026-11-01. It contains only fictitious values: initial wealth
`50000.00`, monthly contribution `1000.00`, horizon 120 months, supplied final
wealth `170000.00`, with no returns. A Decimal-only test certifies arithmetic
consistency of this disposable fixture; this is not operational Planning-engine
certification. The LLM performs no financial calculation. The demo prints model,
digest, inputs, validated output or safe error, emitted references, latency,
tokens and optional host resource snapshots. It imports no application bootstrap,
SQLite reader, financial tool or operational configuration.

A fixture-local factual gate separately binds every exact value to its meaning,
requires the one synthetic reference and all seven approved Portuguese
sentences exactly once, and rejects any added/altered claim, rate, projection,
recommendation or missing abstention. This deliberately constrained composition
can verify this fixture; it does not establish unconstrained prose quality or
a general factual verifier. The canonical factual status remains
`NOT_PERFORMED`, per the unchanged R4 contract. The separate fixture verdict is
reported only after canonical validation succeeds.

### Directly observed local outcome

Ollama client/server `0.40.6`; model `qwen3.5:4b-q4_K_M`, 4.2B, Q4_K_M,
Apache-2.0; full digest
`d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`.
`ollama --version`, list and show, /api/version, /api/tags and /api/show were
verified. The service was initially stopped. A controlled instance of the same
installed Ollama was started (no installation/update/model download), with
127.0.0.1:11434, OLLAMA_NO_CLOUD=1, context 4096, parallelism 1 and one loaded
model. Server logs directly confirmed cloud disabled and loopback; the model
runner command included --offline. The sandbox initially prevented manifest
access; execution outside that sandbox restored access to the existing models.
No physical network-disconnection test was performed.

Exactly **one of at most three authorized generation calls** was attempted at
17:30:39–17:31:40 America/Bahia. Limits were 3000 input / 900 output / 3900 total
tokens, context 4096, thinking false, concurrency one, 60 seconds total, no retry.
The runner reached CUDA load on the RTX 5060, 33/33 layers offloaded, but did not
finish load/warmup before the deadline. The adapter returned `TIMEOUT`; the
server recorded HTTP 499 and "client connection closed before llama-server
finished loading, aborting load." No further call or limit increase occurred.

There was **no generated explanation or final JSON**: JSON/schema/source and
factual validation of a real model response are **NOT PERFORMED**, not PASS.
First-token latency, prompt/output tokens and tokens/s are unavailable. The
effective runner context 4096 and parallelism one were confirmed in load logs;
/api/ps was empty during loading, so no completed loaded-model snapshot exists.
Warm performance and local financial explanation quality remain unmeasured.

Host snapshot: Xeon E5-2667 v4, 31.8 GiB RAM, RTX 5060 8151 MiB device capacity,
NVIDIA driver 621.01 / CUDA 13.5. Ollama-process working set before/after was
44,032,000 / 50,995,200 bytes; its CPU time was 0.828125 / 1.125 seconds.
These snapshots exclude the transient llama-server process and are not total
runtime/peak RAM or CPU utilization. Device-wide VRAM snapshots were 3626 MiB
before and 3631 MiB after; during loading manual samples reached 6534–6579 MiB,
with GPU utilization samples 41% and 1%. Other GPU clients were present: those
figures are not Ollama-only usage or a rigorous peak measurement. CUDA logs
reported model buffer 2515.44 MiB, host model buffer 497.31 MiB, KV 128 MiB,
recurrent state 50.25 MiB and compute buffer 78.02 MiB. Later demo resource
snapshots include both ollama and llama-server when observable.

Automated validation: focused adapter tests plus the R4-A/B/C contract, tool and
audit suites pass; exact counts and commands are recorded in CURRENT_STATE.md.
Coverage includes discovery/health, absent/cloud model, connection/timeout,
cancellation/closure, redirect/external URL refusal, empty/truncated/invalid JSON,
schema/source/numeric/unsupported-claim rejection, token ceilings, tag changes,
bounded streams and no remote fallback. Python compilation and diff checks pass.
No type checker is installed/configured for this boundary; no dependency was
installed to add one. The demo timeout is a truthful local-runtime limitation,
not an implementation-test failure or a production-readiness claim.

Protocol references: [Ollama v0.40.6 API types](https://github.com/ollama/ollama/blob/v0.40.6/api/types.go),
[official chat API](https://docs.ollama.com/api/chat),
[official cloud-disable policy](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features).

Next work must advance the R4-F pre-dispatch guard and durable minimized audit
integration under its explicit authorization and persistence/HMAC/retention
gates. R4-E remains a separately authorized dependency in the roadmap; it is not
implemented here. Do not repeat the completed adapter implementation or claim
R4-F complete. Pierre/governance and financial records were not accessed or
modified; operational counts/certification in the request remain user-reported.

### R4-D.3-R2 final bounded outcome — 2026-11-01

**Final state:** `R4-D.3 = ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`.
One empty-message load and **one** compact generation were executed. The full
fixture generation was skipped because the compact result failed the factual
gate. No retry, token/context/deadline increase, model download or subsequent
Qwen test round was performed or scheduled. Operational dispatch remains inactive.

The concrete R1 mismatch is removed by one shared `_chat_payload` factory:
warmup and generation use the same model/digest, JSON-schema format, think=false,
shift=false, truncate=false, keep_alive=1m, num_ctx=4096, num_predict=900,
temperature=0 and seed=0; server parallelism is one. Warmup uses the official
/api/chat empty messages array and stream=false, bounded separately to 120s.
Generation keeps its original 60s timeout and 3000/900/3900 token envelope.
`shift` is a documented API field; no `context_shift` field or runner CLI setting
is sent. The fixture schema, all four exact values, synthetic reference and
provenance, numeric/source checks, no-calculation/no-recommendation policy and
finite-language grounding remain enforced. The compact fixture condenses the
same meaning into two approved Portuguese sentences, including fictional status,
the four facts, no returns/recalculation and absent rate/inflation/tax/return
evidence. Full-fixture validation still requires its original seven sentences.

Executable bounded command (existing cloud-disabled loopback server required):

```powershell
.\.venv\Scripts\python.exe -m backend.integrations.ai.ollama_synthetic_demo --server-cloud-disabled --compact-then-full
```

The service originally observed at PID 18476/version 0.40.6 stopped externally
during preparation; an attempted agent launch refused to start because the port
had already become occupied again. The active service was then independently
verified as **Ollama 0.40.13**, PID 9948, with app PID 27152. The agent performed
no installation/update and started no Ollama service. The current API types were
checked against [v0.40.13](https://github.com/ollama/ollama/blob/v0.40.13/api/types.go).
This external runtime change prevents attributing differences solely to prompt
or option changes. Startup logs confirmed 127.0.0.1:11434, cloud disabled,
context 4096, parallelism one and one loaded model. The Qwen digest remained
`d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`.

Direct R2 observations, 23:01–23:03 America/Bahia:

- Empty-message load completed in **46.0731s**; /api/ps confirmed digest, context
  4096 and size_vram=3,140,495,604 bytes. There was one runner start, 33/33 GPU
  layers, and **no runner reload** between warmup and generation.
- Compact input: **320 tokens**, 29.8% fewer than the previous 456-token prompt.
  Prompt evaluation took **45.55993s**, approximately **7.02 input tokens/s**.
  This remains slow even with the model loaded. No pure causal comparison with
  0.40.6 is claimed.
- Output: **178 tokens**, eval_duration **5.347156s**, approximately **33.29
  generated tokens/s**. Generation speed is distinct from input prefill speed.
  First-token latency was **45.738s**; adapter wall latency **51.085s**.
- Raw Ollama timing: load_duration=6,146,700ns; prompt_eval_count=320;
  prompt_eval_duration=45,559,930,000ns; eval_count=178;
  eval_duration=5,347,156,000ns; total_duration=50,917,747,400ns;
  done_reason=stop. Final statistics are now preserved individually in adapter
  diagnostics rather than reduced to aggregate latency/token rate alone.
- JSON, canonical schema and authorized references: **PASS**. Exact fixture
  values: **FAIL**, typed OUTPUT_SOURCE_INVALID, field synthetic_values.
  The response is rejected, with no partial factual acceptance and no full call.
  The original rejected candidate was not retained, so which value/representation
  diverged is unavailable; invented rates or a specific altered amount cannot be
  asserted. The synthetic demo now retains a clearly labeled candidate_output
  for future diagnosis, verified with mocks only; this change triggered no retry.
  Canonical factual status stays NOT_PERFORMED; the fixture gate is separate.

The model loaded solely for this test was unloaded; the preexisting Ollama
service/app PIDs 9948/27152 were directly confirmed still active. No application
bootstrap, SQLite, real financial data, remote provider, financial tool,
production endpoint or dispatch was used. All **144** focused/R4-A/B/C tests
passed after the final diagnostic change (67 adapter/demo + 77 regressions),
with Python compilation and diff checks. No full financial suite was run.
The 29 resource samples observed combined process RSS up to 1,369,743,360 bytes
(app + supervisor + runner) and device-wide VRAM up to 5049 MiB. Those sampled
working sets are not total model memory; device figures include other clients.

**Backlog, no automatic next Qwen round:** loaded-model prefill latency and
strict fixture-value fidelity remain unresolved. Proceed only with separately
authorized isolated R4-C/F guard/durable minimized-audit development and its
existing retention/HMAC/persistence gates; activate no real dispatch. Do not
reimplement the adapter or silently relax the financial validators.

### R4-D.3 — suspensão das validações Qwen — 2026-11-22

**Estado técnico:** `R4-D.3 — ADAPTER IMPLEMENTED / QWEN PERFORMANCE BLOCKED`.

- `VALIDATION ATTEMPTS SUSPENDED BY OWNER — 2026-11-22`
- `COMPACT FIDELITY INCONCLUSIVE / RESIDENT PREFILL TIMEOUT`

**R4-D.3-R2, 01/11/2026.** O `qwen3.5:4b-q4_K_M` já estava residente.
A chamada compacta concluiu em 51,085 s, com 320 tokens de prefill em
45,560 s e 178 tokens gerados em 5,347 s. O validador da fixture reprovou
os valores exatos com `OUTPUT_SOURCE_INVALID / synthetic_values`. A resposta
rejeitada dessa rodada não foi preservada. A divergência específica permanece
indeterminada.

**Nova linha de base com modelo residente, 22/11/2026.** Ollama 0.40.17,
`LOCAL_ONLY`, em loopback. O manifesto atual em disco (`0bfd9b30…`) referencia
o manifesto histórico (`d8b0f5e9…`), que a API anuncia. O blob dos pesos
(`a9d0a3e1…`) teve seu SHA-256 verificado. O runner selecionou CUDA na RTX
5060 com 33/33 camadas transferidas para a GPU. Uma carga sem geração foi
concluída em 28,309 s. O mesmo processo do runner foi confirmado residente
antes e depois da única chamada compacta. O log do runner registrou prefill
parcial de 316 dos 320 tokens em cerca de 59,59 s. A operação expirou na janela
de 60 s e nenhum token de resposta chegou ao executor. A validação factual
ficou `NOT_PERFORMED`. Não houve retry, chamada completa ou inferência remota.

**Evidências existentes.** A R2 está documentada na seção anterior. Para
22/11, o diretório local não versionado
`%TEMP%/finanalytics-r4d3-resident-cf2f52a914a349808a17b55846e68bd0/`
contém `preflight.json`, `resident-round/round-report.json`,
`resident-round/compact-server-events.txt` e `compact-resident/report.json`.
As evidências não foram copiadas para o repositório.

O proprietário suspendeu temporariamente novas validações desse modelo no
ambiente atual e preservou o adaptador. A decisão é de priorização. A qualidade
factual do modelo segue sem aceite e o despacho operacional continua bloqueado.
Qualquer retomada requer autorização expressa, justificativa técnica delimitada
e aplicação dos critérios originais de desempenho e fidelidade.

### R4-D.4 / R3.2 — Consolidação do protocolo de homologação local Qwen 3.5 4B (sem inferência real) — 2026-12-16

**Estado técnico:** `HOMOLOGATION_KIT_READY / LIVE_INFERENCE_BLOCKED` (R4 fechado, auditoria durável em SQLite dedicado pendente, sem execução LIVE nesta rodada).

**Reutilização integral da arquitetura existente (zero novo motor ou serviço paralelo):**
- **Sonda loopback (4 eixos ortogonais):** `backend/application/services/ollama_local_probe.py` (`POST /api/v1/operations/ai/probe-local`) separa explicitamente `service_available`, `model_installed` (`qwen3.5:4b`), `configured_policy_state` e `inference_authorization` (`unmet_requirements`). Uma flag isolada (`OLLAMA_EXECUTION_ENABLED=True`) produz `POLICY_ENABLED_GATES_CLOSED` e nunca equivale a `EXECUTION_AUTHORIZED`.
- **Kit de homologação e inventário somente leitura:** `backend/application/services/qwen_homologation.py` + `tests/unit/test_qwen_homologation_harness.py` reutilizam `LocalPlanningProjectionExplainer`, `PlanningScenarioCertification`, `approved_representation`, `PlanningExplanationFactualValidator` e `ProviderNeutralAIService`.
- **Linha de base de hardware coletada em 16/12/2026 (somente leitura, sem acionar Ollama/GPU):** Windows 10 AMD64, Python 3.14.0, 16 núcleos lógicos de CPU, 32.608 MiB RAM total (16.622 MiB disponível; mínimo recomendado 6.144 MiB para `qwen3.5:4b` `Q4_K_M`).

**Critérios obrigatórios para a próxima rodada autorizada (endereçando os bloqueios de R4-D.3):**
1. Provisionar trilha durável de auditoria de IA em SQLite dedicado e abrir explicitamente o gate R4 apenas no ambiente isolado de homologação.
2. Comparar perfis `CPU_ONLY` (`num_gpu=0, temperature=0, num_ctx=4096`) e `GPU_OFFLOAD` (`num_gpu=-1`) registrando `latency_ms` (incluindo prefill — principal gargalo observado em R4-D.3 na RTX 5060), `tokens_per_second` e `peak_memory_mb`.
3. Exigir **0 divergências factuais** (`PlanningExplanationFactualValidator` + `compare_explanation_with_deterministic`) em relação a `approved_representation(context)`.
4. Validar fail-closed para timeout (`AIErrorCode.TIMEOUT`), cancelamento (`CancellationResult.CANCELLED`), erro de transporte e recusa de qualquer ferramenta/escrita fora de R4-B.

### R5 — Homologação real local de `qwen3.5:4b-q4_K_M` (Ollama `0.40.22`, RTX 5060, dados sintéticos) — 2026-12-16

**Estado técnico:** `R5 HOMOLOGATED IN SYNTHETIC BENCHMARK / OPERATIONAL LIVE REMAINS GATED`.

- **Hardware e runtime efetivos:** Intel Xeon E5-2667 v4 (8 cores / 16 threads, 3,20 GHz), Windows 10 Pro, 31,8 GiB RAM (18,0 GiB livres), 159,1 GiB livres em `C:`, NVIDIA GeForce RTX 5060 (8.151 MiB VRAM total / ~6.300 MiB livres, driver `621.47`, CUDA `13.5`), Ollama `0.40.22` em `127.0.0.1:11434`. Modelos locais detectados: `qwen3.5:4b-q4_K_M` (3,3 GB), `qwen3.5:9b-q4_K_M` (6,6 GB), `gemma4:e4b-it-q4_K_M` (6,6 GB), `bonsai-2:9b` (3,2 GB) e `jstzwhc/Qwen3-TTS:latest` (1,0 GB). `llama3.2:3b` não está instalado.
- **Desempenho medido (`qwen3.5:4b-q4_K_M`, `think=false`, `temperature=0`, `seed=0`, 100% sintético):**
  - **Superação do bloqueio R4-D.3:** com Ollama `0.40.22` + driver `621.47`, o prefill quente de 301–768 tokens caiu do timeout de `59,59 s` (R4-D.3) para **`110–214 ms`** (`1.090–6.964 tok/s`).
  - **GPU offload (`100% GPU`, +3,75 GiB VRAM, 2,55 GiB livres):** carga a frio `5,27 s`, TTFT quente `279–342 ms`, geração **`66,4–86,3 tok/s`**, latência total quente **`2,6–5,9 s`** (ou `9,6 s` em saída de 807 tokens).
  - **CPU-only (`num_gpu=0`, `100% CPU`):** carga `4,66 s`, TTFT `7,79 s`, prefill `54,9 tok/s`, geração **`11,29 tok/s`**, latência total **`37,6 s`** (~7,1× mais lento que GPU).
  - **Consistência, segurança e controle:** 2 repetições do cenário de Planning foram **100% idênticas byte a byte**; prompt injection em Copilot R4-B foi recusada sem chamadas de ferramenta ou valores fabricados; timeout (`130,3 ms` → `TIMEOUT`), cancelamento de task (`CANCELLED`) e descarregamento de VRAM (`5.349 → 1.585 MiB`) validados.
- **Achados concretos de integração antes de habilitar uso operacional:**
  1. **Schema `PlanningExplanationFactualValidator`:** em `qwen3.5:4b-q4_K_M`, `summary`, `financial_meaning`, `important_assumptions`, `limitations` e `source_reference_ids` vieram 100% exatos, mas campos decimais em `scenario.values`/`assumptions` tipados como `STRING` genérico foram envelopados como `"{\"value\":\"50000.00\",\"unit\":\"BRL\"}"` (`OUTPUT_SOURCE_INVALID / planning_evidence`). Exige tipagem `DECIMAL_STRING` no schema ou manutenção determinística do bloco `scenario` no servidor.
  2. **Alinhamento `AIExecutionGuard` × `OllamaAIProvider`:** em `LOCAL_ONLY`, `AIExecutionGuard` ainda exige `EvidenceOrigin.SYNTHETIC_TEST` (recusando `PROVIDER_DISCOVERY`) e `max_output_tokens is not None`, enquanto `OllamaAIProvider` publica `max_output_tokens=None` e `context_tokens=4096` (inferior a `BUDGET=6144`).
  3. **Normalização pt-BR de chaves e prompt de sistema:** chaves em inglês (`certified_10_5_b`, `fire_target`) causaram traduções literais no modelo 4B (*"10,5 bilhões"*, *"objetivo de incêndio"*), eliminadas com `build_localized_ai_context_payload()`; o texto fixo *"incluem ficção"* em `ollama_provider.py` deve ser parametrizado antes do uso operacional.
  4. **Trilha durável de auditoria SQLite + gate R4** continuam pré-requisitos obrigatórios antes de qualquer ativação operacional.

### R5.1 — Correção contratual, homologação integral e comparativo 4B vs 9B (dados sintéticos) — 2026-12-17

**Estado técnico:** `R5.1 APPROVED FOR CONTROLLED LOCAL USE (4B) / LIVE OPERATIONAL GATE STILL CLOSED`.

- **Correções contratuais P0 concluídas e comprovadas (`242` testes Python aprovados):**
  1. **P0.1 (`AIExecutionGuard` + `EvidenceOrigin.PROVIDER_DISCOVERY`):** `IsolatedExecutionPolicy.allow_local_provider_discovery` (padrão `False`) permite `PROVIDER_DISCOVERY` em `LOCAL_ONLY` exclusivamente quando `provider.identity.locality == LOCAL`, `provider_id in authorized_local_provider_ids`, `provider.is_authorized_local_loopback is True` (`OllamaAIProvider` loopback + `cloud_disabled=True`), `model_id in allowed_model_ids` e `model_digest` SHA-256 válido. Nenhuma flexibilização para `REMOTE_ONLY`.
  2. **P0.2 (Contexto e teto de tokens):** `OllamaAIProvider` passou a publicar e impor `max_output_tokens` explícito com reserva obrigatória de entrada (`0 < max_output_tokens < context_tokens`, falha estruturada `TOKEN_BUDGET_EXCEEDED`). Para Planning, `context_tokens=8192` + `max_output_tokens=2048` alinha integralmente `BUDGET(4096, 2048, 6144)`.
  3. **P0.3 (`PlanningExplanationFactualValidator`):** `_schema()` em `explain_certified_planning_scenario.py` tipa campos decimais de `scenario.values` e `scenario.assumptions` como `OutputValueType.DECIMAL_STRING` (regex canônica na gramática GBNF e no `CanonicalOutputValidator`), rejeitando objetos serializados (`{"value":...}`) e mutações sem flexibilizar a validação factual.
  4. **P0.4 (Localização pt-BR e prompt operacional):** `ai_context_localization.py` (`build_localized_ai_context_payload`) integrado ao Advisor, Copilot e Planning (mantendo chaves canônicas da API intactas) e prompt operacional de `ollama_provider.py` limpo da expressão *"incluem ficção"* fora de demos sintéticas.
- **Homologação integral e comparativo `qwen3.5:4b-q4_K_M` vs `qwen3.5:9b-q4_K_M` (`context_tokens=8192`, `max_output_tokens=2048`, RTX 5060 8 GB VRAM, execução isolada sem carga simultânea):**
  - **`qwen3.5:4b-q4_K_M` (RECOMENDADO):** **6/6 tarefas aprovadas** (incluindo fluxo integral `LocalPlanningProjectionExplainer` + `AIExecutionGuard` + `PlanningExplanationFactualValidator` com `VALIDATED` e `deterministic_equivalence=True` em `12,23 s`, `64,01 tok/s`, TTFT `508 ms`), **4/4 testes negativos bloqueados**, `3.209 MiB` (**100% GPU**, 0% CPU offload), aquecimento `7,85 s`, latências `5,51–12,23 s` (`33,7–64,0 tok/s`).
  - **`qwen3.5:9b-q4_K_M` (EXPERIMENTAL / LIMITADO POR VRAM):** **5/6 tarefas aprovadas**, falhou no fluxo integral de Planejamento (`CANCELLED` ao atingir o teto de `180 s`, TTFT `48,85 s`). Ocupou `6.091,8 MiB` com offload híbrido **`87,7% GPU / 12,3% CPU`** e pico de `7.868 / 8.151 MiB` VRAM (`29 MiB` livres na carga), causando degradação severa (`3,79–5,96 tok/s`, `53–73 s` nas tarefas 1–2; `31,6–33,5 tok/s` após liberação parcial de VRAM nas tarefas 4–6).
- **Preparação operacional P3:** seleção de modelo local padrão (`qwen3.5:4b-q4_K_M` padrão; `qwen3.5:9b-q4_K_M` experimental com aviso de VRAM) preparada em Configurações (`/settings`), Advisor, Copilot e explicações de Planning/FIRE, preservando todos os gates fechados (`llm_used=False`, `r4_gate_open=False`, `durable_audit_ready=False`).
- **Decisão GO/NO-GO:** **GO condicional para `qwen3.5:4b-q4_K_M`** em laboratório/uso local controlado mediante provisionamento da trilha durável SQLite e abertura explícita do gate R4 no servidor; **NO-GO para `qwen3.5:9b-q4_K_M`** como padrão em GPUs de 8 GB VRAM.

### R5.2 — Auditoria durável R4-F/P5, consolidação Playwright e prontidão operacional `LOCAL_ONLY` — 2026-12-18

**Estado técnico:** `R5.2 DURABLE AUDIT & CONTROLLED RUNTIME READY (DISPOSABLE PROVEN) / OPERATIONAL R4 GATE REMAINS CLOSED`.

- **Auditoria durável SQLite R4-F/P5 (P0):**
  - `OllamaAIProvider` admitido no `IsolatedAIRuntime` estritamente em `LOCAL_ONLY` + loopback (`is_authorized_local_loopback=True`), publicando `model_version` (`4.2B/Q4_K_M`) e custo local conhecido zero (`0.000000 BRL`).
  - `LocalPlanningProjectionExplainer` integrado ao fluxo durável (`INTENT` confirmado → despacho → `PlanningExplanationFactualValidator` → `RESULT` confirmado com `FactualValidationStatus.VALIDATED` ou `FAILED`/`CANCELLED`), falhando de forma fechada (`RequiredAuditError`) quando a auditoria durável obrigatória está ausente, volátil ou corrompida.
  - Isolamento estrito por titular (`inspect_owned_audit`) e recuperação auditável de `INTENT` interrompido (`recover_interrupted_execution`) sem replay de inferência nem alteração do `INTENT` original; zero vazamento de prompts, respostas privadas, e-mail, UUID ou valores financeiros nos bytes do SQLite.
- **Consolidação frontend e investigação de rotas (P1):**
  - **47 vs 48 rotas:** confirmado **zero regressão** — todas as **49 páginas `page.tsx`** do App Router permanecem presentes (`45` estáticas `○` + `5` dinâmicas `ƒ` incluindo `/_not-found` = `50` rotas compiladas; `47/47` refere-se apenas ao contador de páginas pré-renderizadas estaticamente após `/` passar a dinâmica `ƒ`).
  - **Playwright sintético (`6/6` aprovados em `8,4 s`):** `fullstack-neon-r3.spec.ts` + `r5-2-local-ai-readiness.spec.ts` comprovam Configurações (`/settings?tab=ai`), Advisor, Copilot, Central de Inteligência, D7 e `ProjectionExplainerCard` (incluindo confirmação de que `preferred_model_id=qwen3.5:9b-q4_K_M` é sobreposto pela política do servidor para `effective_model_id=qwen3.5:4b-q4_K_M` com `llm_used=false`).
- **Configuração operacional controlada `LOCAL_ONLY` (P2):**
  - `LocalAIOperationalProfile` + `ControlledLocalAIRuntime` (`backend/application/services/local_ai_operational_runtime.py`): `qwen3.5:4b-q4_K_M` padrão, `http://127.0.0.1:11434`, `cloud_disabled=True`, `max_concurrency=1`, `context_tokens=8192`, `max_output_tokens=2048`, `keep_alive="1m"` + `release_vram()`, validação factual obrigatória, fallback determinístico explícito e auditoria durável obrigatória (`r4_gate_open=False` por padrão).
  - Prova real sintética em Ollama loopback + SQLite descartável aprovada (`APPROVED`, `17,9 s`, `VALIDATED`, `2` registros HMAC `INTENT`+`RESULT`, `968 in / 742 out`, `0` vazamentos sensíveis, `ollama ps` vazio pós-`release_vram`).
- **Decisão GO/NO-GO:** **GO para preparação operacional controlada (aguardando apenas provisionamento OPS autorizado do SQLite dedicado de auditoria com ACL + chave privada e abertura explícita do gate R4 pelo proprietário/Codex).**

### R5.3 — Integração operacional final da IA local (Planning, FIRE, Advisor e Copilot R4-B) — 2026-12-18

**Estado técnico:** `R5.3 CODE & SYNTHETIC FULL-STACK HOMOLOGATED (4/4 SURFACES) / OPERATIONAL R4 LIVE REMAINS GATED FOR CODEX OPS`.

- **Integração efetiva ao `ControlledLocalAIRuntime` (`backend/api/routers/ai_assistant.py`, `backend/application/services/local_ai_operational_runtime.py`):**
  - `POST /api/v1/ai/explain-projection` (Planning e FIRE), `POST /api/v1/ai/advisor/analyze` e `POST /api/v1/ai/copilot/query` agora operam integrados ao mesmo `ControlledLocalAIRuntime` via dependência de servidor `get_controlled_local_ai_runtime()`.
  - Configuração definitiva `LOCAL_ONLY`: `qwen3.5:4b-q4_K_M`, loopback `http://127.0.0.1:11434`, `cloud_disabled=True`, `context_tokens=8192`, `max_output_tokens=2048`, `max_concurrency=1`, `timeout_seconds=30`, `think=False`, auditoria durável obrigatória e fallback determinístico explícito.
  - A execução exige simultaneamente os 6 pré-requisitos do servidor (autorização vigente, `r4_gate_open=True`, auditoria durável `AuditGuarantee.DURABLE` + `AIAuditEventFactory`, `OLLAMA_EXECUTION_ENABLED=True`, política `LOCAL_ONLY` e modelo admitido pelo servidor). Falha na auditoria obrigatória responde `503 REQUIRED_AUDIT_UNAVAILABLE` (fail-closed, zero chamadas ao provedor).
- **Validação factual por superfície:**
  - Planning e FIRE: `PlanningExplanationFactualValidator` (esquema `DECIMAL_STRING` canônico + equivalência exata com `ForwardProjectionEngine`).
  - Advisor e Copilot R4-B: `validate_advisor_grounded_output` e `validate_copilot_grounded_output` (bloqueio de ferramentas/escritas, referências estritamente ancoradas às fontes autorizadas, bloqueio de qualquer valor monetário/percentual fabricado e obrigatoriedade de preservar limitações e campos ausentes).
- **Homologação real FastAPI + Ollama loopback (`qwen3.5:4b-q4_K_M`) + SQLite descartável (100% sintético):**
  - **Planning (`10,4 s`)**, **FIRE (`10,2 s`)**, **Advisor + Copilot R4-B concorrentes (`8,9 s` combinados sob `max_concurrency=1`)**: **4/4 superfícies `APPROVED` / `APPROVED_LOCAL_AI`**, `factual="VALIDATED"`, `8` eventos HMAC íntegros (`4 INTENT + 4 RESULT`, `unresolved_intents=[]`), `0` vazamentos sensíveis e VRAM liberada (`ollama ps` vazio).
  - Condições adversas comprovadas via FastAPI (`253/253` testes Python): indisponibilidade (`503`), JSON inválido, fabricação de números, timeout, cancelamento, concorrência e falha de auditoria (`503 REQUIRED_AUDIT_UNAVAILABLE`). Fallback determinístico sempre sinaliza `llm_used=False`, `fallback_used=True` e `ai_narration=None`.
- **Decisão GO/NO-GO para ativação R4 LIVE:** **GO de engenharia (código, contratos, validação factual, auditoria durável, fallback e UI)** / **NO-GO operacional até o Codex concluir a custódia/provisionamento do SQLite dedicado de auditoria e o proprietário autorizar explicitamente a abertura do gate R4 + `OLLAMA_EXECUTION_ENABLED`.**

### R5.4 — Conclusão da composição operacional da auditoria e correção do provider Gemini incompleto — 2026-12-19

**Estado técnico:** `R5.4 READY FOR CODEX OPS PROVISIONING / R4 & OLLAMA_EXECUTION_ENABLED REMAIN CLOSED BY DEFAULT`.

- **Achado 1 — Composição operacional do SQLite dedicado (`audit_storage.py`, `sqlite_audit.py`, `audit_backup.py`, `operational_audit.py`, `config.py`, `ai_assistant.py`, `operations_status.py`):**
  - Distinção explícita em tipo e fronteira entre `AuditStorageTier.DISPOSABLE` (`DisposableAuditStorage` + `SQLiteDemoAuditSink`, 100% preservados) e `AuditStorageTier.OPERATIONAL` (`OperationalAuditStorage` + `OperationalSQLiteAuditSink`), com recusa mútua entre tiers.
  - `OperationalAuditStorage` reutiliza integralmente o motor Win32 NTFS/Authz/pinned-handles/mutex de P1/P2/P3, exigindo subdiretórios disjuntos (`store` e `keys`) estritamente sob `%LOCALAPPDATA%\FinAnalytics\security\ai-audit` (rejeitando workspace, diretório do banco financeiro `DATABASE_URL`, `Temp` e raízes descartáveis registradas).
  - `OperationalSQLiteAuditSink` exige `PrivateAuditConfiguration` v2 (`capacity_bytes=1 GiB`, `retention_months=24`, chaves HMAC `chain_keys` e `scope_keys` independentes). O runtime (`compose_operational_local_ai_runtime`) sempre abre com `create=False` (nunca provisiona silenciosamente) e falha fechado (`UNAVAILABLE_FAIL_CLOSED` / `503 REQUIRED_AUDIT_UNAVAILABLE`) diante de ausência, revogação ou violação de ACL Windows.
  - Novas variáveis opt-in em `config.py` (todas `None`/`False` por padrão, sem alterar `.env`): `AI_OPERATIONAL_AUDIT_DIR`, `AI_OPERATIONAL_AUDIT_CONFIG_FILE` e `AI_R4_GATE_OPEN`.
- **Achado 2 — Recusa contratual do `GeminiAIProvider` incompleto (`gemini_provider.py`):**
  - `require_planning_simulation()` e `require_planning_laboratory()` validam explicitamente os atributos obrigatórios da instância sem mascarar exceções nem flexibilizar gates, garantindo `AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)` em vez de `AttributeError` para instâncias não inicializadas (`object.__new__(GeminiAIProvider)`).
- **Evidências de validação:**
  - Preservação + storage (`test_ai_audit_preservation.py` **40/40**, `test_ai_audit_storage.py`, `test_planning_explanation_preservation.py`): **113/113 aprovados** (`0` falhas).
  - Composição operacional R5.4 + custódia Windows + R5.1–R5.3 (`test_r5_4_operational_audit_composition.py`, `test_windows_audit_custody.py` e suítes R5.1–R5.3): **255+ testes aprovados** (`0` falhas).
  - Prova real FastAPI + Ollama loopback (`qwen3.5:4b-q4_K_M`) + `OperationalSQLiteAuditSink` (ACL Windows nativa em raiz isolada): `200 APPROVED` (`13,7 s`, `VALIDATED`, `2` registros HMAC, `0` vazamentos), violação de ACL -> `UNAVAILABLE_FAIL_CLOSED` / `503 REQUIRED_AUDIT_UNAVAILABLE`, e `ollama ps` vazio pós-liberação de VRAM.
- **Decisão GO/NO-GO:** **GO para provisionamento operacional da auditoria dedicada pelo Codex** seguindo o procedimento explícito `provision_operational_audit_store(...)` (gates R4 e `OLLAMA_EXECUTION_ENABLED` permanecem fechados até autorização específica).

### R5.8 — Contexto mínimo inteligente, estabilização e preparação de homologação do Advisor/Copilot — 2026-12-20

**Estado técnico:** `R5.8 COMPACTION VERIFIED ON LARGE SYNTHETIC CONTEXTS (7/7 REAL OLLAMA 4B PASS) / READY FOR OWNER-AUTHORIZED AUTHENTICATED PASS ON ADVISOR & COPILOT`.

- **P0 — Compactação determinística e mapeamento verificável de referências (`ai_context_compactor.py`, `local_ai_operational_runtime.py`):**
  - Eliminada duplicação entre `available_facts` do Advisor e `r4b_context` (`read_home_context`), agrupados indicadores indisponíveis por motivo, removidos campos exclusivamente de UI (`href`, boilerplate de `SmartValue`) e adotados identificadores curtos verificáveis (`R1..Rn`) com re-hidratação bijetiva no servidor para as referências canônicas originais.
  - Preservação integral de strings `Decimal` (corrigida regex do validador numérico para precisão arbitrária sem enfraquecer o bloqueio de números inventados), moeda, competência, autoridade, cobertura, limitações e resposta determinística completa à interface. Omissões por teto extremo são declaradas explicitamente em `escopo_contexto` (`truncamento_silencioso=False`).
  - Redução medida em contextos sintéticos equivalentes aos reais: Advisor `10.223 → 4.016` tokens estimados (`2.779` tokens reais no Qwen, `-60,7%`, refs `34 → 14`); Copilot `HOME` `7.671 → 3.110` estimados (`2.132` reais no Qwen, `-59,5%`, refs `23 → 12`), mantendo `> 5.000` tokens de margem dentro da janela de `8192`.
- **P1 — Avaliação empírica de timeout e desempenho (`qwen3.5:4b-q4_K_M`, `LOCAL_ONLY`, `max_concurrency=1`):**
  - Benchmark real em Ollama loopback (7 execuções: Advisor frio + 2 quentes + Copilot `HOME`, `PLANNING`, `GOAL`, `FIRE`): **7/7 `llm_used=True`, `fallback_used=False`, `factual=VALIDATED`**, cadeia HMAC íntegra (`14` eventos, `0` erros, `0` intenções órfãs, `0` vazamentos).
  - Latência: Advisor frio `12,2 s` (`5,6 s` carga + `6,7 s` TTFT, `72,7 tok/s`), Advisor quente `4,1 s` (`439–453 ms` TTFT); resumo quente (6 execuções): `min 4,08 s`, `p50 7,93 s`, `p95 10,47 s`; VRAM `2.456 → 6.423 MiB` (`3,4 GB` modelo, `100% GPU`, zero offload) → `2.383 MiB` pós-`release_vram()`.
  - **Política de timeout submetida à aprovação:** o valor `timeout_seconds=60` introduzido na R5.7 acomoda com folga carregamento frio + geração máxima (`~37 s` pior caso), enquanto o p95 quente pós-compactação é `10,5 s` (frio `12,2 s`). Recomendação submetida para decisão permanente do titular: **`45 s`** (ou manter **`60 s`** como teto de segurança rígido); o perfil atual permanece em `60 s` até definição formal.
- **P2 — Frontend (`formatters.ts`, `localAiPreference.ts`, `LocalModelSelector.tsx`, `AdvisorCopilotPanels.tsx`, `ProjectionExplainerCard.tsx`, `settings/page.tsx`, `insights/page.tsx`, `operations_status.py`):**
  - Badges estáticos de IA bloqueada substituídos pelo estado efetivo autorizado pelo servidor (com cache efêmero em memória na sessão para Planning/FIRE sem adicionar requisições extras).
  - Corrigidas chaves React duplicadas em fatos `MARKET_LAST_KNOWN`, arredondamento visual seguro (BigInt half-up) para percentuais com precisão excessiva (preservando o valor canônico em `title`) e cancelamento explícito com `AbortController` + renderização completa das listas estruturadas de narração IA.

### R5.9 — Homologação autenticada com dados reais e consolidação da IA local (`LOCAL_ONLY`) — 2026-12-20

**Veredito:** **`HOMOLOGADO (LOCAL_ONLY / Qwen 3.5 4B)` — 9/9 fluxos autenticados aprovados (`llm_used=true`, `VALIDATED`, cadeia HMAC íntegra).**

- **Política operacional consolidada e aprovada pelo titular:**
  - Modelo padrão: `qwen3.5:4b-q4_K_M` em `LOCAL_ONLY` (Ollama loopback `127.0.0.1:11434`, `100% GPU`, `3,4 GB` VRAM, zero offload CPU).
  - Limites rígidos: `context_tokens=8192`, `max_output_tokens=2048`, `max_concurrency=1`, **`timeout_seconds=60`** como teto total absoluto (espera por concorrência + preparação + inferência, corrigido em OPS R5.9.1 via `operational_audit.py` + `local_ai_operational_runtime.py` + `planning_projection_explainer.py`).
  - Auditoria durável SQLite dedicada em `%LOCALAPPDATA%\FinAnalytics\security\ai-audit` (`ACTIVE`, ACL Windows restritiva, cadeia HMAC-SHA256 verificada com `0` erros e `0` intenções órfãs em `52` registros acumulados).
- **Evidências da homologação autenticada pós-OPS R5.9.1 (dados reais autorizados, modo estritamente read-only, sem valores financeiros pessoais registrados):**
  - **Advisor (`POST /api/v1/ai/advisor/analyze`):**
    - `ALL` (frio, `seq 37→38`): `llm_used=true`, `VALID/VALIDATED`, `3.763` in / `287` out (`4.050` tokens), `55,40 s` (carga fria dentro do teto de `60 s`), `43` refs canônicas restauradas.
    - `BANKING` (quente, `seq 39→40`): `llm_used=true`, `VALID/VALIDATED`, `3.192` in / `338` out (`3.530` tokens), `14,51 s`, `28` refs canônicas, isolamento estrito sem vazamento de `WEALTH`.
    - `WEALTH` (quente, `seq 41→42`): `llm_used=true`, `VALID/VALIDATED`, `3.075` in / `286` out (`3.361` tokens), `12,78 s`, `39` refs canônicas, isolamento estrito sem vazamento de `BANKING`.
  - **Copilot R4-B (`POST /api/v1/ai/copilot/query`):**
    - `HOME` (quente, `seq 43→44`): `llm_used=true`, `VALID/VALIDATED`, `3.360` in / `701` out (`4.061` tokens), `25,86 s`, `23` refs canônicas.
    - `PLANNING` (quente, `seq 45→46`): `llm_used=true`, `VALID/VALIDATED`, `522` in / `328` out (`850` tokens), `12,37 s`, `4` refs canônicas.
    - `GOAL` (quente, `seq 47→48`): `llm_used=true`, `VALID/VALIDATED`, `3.690` in / `689` out (`4.379` tokens), `26,11 s`, `21` refs canônicas.
    - `FIRE` (quente, `seq 49→50`): `llm_used=true`, `VALID/VALIDATED`, `533` in / `365` out (`898` tokens), `13,15 s`, `6` refs canônicas.
  - **Explicações de Planejamento e FIRE (`POST /api/v1/ai/explain-projection`):**
    - Planejamento (`seq 33→34`): `llm_used=true`, `VALID/VALIDATED`, `969` in / `743` out (`1.712` tokens), `26,09 s`.
    - FIRE (`seq 35→36`): `llm_used=true`, `VALID/VALIDATED`, `974` in / `748` out (`1.722` tokens), `28,17 s`.
  - **Endurecimento P1/P2:** regex numérica bloqueando inteiros monetários fabricados e equivalências indevidas (escalonamento `×100` restrito a citações explícitas com `%`); isolamento de `R1..Rn` por execução/domínio; limpeza do cache de autorização R4 em logout/401/revogação (`resetServerAiAuthorization()`); cancelamento via `AbortController` validado na UI (sem afirmar parada imediata da GPU) e sem intenções órfãs na auditoria (`seq 51→52`, `UNRESOLVED=0`).
- **Matriz final da fase de IA (`HOMOLOGADO` / `FALLBACK` / `BLOQUEADO`):**
  - **`HOMOLOGADO` (`LOCAL_ONLY`, `qwen3.5:4b-q4_K_M`):** Explicação de Planejamento, Explicação de FIRE, Advisor (`ALL`, `BANKING`, `WEALTH`), Copilot R4-B (`HOME`, `PLANNING`, `GOAL`, `FIRE`), Configurações de IA (sonda sob demanda + governança), Central de Inteligência (análise determinística + badges dinâmicos), Auditoria Durável SQLite HMAC.
  - **`FALLBACK` (determinístico honesto sob demanda):** acionado automaticamente (`llm_used=false`, `fallback_used=true`, `ai_narration=None`) diante de indisponibilidade do Ollama, timeout > `60 s`, rejeição de schema/validação factual ou escopo insuficiente; falha fechada (`503 REQUIRED_AUDIT_UNAVAILABLE`) se a auditoria obrigatória estiver indisponível ou violada.
  - **`BLOQUEADO` (fora do escopo autorizado atual):** provedores remotos (Gemini API / nuvem — exigem consentimento versionado e redação prévia), modelos experimentais fora da política do servidor (`qwen3.5:9b-q4_K_M` restrito por VRAM de 8 GB), ferramentas de escrita financeira / confirmação autônoma de importações e automações em segundo plano.
- **Pendências residuais não bloqueantes da fase de IA:**
  - Polimento menor de prompt/prosa: ocasionalmente o modelo cita identificadores curtos inline (`R1..R19`) dentro do texto corrido da narração (embora o array estruturado de referências permaneça 100% canônico) ou termos técnicos de enum em ausências (`FIRE_RETIREMENT_SPENDING`).
  - Latência a frio em `Advisor ALL` (`55,4 s`, próximo ao teto de `60 s`): recomenda-se acompanhar aquecimento/carga fria em uso cotidiano; execuções quentes ficam estáveis entre `12,4 s` e `26,1 s` (amostra pequena, sem tratar como SLA garantido).
