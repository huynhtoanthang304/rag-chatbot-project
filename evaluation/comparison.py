"""Compare generators and judges separately with the same fixed BM25 evidence."""
import argparse
import json
import os
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import httpx
from config.settings import ROOT
from evaluation.generation_eval import CASES
from evaluation.hallucination import supported
from ingestion.loaders.export import load
from retrieval.context_builder import build_context
from retrieval.hybrid_retriever import Search

OUT = ROOT / "experiments" / "comparison"
EXTRA = [
    ("Phí rút tiền về ngân hàng là bao nhiêu?", ["cashout"], ["1.000 đồng"]),
    ("Gửi lại OTP sau bao lâu?", ["otp"], ["60 giây"]),
    ("Mỗi lần nạp tiền tối thiểu bao nhiêu?", ["cashin"], ["10.000 đồng"]),
    ("Một ví liên kết được tối đa bao nhiêu ngân hàng?", ["bank-count"], ["3 tài khoản"]),
    ("Xét duyệt định danh mất bao lâu?", ["verify-time"], ["24 giờ"]),
]


def fixed_queries():
    search = Search(load())
    for q, ids, facts in CASES + EXTRA:
        docs = build_context(search, q)
        assert [d["id"] for d in docs] == ids, q
        if ids:
            yield q, "\n\n".join(d["text"] for d in docs), facts


def generate_rows(client, model, baseline, select=False):
    from llm.evidence import selection_payload, selected_text, complete_selection
    if baseline:
        from evaluation.baseline_prompt import request_payload
        check = supported
    else:
        from llm.prompt import request_payload
        from llm.generator import accept_answer as check
    for q, source, facts in fixed_queries():
        payload = (selection_payload if select else request_payload)(q, source, model)
        payload["think"] = False
        start = perf_counter()
        response = client.post("/api/chat", json=payload)
        response.raise_for_status()
        data = response.json()
        parsed = json.loads(data["message"]["content"])
        raw = selected_text(source, parsed) if select else parsed["answer"].strip()
        elapsed = round((perf_counter() - start)*1000)
        accepted = check(raw, source) if baseline else check(raw, source, q)
        final = raw if accepted else source
        if select:
            final = complete_selection(q, source, raw)
            accepted = raw.split() == final.split()
        yield dict(question=q, source=source, raw=raw, final=final, fallback=not accepted,
                   ms=elapsed, tokens=data["eval_count"], facts=facts,
                   raw_facts=all(f in raw for f in facts), final_facts=all(f in final for f in facts))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--judge", action="store_true")
    parser.add_argument("--select", action="store_true")
    args = parser.parse_args()
    if args.select and (args.baseline or args.judge):
        parser.error("Use --select alone")
    port = int(os.getenv("FINMATE_OLLAMA_PORT", "11434"))
    tag = args.model.replace(":", "-").replace("/", "-")
    name = ("judge-" if args.judge else "gen-") + tag + ("-old" if args.baseline else "-vi")
    if args.select:
        name = "select-" + tag
    OUT.mkdir(exist_ok=True, parents=True)
    rows = []
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False) as client:
        info = client.post("/api/show", json={"model": args.model})
        info.raise_for_status()
        client.post("/api/generate", json={"model": args.model, "stream": False}).raise_for_status()
        if args.judge:
            from evaluation.judge_cases import evaluate
            iterator = evaluate(args.model, args.baseline)
        else:
            iterator = generate_rows(client, args.model, args.baseline, args.select)
        for row in iterator:
            rows.append(row)
            print(name, len(rows), row["ms"], flush=True)
            report = dict(model=args.model, details=info.json()["details"], baseline=args.baseline,
                          median_ms=median(r["ms"] for r in rows), records=rows)
            keys = ("both_correct", "grounded_correct", "relevant_correct") if args.judge else (
                "raw_facts", "final_facts", "fallback")
            report["counts"] = {k: sum(r[k] for r in rows) for k in keys}
            (OUT / (name + ".json")).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(report["counts"])


if __name__ == "__main__":
    main()
