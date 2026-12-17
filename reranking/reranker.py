from core.telemetry import annotate


def weighted(query, sparse, dense, fused, title_terms):
    matched = set(query)
    def rerank_score(i):
        lexical = 1 / (1 + sparse.index(i)) if i in sparse else 0
        semantic = 1 / (1 + dense.index(i)) if i in dense else 0
        title = len(matched & title_terms[i]) / max(len(matched), 1)
        return .55 * lexical + .25 * semantic + .20 * title
    scores = {i:rerank_score(i) for i in fused}
    if scores:
        annotate(rerank_top=round(max(scores.values()),4))
    return sorted(fused, key=scores.get, reverse=True)
