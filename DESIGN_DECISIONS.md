# Design Decisions — LedgerMind

Ten decisions made during the build. Each: what I chose, why, the tradeoff, and what I'd swap at Verlo's scale.

---

### 1. Groq + llama-4-scout vs Anthropic Claude

**Chose:** Groq with `meta-llama/llama-4-scout-17b-16e-instruct`.

**Why:** Groq's LPU hardware delivers sub-second inference for a 17B model. A response in 1–2 seconds feels like a live analyst; 5+ seconds feels like batch. Claude Sonnet averages 4–6 seconds on equivalent context.

**Tradeoff:** Groq free tier has strict daily/per-minute token limits that forced pacing during eval runs. llama-4-scout generates malformed tool calls ~40% of the time, requiring an error recovery layer.

**At Verlo's scale:** Claude Sonnet 4.5 via Anthropic's enterprise zero-retention agreement. Zero malformed tool calls, SOC 2 trust center, and the same API contract Verlo's trust center advertises. The citation verifier and Python sandbox are model-agnostic; switch is one env var.

---

### 2. all-MiniLM-L6-v2 vs Voyage Finance-2 / OpenAI embeddings

**Chose:** ChromaDB's default ONNX-backed MiniLM embeddings — no API key, no network call.

**Why:** Zero dependencies for the demo. Retrieval smoke tests pass at >0.7 hybrid score for all three document types tested.

**Tradeoff:** MiniLM is general-purpose. It doesn't know that "concentration risk" and "single position exceeding 15% of AUM" are synonymous. Domain-specific queries sometimes need BM25 to correct the vector ranking.

**At Verlo's scale:** Voyage Finance-2. Trained on financial text, significantly outperforms on terms like "AGI," "fiduciary suitability," and "12b-1 fee." One-line swap in `chroma_client.py`.

---

### 3. ChromaDB vs Pinecone / Turbopuffer

**Chose:** ChromaDB PersistentClient on local disk. Zero infrastructure, wipe-and-rebuild in 30 seconds.

**Why:** 163 chunks fits in memory. The entire demo runs on a laptop with no external services.

**Tradeoff:** Single-tenant only. All households share one collection — no namespace isolation between advisor firms, no replication, no backup.

**At Verlo's scale:** Turbopuffer (purpose-built for compliance-sensitive multi-tenant RAG) or Pinecone Serverless. One-file swap.

---

### 4. LangGraph state machine vs single-prompt agent

**Chose:** Three explicit nodes: `call_model → execute_tools → verify_citations`.

**Why:** The citation enforcement gate needs to reject responses and force retries. A single-prompt ReAct loop has no clean insertion point for this — the model can ignore prompt-level citation instructions. LangGraph makes the verification step explicit, inspectable, and unbypassable.

**Tradeoff:** More code, harder mid-flight debugging, and streaming required non-trivial state accumulation to avoid double-invoking the graph.

**At Verlo's scale:** Add a `route` node before `call_model` that classifies queries into factual/quantitative/hybrid. Pure RAG queries skip `execute_tools` entirely, cutting token spend ~40%.

---

### 5. Subprocess Python sandbox vs Docker vs E2B

**Chose:** `subprocess.run(["python3", tmp_path], timeout=15)`.

**Why:** Zero additional dependencies, synchronous, readable via stdout capture. Safe enough for a trusted local demo environment.

**Tradeoff:** The subprocess shares the host filesystem and env vars. A malicious prompt could read sensitive files. Timeout limits but doesn't prevent abuse.

**At Verlo's scale:** E2B (Secure Code Interpreter). Each execution gets a fresh Firecracker microVM — fully isolated, handles long computations without blocking the async event loop. The `run_python` signature is unchanged.

---

### 6. Citation verification as a LangGraph node vs Pydantic tool-schema enforcement

**Chose:** Post-generation regex verifier in `citations.py` that runs after every LLM response.

**Why:** Tool schema enforcement only works if the model reliably populates the field — llama-4-scout doesn't. A text-level verifier is model-agnostic: it checks the response regardless of how it was structured.

**Tradeoff:** Checks syntax (does the `[H000:filename]` pattern exist?) but not semantics (is the cited source relevant?). A model could attach a fake citation to a false statement and pass.

**At Verlo's scale:** Both layers: Pydantic schema at the API boundary, regex verifier in the graph, plus a third check confirming each cited `source_id` appeared in the retrieval results of that specific turn.

---

### 7. Hybrid retrieval: BM25 + cosine (60/40)

**Chose:** 60% cosine vector similarity + 40% BM25 over the top-15 ChromaDB candidates.

**Why:** Wealth queries mix semantic ("what did we discuss about retirement?") and exact-term ("AAPL 15% threshold"). Vector handles context; BM25 handles tickers and thresholds. The 60/40 split favors semantics since most advisor questions are contextual.

**Tradeoff:** BM25 is computed on the candidate set, not the full corpus. A keyword-exact document outside the top-15 vector candidates won't surface.

**At Verlo's scale:** Add a cross-encoder re-ranker as a third stage. Also tune the split per query class via the routing classifier.

---

### 8. SQLite audit log vs Postgres + structured logging stack

**Chose:** SQLite with a single `agent_runs` table. One `INSERT` per query, zero infrastructure.

**Why:** Readable locally, sufficient for 50-run drawer UI, and implements the compliance audit trail concept clearly.

**Tradeoff:** No concurrent writes, no time-series aggregation at scale, no SIEM export.

**At Verlo's scale:** PostgreSQL with separate tables for runs, tool_calls, and citations. Enables queries like "which documents are cited most often across the book?" Feed into Datadog/Splunk for the 3-year FINRA retention requirement.

---

### 9. Live filesystem read for /api/households vs cache + invalidation

**Chose:** `os.listdir` + `json.load` on every request. Source of truth, no cache.

**Why:** Caching risks showing stale AUM in the sidebar. For 8 households, the read takes <1ms. `PUT /api/households/{id}` writes the JSON directly — the next GET is immediately correct.

**Tradeoff:** At 10,000 households, reading 10,000 files per request is prohibitively slow.

**At Verlo's scale:** Redis write-through cache (TTL 60s), explicitly invalidated on every `PUT` and `POST /reindex`. Two lines added to the existing update handler.

---

### 10. Refusal-by-default for out-of-scope queries vs answering with disclaimer

**Chose:** Hard refusal: "That question is outside the scope of LedgerMind."

**Why:** Advisors operate under FINRA/SEC fiduciary rules. An AI that freely answers general investment questions — even with a disclaimer — creates liability. Hard refusal is unambiguous: the system was not the source of the advice.

**Tradeoff:** Broad refusals block contextually useful market-reference questions ("what is the current 10-year yield?"). Acceptable false-negative — better to under-answer than hallucinate a wrong rate.

**At Verlo's scale:** A fine-tuned query classifier that distinguishes firm-specific factual lookups (answer), general market reference data (answer with live data source), and investment advice (always refuse). The routing prompt in `prompts.py` is the right extension point.

