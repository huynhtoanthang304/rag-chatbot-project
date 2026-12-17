"""Aggregate the intermediate (compact) run. Use policy_report for deployed answers."""
import csv
import json
import math
import random
from itertools import combinations
from statistics import mean, median

from evaluation.heldout import OUT, manifest
from llm.evidence import candidates

MODELS = ["llama3.2:1b", "qwen3:1.7b", "qwen3:4b"]


def score(reference, text):
    """Set F1 gives partial credit for each expected sentence, penalizes extraneous text."""
    expected = set(reference)
    actual = set(candidates(text))
    assert expected
    hits = len(expected & actual)
    return dict(full=int(expected <= actual), exact=int(expected == actual),
                f1=2*hits/(len(expected)+len(actual)), recall=hits/len(expected),
                precision=hits/len(actual) if actual else 0.)


def stats(run, rows):
    records = {(r["id"], r["kind"]): r for r in run["records"]}
    assert len(records) == len(run["records"])
    live = [r for r in run["records"] if r["kind"] == "live"]
    correct = 0
    scored = []
    for r in rows:
        id_ = r["id"]
        primary = records.get((id_, "live"))
        assert bool(primary) == bool(r["retrieved"])
        if r["doc"] == "-":
            correct += not primary
            continue
        matched = r["retrieved"] == [r["doc"]]
        oracle = primary if matched else records[(id_, "oracle")]
        row = dict(id=id_, doc=r["doc"], question=r["question"], matched=matched)
        for field in ["raw", "final"]:
            row.update({field+"_"+k:v for k,v in score(r["reference"],oracle[field]).items()})
        row["adjusted"] = set(candidates(oracle["raw"])) != set(candidates(oracle["final"]))
        row["live_full"] = bool(matched and row["final_full"])
        correct += row["live_full"]
        scored.append(row)
    live_s = [r["seconds"] for r in live]
    result = dict(model=run["model"],quant=run["provider"]["details"]["quantization_level"],
                  n=len(scored),n_live=len(live),live_ok=correct,
                  load_s=run["load_s"],p50_s=median(live_s),
                  p95_s=sorted(live_s)[math.ceil(.95*len(live))-1],
                  cpu_s_per_call=mean(r["cpu_seconds"] for r in live),
                  mean_cores=sum(r["cpu_seconds"] for r in live)/sum(live_s),
                  tokens_s=sum(r["generated"] for r in live)/sum(r["decode_s"] for r in live),
                  peak_rss_gib=run["peak_rss"]/2**30, vram_gib=run["provider"]["size_vram"]/2**30)
    for k in ("raw_full","raw_exact","final_full","final_exact","adjusted","live_full"):
        result[k] = sum(r[k] for r in scored)
    for k in ("raw_f1","raw_recall","raw_precision","final_f1","final_recall","final_precision"):
        result[k] = mean(r[k] for r in scored)
    return {k:round(v,4) if isinstance(v,float) else v for k,v in result.items()},scored


def paired(a,b):
    """Resample whole sections, since the two questions in a section are related."""
    rng=random.Random(42)
    diffs={}
    for x,y in zip(a,b,strict=True):
        assert x["id"]==y["id"]
        diffs.setdefault(x["doc"],[]).append(x["raw_f1"]-y["raw_f1"])
    clusters=[mean(v) for v in diffs.values()]
    draws=sorted(mean(rng.choices(clusters,k=len(clusters))) for _ in range(5000))
    return [round(x,4) for x in (mean(clusters),draws[125],draws[4874])]


def main():
    split=json.loads((OUT/"split.json").read_text(encoding="utf8"))
    assert split["sha256"]==manifest()
    results,questions={},{}
    for model in MODELS:
        file=OUT/(model.replace(":","-")+".json")
        run=json.loads(file.read_text(encoding="utf8"))
        assert run["model"]==model
        results[model],questions[model]=stats(run,split["rows"])
        print(results[model])
    intervals={f"{a} minus {b}":paired(questions[a],questions[b]) for a,b in combinations(MODELS,2)}
    (OUT/"summary.json").write_text(json.dumps(dict(metrics=results,paired_raw_f1_delta_ci95=intervals),
                                             indent=2), encoding="utf8")
    with (OUT/"scores.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f, fieldnames=["model",*questions[MODELS[0]][0]])
        writer.writeheader()
        for model,rows in questions.items():
            for r in rows:
                writer.writerow(dict(model=model,**r))


if __name__ == "__main__":
    main()
