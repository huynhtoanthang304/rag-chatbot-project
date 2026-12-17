import json
from config.settings import DATA, EXPORT
from ingestion.loaders.export import load, check
from ingestion.chunking.sections import faq_chunks, long_chunks
from ingestion.preprocessing.versions import published

def process(path=EXPORT, out=DATA / "processed"):
    idx = load(path)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in idx.items():
        (out / f"{name}.json").write_text(json.dumps(list(rows.values()), ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    docs, skipped = published(idx)
    public = [*faq_chunks(idx), *long_chunks(docs)]
    check(len({item["id"] for item in public}) == len(public), "Duplicate chunk ID")
    audit = {"accepted": [doc["id"] for doc, _ in docs], "skipped": skipped,
             "publicChunks": len(public)}
    (out / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / "chunks.jsonl").open("w", encoding="utf-8") as f:
        for row in public:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {**{name: len(rows) for name, rows in idx.items()}, "chunks": len(public)}


if __name__ == "__main__":
    print(process())
