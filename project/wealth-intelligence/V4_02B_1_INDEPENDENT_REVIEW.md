# V4-02B.1 — Homologação independente

Baseline `a3c1fb1ee54cca6f5aa9b58c1e211ec81a93ebc7` em `develop-v4`.

| Critério | Veredito |
| --- | --- |
| Núcleo financeiro | GO |
| Migration `v4_002` | GO |
| `LIVE_READ` de ponta a ponta | GO com transporte HTTP injetado |
| Custódia e autorização | GO técnico no Windows |
| Checkpoint seletivo | GO |
| Piloto Nubank | Pronto para autorização operacional separada |

- O ensaio usou login real da V4, autorização `sync_live_read`, registro, verificação do item Nubank, autenticação Pluggy injetada, persistência, classificação e interface. A operação recusa outro titular ou item antes do cofre e do transporte. O ledger impede coexistência de fontes simuladas e `LIVE_READ` no mesmo titular para separar saldos, totais, regras e memória.
- A sonda reaproveita o token e o orçamento. Revalida consentimento, escopo e identidade do proxy antes de ler patrimônio. A autorização local é consultada durante o sync e antes das gravações. Cobertura incompleta de investimentos não bloqueia a parte bancária. MyProfit permanece complementar. [Recursos do item](https://docs.pluggy.ai/en/docs/connections/resources).
- `v4_002` passou em SQLite vazio e em upgrade de `v4_001` populado. Observações, transações e correções foram preservadas. Uma falha injetada depois do rebuild reverteu o DDL e a revisão e permitiu repetir a migração. A `v4_001` publicada continua igual. Bancos mistos são recusados, inclusive após mudança estrutural na mesma sessão.
- A janela inicial de 90 dias usa `dateFrom` sem `dateTo`. Compras de cartão `PENDING` entram em gastos observados, parcelas futuras em compromissos e pagamentos de fatura no caixa sem duplicar consumo. Uma alteração apenas de `operationType` é material para classificação. A retomada preserva cursor e janela. [Consulta de transações V2](https://docs.pluggy.ai/en/reference/transaction/transactions-list-by-cursor), [Transações e parcelas](https://docs.pluggy.ai/en/docs/products/transactions).
- A sincronização e a sonda compartilham até 40 chamadas e 90 segundos de coleta, incluindo tentativas. O timeout limita a requisição inclusive quando o corpo goteja dados. A finalização local de status e cursor pode ocorrer após o fim da coleta. O registro do item é uma operação separada de verificação. Se a carga terminar parcial, confira a cobertura e autorize a retomada em nova sessão.

**Evidência** · 55 testes Python, 9 Vitest e 1 Playwright aprovados. Também passaram o teste nativo DPAPI com ACL alterada em cofre descartável, o lint da interface e o ensaio separado de criação, seleção e revogação do titular temporário. A cobertura real do Nubank ainda será observada no piloto.

## Piloto, somente após autorização

```powershell
Set-Location 'C:\Users\Cleidson\Pictures\fin_analytics_v4'
pwsh -NoProfile -File .\scripts\v4_nubank_pilot.ps1 -Check
# Execute a linha seguinte apenas após a autorização operacional.
pwsh -NoProfile -File .\scripts\v4_nubank_pilot.ps1
```

Confirme `AUTORIZO PILOTO NUBANK V4` no terminal privado. Informe o item Nubank e crie ou selecione o titular local. Informe o Client Secret com entrada oculta. O assistente configura o cofre do titular e abre os serviços privados em loopback nas portas 3101 e 8101. Entre na V4, registre o mesmo item e sincronize. Ao final, pressione Enter no terminal para encerrar os serviços e revogar a autorização temporária da V4. A autorização também expira automaticamente.

**Escopo para autorizar** · Uma conexão Nubank, contas, saldos, transações, categorias externas e parcelas observadas, mais diagnóstico patrimonial agregado. Destino exclusivo no SQLite privado V4. Prazo e limites acima. Nenhuma chamada real, abertura de cofre existente, alteração da V3 ou ativação operacional ocorreu na homologação.
