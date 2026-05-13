# LedgerMind — Design Decisions

## 1. Groq + Llama-4-Scout vs Anthropic Claude

**Chose:** Groq with `meta-llama/llama-4-scout-17b-16e-instruct` (fallback from `moonshotai/kimi-k2-instruct` which was unavailable in this account).

**Why:** Groq's inference speed is critical for demo quality — sub-5-second responses on RAG queries make the tool feel like a live assistant rather than a batch job. `llama-4-scout` is Groq-hosted and has higher daily token limits than `llama-3.3-70b-versatile`. Anthropic Claude would be more reliable for tool-calling (better JSON schema compliance) but costs 10-20× more per token and doesn't offer Groq-speed inference.

**At Verlo's scale:** Switch to Claude Sonnet 4.x for production. Better structured output, more reliable tool-call formatting, and Anthropic's enterprise data agreements. Keep Groq as a low-latency tier for simple read-only queries.

---

## 2. MiniLM Embeddings vs Voyage/OpenAI

**Chose:** ChromaDB's default `all-MiniLM-L6-v2` (runs via ONNX runtime, no API key required).

**Why:** Zero external dependencies for the demo. MiniLM is fast, works offline, and produces good enough embeddings for 163 short financial text chunks. Financial domain specificity matters more at scale.

**At Verlo's scale:** Switch to Voyage Finance-2 or OpenAI `text-embedding-3-large`. Voyage Finance-2 is trained on financial text and performs significantly better on domain-specific queries like "concentration risk" or "target withdrawal rate." The cost at advisory-firm scale (thousands of documents, millions of queries) justifies the embedding quality improvement.

---

## 3. ChromaDB vs Managed Vector DB

**Chose:** ChromaDB with persistent local storage at `data/chroma`.

**Why:** Zero-ops for a demo. Single-process, no network hop, free. Works entirely from the filesystem — easy to wipe and rebuild.

**At Verlo's scale:** Replace with Pinecone Serverless or Weaviate Cloud. Key benefits: multi-tenant isolation per advisor firm (critical for compliance), horizontal scaling, metadata filtering on `client_id` without loading the full index, and backup/restore SLAs. The `VectorStore` abstraction in `chroma_client.py` makes this a one-file swap.

---

## 4. LangGraph vs Single-Prompt Agent

**Chose:** LangGraph with explicit nodes: `call_model → execute_tools → verify_citations → END`.

**Why:** The citation verification requirement demanded a verifier step that could force retries without blowing up the conversation history. A single-prompt agent with ReAct would either skip verification entirely or require complex prompt engineering to re-examine its own output. LangGraph makes the verification loop explicit and debuggable.

**At Verlo's scale:** Add a `route` node that classifies queries into `factual_lookup`, `quantitative_analysis`, `hybrid`, and `out_of_scope` before calling the model. This enables fast-pathing: pure RAG queries skip the `run_python` tool entirely, reducing token spend by ~40% for advisor workflows that are mostly meeting-history lookups.

---

## 5. Code Execution Sandbox: Subprocess vs Docker vs E2B

**Chose:** Python subprocess with `tempfile` and 10-second timeout. Allowed imports: numpy, pandas, math, datetime, json, statistics.

**Why:** Zero infra overhead for the demo. Subprocess is synchronous, simple to implement, and easy to audit. The `get_all_clients()` helper injected via `SANDBOX_PREAMBLE` gives the agent structured data access without filesystem traversal.

**At Verlo's scale:** Replace with E2B (Secure Code Interpreter API) or a Firecracker-based microVM. Key reasons: subprocess shares the same process space as the FastAPI server (a malicious code injection could read env vars), while E2B gives isolated execution in a fresh VM per request. E2B also handles long-running computations without blocking the event loop.

---

## 6. Citation Enforcement: Verifier Layer vs Tool Schema

**Chose:** Post-hoc verifier (`citations.py`) that regex-scans the final draft.

**Why:** Tool schema enforcement (requiring a `citations` array in the tool return) would only work if the model reliably populates it — which llama-4-scout doesn't do consistently. The verifier approach is model-agnostic: it checks the text regardless of how the model generated it, and forces a retry if citations are missing.

**At Verlo's scale:** Add both. The verifier catches missing citations in the response text; a Pydantic response model enforces that the API response always has a `citations` array that the frontend can render. Use the verifier as a training signal: log every rejection and use it to fine-tune a smaller citation-compliance classifier.

---

## 7. Chunking Strategy

**Chose:** Character-based sliding window, 500 chars, 100 char overlap.

**Why:** Financial documents are short (PDFs are 1-2 pages, meeting notes are 200-400 words). Token-based chunking would require a tokenizer dependency. Character-based is deterministic and fast. 100-char overlap ensures that key numbers (holdings values, AUM, AGI) at chunk boundaries appear in at least one full chunk.

**At Verlo's scale:** Switch to semantic chunking using a sentence boundary detector. Financial statements have natural section breaks (Holdings, Risk Metrics, Tax Lines) that character-based chunking ignores. Preserving these sections improves retrieval precision, especially for multi-hop queries that need both a position percentage AND the client's risk profile.

---

## 8. Hybrid Retrieval BM25 + Cosine Weights

**Chose:** 60% vector similarity + 40% BM25.

**Why:** Financial queries have two types: semantic ("what did we discuss about retirement?") and keyword-exact ("AAPL concentration risk 15%"). Vector search handles semantics; BM25 ensures exact ticker symbols and financial terms aren't lost in embedding space. 60/40 favors semantics since most advisor questions are context-dependent, but gives BM25 enough weight to surface exact-match documents for numerical queries.

**At Verlo's scale:** Tune weights per query category using the routing classifier. RAG-type queries get 80/20 vector/BM25; quantitative queries get 40/60. Also add re-ranking with a cross-encoder (e.g., `cross-encoder/ms-marco-MiniLM-L-6-v2`) as a final step before returning results to the agent.

---

## 9. Refusal Behavior on Out-of-Scope Queries

**Chose:** Explicit refusal in system prompt with a scripted response: "That question is outside the scope of LedgerMind."

**Why:** Financial advisors operate in a regulated environment. The agent should never speculate about general finance or world events — even a technically correct answer about "typical market returns" could constitute unlicensed investment advice if not tied to a specific client file.

**At Verlo's scale:** Add a routing classifier (fine-tuned on advisor query patterns) that catches out-of-scope queries before they reach the LLM, saving tokens and reducing latency. Also add a compliance mode flag that logs all out-of-scope attempts for firm-level oversight.

---

## 10. Audit Log Scope

**Chose:** SQLite audit log capturing: timestamp, query, category, tool_calls list, final_answer, latency_ms, token_spend.

**Why:** SQLite is zero-ops, fast for single-writer workloads, and sufficient for 20-entry recent-activity display in the UI. The log captures what matters for demo purposes: which tools were called, how long it took, and what the agent said.

**At Verlo's scale:** Replace with a structured audit trail in PostgreSQL (or a SIEM-compatible event stream like Splunk/Datadog). Key additions: session IDs linking queries to advisor logins, client ID in every log entry for per-client access auditing, full retrieval context (which chunks were returned), and redaction of PII before long-term storage. FINRA requires firms to retain electronic communications for at least 3 years; the audit log is the foundation for that compliance record.
