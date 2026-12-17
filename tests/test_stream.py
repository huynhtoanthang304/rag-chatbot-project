import json
from fastapi.testclient import TestClient
import pytest
from api.main import app


@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.setenv("FINMATE_TRACE_DB",str(tmp_path/"trace.sqlite3"))
    monkeypatch.setenv("FINMATE_MODEL","")
    monkeypatch.setenv("FINMATE_SEMANTIC","0")
    monkeypatch.setenv("FINMATE_SEARCH","bm25")
    monkeypatch.setenv("FINMATE_OPTIMIZE","1")
    with TestClient(app) as c:
        yield c


def events(response):
    assert response.headers["content-type"].startswith("text/event-stream")
    return [(kind[7:],json.loads(value[6:])) for kind,value in
            (block.splitlines() for block in response.text.strip().split("\n\n") if not block.startswith(":"))]


def test_stream_matches_json_and_cache(client):
    url = "/api/chat/stream"
    body = {"question":"Phí và hạn mức chuyển tiền?"}
    stream = events(client.post(url,json=body))
    assert stream[0]==("stage","start")
    assert ("stage","bm25") in stream
    assert stream[-1][0]=="result"
    result = stream[-1][1]
    assert "".join(s for k,s in stream if k=="text")==result["answer"]
    assert len(result["sources"])==2
    repeat = client.post("/api/chat",json=body).json()
    assert repeat["cache"]=="hit" and repeat["answer"]==result["answer"]
    assert repeat["request_id"]!=result["request_id"]
    assert client.post(url,json={"question":""}).status_code==422


def test_sanitized_failure(client,monkeypatch):
    async def broken(body):
        raise RuntimeError("hidden payload")
    monkeypatch.setattr(app.state.runtime,"ask",broken)
    for suffix in ("","/stream"):
        response = client.post("/api/chat"+suffix,json={"question":"Q"})
        assert "hidden payload" not in response.text
        if suffix:
            assert events(response)[-1][0]=="error"
        else:
            assert response.status_code==503
