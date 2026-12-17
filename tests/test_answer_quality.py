import json

import httpx
import pytest

from evaluation.judge_checks import review
from llm.evidence import complete_selection, selected_text
from llm.generator import accept_answer, generate


@pytest.mark.parametrize("ids", [[], [-1], [0], [2], ["1"], [True], None])
def test_invalid_evidence(ids):
    assert selected_text("Một dòng.", {"ids": ids}) == ""


def test_selection_keeps_evidence_order():
    assert selected_text("Phí 2.000 đồng. Chờ 30 phút.", {"ids": [2, 1, 1]}) == "Phí 2.000 đồng.\nChờ 30 phút."


def test_restore_prerequisite():
    source = "Nếu quá hạn, mở yêu cầu. Đợi phản hồi."
    assert complete_selection("Làm gì?", source, "Đợi phản hồi.") == source
    assert not accept_answer("Đợi phản hồi.", source, "Làm gì?")


def test_reject_changed_units():
    assert not accept_answer("Chờ 60 phút.", "Chờ 60 giây.", "Chờ bao lâu?")
    verdict = review("Chờ bao lâu?", "60 phút", ["60 giây"], {"grounded": True, "relevant": True})
    assert verdict == {"grounded": False, "relevant": True}
    assert review("Chờ bao lâu?", "60 phút", ["60 giây"], None) is None


def test_select_exact_table_row(monkeypatch):
    source = "Loại: Mã tĩnh · Không giới hạn\nLoại: Mã động theo đơn · 5 phút"
    def fake(*args, **kwargs):
        assert kwargs["json"]["think"] is False
        return httpx.Response(200, request=httpx.Request("POST", args[0]),
                              json={"message": {"content": json.dumps({"ids": [1]})}})
    monkeypatch.setattr(httpx,"post",fake)
    monkeypatch.setenv("FINMATE_ANSWER_MODE","evidence")
    result = generate("Mã QR động theo đơn có hiệu lực bao lâu?", source, "test")
    assert result["answer"] == source.splitlines()[1]
    assert result["selection_adjusted"]
