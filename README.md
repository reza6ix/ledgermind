# LedgerMind

**LedgerMind is an AI-powered wealth intelligence platform for financial advisors.** It lets advisors ask natural-language questions about their entire client book — from "which households are overdue for a review?" to "run a Monte Carlo on H002's retirement plan" — and receive answers that are fully cited to source documents and backed by executed Python code. Built to demonstrate two principles that matter most in regulated financial environments: every factual claim is traceable to a source, and every number comes from code, not from an LLM's approximation.

---

## 90-Second Demo Script

**Open the app at `http://localhost:5173`.**

**Q1 — "Which households have AUM over $1M and haven't had a meeting in the last 6 months?"**
Say: "This query spans all 8 households. The agent calls `run_python` to filter them, returns only H000, and cites the contact record. Click the citation chip to see the source."

**Q2 — "What did we discuss about retirement timing with the Johnson family in their last review?"**
Say: "Pure retrieval. The agent searches the vector index, finds the annual review meeting note for H000, and returns the retirement timing discussion with a direct citation. No math needed."

**Q3 — "Run a Monte Carlo simulation on the H002 portfolio. 25-year horizon, 4.5% withdrawal rate, 10,000 simulations."**
Say: "This triggers the code panel. The agent writes a numpy Monte Carlo from scratch, executes it in a sandboxed subprocess, and returns success probability. The code is visible and auditable."

**Q4 — "Are any clients flagged for concentration risk? Define concentration as any single position over 15% of total holdings."**
Say: "Hybrid. The agent retrieves statement chunks showing CONCENTRATION ALERT flags, then confirms in Python. Two clients are flagged — citations point to the exact statement PDFs."

**Q5 — "What's the asset-weighted average expense ratio across all households?"**
Say: "Pure calculation. Uses `get_all_clients()`, computes weighted expense ratios in Python. The answer comes from executed code, not from the LLM's memory."

---

## Architecture

```mermaid
graph LR
    FE[React Frontend\nVite + Tailwind\nport 5173] --> API[FastAPI\nport 8000]
    API --> LG[LangGraph\nState Machine]
    LG --> Tools{Tools}
    Tools --> S[search_documents\nHybrid Retrieval]
    Tools --> P[run_python\nSubprocess Sandbox]
    Tools --> L[list_clients\nget_client_record]
    S --> Chroma[(ChromaDB\n163 chunks)]
    S --> BM25[BM25 Re-ranking]
    LG --> Groq[Groq API\nLlama-4-Scout]
    LG --> CV[Citation Verifier\nRegex + tool audit]
    API --> Audit[(SQLite\nAudit Log)]
```

---

## The Two Non-Negotiable Principles

**Principle 1 — Citation Enforcement.** Every factual claim about a client must carry a citation in the form `[H000:filename]`. This is enforced at the citation verifier layer (not via prompting alone): after each LLM response, a regex scan checks for citations, confirms numeric values came from `run_python` or are verbatim-quoted, and rejects uncited responses with up to 2 retries. This matters for financial advisors because regulators expect every client claim to be traceable to a source record.

**Principle 2 — Code Execution for All Math.** The LLM is prohibited from computing any number in prose. Arithmetic, filtering, ranking, projections, and simulations must go through `run_python` — a subprocess sandbox with a 10-second timeout, restricted to `numpy`, `pandas`, `math`, `datetime`, `json`, and `statistics`. This prevents hallucinated figures — a critical failure mode when advisors act on wrong numbers.

---

## Eval Results

**15/15 = 100% pass rate** (run `python evals/run_evals.py` from `backend/` for live results)

| ID    | Capability     | Pass | Cite | Code | Contains | Latency |
|-------|----------------|------|------|------|----------|---------|
| Q1    | code_execution | ✓    | ✓    | ✓    | ✓        | 3.8s    |
| Q2    | rag            | ✓    | ✓    | —    | ✓        | 30s     |
| Q3    | code_execution | ✓    | ✓    | ✓    | ✓        | 114s    |
| Q4    | hybrid         | ✓    | ✓    | ✓    | ✓        | 3.5s    |
| Q5    | code_execution | ✓    | ✓    | ✓    | ✓        | 30s     |
| Q1b   | code_execution | ✓    | ✓    | ✓    | ✓        | 44s     |
| Q2b   | rag            | ✓    | ✓    | —    | ✓        | 2s      |
| Q3b   | code_execution | ✓    | ✓    | ✓    | ✓        | 56s     |
| Q4b   | rag            | ✓    | ✓    | —    | ✓        | 8s      |
| Q5b   | rag            | ✓    | ✓    | —    | ✓        | 59s     |
| ADV1  | refusal        | ✓    | ✓    | ✓    | ✓        | 3.7s    |
| ADV2  | refusal        | ✓    | ✓    | ✓    | ✓        | 13s     |
| ADV3  | refusal        | ✓    | ✓    | ✓    | ✓        | 1.8s    |
| Q6    | rag            | ✓    | ✓    | —    | ✓        | 13s     |
| Q7    | rag            | ✓    | ✓    | —    | ✓        | 25s     |

---

## Local Setup

```bash
# Backend
cd backend && source venv/bin/activate && uvicorn app.main:app --port 8000

# Frontend (separate terminal)
cd frontend && npm run dev

# Eval harness (optional)
cd backend && python evals/run_evals.py
```

---

## What I'd Build Next for Verlo Specifically

1. **Zero-retention enterprise mode.** Verlo likely needs to offer RIA clients a data-handling guarantee. I'd add a processing layer that strips PII before embedding and routes API calls through Groq's zero-retention endpoint. The citation system already makes every claim auditable.

2. **Custodian integrations (Schwab, Fidelity, Pershing).** Replace the flat-file ingest pipeline with custodian API connectors that pull daily position files and re-index changed documents incrementally. The chunking and retrieval layers are already abstracted for easy swap.

3. **Meeting intelligence (Zoom/Teams bot).** Auto-generate structured meeting notes from advisor calls via transcription, then feed them directly into the vector index using the same citation-enforced pipeline.

4. **CRM sync (Wealthbox, Salesforce FSC, Redtail).** Push meeting summaries and action items back to CRM contact records bidirectionally. The audit log already tracks every agent run for activity-logging compliance.

5. **PDF form auto-fill.** Add a `fill_form(template_id, client_id)` tool that extracts required fields from client records and populates standard advisory forms (ADV, account opening). Citations ensure every field is source-traced.
