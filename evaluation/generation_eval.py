"""End-to-end smoke evaluation, including abstentions, evidence and review records."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from math import ceil
from statistics import mean

from core.workflow import build_graph
from ingestion.loaders.export import load
from retrieval.hybrid_retriever import Search
from .llm_judge import detailed_judge

CASES = [
    ("Phí chuyển tiền liên ngân hàng là bao nhiêu?", ["transfer-fee"], ["2.000", "6"]),
    ("Hạn mức chuyển tiền mỗi ngày là bao nhiêu?", ["transfer-limit"], ["30 triệu"]),
    ("Thanh toán thất bại thì bao lâu được hoàn tiền?", ["refund"], ["1 đến 3 ngày làm việc"]),
    ("Mã QR động theo đơn có hiệu lực bao lâu?", ["qr#dynamic"], ["5 phút"]),
    ("Phí và hạn mức chuyển tiền?", ["transfer-fee", "transfer-limit"], ["2.000", "30 triệu"]),
    ("Tỷ giá USD hôm nay?", [], []),
    ("Tháng này tôi đã chi bao nhiêu?", [], []),
]


def run(search, model="", reviewer=""):
    graph = build_graph(search, model)
    records = []
    refs = {d["id"]: d["text"] for d in search.docs}
    for question, gold, facts in CASES:
        start = perf_counter()
        result = graph.invoke({"question": question})["result"]
        elapsed = round((perf_counter() - start)*1000, 2)
        sources = result["sources"]
        texts = [s["text"] for s in sources]
        ok = (set(gold) == {s["id"] for s in sources}
              and all(f in result["answer"] for f in facts)
              and (result["engine"] == "abstain") == (not gold))
        audit = detailed_judge(question, result["answer"], texts, reviewer) if reviewer and texts else None
        verdict = audit["verdict"] if audit else None
        records.append(dict(question=question, answer=result["answer"], retrieved_contexts=texts,
                            reference_contexts=[refs[k] for k in gold], expected=gold,
                            predicted=[s["id"] for s in sources], checks_passed=ok,
                            engine=result["engine"], fallback=result.get("fallback"), ms=elapsed,
                            judge=verdict, audit=audit, human_verdict=None, human_notes=""))
    timings = sorted(r["ms"] for r in records)
    return {"model": model or None, "judge_model": reviewer or None,
            "checks_passed": sum(r["checks_passed"] for r in records),
            "fallbacks": sum(bool(r["fallback"]) for r in records),
            "judged": sum(r["judge"] is not None for r in records),
            "p95_ms": timings[ceil(.95*len(records))-1], "mean_ms": round(mean(timings), 2),
            "records": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="")
    parser.add_argument("--judge", default="")
    parser.add_argument("--output", type=Path, default=Path("experiments/generation.json"))
    args = parser.parse_args()
    report = run(Search(load()), args.model, args.judge)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print({k:v for k,v in report.items() if k!="records"})
