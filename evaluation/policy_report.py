"""Paired replay of deterministic policies over actual Ollama selections."""
import json
from statistics import mean, median
from math import ceil

from evaluation.heldout import BASE, OUT, DATA, load, Search, manifest, build_context
from evaluation.model_report import MODELS, paired, score
from llm.evidence import candidates, complete_selection


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def retrieve(rows, scope):
    search = Search(load(), scope=scope)
    return [dict(r, retrieved=[d["id"] for d in build_context(search, r["question"])])
            for r in rows]


def scope_metrics(rows):
    positives = [r for r in rows if r["doc"] != "-"]
    negatives = [r for r in rows if r["doc"] == "-"]
    return dict(rejected=sum(not r["retrieved"] for r in negatives),
                unsupported=len(negatives), supported=len(positives),
                false_rejections=sum(not r["retrieved"] for r in positives),
                matched=sum(r["retrieved"] == [r["doc"]] for r in positives))


def assess(rows, inference_rows, run, *, replay=False):
    records = {(t["id"], t["kind"]): t for t in run["records"]}
    assert len(records) == len(run["records"])
    details = []
    for r, origin in zip(rows, inference_rows, strict=True):
        assert r["id"] == origin["id"] and r["question"] == origin["question"]
        assert r["context"] == origin["context"] and r["reference"] == origin["reference"]
        assert not r["retrieved"] or r["retrieved"] == origin["retrieved"]
        idx = r["id"]
        assert bool(origin["retrieved"]) == ((idx, "live") in records)
        entry = dict(id=idx, question=r["question"], expected=r["doc"], retrieved=r["retrieved"])
        if r["doc"] == "-":
            entry.update(ok=not r["retrieved"])
        else:
            kind = "live" if origin["retrieved"] == [r["doc"]] else "oracle"
            prediction = records[idx, kind]
            answer = (complete_selection(r["question"], r["context"], prediction["raw"])
                      if replay else prediction["final"])
            quality = score(r["reference"], answer)
            matched = r["retrieved"] == [r["doc"]]
            entry.update(ok=bool(matched and quality["full"]), matched=matched,
                         correct_context_answer=answer, **quality)
        details.append(entry)
    oracle = [d for d in details if d["expected"] != "-"]
    summary = scope_metrics(rows)
    summary.update(total=len(rows), passed=sum(d["ok"] for d in details),
                   supported_passed=sum(d["ok"] for d in oracle),
                   exact=sum(d["exact"] for d in oracle),
                   mean_sentences=round(mean(len(candidates(d["correct_context_answer"])) for d in oracle), 3),
                   live_f1=round(mean(d["f1"] if d["matched"] else 0 for d in oracle), 4),
                   **{k:round(mean(d[k] for d in oracle), 4) for k in ("f1","recall","precision")})
    return dict(metrics=summary, details=details)


def main():
    baseline, measured = [read(folder/"split.json") for folder in (BASE, OUT)]
    assert baseline["sha256"] == measured["sha256"] == manifest()
    orig, v2 = baseline["rows"], measured["rows"]
    assert retrieve(orig, "baseline") == orig
    current = retrieve(v2, "current")
    write(OUT/"current_split.json", dict(sha256=manifest(), rows=current))
    report = {}
    for model in MODELS:
        file = model.replace(":", "-") + ".json"
        old, new = [read(folder/file) for folder in (BASE, OUT)]
        assert old["model"] == new["model"] == model
        assert old["provider"]["digest"] == new["provider"]["digest"]
        results = {"baseline": assess(orig, orig, old),
                   "compact": assess(v2, v2, new),
                   "current": assess(current, v2, new, replay=True)}
        report[model] = {k:v["metrics"] for k,v in results.items()}
        shared = {r["id"] for r in current if r["retrieved"]}
        def timing(run):
            calls = [t for t in run["records"] if t["kind"] == "live" and t["id"] in shared]
            times = sorted(t["seconds"] for t in calls)
            assert len(times) == len(shared)
            return dict(n=len(times), p50_s=round(median(times), 3),
                        p95_s=round(times[ceil(.95*len(times))-1], 3),
                        cpu_seconds=round(mean(t["cpu_seconds"] for t in calls), 3),
                        run_peak_gib=round(run["peak_rss"]/2**30, 3))
        def paired_rows(name):
            return [dict(id=r["id"], doc=r["expected"], raw_f1=r["f1"])
                    for r in results[name]["details"] if "f1" in r]
        report[model]["comparison"] = dict(
            baseline_timing=timing(old), new_timing=timing(new),
            final_f1_delta_ci95=paired(paired_rows("current"), paired_rows("baseline")))
        write(OUT/("comparison-" + file), results)
        print(model, report[model])
    write(OUT/"comparison.json", report)


if __name__ == "__main__":
    main()
