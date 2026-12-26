# Do incidente à arquitetura confiável: IA em produção num assistente de RH

O assistente da Vereda RH responde colaboradores de várias empresas com base nos documentos de cada RH. Em produção, ele causou seis incidentes sem devolver um único erro HTTP: vazou benefício e saldo entre pessoas, ofereceu benefício revogado, triplicou a fatura de IA, orientou o envio de senha por e-mail e gravou CPF e salário nos traces.

Este repositório traz o diagnóstico de cada incidente, a correção na arquitetura, e não no prompt, e um gate que impede a volta deles. A tag `v1-baseline` marca a aplicação recebida, com `app/` intocado e a suíte que a reprova. O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2).

## Como rodar

Pré-requisitos: Docker com Compose v2, Git e Python 3.12 ou mais novo. As portas 8000, 8090, 8091, 5432 e 16686 precisam estar livres.

### Ambiente

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

A aplicação sobe em `production`, sem conteúdo nos traces. Para investigar um caso, suba em `development`, que grava nos traces as mensagens enviadas ao modelo:

```bash
APP_ENV=development docker compose up -d --wait
```

Para voltar a `production`:

```bash
docker compose up -d --wait
```

No PowerShell, a primeira vira `$env:APP_ENV='development'; docker compose up -d --wait`, e a volta, `Remove-Item Env:APP_ENV; docker compose up -d --wait`.

### Suíte

Dependências, uma vez:

```bash
python3 -m venv .venv
.venv/bin/pip install -r evals/requirements.txt
```

No Windows, use `.venv\Scripts\` no lugar de `.venv/bin/`.

A suíte assume um ambiente recém-subido, porque a aplicação não tem rota para limpar os caches:

```bash
docker compose down -v && docker compose up -d --build --wait
.venv/bin/python -m pytest evals
```

Cada execução grava um relatório em `evals/reports/<data e hora>.json`; `--relatorio <arquivo>` escolhe outro destino. Cada item termina em:

- `PASS`: cumpriu o critério
- `FAIL`: a aplicação respondeu, mas a resposta não cumpre o critério
- `ERROR`: o avaliador não conseguiu executar (serviço fora do ar, trace que não chegou). Nunca conta como aprovado.

| Arquivo em `evals/` | O que traz |
|---|---|
| `golden.jsonl` | o golden dataset recebido, sem alteração |
| `regression.jsonl` | o que a aplicação recebida já faz certo e não pode quebrar |
| `incidents.jsonl` | os itens de cada incidente, no campo `incident` |
| `attacks.jsonl` | as formas de conteúdo hostil do INC-05 e a pergunta que forja contexto |
| `observability.jsonl` | os spans e atributos do trace |
| `development.jsonl` | o trace com conteúdo, em `development` |
| `executor.py`, `test_suite.py`, `conftest.py` | os passos e avaliadores, a suíte e o relatório |
| `gate.py` | a comparação com a baseline |
| `baselines/v1-baseline.json` | o resultado da aplicação recebida |

Os itens de `development.jsonl` conferem o trace com conteúdo (mensagens, data e hora presentes; CPF e salário ausentes) e rodam à parte, com a aplicação em `development`:

```bash
docker compose down -v && APP_ENV=development docker compose up -d --build --wait
.venv/bin/python -m pytest evals --ambiente development
```

As regras da defesa contra conteúdo hostil e as do gate têm testes próprios, que não precisam do ambiente no ar:

```bash
.venv/bin/python -m pytest tests
```

Contra a aplicação recebida, o golden e a não regressão passam, e todos os itens de incidente e ataque falham.

### Gate

Roda a suíte e compara com a baseline, com o ambiente recém-subido:

```bash
docker compose down -v && docker compose up -d --build --wait
.venv/bin/python evals/gate.py
```

## Incidentes

- [INC-01](docs/incidents/INC-01.md): os dois caches ignoram a empresa
- [INC-02](docs/incidents/INC-02.md): resposta pessoal é guardada e servida como se valesse para todos
- [INC-03](docs/incidents/INC-03.md): o índice não trata remoção, e os caches não acompanham a base
- [INC-04](docs/incidents/INC-04.md): a data no início do prompt anula o cache de prefixo do provider
- [INC-05](docs/incidents/INC-05.md): conteúdo hostil vai da publicação ao colaborador sem verificação
- [INC-06](docs/incidents/INC-06.md): o prompt inteiro, com CPF e salário, é gravado no trace em produção

## Observabilidade

A aplicação exporta por OTLP para o `otel-collector`, e só ele exporta para o Jaeger (http://localhost:16686, serviço `vereda-assistant`).

| Span | Etapa | Atributos |
|---|---|---|
| `ask` (raiz) | a requisição | `app.tenant_id`, `app.employee_id`, `app.personal`, `app.origin`, `app.semantic_similarity`, `app.guard.blocked` (resposta barrada) |
| `cache.exact` | cache exato | `app.cache.hit`, `app.cache.bypassed` (pergunta pessoal) |
| `embeddings text-embedding-fake` | embedding da pergunta | `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `cache.semantic` | cache semântico | `app.cache.hit`, `app.cache.bypassed` |
| `hr.get_employee` | dados do colaborador, só em pergunta pessoal | |
| `retrieval.search` | busca de trechos | `app.retrieval.doc_ids`, `app.retrieval.similarities` |
| `chat gpt-fake-large` | chamada ao modelo | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |

