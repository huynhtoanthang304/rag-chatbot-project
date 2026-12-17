from config.settings import ROOT
from core.telemetry import annotate


class CrossReranker:
    def __init__(self):
        from sentence_transformers import CrossEncoder
        self.cross = CrossEncoder(str(ROOT / ".models/reranker"), device="cpu", local_files_only=True)


    def rank(self, question, docs, fused):
        shortlist = fused[:5]
        pairs = [(question, docs[i]["title"] + "\n" + docs[i]["text"]) for i in shortlist]
        predictions = self.cross.predict(pairs, batch_size=5, show_progress_bar=False)
        by_id = dict(zip(shortlist, predictions, strict=True))
        if by_id:
            annotate(rerank_top=round(float(max(by_id.values())),4))
        return sorted(shortlist, key=by_id.get, reverse=True) + fused[5:]
