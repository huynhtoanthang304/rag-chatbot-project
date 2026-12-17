"""Compare the pre-optimization graph with the optimized runtime on local Ollama."""
import asyncio
import hashlib
import json
import math
import os
import threading
from collections import Counter
from statistics import median
from time import perf_counter
from unittest.mock import patch

import httpx
import psutil

from core.inference import Inference
from evaluation.model_benchmark import Monitor, process_for_server
from evaluation.policy_report import read, write
from evaluation.semantic_dev import RESULTS, Answerability, Search, load
from llm.evidence import candidates

OUTPUT = RESULTS.parent/"inference"
MODEL = "qwen3:1.7b"
SPLITS = ("test","extra","fresh","blind")


def dataset():
    return [dict(r,uid=f"{name}-{i}") for name in SPLITS
            for i,r in enumerate(read(RESULTS/f"final_{name}.json"),1)]


def signature(result):
    content = [result["answer"],[s["id"] for s in result["sources"]]]
    return hashlib.sha256(json.dumps(content,ensure_ascii=False).encode()).hexdigest()


def summarize(rows,elapsed,cpu,peak,usage):
    times = sorted(r["ms"] for r in rows)
    return dict(n=len(rows),seconds=round(elapsed,3),p50_ms=median(times),
                p95_ms=times[math.ceil(.95*len(times))-1],qps=round(len(rows)/elapsed,3),
                cache=dict(Counter(r["cache"] for r in rows)),direct=sum(r["direct"] for r in rows),
                fallback=sum(bool(r["fallback"]) for r in rows),cpu_s=round(cpu,3),
                peak_gib=round(peak/2**30,3),**usage)


async def measure(runtime,server,items,batch_size):
    original = httpx.post
    usage = Counter(generation=0,verification=0,prompt_tokens=0,output_tokens=0)
    lock = threading.Lock()
    def counted(url,**kw):
        schema = kw["json"]["format"]["properties"]
        res = original(url,**kw)
        data = res.json()
        with lock:
            usage["verification" if "id" in schema else "generation"] += 1
            usage["prompt_tokens"] += data.get("prompt_eval_count",0)
            usage["output_tokens"] += data.get("eval_count",0)
        return res

    async def ask(row):
        start = perf_counter()
        answer = await runtime.ask({"question":row["question"],"previous_source":None})
        ms = round(1000*(perf_counter()-start),3)
        ids = [d["id"] for d in answer["sources"]]
        ok = None
        if row.get("reference") is not None:
            ok = (not ids if row["doc"]=="-" else
                  ids == [row["doc"]] and set(row["reference"]) <= set(candidates(answer["answer"])))
        return dict(uid=row["uid"],ms=ms,engine=answer["engine"],direct=answer.get("direct",False),
                    cache=answer["cache"],fallback=answer.get("fallback"),sources=ids,
                    answer=answer["answer"],signature=signature(answer),ok=ok)

    monitor = Monitor(server)
    monitor.procs.append(psutil.Process())
    monitor.worker.start()
    rows = []
    try:
        with patch.object(httpx,"post",counted):
            before = monitor.sample()
            start = perf_counter()
            for i in range(0,len(items),batch_size):
                rows.extend(await asyncio.gather(*(ask(r) for r in items[i:i+batch_size])))
            elapsed = perf_counter()-start
            cpu = monitor.sample()-before
    finally:
        monitor.done.set()
        monitor.worker.join()
    return dict(stats=summarize(rows,elapsed,cpu,monitor.peak,usage),rows=rows)


async def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    os.environ["FINMATE_ANSWER_MODE"] = "evidence"
    server = process_for_server()
    gate = Answerability()
    search = Search(load())
    base = f"http://127.0.0.1:{os.environ['FINMATE_OLLAMA_PORT']}"
    def create(enabled):
        return Inference(search,MODEL,gate=gate,optimized=enabled)
    items = dataset()
    assert len(items)==110 and len({r["question"] for r in items})==110
    warm = await create(False).ask({"question":"Hạn mức chuyển tiền mỗi ngày là bao nhiêu?"})
    assert warm["engine"] == MODEL, warm.get("fallback")
    info = httpx.get(base+"/api/ps",trust_env=False).json()["models"]
    assert len(info)==1 and info[0]["name"]==MODEL
    write(OUTPUT/"provider.json",info[0])
    systems = [create(False),create(True)]
    # Alternate first system by block. The two caches remain separate throughout.
    for block in range(11):
        chunk = items[10*block:10*(block+1)]
        for j in (block%2,1-block%2):
            name = ("old","new")[j]
            report = await measure(systems[j],server,chunk,1)
            write(OUTPUT/f"{name}-{block:02}.json",report)
            print(name,block,report["stats"]["seconds"],report["stats"]["fallback"],flush=True)
    # Identical repeated traffic, including simultaneous duplicates and different questions.
    burst = [items[i] for i in (0,0,1,1,50,51,50,51)]
    for j,name in enumerate(("old","new")):
        for label,runtime,requests in (("burst",create(bool(j)),burst),
                                       ("repeat",systems[j],burst)):
            report = await measure(runtime,server,requests,4)
            write(OUTPUT/f"{name}-{label}.json",report)
            print(name,label,report["stats"],flush=True)
    write(OUTPUT/"warm.json",await measure(systems[1],server,items,1))
    for runtime in systems:
        await runtime.close()


if __name__=="__main__":
    asyncio.run(main())
