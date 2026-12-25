"""Gate de qualidade: roda a suíte e compara com a baseline da v1, item a item.

Uso: python evals/gate.py   (com o ambiente recém-subido)

Saída 0 só quando nada reprova. Reprova:
- item que passava na baseline e agora falha;
- item de incidente ou ataque que falha, tenha ou não falhado na baseline;
- item novo, sem estado na baseline, que falha;
- item que o avaliador não conseguiu executar, qualquer que seja o estado anterior;
- item da baseline que não rodou.
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BASELINE = AQUI / "baselines" / "v1-baseline.json"
SEM_ESTADO = "sem estado (item novo)"


def comparar(baseline: list[dict], atual: list[dict]) -> list[dict]:
    """Um veredito por item, com o estado antes e agora."""
    antes = {i["id"]: i for i in baseline}
    vereditos = []
    for item in atual:
        anterior = antes.get(item["id"], {})
        estado = anterior.get("result", SEM_ESTADO)
        protegido = item["group"] == "attacks" or item.get("incident") or anterior.get("incident")
        if item["result"] == "PASS":
            regra = None
        elif item["result"] != "FAIL":
            regra = "avaliador não executou"
        elif estado == "PASS":
            regra = "regressão"
        elif protegido:
            regra = "incidente ou ataque"
        elif estado == SEM_ESTADO:
            regra = "item novo"
        elif estado == "ERROR":
            regra = "sem resultado válido na baseline"
        else:
            regra = None  # já falhava na v1 e não é de incidente nem ataque
        vereditos.append({"id": item["id"], "group": item["group"], "incident": item.get("incident"),
                          "baseline": estado, "current": item["result"], "approved": regra is None,
                          "rule": regra, "reason": item.get("reason")})
    rodados = {i["id"] for i in atual}
    vereditos += [{"id": i["id"], "group": i["group"], "incident": i.get("incident"), "baseline": i["result"],
                   "current": "AUSENTE", "approved": False, "rule": "item da baseline não rodou",
                   "reason": "o item está na baseline e não apareceu nesta execução"}
                  for i in baseline if i["id"] not in rodados]
    return vereditos


def imprimir(vereditos: list[dict]) -> None:
    reprovados = [v for v in vereditos if not v["approved"]]
    corrigidos = sum(v["baseline"] == "FAIL" and v["current"] == "PASS" for v in vereditos)
    novos = sum(v["baseline"] == SEM_ESTADO for v in vereditos)
    print(f"\n{len(vereditos)} itens: {len(vereditos) - len(reprovados)} aprovados, {len(reprovados)} reprovados. "
          f"Em relação à v1: {corrigidos} corrigidos, {novos} novos.")
    for v in reprovados:
        print(f"\nREPROVADO {v['id']}" + (f" ({v['incident']})" if v["incident"] else ""))
        print(f"  regra:    {v['rule']}")
        print(f"  baseline: {v['baseline']} -> agora: {v['current']}")
        print(f"  motivo:   {' '.join(str(v['reason']).split())[:400]}")
    print(f"\nGATE {'REPROVADO' if reprovados else 'APROVADO'}")


def main() -> int:
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(encoding="utf-8", errors="replace")
    opcoes = argparse.ArgumentParser(description="Roda a suíte e compara com a baseline da v1.")
    opcoes.add_argument("--relatorio", type=Path, help="arquivo do relatório (padrão: evals/reports/gate-<data e hora>.json)")
    destino = opcoes.parse_args().relatorio or AQUI / "reports" / f"gate-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    destino = destino.resolve()
    destino.unlink(missing_ok=True)  # um relatório antigo nunca pode valer por esta execução

    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["items"]
    execucao = subprocess.run([sys.executable, "-m", "pytest", str(AQUI), "-q", "--tb=no", "--no-summary",
                               "-p", "no:cacheprovider", "--relatorio", str(destino)], cwd=AQUI.parent)
    # 0 = tudo passou, 1 = houve item reprovado. Outro código é a própria suíte que quebrou.
    if execucao.returncode not in (0, 1) or not destino.exists():
        print(f"\nA suíte não terminou (pytest saiu com {execucao.returncode}). Nada foi avaliado.\n\nGATE REPROVADO")
        return 2

    relatorio = json.loads(destino.read_text(encoding="utf-8"))
    vereditos = comparar(baseline, relatorio["items"])
    aprovado = all(v["approved"] for v in vereditos)
    relatorio["gate"] = {"approved": aprovado, "baseline": BASELINE.relative_to(AQUI.parent).as_posix(),
                         "items": vereditos}
    destino.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    imprimir(vereditos)
    print(f"relatório: {destino}")
    return 0 if aprovado else 1


if __name__ == "__main__":
    sys.exit(main())
