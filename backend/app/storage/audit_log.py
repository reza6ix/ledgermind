import sqlite3
import json
import uuid
from datetime import datetime, timezone

DB_PATH = "data/audit.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS agent_runs (
            id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            household_id TEXT,
            query TEXT NOT NULL,
            retrieved_chunks TEXT,
            tool_calls TEXT,
            code_executed TEXT,
            final_answer TEXT,
            citations TEXT,
            latency_ms REAL,
            tokens_in INTEGER DEFAULT 0,
            tokens_out INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()


def log_run(
    query: str,
    household_id: str,
    tool_results: list,
    final_answer: str,
    citations: list,
    latency_ms: float,
    tokens_in: int = 0,
    tokens_out: int = 0,
) -> str:
    run_id = str(uuid.uuid4())

    # Summarize tool calls
    tool_calls_summary = []
    code_blocks = []
    for tr in tool_results:
        if not isinstance(tr, dict):
            continue
        tool = tr.get("tool", "")
        summary = {
            "tool": tool,
            "args_keys": list(tr.get("args", {}).keys()),
            "output_preview": str(tr.get("output", ""))[:200],
        }
        tool_calls_summary.append(summary)
        if tool == "run_python":
            code_blocks.append(tr.get("code", ""))

    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(
            '''INSERT INTO agent_runs
               (id, timestamp, household_id, query, retrieved_chunks, tool_calls,
                code_executed, final_answer, citations, latency_ms, tokens_in, tokens_out)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (
                run_id,
                datetime.now(timezone.utc).isoformat(),
                household_id or None,
                query,
                json.dumps([]),  # retrieval chunks — populated from tool_results if search was called
                json.dumps(tool_calls_summary),
                "\n\n---\n\n".join(code_blocks) if code_blocks else None,
                final_answer,
                json.dumps(citations),
                latency_ms,
                tokens_in,
                tokens_out,
            )
        )
        conn.commit()
        conn.close()
    except Exception as e:
        import sys
        print(f"[AUDIT LOG ERROR] {e}", file=sys.stderr)

    return run_id
