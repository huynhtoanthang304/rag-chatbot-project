"""Audit both labels separately and together. Unlabeled coverage is diagnostic only."""
from statistics import median
from evaluation.judge_benchmark import CASES, EXTRA, RESULTS
from evaluation.policy_report import read, write
from evaluation.judge_checks import audit
from ingestion.loaders.export import load
from llm.evidence import candidates


def metrics(rows, key):
    scores = {}
    for label in ("grounded","relevant"):
        scores[label] = sum(r[key][label] == r["expected"][label] for r in rows)
    scores["both"] = sum(r[key] == r["expected"] for r in rows)
    scores["false_pass"] = sum(all(r[key].values()) and not all(r["expected"].values()) for r in rows)
    scores["false_fail"] = sum(not all(r[key].values()) and all(r["expected"].values()) for r in rows)
    scores["median_ms"] = median(r[key+"_ms"] for r in rows)
    return scores


def main():
    run = read(RESULTS/"judge.json")
    rows = run["records"]
    docs = load()["helpArticles"]
    for row,(key,q,a,g,r) in zip(rows,CASES+EXTRA,strict=True):
        assert (key,q,a) == (row["source"],row["question"],row["answer"])
        assert row["expected"] == dict(grounded=g,relevant=r)
        assert row["audit"] == audit(q,a,candidates(docs[key]["content"]),row["audit"]["raw"])
    summary = {}
    for name, batch in (("prior",rows[:len(CASES)]),("extra",rows[len(CASES):]),("all",rows)):
        summary[name] = dict(count=len(batch),old=metrics(batch,"old"),new=metrics(batch,"new"),
                             flagged=sum(r["audit"]["needs_review"] for r in batch))
    write(RESULTS/"judge_summary.json",summary)
    write(RESULTS/"review_queue.json",[
        dict(id=i, question=r["question"], answer=r["answer"], source=r["source"],
             audit=r["audit"], human_verdict=None, notes="")
        for i,r in enumerate(rows,1) if r["audit"]["needs_review"] or r["new"]!=r["expected"]])
    print(summary)


if __name__ == "__main__":
    main()
