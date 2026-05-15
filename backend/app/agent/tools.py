import os
import json
import subprocess
import tempfile
from typing import List, Dict, Any
from app.storage.chroma_client import VectorStore
from app.retrieval.hybrid import HybridRetriever

# Module-level singletons — initialized once at import time
_vs = VectorStore()
_retriever = HybridRetriever(_vs)

def _get_retriever():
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


_CHART_SENTINEL = "<<__LM_CHARTS__>>"

SANDBOX_PREAMBLE = '''import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
try:
    import seaborn as sns
    _sns_style = "seaborn-v0_8-darkgrid"
    try:
        plt.style.use(_sns_style)
    except Exception:
        pass
except ImportError:
    pass
import json, os, math, statistics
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

# Appended after user code — captures any open matplotlib figures as base64 PNG
_SANDBOX_POSTAMBLE = '''
import base64 as _b64, io as _io
_charts = []
try:
    for _fnum in plt.get_fignums():
        _fig = plt.figure(_fnum)
        _buf = _io.BytesIO()
        _fig.savefig(_buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
        _buf.seek(0)
        _charts.append(_b64.b64encode(_buf.read()).decode("ascii"))
        plt.close(_fig)
except Exception as _e:
    pass
if _charts:
    import json as _json
    print("''' + _CHART_SENTINEL + '''" + _json.dumps(_charts))
'''


def run_python(code: str) -> str:
    """Execute Python code in a sandboxed subprocess. Returns JSON with stdout + base64 charts."""
    full_code = SANDBOX_PREAMBLE + "\n" + code + "\n" + _SANDBOX_POSTAMBLE

    with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
        f.write(full_code)
        tmp_path = f.name

    try:
        env = os.environ.copy()
        env["DATA_DIR"] = os.getenv("DATA_DIR", "data/clients")
        result = subprocess.run(
            ["python3", tmp_path],
            capture_output=True, text=True, timeout=15,
            env=env, cwd=os.getcwd(),
        )
        raw_out = result.stdout

        # Separate stdout from chart data
        charts = []
        if _CHART_SENTINEL in raw_out:
            parts = raw_out.split(_CHART_SENTINEL, 1)
            stdout_text = parts[0].strip()
            try:
                charts = json.loads(parts[1].strip())
            except Exception:
                charts = []
        else:
            stdout_text = raw_out.strip()

        if result.stderr.strip():
            stdout_text += f"\nSTDERR: {result.stderr.strip()}"
        if not stdout_text and result.returncode != 0:
            stdout_text = f"Execution failed (exit code {result.returncode})"

        # Return structured JSON so execute_tools can extract charts
        return json.dumps({
            "stdout": stdout_text or "(no output)",
            "charts": charts,
        })
    except subprocess.TimeoutExpired:
        return json.dumps({"stdout": "Error: Code execution timed out after 15 seconds.", "charts": []})
    except Exception as e:
        return json.dumps({"stdout": f"Error executing Python: {str(e)}", "charts": []})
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


def update_client_record(client_id: str, updates: dict) -> str:
    """
    Update one or more fields in a household's contact_record.json.
    Use this when the advisor mentions a change — new meeting date, updated AUM,
    changed risk tolerance, new portfolio allocation, etc.
    Returns the updated record.
    """
    data_dir = os.getenv("DATA_DIR", "data/clients")
    path = os.path.join(data_dir, client_id, "contact_record.json")
    if not os.path.exists(path):
        return f"Client {client_id} not found."
    with open(path) as f:
        record = json.load(f)
    record.update(updates)
    with open(path, "w") as f:
        json.dump(record, f, indent=2)
    updated_fields = list(updates.keys())
    return f"Updated {client_id}: {', '.join(updated_fields)}. New values: {json.dumps({k: record[k] for k in updated_fields}, indent=2)}"


def save_meeting_note(client_id: str, content: str, title: str = "") -> str:
    """
    Save a new meeting note as a Markdown file for a household.
    Use this after discussing a client to record what was covered — action items,
    decisions, topics discussed. The note is automatically indexed and becomes
    searchable immediately.
    """
    from datetime import datetime
    from app.storage.chroma_client import VectorStore
    from app.retrieval.hybrid import HybridRetriever
    from app.ingest.pipeline import process_client_docs

    data_dir = os.getenv("DATA_DIR", "data/clients")
    client_dir = os.path.join(data_dir, client_id)
    if not os.path.isdir(client_dir):
        return f"Client {client_id} not found."

    today = datetime.now().strftime("%Y-%m-%d")
    safe_title = title.replace(" ", "_").lower() if title else "note"
    filename = f"meeting_note_{safe_title}_{today}.md"
    filepath = os.path.join(client_dir, filename)

    # Write the note
    full_content = f"# Meeting Note: {title or 'Ad-hoc'}\nDate: {today}\nHousehold: {client_id}\n\n{content}\n"
    with open(filepath, "w") as f:
        f.write(full_content)

    # Also update last_meeting_date in the contact record
    record_path = os.path.join(client_dir, "contact_record.json")
    if os.path.exists(record_path):
        with open(record_path) as f:
            record = json.load(f)
        record["last_meeting_date"] = today
        with open(record_path, "w") as f:
            json.dump(record, f, indent=2)

    # Reindex so the new note is immediately searchable
    global _vs, _retriever
    collection = _vs.collection
    existing = collection.get(where={"client_id": client_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
    new_chunks = process_client_docs(client_id, client_dir)
    if new_chunks:
        _vs.add_chunks(new_chunks)

    return f"Saved meeting note '{filename}' for {client_id}. Updated last_meeting_date to {today}. Document is now indexed and searchable."


TOOLS = {
    "search_documents": search_documents,
    "run_python": run_python,
    "list_clients": list_clients,
    "get_client_record": get_client_record,
    "update_client_record": update_client_record,
    "save_meeting_note": save_meeting_note,
}


def _tool(name: str, description: str, properties: dict, required: list = None):
    """Build an OpenAI-format tool schema compatible with Groq/LangChain."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required or [],
            }
        }
    }


def get_tool_schemas():
    return [
        _tool(
            "search_documents",
            "Search client documents (meeting notes, statements, tax returns, insurance). "
            "Returns text chunks with citations [H000:filename]. "
            "Call before answering factual questions. Filter by client_id (e.g. 'H002') for one household.",
            {
                "query": {"type": "string", "description": "Search query text."},
                "client_id": {"type": "string", "description": "Optional household ID filter, e.g. 'H002'."}
            },
            required=["query"]
        ),
        _tool(
            "run_python",
            "Execute Python for quantitative analysis. "
            "get_all_clients() returns all records; get_client(id) returns one. "
            "numpy(np), pandas(pd), math, statistics, datetime available. "
            "MUST print() the final result — stdout is captured.",
            {"code": {"type": "string", "description": "Self-contained Python that print()s its result."}},
            required=["code"]
        ),
        _tool(
            "list_clients",
            "List all household IDs, names, AUM, last meeting dates, risk profiles.",
            {}
        ),
        _tool(
            "get_client_record",
            "Get the full JSON contact record for a specific household.",
            {"client_id": {"type": "string", "description": "Household ID, e.g. 'H001'."}},
            required=["client_id"]
        ),
        _tool(
            "update_client_record",
            "Update fields in a household's contact record. Use when the advisor mentions a change: "
            "'record that I just met with them', 'their AUM changed to X', 'update risk tolerance to aggressive'. "
            "Fields: aum (float), last_meeting_date (YYYY-MM-DD), risk_tolerance, "
            "portfolio (dict with stocks/bonds/cash as 0-1 fractions), target_withdrawal_rate.",
            {
                "client_id": {"type": "string", "description": "Household ID, e.g. 'H001'."},
                "updates": {"type": "object", "description": "Dict of fields to update, e.g. {\"last_meeting_date\": \"2026-05-15\", \"aum\": 1300000}"}
            },
            required=["client_id", "updates"]
        ),
        _tool(
            "save_meeting_note",
            "Save a new meeting note for a household as a searchable Markdown file. "
            "Use after discussing action items, decisions, or topics with the advisor. "
            "Automatically updates last_meeting_date and re-indexes the document.",
            {
                "client_id": {"type": "string", "description": "Household ID, e.g. 'H001'."},
                "content": {"type": "string", "description": "Full meeting note content in Markdown."},
                "title": {"type": "string", "description": "Short title, e.g. 'Q2 Review' or 'Retirement Planning Call'."}
            },
            required=["client_id", "content"]
        ),
    ]
