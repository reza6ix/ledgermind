# LedgerMind

> AI analyst for wealth advisors. Every claim is cited. Every number comes from executed code.

[![Demo](https://img.shields.io/badge/Demo-Watch%202min-blue)](LOOM_URL_HERE)

![Architecture](docs/architecture.png)

---

## The two principles

**1. Citations are enforced at the verifier layer, not the prompt.**

The agent cannot return a factual claim about a client without a `[household_id:source_filename]` tag. A LangGraph verification node regex-checks every draft response and forces a retry — up to twice — if citations are missing or if numbers appear without code backing them. Prompts ask politely. Verifiers refuse to ship.

**2. Numbers come from Python, not the LLM.**

Any arithmetic, filtering, ranking, projection, or simulation is computed by Python the agent writes and executes in a sandboxed subprocess. The code is visible to the advisor. Matplotlib charts are captured as base64 PNG and rendered inline. No hallucinated figures, ever.

---

## Demo (60 seconds)

Five queries that exercise the full stack:

| Query | What it tests |
|-------|--------------|
| Which households have AUM > $1M and no meeting in 6 months? | `run_python` + citation enforcement |
| What did we discuss about retirement with the Johnson family? | Pure RAG — citation-first retrieval |
| Run a Monte Carlo on H002, 25yr, 4.5% withdrawal, 10k simulations | Code execution + inline chart rendering |
| Are any clients flagged for concentration risk (single position > 15%)? | Hybrid retrieval + code verification |
| Asset-weighted average expense ratio across all households? | Book-wide Python aggregation |

---

## Screenshots

![Monte Carlo](docs/screenshots/monte_carlo.png)
*Monte Carlo simulation: H002 Williams Family — 100% success rate over 25 years. Chart rendered inline from numpy/matplotlib running in the agent's subprocess sandbox.*

---

## Architecture

```mermaid
flowchart LR
    User["👤 Advisor"] --> FE["React + Vite\nport 5173"]
    FE -->|"POST /api/chat\nSSE stream"| API["FastAPI\nport 8000"]
    API --> LG["LangGraph\nState Machine"]
    LG --> CM["call_model"]
    CM -->|"tool call"| ET["execute_tools"]
    ET --> CM
    CM -->|"draft"| VC["verify_citations\nregex enforcer"]
    VC -->|"retry"| CM
    VC -->|"pass"| API
    ET --> SD["search_documents\nHybrid BM25+Vector"]
    ET --> RP["run_python\nsubprocess sandbox"]
    SD --> Chroma["ChromaDB\n163 chunks"]
    CM --> Groq["Groq API"]
    API --> SQLite["SQLite\naudit log"]
```

---

## Run locally

```bash
# Backend
cd backend && source venv/bin/activate && uvicorn app.main:app --port 8000

# Frontend (separate terminal)
cd frontend && npm run dev

# Eval harness
cd backend && python evals/run_evals.py
```

---

## What I'd build next for Verlo specifically

**Zero-retention Anthropic enterprise agreement** — swap Groq for Claude Sonnet 4.5 with the same enterprise zero-retention terms Verlo's trust center advertises. The citation verifier and Python sandbox are model-agnostic; the switch is a one-line env var change.

**Custodian sync (Schwab, Fidelity, Pershing)** — nightly position data ingestion via custodian APIs eliminates manual statement uploads. The ingest pipeline already accepts any file format; adding a Schwab FTP adapter is the only new code.

**Zoom/Teams meeting bot** — real-time transcription piped into the same citation-first ingest pipeline, so meeting notes are queryable the next morning. The chunking and vector indexing layers are already built.

**Field-change detection from meeting notes** — when a note mentions "job change," "sold the house," or "new baby," flag a CRM update via Wealthbox/Salesforce/Redtail webhook before the advisor even leaves the call.

**PDF form auto-fill** — Schwab account transfer and ADV forms pre-populated from existing client data. The `run_python` sandbox already reads all contact records; filling a PDF template is one `reportlab` call away.

---

## Tech stack

- **LLM**: Groq (llama-4-scout-17b) — chosen for sub-second inference latency
- **Embeddings**: all-MiniLM-L6-v2 via ChromaDB's ONNX runtime — no API key needed
- **Vector store**: ChromaDB persistent (local disk) — 163 chunks across 8 households
- **Retrieval**: Hybrid BM25 (40%) + cosine vector (60%)
- **Agent framework**: LangGraph state machine — 3 nodes: call_model, execute_tools, verify_citations
- **Code sandbox**: Python subprocess with 15s timeout — matplotlib charts captured as base64 PNG
- **Audit**: SQLite with per-run tool call timeline, code, citations, latency
- **API**: FastAPI with Server-Sent Events for streaming agent status
- **Frontend**: React + Vite + Tailwind + react-syntax-highlighter

---

## What I cut and why

- **MiniLM embeddings instead of Voyage Finance-2**: MiniLM runs locally with zero dependencies. Voyage Finance-2 is domain-trained on financial text and would significantly improve concentration-risk and tax-query retrieval — right choice for production.
- **ChromaDB instead of Pinecone/Turbopuffer**: ChromaDB is single-node, zero-ops, and sufficient for 163 chunks. At advisor-firm scale (10k+ documents, multi-tenant), a managed vector DB with namespace-level isolation is required.
- **Single-tenant only**: No auth layer, no per-advisor data isolation. Production needs a JWT middleware and per-firm ChromaDB namespaces.
- **Subprocess sandbox instead of E2B**: Subprocess is faster and dependency-free for a demo. E2B provides proper VM isolation — critical before exposing this to untrusted code paths.

---

*Eval results: 15/15 = 100% pass rate — run `cd backend && python evals/run_evals.py` to verify.*
