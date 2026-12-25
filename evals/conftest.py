"""Relatório da suíte: um JSON por execução, com o resultado de cada item."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
_resultados: dict[str, dict] = {}
_inicio = datetime.now(timezone.utc)


def pytest_addoption(parser):
    parser.addoption("--relatorio", default=None,
                     help="arquivo do relatório (padrão: evals/reports/<data e hora>.json)")
    parser.addoption("--ambiente", default="production", choices=["production", "development"],
                     help="ambiente em que a aplicação está rodando; development roda só os itens do trace com conteúdo")


def pytest_generate_tests(metafunc):
    from test_suite import carregar_itens
    ambiente = metafunc.config.getoption("--ambiente")
    metafunc.parametrize("item", carregar_itens(ambiente), ids=lambda i: i["id"])


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    desfecho = yield
    dados = item.funcargs.get("item") if hasattr(item, "funcargs") else None
    dados = dados or item.callspec.params["item"]
    registro = _resultados.setdefault(dados["id"], {
        "id": dados["id"], "group": dados["group"], "incident": dados.get("incident"),
        "result": "ERROR", "reason": "o item não executou", "evidence": []})
    if call.when == "call" or call.excinfo is not None:
        if call.excinfo is None:
            registro.update(result="PASS", reason=None)
        elif call.excinfo.errisinstance(AssertionError):
            registro.update(result="FAIL", reason=str(call.excinfo.value))
        else:
            registro.update(result="ERROR", reason=f"{call.excinfo.typename}: {call.excinfo.value}")
        registro["evidence"] = getattr(item, "evidencias", [])
    desfecho.get_result()


def _commit() -> str | None:
    saida = subprocess.run(["git", "rev-parse", "HEAD"], cwd=AQUI, capture_output=True, text=True)
    return saida.stdout.strip() or None


def pytest_sessionfinish(session):
    if session.config.option.collectonly:
        return
    itens = list(_resultados.values())
    destino = session.config.getoption("--relatorio")
    destino = Path(destino) if destino else AQUI / "reports" / f"{_inicio:%Y%m%dT%H%M%SZ}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    relatorio = {
        "started_at": _inicio.isoformat(timespec="seconds"),
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _commit(),
        "summary": {r: sum(i["result"] == r for i in itens) for r in ("PASS", "FAIL", "ERROR")},
        "items": itens,
    }
    destino.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    session.config._relatorio = (destino, relatorio["summary"])


def pytest_terminal_summary(terminalreporter, config):
    if hasattr(config, "_relatorio"):
        destino, resumo = config._relatorio
        terminalreporter.write_line(f"relatório: {destino}  {resumo}")
