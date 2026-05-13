import sqlite3
import json
from datetime import datetime

DB_PATH = "data/audit.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS agent_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            query TEXT,
            category TEXT,
            tool_calls TEXT,
            final_answer TEXT,
            latency_ms REAL,
            token_spend REAL
        )
    ''')
    conn.commit()
    conn.close()

def log_run(query: str, category: str, tool_calls: list, final_answer: str, latency: float, tokens: float):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        INSERT INTO agent_runs (timestamp, query, category, tool_calls, final_answer, latency_ms, token_spend)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        datetime.now().isoformat(),
        query,
        category,
        json.dumps(tool_calls),
        final_answer,
        latency,
        tokens
    ))
    conn.commit()
    conn.close()
