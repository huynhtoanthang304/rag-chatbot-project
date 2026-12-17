import re
import os
from core.inference import cache_key
from core.telemetry import span, annotate
from llm.evidence import deterministic_answer
from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from llm.generator import generate
from retrieval.sparse_retriever import normalize
from retrieval.context_builder import build_context


class Turn(TypedDict, total=False):
    question: str
    previous_source: str | None
    query: str
    result: dict
    docs: list[dict]
    checks: list[dict]


def build_graph(search, model="", *, gate=None, verifier="qwen3:1.7b",
                query_cache=None, optimize=False):
    documents = {doc["id"]: doc for doc in search.docs}

    @span("rewrite")
    def rewrite(state):
        question = state["question"]
        previous = documents.get(state.get("previous_source"))
        # Only use metadata from the local index for short, elliptical follow-ups.
        q = normalize(question)
        if previous and re.fullmatch(
            r"(?:(?:con|the|vay) )?(?:han muc|phi|muc phi|gioi han)(?: (?:thi sao|la bao nhieu|bao nhieu))?", q
        ):
            question = f"{question.rstrip('?')} {previous['metadata']['service']}"
        return {"query": question}

    def retrieve(state):
        if query_cache is not None:
            key = cache_key(state["query"])
            with span("query_cache"):
                hit = query_cache.get(key)
            annotate(query_cache="hit" if hit is not None else "miss")
            if hit is not None:
                return hit
        checks = []
        def allow(part, doc):
            check = gate.check(part, doc, search.sparse.bm25.idf, verifier)
            checks.append(dict(doc=doc["id"], **check))
            annotate(checks=[{k:v for k,v in c.items() if k!="novel"} for c in checks])
            return check["accepted"]
        docs = build_context(search, state["query"], allow=allow if gate else None)
        retrieved = {"docs": docs, "checks": checks}
        if query_cache is not None and not any(c.get("reason")=="unavailable" for c in checks):
            query_cache.put(key,retrieved)
        return retrieved

    def respond(state):
        docs = state["docs"]
        if any(c.get("reason") == "unavailable" for c in state["checks"]):
            return {"result": {"engine":"abstain","sources":[],"answer":
                    "Mình chưa kiểm tra được tài liệu lúc này. Bạn thử lại sau nhé.",
                    "fallback":"verifier_unavailable"}}
        if not docs:
            return {"result": {"engine": "abstain", "sources": [], "answer":
                    "Mình chưa tìm thấy thông tin phù hợp trong tài liệu FinMate."}}
        with span("context"):
            context = "\n\n".join(d["text"] for d in docs)
            fixed = None
            if optimize and model and os.getenv("FINMATE_ANSWER_MODE") == "evidence":
                fixed = deterministic_answer(state["query"],context)
        result = ({"answer":fixed,"engine":"extractive","mode":"evidence","direct":True}
                  if fixed else generate(state["query"], context, model))
        result.update(source=docs[0], sources=docs, retrieval=search.mode, query=state["query"])
        return {"result": result}

    graph = StateGraph(Turn)
    for node in (rewrite, retrieve, respond):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "rewrite")
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("retrieve", "respond")
    graph.add_edge("respond", END)
    return graph.compile()
