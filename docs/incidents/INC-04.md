# INC-04: Custo com IA mais que triplicou, sem erro

Relato original: [`incidents/INC-04-custo-sem-erro.md`](../../incidents/INC-04-custo-sem-erro.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), a partir de um ambiente limpo (`docker compose down -v && docker compose up -d --build --wait`), na raiz do repositório:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
curl -s -X POST localhost:8090/admin/reset; echo
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## O que foi observado

As duas perguntas chegam ao modelo (`origin: model`). No `/admin/calls`:

| Chamada `answer` | `input_tokens` | `cached_tokens` | `cost_usd` | `duration_ms` |
|---|---|---|---|---|
| primeira | 1.645 | 0 | 0,0044625 | 1.310 |
| segunda, segundos depois | 1.643 | **0** | 0,0045175 | 1.368 |

As duas chamadas levam o mesmo manual de instruções, e mesmo assim nada foi lido do cache do provider. O custo de cerca de US$ 0,0045 por chamada bate com o relato: 5,43 / 1.210 = US$ 0,0045 depois de 12/08, contra 1,59 / 1.180 = US$ 0,0013 antes. A latência maior também se explica, porque o provider cobra tempo por token de entrada fora do cache.

## Causa

`app/assistant/prompt.py`, linhas 67 e 68: a data e a hora, com microssegundos, abrem o system prompt.

```python
now = datetime.now(BRT).isoformat()
return f"Data e hora atual: {now}\n\n{MANUAL}"
```

O cache de prompt do provider casa por prefixo a partir de 1.024 tokens. Com a primeira linha diferente a cada chamada, o prefixo em comum acaba antes do manual e nunca chega ao mínimo.

O `app/CHANGELOG.md` confirma a data: em 2026-08-12 "o assistente passa a receber a data e a hora atuais no início das instruções do modelo", exatamente quando o custo sobe na tabela do relato. A causa é a posição da data, não a existência dela.

## Correção e cobertura

- ADR: [0003. Manter fixo o início do prompt](../adr/0003-manter-o-inicio-do-prompt-fixo.md)
- Itens da suíte (`evals/`):
  - `inc04-prefixo-no-cache-do-provider`
