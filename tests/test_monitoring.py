import asyncio
import json
import sqlite3
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from api.main import app
from api.monitoring import aggregate
from core.telemetry import Store, observe, provider, span


@pytest.fixture
def monitoring(tmp_path,monkeypatch):
    monkeypatch.setenv("FINMATE_TRACE_DB",str(tmp_path/"test.sqlite3"))
    monkeypatch.setenv("FINMATE_MODEL","")
    monkeypatch.setenv("FINMATE_SEMANTIC","0")
    monkeypatch.setenv("FINMATE_OPTIMIZE","1")
    monkeypatch.setenv("FINMATE_SEARCH","bm25")
    monkeypatch.delenv("FINMATE_MONITOR_KEY",raising=False)
    monkeypatch.setenv("FINMATE_CAPTURE_TEXT","1")


def test_dashboard_feedback_and_review(monitoring):
    with TestClient(app) as client:
        assert client.get("/monitor").status_code==200
        assert client.get("/api/monitoring").json()["metrics"]["latency"]["p95"] is None
        body = {"question":"Phí chuyển tiền liên ngân hàng là bao nhiêu?"}
        a,b = [client.post("/api/chat",json=body).json() for _ in range(2)]
        assert a["request_id"]!=b["request_id"]
        info = client.get("/api/monitoring").json()
        assert body["question"] not in json.dumps(info,ensure_ascii=False)
        assert info["metrics"]["cache"]=={"miss":1,"hit":1}
        assert "bm25" not in info["traces"][0]["stages"]
        assert info["traces"][1]["bm25_top"]>0
        req = {"request_id":a["request_id"]}
        for vote in ["up","down","down"]:
            assert client.post("/api/feedback",json=dict(req,vote=vote)).is_success
        assert client.post("/api/monitoring/review",json=dict(req,verdict="fail",note="Xem lại")).is_success
        info = client.get("/api/monitoring").json()
        assert info["metrics"]["votes"]=={"-1":1}
        assert info["traces"][1]["reviewed"]=="fail"
        assert client.post("/api/feedback",json=dict(request_id="a"*32,vote="down")).status_code==404
        assert client.post("/api/feedback",json=dict(req,vote="other")).status_code==422


def test_authorization_and_capture(monitoring,monkeypatch):
    monkeypatch.setenv("FINMATE_MONITOR_KEY","secret")
    headers = dict(authorization="Bearer secret")
    with TestClient(app) as client:
        client.post("/api/chat",json={"question":"Mật khẩu?"})
        assert client.get("/api/monitoring").status_code==401
        assert client.get("/api/monitoring",headers=headers).json()["traces"][0]["question"]=="Mật khẩu?"
    monkeypatch.delenv("FINMATE_MONITOR_KEY")
    with TestClient(app) as client:
        assert "question" not in client.get("/api/monitoring").json()["traces"][0]
        assert client.get("/api/monitoring",headers={"host":"example.org"}).status_code==403


def test_retention(tmp_path):
    db = Store(tmp_path/"data.db",limit=2)
    for i in range(3):
        db.append({"id":str(i)})
    assert [r["id"] for r in db.recent()]==["2","1"]


def test_observer_isolates_tasks_and_errors(tmp_path):
    db = Store(tmp_path/"db")
    async def ask(body):
        with span("fake"):
            await asyncio.sleep(.001)
            if not body["i"]:
                raise ValueError("sensitive")
            provider("generation",{"prompt_eval_count":body["i"],"eval_count":4,
                                   "eval_duration":12000000})
            return dict(cache="miss",engine="mock",sources=[])
    async def run():
        runtime = SimpleNamespace(ask=ask)
        await asyncio.gather(*(observe(runtime,dict(i=i),db) for i in range(4)),return_exceptions=True)
    asyncio.run(run())
    traces = db.recent()
    assert len(traces)==4
    assert "sensitive" not in json.dumps(traces)
    metrics = aggregate(traces)
    assert metrics["errors"]==1 and metrics["output"]==12 and metrics["prompt"]==6
    assert metrics["stages"]["fake"]["n"]==4
    assert all(len(t["calls"])==1 and t["calls"][0]["decode"]==12 for t in traces if t["status"]=="ok")


def test_storage_error_keeps_answer():
    def broken(trace):
        raise sqlite3.OperationalError()
    async def ask(body):
        return dict(answer="OK",cache="hit",engine="mock",sources=[])
    result,_ = asyncio.run(observe(SimpleNamespace(ask=ask),{},SimpleNamespace(append=broken)))
    assert result["answer"]=="OK"
