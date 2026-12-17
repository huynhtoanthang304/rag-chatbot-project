import json
import httpx
import pytest

from core.workflow import build_graph
from evaluation.judge_checks import audit
from evaluation.llm_judge import detailed_judge
from ingestion.loaders.export import load
from retrieval.answerability import Answerability, conflicting_signals, verify
from retrieval.hybrid_retriever import Search


@pytest.mark.parametrize("bad",[{},None,{"label":"Z"},dict(label="A",evidence=True,complete=True),
                                dict(label="A",evidence=2,complete=True),
                                dict(label="A",evidence=1,complete="true")])
def test_invalid_judgment(bad):
    assert audit("Q","A",["A"],bad) is None


def test_swapped_amounts():
    source = ["10 triệu đồng mỗi giao dịch và 30 triệu đồng mỗi ngày."]
    out = audit("Hạn mức?", "30 triệu đồng mỗi giao dịch và 10 triệu đồng mỗi ngày.",
                source,dict(label="A",complete=True,evidence=1))
    assert out["evidence"] == source[0]
    assert out["needs_review"] and not out["complete"] and not out["verdict"]["grounded"]
    assert "amount_period_mismatch" in out["flags"]


def test_missing_context_skips_judge():
    assert detailed_judge("Q","A",[],"test") is None


@pytest.mark.parametrize("value,expected",[(True,None),(-1,None),(2,None),(1,1),(0,0)])
def test_verifier_schema(monkeypatch,value,expected):
    def fake(url,**kwargs):
        return httpx.Response(200,request=httpx.Request("POST",url),
                              json={"message":{"content":json.dumps({"id":value})}})
    monkeypatch.setattr(httpx,"post",fake)
    assert verify("Q",{"text":"A."},"test")==expected


def test_gate_stops_before_generation(monkeypatch):
    gate = Answerability.__new__(Answerability)
    monkeypatch.setattr(gate,"score",lambda *_:-9)
    monkeypatch.setattr("retrieval.answerability.verify",lambda *_:0)
    monkeypatch.setattr("core.workflow.generate",lambda *_:pytest.fail("Must not generate"))
    graph = build_graph(Search(load()),gate=gate)
    out = graph.invoke({"question":"Phí chuyển tiền liên ngân hàng là bao nhiêu?"})
    assert out["result"]["engine"]=="abstain"
    assert out["checks"][0]["reason"]=="insufficient"
    monkeypatch.setattr("retrieval.answerability.verify",lambda *_:None)
    out = graph.invoke({"question":"Phí chuyển tiền liên ngân hàng là bao nhiêu?"})
    assert out["result"]["fallback"]=="verifier_unavailable"


def test_high_confidence_skips_llm_verification(monkeypatch):
    gate = Answerability.__new__(Answerability)
    monkeypatch.setattr(gate,"score",lambda *_:7)
    monkeypatch.setattr("retrieval.answerability.verify",lambda *_:pytest.fail("Unexpected call"))
    result = gate.check("OTP?",{},{"otp"},"test")
    assert result["accepted"] and not result["verified"]


def test_semantic_conflict_requires_more_than_low_relevance():
    assert not conflicting_signals("go the khoi vi", -8, [])
    assert conflicting_signals("Trả phí qua XYZ?", 2, ["xyz"])
    assert conflicting_signals("Trả phí dịch vụ khác", -5, ["khac"])
    assert not conflicting_signals("Trả phí dịch vụ khác", 2, ["khac"])


def test_rejected_subquestion_prevents_partial_answer():
    from retrieval.context_builder import build_context
    search = Search(load())
    docs = build_context(search, "Phí và hạn mức chuyển tiền?",
                         allow=lambda part, doc: part.startswith("Phí"))
    assert docs == []
