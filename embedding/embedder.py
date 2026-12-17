from config.settings import ROOT


class E5:
    def __init__(self):
        import torch
        from sentence_transformers import SentenceTransformer
        torch.set_num_threads(min(4, torch.get_num_threads()))
        self.model = SentenceTransformer(str(ROOT / ".models/e5"), device="cpu", local_files_only=True)

    def encode(self, texts):
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()
