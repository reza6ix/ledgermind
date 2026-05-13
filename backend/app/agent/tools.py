import os
import json
import subprocess
import tempfile
from typing import List, Dict, Any
from app.storage.chroma_client import VectorStore
from app.retrieval.hybrid import HybridRetriever

# Lazy singletons
_vs = None
_retriever = None

def _get_retriever():
    global _vs, _retriever
    if _vs is None:
        _vs = VectorStore()
        _retriever = HybridRetriever(_vs)
    return _retriever


def search_documents(query: str, client_id: str = None) -> str:
    """Search for relevant document chunks from client files."""
    retriever = _get_retriever()
    data_dir = os.getenv("DATA_DIR", "data/clients")

    if client_id and not client_id.upper().startswith("H"):
        for cid in os.listdir(data_dir):
            path = os.path.join(data_dir, cid, "contact_record.json")
            if os.path.exists(path):
                with open(path) as f:
                    data = json.load(f)
                if client_id.lower() in data.get("name", "").lower():
                    client_id = cid
                    break

    # Validate client_id — reject non-household values like "all"
    if client_id and client_id.upper().startswith("H") and len(client_id) == 4:
        normalized_id = client_id.upper()
    else:
        normalized_id = None
    results = retriever.retrieve(query, client_id=normalized_id, n_results=5)

    if not results:
        return "No relevant documents found."

    output = []
    for r in results:
        source_id = r["metadata"]["source_id"]
        hid = r["metadata"]["client_id"]
        filename = source_id.split(":", 1)[-1] if ":" in source_id else source_id
        text = r["text"]
        score = r.get("hybrid_score", 0)
        output.append(f"[{hid}:{filename}] (score={score:.3f}):\n{text}\n")

    return "\n---\n".join(output)


SANDBOX_PREAMBLE = '''import json, os, math, statistics
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

_DATA_DIR = os.getenv("DATA_DIR", "data/clients")

def get_all_clients():
    clients = []
    if not os.path.isdir(_DATA_DIR):
        return clients
    for cid in sorted(os.listdir(_DATA_DIR)):
        path = os.path.join(_DATA_DIR, cid, "contact_record.json")
        if os.path.exists(path):
            with open(path) as f:
                clients.append(json.load(f))
    return clients

def get_client(client_id):
    path = os.path.join(_DATA_DIR, client_id, "contact_record.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None

'''


def run_python(code: str) -> str:
    """Execute Python code in a sandboxed subprocess for quantitative analysis."""
    full_code = SANDBOX_PREAMBLE + "\n" + code

    with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
        f.write(full_code)
        tmp_path = f.name

    try:
        env = os.environ.copy()
        env["DATA_DIR"] = os.getenv("DATA_DIR", "data/clients")
        result = subprocess.run(
            ["python3", tmp_path],
            capture_output=True, text=True, timeout=10,
            env=env, cwd=os.getcwd(),
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            output += f"\nSTDERR: {result.stderr.strip()}"
        if not output and result.returncode != 0:
            output = f"Execution failed (exit code {result.returncode})"
        return output or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Code execution timed out after 10 seconds."
    except Exception as e:
        return f"Error executing Python: {str(e)}"
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def list_clients() -> str:
    """List all client households with IDs, names, AUM, last meeting dates."""
    data_dir = os.getenv("DATA_DIR", "data/clients")
    output = []
    for cid in sorted(os.listdir(data_dir)):
        path = os.path.join(data_dir, cid, "contact_record.json")
        if os.path.exists(path):
            with open(path) as f:
                data = json.load(f)
            output.append(
                f"ID: {cid}, Name: {data['name']}, AUM: ${data['aum']:,.2f}, "
                f"Last Meeting: {data.get('last_meeting_date', 'N/A')}, "
                f"Risk: {data.get('risk_tolerance', 'N/A')}"
            )
    return "\n".join(output)


def get_client_record(client_id: str) -> str:
    """Get the full contact record JSON for a specific household."""
    data_dir = os.getenv("DATA_DIR", "data/clients")
    path = os.path.join(data_dir, client_id, "contact_record.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.dumps(json.load(f), indent=2)
    return f"Client record for {client_id} not found."


TOOLS = {
    "search_documents": search_documents,
    "run_python": run_python,
    "list_clients": list_clients,
    "get_client_record": get_client_record,
}


def get_tool_schemas():
    return [
        {
            "name": "search_documents",
            "description": (
                "Search client documents (meeting notes, statements, tax returns, insurance). "
                "Returns text chunks with source citations [H000:filename]. "
                "ALWAYS call this before answering factual questions. "
                "Filter by client_id (e.g. 'H002') to restrict to one household."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query text."},
                    "client_id": {"type": "string", "description": "Optional household ID filter, e.g. 'H002'."}
                },
                "required": ["query"]
            }
        },
        {
            "name": "run_python",
            "description": (
                "Execute Python in a sandbox for quantitative analysis. "
                "get_all_clients() returns all household JSON records. get_client(id) returns one. "
                "numpy (np), pandas (pd), math, statistics, datetime available. "
                "MUST print() the final result — stdout is captured and returned."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Python code that print()s its result."}
                },
                "required": ["code"]
            }
        },
        {
            "name": "list_clients",
            "description": "List all household IDs, names, AUM values, last meeting dates, and risk profiles.",
            "input_schema": {"type": "object", "properties": {}}
        },
        {
            "name": "get_client_record",
            "description": "Get the full JSON contact record for a specific household.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "client_id": {"type": "string", "description": "Household ID, e.g. 'H001'."}
                },
                "required": ["client_id"]
            }
        },
    ]
