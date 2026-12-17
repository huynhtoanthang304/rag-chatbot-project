"""Additional questions, new wording but shared development documents."""
import httpx
from evaluation.policy_report import (DATA, OUT, Search, load, candidates, assess,
                                      retrieve, write, read, scope_metrics)
from evaluation.heldout import DEV, normalize

EXTRA_DIR = OUT/"additional"
MODEL = "qwen3:1.7b"


def questions(docs):
    seen = {normalize(line.split("\t")[-1]) for name in (*DEV, "test.tsv")
            for line in (DATA/name).read_text(encoding="utf8").splitlines()}
    rows = []
    for idx, line in enumerate((DATA/"scope-check.tsv").read_text(encoding="utf8").splitlines(),1):
        doc, ids, question = line.split("\t")
        assert normalize(question) not in seen
        seen.add(normalize(question))
        context = docs[doc] if doc != "-" else ""
        reference = [candidates(context)[int(i)-1] for i in ids.split(",")] if context else []
        rows.append(dict(id=idx, doc=doc, question=question, context=context, reference=reference))
    return rows


def main(measure):
    EXTRA_DIR.mkdir(exist_ok=True)
    docs = {d["id"]:d["text"] for d in Search(load()).docs}
    rows = questions(docs)
    old = retrieve(rows, "baseline")
    current = retrieve(rows, "current")
    frozen = EXTRA_DIR/"split.json"
    snapshot = dict(baseline=old, current=current)
    if frozen.exists():
        assert read(frozen) == snapshot
    else:
        write(frozen, snapshot)
    for name, batch in snapshot.items():
        print(name, scope_metrics(batch))
    if measure:
        from evaluation.model_benchmark import PORT, process_for_server, run
        with httpx.Client(base_url=f"http://127.0.0.1:{PORT}", trust_env=False, timeout=180) as client:
            run(client, process_for_server(), MODEL, current, docs, EXTRA_DIR)
    path = EXTRA_DIR/"qwen3-1.7b.json"
    if path.exists():
        result = assess(current, current, read(path), replay=True)
        print(result["metrics"])
        write(EXTRA_DIR/"report.json",result)


if __name__ == "__main__":
    import sys
    main("--measure" in sys.argv)
