"""Paired runs with tracing on both routing policies and actual Ollama inference."""
import asyncio
import os
import tempfile
from time import perf_counter
from pathlib import Path

import httpx
from core.telemetry import Store, observe
from evaluation.inference_benchmark import (
    MODEL, OUTPUT, dataset, signature, read, write, Answerability, Search, load,
    Inference, candidates,
)

OUT = OUTPUT.parent/"monitoring"


async def run(store):
    OUT.mkdir(exist_ok=True,parents=True)
    os.environ["FINMATE_ANSWER_MODE"] = "evidence"
    gate = Answerability()
    search = Search(load())
    def system(enabled):
        return Inference(search,MODEL,gate=gate,optimized=enabled)
    base = "http://127.0.0.1:"+os.environ["FINMATE_OLLAMA_PORT"]
    httpx.post(base+"/api/generate",json=dict(model=MODEL,stream=False,keep_alive="15m"),
               timeout=240,trust_env=False).raise_for_status()
    warm = await system(False).ask({"question":"Hạn mức chuyển tiền mỗi ngày là bao nhiêu?"})
    assert warm["engine"]==MODEL,warm.get("fallback") or warm["engine"]
    models = httpx.get(base+"/api/ps",trust_env=False).json()["models"]
    assert len(models)==1 and models[0]["digest"]==read(OUTPUT/"provider.json")["digest"]
    write(OUT/"provider.json",models[0])
    systems = {"old":system(False),"new":system(True)}
    items = dataset()
    assert len(items)==110
    for i in range(11):
        # Reverse the previous run's ordering to balance warm-up effects.
        for key in (("new","old") if i%2==0 else ("old","new")):
            reports = []
            for r in items[i*10:i*10+10]:
                start = perf_counter()
                answer,t = await observe(systems[key],dict(question=r["question"],previous_source=None),store)
                t["wall_ms"] = round(1000*(perf_counter()-start),3)
                t.update(uid=r["uid"],signature=signature(answer))
                if r.get("reference") is not None:
                    t["ok"] = (not t["sources"] if r["doc"]=="-" else
                               t["sources"]==[r["doc"]] and set(r["reference"])<=set(candidates(answer["answer"])))
                if answer["engine"]==MODEL and not t["calls"]:
                    raise RuntimeError("Missing provider trace")
                reports.append(t)
            write(OUT/f"{key}-{i:02}.json",reports)
            print(i,key,round(sum(r["wall_ms"] for r in reports)/1000,2),
                  sum(bool(r["fallback"]) for r in reports),flush=True)
    assert len(store.recent(300))==220


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(run(Store(Path(folder)/"traces.sqlite3")))
