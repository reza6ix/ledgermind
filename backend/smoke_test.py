from app.storage.chroma_client import VectorStore
from app.retrieval.hybrid import HybridRetriever
import os

vs = VectorStore()
retriever = HybridRetriever(vs)
query = "concentration risk"
results = retriever.retrieve(query, n_results=3)

print(f"Results for '{query}':")
for r in results:
    print(f"Score: {r['bm25_score']:.2f}, ID: {r['metadata']['source_id']}")
    print(f"Text: {r['text'][:100]}...")
