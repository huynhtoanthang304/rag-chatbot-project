from collections import Counter
from math import log


class BM25:
    def __init__(self, texts):
        self.freq = [Counter(t) for t in texts]
        df = Counter(term for row in self.freq for term in row)
        self.idf = {t: log(1 + (len(texts) - n + .5) / (n + .5)) for t, n in df.items()}
        self.avg = sum(row.total() for row in self.freq) / len(self.freq)

    def score(self, tokens):
        query = sorted(set(tokens) & self.idf.keys())
        scores = {}
        for i in range(len(self.freq)):
            score = self.score_document(i, query)
            if score:
                scores[i] = score
        return scores

    def score_document(self, idx, query):
        """Score a single document using sorted, known query terms."""
        row = self.freq[idx]
        norm = 1.5 * (.25 + .75 * row.total() / self.avg)
        return sum(self.idf[t] * 2.5 * row[t] / (row[t] + norm) for t in query)
