import os
import re
import time
import json
import asyncio
from datetime import datetime
from typing import List, Optional, AsyncIterator
from fastapi import FastAPI, HTTPException, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage

load_dotenv()

from app.agent.graph import build_graph
from app.storage.audit_log import log_run, init_db
from fastapi.responses import JSONResponse

app = FastAPI(title="LedgerMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.getenv("DATA_DIR", "data/clients")

init_db()


class HouseholdSummary(BaseModel):
    id: str
    name: str
    aum: float
    last_meeting_date: str
    account_types: List[str]


class ChatRequest(BaseModel):
    message: str
    household_id: Optional[str] = None
    thread_id: str = "default"


class CitationOut(BaseModel):
    household_id: str
    source: str
    snippet: str


class CodeExecution(BaseModel):
    language: str
    code: str
    stdout: str
    charts: List[str] = []  # base64 PNG strings


class InspectorData(BaseModel):
    retrieval: List[dict]
    tool_calls: List[dict]
    latency_ms: float
    tokens: int


class ChatResponse(BaseModel):
    answer: str
    citations: List[CitationOut]
    code_executions: List[CodeExecution]
    inspector: InspectorData


@app.get("/api/households", response_model=List[HouseholdSummary])
async def get_households():
    households = []
    if not os.path.isdir(DATA_DIR):
        return []
    for folder in sorted(os.listdir(DATA_DIR)):
        if not folder.startswith("H"):
            continue
        record_path = os.path.join(DATA_DIR, folder, "contact_record.json")
        if not os.path.exists(record_path):
            continue
        with open(record_path) as f:
            data = json.load(f)
        households.append(HouseholdSummary(
            id=data.get("id", folder),
            name=data.get("name", ""),
            aum=float(data.get("aum", 0)),
            last_meeting_date=data.get("last_meeting_date", ""),
            account_types=data.get("account_types", []),
        ))
    households.sort(key=lambda h: h.aum, reverse=True)
    return households


@app.get("/api/households/{household_id}")
async def get_household(household_id: str):
    record_path = os.path.join(DATA_DIR, household_id, "contact_record.json")
    if not os.path.exists(record_path):
        raise HTTPException(status_code=404, detail=f"Household {household_id} not found")
    with open(record_path) as f:
        return json.load(f)


@app.put("/api/households/{household_id}")
async def update_household(household_id: str, body: dict):
    """
    Update contact_record.json for a household.
    Accepts a partial or full JSON body — only provided keys are updated.
    The structured JSON is read live on every query, so changes are reflected immediately.
    For document changes (PDFs, meeting notes), call POST /api/households/{id}/reindex afterward.
    """
    record_path = os.path.join(DATA_DIR, household_id, "contact_record.json")
    if not os.path.exists(record_path):
        raise HTTPException(status_code=404, detail=f"Household {household_id} not found")

    with open(record_path) as f:
        current = json.load(f)

    # Merge: only update keys that were provided
    current.update(body)

    with open(record_path, "w") as f:
        json.dump(current, f, indent=2)

    return {"status": "ok", "updated": list(body.keys()), "record": current}


@app.post("/api/households/{household_id}/reindex")
async def reindex_household(household_id: str):
    """
    Delete all existing ChromaDB chunks for this household and re-ingest all their documents.
    Use this after:
    - Uploading a new statement PDF
    - Updating a meeting note
    - Adding a new document to the client folder
    The contact_record.json is also re-indexed so portfolio changes appear in semantic search.
    """
    from app.storage.chroma_client import VectorStore
    from app.ingest.pipeline import process_client_docs
    from app.agent.tools import _vs  # reuse the module-level singleton

    client_dir = os.path.join(DATA_DIR, household_id)
    if not os.path.isdir(client_dir):
        raise HTTPException(status_code=404, detail=f"Household {household_id} not found")

    # Step 1: Delete all existing chunks for this household from ChromaDB
    collection = _vs.collection
    existing = collection.get(where={"client_id": household_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
        deleted_count = len(existing["ids"])
    else:
        deleted_count = 0

    # Step 2: Re-ingest all documents for this household
    new_chunks = process_client_docs(household_id, client_dir)
    if new_chunks:
        _vs.add_chunks(new_chunks)

    return {
        "status": "ok",
        "household_id": household_id,
        "chunks_deleted": deleted_count,
        "chunks_added": len(new_chunks),
        "documents_processed": list({c.metadata["source_id"].split(":", 1)[-1] for c in new_chunks}),
    }


def _build_response(request: ChatRequest, result: dict, latency: float) -> ChatResponse:
    """Build the ChatResponse from a completed graph result."""
    answer = result.get("final_answer", "")
    tool_results = result.get("tool_results", [])

    # Build snippet lookup from search_documents results
    snippet_lookup: dict = {}
    for tr in tool_results:
        if isinstance(tr, dict) and tr.get("tool") == "search_documents":
            raw = tr.get("output", "")
            for chunk in raw.split("\n---\n"):
                cm = re.match(r'\[([Hh]\d{3}):([^\]]+)\][^\n]*\n([\s\S]+)', chunk)
                if cm:
                    k = f"{cm.group(1).upper()}:{cm.group(2).strip()}"
                    snippet_lookup[k] = cm.group(3).strip()[:500]

    data_dir = os.getenv("DATA_DIR", "data/clients")

    def _read_file_snippet(hid: str, src: str) -> str:
        """Read the first 600 chars of the cited file as a fallback snippet."""
        path = os.path.join(data_dir, hid, src)
        if not os.path.exists(path):
            return ""
        try:
            with open(path, "r", errors="replace") as f:
                content = f.read(600)
            return content.strip()
        except Exception:
            return ""

    citations = []
    seen = set()
    for m in re.finditer(r'\[([Hh]\d{3}):([^\]]+)\]', answer):
        hid = m.group(1).upper()
        src = m.group(2)
        key = f"{hid}:{src}"
        if key not in seen:
            seen.add(key)
            snippet = snippet_lookup.get(key) or _read_file_snippet(hid, src)
            citations.append(CitationOut(household_id=hid, source=src, snippet=snippet))

    code_executions = []
    for tr in tool_results:
        if isinstance(tr, dict) and tr.get("tool") == "run_python":
            code_executions.append(CodeExecution(
                language="python",
                code=tr.get("code", ""),
                stdout=tr.get("output", ""),
                charts=tr.get("charts", [])
            ))

    inspector = InspectorData(
        retrieval=[],
        tool_calls=[
            {"tool": tr.get("tool", "unknown"), "output_preview": str(tr.get("output", ""))[:100]}
            for tr in tool_results if isinstance(tr, dict)
        ],
        latency_ms=latency,
        tokens=0
    )

    try:
        log_run(
            query=request.message,
            household_id=request.household_id or "",
            tool_results=tool_results,
            final_answer=answer,
            citations=[f"{c.household_id}:{c.source}" for c in citations],
            latency_ms=latency,
        )
    except Exception as _log_err:
        import sys
        print(f"[AUDIT LOG ERROR] {_log_err}", file=sys.stderr)

    return ChatResponse(
        answer=answer,
        citations=citations,
        code_executions=code_executions,
        inspector=inspector
    )


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


# Node → human readable status mapping
_NODE_STATUS = {
    "call_model": ("planning", "Thinking…"),
    "execute_tools": ("executing_tool", "Running analysis…"),
    "verify_citations": ("verifying", "Verifying citations…"),
}


@app.get("/api/households/{household_id}/documents")
async def list_household_documents(household_id: str):
    """List all documents in a household folder with metadata."""
    client_dir = os.path.join(DATA_DIR, household_id)
    if not os.path.isdir(client_dir):
        raise HTTPException(status_code=404, detail=f"Household {household_id} not found")

    docs = []
    for filename in sorted(os.listdir(client_dir)):
        filepath = os.path.join(client_dir, filename)
        if not os.path.isfile(filepath):
            continue
        stat = os.stat(filepath)
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        doc_type = (
            "statement" if "statement" in filename else
            "tax_return" if "tax" in filename else
            "meeting_note" if "meeting" in filename else
            "insurance" if "insurance" in filename else
            "record" if filename == "contact_record.json" else
            "document"
        )
        docs.append({
            "filename": filename,
            "type": doc_type,
            "extension": ext,
            "size_kb": round(stat.st_size / 1024, 1),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        })
    return docs


@app.post("/api/households/{household_id}/documents")
async def upload_document(household_id: str, file: UploadFile = File(...)):
    """
    Upload a new document (PDF or Markdown) to a household folder.
    Automatically triggers reindex so the document is immediately searchable.
    """
    client_dir = os.path.join(DATA_DIR, household_id)
    if not os.path.isdir(client_dir):
        raise HTTPException(status_code=404, detail=f"Household {household_id} not found")

    # Validate extension
    filename = file.filename or "upload.pdf"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {"pdf", "md", "txt"}:
        raise HTTPException(status_code=400, detail="Only .pdf, .md, and .txt files are supported")

    # Save file
    save_path = os.path.join(client_dir, filename)
    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    # Auto-reindex so the new doc is searchable immediately
    from app.storage.chroma_client import VectorStore
    from app.ingest.pipeline import process_client_docs
    from app.agent.tools import _vs

    collection = _vs.collection
    existing = collection.get(where={"client_id": household_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
    new_chunks = process_client_docs(household_id, client_dir)
    if new_chunks:
        _vs.add_chunks(new_chunks)

    return {
        "status": "ok",
        "filename": filename,
        "size_kb": round(len(content) / 1024, 1),
        "chunks_added": len(new_chunks),
    }


@app.delete("/api/households/{household_id}/documents/{filename}")
async def delete_document(household_id: str, filename: str):
    """Delete a document and reindex the household."""
    # Protect the contact record — it's structural
    if filename == "contact_record.json":
        raise HTTPException(status_code=400, detail="Cannot delete contact_record.json")

    filepath = os.path.join(DATA_DIR, household_id, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail=f"{filename} not found")

    os.remove(filepath)

    # Reindex
    from app.agent.tools import _vs
    from app.ingest.pipeline import process_client_docs
    client_dir = os.path.join(DATA_DIR, household_id)
    collection = _vs.collection
    existing = collection.get(where={"client_id": household_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
    new_chunks = process_client_docs(household_id, client_dir)
    if new_chunks:
        _vs.add_chunks(new_chunks)

    return {"status": "ok", "deleted": filename, "chunks_added": len(new_chunks)}


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    """SSE streaming chat endpoint. Yields status events then a final result event."""
    graph = build_graph()
    start_time = time.time()

    context_prefix = ""
    if request.household_id:
        record_path = os.path.join(DATA_DIR, request.household_id, "contact_record.json")
        if os.path.exists(record_path):
            with open(record_path) as f:
                rec = json.load(f)
            context_prefix = f"Active household context: {rec.get('name')} ({request.household_id}). "

    state = {
        "messages": [HumanMessage(content=context_prefix + request.message)],
        "retry_count": 0,
        "tool_results": [],
        "household_id": request.household_id or "",
    }

    async def generate():
        yield _sse("status", {"phase": "retrieving", "detail": "Searching client documents…"})

        result = None
        tool_count = 0

        # Accumulated state — built from node updates so we don't run graph twice
        accumulated = {**state, "tool_results": [], "final_answer": "", "citations_verified": False}

        try:
            for event in graph.stream(state, stream_mode="updates"):
                for node_name, node_output in event.items():
                    # Merge node output into accumulated state
                    if isinstance(node_output, dict):
                        for k, v in node_output.items():
                            if k == "tool_results" and isinstance(v, list):
                                accumulated["tool_results"] = accumulated.get("tool_results", []) + v
                            else:
                                accumulated[k] = v

                    # Emit status events
                    if node_name == "execute_tools":
                        tool_count += 1
                        new_results = node_output.get("tool_results", []) if isinstance(node_output, dict) else []
                        tools_run = [tr.get("tool", "") for tr in new_results if isinstance(tr, dict)]
                        if "run_python" in tools_run:
                            yield _sse("status", {"phase": "executing_tool", "detail": "Executing Python analysis…"})
                        elif "search_documents" in tools_run:
                            yield _sse("status", {"phase": "executing_tool", "detail": "Found sources, reading context…"})
                    elif node_name == "verify_citations":
                        yield _sse("status", {"phase": "verifying", "detail": "Verifying citations…"})
                    elif node_name == "call_model" and tool_count > 0:
                        yield _sse("status", {"phase": "planning", "detail": "Writing response…"})

            result = accumulated

        except Exception as e:
            yield _sse("status", {"phase": "done", "detail": f"Error: {str(e)[:80]}"})
            yield _sse("result", {"answer": f"Error: {str(e)}", "citations": [], "code_executions": [], "inspector": {"retrieval": [], "tool_calls": [], "latency_ms": 0, "tokens": 0}})
            return

        if not result or not result.get("final_answer"):
            result = graph.invoke(state)

        latency = (time.time() - start_time) * 1000
        response = _build_response(request, result, latency)

        yield _sse("status", {"phase": "done", "detail": f"Done in {latency:.0f}ms"})
        yield _sse("result", response.model_dump())

    return StreamingResponse(generate(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


# Legacy endpoints for backwards compat
@app.get("/clients")
async def get_clients_legacy():
    households = await get_households()
    return {"clients": [f"ID: {h.id}, Name: {h.name}, AUM: ${h.aum:,.2f}" for h in households]}


@app.get("/clients/{client_id}")
async def get_client_legacy(client_id: str):
    return await get_household(client_id)


@app.get("/audit")
async def get_audit_legacy():
    return await get_audit_runs(limit=20)


@app.get("/api/audit")
async def get_audit_runs(limit: int = 50):
    import sqlite3
    db_path = "data/audit.db"
    if not os.path.exists(db_path):
        return []
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute(
        "SELECT id, timestamp, household_id, query, tool_calls, citations, latency_ms, tokens_in, tokens_out "
        "FROM agent_runs ORDER BY timestamp DESC LIMIT ?",
        (limit,)
    )
    rows = c.fetchall()
    conn.close()

    result = []
    for row in rows:
        d = dict(row)
        d["tool_calls"] = json.loads(d["tool_calls"] or "[]")
        d["citations"] = json.loads(d["citations"] or "[]")
        # Attach household name if we have it
        if d.get("household_id"):
            rp = os.path.join(DATA_DIR, d["household_id"], "contact_record.json")
            if os.path.exists(rp):
                with open(rp) as f:
                    d["household_name"] = json.load(f).get("name", d["household_id"])
            else:
                d["household_name"] = d["household_id"]
        else:
            d["household_name"] = "Book-wide"
        result.append(d)
    return result


@app.get("/api/audit/{run_id}")
async def get_audit_run(run_id: str):
    import sqlite3
    db_path = "data/audit.db"
    if not os.path.exists(db_path):
        raise HTTPException(status_code=404, detail="Audit DB not found")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    d = dict(row)
    d["tool_calls"] = json.loads(d["tool_calls"] or "[]")
    d["citations"] = json.loads(d["citations"] or "[]")
    return d


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
