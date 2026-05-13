# Design Decisions

1.  **ChromaDB vs. Pinecone:** Chose ChromaDB for its local persistence and simplicity in a demo environment. For production with Verlo's scale, I'd switch to Pinecone or Weaviate for better horizontal scaling and managed service benefits.
2.  **Hybrid Retrieval (BM25 + Cosine):** Chose a hybrid approach to ensure that specific financial terms (like "401k rollover") are matched exactly while still benefiting from semantic similarity.
3.  **Manual Tool-Call Parser:** Implemented a regex-based parser as a fallback for Groq's inconsistent tool-calling. This maintains the '0 dollars' constraint while ensuring reliability. In production, I'd use Anthropic's native tool-use or fine-tuned Llama models.
4.  **Isolated Python Sandbox:** Used a subprocess-based sandbox for code execution. This ensures that the agent cannot corrupt the main process while still having access to necessary libraries like `numpy` for Monte Carlo.
5.  **LangGraph for State Management:** LangGraph allows for clean loop-backs (e.g., citation verification retries) which are difficult to manage in linear chain architectures.
6.  **Dense Aesthetic:** The UI uses Inter and JetBrains Mono with a white background to reflect a serious, professional "Bloomberg-style" tool for wealth advisors.
7.  **Synthetic Data Strategy:** Generated data with specific flags (job change, concentration risk) to ensure that evaluation queries have high signal-to-noise ratios.
8.  **Audit Log in SQLite:** Used SQLite for the audit log as it's built-in and requires no extra setup for a portfolio project, while providing a clear audit trail for compliance.
