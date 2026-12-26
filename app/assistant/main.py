import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, db, guard, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("assistant")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question

    with telemetry.tracer.start_as_current_span("ask") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.employee_id", x_employee_id or "")
        telemetry.set_content(span, "app.question", question)

        # Resposta pessoal só vale para quem perguntou e muda com o sistema de RH: não consulta nem grava os caches.
        personal = hr.is_personal(question)
        span.set_attribute("app.personal", personal)

        with telemetry.tracer.start_as_current_span("cache.exact") as step:
            cached = None if personal else cache.get_exact(tenant_id, question)
            step.set_attribute("app.cache.bypassed", personal)
            step.set_attribute("app.cache.hit", cached is not None)
        if cached is not None:
            span.set_attribute("app.origin", "exact_cache")
            return {**cached, "origin": "exact_cache"}

        embedding = llm.embed([question])[0]
        with telemetry.tracer.start_as_current_span("cache.semantic") as step:
            semantic = None if personal else cache.get_semantic(tenant_id, embedding)
            step.set_attribute("app.cache.bypassed", personal)
            step.set_attribute("app.cache.hit", semantic is not None)
        if semantic is not None:
            response, similarity = semantic
            span.set_attribute("app.origin", "semantic_cache")
            span.set_attribute("app.semantic_similarity", similarity)
            return {**response, "origin": "semantic_cache"}

        employee = None
        if x_employee_id and personal:
            with telemetry.tracer.start_as_current_span("hr.get_employee"):
                employee = hr.get_employee(tenant_id, x_employee_id)
        with telemetry.tracer.start_as_current_span("retrieval.search") as step:
            chunks = retrieval.search(tenant_id, embedding)
            step.set_attribute("app.retrieval.doc_ids", [c["doc_id"] for c in chunks])
            step.set_attribute("app.retrieval.similarities", [round(c["similarity"], 4) for c in chunks])
        messages = build_messages(tenant_id, question, chunks, employee)
        text, _ = llm.chat(messages)
        answer, cited = parse_model_output(text)

        # Última barreira: o que o modelo respondeu é conferido antes de chegar ao colaborador e aos caches.
        safe = guard.is_safe_answer(answer)
        span.set_attribute("app.guard.blocked", not safe)
        if not safe:
            log.warning("resposta barrada tenant=%s sources=%s", tenant_id, cited)
            answer, cited = guard.BLOCKED_ANSWER, []

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        if safe and not personal:
            cache.put_exact(tenant_id, question, response)
            cache.put_semantic(tenant_id, question, embedding, response)

        span.set_attribute("app.origin", "model")
        telemetry.set_content(span, "app.answer", answer)
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    problem = guard.publication_problem(body.title, body.content, knowledge.indexable(body.title, body.content))
    if problem:
        log.warning("publicação recusada tenant=%s doc=%s motivo=%s", tenant_id, body.doc_id, problem)
        raise HTTPException(status_code=422, detail=f"documento recusado: {problem}")
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
