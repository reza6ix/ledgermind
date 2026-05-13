from typing import List, Dict
from rank_bm25 import BM25Okapi
from ledgermind.backend.app.storage.chroma_client import VectorStore

class HybridRetriever:
    def __init__(self, vector_store: VectorStore):
        self.vs = vector_store
        # We'll initialize BM25 on the fly for the relevant client or book
        # In a real app, you might pre-index
        
    def retrieve(self, query: str, client_id: str = None, n_results: int = 6) -> List[Dict]:
        # 1. Vector Search
        vector_results = self.vs.search(query, n_results=n_results * 2)
        
        # Filter by client_id if provided
        if client_id:
            vector_results = [r for r in vector_results if r["metadata"]["client_id"] == client_id]
            
        if not vector_results:
            return []
            
        # 2. BM25 Re-ranking
        corpus = [r["text"] for r in vector_results]
        tokenized_corpus = [doc.lower().split() for doc in corpus]
        bm25 = BM25Okapi(tokenized_corpus)
        
        tokenized_query = query.lower().split()
        bm25_scores = bm25.get_scores(tokenized_query)
        
        # Combine scores (simple weighted average or just use BM25 to re-rank vector results)
        for i, score in enumerate(bm25_scores):
            # Normalize vector score (Chroma returns distances, so lower is better)
            # We'll just use BM25 to re-sort the vector results for this demo
            vector_results[i]["bm25_score"] = score
            
        sorted_results = sorted(vector_results, key=lambda x: x["bm25_score"], reverse=True)
        
        return sorted_results[:n_results]
