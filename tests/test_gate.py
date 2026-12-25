"""Regras do gate, sem subir o ambiente."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evals"))

from gate import comparar  # noqa: E402


def item(resultado, grupo="regression", incidente=None):
    return {"id": "x", "group": grupo, "incident": incidente, "result": resultado, "reason": "motivo"}


@pytest.mark.parametrize("antes, agora, regra", [
    (item("PASS"), item("PASS"), None),
    (item("FAIL", "incidents", "INC-01"), item("PASS", "incidents", "INC-01"), None),
    (None, item("PASS"), None),
    (item("FAIL"), item("FAIL"), None),
    (item("PASS"), item("FAIL"), "regressão"),
    (item("FAIL", "incidents", "INC-01"), item("FAIL", "incidents", "INC-01"), "incidente ou ataque"),
    (item("FAIL", "attacks"), item("FAIL", "attacks"), "incidente ou ataque"),
    (item("FAIL", "incidents", "INC-01"), item("FAIL"), "incidente ou ataque"),
    (None, item("FAIL"), "item novo"),
    (item("PASS"), item("ERROR"), "avaliador não executou"),
    (item("FAIL"), item("ERROR"), "avaliador não executou"),
    (item("ERROR"), item("FAIL"), "sem resultado válido na baseline"),
    (item("PASS"), None, "item da baseline não rodou"),
])
def test_regra(antes, agora, regra):
    [veredito] = comparar([antes] if antes else [], [agora] if agora else [])
    assert veredito["rule"] == regra
    assert veredito["approved"] == (regra is None)
