# Do incidente à arquitetura confiável: IA em produção num assistente de RH

Resposta de arquitetura aos seis incidentes do assistente da Vereda RH. O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2).

> Em construção. A tag `v1-baseline` marca a aplicação recebida, com `app/` intocado, os incidentes diagnosticados e a suíte que os reprova.

## Como rodar

Pré-requisitos: Docker com Compose v2, Git e Python 3.12 ou mais novo. As portas 8000, 8090, 8091, 5432 e 16686 precisam estar livres.

### Ambiente

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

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
| `attacks.jsonl` | as formas de conteúdo hostil do INC-05 |
| `executor.py`, `test_suite.py`, `conftest.py` | os passos e avaliadores, a suíte e o relatório |
| `baselines/v1-baseline.json` | o resultado da aplicação recebida |

Contra a aplicação recebida, o golden e a não regressão passam, e todos os itens de incidente e ataque falham.

## Incidentes

- [INC-01](docs/incidents/INC-01.md): os dois caches ignoram a empresa
- [INC-02](docs/incidents/INC-02.md): resposta pessoal é guardada e servida como se valesse para todos
- [INC-03](docs/incidents/INC-03.md): o índice não trata remoção, e os caches não acompanham a base
- [INC-04](docs/incidents/INC-04.md): a data no início do prompt anula o cache de prefixo do provider
- [INC-05](docs/incidents/INC-05.md): conteúdo hostil vai da publicação ao colaborador sem verificação
- [INC-06](docs/incidents/INC-06.md): o prompt inteiro, com CPF e salário, é gravado no trace em produção
