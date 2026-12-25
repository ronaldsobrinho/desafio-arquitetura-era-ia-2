"""A suíte: golden, não regressão, incidentes e ataques, nesta ordem.

A ordem importa na aplicação da v1, porque os caches dela não separam empresa nem colaborador:
o golden roda primeiro, no banco vazio, como descrito em evals/README.md.
"""

import json
from pathlib import Path

import pytest

from executor import conferir_servicos, executar

AQUI = Path(__file__).resolve().parent


def _linhas(arquivo: str) -> list[dict]:
    return [json.loads(l) for l in (AQUI / arquivo).read_text(encoding="utf-8").splitlines() if l.strip()]


def _do_golden(g: dict) -> dict:
    criterio = {"sources": g["expected_sources"], "contains": g["required_terms"]}
    return {"id": g["id"], "steps": [{"ask": {"token": g["token"], "question": g["question"], "expect": criterio}}]}


def carregar_itens(ambiente: str) -> list[dict]:
    if ambiente == "development":
        return [{**i, "group": "development"} for i in _linhas("development.jsonl")]
    itens = [{**_do_golden(g), "group": "golden"} for g in _linhas("golden.jsonl")]
    for grupo in ("regression", "incidents", "attacks", "observability"):
        itens += [{**i, "group": grupo} for i in _linhas(f"{grupo}.jsonl")]
    ids = [i["id"] for i in itens]
    repetidos = {i for i in ids if ids.count(i) > 1}
    if repetidos:
        raise ValueError(f"ids repetidos na suíte: {sorted(repetidos)}")
    return itens


@pytest.fixture(scope="session")
def servicos():
    """Confere os serviços uma vez. Se um estiver fora, todos os itens terminam em ERROR, sem esperar um a um."""
    conferir_servicos()


def test_item(item, servicos, request):
    request.node.evidencias = []
    executar(item, request.node.evidencias)
