import json
import os
import re
import httpx
from core.telemetry import span, provider
from evaluation.hallucination import supported
from .prompt import request_payload
from .evidence import selection_payload, selected_text, complete_selection


def accept_answer(answer, source, question=""):
    """Accept a shorter verbatim extract only with complete, ordered evidence."""
    if not answer or not answer.strip():
        return False
    if answer.strip() == source.strip():
        return True
    if not question:
        return supported(answer, source)
    from retrieval.sparse_retriever import normalize, terms
    import unicodedata

    def units(text):
        return [" ".join(s.split()).rstrip(".") for s in re.split(
            r"(?<=[.!?])\s+|\n+", unicodedata.normalize("NFC", text)) if s.strip()]

    pieces = units(answer)
    reference = units(source)
    order = iter(reference)
    if not all(piece in order for piece in pieces):
        return False
    # Keep all conditions from prose. Individual table rows already include column names.
    for sentence in reference:
        if sentence not in pieces and " · " not in sentence and re.search(
                r"\b(nếu|từ lần|sau thời gian|miễn phí|trước khi|ngoại trừ)\b", sentence.casefold()):
            return False
    if any(not set(units(block)).intersection(pieces) for block in source.split("\n\n")):
        return False
    keywords = set(terms(question))
    if keywords and not keywords.intersection(terms(answer)):
        return False
    q = normalize(question)
    if re.search(r"\b(bao lau|bao nhieu|han muc|toi da|toi thieu|may ngay)\b", q):
        if re.search(r"\d", source) and not re.search(r"\d", answer):
            return False
    return True


def generate(question, source, model):
    """Fallback to the original passage on connection errors or unsupported output."""
    fallback = {"answer": source, "engine": "extractive"}
    if not model:
        return fallback
    mode = os.getenv("FINMATE_ANSWER_MODE", "generate")
    if mode not in ("generate", "evidence"):
        raise ValueError("FINMATE_ANSWER_MODE must be generate or evidence")
    payload = (selection_payload if mode == "evidence" else request_payload)(question, source, model)
    payload["keep_alive"] = "5m"
    try:
        port = int(os.getenv("FINMATE_OLLAMA_PORT", "11434"))
        with span("generation"):
            res = httpx.post(f"http://127.0.0.1:{port}/api/chat", json=payload, trust_env=False,
                             timeout=httpx.Timeout(35, connect=1.5))
        res.raise_for_status()
        data = res.json()
        provider("generation",data)
        parsed = json.loads(data["message"]["content"])
        if mode == "evidence":
            selected = selected_text(source, parsed)
            if not selected:
                return {**fallback, "fallback": "invalid_selection"}
            with span("render"):
                final = complete_selection(question, source, selected)
            return {"answer": final, "engine": model, "mode": mode,
                    "selection_adjusted": selected.split() != final.split()}
        answer = parsed["answer"].strip()
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return {**fallback, "fallback": "ollama_unavailable"}
    if not accept_answer(answer, source, question):
        return {**fallback, "fallback": "unverified_output"}
    return {"answer": answer, "engine": model}
