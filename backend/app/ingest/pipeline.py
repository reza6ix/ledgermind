import os
import json
from typing import List
from pypdf import PdfReader
from ledgermind.backend.app.ingest.chunking import chunk_text, Chunk

def load_pdf(file_path: str) -> str:
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text

def load_markdown(file_path: str) -> str:
    with open(file_path, "r") as f:
        return f.read()

def load_json(file_path: str) -> str:
    with open(file_path, "r") as f:
        data = json.load(f)
        return json.dumps(data, indent=2)

def process_client_docs(client_id: str, client_dir: str) -> List[Chunk]:
    all_chunks = []
    for filename in os.listdir(client_dir):
        file_path = os.path.join(client_dir, filename)
        source_id = f"{client_id}:{filename}"
        
        if filename.endswith(".pdf"):
            text = load_pdf(file_path)
        elif filename.endswith(".md"):
            text = load_markdown(file_path)
        elif filename.endswith(".json"):
            text = load_json(file_path)
        else:
            continue
            
        chunks = chunk_text(text, source_id, client_id)
        all_chunks.extend(chunks)
        
    return all_chunks

def run_pipeline(data_dir: str):
    all_chunks = []
    for client_id in os.listdir(data_dir):
        client_dir = os.path.join(data_dir, client_id)
        if os.path.isdir(client_dir):
            print(f"Processing client {client_id}...")
            chunks = process_client_docs(client_id, client_dir)
            all_chunks.extend(chunks)
    return all_chunks
