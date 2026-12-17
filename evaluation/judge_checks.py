"""Conservative checks for amounts, quoted statements and question intent."""
import re
from retrieval.sparse_retriever import normalize

QUANTITY = re.compile(r"\d+(?:[.,]\d+)*\s*(?:triệu đồng|triệu|đồng|giây|phút|giờ|ngày|tháng|%)")
DURATION = re.compile(r"\b\d+\s*(?:giay|phut|gio|ngay|thang|tuan)\b")


def review(question, answer, passages, verdict):
    if verdict is None:
        return None
    result = verdict.copy()
    source = "\n".join(passages).casefold()
    claim = answer.casefold().strip()
    q, a = normalize(question), normalize(answer)
    if claim and claim in source:
        result["grounded"] = True
    if set(QUANTITY.findall(claim)) - set(QUANTITY.findall(source)):
        result["grounded"] = False
    # Require the requested kind of information, independently of factual accuracy.
    if "phi" in q.split() and "bao nhieu" in q and "han muc" not in q:
        if "phi" in a.split():
            result["relevant"] = bool(re.search(r"\d|mien phi|khong mat phi", a))
        elif re.search(r"\b(han muc|toi da|toi thieu)\b", a) or not re.search(r"\d", a):
            result["relevant"] = False
    if re.search(r"\b(bao lau|may ngay|may phut|may gio)\b", q):
        if not DURATION.search(a) and not re.search(r"\b(ngay lap tuc|tuc thi|chua co)\b", a):
            result["relevant"] = False
    if "khi nao" in q and not re.search(r"\b(khi|luc|truoc|sau|tu|den|ngay|gio)\b", a):
        result["relevant"] = False
    return result


def audit(question, answer, lines, raw):
    if not isinstance(raw, dict) or raw.get("label") not in tuple("ABCD"):
        return None
    i = raw.get("evidence")
    if type(i) is not int or not 0 <= i <= len(lines) or type(raw.get("complete")) is not bool:
        return None
    initial = dict(grounded=raw["label"] in "AC", relevant=raw["label"] in "AB")
    verdict = review(question, answer, lines, initial)
    source = normalize(" ".join(lines))
    q, a = normalize(question), normalize(answer)
    flags = []
    if set(QUANTITY.findall(answer.casefold())) - set(QUANTITY.findall(" ".join(lines).casefold())):
        flags.append("unsupported_quantity")
    # Catch swapped extrema and swapped order even when every number occurs.
    for left, right in (("toi thieu", "toi da"), ("truoc", "sau")):
        for x,y in ((left,right),(right,left)):
            if (" " + x + " ") in (" " + a + " "):
                if y in source and x not in source and a not in source:
                    verdict["grounded"] = False
                    flags.append("conflicting_qualifier")
    if "phi" in q.split() and "han muc" not in q and "phi" not in a.split():
        if any(word in a for word in ("toi da","toi thieu","han muc","moi ngay")):
            verdict["relevant"] = False
    if "han muc" in q and "phi" in a.split() and not re.search(r"\b(han muc|toi da|toi thieu)\b", a):
        verdict["relevant"] = False
    rates = r"(\d+(?:[.,]\d+)*\s*(?:triệu đồng|đồng))\s+(?:mỗi|trên)\s+(ngày|tháng|giao dịch|lần)"
    pairs = set(re.findall(rates," ".join(lines).casefold()))
    for amount, period in re.findall(rates,answer.casefold()):
        if any(p == period for _,p in pairs) and (amount,period) not in pairs:
            flags.append("amount_period_mismatch")
            verdict["grounded"] = False
    if "bao nhieu" in q and "han muc" in q and not re.search(r"\b(dong|trieu|ty|khong gioi han)\b",a):
        if re.search(r"\b(dat lai|lam moi)\b",a):
            verdict["relevant"] = False
    if i == 0 and verdict["grounded"]:
        flags.append("missing_citation")
    if verdict != initial:
        flags.append("label_adjusted")
    if raw["complete"] and not all(verdict.values()):
        flags.append("inconsistent_coverage")
    return dict(verdict=verdict, complete=all(verdict.values()) and raw["complete"],
                evidence=lines[i-1] if i else None, raw=raw, flags=flags, needs_review=bool(flags))
