"""Measure immediate repeats through FastAPI, including validation and serialization."""
import os
from time import perf_counter
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from evaluation.inference_benchmark import OUTPUT, MODEL, dataset, signature, write, summarize


def main():
    OUTPUT.mkdir(exist_ok=True,parents=True)
    rows = dataset()
    selected = [rows[i] for i in (0,1,50,51)]
    results = {}
    signatures = {}
    with patch.dict(os.environ, FINMATE_MODEL=MODEL, FINMATE_ANSWER_MODE="evidence",
                    FINMATE_SEARCH="bm25",FINMATE_SEMANTIC="1", FINMATE_OPTIMIZE="1",
                    FINMATE_CACHE_SIZE="256", FINMATE_CACHE_TTL="300"), TestClient(app) as client:
        for phase,questions in [("fill",selected),("hot",selected*10)]:
            measured = []
            start = perf_counter()
            for row in questions:
                t = perf_counter()
                res = client.post("/api/chat",json={"question":row["question"]})
                ms = (perf_counter()-t)*1000
                res.raise_for_status()
                data = res.json()
                assert data["engine"]==MODEL and not data.get("fallback")
                assert data["cache"] == ("hit" if phase=="hot" else "miss")
                assert signatures.setdefault(row["uid"],signature(data)) == signature(data)
                measured.append(dict(uid=row["uid"],ms=round(ms,4),cache=data["cache"],
                                     fallback=None,direct=False,signature=signature(data)))
            elapsed = perf_counter()-start
            stats = summarize(measured,elapsed,0,0,{})
            for k in ("cpu_s","peak_gib"):
                del stats[k]
            results[phase] = dict(stats=stats,rows=measured)
            print(phase,stats,flush=True)
    write(OUTPUT/"api_cache.json",results)


if __name__=="__main__":
    main()
