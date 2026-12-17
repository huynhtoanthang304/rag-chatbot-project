from collections import Counter

def fuse(*rankings):
    scores = Counter()
    for ranking in rankings:
        for rank, idx in enumerate(ranking[:10], 1):
            scores[idx] += 1 / (30 + rank)
    return sorted(scores, key=scores.get, reverse=True)
