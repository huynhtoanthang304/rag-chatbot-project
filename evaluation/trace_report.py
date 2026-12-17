"""Explain changes in tail order statistics, matched by the stable question ID."""
import csv
import math
from evaluation.trace_benchmark import OUTPUT,OUT,read,write
from api.monitoring import percentiles


def total(row,field):
    return sum(call[field] for call in row["calls"])


def breakdown(r):
    stages = r["stages"]
    return dict(uid=r["uid"],wall_ms=r["wall_ms"],runtime_ms=r["ms"],
                write_and_return_ms=round(r["wall_ms"]-r["ms"],3),
                bm25=stages.get("bm25",0),semantic=stages.get("semantic",0),
                queue=stages.get("queue",0),verification=stages.get("verification",0),
                generation=stages.get("generation",0),calls=len(r["calls"]),
                **{f:round(total(r,f),3) for f in ("prompt","output","load","prefill","decode")})


def describe(group):
    times = [r["wall_ms"] for r in group]
    return dict(**percentiles(times),seconds=round(sum(times)/1000,2),
                avg_ms=round(sum(times)/len(times),2) if group else None)


def summarize(rows):
    tail = sorted(rows,key=lambda r:-r["wall_ms"])[:len(rows)-math.ceil(.95*len(rows))+1]
    end = sum(r["wall_ms"] for r in tail)
    share = {k:round(100*sum(breakdown(r)[k] for r in tail)/end,2)
             for k in ("verification","generation","prefill","decode","semantic","queue","write_and_return_ms")}
    return dict(**describe(rows),runtime=percentiles([r["ms"] for r in rows]),
                write_and_return=percentiles([round(r["wall_ms"]-r["ms"],3) for r in rows]),
                tail=[breakdown(r) for r in tail],tail_percent=share,
                counts={str(n):describe([r for r in rows if len(r["calls"])==n]) for n in (0,1,2)},
                tokens={k:sum(total(r,k) for r in rows) for k in ("prompt","output")},
                passed=sum(r.get("ok",False) for r in rows),fallback=sum(bool(r["fallback"]) for r in rows),
                cache_hits=sum(r["cache"]=="hit" for r in rows))


def main():
    runs = {name:[r for i in range(11) for r in read(OUT/f"{name}-{i:02}.json")]
            for name in ("old","new")}
    previous = {name:[r for i in range(11) for r in read(OUTPUT/f"{name}-{i:02}.json")["rows"]]
                for name in runs}
    ids = [r["uid"] for r in runs["old"]]
    assert len(set(ids))==len(ids)==110
    assert all([r["uid"] for r in rows]==ids for rows in [*runs.values(),*previous.values()])
    summary = {name:summarize(rows) for name,rows in runs.items()}
    summary["historical"] = {}
    for name,rows in previous.items():
        double = {r["uid"] for r in runs[name] if len(r["calls"])==2}
        slow = sorted(rows,key=lambda r:-r["ms"])[:6]
        summary["historical"][name] = dict(**percentiles([r["ms"] for r in rows]),
            tail_ids=[r["uid"] for r in slow],also_two_calls=sum(r["uid"] in double for r in slow))
    pairs = []
    for i,uid in enumerate(ids):
        old,new = runs["old"][i],runs["new"][i]
        hist = [previous[k][i] for k in ("old","new")]
        pairs.append(dict(uid=uid,prev_old=hist[0]["ms"],prev_new=hist[1]["ms"],
                          unchanged=len({x["signature"] for x in [old,new,*hist]})==1,
                          direct=new["direct"],old_ms=old["wall_ms"],new_ms=new["wall_ms"],
                          **{k:v for k,v in breakdown(new).items() if k not in ("uid","wall_ms")}))
    summary["answer_changes"] = [p["uid"] for p in pairs if not p["unchanged"]]
    # Replace only deterministic routes. Keep actual old latency on every other request.
    for label,old,new in (("prior","prev_old","prev_new"),("rerun","old_ms","new_ms")):
        summary[label+"_direct_only"] = percentiles([p[new] if p["direct"] else p[old] for p in pairs])
    with (OUT/"paired.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(pairs[0]))
        writer.writeheader()
        writer.writerows(pairs)
    write(OUT/"summary.json",summary)
    for key,value in summary.items():
        print(key,{k:v for k,v in value.items() if k!="tail"} if isinstance(value,dict) else value)


if __name__=="__main__":
    main()
