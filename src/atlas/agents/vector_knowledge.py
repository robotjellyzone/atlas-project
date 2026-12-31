from __future__ import annotations

import hashlib

import pandas as pd


class QdrantKnowledgeAgent:
    """Optional local multilingual review RAG using SentenceTransformers + Qdrant."""
    name = "qdrant_review_knowledge_agent"

    def __init__(self, collection: str = "atlas_olist_reviews", storage: str = "artifacts/qdrant_olist"):
        try:
            from qdrant_client import QdrantClient, models
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError("Install the optional RAG extra: pip install -e '.[rag]'") from exc
        self.models = models
        self.client = QdrantClient(path=storage)
        self.model_name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        self.encoder = SentenceTransformer(self.model_name)
        self.collection = collection
        if not self.client.collection_exists(collection):
            self.client.create_collection(
                collection_name=collection,
                vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
            )

    def index(self, documents: pd.DataFrame) -> int:
        if documents.empty:
            return 0
        existing_count = self.client.count(self.collection, exact=True).count
        if existing_count == len(documents):
            return existing_count
        texts = (
            documents["review_text"].fillna("").astype(str)
            + " Category: " + documents.get("primary_product_category", pd.Series("", index=documents.index)).fillna("").astype(str)
            + " State: " + documents.get("customer_state", pd.Series("", index=documents.index)).fillna("").astype(str)
        ).tolist()
        vectors = self.encoder.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()
        points = []
        for i, (_, row) in enumerate(documents.iterrows()):
            key = "{}:{}".format(row.get("review_id", ""), row.get("order_id", ""))
            point_id = int(hashlib.sha1(str(key).encode()).hexdigest()[:15], 16)
            payload = {
                "review_id": str(row.get("review_id", "")),
                "order_id": str(row.get("order_id", "")),
                "review_text": str(row.get("review_text", ""))[:1200],
                "review_score": None if pd.isna(row.get("review_score")) else float(row.get("review_score")),
                "purchase_date": str(row.get("purchase_date", "")),
                "customer_state": str(row.get("customer_state", "")),
                "product_category": str(row.get("primary_product_category", "")),
                "delivery_delay_days": None if pd.isna(row.get("delivery_delay_days")) else float(row.get("delivery_delay_days")),
            }
            points.append(self.models.PointStruct(id=point_id, vector=vectors[i], payload=payload))
        self.client.upsert(collection_name=self.collection, points=points)
        return len(points)

    def run(self, query: str, documents: pd.DataFrame, top_k: int = 5) -> dict:
        if not 1 <= int(top_k) <= 10:
            raise ValueError("top_k must be between 1 and 10")
        self.index(documents)
        vector = self.encoder.encode(query, normalize_embeddings=True, show_progress_bar=False).tolist()
        hits = self.client.query_points(collection_name=self.collection, query=vector, limit=top_k).points
        matches = [{**hit.payload, "similarity": round(float(hit.score), 4)} for hit in hits]
        return {"agent": self.name, "matches": matches,
                "retrieval_method": f"{self.model_name} multilingual embeddings + local Qdrant cosine search."}
