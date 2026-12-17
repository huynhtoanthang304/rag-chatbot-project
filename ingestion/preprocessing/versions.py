from datetime import date
from hashlib import sha256
from .html import parse_html

def published(index, as_of=None):
    cutoff = date.fromisoformat(as_of or index["settings"]["demo"]["referenceDate"])
    accepted, skipped, seen, used = [], {}, set(), set()
    docs = sorted(index["knowledgeDocuments"].values(),
                  key=lambda d: (d["version"], d["updatedAt"]), reverse=True)
    for doc in docs:
        key = doc["id"]
        if doc["status"] != "published":
            skipped[key] = "unpublished"
        elif date.fromisoformat(doc["effectiveFrom"]) > cutoff:
            skipped[key] = "future"
        elif doc.get("effectiveTo") and date.fromisoformat(doc["effectiveTo"]) < cutoff:
            skipped[key] = "expired"
        elif not (index["services"][doc["serviceId"]]["isActive"]
                  and index["helpCategories"][doc["categoryId"]]["isActive"]):
            skipped[key] = "inactive"
        elif doc["slug"] in used:
            skipped[key] = "superseded"
        else:
            parts = parse_html(doc.get("content"))
            if not parts:
                skipped[key] = "empty"
                continue
            fingerprint = sha256("\n".join(h + "\n" + body for _, h, body in parts).encode()).hexdigest()
            if fingerprint in seen:
                skipped[key] = "duplicate"
                continue
            seen.add(fingerprint)
            used.add(doc["slug"])
            accepted.append((doc, parts))
    return accepted, skipped
