# Open Finance 03 — piloto assistido Nubank no Pluggy Passport

**Consulta às fontes oficiais:** 31/12/2026 UTC. **Estado:** `TRIAL` para o laboratório sintético; `ASSESS` para a conexão pessoal. Este registro complementa [Open Finance 02](OPEN_FINANCE_02_REPORT.md), [autoridade dos dados](../DATA_AND_SOURCE_OF_TRUTH.md) e [segurança](../SECURITY_AND_GOVERNANCE.md). Não altera autoridade financeira, contratos operacionais ou políticas de retenção. O titular escolheu **Nubank** como única instituição do ensaio; conta, produtos e cobertura ainda não foram comprovados.

## 1. O contrato vigente que importa ao piloto

O **Meu Pluggy foi renomeado Pluggy Passport**. O uso pessoal das próprias contas é gratuito, com até cinco conexões. A [página oficial do Passport](https://www.pluggy.ai/passport) e o [guia técnico pessoal](https://v2.docs.pluggy.ai/pt/docs/guides/meu-pluggy-personal-use) instruem criar a integração pessoal no **Passport**, em “Acesso via API”; o Dashboard é para integrações existentes/comerciais. Uma nova conexão não é compartilhada automaticamente com a API. A API pessoal não disponibiliza a enumeração de `GET /v2/items`; `itemId` vem de “Conexões na API” ou de webhook autorizado. O exemplo `/transactions` no guia pessoal está desatualizado para aplicações novas; a [referência atual](https://v2.docs.pluggy.ai/en/reference/basic-concepts) exige `GET /v2/transactions` e cursor.

| Recurso | Contrato documentado | Uso neste ensaio |
|---|---|---|
| Cadastro e API pessoal | [Passport](https://www.pluggy.ai/passport): uma conta pessoal, verificação por conexão PF do mesmo titular, API criada em “Acesso via API”, secret mostrado uma vez. | Uma conexão Nubank, selecionada explicitamente para API; sem Dashboard ou MCP. |
| Autenticação | [Authentication](https://v2.docs.pluggy.ai/en/reference/authentication): `POST /auth` gera `apiKey` por 2 horas; Client Secret novo expira em 180 dias. | Servidor apenas; segredo e chave nunca no frontend/chat/log. `connectToken` não autoriza leitura completa de transações. |
| Consentimento | [Item lifecycle](https://docs.pluggy.ai/en/docs/connections/item-lifecycle) e [guia pessoal](https://v2.docs.pluggy.ai/pt/docs/guides/meu-pluggy-personal-use): `GET /items/{id}` traz estado/expiração; `LOGIN_ERROR` ou consentimento vencido requer intervenção humana. | Validar item antes de ler; lista vazia após expiração não prova saldo zero. |
| Contas | [Accounts](https://docs.pluggy.ai/en/reference/account/accounts-retrieve): `GET /accounts?itemId=...` expõe ID, item, tipo e moeda quando disponíveis. | Comparar vínculo item→conta e titularidade autorizada localmente; `itemId` isolado não comprova titular. |
| Transações | [Cursor list](https://v2.docs.pluggy.ai/en/reference/transaction/transactions-list-by-cursor): `accountId` obrigatório, `results`/`next`, até 500 por página, `createdAtFrom` em UTC. [Produto](https://v2.docs.pluggy.ai/en/docs/products/transactions): `PENDING` cobre itens ainda não efetivados e atualizações podem chegar tarde. | Primeira leitura limitada a uma página, depois somente se autorizado. `createdAtFrom` ajuda incremental, mas não prova completude nem substitui eventos de update/delete. |
| Faturas e investimentos | [Bills](https://v2.docs.pluggy.ai/en/reference/bill/bills-list) e [Investments](https://v2.docs.pluggy.ai/en/reference/investment/investments-list-by-cursor). | Apenas possível cobertura complementar. Não consultar na primeira chamada sem autorização própria ou concluir que Nubank os fornece. |
| Falhas | [Error codes](https://v2.docs.pluggy.ai/en/reference/error-codes): 401, 403, 429 e erros de item distinguíveis. | Interromper sem retry automático diante de revogação, 403, 429 ou limite institucional. |

`providerId` existe apenas em conexões reguladas quando fornecido pela instituição; não é identidade universal. A chave da observação é `(PLUGGY, instituição, itemId, accountId, transactionId)`, sempre ligada ao titular e consentimento revisados. Reconexão ou mudança de ID gera revisão, sem fusão automática com Pierre/OFX. Para `PENDING`, fatura aberta e parcelas futuras, não inferir realização nem obrigação completa. A cobertura de conta, cartão, faturas e investimentos depende da instituição, produto consentido e status da coleta; a escolha “Nubank” não prova nenhum desses campos.

## 2. Passos do titular, sem compartilhar segredos no chat

1. Abra [Pluggy Passport](https://passport.pluggy.ai/) pelo [site oficial](https://www.pluggy.ai/passport). Crie ou acesse sua conta pessoal. Confirme na tela a modalidade gratuita para dados próprios; não selecione plano comercial.
2. Na **Carteira**, escolha **Conectar minha conta** e selecione **Nubank**. Use uma conta sua, preferencialmente já presente no Pierre. Confira os produtos e o prazo exibidos antes de consentir.
3. Siga o redirecionamento para o aplicativo ou site oficial do Nubank e autorize pessoalmente o compartilhamento Open Finance. **Espere voltar ao Passport**; a conclusão do retorno é parte da conexão. Não envie senha, código, CPF, número de conta ou captura com dados privados ao agente.
4. Confirme que o Nubank aparece na Carteira e que a conta está verificada. Em **Acesso via API**, crie ou selecione seu time pessoal, marque **somente** essa conexão Nubank e clique **Criar acesso**. Em “Conexões na API”, aguarde **Disponível na API**. Guarde localmente o `itemId`; não o envie neste chat.
5. Guarde Client ID e Client Secret em custódia privada local aprovada para o backend, fora do Git, navegador, capturas e `.env` versionado. O secret aparece uma vez. Nenhum arquivo de credenciais ou variável operacional foi criado por este laboratório. A escolha exata de custódia/vínculo será revisada antes da primeira chamada.
6. Confira no Passport quais produtos ficaram disponíveis e a validade do consentimento. Para retirar acesso da integração, use **Acesso via API**; para acesso de apps/agentes, use **Passaporte**. A conexão bancária também pode ser revogada no app da instituição. Depois da revogação, interromper consultas e revalidar o estado; não tentar renovação silenciosa.

Ao terminar, o titular pode informar **apenas** “Nubank disponível na API” e os **tipos de produto** que a interface mostrou, sem identificadores ou valores. Se a tela divergir do fluxo oficial, interromper no ponto divergente e usar [suporte dentro do Passport](https://passport.pluggy.ai/support), sem criar uma segunda conexão por tentativa. A [FAQ oficial](https://v2.docs.pluggy.ai/pt/docs/get-started/faq) informa que uma conexão de outro titular pode aparecer no app, mas não fica disponível para API pessoal; a conferência de titularidade continua obrigatória.

## 3. Adaptador experimental e ensaio reproduzível

[lab_open_finance_03.py](lab_open_finance_03.py) estende o [laboratório OF02](lab_open_finance_02.py), somente com transporte fake e biblioteca padrão. Adiciona leitura de item/consentimento antes de contas e investimentos, janela incremental `createdAtFrom`, orçamento de páginas/linhas, identidade composta, `Decimal` textual, data original, moeda da conta, status e `retrieved_at`. Emite `EXTERNAL_OBSERVATION` com `INCREMENTAL_PARTIAL`; não cria requisição real, credencial, tabela, staging ou confirmação. Não comprova titularidade bancária real: o `Scope` dos testes é uma assertiva sintética prévia. Mudança de item/ID continua em revisão humana. Sem webhook e reconciliação, incremental não implica completude.

Comandos executados da raiz do repositório:

```powershell
python project/wealth-intelligence/research/lab_open_finance_02.py
python project/wealth-intelligence/research/lab_open_finance_03.py
```

Os testes OF03 cobrem item revogado/vencido/não pronto, conta fora do item, moeda incompatível, cursor fora do escopo, orçamento, 429, timestamp UTC, valor decimal, data de transação anterior à criação e reconexão sem merge. OF02 cobre ainda token vencido, paginação, investimento sintético, idempotência e duplicidade entre fontes. Isso é validação sintética de contrato, não homologação autenticada.

## 4. Próxima autorização específica, ainda não concedida

Depois de o titular concluir os passos 1–6 e aprovar a custódia privada, solicitar autorização separada para **uma única consulta read-only Nubank**: uma emissão `POST /auth` no backend local; uma leitura `GET /items/{itemId}`; uma página `GET /accounts?itemId=...`; e, após confirmar a conta escolhida, **no máximo uma página** `GET /v2/transactions?accountId=...`. Processar respostas apenas localmente para conferir status, identidade, moeda, datas, campos presentes, cobertura e comparação posterior com a conta Pierre; não registrar conteúdo financeiro em logs, prompts ou repositório, não escrever no ledger e não consultar faturas/investimentos nessa primeira execução. Encerrar em 401/403/429, consentimento inválido, titularidade ambígua ou incompatibilidade. Solicitar outra autorização para páginas adicionais/produtos ou qualquer importação.

**Custódia proposta:** referência privada por instalação e titular para Client ID/Secret, controle de acesso do usuário Windows e backend, `apiKey` de 2 horas só em memória, validade/revogação verificadas a cada ensaio; diretório privado fora do repositório, financeiro e auditoria. Isso ainda requer desenho operacional específico, sem arquivo real criado agora. Certificados Pierre/Wealth não autorizam Pluggy automaticamente.

**Para o Neon/Data Hub 04.1:** reservar namespace `PLUGGY`, `itemId`/conta/transação externos, produto/estado/cobertura, moeda e consentimento no contrato de observação; submeter IDs alterados e provável duplicidade à reconciliação humana. Não associar automaticamente Pluggy a Pierre/OFX, nem promover observações ao ledger. O painel de validade de certificações e alerta sete dias antes do vencimento continua pendente no [estado canônico](../CURRENT_STATE.md); este ensaio não o implementa.
