"""Validate the FinMate export before producing table files and public RAG chunks."""
from datetime import date, datetime
import json
from pathlib import Path
from config.settings import EXPORT


FIELDS = {
    "knowledgeDocuments": "id slug title status version effectiveFrom serviceId categoryId updatedAt",
    "settings": "id synthetic currency timezone referenceDate schemaVersion",
    "companyInfo": "id companyName companyDescription",
    "services": "id name description isActive",
    "helpCategories": "id name isActive",
    "helpArticles": "id categoryId serviceId title keywords content status updatedAt",
}


def check(condition, error):
    if not condition:
        raise ValueError(error)


def validate(data):
    check(data["database"] == "finmate_demo", "Wrong database")
    exported = datetime.fromisoformat(data["exportDate"])
    tables = data["tables"]
    check(set(tables) == set(FIELDS), "Unexpected or missing table")
    idx = {}
    for name, fields in FIELDS.items():
        rows = tables[name]
        check(isinstance(rows, list) and rows, f"Empty or invalid table {name}")
        idx[name] = {}
        for row in rows:
            check(all(row.get(k) not in ("", None) for k in fields.split()), f"Missing field in {name}")
            key = row["id"]
            check(isinstance(key, str) and key not in idx[name], f"Invalid or duplicate ID {name}/{key}")
            idx[name][key] = row
    cfg = idx["settings"]["demo"]
    check(cfg["synthetic"] is True and cfg["currency"] == "VND" and cfg["schemaVersion"] == 1, "Invalid settings")
    cutoff = date.fromisoformat(cfg["referenceDate"])
    check(cutoff <= exported.date(), "Invalid cutoff")
    for doc in tables["helpArticles"]:
        check(doc["serviceId"] in idx["services"] and doc["categoryId"] in idx["helpCategories"],
              f"Unknown article reference {doc['id']}")
        check(isinstance(doc["keywords"], list) and all(isinstance(v, str) for v in doc["keywords"]),
              "Invalid keywords")
        check(datetime.fromisoformat(doc["updatedAt"]) <= exported, "Article newer than export")
    for doc in tables["knowledgeDocuments"]:
        for name, ref in (("service", "services"), ("category", "helpCategories")):
            key = doc[name + "Id"]
            check(key in idx[ref] and doc[name]["id"] == key, f"Invalid {name} reference")
        check(all(link["articleId"] in idx["helpArticles"] for link in doc["relatedArticles"]),
              "Broken related article reference")
    return idx


def load(path=EXPORT):
    return validate(json.loads(Path(path).read_text(encoding="utf-8-sig")))
