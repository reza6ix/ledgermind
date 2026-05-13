import re

def verify_citations(text: str) -> bool:
    """Checks if the text contains at least one citation like [doc_id:chunk_id] or [H001:file:id]."""
    # Pattern: [anything:anything:maybe_id]
    pattern = r"\[H\d{3}:[^\]]+\]"
    matches = re.findall(pattern, text)
    if len(matches) > 0:
        return True
    
    # Also check for SOURCE [Hxxx:...] format
    if "SOURCE [" in text:
        return True
        
    return False

def extract_citations(text: str) -> list:
    pattern = r"\[(H\d{3}:[^:]+:[a-f0-9\-]{36})\]"
    return re.findall(pattern, text)
