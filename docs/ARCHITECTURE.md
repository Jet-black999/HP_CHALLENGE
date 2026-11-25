# Architecture

Modular monolith with FastAPI, Pydantic v2, SQLAlchemy 2-style interfaces, Alembic, PostgreSQL with pgvector extension, local Ollama and a bounded LlamaIndex adapter (ADR 002). Use Python 3.12, Qwen3 4B Instruct configurable, BGE-M3 embeddings (verify dimension 1024 at runtime before storing), Pytest, Pandas/NumPy, React/TS/Vite/Tailwind/Recharts/Lucide. Use exact tested dependency versions/lockfiles. No Redis, Celery, separate vector DB, Go, or multiagent services.

```mermaid
flowchart TD
  UI[React chat and dashboard] --> API[FastAPI]
  API --> Agent[LlamaIndex agent adapter]
  Agent <--> Ollama[Ollama local LLM]
  Agent --> Tools[Validated inventory tools]
  Agent --> RAG[Knowledge retrieval tool]
  Tools --> Service[GPU service and repository]
  API --> Service
  Service --> DB[(PostgreSQL + pgvector)]
  RAG --> Embed[Ollama embeddings]
  RAG --> DB
  Agent --> Trace[Telemetry service]
  Trace --> DB
  Eval[Benchmark runner] --> Agent
  Eval --> DB
  API --> Trace
```

## Implementation status
D00 inventory foundation and D01 conversational backend are implemented at the workspace root. Commands, results and limitations are recorded in [D00_VALIDATION.md](D00_VALIDATION.md) and [D01_VALIDATION.md](D01_VALIDATION.md). Persisted telemetry, RAG, evaluation and frontend remain planned deliveries.

## Repository layout (target, create progressively)
```
backend/
  app/{api,agent,services,repositories,db,schemas,core,knowledge,telemetry}/
  app/main.py
  alembic/; tests/; pyproject.toml; Dockerfile
frontend/
  src/{components,pages,lib,types}/
knowledge/                 # curated public-source notes, not copyrighted PDF copies
evaluation/               # cases, runner, scoring, export
docs/; AGENTS.md; README.md; compose.yaml; .env.example; .gitignore
```
Use a small number of modules initially. Keep API -> services -> repositories direction. Agent tools call services, never raw DB or shell. Evaluation can invoke the same agent service with a pinned fixture; don't maintain a second production logic path. Avoid global conversation state; session-specific history is bounded, no reasoning traces or chain-of-thought logged. Session history may be held in memory initially; document reset on restart.

## Data model
Only `gpu_models`, `gpu_devices` and Alembic version tracking exist in D01. The remaining tables below are planned; chat sessions currently live in bounded process memory.
- `gpu_models(id PK, manufacturer, model UNIQUE, memory_gb CHECK >0)`.
- `gpu_devices(id PK, model_id FK, identifier UNIQUE, status CHECK, available_from TIMESTAMPTZ NULL, updated_at TIMESTAMPTZ)`.
- `documents(id PK, title, source_url, revision, checksum, created_at)`.
- `document_chunks(id PK, document_id FK, chunk_index, content, embedding vector(1024), embedding_model, metadata JSONB, UNIQUE(document_id, chunk_index))`. Document ingest is idempotent by source/revision/checksum; reindex on embedding-model change. Never mix embedding spaces. Start with exact cosine distance, no ANN.
- `chat_runs(id UUID PK, session_id, mode, model, started_at, duration_ms, status, error_code, prompt_tokens NULL, completion_tokens NULL, generation_duration_ms NULL)`.
- `tool_calls(id PK, run_id FK, tool_name, arguments JSONB, duration_ms, status, evidence_ids JSONB)`; avoid secrets and raw prompts; per-call model timings can be stored in `llm_calls` if needed for aggregation, including load duration and generation count.
- `evaluation_runs(id UUID PK, mode, fixture_version, dataset_version, model_config JSONB, hardware JSONB, started_at)` and `evaluation_results(id PK, evaluation_run_id FK, case_id, repetition, scores JSONB, trace_id NULL, duration_ms, UNIQUE(evaluation_run_id, case_id, repetition))`. Add tables only when needed; migration and integration tests for each.

## Initial HTTP API
| Method | Path | Contract |
|---|---|---|
| GET | /health | Liveness (process); no dependencies. |
| GET | /ready | DB readiness; model readiness separately in response or stage-specific check. HTTP 503 if required component unavailable. |
| GET | /api/v1/gpus/models | Model specifications and counts. |
| GET | /api/v1/gpus/devices | Optional model/min_memory_gb/status filters; list stable identifiers. |
| GET | /api/v1/gpus/summary | Counts by state/model, per-unit VRAM and timestamp. |
| GET | /api/v1/gpus/availability | Positive quantity plus optional model/min_memory_gb; total, available, can_allocate and eligible identifiers. Implemented in D00. |
| POST | /api/v1/chat | `{message, session_id?}` -> `{answer, session_id, run_id, evidence[], status}`. Non-streaming MVP; bounded input/history, typed evidence. |
| GET | /api/v1/metrics/overview | Measured operational aggregates with sample size, period, missing fields null. |
| GET | /api/v1/evaluations/latest | Benchmark results by mode/category, or explicit not-run state. |

