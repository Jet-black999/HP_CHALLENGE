# ADR 001 — backend and AI architecture

Status: accepted in conversation; implementation compatibility pending.

Python + FastAPI selected over Go or hybrid: native AI/evaluation ecosystem, reuse of experience, fewer services; inference expected to dominate latency but must measure. PostgreSQL + pgvector chosen over SQLite + ChromaDB to unify structured and vector storage; extra deployment cost justified by planned RAG, not inventory size. SQL exact filters and counts, vector retrieval only for technical corpus. LlamaIndex single FunctionAgent with bounded read-only tools; Ollama local Qwen3 4B initially and BGE-M3. No fine-tuning without measured behavior deficit and enough time/data; no microservices. Exact vector search first; no ANN or external observability platform. Own benchmark with deterministic fact checks and human evidence rubric, Pandas/NumPy/Pytest; optional specialized evaluators later. React minimalist frontend optional for HP but candidate wants it.

Tradeoffs: model tool calling may be unreliable, adapter telemetry incomplete, local RAM/VRAM limitations, corpus quality/provenance, dependency compatibility and deadline. Validate early. Deliver SQL-grounded MVP before RAG/UI; avoid changing architecture silently. Record any measured reasons for change in new ADR.
