"""Collect top-1 semantic scores on development queries before fixing thresholds."""
from time import perf_counter
from evaluation.heldout import DEV, DATA, ROOT, Search, load
from evaluation.policy_report import write
from retrieval.answerability import Answerability

RESULTS = ROOT/"experiments"/"semantic"


def collect():
    RESULTS.mkdir(parents=True, exist_ok=True)
    search = Search(load())
    gate = Answerability()
    rows = []
    for file in DEV:
        for line in (DATA/file).read_text(encoding="utf8").splitlines():
            gold, query = line.split("\t")
            ranks = search.rankings(query)
            doc = search.lookup(query, ranks)
            best = search.docs[ranks["bm25"][0]] if ranks["bm25"] else None
            start = perf_counter()
            score = gate.score(query, best) if best else None
            rows.append(dict(gold=gold, question=query, accepted=bool(doc),
                             top=best["id"] if best else None, score=score,
                             ms=round((perf_counter()-start)*1000,2)))
    write(RESULTS/"dev.json", rows)
    for ood in [True, False]:
        group = sorted((r["score"], r["question"]) for r in rows
                       if (r["gold"]=="-")==ood and r["score"] is not None)
        print(len(group), group[:17])


if __name__ == "__main__":
    collect()
