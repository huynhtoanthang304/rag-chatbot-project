"""Repeat retrieval and verification. Reuse unchanged generation on identical inputs."""
from time import perf_counter
from statistics import median
from evaluation.semantic_dev import RESULTS, Answerability, Search, DATA, load
from evaluation.policy_report import OUT, read, write, assess, MODELS, manifest
from retrieval.context_builder import build_context
from retrieval.sparse_retriever import normalize


def compare(search, gate, rows):
    decisions = []
    for row in rows:
        q = row["question"]
        baseline = [d["id"] for d in build_context(search,q)]
        assert baseline == row.get("retrieved",baseline)
        checks = []
        def allow(part, doc):
            result = gate.check(part,doc,search.sparse.bm25.idf,"qwen3:1.7b")
            if result.get("reason") == "unavailable":
                raise RuntimeError("Verifier failed, not counted as a rejection")
            checks.append(dict(doc=doc["id"],**result))
            return result["accepted"]
        start = perf_counter()
        found = [d["id"] for d in build_context(search,q,allow=allow)]
        ms = round((perf_counter()-start)*1000,2)
        assert not found or found == baseline
        decisions.append(dict(row, baseline=baseline, retrieved=found, checks=checks, ms=ms))
    return decisions


def summary(rows):
    result = {}
    for version in ("baseline","retrieved"):
        inside = [r for r in rows if r["doc"]!="-"]
        outside = [r for r in rows if r["doc"]=="-"]
        result[version] = dict(supported=len(inside),unsupported=len(outside),
                               rejected=sum(not r[version] for r in outside),
                               false_rejections=sum(not r[version] for r in inside),
                               calls=sum(bool(r[version]) for r in rows))
    result["verifier_calls"] = sum(c["verified"] for r in rows for c in r["checks"])
    result["median_retrieval_ms"] = median(r["ms"] for r in rows if r["baseline"])
    return result


def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    test = read(OUT/"current_split.json")
    assert test["sha256"] == manifest()
    extra = read(OUT/"additional"/"split.json")["current"]
    fresh = [dict(doc=k,question=q) for k,q in (line.split("\t") for line in
             (DATA/"semantic-check.tsv").read_text(encoding="utf8").splitlines())]
    splits = {"test":test["rows"],"extra":extra,"fresh":fresh}
    splits["blind"] = [dict(doc=k,question=q) for k,q in (line.split("\t") for line in
             (DATA/"semantic-blind.tsv").read_text(encoding="utf8").splitlines())]
    assert len({normalize(r["question"]) for batch in splits.values() for r in batch}) == 110
    search = Search(load())
    gate = Answerability()
    report = {}
    for name, batch in splits.items():
        rows = compare(search,gate,batch)
        write(RESULTS/("final_"+name+".json"), rows)
        stats = summary(rows)
        stats["passed"] = {}
        if name in ("test","extra"):
            folder = OUT if name=="test" else OUT/"additional"
            origins = read(OUT/"split.json")["rows"] if name=="test" else batch
            for model in MODELS if name=="test" else ["qwen3:1.7b"]:
                run = read(folder/(model.replace(":","-")+".json"))
                stats["passed"][model] = [assess(part,origins,run,replay=True)["metrics"]["passed"]
                                           for part in (batch,rows)]
        report[name] = stats
        write(RESULTS/"final_summary.json",report)
        print(name,stats,flush=True)


if __name__=="__main__":
    main()
