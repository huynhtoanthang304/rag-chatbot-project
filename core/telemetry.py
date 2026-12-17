"""Per-request spans propagate into asyncio.to_thread and LangGraph workers."""
import asyncio
import json
import logging
import sqlite3
import time
import uuid
from contextlib import contextmanager, closing
from contextvars import ContextVar
from pathlib import Path

log = logging.getLogger("rag.trace")
current = ContextVar("rag_trace", default=None)
progress = ContextVar("rag_progress",default=None)


def annotate(**fields):
    trace = current.get()
    if trace is not None:
        trace.update(fields)


@contextmanager
def span(name):
    listener = progress.get()
    if listener is not None:
        listener(name)
    trace = current.get()
    if trace is None:
        yield
        return
    start = time.perf_counter()
    try:
        yield
    finally:
        spans = trace["stages"]
        spans[name] = round(spans.get(name,0) + (time.perf_counter()-start)*1000,3)


def provider(stage, data):
    trace = current.get()
    if trace is not None:
        item = dict(stage=stage, prompt=data.get("prompt_eval_count") or 0,
                    output=data.get("eval_count") or 0)
        for name, field in (("load","load_duration"),("prefill","prompt_eval_duration"),
                            ("decode","eval_duration"),("total","total_duration")):
            item[name] = round((data.get(field) or 0)/1e6,3)
        trace["calls"].append(item)


class Store:
    def __init__(self,path,limit=5000):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.limit = max(1,limit)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS traces (
                seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, payload TEXT NOT NULL,
                vote INTEGER, reviewed TEXT, note TEXT)""")

    def append(self,trace):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO traces(id,payload) VALUES (?,?)",
                       (trace["id"],json.dumps(trace,ensure_ascii=False)))
            db.execute("DELETE FROM traces WHERE seq <= (SELECT MAX(seq) FROM traces) - ?",(self.limit,))

    def recent(self,n=500):
        with closing(sqlite3.connect(self.path)) as db:
            return [dict(json.loads(data),vote=vote,reviewed=reviewed,note=note)
                    for data,vote,reviewed,note in db.execute(
                        "SELECT payload,vote,reviewed,note FROM traces ORDER BY seq DESC LIMIT ?",(n,))]

    def feedback(self,request_id,vote):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("UPDATE traces SET vote=? WHERE id=?",(vote,request_id)).rowcount

    def review(self,request_id,verdict,note):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("UPDATE traces SET reviewed=?,note=? WHERE id=?",
                              (verdict,note,request_id)).rowcount


async def observe(runtime, body, store, *, capture=False):
    trace = dict(id=uuid.uuid4().hex, timestamp=time.time(), stages={},calls=[], status="ok")
    token = current.set(trace)
    start = time.perf_counter()
    try:
        result = await runtime.ask(body)
        trace.update(cache=result["cache"],engine=result["engine"],fallback=result.get("fallback"),
                     direct=result.get("direct",False),sources=[d["id"] for d in result["sources"]])
        if capture:
            trace.update(question=body["question"],answer=result["answer"])
        return result,trace
    except asyncio.CancelledError:
        trace["status"] = "cancelled"
        raise
    except Exception as exc:
        trace.update(status="error",error=type(exc).__name__)
        raise
    finally:
        current.reset(token)
        trace["ms"] = round((time.perf_counter()-start)*1000,3)
        try:
            await asyncio.to_thread(store.append,trace)
            log.info("chat id=%s status=%s ms=%s",trace["id"],trace["status"],trace["ms"])
        except (sqlite3.Error,OSError):
            log.warning("Cannot persist trace %s",trace["id"],exc_info=True)
