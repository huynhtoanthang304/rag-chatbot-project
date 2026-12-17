"""Process-local caches. Each runtime owns an immutable index and model configuration."""
import asyncio
import hashlib
import json
import os
from collections import OrderedDict
from threading import Lock
from time import monotonic
from core.telemetry import span


def cache_key(*values):
    # Accents, case, punctuation and previous source can all change the answer.
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).digest()


class TTLCache:
    def __init__(self, size, seconds):
        self.size, self.seconds = size, seconds
        self.data = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            item = self.data.get(key)
            if item is None:
                return None
            if item[0] <= monotonic():
                del self.data[key]
                return None
            self.data.move_to_end(key)
            return item[1]

    def put(self, key, value):
        if self.size <= 0 or self.seconds <= 0:
            return
        with self.lock:
            self.data[key] = (monotonic() + self.seconds, value)
            self.data.move_to_end(key)
            while len(self.data) > self.size:
                self.data.popitem(last=False)


class Inference:
    """One event loop per API worker. Coalesce concurrent identical requests."""
    def __init__(self, search, model, *, gate=None, verifier="qwen3:1.7b",
                 optimized=True, size=256, ttl=300, concurrency=2):
        from core.workflow import build_graph
        if concurrency < 1 or size < 0 or ttl < 0:
            raise ValueError("Invalid concurrency, cache size or TTL")
        self.optimized = optimized
        self.responses = TTLCache(size,ttl)
        self.queries = TTLCache(size,ttl)
        self.running = {}
        self.slots = asyncio.Semaphore(concurrency)
        self.graph = build_graph(search,model,gate=gate,verifier=verifier,
                                 query_cache=self.queries if optimized else None,
                                 optimize=optimized)

    async def _compute(self, key, body):
        try:
            with span("queue"):
                await self.slots.acquire()
            try:
                state = await asyncio.to_thread(self.graph.invoke,body)
            finally:
                self.slots.release()
            result = state["result"]
            if not result.get("fallback"):
                self.responses.put(key,result)
            return result
        finally:
            self.running.pop(key,None)

    async def ask(self, body):
        if not self.optimized:
            state = await asyncio.to_thread(self.graph.invoke,body)
            return {**state["result"], "cache":"disabled"}
        key = cache_key(body["question"],body.get("previous_source"),
                        os.getenv("FINMATE_ANSWER_MODE","generate"))
        with span("response_cache"):
            hit = self.responses.get(key)
        if hit is not None:
            return {**hit, "cache":"hit"}
        task = self.running.get(key)
        status = "joined" if task else "miss"
        if task is None:
            task = asyncio.create_task(self._compute(key,body))
            self.running[key] = task
        if status == "joined":
            with span("join_wait"):
                return {**await asyncio.shield(task), "cache":status}
        return {**await asyncio.shield(task), "cache":status}

    async def close(self):
        if self.running:
            await asyncio.gather(*list(self.running.values()),return_exceptions=True)
