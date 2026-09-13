"""
Vector similarity search abstraction.

Local development  (VECTOR_SEARCH_STRATEGY=local):
    Loads all food embeddings into memory and computes cosine similarity in Python.
    Works with any MongoDB instance — no Atlas required.
    Fine for ~500–5000 foods (the MVP dataset size).

Production        (VECTOR_SEARCH_STRATEGY=atlas):
    Uses MongoDB Atlas $vectorSearch aggregation pipeline.
    Requires a vectorSearch index on food_embeddings.embedding (dimension=384).
    Zero code change in the application — only the strategy env var changes.

To add a new strategy (e.g. Pinecone, Weaviate):
    1. Subclass VectorSearchProvider
    2. Implement search()
    3. Add to get_vector_search_provider()
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import numpy as np
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class SimilarFood:
    food_id: str
    food_name: str
    similarity_score: float   # 0.0 – 1.0 (cosine similarity)


class VectorSearchProvider(ABC):
    @abstractmethod
    async def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        min_similarity: float | None = None,
    ) -> list[SimilarFood]:
        """Return top_k most similar foods by cosine similarity."""
        ...


class LocalCosineSearch(VectorSearchProvider):
    """
    Pure Python cosine similarity over all food embeddings.
    Loads from MongoDB into memory on first call.
    For MVP scale (≤5000 foods) this is fast enough (<50ms).
    """

    async def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        min_similarity: float | None = None,
    ) -> list[SimilarFood]:
        from app.db.models import FoodEmbedding

        threshold = min_similarity if min_similarity is not None else settings.embedding_similarity_threshold

        # Load all embeddings from MongoDB
        all_docs = await FoodEmbedding.find_all().to_list()

        if not all_docs:
            return []

        query_vec = np.array(query_embedding, dtype=np.float32)
        query_norm = np.linalg.norm(query_vec)
        if query_norm == 0:
            return []

        results = []
        for doc in all_docs:
            doc_vec = np.array(doc.embedding, dtype=np.float32)
            doc_norm = np.linalg.norm(doc_vec)
            if doc_norm == 0:
                continue
            score = float(np.dot(query_vec, doc_vec) / (query_norm * doc_norm))
            if score >= threshold:
                results.append(SimilarFood(
                    food_id=doc.food_id,
                    food_name=doc.food_name,
                    similarity_score=round(score, 4),
                ))

        results.sort(key=lambda x: x.similarity_score, reverse=True)
        return results[:top_k]


class AtlasVectorSearch(VectorSearchProvider):
    """
    MongoDB Atlas $vectorSearch aggregation.
    Requires a vectorSearch index named 'food_vector_index' on food_embeddings collection.
    Index config (create in Atlas UI or via API):
        {
          "fields": [{
            "type": "vector",
            "path": "embedding",
            "numDimensions": 384,
            "similarity": "cosine"
          }]
        }
    """

    async def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        min_similarity: float | None = None,
    ) -> list[SimilarFood]:
        from app.db.database import get_client

        threshold = min_similarity if min_similarity is not None else settings.embedding_similarity_threshold

        client = get_client()
        db = client[settings.mongodb_db_name]
        collection = db["food_embeddings"]

        pipeline = [
            {
                "$vectorSearch": {
                    "index": "food_vector_index",
                    "path": "embedding",
                    "queryVector": query_embedding,
                    "numCandidates": top_k * 10,
                    "limit": top_k,
                }
            },
            {
                "$project": {
                    "food_id": 1,
                    "food_name": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
            {
                "$match": {"score": {"$gte": threshold}}
            }
        ]

        results = []
        async for doc in collection.aggregate(pipeline):
            results.append(SimilarFood(
                food_id=doc["food_id"],
                food_name=doc["food_name"],
                similarity_score=round(doc["score"], 4),
            ))

        return results


def get_vector_search_provider() -> VectorSearchProvider:
    strategy = settings.vector_search_strategy
    if strategy == "local":
        logger.debug("vector_search_strategy", strategy="local (cosine in Python)")
        return LocalCosineSearch()
    elif strategy == "atlas":
        logger.debug("vector_search_strategy", strategy="atlas ($vectorSearch)")
        return AtlasVectorSearch()
    else:
        raise ValueError(f"Unknown vector search strategy: {strategy!r}")
