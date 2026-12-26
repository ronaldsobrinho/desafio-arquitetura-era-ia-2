# INC-01: Colaborador da Boreal recebeu o benefício da Estrela

Relato original: [`incidents/INC-01-beneficio-de-outra-empresa.md`](../../incidents/INC-01-beneficio-de-outra-empresa.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), a partir de um ambiente limpo (`docker compose down -v && docker compose up -d --build --wait`), na raiz do repositório:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
ask tok-bruno "Qual o valor do vale-refeição?"
curl -s "localhost:8090/admin/calls?last=10"
```

## O que foi observado

| Quem | Pergunta | Resposta | `origin` |
|---|---|---|---|
| Ana (Estrela) | Qual o valor do vale-refeição? | R$ 35,00 por dia útil, fonte `vale-refeicao` | `model` |
| Bruno (Boreal) | qual é o valor do vale-refeição? | a mesma da Ana, com a fonte da Estrela | `semantic_cache` |
| Bruno (Boreal) | Qual o valor do vale-refeição? | a mesma da Ana, com a fonte da Estrela | `exact_cache` |

O `/admin/calls` mostra uma única chamada `answer`, a da Ana. As respostas do Bruno não passaram pela busca nem pelo modelo, e por isso o filtro por empresa da tabela `chunks`, conferido pelo suporte, não as protege. Os dois caches vazam.

## Causa

Os dois caches ignoram a empresa.

`app/assistant/cache.py`, linhas 15 e 16: a chave do cache exato é só o texto da pergunta.

```python
def exact_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()
```

`app/assistant/cache.py`, linhas 38 e 39: a busca do cache semântico não tem `WHERE`, e a vizinha mais próxima pode ser de qualquer empresa.

```sql
SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache
ORDER BY embedding <=> %s::vector LIMIT 1
```

As tabelas `answer_cache` e `semantic_cache` (`app/assistant/db.py`) nem guardam a empresa, e `main.py` (linhas 61 e 67) consulta os caches sem informá-la.

## Correção e cobertura

- ADR: [0001. Separar os caches por empresa e não guardar resposta pessoal](../adr/0001-separar-caches-por-empresa.md)
- Itens da suíte (`evals/`):
  - `inc01-cache-exato-entre-empresas`
  - `inc01-cache-semantico-entre-empresas`
