import re
from retrieval.sparse_retriever import normalize

def preserves_conditions(answer, source):
    """Keep explicit sequencing, prerequisites and exceptions in their source clauses."""
    marker = r"\b(?:nếu|khi|sau|trước|trừ|chỉ|đến khi|kể từ|miễn là|ngoại trừ|trong vòng|từ lần)\b"

    def clauses(text):
        sentences = re.split(r"(?<=[.!?])\s+|\n+", text.casefold())
        return [" ".join(s.split()).rstrip(".!?") for s in sentences if re.search(marker, s)]

    return clauses(answer) == clauses(source)



def supported(answer, source):
    # This heuristic does not guarantee semantic consistency.
    words, ref = (set(normalize(s).split()) for s in (answer, source))
    numbers = r"\d+(?:[.,]\d+)*"
    return not (not words or re.findall(numbers, answer) != re.findall(numbers, source)
            or not preserves_conditions(answer, source)
            or ("khong" in words) != ("khong" in ref)
            or len(words & ref) < max(.8 * len(words), .65 * len(ref))
            or len(answer) > len(source) * 1.5)
