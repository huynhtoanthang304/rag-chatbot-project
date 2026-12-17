import pytest

from evaluation.policy_report import assess, read
from evaluation.scope_check import questions, EXTRA_DIR
from ingestion.loaders.export import load
from llm.evidence import complete_selection
from retrieval.hybrid_retriever import Search, unsupported_intent
from retrieval.sparse_retriever import normalize


@pytest.fixture(scope="module")
def search():
    return Search(load())


@pytest.mark.parametrize("text", [
    "Cho em xin sao kê tháng trước",
    "So du hien tai cua minh",
    "Phí thanh toán tiền gửi tiết kiệm?",
    "Hạn mức vay tín chấp trên ví là bao nhiêu?",
    "Mua thẻ game ở cửa hàng gần đây",
])
def test_missing_services_and_private_data(search, text):
    assert search.lookup(text) is None


def test_instructions_are_not_a_request_for_private_records():
    assert not unsupported_intent(normalize("Xem số dư hiện tại ở đâu?"))


def test_context_keeps_conditions_but_skips_unrelated_example():
    source = "Chọn nguồn tiền. Nếu nguồn bị khóa, chọn lại. Xác nhận.\nVí dụ về tháng 11."
    result = complete_selection("Nguồn bị khóa xử lý sao?", source, "Nếu nguồn bị khóa, chọn lại.")
    assert result.splitlines() == [
        "Chọn nguồn tiền.", "Nếu nguồn bị khóa, chọn lại.", "Xác nhận."]


def test_no_unsupported_content_or_lost_source():
    source = "Phí là 2.000 đồng.\n\nHạn mức là 20 triệu đồng."
    assert complete_selection("Phí và hạn mức?", source, "Phí là 2.000 đồng.") == source


def test_unsupported_selection_fallback():
    assert complete_selection("X?", "A. B.", "") == "A. B."


def test_replay_rejects_a_changed_context():
    row = dict(id=1, question="Q", context="A", reference=["A"], doc="a", retrieved=["a"])
    with pytest.raises(AssertionError):
        assess([row], [dict(row, retrieved=["b"])], {"records":[]}, replay=True)


def test_new_questions_are_distinct_and_labels_frozen(search):
    rows = questions({d["id"]:d["text"] for d in search.docs})
    assert len(rows) == 24
    assert rows == [{k:v for k,v in r.items() if k != "retrieved"}
                    for r in read(EXTRA_DIR/"split.json")["current"]]
