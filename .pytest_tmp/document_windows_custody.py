from pathlib import Path
sections = {
'AI_AND_LLM.md': '''## TSK-R4-F1 — custódia Windows read-only — 2026-11-14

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

''',
'CURRENT_STATE.md': '''## 2026-11-14 — TSK-R4-F1, custódia Windows implementada

Baseline develop 04da39a05fc891c3dc3f56eadc954a00f878c4f3. O proprietário autorizou
P1/P2, validador nativo read-only, integração antes das chaves, ACL somente em
fixtures próprias, regressões e commit local. .pytest_tmp preexistente preservado.

windows_audit_custody.py utiliza token/SID real do processo e AuthzAccessCheck.
O carregador audit_configuration.py integra a verificação antes da leitura das
chaves e em assert_current. Handles mantêm a cadeia aberta, recusam reparse,
bloqueiam rename e escrita do arquivo; leitura ocorre no mesmo handle validado,
com rechecagem de identidade e segurança. AI_AND_LLM.md contém o perfil e limites.
Não foi usada inspeção textual de ACE como substituta da decisão nativa de acesso.

A seleção Windows/F1/CF/R4 passou 191 testes, incluindo 17 testes de custódia e
25 de F1. A seleção adicional Gemini/Planning Gemini foi tentada com MockTransport,
mas o runtime não possui google-genai, requerido pelo manifesto em 2.34.0.
A primeira falha isolada foi ImportError de google.genai, anterior ao SDK.
A bateria adicional foi interrompida. Também foi confirmada ausência do SDK no
.venv e no runtime Python anterior. Nenhum pacote foi instalado. As adaptações
dessas duas fixtures foram compiladas, mas suas regressões SDK permanecem pendentes.

Não foram comprovados tokens reais de outros usuários/SYSTEM/Administrators,
reparse/junction adversarial em teste nativo, contas de domínio, ACEs condicionais,
volumes remotos, não NTFS, ataque por administrador ou processo hostil do mesmo SID.
Perfil não suportado é recusado. Não houve inspeção de ACL operacional real.

Sem mudanças de ACL operacional, certificados, credenciais, ledger, Engines,
Health/Pierre, retenção, recuperação, permits reais, LIVE, push ou deploy.
As únicas ACLs modificadas pertencem às fixtures verificadas como descartáveis.
R4-C mantém o encerramento original. R4-F operacional, P3/P4/P5, R7 e 10.5-B
mantêm seus gates. Próximo passo de validação é disponibilizar o SDK declarado
em ambiente descartável e concluir as duas regressões mockadas pendentes.

''',
'IMPLEMENTATION_ROADMAP.md': '''## 2026-11-14 — continuação delimitada TSK-R4-F1, custódia Windows

P1/P2 autorizadas e implementadas no carregador privado, usando SID do processo,
AuthzAccessCheck e leitura com handles fixados. Perfil e limites em AI_AND_LLM.md.
191 testes nativos/F1/CF/R4 passaram. Duas regressões consumidoras Gemini com
MockTransport dependem do google-genai==2.34.0 ausente nos ambientes instalados;
CURRENT_STATE.md registra a limitação. Não houve instalação de dependências.

O incremento mantém o sink descartável, dispatch operacional bloqueado e P3/P4/P5
pendentes. Concluir a regressão SDK em ambiente isolado precede a próxima decisão
de localização/custódia operacional, retenção e recuperação. R7 e Portfolio
Intelligence mantêm os gates. Nenhuma fase ou arquitetura paralela foi criada.

''',
'SECURITY_AND_GOVERNANCE.md': '''## 2026-11-14 — P1/P2 e validador Windows read-only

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

'''}
for name, section in sections.items():
 p=Path('project/wealth-intelligence')/name
 text=p.read_text(encoding='utf8'); first,rest=text.split('\n',1)
 p.write_text(first+'\n\n'+section+rest.lstrip('\n'),encoding='utf8',newline='')
