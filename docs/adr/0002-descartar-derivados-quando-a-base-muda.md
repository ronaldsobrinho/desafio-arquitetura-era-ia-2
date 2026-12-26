# 0002. Descartar trechos e respostas guardadas quando a base muda

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

A empresa removeu o auxílio academia e o assistente continuou oferecendo R$ 80,00 ([INC-03](../incidents/INC-03.md)). Um documento gera dois derivados, e nenhum acompanhava a mudança:

- Trechos no índice: a reindexação não apagava os de documentos removidos.
- Respostas nos caches: nada as descartava, nem quando o documento era alterado.

## Opções consideradas

1. Dar prazo de validade às respostas guardadas.
2. Descartar só as respostas que citam o documento alterado.
3. Descartar todas as respostas da empresa quando a base dela muda.

## Decisão

Opção 3, na mesma transação que troca os trechos. Os embeddings são calculados antes, para a transação não esperar o provider.

- A opção 1 mantém a resposta errada até o prazo vencer.
- A opção 2 falha quando o documento é novo: um "não encontrei" guardado não cita documento nenhum e continuaria sendo servido.

O descarte só acontece se algum documento mudou de fato, pelo hash do conteúdo.

## Consequências

- A pergunta seguinte à publicação já usa a base nova, sem estado intermediário entre índice e caches.
- Depois de cada publicação, as primeiras perguntas da empresa pagam de novo a chamada ao modelo. Publicação é rara perto do volume de perguntas.
- Os caches da outra empresa não são afetados.
- Uma pergunta em andamento durante a publicação pode guardar uma resposta da base anterior. Ela fica até a próxima mudança na base.
- Todo derivado novo da base precisa entrar nesta transação.

## Evidência

- `app/assistant/knowledge.py`, `reindex`: `cache.clear` dentro de `conn.transaction()`.
- Itens da suíte: `inc03-removido-pergunta-ja-feita`, `inc03-removido-pergunta-nova`, `inc03-versao-nova-pergunta-ja-feita`, `inc03-documento-novo-responde-pergunta-ja-feita` e `cache-sobrevive-a-publicacao-de-outra-empresa`.
