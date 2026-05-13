from ledgermind.backend.app.storage.chroma_client import VectorStore
from ledgermind.backend.app.retrieval.hybrid import HybridRetriever

def main():
    vs = VectorStore()
    retriever = HybridRetriever(vs)
    
    queries = [
        "What did we discuss about retirement timing with the Johnson family?",
        "Which clients have AUM over $1M?",
        "Are there any clients with concentration risk?"
    ]
    
    for q in queries:
        print(f"\nQuery: {q}")
        results = retriever.retrieve(q)
        for r in results:
            print(f"- [{r['metadata']['source_id']}] Score: {r['bm25_score']:.2f}")
            print(f"  {r['text'][:100]}...")

if __name__ == "__main__":
    main()
