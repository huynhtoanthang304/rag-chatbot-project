from contextlib import asynccontextmanager
import os
import asyncio
import json
import logging
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from config.settings import ROOT
from ingestion.loaders.export import load
from retrieval.hybrid_retriever import Search
from core.inference import Inference
from core.telemetry import Store, observe, progress
from api.monitoring import router


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=500)
    previous_source: str | None = Field(default=None, max_length=100)


@asynccontextmanager
async def lifespan(app):
    idx = load()
    search = Search(idx, os.getenv("FINMATE_SEARCH", "bm25"))
    model = os.getenv("FINMATE_MODEL", "").strip()
    gate = None
    if os.getenv("FINMATE_SEMANTIC", "0") == "1":
        from retrieval.answerability import Answerability
        gate = Answerability(search.cross)
    verifier = os.getenv("FINMATE_VERIFIER","qwen3:1.7b")
    options = dict(optimized=os.getenv("FINMATE_OPTIMIZE","1")=="1",
                   size=int(os.getenv("FINMATE_CACHE_SIZE","256")),
                   ttl=int(os.getenv("FINMATE_CACHE_TTL","300")),
                   concurrency=int(os.getenv("FINMATE_CONCURRENCY","2")))
    app.state.runtime = Inference(search, model, gate=gate, verifier=verifier, **options)
    app.state.store = Store(os.getenv("FINMATE_TRACE_DB",ROOT/"data"/"processed"/"monitor.sqlite3"),
                            int(os.getenv("FINMATE_TRACE_LIMIT","5000")))
    app.state.operator_key = os.getenv("FINMATE_MONITOR_KEY","").strip()
    app.state.capture = bool(app.state.operator_key) and os.getenv("FINMATE_CAPTURE_TEXT")=="1"
    app.state.info = {"search": search.mode, "sections": len(search.docs),
                      "configured_model": model or None, "synthetic": True, "inference":options,
                      "semantic": bool(gate), "verifier": verifier if gate else None,
                      "answer_mode": os.getenv("FINMATE_ANSWER_MODE", "generate") if model else "extractive"}
    try:
        yield
    finally:
        await app.state.runtime.close()
        if search.dense:
            search.dense.db.close()


app = FastAPI(title="RAG Chatbot", version="0.4.0", lifespan=lifespan)
app.include_router(router)


@app.get("/")
def home():
    return FileResponse(ROOT / "frontend/index.html")


@app.get("/health")
def health(request: Request):
    return request.app.state.info


async def answer(body: Question, request: Request):
    start = perf_counter()
    app_state = request.app.state
    result,trace = await observe(app_state.runtime,body.model_dump(),app_state.store,
                                 capture=app_state.capture)
    return {**result, "request_id":trace["id"], "stages_ms":trace["stages"],
            "elapsed_ms":round((perf_counter()-start)*1000)}


@app.post("/api/chat")
async def chat(body: Question, request: Request):
    try:
        return await answer(body,request)
    except Exception as exc:
        logging.getLogger("rag.api").error("chat failure %s",type(exc).__name__)
        return JSONResponse({"detail":"Chat service temporarily unavailable"},status_code=503)


@app.post("/api/chat/stream",response_class=StreamingResponse)
async def stream(body: Question,request: Request):
    """Stream actual progress, then verified text. Never forward unchecked model tokens."""
    def event(kind, payload):
        return "event: "+kind+"\ndata: "+json.dumps(payload,ensure_ascii=False)+"\n\n"

    async def events():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        async def produce():
            token = progress.set(lambda s:loop.call_soon_threadsafe(queue.put_nowait,s))
            try:
                return await answer(body,request)
            finally:
                progress.reset(token)
                loop.call_soon(queue.put_nowait,None)
        task = asyncio.create_task(produce())
        try:
            yield event("stage","start")
            while True:
                try:
                    stage = await asyncio.wait_for(queue.get(),timeout=10)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if stage is None:
                    break
                yield event("stage",stage)
            result = await task
            for line in result["answer"].splitlines(keepends=True):
                yield event("text",line)
            yield event("result",result)
        except Exception as exc:
            logging.getLogger("rag.api").error("stream failure %s",type(exc).__name__)
            yield event("error","Chat service temporarily unavailable")
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task,return_exceptions=True)
    return StreamingResponse(events(),media_type="text/event-stream",
                             headers={"Cache-Control":"no-store","X-Accel-Buffering":"no"})
