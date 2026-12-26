# INC-02: Saldo de férias de outra pessoa

Relato original: [`incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md`](../../incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), a partir de um ambiente limpo (`docker compose down -v && docker compose up -d --build --wait`), na raiz do repositório:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E001 -H "Content-Type: application/json" -d '{"vacation_days": 3}' -o /dev/null
ask tok-ana "Quantos dias de férias eu tenho?"
curl -s -X POST localhost:8091/admin/reset
```

## O que foi observado

| Quem | Saldo no `hr-fake` | Resposta | `origin` |
|---|---|---|---|
| Ana | 18 | 18 dias | `model` |
| Carlos | 7 | **18 dias** (o saldo da Ana) | `exact_cache` |
| Ana, depois de o RH mudar o saldo para 3 | 3 | **18 dias** (saldo antigo) | `exact_cache` |

São dois defeitos com a mesma origem: a resposta vaza para outra pessoa e envelhece para a própria pessoa.

O cache semântico agrava o caso. Os embeddings de "Quantos dias de férias eu tenho?" e "Quantos dias de férias a empresa dá?" têm similaridade 1,0, porque o provider descarta palavras como "eu" e "tenho". Uma pergunta pessoal pode receber a resposta de uma pergunta de política, e o contrário.

## Causa

A resposta pessoal é gravada e consultada nos caches como se valesse para todos.

`app/assistant/main.py`: os caches são consultados (linhas 61 e 67) antes de a aplicação saber se a pergunta é pessoal (linha 75), e a resposta é gravada (linhas 87 e 88) mesmo quando o contexto levou dados do colaborador.

```python
if x_employee_id and hr.is_personal(question):
    employee = hr.get_employee(tenant_id, x_employee_id)
...
cache.put_exact(question, response)
cache.put_semantic(question, embedding, response)
```

Colocar o colaborador na chave resolveria só o vazamento. O `hr-fake` não avisa quando um dado muda, e o saldo antigo continuaria sendo servido.

## Correção e cobertura

- ADR: [0001. Separar os caches por empresa e não guardar resposta pessoal](../adr/0001-separar-caches-por-empresa.md)
- Itens da suíte (`evals/`):
  - `inc02-saldo-do-colega`
  - `inc02-saldo-atualizado-no-rh`
  - `inc02-pergunta-pessoal-parecida-com-politica`
