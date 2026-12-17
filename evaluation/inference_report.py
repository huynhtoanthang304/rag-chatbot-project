"""Combine sequential blocks without averaging latency percentiles."""
from statistics import median
from evaluation.inference_benchmark import OUTPUT, dataset, summarize, read, write


def combined(name):
    parts = [read(OUTPUT/f"{name}-{i:02}.json") for i in range(11)]
    rows = [r for part in parts for r in part["rows"]]
    assert [r["uid"] for r in rows] == [r["uid"] for r in dataset()]
    stats = [p["stats"] for p in parts]
    usage = {key:sum(s[key] for s in stats) for key in
             ("generation","verification","prompt_tokens","output_tokens")}
    total = summarize(rows,sum(s["seconds"] for s in stats),sum(s["cpu_s"] for s in stats),
                      max(s["peak_gib"] for s in stats)*2**30,usage)
    total["passed"] = {part:sum(r["ok"] for r in rows if r["uid"].startswith(part+"-"))
                       for part in ("test","extra")}
    total["rejected"] = sum(not r["sources"] and q["doc"]=="-"
                            for q,r in zip(dataset(),rows,strict=True))
    total["false_rejections"] = sum(not r["sources"] and q["doc"]!="-"
                                    for q,r in zip(dataset(),rows,strict=True))
    return dict(rows=rows,stats=total)


def main():
    cold = {name:combined(name) for name in ("old","new")}
    report = {"cold":{n:t["stats"] for n,t in cold.items()}}
    old = {r["uid"]:r for r in cold["old"]["rows"]}
    for scenario in ("burst","repeat"):
        report[scenario] = {}
        for name in ("old","new"):
            data = read(OUTPUT/f"{name}-{scenario}.json")
            data["stats"]["changed"] = sum(r["signature"]!=old[r["uid"]]["signature"]
                                           for r in data["rows"])
            report[scenario][name] = data["stats"]
    warm = read(OUTPUT/"warm.json")
    new = {r["uid"]:r for r in cold["new"]["rows"]}
    assert len(warm["rows"]) == len(new)
    report["warm"] = warm["stats"]
    report["warm"]["changed"] = sum(r["signature"]!=new[r["uid"]]["signature"] for r in warm["rows"])
    report["changes"] = [k for k in old if old[k]["signature"]!=new[k]["signature"]]
    report["direct_changes"] = [k for k in report["changes"] if new[k]["direct"]]
    report["subgroups"] = {}
    for group,condition in {
        "answered":lambda r:bool(r["sources"]),
        "direct":lambda r:r["direct"],
        "still_generated":lambda r:r["sources"] and not r["direct"],
        "abstained":lambda r:not r["sources"],
    }.items():
        ids = [k for k in new if condition(new[k])]
        if ids:
            report["subgroups"][group] = dict(n=len(ids),p50_ms=[
                round(median(rows[k]["ms"] for k in ids),3) for rows in (old,new)])
    write(OUTPUT/"summary.json",report)
    print(report)


if __name__=="__main__":
    main()
