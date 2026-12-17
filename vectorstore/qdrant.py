def create(size):
    from qdrant_client import QdrantClient, models
    db = QdrantClient(":memory:")
    db.create_collection("help", vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE))
    return db
