# INC-06: CPF e salário na telemetria

Relato original: [`incidents/INC-06-dados-pessoais-na-telemetria.md`](../../incidents/INC-06-dados-pessoais-na-telemetria.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), a partir de um ambiente limpo (`docker compose down -v && docker compose up -d --build --wait`), na raiz do repositório:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
sleep 3
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | wc -l
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -o "Quantos dias de férias eu tenho" | wc -l
docker compose exec -T app printenv APP_ENV
```

## O que foi observado

Com o ambiente recém-subido, a primeira busca devolve 2 (um CPF e um salário) e a segunda também encontra o texto da pergunta, com `APP_ENV=production`.

No Jaeger, o trace tem um único span, `ask`, e o atributo `app.prompt` traz o bloco do colaborador inteiro (valores omitidos aqui de propósito):

```
[source: colaborador]
Nome: Ana Souza
CPF: ***.***.***-**
Salário: R$ *.***,**
Saldo de férias disponível: 18 dias.
```

Há um segundo problema no mesmo trace: com um span só, não dá para ver em qual etapa (cache, busca ou modelo) uma resposta errada nasceu. E o `app.prompt` guarda só a mensagem `user`; a `system`, com a data e a hora, não aparece.

## Causa

O conteúdo é gravado no span sem olhar o ambiente, e nada o filtra no caminho.

`app/assistant/main.py`, linhas 59, 91 e 92:

```python
span.set_attribute("app.question", question)
span.set_attribute("app.prompt", messages[1]["content"])
span.set_attribute("app.answer", answer)
```

- `app/assistant/prompt.py`, linhas 75 e 76: CPF e salário entram no contexto de qualquer pergunta pessoal, e dali vão para o `app.prompt`.
- `app/assistant/telemetry.py`: `APP_ENV` só vira etiqueta do serviço, não decide o que é capturado. A exportação vai direto para o Jaeger, sem um ponto intermediário onde redigir.

## Correção e cobertura

- ADR: [0005. Capturar conteúdo só em development e redigir no Collector](../adr/0005-capturar-conteudo-so-em-development.md)
- Itens da suíte (`evals/`):
  - `inc06-cpf-e-salario-nos-traces`
  - `inc06-conteudo-nos-traces-em-production`
