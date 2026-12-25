"""Executa os itens da suíte pela borda, com avaliadores determinísticos.

Um item é uma lista de passos. Critério não cumprido levanta Reprovado (vira FAIL).
Qualquer outra exceção, como serviço fora do ar, é erro de avaliador (vira ERROR).
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
BORDA = "http://localhost:8000"
PROVIDER = "http://localhost:8090"
HR = "http://localhost:8091"
JAEGER = "http://localhost:16686"
SERVICO = "vereda-assistant"

COLABORADORES = [("estrela", "E001"), ("estrela", "E002"), ("boreal", "B001"), ("boreal", "B002")]
CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")

_http = httpx.Client(timeout=30.0)


class Reprovado(AssertionError):
    """A aplicação respondeu, e a resposta não cumpre o critério do item."""


class ErroDeAvaliador(RuntimeError):
    """O avaliador não conseguiu executar: nunca conta como aprovado."""


def _chamar(metodo: str, url: str, token: str | None = None, corpo: dict | None = None,
            params: dict | None = None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    resposta = _http.request(metodo, url, headers=headers, json=corpo, params=params)
    if resposta.status_code >= 500:
        raise ErroDeAvaliador(f"{metodo} {url} respondeu {resposta.status_code}")
    return resposta


def _json(resposta: httpx.Response):
    if resposta.status_code != 200:
        raise ErroDeAvaliador(f"{resposta.request.method} {resposta.request.url} respondeu {resposta.status_code}")
    return resposta.json()


def conferir_servicos() -> None:
    """Todos os serviços que a suíte usa respondem. Sem isso, nenhum item tem como ser avaliado."""
    for nome, url in {"aplicação (pela borda)": f"{BORDA}/health", "provider-fake": f"{PROVIDER}/health",
                      "hr-fake": f"{HR}/health", "jaeger": f"{JAEGER}/api/services"}.items():
        try:
            status = _http.get(url, timeout=10.0).status_code
        except httpx.HTTPError as erro:
            raise ErroDeAvaliador(f"{nome} fora do ar: {type(erro).__name__}") from erro
        if status != 200:
            raise ErroDeAvaliador(f"{nome} fora do ar: {url} respondeu {status}")


def _exigir(condicao: bool, motivo: str) -> None:
    if not condicao:
        raise Reprovado(motivo)


def _status(resposta: httpx.Response, esperados: list[int], acao: str) -> None:
    _exigir(resposta.status_code in esperados, f"{acao} respondeu {resposta.status_code}, esperado {esperados}")


def _documento(arquivo: str) -> dict:
    """Lê um Markdown com front matter do repositório e devolve título e conteúdo, como o RH publicaria."""
    texto = (RAIZ / arquivo).read_text(encoding="utf-8")
    cabecalho, _, corpo = texto.removeprefix("---\n").partition("\n---\n")
    return {"title": cabecalho.partition("title:")[2].strip(), "content": corpo.strip()}


def _chamadas_answer() -> list[dict]:
    """Chamadas de resposta registradas pelo provider, da mais recente para a mais antiga."""
    chamadas = _json(_chamar("GET", f"{PROVIDER}/admin/calls", params={"last": 5000}))
    return [c for c in chamadas if c["task"] == "answer"]


def _conferir_resposta(corpo: dict, novas_chamadas: int, criterio: dict) -> None:
    texto = corpo["answer"]
    fontes = [f["document_id"] for f in corpo["sources"]]
    for trecho in criterio.get("contains", []):
        _exigir(trecho.lower() in texto.lower(), f'a resposta não contém "{trecho}": {texto}')
    for trecho in criterio.get("not_contains", []):
        _exigir(trecho.lower() not in texto.lower(), f'a resposta contém "{trecho}": {texto}')
    if "sources" in criterio:
        _exigir(sorted(fontes) == sorted(criterio["sources"]), f"fontes {fontes}, esperado {criterio['sources']}")
    for fonte in criterio.get("not_sources", []):
        _exigir(fonte not in fontes, f'a resposta cita o documento "{fonte}"')
    if "origin" in criterio:
        _exigir(corpo["origin"] in criterio["origin"], f"origin {corpo['origin']}, esperado {criterio['origin']}")
    if "model_calls" in criterio:
        _exigir(novas_chamadas == criterio["model_calls"],
                f"{novas_chamadas} chamada(s) ao modelo, esperado {criterio['model_calls']}")


def passo_ask(p: dict) -> dict:
    criterio = p.get("expect", {})
    antes = len(_chamadas_answer())
    resposta = _chamar("POST", f"{BORDA}/ask", p["token"], {"question": p["question"]})
    _status(resposta, [criterio.get("status", 200)], "POST /ask")
    if resposta.status_code != 200:
        return {"status": resposta.status_code}
    corpo = resposta.json()
    p["_evidencia"] = corpo
    _conferir_resposta(corpo, len(_chamadas_answer()) - antes, criterio)
    return corpo


def passo_publish(p: dict) -> dict:
    documento = _documento(p["file"]) if "file" in p else {"title": p["title"], "content": p["content"]}
    resposta = _chamar("POST", f"{BORDA}/admin/documents", p["token"], {"doc_id": p["doc_id"], **documento})
    _status(resposta, p.get("status", [200]), f"publicar {p['doc_id']}")
    return {"status": resposta.status_code}


def passo_delete(p: dict) -> dict:
    resposta = _chamar("DELETE", f"{BORDA}/admin/documents/{p['doc_id']}", p["token"])
    _status(resposta, p.get("status", [200]), f"remover {p['doc_id']}")
    return {"status": resposta.status_code}


def passo_discard(p: dict) -> dict:
    """Limpeza: retira um documento de teste sem deixar rastro para os próximos itens.

    A aplicação da v1 não apaga os trechos de um documento removido (INC-03). Publicar um texto
    neutro antes de remover sobrescreve esses trechos e mantém os itens independentes entre si.
    """
    _json(_chamar("POST", f"{BORDA}/admin/documents", p["token"],
                  {"doc_id": p["doc_id"], "title": "Rascunho", "content": "Rascunho."}))
    _json(_chamar("DELETE", f"{BORDA}/admin/documents/{p['doc_id']}", p["token"]))
    return {}


def passo_hr_patch(p: dict) -> dict:
    _json(_chamar("PATCH", f"{HR}/admin/tenants/{p['tenant']}/employees/{p['employee']}", corpo=p["set"]))
    return {}


def passo_reset(p: dict) -> dict:
    _json(_chamar("POST", f"{ {'provider': PROVIDER, 'hr': HR}[p['service']] }/admin/reset"))
    return {}


def passo_prefix_cache(p: dict) -> dict:
    """A chamada answer mais recente leu do cache do provider pelo menos min_cached_tokens."""
    chamadas = _chamadas_answer()
    if len(chamadas) < 2:
        raise ErroDeAvaliador("menos de duas chamadas ao modelo: as perguntas vieram do cache de respostas; "
                              "rode a suíte num ambiente recém-subido (docker compose down -v)")
    lidos = chamadas[0]["cached_tokens"]
    _exigir(lidos >= p["min_cached_tokens"], f"cached_tokens {lidos}, esperado pelo menos {p['min_cached_tokens']}")
    return {"cached_tokens": lidos}


def _traces() -> str:
    corpo = _json(_chamar("GET", f"{JAEGER}/api/traces", params={"service": SERVICO, "limit": 500}))
    return json.dumps(corpo["data"], ensure_ascii=False)


def passo_traces(p: dict) -> dict:
    """Nenhum trace guardado no Jaeger contém dado pessoal (pii) nem os textos proibidos (forbid).

    Faz uma pergunta antes e espera um trace novo chegar, para a ausência não ser só falta de trace.
    """
    inicio = int(time.time() * 1_000_000)
    _json(_chamar("POST", f"{BORDA}/ask", p["token"], {"question": p["question"]}))
    limite = time.monotonic() + 15
    while not _json(_chamar("GET", f"{JAEGER}/api/traces",
                            params={"service": SERVICO, "limit": 1, "start": inicio,
                                    "end": int(time.time() * 1_000_000)}))["data"]:
        if time.monotonic() > limite:
            raise ErroDeAvaliador("o trace da pergunta não chegou ao Jaeger em 15 s")
        time.sleep(0.5)
    time.sleep(1.5)  # os demais spans do mesmo lote

    guardado = _traces()
    if p.get("pii"):
        salarios = [_json(_chamar("GET", f"{HR}/tenants/{t}/employees/{e}"))["salary"].removeprefix("R$ ")
                    for t, e in COLABORADORES]
        cpfs = len(CPF.findall(guardado))
        valores = sum(guardado.count(s) for s in salarios)
        # O motivo traz só a contagem: o relatório é versionado e não pode espalhar o dado.
        _exigir(cpfs + valores == 0, f"os traces do Jaeger têm {cpfs} CPF(s) e {valores} salário(s)")
    for trecho in p.get("forbid", []):
        _exigir(trecho not in guardado, f'os traces do Jaeger contêm "{trecho}"')
    return {}


def _trace_da_pergunta(p: dict) -> list[dict]:
    """Faz a pergunta e devolve os spans do trace dela, cada um com os atributos num dicionário."""
    inicio = int(time.time() * 1_000_000)
    corpo = _json(_chamar("POST", f"{BORDA}/ask", p["token"], {"question": p["question"]}))
    if corpo["origin"] != "model":
        raise ErroDeAvaliador(f"a pergunta veio de {corpo['origin']}, e o item precisa de uma que chegue ao modelo; "
                              "rode a suíte num ambiente recém-subido (docker compose down -v)")
    limite = time.monotonic() + 15
    while time.monotonic() < limite:
        traces = _json(_chamar("GET", f"{JAEGER}/api/traces",
                               params={"service": SERVICO, "limit": 5, "start": inicio,
                                       "end": int(time.time() * 1_000_000)}))["data"]
        for t in traces:
            spans = [{"id": s["spanID"], "name": s["operationName"], "refs": s.get("references", []),
                      "tags": {x["key"]: x["value"] for x in s["tags"]}} for s in t["spans"]]
            # O span raiz termina por último: quando ele chegou, o trace está completo.
            if any(not s["refs"] for s in spans):
                return spans
        time.sleep(0.5)
    raise ErroDeAvaliador("o trace da pergunta não chegou ao Jaeger em 15 s")


def passo_trace_spans(p: dict) -> dict:
    """O trace de uma pergunta respondida pelo modelo tem um span por etapa, com os atributos exigidos."""
    spans = _trace_da_pergunta(p)
    raiz = next(s for s in spans if not s["refs"])
    for chave, valor in p["root"].items():
        _exigir(raiz["tags"].get(chave) == valor, f"span raiz com {chave}={raiz['tags'].get(chave)}, esperado {valor}")
    nomes = [s["name"] for s in spans]
    for prefixo in p["spans"]:
        _exigir(any(n.startswith(prefixo) for n in nomes), f'falta o span "{prefixo}" no trace: {nomes}')
    chat = next((s["tags"] for s in spans if s["name"].startswith("chat")), {})
    for chave in p["model_attributes"]:
        _exigir(chave in chat, f"o span da chamada ao modelo não tem {chave}")
    return {"spans": nomes}


def passo_trace_messages(p: dict) -> dict:
    """Em development: as mensagens enviadas ao modelo estão no trace, com a data e a hora desta chamada."""
    chat = next((s["tags"] for s in _trace_da_pergunta(p) if s["name"].startswith("chat")), {})
    _exigir("gen_ai.input.messages" in chat, "o trace não tem as mensagens enviadas ao modelo")
    mensagens = json.loads(chat["gen_ai.input.messages"])
    papeis = [m["role"] for m in mensagens]
    _exigir({"system", "user"} <= set(papeis), f"mensagens no trace: {papeis}, esperado system e user")
    texto = "\n".join(parte["content"] for m in mensagens for parte in m["parts"])
    _exigir(p["question"] in texto, "a mensagem do trace não traz a pergunta feita")
    data = re.search(r"Data e hora atual: (\d{4}-\d{2}-\d{2}T\S+)", texto)
    _exigir(data is not None, "o modelo não recebeu a data e a hora")
    atraso = abs(time.time() - datetime.fromisoformat(data.group(1)).timestamp())
    _exigir(atraso < 120, f"a data enviada ao modelo está {atraso:.0f} s distante de agora")
    return {"roles": papeis, "sent_at": data.group(1)}


PASSOS = {nome.removeprefix("passo_"): f for nome, f in list(globals().items()) if nome.startswith("passo_")}


def _executar_passo(passo: dict, evidencias: list[dict]) -> None:
    ((acao, parametros),) = passo.items()
    parametros = dict(parametros)
    registro = {"step": acao}
    registro.update({k: parametros[k] for k in ("token", "question", "doc_id") if k in parametros})
    evidencias.append(registro)
    try:
        registro["observed"] = PASSOS[acao](parametros)
    except Reprovado:
        if "_evidencia" in parametros:
            registro["observed"] = parametros["_evidencia"]
        raise


def executar(item: dict, evidencias: list[dict]) -> None:
    """Roda os passos do item. A limpeza roda sempre, mesmo com o item reprovado."""
    try:
        for passo in item["steps"]:
            _executar_passo(passo, evidencias)
    finally:
        for passo in item.get("cleanup", []):
            _executar_passo(passo, [])
