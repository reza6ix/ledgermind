import os
import time
import json
from typing import List, Dict, Any
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, SystemMessage
from ledgermind.backend.app.agent.graph import build_graph
from ledgermind.backend.app.agent.tools import list_clients, get_client_record
from ledgermind.backend.app.storage.audit_log import log_run

app = FastAPI(title="LedgerMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    query: str
    thread_id: str = "default"

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    graph = build_graph()
    client_context = list_clients()
    
    # In a real app, we'd use thread_id for state
    state = {
        "messages": [
            SystemMessage(content=f"Available clients:\n{client_context}"),
            HumanMessage(content=request.query)
        ],
        "retry_count": 0,
        "tool_results": []
    }
    
    def generate():
        start_time = time.time()
        # For simplicity, we'll run the graph and then yield the result
        # Streaming intermediate nodes is also possible with LangGraph
        result = graph.invoke(state)
        end_time = time.time()
        
        answer = result["final_answer"]
        latency = (end_time - start_time) * 1000
        
        # Log run
        log_run(request.query, "chat", [], answer, latency, 0)
        
        yield answer

    return StreamingResponse(generate(), media_type="text/plain")

@app.get("/clients")
async def get_clients():
    return {"clients": list_clients().split("\n")}

@app.get("/clients/{client_id}")
async def get_client(client_id: str):
    return json.loads(get_client_record(client_id))

@app.get("/audit")
async def get_audit():
    import sqlite3
    conn = sqlite3.connect("data/audit.db")
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM agent_runs ORDER BY timestamp DESC LIMIT 20")
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
