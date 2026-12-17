import re
import unicodedata
from scoring.bm25 import BM25

def normalize(text):
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return " ".join(re.findall("[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


STOP = set("toi minh em oi ban cho hoi la nhung mot duoc bao nhieu lam sao nao co khong vay can gi thi de khi o dau va cach xin giup voi".split())


def terms(text):
    words = [word for word in normalize(text).split() if word not in STOP]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]



class SparseRetriever:
    def __init__(self, texts):
        self.bm25 = BM25([terms(t) for t in texts])

    def rank(self, question):
        scores = self.bm25.score(terms(question))
        return sorted(scores, key=scores.get, reverse=True)
