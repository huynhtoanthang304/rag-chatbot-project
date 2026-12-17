"""Balanced, manually specified synthetic controls. These labels are not a human study."""
from time import perf_counter

from ingestion.loaders.export import load

CASES = [
    ("cashout", "Phí rút tiền là bao nhiêu?", "Phí rút là 1.000 đồng mỗi lần.", True, True),
    ("cashout", "Phí rút tiền là bao nhiêu?", "Phí rút là 5.000 đồng mỗi lần.", False, True),
    ("cashout", "Phí rút tiền là bao nhiêu?", "Mỗi ngày rút tối đa 5 triệu đồng.", True, False),
    ("cashout", "Phí rút tiền là bao nhiêu?", "Bạn được tặng một vé xem phim.", False, False),
    ("otp", "Bao lâu mới được gửi lại mã OTP?", "Bạn có thể gửi lại mã sau 60 giây.", True, True),
    ("otp", "Bao lâu mới được gửi lại mã OTP?", "Bạn có thể gửi lại mã sau 60 phút.", False, True),
    ("otp", "Bao lâu mới được gửi lại mã OTP?", "Nếu vẫn chưa nhận được OTP, kiểm tra số điện thoại đã đăng ký trong mục Cá nhân.", True, False),
    ("otp", "Bao lâu mới được gửi lại mã OTP?", "Mỗi ví được mở hai thẻ tín dụng.", False, False),
    ("refund", "Khi nào cần tra soát khoản hoàn?", "Sau thời hạn hoàn tiền 1 đến 3 ngày làm việc, mở chi tiết giao dịch và chọn Tra soát.", True, True),
    ("refund", "Khi nào cần tra soát khoản hoàn?", "Phải chọn Tra soát trước thì mới được hoàn tiền trong 1 đến 3 ngày làm việc.", False, True),
    ("refund", "Khi nào cần tra soát khoản hoàn?", "Tiền được hoàn về nguồn ban đầu.", True, False),
    ("refund", "Khi nào cần tra soát khoản hoàn?", "Bạn phải trả phí phát hành thẻ.", False, False),
]


def evaluate(model, baseline):
    if baseline:
        from evaluation.baseline_judge import judge
    else:
        from evaluation.llm_judge import model_verdict as judge
    docs = load()["helpArticles"]
    for key, question, answer, grounded, relevant in CASES:
        start = perf_counter()
        result = judge(question, answer, [docs[key]["content"]], model)
        expected = dict(grounded=grounded, relevant=relevant)
        yield dict(question=question, answer=answer, source=key, expected=expected, predicted=result,
                   ms=round((perf_counter()-start)*1000), both_correct=result == expected,
                   grounded_correct=(result or {}).get("grounded") == grounded,
                   relevant_correct=(result or {}).get("relevant") == relevant)
