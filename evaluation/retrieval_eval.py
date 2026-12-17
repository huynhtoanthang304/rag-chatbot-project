"""Offline retrieval development set. One relevant document per supported query."""
import argparse
import json
from math import ceil
from time import perf_counter
from pathlib import Path

from config.settings import DATA
from ingestion.loaders.export import load
from retrieval.hybrid_retriever import Search


def benchmark(search, expanded=False):
    sets = {"faq": ["eval.tsv"], "long": ["eval-long.tsv"], "all": ["eval.tsv", "eval-long.tsv"]}
    rows = [line.split("\t") for name in sets[search.corpus]
            for line in (DATA / name).read_text(encoding="utf-8").splitlines()]
    if expanded:
        if search.corpus != "all":
            raise ValueError("Use --corpus all for the 150-question development split")
        rows.extend(line.split("\t") for line in (DATA / "dev-extra.tsv").read_text(encoding="utf-8").splitlines())
    assert {gold for gold, _ in rows} - {"-"} <= {doc["id"] for doc in search.docs}
    positions, times, errors = {}, [], []
    unsupported = rejected = correct = 0
    for gold, query in rows:
        start = perf_counter()
        ranks = search.rankings(query)
        times.append(1000 * (perf_counter() - start))
        doc = search.lookup(query, ranks)
        predicted = doc["id"] if doc else "-"
        if gold == "-":
            unsupported += 1
            rejected += predicted == "-"
        else:
            correct += predicted == gold
            for name, ranking in ranks.items():
                ids = [search.docs[i]["id"] for i in ranking]
                positions.setdefault(name, []).append(ids.index(gold) + 1 if gold in ids else 0)
        if predicted != gold:
            errors.append({"query": query, "expected": gold, "predicted": predicted})
    metrics = {}
    for name, ranks in positions.items():
        metrics[name] = {
            "recall@1": round(ranks.count(1) / len(ranks), 4),
            "recall@5": round(sum(0 < r <= 5 for r in ranks) / len(ranks), 4),
            "mrr@10": round(sum(1 / r for r in ranks if 0 < r <= 10) / len(ranks), 4),
        }
    return {"corpus": search.corpus, "chunks": len(search.docs),
            "supported": len(rows) - unsupported, "unsupported": unsupported, "retrieval": metrics,
            "mode": search.mode, "correct_after_filter": correct, "correct_rejections": rejected,
            "retrieval_p95_ms": round(sorted(times)[ceil(.95 * len(times)) - 1], 2), "errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["hybrid", "bm25", "rerank", "cross"], default="bm25")
    parser.add_argument("--corpus", choices=["faq", "long", "all"], default="all")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expanded", action="store_true", help="Use all 150 development questions")
    args = parser.parse_args()
    report = json.dumps(benchmark(Search(load(), args.mode, args.corpus), args.expanded), ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(report)
