"""Re-score stored predictions without another model call."""
import json
from statistics import mean

from evaluation.comparison import OUT
from evaluation.judge_checks import review
from ingestion.loaders.export import load
from llm.evidence import complete_selection


def summarize():
    docs = load()["helpArticles"]
    report = {}
    for path in sorted(OUT.glob("*.json")):
        if path.stem == "summary":
            continue
        run = json.loads(path.read_text(encoding="utf8"))
        rows = run["records"]
        result = dict(n=len(rows), median_ms=run["median_ms"])
        if path.stem.startswith("judge-"):
            checked = [review(r["question"], r["answer"], [docs[r["source"]]["content"]],
                              r["predicted"]) for r in rows]
            result.update(run["counts"], with_checks=sum(c == r["expected"] for c,r in zip(checked,rows)),
                          invalid=checked.count(None))
        elif path.stem.startswith("select-"):
            rendered = [complete_selection(r["question"],r["source"],r["raw"]) for r in rows]
            result.update(raw_facts=run["counts"]["raw_facts"],
                          adjusted=sum(t.split()!=r["raw"].split() for t,r in zip(rendered,rows)),
                          final_facts=sum(all(f in t for f in r["facts"]) for t,r in zip(rendered,rows)),
                          mean_chars=round(mean(map(len,rendered)),1))
        else:
            result.update(run["counts"])
        report[path.stem] = result
    (OUT / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report


if __name__ == "__main__":
    for key,value in summarize().items():
        print(key,value)
