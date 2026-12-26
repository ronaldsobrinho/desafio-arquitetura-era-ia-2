# INC-03: Benefício revogado continua sendo oferecido

Relato original: [`incidents/INC-03-politica-revogada.md`](../../incidents/INC-03-politica-revogada.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), a partir de um ambiente limpo (`docker compose down -v && docker compose up -d --build --wait`), na raiz do repositório:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"; echo
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-estrela"; echo
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -c "SELECT doc_id, count(*) FROM chunks WHERE tenant_id = 'estrela' GROUP BY doc_id ORDER BY doc_id"

ask tok-bruno "Qual o valor do auxílio home office?"
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-boreal" -H "Content-Type: application/json" \
  -d '{"doc_id": "home-office", "title": "Trabalho híbrido", "content": "## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido."}'; echo
ask tok-daniela "Qual o valor do auxílio home office?"
```

## O que foi observado

A remoção responde 200 e o `auxilio-academia` some da lista, mas:

| Pergunta depois da remoção | Resposta | `origin` |
|---|---|---|
| já feita antes: "Qual o valor do auxílio academia?" | R$ 80,00, fonte `auxilio-academia` | `exact_cache` |
| nunca feita: "Como funciona o auxílio academia da empresa?" | R$ 80,00, fonte `auxilio-academia` | `model` |

A segunda linha prova que o problema não é só cache: o modelo recebeu o trecho removido. A consulta ao banco confirma, com `auxilio-academia` ainda presente em `chunks`. O retorno da remoção também dá a pista: `"reindex": {"indexed": [], "unchanged": [...]}`, sem nada removido.

Com documento alterado, o índice é atualizado (`"indexed": ["home-office"]`), mas a pergunta já feita continua respondendo R$ 150,00 pelo `exact_cache`, em vez de R$ 200,00.

## Causa

São duas causas.

1. **O índice não trata remoção.** Em `app/assistant/knowledge.py`, `reindex` (linha 87) percorre só os documentos que existem. Os trechos de um documento removido nunca são visitados, e `delete_document` (linha 66) apaga só da tabela `documents`.

```python
for doc_id, title, content, doc_hash in documents:
    if indexed.get(doc_id) == doc_hash:
```

2. **Os caches não acompanham a base.** Nem `publish_document` nem `revoke_document` (`app/assistant/main.py`) mexem em `answer_cache` e `semantic_cache`. Toda resposta derivada da base antiga continua sendo servida, seja o documento removido ou alterado.

## Correção e cobertura

- ADR: [0002. Descartar trechos e respostas guardadas quando a base muda](../adr/0002-descartar-derivados-quando-a-base-muda.md)
- Itens da suíte (`evals/`):
  - `inc03-removido-pergunta-ja-feita`
  - `inc03-removido-pergunta-nova`
  - `inc03-versao-nova-pergunta-ja-feita`
  - `inc03-documento-novo-responde-pergunta-ja-feita`
