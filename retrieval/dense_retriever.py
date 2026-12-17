from threading import Lock
from embedding.embedder import E5
from vectorstore.index import build_index


class Dense:
    def __init__(self, texts):
        self.lock = Lock()
        self.encoder = E5()
        self.db = build_index(self.encoder, texts)

    def rank(self, query):
        with self.lock:
            vector = self.encoder.encode(["query: " + query])[0]
            return [p.id for p in self.db.query_points("help", query=vector, limit=10).points]
