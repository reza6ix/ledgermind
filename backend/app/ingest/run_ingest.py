import os
from dotenv import load_dotenv
from ledgermind.backend.app.ingest.pipeline import run_pipeline
from ledgermind.backend.app.storage.chroma_client import VectorStore

load_dotenv()

def main():
    data_dir = "data/clients"
    print(f"Starting ingestion from {data_dir}...")
    
    chunks = run_pipeline(data_dir)
    print(f"Total chunks generated: {len(chunks)}")
    
    vs = VectorStore()
    vs.add_chunks(chunks)
    print("Ingestion complete. Chunks added to ChromaDB.")

if __name__ == "__main__":
    main()
