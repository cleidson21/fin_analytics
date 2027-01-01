# Data Hub 04 — arquitetura financeira multiorigem e reconciliação inteligente

**Consulta técnica:** 31/12/2026 UTC. **Estado:** proposta de arquitetura e laboratório sintético; nenhuma política financeira, migration, endpoint ou autorização operacional foi alterada. Este relatório registra evidência e opções para decisão; [DATA_AND_SOURCE_OF_TRUTH.md](../DATA_AND_SOURCE_OF_TRUTH.md), [SECURITY_AND_GOVERNANCE.md](../SECURITY_AND_GOVERNANCE.md), [DECISION_LOG.md](../DECISION_LOG.md) e contratos `LOCKED` continuam sendo os donos das regras aprovadas.

## 1. Diagnóstico delimitado do código atual

| Camada | Identidade e autoridade verificadas no código | Limite atual |
| --- | --- | --- |
| Ledger Pierre | `accounts` e `transactions` usam PK composta exata `(provider, external_id)`; [ADR-031](../DECISION_LOG.md#adr-031-certified-personal-local-pierre-ledger-scope) certifica instalação, titular, conexão, contas e capacidades. `LedgerMoneyResolver` mantém a autoridade monetária FIN-01; classificações e customizações preservam RAW. | `verify_runtime_scope()` recusa namespaces estranhos ao ledger. Atribuir um ID Pierre a OFX/CSV/Pluggy invalidaria a certificação. |
| Data Hub | [staging, vínculos, decisões e fatos observados](../../../backend/domains/data_hub/models.py) preservam SHA, parser, revisão, digest, decisão, vínculo revogável, titular e identidade externa composta. [Prévia](../../../backend/domains/data_hub/preview_engine.py) compara Pierre e observações em leitura; coincidência entre fontes é `PROBABLE_DUPLICATE`. | [Observed entries](../../../backend/domains/data_hub/observed_read.py) têm `in_certified_ledger=false` e `used_by_budget_or_balance_engines=false`. `matched_reference` sozinho não é prova de equivalência. Confirmação operacional continua fechada no checkpoint 03A. |
| Conta Data Hub | [Vínculo atual](../../../backend/domains/data_hub/ledger_identity.py) aponta por FK composta a uma conta Pierre existente, com chave opaca sensível a caixa. Titularidade declarada no upload não equivale à prova de vínculo; a confirmação tem autorização própria. | Uma conta sem identidade Pierre certificada não tem destino canônico no modelo atual. Portanto, os registros externos ainda **não** tornam saldo/orçamento/Health independentes de Pierre. |
| Leitores financeiros | [GovernedFinancialQuery](../../../backend/domains/pierre/repository.py), [orçamento](../../../backend/api/routers/monthly_budget.py), [Health](../../../backend/domains/health/repository.py) e [recorrências](../../../backend/api/routers/recurring_expenses.py) leem `Transaction` Pierre classificada, com resolução monetária e exclusões próprias. | Somar `data_hub_observed_entries` às consultas atuais duplicaria fatos e atravessaria as garantias de classificação, cobertura e moeda. Saldo líquido de fluxo não é saldo bancário certificado. |
| Cartão, transferências, estornos e parcelas | Tipo, status, classificação e conta são distintos da semelhança de descrição; REC-01–14 exclui transferências, pagamentos de fatura, estornos e parcelas de candidatos recorrentes. FIN-07 mantém parcelas observadas sem compra agrupada. | Um par transferência tem duas pernas legítimas. Pagamento de fatura não equivale às compras do cartão. Sem ID de compra, não há cronograma nem dívida futura certificável. |
| Meu Pluggy | [Open Finance 02](OPEN_FINANCE_02_REPORT.md) contém protótipo sintético e roteiro pessoal. Nenhum consentimento ou adaptador operacional foi ativado por este trabalho. | `itemId`, `accountId`, `transaction.id` e eventual `providerId` são identidades da fonte, não IDs Pierre nem prova de titularidade local. |

**Conclusão P0:** a infraestrutura atual já fornece evidência imutável e prévia de conflito. A lacuna para multiorigem é uma **autoridade de conta e decisão de reconciliação**, seguida de um read model financeiro explicitamente selecionado. A lacuna não se resolve adicionando `DATA_HUB_*` a `transactions` nem exibindo o total de observed entries como saldo.

## 2. Desenho recomendado

```mermaid
flowchart LR
  P[Ledger Pierre certificado] --> C[Propostas de correspondência]
  O[OFX/CSV observados e staging] --> C
  F[Pluggy futuro consentido] --> C
  C --> D[Revisão do titular com decisão append-only]
  D --> A[Mapa de conta e autoridade por fonte/intervalo]
  A --> R[Read model financeiro governado]
  P --> R
  O --> R
  R --> E[Leitores existentes: saldo, orçamento, Health]
  R --> I[IA: contexto mínimo com cobertura]
```

O diagrama é **proposta**, não composição instalada. `R` deve escolher uma única representação autorizada de cada evento econômico para o recorte consultado; não faz `UNION ALL` indiscriminado. Pierre RAW e Data Hub observed permanecem nas tabelas existentes. A primeira implementação útil é uma comparação somente leitura, não um novo ledger.

| Alternativa | Benefício | Risco/custo | Decisão proposta |
| --- | --- | --- | --- |
| Gravar OFX/CSV/Pluggy como `transactions` Pierre | Reaproveitaria imediatamente as telas atuais. | Viola namespace e certificado ADR-031, perde identidade de origem e pode duplicar saldos. | Rejeitar. |
| Somar `transactions` e `data_hub_observed_entries` nas consultas | Implementação curta. | Dois ledgers concorrentes, duplo cômputo, classificações/moedas/cobertura heterogêneas. | Rejeitar. |
| Seleção de fonte por conta e janela, com links por evento revisado | Mantém evidências, evita dupla contagem e permite avanço por consumidor. | Precisa de conta neutra, decisão auditada e medição da cobertura. | Preferir após contrato aprovado. |
| Reescrever todo o sistema como event sourcing | Replay uniforme em teoria. | Migração ampla de Pierre e motores `LOCKED`, custo de operação e consistência eventual. | Manter fora do escopo. |

### 2.1 Identidades separadas

1. **Titular e instalação:** `owner_id` autenticado e instalação autorizada. Importador, consentimento e autoria do upload são metadados diferentes de propriedade financeira.
2. **Conta econômica:** futuro `account_subject_id` estável, do titular, com evidências de propriedade e tipo (`BANK`, `CARD` etc.). Vínculos de origem são eventos específicos: `(source_namespace, institution_code, source_account_id, consent/item generation, valid_from/to)`. Para Pierre, mantém-se a referência exata `(provider, external_id)` e o certificado ADR-031. Esse registro de contas é identidade, **não ledger**. Exige decisão de migração/ADR antes de implementação.
3. **Observação:** `(owner, source, institution, source_account, source_record_id, source_version)` quando ID confiável existe. OFX FITID, CSV com/sem ID, Pluggy ID e Pierre ID ocupam namespaces distintos. Sem ID, preservar `row_fingerprint`, SHA do documento e posição no staging; isso identifica **evidência documental**, não a operação econômica entre arquivos.
4. **Evento econômico reconciliado:** ID interno novo somente após decisão governada, vinculado a uma ou mais observações por referências de evidência e intervalo de validade/conhecimento. Não substituir identidades originais, nem sobrescrever versões anteriores. A decisão registra ator, razão, digest do baseline, revisão, escopo, moeda, autoridade escolhida e eventual relação com transferência/estorno.

O vínculo atual Data Hub → conta Pierre funciona para comparar evidência de contas já certificadas. Para uma conta sem Pierre, primeiro é necessário aprovar o registro de conta independente e a autorização específica de seu conector; o certificado Wealth e o certificado Pierre não devem ser herdados automaticamente.

### 2.2 Estados epistemológicos e ações

| Estado | Evidência mínima | Efeito permitido agora |
| --- | --- | --- |
| `DOCUMENT_OBSERVATION` | OFX/CSV admitido, SHA, parser, escopo, conta, data, moeda e proveniência. | Listagem e análise observacional separadas. |
| `API_OBSERVATION` | Futuro Pluggy: item/conta, consentimento, status, versão, instante da coleta e proveniência. | Somente comparação autorizada e coberta; não herda autoridade do documento nem de Pierre. |
| `MATCH_PROVEN` | Vínculo de conta comprovado **e** identificador comum com semântica verificada ou decisão anterior do titular, auditada e revalidada contra versões atuais. | Representar um mesmo evento uma vez no read model **após contrato próprio**; conservar as duas observações. |
| `PROBABLE_DUPLICATE` | Coincidência econômica sem prova de identidade, inclusive mesmo valor/data/descrição entre provedores. | Proposta para revisão. Zero deduplicação automática. |
| `DIVERGENCE` | Mesmo ID composto mudou valor/data/status/descrição relevante, ou vínculo anteriormente revisto tornou-se incompatível. | Bloquear promoção; exibir antes/depois e proveniência. |
| `RECONCILED_FACT` | Decisão explícita válida, fontes/contas/intervalo/moeda compatíveis, classificação e autoridade financeira definidas, versão ativa inequívoca. | Elegibilidade apenas para recortes aprovados; não se torna Pierre RAW nem `RECONCILED_CERTIFIED` patrimonial por associação. |
| `SOURCE_COVERAGE` | Janela, produtos, status incluídos, paginação e completude declarados/comprovados **por fonte e conta**. | Qualificar lacuna. Ausência de linha em exportação parcial ou consentimento expirado não prova transação inexistente nem saldo zero. |

**Escolha de autoridade por conta e período:** começar com Pierre para contas certificadas e usar OFX/CSV/Pluggy como observações de conferência. Em futuro recorte aprovado, um source policy versionado poderá escolher outra fonte para uma conta/intervalo com cobertura comprovada. Mistura linha a linha exige links revisados e um critério de fonte ativa por evento; `PROBABLE_DUPLICATE` nunca autoriza contar ambas. A decisão de troca deve deixar o antes/depois consultável e permitir reversão por novo evento, sem apagar evidência.

A autoridade não é uma ordenação global de fornecedores: pode diferir por titular, conta, produto, campo, competência e período. Revogação ou expiração de consentimento bloqueia novas aquisições e exige estado explícito de freshness; não apaga observações históricas nem certifica sua atualização.

**Transferências e cartão:** duas pernas de transferência não são duplicatas entre contas; a relação exige IDs ou revisão de ambas e não cria gasto/receita consolidado. Pagamento de fatura e compras são eventos distintos; o pagamento pode liquidar obrigação, mas não deve duplicar despesas já reconhecidas. Estorno conserva operação e reversão distintas. Nenhum vínculo de parcela por semelhança.

### 2.3 Condições para cada consumidor

| Consumidor | Entrada multiorigem legítima proposta | Indisponibilidade obrigatória |
| --- | --- | --- |
| Saldo bancário | Âncora de saldo datada e atribuída à conta/moeda, janela integral e sequência de lançamentos reconciliada; distinguir disponível, contábil e cartão. | Sem âncora, lacuna, pending, câmbio ou transferência não resolvidos: `null` com motivo/cobertura. Soma de entradas menos saídas é **fluxo**, não saldo. |
| Orçamento | Um evento ativo por identidade, classe econômica `SAIDA` governada, categoria efetiva e FIN-01/Decimal elegível. Excluir estorno, transferência e pagamento de fatura conforme contrato. | Conflitos, classificação pendente, moeda não resolvida ou cobertura parcial impedem total definitivo; limites planejados permanecem separados. |
| Health | Reusar motor e política de evidência existentes sobre a projeção selecionada; preservar competências sem dados, parcialmente cobertas e zero comprovado distintos. | Não calcular tendência/capacidade de aporte com universo misto ou incompleto. CAP e Health→Planning/FIRE seguem seus gates. |
| IA | Somente Read Models aprovados com autoridade, fonte, escopo, referência, cobertura e pendências; mínimo necessário. | Nunca consultar RAW arbitrário, resolver conflito ou escrever decisão financeira por inferência. |

O desenho preserva [`10.5-B`](../PORTFOLIO_POSITION_VALUATION_CONTRACT.md) e os gates patrimoniais: reconciliação de extrato bancário não certifica valor de posição, patrimônio líquido, compra parcelada agrupada ou obrigação futura.

## 3. Laboratório sintético reproduzível

Arquivo: [lab_data_hub_04_reconciliation.py](lab_data_hub_04_reconciliation.py). Usa apenas biblioteca padrão, dados fixos sintéticos e nenhuma importação do backend, SQLite, rede ou credencial.

```powershell
$py = Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
& $py project/wealth-intelligence/research/lab_data_hub_04_reconciliation.py --test
& $py project/wealth-intelligence/research/lab_data_hub_04_reconciliation.py --json
```

**Resultado observado:** 10/10 testes aprovados; 18 observações, 15 propostas, `financial_writes=0`. Entre 153 pares totais, 79 seriam comparações elegíveis entre fontes após excluir identidades repetidas, pares já revisados e estados inelegíveis. O bloqueio por titular/conta/moeda/data examinou 25 pares econômicos e dois relacionais: **27 versus 79 (65,8% menos comparações elegíveis neste fixture)**. Isso não é benchmark de latência nem estimativa de produção. Foram gerados: duas duplicidades prováveis, uma repetição exata dentro da mesma fonte, uma divergência de identidade, uma divergência de valor, uma relação revisada previamente **simulada** e consistente, uma transferência, uma liquidação de fatura, um estorno, um caso com múltiplos candidatos, duas lacunas com cobertura sintética declarada e três observações sem cobertura comparável. Descrição diferente não impede sinalizar candidato, mas nunca o prova. Mesmo FITID em outra conta não colide. Mudança de descrição no mesmo ID deixa de ser repetição exata.

O campo `decision_id` da fixture apenas **simula** decisão prévia confiável; o laboratório não verifica assinatura, existência ou titularidade dessa decisão em banco. Por isso seu estado é `REVIEWED_LINK_CONSISTENT_CANDIDATE`, não confirmação financeira. Todas as propostas têm `certified_balance_delta`, `budget_delta` e `health_delta` nulos. A função não infere liquidação, compra agrupada, completude bancária ou categoria econômica.

## 4. Pesquisa técnica focalizada e alternativas

Consulta em 31/12/2026. Evidências externas não alteram contratos internos nem autorizam um provedor real.

| Método | Evidência primária e aplicabilidade | Precisão, custo, auditoria e decisão |
| --- | --- | --- |
| Identidade composta + bloqueio determinístico | A documentação [Splink](https://github.com/moj-analytical-services/splink/blob/master/docs/api_docs/settings_dict_guide.md) exige ID por dataset e alerta que ausência de regras de bloqueio gera produto cartesiano. [ONS](https://www.ons.gov.uk/methodology/methodologicalpublications/generalmethodology/onsworkingpaperseries/developingstandardtoolsfordatalinkagefebruary2021) separa ligação determinística, probabilística e revisão humana, medindo falsos positivos e negativos. | **ADOPT para geração de candidatos:** índices por titular/conta/moeda/data e IDs compostos; custo baixo, razões legíveis. Não chamar igualdade econômica de identidade. Avaliar precisão/recall só depois de conjunto rotulado voluntário. |
| Ligação probabilística/fuzzy | [Splink](https://github.com/moj-analytical-services/splink/blob/master/docs/api_docs/settings_dict_guide.md) admite regras e pesos probabilísticos. | **ASSESS:** pode recuperar descrições/datas alteradas, mas requer corpus rotulado, calibração por instituição e análise de falso positivo. Nunca autorizar reconciliação financeira automática por score. Instalar dependência seria decisão separada. |
| Decisões append-only seletivas | [W3C PROV-O](https://www.w3.org/TR/prov-o/) separa entidade, atividade, agente, derivação e revisão; [Microsoft Event Sourcing](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing) explicita idempotência, concorrência otimista e eventos compensatórios. | **ADOPT como extensão pontual** dos eventos Data Hub existentes. Reescrever todo o sistema como event sourcing é **HOLD**: custo de replay/migração sem benefício demonstrado. Reversão seria novo evento, nunca update/delete de evidência. |
| SQLite local transacional | [SQLite Transactions](https://www.sqlite.org/lang_transaction.html) documenta um escritor simultâneo e leitores concorrentes; [triggers](https://www.sqlite.org/lang_createtrigger.html) podem proteger imutabilidade. | **ADOPT** para futura confirmação após aprovação: `BEGIN IMMEDIATE`, revisão/digest, constraints e decisão no mesmo commit. Custo de lock deve ser medido com lote sintético; não segurar lock durante rede. |
| Semântica Open Finance/Pluggy | [Open Finance Brasil — Contas](https://openfinancebrasil.atlassian.net/wiki/pages/viewpage.action?pageId=1356169225) admite IDs provisórios repetidos e consolidação D0/D+1 com novo ID; [consentimento](https://openfinancebrasil.atlassian.net/wiki/spaces/OF/pages/219480491) exige token **e** permissão ao recurso. [Pluggy Transações v2](https://v2.docs.pluggy.ai/en/docs/products/transactions) usa cursor, pode atualizar/excluir/recriar transação e atribui novos IDs após reconexão. | **TRIAL documental/sintético:** preservar status, versão, item/conta/consentimento e eventos deleted/updated. `providerId` é pista condicionada ao conector; jamais equivale a FITID ou ID Pierre. Cobertura depende da instituição. Sem chamada autenticada nesta fase. |

## 5. Roadmap executável proposto

1. **Contrato de conta e autoridade (decisão do titular + ADR):** definir `account_subject_id`, prova mínima por fonte, validade/revogação, cobertura por conta/intervalo/status e relação com conta Pierre certificada. Testar ausência de Pierre, conta de outro titular e instalação divergente. Nenhuma migration real antes dessa decisão.
2. **Read Model de propostas (Codex/backend após aprovação):** reutilizar staging e `load_owner_baseline_records`, indexar candidatos sem cópia de RAW, expor razões estáveis, múltiplos candidatos, cobertura e digest da prévia. Página somente leitura, paginação e autorização explícita. Referência de observação precisa ser estável e reservada ao titular. Contrato HTTP sugerido, ainda **não implementado**: `GET /api/v1/governance/data-hub/reconciliation/proposals?account_subject_id=...&month=YYYY-MM&limit=...&offset=...` com `state`, `reason_codes`, `evidence_refs`, `coverage` e `financial_effects: null`.
3. **Revisão durável (Codex/backend + Neon/UI após contrato):** eventos append-only para `MATCH`, `NOT_MATCH`, `TRANSFER_PAIR`, `CARD_SETTLEMENT`, `REVERSAL_PAIR`, `SOURCE_GAP` e seleção de autoridade. `POST .../decisions` exigiria revisão/digest, autorização dedicada, ator e motivo; replay idempotente, stale=409, revogação=403, conflito estrutural=422. Não reutilizar decisões D7/CONF ou `data_hub_decision_events` como se já provassem equivalência multiorigem. Migration linear aditiva e upgrade/downgrade somente quando contrato aprovado.
4. **Projeção financeira por recorte (Codex/backend + Neon/integração):** um source policy versionado por conta/período seleciona eventos resolvidos uma vez. Primeiro comparar em paralelo ao Pierre sem alterar outputs; depois validar saldo com âncora, orçamento e Health separadamente em SQLite descartável, com fixtures de transferência, cartão, estorno, pending e FX. Gate individual por consumidor, métricas de cobertura e rollback por desativação da projeção; preservar o ledger original.
5. **Meu Pluggy pessoal (titular + homologação separada):** consentir uma instituição manualmente, verificar conta/produtos e cobertura, comparar em leitura com Pierre e OFX, sem importação automática. Somente depois decidir adapter, custódia privada, retenção, webhook/paginação e política para reconexão/IDs alterados.

**Critérios de saída antes de uso financeiro:** corpus sintético adversarial, casos reais voluntários redigidos localmente, estimativa de falsos positivos/negativos por fonte, titularidade comprovada, universo de conta e moeda, autorização revogável, idempotência/concorrência, auditoria e teste de ausência de dupla contagem em cada consumidor. A PoC atual satisfaz apenas a geração de propostas sintéticas e a ausência de escrita.

## 6. Decisões pendentes

- Identidade/autoridade de contas externas sem Pierre, inclusive qual evidência do titular é suficiente e por quanto tempo.
- Política de fonte ativa e cobertura por conta/intervalo; quando uma correspondência revisada pode ser considerada comprovada e como ela é revogada.
- Semântica de saldo (âncoras e disponibilidade), fatura/cartão, transferências e câmbio antes de conectar orçamento ou Health.
- Modalidade de futura homologação Meu Pluggy, custódia e consentimento. A pesquisa e a PoC não autorizam conexão bancária.

**Veredito:** **GO para contrato e read model de propostas em isolamento**; **NO-GO para união financeira multiorigem, saldo, orçamento, Health ou IA como fatos reconciliados** até as decisões e provas acima. Nenhuma alteração foi feita em backend, frontend, banco, certificados, gates ou serviços.
