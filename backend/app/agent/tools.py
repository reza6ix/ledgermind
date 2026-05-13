import os
import json
import subprocess
from typing import List, Dict, Any
from ledgermind.backend.app.storage.chroma_client import VectorStore
from ledgermind.backend.app.retrieval.hybrid import HybridRetriever

vs = VectorStore()
retriever = HybridRetriever(vs)

def search_documents(query: str, client_id: str = None) -> str:
    """Search for relevant document chunks."""
    # If client_id is a name, try to find the ID
    if client_id and not client_id.startswith("H"):
        clients_dir = "data/clients"
        for cid in os.listdir(clients_dir):
            path = os.path.join(clients_dir, cid, "contact_record.json")
            if os.path.exists(path):
                with open(path, "r") as f:
                    data = json.load(f)
                    if client_id.lower() in data["name"].lower():
                        client_id = cid
                        break
    
    results = retriever.retrieve(query, client_id=client_id if client_id and client_id.startswith("H") else None)
    if not results:
        return "No relevant documents found."
    
    output = []
    for r in results:
        source_id = r["metadata"]["source_id"]
        chunk_id = r["id"]
        text = r["text"]
        output.append(f"SOURCE [{source_id}:{chunk_id}]:\n{text}\n")
    
    return "\n---\n".join(output)

def run_python(code: str) -> str:
    """Execute Python code in a subprocess for quantitative analysis."""
    # Prepend utils
    full_code = """
import json
import os
import numpy as np

def get_all_clients():
    clients = []
    clients_dir = "data/clients"
    for client_id in os.listdir(clients_dir):
        path = os.path.join(clients_dir, client_id, "contact_record.json")
        if os.path.exists(path):
            with open(path, "r") as f:
                clients.append(json.load(f))
    return clients

def get_client(client_id):
    path = os.path.join("data/clients", client_id, "contact_record.json")
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return None

""" + code
    
    temp_file = "temp_code.py"
    with open(temp_file, "w") as f:
        f.write(full_code)
    
    try:
        result = subprocess.run(
            ["python3", temp_file],
            capture_output=True,
            text=True,
            timeout=10
        )
        output = result.stdout
        if result.stderr:
            output += f"\nSTDERR: {result.stderr}"
        if not output and result.returncode != 0:
            output = f"Execution failed with exit code {result.returncode}"
        print(f"Python Output: {output}")
        return output
    except Exception as e:
        print(f"Python Error: {str(e)}")
        return f"Error executing Python: {str(e)}"
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

def list_clients() -> str:
    """List all client households with their IDs and AUM."""
    clients_dir = "data/clients"
    output = []
    for client_id in sorted(os.listdir(clients_dir)):
        record_path = os.path.join(clients_dir, client_id, "contact_record.json")
        if os.path.exists(record_path):
            with open(record_path, "r") as f:
                data = json.load(f)
                output.append(f"ID: {client_id}, Name: {data['name']}, AUM: ${data['aum']:,.2f}")
    return "\n".join(output)

def get_client_record(client_id: str) -> str:
    """Get the full contact record for a specific client."""
    record_path = os.path.join("data/clients", client_id, "contact_record.json")
    if os.path.exists(record_path):
        with open(record_path, "r") as f:
            return json.dumps(json.load(f), indent=2)
    return f"Client record for {client_id} not found."

TOOLS = {
    "search_documents": search_documents,
    "run_python": run_python,
    "list_clients": list_clients,
    "get_client_record": get_client_record
}

def get_tool_schemas():
    return [
        {
            "name": "search_documents",
            "description": "Search for relevant document chunks from client files (meeting notes, statements, tax returns). Use this for factual questions about client history, discussions, or holdings details.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query."},
                    "client_id": {"type": "string", "description": "Optional client ID to filter search."}
                },
                "required": ["query"]
            }
        },
        {
            "name": "run_python",
            "description": "Execute Python code for quantitative analysis. The data is stored in 'data/clients/<client_id>/contact_record.json'. You must load these files yourself using the 'json' and 'os' modules. You can use 'os.listdir(\"data/clients\")' to get all client IDs. ALWAYS print the final result so it can be captured.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "The Python code to execute. Must be self-contained and print the result."}
                },
                "required": ["code"]
            }
        },
        {
            "name": "list_clients",
            "description": "List all client households in the system with IDs and AUM.",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        },
        {
            "name": "get_client_record",
            "description": "Get the detailed JSON contact record for a specific client.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "client_id": {"type": "string", "description": "The ID of the client (e.g., 'H001')."}
                },
                "required": ["client_id"]
            }
        }
    ]
