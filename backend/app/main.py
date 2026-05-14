import os
import re
import time
import json
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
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


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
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

    result = graph.invoke(state)
    latency = (time.time() - start_time) * 1000

    answer = result.get("final_answer", "")
    tool_results = result.get("tool_results", [])

    # Extract citations from answer text
    citations = []
    seen = set()
    for m in re.finditer(r'\[([Hh]\d{3}):([^\]]+)\]', answer):
        hid = m.group(1).upper()
        src = m.group(2)
        key = f"{hid}:{src}"
        if key not in seen:
            seen.add(key)
            citations.append(CitationOut(household_id=hid, source=src, snippet=""))

    # Extract code executions (including charts) from tool_results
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
