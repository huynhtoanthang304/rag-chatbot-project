import re
from core.telemetry import span, annotate
from ingestion.chunking.sections import chunks
from scoring.rrf import fuse
from reranking.cross_encoder import CrossReranker
from reranking.reranker import weighted
from .dense_retriever import Dense
from .sparse_retriever import SparseRetriever, normalize, terms


class Search:
    def __init__(self, index, mode="bm25", corpus="all", *, scope="current"):
        if scope not in {"baseline", "v2", "current"}:
            raise ValueError("Unknown scope policy")
        self.scope = scope
        if mode not in ("bm25", "hybrid", "rerank", "cross"):
            raise ValueError("Select bm25, hybrid, rerank or cross")
        self.mode = mode
        self.docs = list(chunks(index, corpus))
        self.corpus = corpus
        headings = [d["title"] + ". " + ", ".join(d["keywords"]) for d in self.docs]
        texts = [h + ". " + doc["text"] for h, doc in zip(headings, self.docs)]
        self.heading = [set(terms(h if doc["keywords"] else text)) for h, doc, text in zip(headings, self.docs, texts)]
        self.title_terms = [set(terms(d["title"])) for d in self.docs]
        self.sparse = SparseRetriever(texts)
        self.dense = Dense(texts) if mode != "bm25" else None
        self.cross = CrossReranker() if mode == "cross" else None

    def rankings(self, question):
        with span("bm25"):
            sparse = self.sparse.rank(question)
        if sparse:
            annotate(bm25_top=round(self.sparse.bm25.score_document(
                sparse[0],sorted(set(terms(question)) & self.sparse.bm25.idf.keys())),4))
        if not self.dense:
            return {"bm25": sparse}
        with span("dense"):
            dense = self.dense.rank(question)
        with span("rerank"):
            fused = fuse(sparse, dense)
            reranked = weighted(terms(question), sparse, dense, fused, self.title_terms)
        ranks = {"bm25": sparse, "dense": dense, "hybrid": fused, "rerank": reranked}
        if self.cross:
            with span("cross"), self.dense.lock:
                ranks["cross"] = self.cross.rank(question, self.docs, fused)
        return ranks

    def lookup(self, question, ranks=None):
        if re.search(r"\b(?:chi tieu|da chi|chi bao nhieu|tong chi|so du cua toi|(?:fm|hd) ?[0-9]{4,})\b", normalize(question)):
            return None
        if re.search(r"\b(lai suat|ty gia|co phieu|vay von|bao hiem|gia vang)\b", normalize(question)):
            return None
        ranking = (ranks or self.rankings(question))[self.mode]
        if not ranking:
            return None
        idx = ranking[0]
        if self.scope != "baseline" and not self.in_scope(question, idx):
            return None
        match = set(terms(question)) & self.heading[idx]
        # Shared time words alone do not establish a financial topic.
        generic = {"thoi", "ngay", "gio", "thang", "nam", "nay", "mai", "sau", "truoc", "ra", "di", "den"}
        if not any("_" not in t and t not in generic for t in match):
            return None
        if len(match) >= 2 or match & {"ekyc", "otp", "qr", "cccd", "csv"}:
            return self.docs[idx]
        return None

    def in_scope(self, question, idx):
        q = normalize(question)
        if self.scope == "current" and unsupported_intent(q):
            return False
        if re.search(r"\b(vay (tien|tin chap|the chap|tra gop)|khoan vay|tin dung|"
                     r"dau tu|chung khoan|tien ao|bitcoin|ngoai te|du bao|dat ve)\b", q):
            return False
        # Score scale is calibrated only for the full FinMate BM25 index.
        if self.mode != "bm25" or self.corpus != "all":
            return True
        tokens = set(terms(question))
        bm = self.sparse.bm25
        score = bm.score_document(idx, sorted(tokens & bm.idf.keys()))
        words = {t for t in tokens if "_" not in t and not t.isdigit()}
        unknown = words - bm.idf.keys()
        if len(words) <= 2 and not unknown and words <= self.heading[idx]:
            return True
        if score < 8 or len(unknown) >= 2 and score < 14:
            return False
        return not unknown or len(unknown) * 2 < len(words)


# Policies for services absent from the simulated knowledge base. A request
# for a personal record is different from asking how to view one in the app.
OTHER_SERVICES = re.compile(
    r"\b(tiet kiem|tien gui|chung chi (quy|tien gui)|trai phieu|tra gop|"
    r"dat xe|goi xe|cuoc xe|ve (tau|xe|may bay)|khach san|du lich|"
    r"thue (thu nhap|ca nhan|doanh nghiep|gtgt)|nop thue|hai quan|"
    r"tich diem|doi diem|hoan diem|dam bay|the game|api|webhook|sdk)\b"
)
PERSONAL_RECORD = re.compile(
    r"\b(so du|lich su giao dich|sao ke|han muc con lai) (thuc te|hien tai|cua (minh|em|toi))\b"
    r"|\b(kiem tra ho|tra giup|doc giup|cho (minh|em|toi) xin) (so du|sao ke|lich su giao dich)\b"
)


def unsupported_intent(q):
    if OTHER_SERVICES.search(q):
        return True
    guidance = re.search(r"\b(o dau|muc nao|huong dan|cach xem|lam sao|the nao)\b", q)
    return bool(PERSONAL_RECORD.search(q) and not guidance)
