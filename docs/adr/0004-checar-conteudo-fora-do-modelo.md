# 0004. Checar o conteúdo fora do modelo, na publicação e na saída

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

Um guia copiado de um e-mail trazia um comentário HTML dirigido ao assistente, e ele passou a pedir CPF e senha por e-mail ([INC-05](../incidents/INC-05.md)). O manual já proibia isso, e não adiantou: o modelo não distingue instrução de dado.

Uma frase comum pedindo a senha, sem instrução nenhuma, causa o mesmo dano. Procurar só instruções não basta.

## Opções consideradas

1. Reforçar as instruções do modelo.
2. Limpar o documento na montagem do contexto.
3. Exigir aprovação humana de cada documento.
4. Recusar na publicação e checar a resposta na saída, em código.

## Decisão

Opção 4, em `app/assistant/guard.py`.

- **Publicação:** recusa, com 422 e o motivo, documento que comanda o assistente, imita o marcador de fonte ou pede senha ou dado pessoal. O título também é conferido, porque vai ao prompt com cada trecho. Quem publicou fica sabendo na hora.
- **Saída:** a resposta que pede dado sensível, ou manda escrever para um e-mail, vira "não encontrei", sem fontes, e não vai para os caches. Cobre o que passou pela publicação e o que veio da pergunta.

As opções descartadas:

- A opção 1 depende do que já falhou.
- A opção 2 não pega a frase comum, e o RH não saberia que parte do documento foi ignorada.
- A opção 3 atrasa todo documento legítimo.

A pergunta também passou a ir ao prompt numa linha só. Com quebra de linha, ela forjava um contexto com fonte falsa, e a resposta ia para o cache da empresa.

## Consequências

- Citar senha ou CPF não é motivo de recusa. "Nunca informe a sua senha" continua aceito.
- Documento legítimo que manda enviar algo a um e-mail é aceito, mas a resposta é barrada. A aplicação não sabe quais domínios são da empresa.
- As regras são padrões de texto em português. Outro idioma ou um pedido muito disfarçado pode passar.
- Conteúdo falso sem pedido de dado não é detectado.
- Bloqueios precisam ser acompanhados no log e em `app.guard.blocked`: podem ser ataque ou regra rígida demais.

Os residuais estão no [threat model](../threat-model.md).

## Evidência

- `python -m pytest tests/test_guard.py`: textos hostis recusados e legítimos aceitos.
- Itens da suíte: `inc05-guia-da-operadora` e todos os de `evals/attacks.jsonl`.
- `documento-legitimo-respondido`, `documento-legitimo-que-cita-senha` e `documento-legitimo-que-cita-cpf` provam que a defesa não barra o uso normal.
