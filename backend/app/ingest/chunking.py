import uuid
from typing import List
from pydantic import BaseModel

class Chunk(BaseModel):
    id: str
    text: str
    metadata: dict

def chunk_text(text: str, source_id: str, client_id: str, chunk_size: int = 500, overlap: int = 50) -> List[Chunk]:
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk_text = text[start:end]
        chunks.append(Chunk(
            id=str(uuid.uuid4()),
            text=chunk_text,
            metadata={
                "source_id": source_id,
                "client_id": client_id,
                "chunk_index": len(chunks)
            }
        ))
        start += (chunk_size - overlap)
    return chunks
