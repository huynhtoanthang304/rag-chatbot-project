from ingestion.preprocessing.versions import published

def long_chunks(documents):
    for doc, parts in documents:
        for anchor, heading, text in parts:
            yield {"id": doc["slug"] + "#" + anchor, "title": heading, "text": text, "keywords": [],
                   "metadata": {"source": "knowledgeDocuments", "documentId": doc["id"],
                                "documentTitle": doc["title"], "section": anchor, "version": doc["version"],
                                "effectiveFrom": doc["effectiveFrom"], "effectiveTo": doc.get("effectiveTo"),
                                "category": doc["category"]["name"], "service": doc["service"]["name"],
                                "updatedAt": doc["updatedAt"]}}

def faq_chunks(idx):
    for doc in idx["helpArticles"].values():
        category = idx["helpCategories"][doc["categoryId"]]
        service = idx["services"][doc["serviceId"]]
        if doc["status"] != "published" or not category["isActive"] or not service["isActive"]:
            continue
        yield {"id": doc["id"], "title": doc["title"], "text": doc["content"], "keywords": doc["keywords"],
               "metadata": {"source": "helpArticles", "category": category["name"],
                            "service": service["name"], "updatedAt": doc["updatedAt"]}}


def chunks(idx, corpus="all"):
    if corpus in ("faq", "all"):
        yield from faq_chunks(idx)
    if corpus in ("long", "all"):
        yield from long_chunks(published(idx)[0])
