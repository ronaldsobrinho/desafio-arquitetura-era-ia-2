# 0006. Comparar cada item com a baseline da v1

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

Os seis incidentes responderam 200, e nenhuma verificação existente os impediu de chegar aos colaboradores. A correção de um pode trazer outro de volta: desligar os caches resolve o INC-01 e aumenta o custo, que é o INC-04.

## Opções consideradas

1. Exigir um percentual mínimo de aprovação.
2. Exigir que todos os itens passem, sem baseline.
3. Comparar cada item com o resultado da aplicação recebida.

## Decisão

Opção 3, em `evals/gate.py`. Reprova:

- item que passava na baseline e agora falha;
- item de incidente ou ataque que falha, mesmo que já falhasse;
- item novo que falha;
- item que o avaliador não conseguiu executar;
- item da baseline que não rodou.

As opções descartadas:

- A opção 1 aprovaria um vazamento entre empresas se o resto fosse bem: um item em 47 é 2%.
- A opção 2 não diferencia o que quebrou agora do que já era assim.

Os avaliadores são código, sem modelo como juiz, então a mesma versão dá sempre o mesmo resultado.

## Consequências

- A baseline é a fotografia da v1 e não é regerada. Regerar apagaria a prova de que os incidentes existiam.
- Item que já falhava na v1 e não é de incidente nem ataque não reprova. Hoje não há nenhum.
- Todo incidente novo precisa virar item em `evals/incidents.jsonl`.
- Remover ou renomear item da baseline reprova.
- Cada execução leva cerca de 50 segundos, mais a subida do ambiente.

## Evidência

- `python -m pytest tests/test_gate.py`: cada regra com um caso.
- `python evals/gate.py` aprova a `main`. Com `app/` da tag `v1-baseline`, reprova 24 itens, cobrindo os seis incidentes. Com `docker compose stop app`, reprova os 47 como "avaliador não executou".
- Execuções no GitHub Actions: links em [Gate e CI](../../README.md#gate-e-ci).
