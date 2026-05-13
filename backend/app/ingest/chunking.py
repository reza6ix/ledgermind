import uuid
from typing import List
from pydantic import BaseModel

class Chunk(BaseModel):
    id: str
    text: str
    metadata: dict

def chunk_text(text: str, source_id: str, client_id: str, chunk_size: int = 500, overlap: int = 100) -> List[Chunk]:
    """Chunk text with character-based sliding window. source_id = 'H000:filename.pdf'"""
    text = text.strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end]
        if len(chunk.strip()) > 30:  # skip near-empty chunks
            chunks.append(Chunk(
                id=str(uuid.uuid4()),
                text=chunk,
                metadata={
                    "source_id": source_id,
                    "client_id": client_id,
                    "chunk_index": len(chunks),
                }
            ))
        start += (chunk_size - overlap)
        if start >= len(text):
            break
    return chunks
