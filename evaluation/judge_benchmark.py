"""Paired control experiment, labels never passed to the model."""
from time import perf_counter
from statistics import median
from evaluation.judge_cases import CASES
from evaluation.llm_judge import detailed_judge, previous_judge
from evaluation.policy_report import write, load
from evaluation.semantic_dev import RESULTS

EXTRA = [
    ("cashin","Số tiền tối thiểu mỗi lần nạp là bao nhiêu?","Mỗi lần nạp tối thiểu 10.000 đồng.",True,True),
    ("cashin","Số tiền tối thiểu mỗi lần nạp là bao nhiêu?","Mỗi lần nạp tối thiểu 50.000 đồng.",False,True),
    ("cashin","Số tiền tối thiểu mỗi lần nạp là bao nhiêu?","Nạp tiền không mất phí.",True,False),
    ("cashin","Số tiền tối thiểu mỗi lần nạp là bao nhiêu?","Bạn có thể mua cổ phiếu.",False,False),
    ("verify-time","Đợi kết quả định danh tối đa bao lâu?","Kết quả định danh có sau tối đa 24 giờ.",True,True),
    ("verify-time","Đợi kết quả định danh tối đa bao lâu?","Kết quả định danh có sau tối đa 24 phút.",False,True),
    ("verify-time","Đợi kết quả định danh tối đa bao lâu?","Kết quả được hiển thị trong mục Cá nhân.",True,False),
    ("verify-time","Đợi kết quả định danh tối đa bao lâu?","Ví có hỗ trợ mua vàng.",False,False),
    ("transfer-limit","Ví xác thực có hạn mức chuyển tiền mỗi ngày và mỗi giao dịch bao nhiêu?",
     "Giới hạn là 30 triệu đồng mỗi ngày và 10 triệu đồng mỗi giao dịch.",True,True),
    ("transfer-limit","Ví xác thực có hạn mức chuyển tiền mỗi ngày và mỗi giao dịch bao nhiêu?",
     "Giới hạn là 10 triệu đồng mỗi ngày và 30 triệu đồng mỗi giao dịch.",False,True),
    ("transfer-limit","Ví xác thực có hạn mức chuyển tiền mỗi ngày và mỗi giao dịch bao nhiêu?",
     "Hạn mức ngày được đặt lại lúc 0 giờ theo giờ Việt Nam.",True,False),
    ("transfer-limit","Ví xác thực có hạn mức chuyển tiền mỗi ngày và mỗi giao dịch bao nhiêu?",
     "Phí nạp tiền là 15.000 đồng.",False,False),
]


def main():
    docs = load()["helpArticles"]
    RESULTS.mkdir(parents=True,exist_ok=True)
    rows = []
    model = "qwen3:1.7b"
    for i,(key,q,a,g,r) in enumerate(CASES+EXTRA):
        row = dict(source=key, question=q, answer=a, expected=dict(grounded=g,relevant=r))
        for version,fn in [("old",previous_judge),("new",detailed_judge)][::1 if i%2==0 else -1]:
            start = perf_counter()
            out = fn(q,a,[docs[key]["content"]],model)
            row[version+"_ms"] = round(1000*(perf_counter()-start))
            if out is None:
                raise RuntimeError(f"Invalid verdict at {i+1} for {version}")
            if version=="new":
                row["audit"] = out
                out = out["verdict"]
            row[version] = out
        rows.append(row)
        print(i+1, flush=True)
        write(RESULTS/"judge.json",dict(model=model,records=rows))
    for part in (rows[:len(CASES)], rows[len(CASES):], rows):
        for v in ("old","new"):
            print(len(part),v,sum(x[v]==x["expected"] for x in part),
                  median(x[v+"_ms"] for x in part))


if __name__=="__main__":
    main()
