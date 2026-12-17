from embedding.batch_embed import batches
from .qdrant import create


def build_index(encoder, texts):
    from qdrant_client import models
    db = None
    for offset, vectors in batches(encoder, texts):
        if db is None:
            db = create(len(vectors[0]))
        db.upsert("help", [models.PointStruct(id=offset+i, vector=v) for i, v in enumerate(vectors)])
    if db is None:
        raise ValueError("Empty corpus")
    return db
