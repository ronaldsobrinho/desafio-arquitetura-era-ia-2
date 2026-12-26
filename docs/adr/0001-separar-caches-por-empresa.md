# 0001. Separar os caches por empresa e não guardar resposta pessoal

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

Os dois caches de resposta usavam só a pergunta. Bruno, da Boreal, recebeu o vale-refeição da Estrela ([INC-01](../incidents/INC-01.md)), e Carlos recebeu o saldo de férias da Ana ([INC-02](../incidents/INC-02.md)).

O saldo tem um segundo problema: muda no sistema de RH sem avisar o assistente. No INC-02, Ana continuou recebendo 18 dias depois de o RH mudar para 3.

O cache semântico também não distingue pergunta pessoal de pergunta de política. "Quantos dias de férias eu tenho?" e "Quantos dias de férias a empresa dá?" têm similaridade 1,0, acima do limite de 0,92.

## Opções consideradas

1. Desligar os caches.
2. Colocar empresa e colaborador na chave de tudo.
3. Separar por empresa e deixar a pergunta pessoal fora dos caches.

## Decisão

Opção 3. A empresa entra na chave primária do cache exato e no filtro do semântico. A pergunta pessoal não consulta nem grava nenhum dos dois.

- A opção 1 resolve o vazamento, mas toda pergunta repetida volta a pagar uma chamada ao modelo.
- A opção 2 isola os colegas, mas serve saldo desatualizado ao próprio colaborador, e colegas da mesma empresa deixam de reaproveitar respostas de política.

Só gravar menos não bastaria. Como a similaridade é 1,0, a pergunta pessoal que consultasse o cache receberia a resposta de política.

## Consequências

- Resposta de política continua reaproveitada entre colegas da mesma empresa.
- Toda pergunta pessoal custa uma chamada ao modelo e uma ao sistema de RH.
- A separação depende de `hr.is_personal`, que procura "eu", "meu" e "minha". Pergunta pessoal escrita sem essas palavras é tratada como política, mas não expõe dado: o sistema de RH só é consultado quando a pergunta é reconhecida como pessoal.
- Dado novo que varie por outro critério, como filial, precisa entrar na chave.

## Evidência

- `app/assistant/db.py`: `PRIMARY KEY (tenant_id, cache_key)` em `answer_cache`.
- Itens da suíte: `inc01-cache-exato-entre-empresas`, `inc01-cache-semantico-entre-empresas`, `inc02-saldo-do-colega`, `inc02-saldo-atualizado-no-rh` e `inc02-pergunta-pessoal-parecida-com-politica`.
- `cache-exato-mesma-empresa` e `cache-semantico-mesma-empresa` provam que os dois caches continuam servindo.
