import chromadb
from chromadb.utils import embedding_functions
import os
from typing import List, Dict
from ledgermind.backend.app.ingest.chunking import Chunk

CHROMA_DATA_PATH = "data/chroma"

class VectorStore:
    def __init__(self, api_key: str = None):
        self.client = chromadb.PersistentClient(path=CHROMA_DATA_PATH)
        api_key = api_key or os.getenv("OPENAI_API_KEY")
        if api_key:
            self.embedding_fn = embedding_functions.OpenAIEmbeddingFunction(
                api_key=api_key,
                model_name="text-embedding-3-small"
            )
        else:
            print("WARNING: OPENAI_API_KEY not found. Using default embedding function (all-MiniLM-L6-v2).")
            self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
            
        self.collection = self.client.get_or_create_collection(
            name="client_docs",
            embedding_function=self.embedding_fn
        )

    def add_chunks(self, chunks: List[Chunk]):
        ids = [c.id for c in chunks]
        texts = [c.text for c in chunks]
        metadatas = [c.metadata for c in chunks]
        
        # Chroma expects metadatas to be flat dicts with simple types
        self.collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas
        )

    def search(self, query: str, n_results: int = 6) -> List[Dict]:
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        formatted_results = []
        for i in range(len(results["ids"][0])):
            formatted_results.append({
                "id": results["ids"][0][i],
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "score": results["distances"][0][i] if "distances" in results else 0
            })
        return formatted_results
