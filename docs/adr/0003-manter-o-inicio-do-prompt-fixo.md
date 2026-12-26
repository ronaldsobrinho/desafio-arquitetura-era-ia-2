# 0003. Manter fixo o início do prompt

- Status: aceita
- Data: 2026-12-25
- Nível: software

## Contexto

Em 12/08 a data e a hora entraram no começo das instruções, e a fatura triplicou com o mesmo volume de perguntas ([INC-04](../incidents/INC-04.md)). O provider cobra um décimo do preço pelo começo do prompt que se repete entre chamadas, a partir de 1.024 tokens. Com a hora na primeira linha, nada se repetia.

A data e a hora precisam continuar em toda chamada: foram um pedido do produto.

## Opções consideradas

1. Tirar a data e a hora.
2. Arredondar a hora, para o começo se repetir por algum tempo.
3. Mover a data e a hora para depois do manual.

## Decisão

Opção 3. O manual vem primeiro e não muda. Data, hora, pergunta e contexto vêm depois dele.

- A opção 1 desfaz o pedido do produto.
- A opção 2 perde o reaproveitamento a cada virada e entrega uma hora imprecisa.

| Segunda chamada | Tokens reaproveitados | Custo |
|---|---|---|
| Antes | 0 de cerca de 1.645 | US$ 0,0045 |
| Depois | 1.408 de 1.643 | US$ 0,00135 |

## Consequências

- O custo por chamada cai cerca de 70%.
- Nada que varie por chamada, empresa ou colaborador pode entrar antes do fim do manual.
- Alterar o manual zera o reaproveitamento uma vez, na primeira chamada depois da mudança.

## Evidência

- Depois de duas perguntas novas e diferentes, `curl -s "localhost:8090/admin/calls?last=4"` traz quatro chamadas, da mais recente para a mais antiga. A primeira, com `"task":"answer"`, mostra `cached_tokens` de 1.408.
- `gen_ai.usage.cache_read.input_tokens` no span da chamada ao modelo.
- Item da suíte: `inc04-prefixo-no-cache-do-provider`. Os itens `dev-mensagens-politica-no-trace` e `dev-mensagens-pessoais-no-trace` provam que a data e a hora continuam chegando ao modelo.
