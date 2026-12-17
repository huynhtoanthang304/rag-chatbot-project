import re
from .sparse_retriever import normalize


def build_context(search, query, limit=2, budget=2600, *, allow=None):
    """Keep whole sections, with one citation for each part of a compound question."""
    q = normalize(query)
    if re.search(r"\bphi va han muc\b|\bhan muc va phi\b", q):
        topic = next((v for k,v in (("chuyen", "chuyển tiền"), ("rut", "rút tiền"), ("nap", "nạp tiền"))
                      if k in q.split()), None)
        parts = [f"Phí {topic}", f"Hạn mức {topic}"] if topic else [query]
    else:
        parts = re.split(r"\?\s+|;\s*", query.strip())
    docs = {}
    for part in [p for p in parts if p.strip()][:limit]:
        doc = search.lookup(part)
        if allow and (not doc or not allow(part, doc)):
            return []
        if doc and doc["id"] not in docs and len(doc["text"]) <= budget:
            docs[doc["id"]] = doc
            budget -= len(doc["text"])
    return list(docs.values())
