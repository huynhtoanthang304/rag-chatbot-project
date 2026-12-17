import asyncio
from itertools import combinations
from threading import Event
from types import SimpleNamespace

import pytest
from core.inference import Inference, TTLCache
from ingestion.loaders.export import load
from llm.evidence import candidates, complete_selection, deterministic_answer
from retrieval.hybrid_retriever import Search


@pytest.fixture(scope="module")
def search():
    return Search(load())


def test_exact_rendering_for_every_short_document(search):
    checked = 0
    for doc in search.docs:
        q = doc["title"]
        text = doc["text"]
        fixed = deterministic_answer(q,text)
        if fixed is None:
            continue
        checked += 1
        lines = candidates(text)
        for n in range(1,len(lines)+1):
            for selection in combinations(lines,n):
                assert complete_selection(q,text,"\n".join(selection)) == fixed
    assert checked > 20


def test_variable_paragraphs_and_table():
    assert deterministic_answer("Phí?","Một. Hai.\nBa. Bốn.") is None
    table = "Loại: Mã tĩnh · Vô hạn\nLoại: Mã động · 5 phút"
    assert deterministic_answer("Mã động?",table) == table.splitlines()[1]
    assert deterministic_answer("Hỏi gì?", "Một. Hai. Ba. Bốn. Năm. Sáu.") is None


def test_lru_and_expiry(monkeypatch):
    clock = [0]
    monkeypatch.setattr("core.inference.monotonic",lambda:clock[0])
    cache = TTLCache(2,10)
    cache.put(1,11)
    cache.put(2,22)
    assert cache.get(1) == 11
    cache.put(3,33)
    assert cache.get(2) is None
    clock[0] = 10
    assert cache.get(1) is None


def test_keys_and_retrieval_cache(search, monkeypatch):
    import core.workflow as workflow
    original = workflow.build_context
    calls = []
    def count(*args,**kwargs):
        calls.append(args[1])
        return original(*args,**kwargs)
    monkeypatch.setattr(workflow,"build_context",count)
    async def run():
        service = Inference(search,"")
        body = {"question":"Phí chuyển tiền liên ngân hàng là bao nhiêu?"}
        assert (await service.ask(body))["cache"]=="miss"
        assert (await service.ask(body))["cache"]=="hit"
        assert (await service.ask(dict(body,previous_source="cashin")))["cache"]=="miss"
        assert len(calls)==1
        await service.ask({"question":"Còn hạn mức?", "previous_source":"cashin"})
        await service.ask({"question":"Còn hạn mức?", "previous_source":"transfer-fee"})
        assert calls[-1]!=calls[-2]
        await service.close()
    asyncio.run(run())


def test_errors_are_not_cached(search):
    async def run():
        service = Inference(search,"")
        results = iter([dict(fallback="ollama_unavailable"),dict(answer="OK")])
        service.graph = SimpleNamespace(invoke=lambda body: {"result":next(results)})
        body = dict(question="Q")
        assert (await service.ask(body))["fallback"]
        assert (await service.ask(body))["answer"]=="OK"
        assert (await service.ask(body))["cache"]=="hit"
        await service.close()
    asyncio.run(run())


def test_join_survives_cancel_and_limits_parallelism(search):
    async def run():
        service = Inference(search,"",concurrency=1)
        started, release = Event(),Event()
        calls = []
        def invoke(body):
            calls.append(body["question"])
            started.set()
            assert release.wait(5)
            return dict(result=dict(answer=body["question"]))
        service.graph = SimpleNamespace(invoke=invoke)
        first = asyncio.create_task(service.ask(dict(question="a")))
        assert await asyncio.to_thread(started.wait,3)
        duplicate = asyncio.create_task(service.ask(dict(question="a")))
        second = asyncio.create_task(service.ask(dict(question="b")))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert calls==["a"]
        release.set()
        assert (await duplicate)["cache"]=="joined"
        assert (await second)["answer"]=="b"
        assert calls==["a","b"]
        await service.close()
    asyncio.run(run())


def test_disabled_and_free_generation(search,monkeypatch):
    monkeypatch.setenv("FINMATE_ANSWER_MODE","generate")
    monkeypatch.setattr("core.workflow.generate",lambda *args:dict(engine="mock",answer="text"))
    async def run():
        body = dict(question="Gửi lại OTP sau bao lâu?")
        for enabled in (False,True):
            service = Inference(search,"local",optimized=enabled)
            out = await service.ask(body)
            assert out["engine"]=="mock" and out["cache"]==("miss" if enabled else "disabled")
    asyncio.run(run())