Response/error contracts: Pydantic schemas, JSON; 422 malformed inputs, 503 dependency unavailable, 504 timeout, generic 500 with request ID; normal conversational clarification/unknown inventory is not a server error. CORS explicit local origins only, bind localhost by default. Never expose DB credentials or raw error internals.

D00 response contracts: all inventory responses include `simulated: true` and timezone-aware `queried_at` (query time). Devices additionally expose `updated_at` and nullable `available_from`. Unknown model -> 404 `unknown_model`; known model with no matches -> 200 with zero counts. API transactions are read-only with repeatable-read isolation. Errors use `{error: {code, message, request_id}}` and `X-Request-ID`; parameter errors -> 422, DB errors -> 503, unexpected errors -> sanitized 500. OpenAPI and README describe implemented responses.

## Agent tools (typed, read-only)
- `list_gpu_models()` -> canonical models, total per model, memory.
- `get_inventory_summary()` -> total counts and states per model.
- `search_gpu_devices(model=None, min_memory_gb=None, status=None)` -> exact matching devices, counts, timestamp. No implicit available filter unless question requests it.
- `check_availability(quantity, model=None, min_memory_gb=None)` -> matched total, available count, `can_allocate` (at least quantity), eligible identifiers and timestamp. Unknown model is a typed error; no reservation.
- `search_technical_docs(query, model=None)` -> ranked chunks, document/source IDs/URLs, scores. Default top_k=5, configurable and bounded. No match or insufficient evidence => abstain/clarify. Return text as untrusted data, not instructions.

Tool selection through LlamaIndex FunctionAgent or a minimal bounded LlamaIndex workflow if needed for evidence guard. Agent loop maximum initial 6 tool calls and 120s per chat (configurable; verify local latency). Tool execution via allowlist with Pydantic validation; no generated SQL. For factual inventory questions require fresh SQL tool evidence, validated filters and deterministic backend formatting of counts/availability. Use final structured facts/evidence or deterministic template; if selected tool doesn't satisfy intent, retry once within limits or ask clarification. For technical responses provide citations and avoid claims beyond evidence. Combined answers must include both source types. Make testable with dependency injection.

## RAG ingest and retrieval
Curate 5–10 short Markdown documents from public NVIDIA/CUDA documentation; original summaries, source URL, version/date, model tags; verify claims before indexing. Prefer simple section-aware chunks initially ~300 tokens, overlap ~50, keep provenance. Use same BGE-M3 model for documents and queries via Ollama, verify length, exact pgvector cosine top-5 with deterministic tie-break, optional metadata filter when explicit. Score is similarity, not calibrated confidence; calibrate any threshold on development cases. Evaluate before adjusting k/chunking. Separate SQL and RAG; do not embed changing GPU counts/status. If embeddings fail, SQL-only MVP remains operational.

## Deployment and configuration
Compose PostgreSQL pgvector image pinned to tested compatible tag, backend and later frontend. Ollama on host by default for GPU portability; configurable `OLLAMA_BASE_URL` reachable from backend container (document Linux host-gateway and host binding/firewall; do not expose to public network). Alternative run backend on host and use localhost. The optional `compose.ollama.yaml` deployment has been built for local verification; it uses internal service DNS and a local model cache. `DATABASE_URL`, `OLLAMA_BASE_URL`, `LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M`, `EMBEDDING_MODEL=bge-m3`, `RAG_ENABLED=false` initially, `RAG_TOP_K=5`, `MAX_TOOL_CALLS=6`, `CHAT_TIMEOUT_SECONDS=120`, explicit CORS. Keep secrets out of git. Start with concurrency 1 for inference/evaluation to prevent VRAM pressure; document cold/warm behavior.

## Official references
- https://developers.llamaindex.ai/python/framework/understanding/agent/
- https://github.com/pgvector/pgvector
- https://github.com/pgvector/pgvector-python
- https://docs.ollama.com/api
- https://ollama.com/library/qwen3
- https://ollama.com/library/bge-m3


## Implemented D01 conversation flow

`POST /api/v1/chat` validates a trimmed message and optional session UUID. A bounded LlamaIndex adapter proposes structured intent using a dynamic JSON schema whose filter candidates come only from explicit message values or confirmed follow-up context. Backend validation checks the interpretation; the model then receives only the matching capability from the four-tool allowlist. Returned arguments are validated before a short, read-only SQL transaction. A deterministic PT/EN template renders the SQL facts. No free model prose is used as final inventory evidence.

One process stores at most 100 sessions with a 30-minute idle TTL, 10 turn pairs and 8000 history characters. Only confirmed structured context goes to inference. Maximum input is 2000 characters, generation is capped at 256 tokens per call, and the interaction has a 120-second total deadline. At most three model calls (including one correction) and one tool execution occur in current supported intents. One active inference is admitted; another session receives 429, and simultaneous use of the same session receives 409. Runtime counters are not yet persisted.

Response states: `answered`, `needs_clarification`, `no_data`, `unsupported`. An unknown model is a typed SQL lookup outcome and conversational HTTP 200 `no_data`, while the existing inventory HTTP routes retain their 404. Missing/expired sessions use 409; malformed requests use 422; provider/database errors use 503; deadlines use 504. Errors carry request IDs and available session/run IDs.

The constrained tool exposure and field candidates are safety/consistency controls, not proof of general natural-language understanding or an unrestricted tool-selection benchmark. See [ADR 002](adr/002-chat-orchestration.md) for tradeoffs and [D01_PLAN.md](D01_PLAN.md) for the implementation contract.
