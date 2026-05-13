from typing import List, Dict
from rank_bm25 import BM25Okapi
from app.storage.chroma_client import VectorStore


class HybridRetriever:
    def __init__(self, vector_store: VectorStore):
        self.vs = vector_store

    def retrieve(self, query: str, client_id: str = None, n_results: int = 6) -> List[Dict]:
        # Fetch more candidates to ensure diversity after filtering
        fetch_k = n_results * 3
        vector_results = self.vs.search(query, n_results=fetch_k)

        if client_id:
            vector_results = [r for r in vector_results if r["metadata"]["client_id"] == client_id]

        if not vector_results:
            return []

        # BM25 re-ranking on the candidate set
        corpus = [r["text"] for r in vector_results]
        tokenized_corpus = [doc.lower().split() for doc in corpus]
        bm25 = BM25Okapi(tokenized_corpus)
        bm25_scores = bm25.get_scores(query.lower().split())

        # Normalize vector distances → similarity (lower L2 distance = higher similarity)
        distances = [r["score"] for r in vector_results]
        max_d = max(distances) if distances else 1.0
        if max_d == 0:
            max_d = 1.0

        # Normalize BM25 scores to [0,1]
        max_bm25 = max(bm25_scores) if max(bm25_scores) > 0 else 1.0

        for i, r in enumerate(vector_results):
            # Chroma cosine distance is in [0,2]; normalize to [0,1] similarity
            vec_sim = max(0.0, 1.0 - r["score"] / 2.0)
            bm25_sim = bm25_scores[i] / max_bm25 if max_bm25 > 0 else 0.0
            # 60% vector similarity, 40% BM25 keyword match
            r["hybrid_score"] = 0.6 * vec_sim + 0.4 * bm25_sim

        sorted_results = sorted(vector_results, key=lambda x: x["hybrid_score"], reverse=True)
        return sorted_results[:n_results]