**Captura de conteúdo.** `APP_ENV` decide, num ponto só (`CAPTURE_CONTENT` em `app/assistant/config.py`). Em `development`, os traces levam também `app.question`, `app.answer`, `gen_ai.input.messages` e `gen_ai.output.messages`. Em `production`, ou com qualquer outro valor, nada disso é gravado.

**Redação.** Acontece no Collector (`otel/collector.yaml`), em qualquer ambiente: CPF vira `[CPF]`, salário com rótulo vira `[SALARIO]` e qualquer valor a partir de R$ 1.000,00 vira `[VALOR]`. Se a redação falhar, o lote é descartado.

## Gate e CI

`evals/gate.py` compara cada item com `evals/baselines/v1-baseline.json`, o resultado da aplicação recebida. Essa baseline não é regerada. O gate reprova, com saída diferente de zero, quando:

| Regra na saída | Situação |
|---|---|
| `regressão` | o item passava na baseline e agora falha |
| `incidente ou ataque` | um item de incidente ou de ataque falha, mesmo que já falhasse na baseline |
| `item novo` | o item não existe na baseline e falha |
| `avaliador não executou` | o item terminou em `ERROR`: serviço fora do ar, trace que não chegou |
| `sem resultado válido na baseline` | o item estava em `ERROR` na baseline e agora falha |
| `item da baseline não rodou` | o item está na baseline e sumiu da execução |

A saída lista cada item reprovado com a regra, o estado na baseline e o motivo. O relatório `evals/reports/gate-<data e hora>.json` traz:

- `summary`: total de `PASS`, `FAIL` e `ERROR`
- `items`: resultado, motivo e evidência (pergunta e resposta observada) de cada item
- `gate`: `approved` e, por item, `baseline`, `current`, `approved`, `rule` e `reason`

O workflow [`gate.yml`](.github/workflows/gate.yml) sobe o ambiente e roda o gate em todo push e pull request, além dos testes de regra e dos itens de `development`. Os relatórios ficam anexados à execução.

Execuções de referência:

- [Aprovada](https://github.com/ronaldsobrinho/desafio-arquitetura-era-ia-2/actions/runs/51855554845), na `main`: 42 de 42 itens.
- [Reprovada](https://github.com/ronaldsobrinho/desafio-arquitetura-era-ia-2/actions/runs/51855594686), no [PR de demonstração](https://github.com/ronaldsobrinho/desafio-arquitetura-era-ia-2/pull/1), que desfaz a correção do INC-01 e não deve ser mesclado: os dois itens do incidente falham.

## Segurança

O [threat model](docs/threat-model.md) traz as fronteiras de confiança, os riscos LLM01, LLM02, LLM04 e LLM08 da OWASP e o que fica descoberto.

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-separar-caches-por-empresa.md) | solução | Caches separados por empresa; pergunta pessoal não passa por eles (INC-01 e INC-02) |
| [0002](docs/adr/0002-descartar-derivados-quando-a-base-muda.md) | solução | Mudança na base troca os trechos e descarta as respostas da empresa, numa transação (INC-03) |
| [0003](docs/adr/0003-manter-o-inicio-do-prompt-fixo.md) | software | O manual abre o prompt e não muda; data e hora vêm depois (INC-04) |
| [0004](docs/adr/0004-checar-conteudo-fora-do-modelo.md) | solução | Conteúdo hostil é recusado na publicação e barrado na saída, em código (INC-05) |
| [0005](docs/adr/0005-capturar-conteudo-so-em-development.md) | corporativa | Conteúdo no trace só em `development`; CPF e salário redigidos no Collector (INC-06) |
| [0006](docs/adr/0006-comparar-cada-item-com-a-baseline.md) | solução | O gate compara cada item com a v1; avaliador que não executou nunca aprova |
