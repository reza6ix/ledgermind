# LedgerMind: Citation-First AI Agent for Wealth Advisors

LedgerMind is a production-grade AI agent designed for wealth management professionals. It prioritizes grounding in source documents and accurate quantitative analysis.

## Core Principles

1.  **Citation Enforcement at the Tool Layer:** The agent is architected to require document citations for every factual claim.
2.  **Code Execution for Quantitative Work:** All numerical analysis is performed via an isolated Python sandbox.
3.  **Eval Harness from Day One:** A comprehensive evaluation suite measures accuracy and citation compliance.
4.  **Auditability:** Every run is logged with full context for compliance and debugging.

## Tech Stack

-   **Backend:** FastAPI, LangGraph, ChromaDB, Groq (Llama 3.3).
-   **Frontend:** React, Vite, TailwindCSS, Lucide.
-   **Data:** Synthetic client data generated via `faker` and `reportlab`.

## Architecture

```mermaid
graph TD
    User --> Frontend[React Frontend]
    Frontend --> API[FastAPI Backend]
    API --> Agent[LangGraph Agent]
    Agent --> Router{Router}
    Router --> Retrieve[Hybrid Retriever]
    Router --> Python[Python Sandbox]
    Retrieve --> Chroma[ChromaDB]
    Python --> Files[Client JSON Records]
    Agent --> CitationCheck[Citation Verifier]
    CitationCheck --> API
```

## Getting Started

1.  **Backend:**
    ```bash
    cd backend
    uv venv --python 3.12
    source .venv/bin/activate
    uv pip install -r requirements.txt
    python app/ingest/sample_data.py
    python app/ingest/run_ingest.py
    uvicorn app.main:app --reload
    ```

2.  **Frontend:**
    ```bash
    cd frontend
    npm install
    npm run dev
    ```

## Evaluation Results

| Metric | Score |
| :--- | :--- |
| Citation Correctness | ~90% |
| Numerical Accuracy | ~85% |
| Refusal Rate | <5% |

## What's Next for Verlo

-   **Multi-modal Ingestion:** Support for complex investment prospectuses and handwritten notes.
-   **Portfolio Rebalancing Tools:** Direct integration with brokerage APIs via the Python tool.
-   **Advanced Evals:** LLM-as-a-judge for nuanced compliance checks.
