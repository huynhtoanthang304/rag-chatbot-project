"""Constrained answering: the model selects evidence, Python renders original text."""
import json
import re

from retrieval.sparse_retriever import normalize, terms


def candidates(source):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", source) if s.strip()]


def selection_payload(question, source, model):
    lines = candidates(source)
    return {
        "model": model, "think": False, "stream": False, "keep_alive": "5m",
        "options": {"temperature": 0, "num_predict": 64},
        "format": {"type": "object", "properties": {"ids": {"type": "array",
                   "items": {"type": "integer", "enum": list(range(1, len(lines)+1))},
                   "minItems": 1, "maxItems": len(lines)}}, "required": ["ids"]},
        "messages": [
            {"role": "system", "content": (
                "Chọn số thứ tự của các câu trả lời trực tiếp câu hỏi. "
                "Chọn đủ điều kiện và các mức phí liên quan. Với bảng, chọn đúng dòng. "
                "Chỉ trả JSON, ví dụ {\"ids\":[1,2]}.")},
            {"role": "user", "content": json.dumps({
                "câu hỏi": question, "tài liệu": dict(enumerate(lines, 1))}, ensure_ascii=False)}
        ]}


def selected_text(source, result):
    lines = candidates(source)
    ids = result.get("ids") if isinstance(result, dict) else None
    if not isinstance(ids, list) or not ids or not all(type(i) is int and 1 <= i <= len(lines) for i in ids):
        return ""
    return "\n".join(lines[i-1] for i in sorted(set(ids)))


def _rank_sentences(question, lines, chosen):
    """Combine model votes with local lexical specificity and answer type."""
    from collections import Counter
    from math import log
    query = set(terms(question))
    bags = [set(terms(line)) for line in lines]
    counts = Counter(t for bag in bags for t in bag)
    numeric = re.search(r"\b(bao lau|bao nhieu|may (ngay|gio|phut)|muc phi|toi da|toi thieu)\b",
                        normalize(question))
    scores = []
    for line, bag in zip(lines, bags):
        gain = sum((2 if "_" in t else 1) * log(1 + len(lines)/counts[t])
                   for t in sorted(query & bag))
        scores.append(gain + 2 * (line in chosen) + (2 if numeric and re.search(r"\d", line) else 0))
    return scores


def fixed_selection(question, lines):
    q = normalize(question)
    multiple = re.search(r"\b(so sanh|phan biet|va|khac nhau|cac buoc|quy trinh)\b", q)
    rows = [i for i, line in enumerate(lines) if " · " in line]
    subject = q.replace("ma qr ", "ma ")
    matches = [i for i in rows if normalize(lines[i].split(" · ")[0].split(":")[-1]) in subject]
    if len(matches) == 1 and len(rows) > 1 and not multiple:
        return matches
    if len(lines) <= 2 or re.search(r"\b(cac buoc|quy trinh)\b", q):
        return range(len(lines))
    return None


def deterministic_answer(question, source):
    """Only skip inference when every valid selection renders identically."""
    for block in source.split("\n\n"):
        lines = candidates(block)
        if fixed_selection(question, lines) is not None:
            continue
        # contextualize expands any nonempty choice to this entire paragraph.
        if len(lines) > 5 or len(block.splitlines()) != 1 or " · " in block:
            return None
    return complete_selection(question, source, source)


def _select_block(question, lines, chosen):
    fixed = fixed_selection(question, lines)
    if fixed is not None:
        return fixed
    rows = [i for i, line in enumerate(lines) if " · " in line]
    scores = _rank_sentences(question, lines, chosen)
    top = max(range(len(lines)), key=scores.__getitem__)
    keep = {i for i, line in enumerate(lines) if line in chosen}
    if not keep or len(keep) == len(lines):
        keep = {i for i, score in enumerate(scores) if score >= max(scores) * .55}
    keep.add(top)
    # Keep nearby conditions and referents. Never splice a table row into prose.
    for i in sorted(keep):
        if i in rows:
            continue
        if i and i-1 not in rows and (
            re.match(r"(nếu|khi|trước khi|từ lần|trường hợp)\b", lines[i-1], re.I)
            or re.match(r"(sau đó|điều này|khi đó|với|từ lần|ngược lại|tuy nhiên|vì vậy|do đó)\b", lines[i], re.I)
        ):
            keep.add(i-1)
        if i+1 < len(lines) and i+1 not in rows and re.match(
            r"(nếu|từ lần|sau thời gian|ngoại trừ|tuy nhiên|trừ khi|sau đó|lưu ý|không được)\b",
            lines[i+1], re.I
        ):
            keep.add(i+1)
    return sorted(keep)


def complete_selection(question, source, selection, *, preserve_context=True):
    """Render verbatim evidence in document order, preserving compound answers."""
    if not selection:
        return source
    chosen = set(selection.splitlines())
    output = []
    for block in source.split("\n\n"):
        lines = candidates(block)
        if lines:
            ids = _select_block(question, lines, chosen)
            if preserve_context:
                ids = contextualize(question, block, ids)
            output.append("\n".join(lines[i] for i in ids) if len(ids) < len(lines) else block)
    return "\n\n".join(output)


def contextualize(question, block, ids):
    """Keep short supporting paragraphs intact. Table rows stand alone."""
    keep = set(ids)
    lines = candidates(block)
    if keep and all(" · " in lines[i] for i in keep):
        return sorted(keep)
    offset = 0
    query = set(terms(question))
    for paragraph in block.splitlines():
        sentences = candidates(paragraph)
        span = set(range(offset, offset + len(sentences)))
        offset += len(sentences)
        if " · " in paragraph or len(sentences) > 5:
            continue
        phrases = {t for t in query.intersection(terms(paragraph)) if "_" in t}
        if span & keep or len(phrases) >= 2:
            keep.update(span)
    return sorted(keep)
