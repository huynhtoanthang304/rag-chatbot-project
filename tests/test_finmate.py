import json
import pytest
from fastapi.testclient import TestClient

from config.settings import EXPORT
from api.main import app
from ingestion.preprocessing.versions import published
from ingestion.loaders.export import load, validate
from ingestion.pipeline import process
from ingestion.chunking.sections import chunks
from retrieval.sparse_retriever import normalize
from scoring.rrf import fuse
from llm.generator import generate
from evaluation.hallucination import preserves_conditions


@pytest.fixture(scope="module")
def index():
    return load()


@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.setenv("FINMATE_TRACE_DB",str(tmp_path/"log.sqlite3"))
    monkeypatch.setenv("FINMATE_MODEL", "")
    monkeypatch.setenv("FINMATE_SEARCH", "bm25")
    with TestClient(app) as c:
        yield c


def test_ingest(tmp_path):
    counts = process(out=tmp_path)
    assert counts["chunks"] == 79
    report = json.loads((tmp_path / "audit.json").read_text(encoding="utf-8"))
    assert len(report["accepted"]) == 10 and len(report["skipped"]) == 10
    assert report["skipped"]["KB-qr-import"] == "duplicate"
    assert report["skipped"]["KB-bank-empty"] == "empty"


def test_reject_bad_reference():
    raw = json.loads(EXPORT.read_text(encoding="utf-8"))
    raw["tables"]["helpArticles"][0]["serviceId"] = "missing"
    with pytest.raises(ValueError, match="Unknown article reference"):
        validate(raw)


def test_version_boundary(index):
    for day, expected in (("2026-11-30", "KB-qr-v1"), ("2026-12-01", "KB-qr-v2")):
        docs, _ = published(index, day)
        assert [d["id"] for d, _ in docs if d["slug"] == "qr"] == [expected]


def test_html_and_table(index):
    docs = {row["id"]: row for row in chunks(index)}
    body = docs["qr#dynamic"]["text"]
    assert "Mã động theo đơn" in body and "5 phút" in body and "3 phút" not in body
    assert "Hiệu lực trong mô phỏng:" in body
    assert "<td>" not in body and "Đánh giá bài viết" not in body
    assert {d["metadata"]["source"] for d in docs.values()} == {"helpArticles", "knowledgeDocuments"}


def test_retrieval_basics():
    assert normalize("Định DANH! Ví") == "dinh danh vi"
    assert fuse([1, 2], [2, 3]) == [2, 1, 3]


def ask(c, question, previous_source=None):
    response = c.post("/api/chat", json={"question": question, "previous_source": previous_source})
    assert response.status_code == 200
    return response.json()


def test_demo(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["sections"] == 79
    assert client.get("/api/summary").status_code == 404
    assert client.post("/api/chat", json={"question": " "}).status_code == 422


def test_citations(client):
    answer = ask(client, "Mã QR động theo đơn có hiệu lực bao lâu?")
    assert answer["source"]["metadata"]["documentId"] == "KB-qr-v2"
    assert "5 phút" in answer["answer"]
    assert ask(client, "Phí chuyển tiền liên ngân hàng là bao nhiêu?")["source"]["id"] == "transfer-fee"
    assert ask(client, "Tỷ giá USD?")["engine"] == "abstain"


def test_followup(client):
    current = ask(client, "Phí chuyển tiền liên ngân hàng là bao nhiêu?")
    answer = ask(client, "Còn hạn mức thì sao?", current["source"]["id"])
    assert answer["source"]["id"] == "transfer-limit"
    assert "30 triệu" in answer["answer"]
    assert ask(client, "Mã QR động theo đơn có hiệu lực bao lâu?", "transfer-fee")["source"]["id"] == "qr#dynamic"


def test_no_private_lookup(client):
    for question in ("Tháng này tôi chi bao nhiêu tiền ăn uống?", "Kiểm tra giao dịch FM2007"):
        assert ask(client, question)["engine"] == "abstain"


def test_changed_model_numbers(monkeypatch):
    monkeypatch.setenv("FINMATE_ANSWER_MODE", "generate")
    import httpx
    def changed(*args, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", args[0]),
                              json={"message": {"content": json.dumps({"answer": "Phí là 9.000 đồng."})}})
    monkeypatch.setattr(httpx, "post", changed)
    response = generate("Phí?", "Phí là 2.000 đồng.", "local")
    assert response["engine"] == "extractive" and response["answer"] == "Phí là 2.000 đồng."
    assert response["fallback"] == "unverified_output"


def test_refund_sequence(index):
    passage = index["helpArticles"]["refund"]["content"]
    reversed_order = ("Nếu thanh toán thất bại nhưng ví đã bị trừ tiền, FinMate sẽ hoàn tiền "
                      "về nguồn gốc trong 1 đến 3 ngày làm việc sau khi mở chi tiết giao dịch "
                      "và chọn Tra soát.")
    assert preserves_conditions(passage, passage)
    assert not preserves_conditions(reversed_order, passage)


def test_two_sources(client):
    result = ask(client, "Phí và hạn mức chuyển tiền?")
    assert {s["id"] for s in result["sources"]} == {"transfer-fee", "transfer-limit"}
