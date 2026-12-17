"""Sequential, warmed provider timings. Only use a dedicated local Ollama instance."""
import json
import os
import time
import threading
from pathlib import Path
import httpx
import psutil

from evaluation.heldout import OUT, manifest
from llm.evidence import selection_payload, selected_text, complete_selection, candidates
from ingestion.loaders.export import load
from retrieval.hybrid_retriever import Search

MODELS = ["llama3.2:1b","qwen3:1.7b","qwen3:4b"]
PORT = os.getenv("FINMATE_OLLAMA_PORT","11436")


def process_for_server():
    return psutil.Process(next(c.pid for c in psutil.net_connections("tcp")
                              if c.status=="LISTEN" and c.laddr.port==int(PORT)))


class Monitor:
    def __init__(self, server):
        self.procs = [server]+server.children(recursive=True)
        self.peak = 0
        self.done = threading.Event()
        self.worker = threading.Thread(target=self.monitor, daemon=True)

    def sample(self):
        rss = cpu = 0
        for p in self.procs:
            try:
                rss += p.memory_info().rss
                t = p.cpu_times()
                cpu += t.user+t.system
            except psutil.NoSuchProcess:
                continue
        self.peak = max(self.peak, rss)
        return cpu

    def monitor(self):
        while not self.done.wait(.1):
            self.sample()


def run(client,server,model,rows,docs,output_dir=OUT):
    def post(path,body):
        res = client.post("/api/"+path,json=body)
        res.raise_for_status()
        return res.json()

    def active():
        return client.get("/api/ps").raise_for_status().json()["models"]

    for m in active():
        if m["name"] not in MODELS:
            raise RuntimeError("Other model active")
        post("generate",dict(model=m["name"],stream=False,keep_alive=0))
    for _ in range(60):
        if not active():
            break
        time.sleep(.5)
    start = time.perf_counter()
    post("generate",dict(model=model,stream=False,keep_alive="10m"))
    load_s = time.perf_counter()-start
    post("chat",selection_payload("Thời hạn là bao lâu?", "Thời hạn là 10 ngày. Có thể gia hạn.",model))
    live = active()
    assert len(live)==1 and live[0]["name"]==model,live
    output=output_dir/(model.replace(":","-")+".json")
    rec = dict(model=model,load_s=load_s,provider=live[0],physical_ram=psutil.virtual_memory().total,
               logical_cores=psutil.cpu_count(),physical_cores=psutil.cpu_count(False),records=[])
    monitor=Monitor(server)
    monitor.worker.start()
    try:
        for r in rows:
            key=r["doc"]
            found=r["retrieved"]
            jobs=[]
            if found:
                jobs.append(("live","\n\n".join(docs[k] for k in found)))
            if key!="-" and found!=[key]:
                jobs.append(("oracle",r["context"]))
            for kind,source in jobs:
                payload=selection_payload(r["question"],source,model)
                cpu0=monitor.sample()
                t=time.perf_counter()
                data=post("chat",payload)
                elapsed=time.perf_counter()-t
                cpu=monitor.sample()-cpu0
                try:
                    raw=selected_text(source,json.loads(data["message"]["content"]))
                except ValueError:
                    raw=""
                final=complete_selection(r["question"],source,raw,preserve_context=False)
                rec["records"].append(dict(id=r["id"],kind=kind,seconds=elapsed,cpu_seconds=cpu,
                    generated=data["eval_count"],decode_s=data["eval_duration"]/1e9,
                    prompt_tokens=data.get("prompt_eval_count"),raw=raw,final=final))
            rec["peak_rss"]=monitor.peak
            output.write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding="utf8")
            if r["id"]%5==0:
                print(model,r["id"],round(time.perf_counter()-start),flush=True)
    finally:
        monitor.done.set()
        monitor.worker.join()
        post("generate",dict(model=model,stream=False,keep_alive=0))


if __name__=="__main__":
    import sys
    freeze=json.loads((OUT/"split.json").read_text(encoding="utf8"))
    assert freeze["sha256"]==manifest()
    docs={d["id"]:d["text"] for d in Search(load()).docs}
    server=process_for_server()
    with httpx.Client(base_url=f"http://127.0.0.1:{PORT}",trust_env=False,timeout=180) as client:
        for model in sys.argv[1:] or MODELS:
            assert model in MODELS
            run(client,server,model,freeze["rows"],docs)
