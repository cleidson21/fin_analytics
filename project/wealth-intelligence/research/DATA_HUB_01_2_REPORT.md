# Data Hub 01.2 — revisão focalizada e fronteira de confirmação

**Estado:** P0 corrigido em código e validado sinteticamente; confirmação financeira não implementada nem habilitada. Este documento registra evidência de revisão, sem alterar os contratos canônicos de autoridade financeira. Nenhum dado ou serviço operacional foi utilizado.

## Veredito P0

As seis reproduções independentes originais de Data Hub 01.1 passaram sem `xfail`, junto com a suíte do importador. A revisão adicional encontrou um novo defeito de associação de escopo: OFX XML e SGML com `STMTTRN` fora de `BANKTRANLIST` eram aceitos, atribuindo a linha à conta declarada sem que o bloco de extrato a vinculasse. Também era possível colocar o único `BANKTRANLIST` fora do único `STMTRS` XML. A condição foi reproduzida com documento sintético e corrigida em `adapters.py`: transações fora da lista são rejeitadas integralmente; quando existe bloco de extrato, conta e lista devem estar dentro dele. A resposta HTTP é `422 DATA_HUB_INVALID_OFX_XML` ou `DATA_HUB_INVALID_OFX_SGML` para a lista ausente, e `422 DATA_HUB_MULTI_ACCOUNT_OFX_UNSUPPORTED` para a lista destacada do escopo. A regra preserva as fixtures sintéticas simplificadas sem bloco `STMTRS`, desde que contenham `BANKTRANLIST`.

**Validação:** `31 passed` em `tests/unit/test_data_hub_01_universal_import.py` e `tests/unit/test_data_hub_01_independent_review.py`, com FastAPI efetivo e SQLite descartável. Os novos testes HTTP verificam XML e SGML sem lista, lista destacada do extrato e zero linhas gravadas em `transactions`. As verificações anteriores incluem CSV ambíguo, namespace e FITID, baseline/digest, titularidade, multipart, datas civis e ausência de confirmação. Avisos de depreciação das dependências não afetaram as asserções.

**Homologação de arquivo real somente em prévia:** GO técnico **após a aplicação desta correção ao ambiente de homologação** e verificação local do formato da instituição. A prévia continua declaratória quanto à titularidade e não admite lançamento. Não houve homologação com documento privado nesta revisão.

**Confirmação financeira:** NO-GO nesta rodada. O pedido determina interromper seu avanço ao surgir novo impedimento crítico P0. `POST /api/v1/governance/data-hub/confirm` continua retornando `403 DATA_HUB_CONFIRMATION_NOT_AUTHORIZED`; não há migration, vínculo certificado Data Hub ou escrita financeira nova. Não confundir a correção da prévia com aprovação de confirmação.

## Contrato necessário à próxima implementação

O contrato aprovado pelo titular para Data Hub 01.2 requer uma autorização Data Hub dedicada, revogável e vinculada a instalação, titular, conta canônica, fonte, instituição, conta externa, moeda, validade e evidência de titularidade. A declaração do arquivo e os certificados Pierre/Wealth não concedem `data_hub.confirm`.

Fluxo HTTP proposto, ainda **não disponível**:

1. `POST /governance/data-hub/runs` recebe arquivo e escopo; persiste staging imutável, SHA-256, parser e versão, identidade composta e snapshot da autorização. Devolve `run_id` e revisão.
2. `GET /governance/data-hub/runs/{run_id}/preview` calcula digest sobre staging, autorização e baseline do ledger. Duplicata exata da mesma fonte é no-op; provável duplicata exige decisão humana; identidade/valor/data divergentes nunca substituem fatos existentes.
3. `PUT /governance/data-hub/runs/{run_id}/decisions` recebe `expected_revision`, `preview_digest`, `row_fingerprint`, ação e justificativa. Cada decisão é append-only com ator e instante.
4. `POST /governance/data-hub/runs/{run_id}/confirm` exige `expected_revision`, `preview_digest`, chave de idempotência e confirmação explícita. Sob transação, revalida vínculo/capability/revogação, staging, baseline, digest e decisões; grava apenas linhas admitidas e evidências, ou nada. Mesmo conteúdo/chave devolve o resultado anterior; chave com conteúdo distinto, baseline obsoleto e revisão obsoleta retornam `409`. Falta de autorização retorna `403`; linha inválida ou moeda incompatível bloqueia admissão.

Exemplo **sintético e não executável no backend atual**:

```json
{
  "expected_revision": 3,
  "preview_digest": "<64 caracteres hexadecimais>",
  "idempotency_key": "synthetic-request-001",
  "confirmed_by_holder": true
}
```

O schema atual de `transactions` tem unicidade global `(provider, external_id)` e `Numeric(12,2)`. Ele não representa sozinho a identidade completa `(namespace, instituição, conta externa, FITID)`, nem staging/revisões/decisões append-only. A persistência governada exige uma sucessora linear do head `e4b6a2c9d713`, ensaiada em SQLite descartável antes de qualquer autorização OPS. Não criar linha em `transactions` para valor fora da precisão admitida. Preservar Pierre e MyProfit sem política de substituição entre fontes.

## Solicitações ao Neon

- **P0 — interface universal:** manter a confirmação ausente/indisponível. Tratar `422 DATA_HUB_INVALID_OFX_XML`, `DATA_HUB_INVALID_OFX_SGML` e `DATA_HUB_MULTI_ACCOUNT_OFX_UNSUPPORTED` como rejeição integral do arquivo; oferecer novo arquivo de uma única conta, sem aproveitar linhas da prévia rejeitada.
- **P1 — futura confirmação:** consumir apenas contratos efetivamente implementados; invalidar decisões ao mudar arquivo, escopo, vínculo, autorização, revisão ou baseline. Exibir cobertura incompleta e proveniência por linha, sem declarar titularidade comprovada a partir do documento.

O ensaio com extratos reais requer obtenção voluntária local, prévia exclusivamente read-only e verificação de formato/escopo pela instituição. Confirmação operacional requer implementação completa, testes de autorização, concorrência, idempotência, atomicidade, migration autorizada e decisão financeira explícita do titular.
