import os
from dotenv import load_dotenv
from app.ingest.pipeline import run_pipeline
from app.storage.chroma_client import VectorStore

load_dotenv()

def main():
    data_dir = os.getenv("DATA_DIR", "data/clients")
    print(f"Starting ingestion from {data_dir}...")

    chunks = run_pipeline(data_dir)
    print(f"Total chunks generated: {len(chunks)}")

    vs = VectorStore()
    vs.add_chunks(chunks)
    final = vs.collection.count()
    print(f"Ingestion complete. Chunks in ChromaDB: {final}")

if __name__ == "__main__":
    main()
