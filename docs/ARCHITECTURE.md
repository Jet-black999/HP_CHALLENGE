# Architecture

[Leia em português](ARCHITECTURE.pt-BR.md)

Modular monolith with FastAPI, Pydantic v2, SQLAlchemy 2-style interfaces, Alembic, PostgreSQL with pgvector extension, local Ollama and a bounded LlamaIndex adapter (ADR 002). Use Python 3.12, Qwen3 4B Instruct configurable, BGE-M3 embeddings (verify dimension 1024 at runtime before storing), Pytest, Python's statistics module, React/TS/Vite/Tailwind/Recharts/Lucide. Use exact tested dependency versions/lockfiles. No Redis, Celery, separate vector DB, Go, or multiagent services.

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
D00 inventory, D01 conversational backend, D02 chat/telemetry and D03 MVP revision are implemented at the workspace root. Commands, results and limitations are recorded in [D00_VALIDATION.md](D00_VALIDATION.md), [D01_VALIDATION.md](D01_VALIDATION.md), [D02_VALIDATION.md](D02_VALIDATION.md) and [D03_VALIDATION.md](D03_VALIDATION.md). The optional D04 extension adds technical retrieval. D05 adds the dashboard and a reduced, offline inventory comparison.

## Repository layout
```
backend/
  app/{api,agent,services,repositories,db,schemas,core,data}/
  app/main.py
  alembic/, tests/, scripts/, pyproject.toml, Dockerfile
frontend/
  src/                  # chat, dashboard, client and styling
knowledge/              # curated public-source notes
evaluation/             # versioned cases and measured JSONL/CSV
docs/, README.md, compose.yaml, compose.ollama.yaml, .env.example
```
Use a small number of modules initially. Keep API -> services -> repositories direction. Agent tools call services, never raw DB or shell. Evaluation can invoke the same agent service with a pinned fixture; don't maintain a second production logic path. Avoid global conversation state; session-specific history is bounded, no reasoning traces or chain-of-thought logged. Session history may be held in memory initially; document reset on restart.

## Data model
The application stores inventory, chat telemetry and the D04 technical corpus. Conversation context remains in bounded process memory. The offline runner exports results to files, and the API serves a packaged summary.
- `gpu_models(id PK, manufacturer, model UNIQUE, memory_gb CHECK >0)`.
- `gpu_devices(id PK, model_id FK, identifier UNIQUE, status CHECK, available_from TIMESTAMPTZ NULL, updated_at TIMESTAMPTZ)`.
- `documents(id PK, title, source_url, source_version, checksum, embedding_digest)`.
- `document_chunks(id PK, document_id FK, content_en, content_pt, models[], topics[], embedding vector(1024))`. Stable chunk IDs come from note and section IDs. Ingestion compares hashes and the embedding digest. The database performs exact cosine search.
- `chat_runs(run_id UUID PK, session_id NULL, origin, model, started_at TIMESTAMPTZ, duration_ms, status, outcome NULL, error_code NULL, input_tokens NULL, output_tokens NULL)`.
- `tool_calls` and `llm_calls`: `id PK, run_id FK, sequence, name, duration_ms, status, arguments JSONB NULL, evidence_ids JSONB`, plus nullable `prompt_eval_count`, `eval_count`, `load_duration_ms`, `prompt_eval_duration_ms`, `eval_duration_ms`. Tool rows use validated arguments/device IDs; model rows use interpretation/selection/correction stages and counters. No raw prompts or conversation text.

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
| GET | /api/v1/telemetry/runs/{run_id} | D02 persisted metadata, 404 missing / 503 unavailable. |
| GET | /api/v1/metrics/overview | Interactive PostgreSQL aggregates with sample size, period and nullable token counts. |
| GET | /api/v1/evaluations/latest | Versioned benchmark aggregates by experiment, or an explicit not-run state. |

Response/error contracts: Pydantic schemas, JSON; 422 malformed inputs, 503 dependency unavailable, 504 timeout, generic 500 with request ID; normal conversational clarification/unknown inventory is not a server error. CORS explicit local origins only, bind localhost by default. Never expose DB credentials or raw error internals.

D00 response contracts: all inventory responses include `simulated: true` and timezone-aware `queried_at` (query time). Devices additionally expose `updated_at` and nullable `available_from`. Unknown model -> 404 `unknown_model`; known model with no matches -> 200 with zero counts. Inventory transactions are read-only with repeatable-read isolation; telemetry writes are separate. Errors use `{error: {code, message, request_id}}` and `X-Request-ID`; parameter errors -> 422, DB errors -> 503, unexpected errors -> sanitized 500. OpenAPI and README describe implemented responses.

## Agent tools (typed, read-only)
- `list_gpu_models()` -> canonical models, total per model, memory.
- `get_inventory_summary()` -> total counts and states per model.
- `search_gpu_devices(model=None, min_memory_gb=None, status=None)` -> exact matching devices, counts, timestamp. No implicit available filter unless question requests it.
- `check_availability(quantity, model=None, min_memory_gb=None)` -> matched total, available count, `can_allocate` (at least quantity), eligible identifiers and timestamp. Unknown model is a typed error; no reservation.
- `search_technical_docs(query, model=None)` -> ranked chunks, document/source IDs/URLs, scores. Default top_k=5, configurable and bounded. No match or insufficient evidence => abstain/clarify. Return text as untrusted data, not instructions.

Tool selection through LlamaIndex FunctionAgent or a minimal bounded LlamaIndex workflow if needed for evidence guard. Agent loop maximum initial 6 tool calls and 120s per chat (configurable; verify local latency). Tool execution via allowlist with Pydantic validation; no generated SQL. For factual inventory questions require fresh SQL tool evidence, validated filters and deterministic backend formatting of counts/availability. Use final structured facts/evidence or deterministic template; if selected tool doesn't satisfy intent, retry once within limits or ask clarification. For technical responses provide citations and avoid claims beyond evidence. Combined answers must include both source types. Make testable with dependency injection.

## RAG ingest and retrieval
D04 embeds compact bilingual Markdown sections covering the five simulated GPU models, inference memory and fine-tuning. It records their source and revision, verifies embedding dimensions and ranks with exact cosine distance. A topic and the applicable GPU models limit the retrieved scope. The score ranks passages. The model and backend check whether the retrieved passage supports the question. See the implemented D04 flow below.

## Deployment and configuration
Compose PostgreSQL pgvector image pinned to tested compatible tag, backend and static React frontend (localhost8080; Nginx proxy to API8000). Ollama on host by default for GPU portability; configurable `OLLAMA_BASE_URL` reachable from backend container (document Linux host-gateway and host binding/firewall; do not expose to public network). Alternative run backend on host and use localhost. The optional `compose.ollama.yaml` deployment has been built for local verification; it uses internal service DNS and a local model cache. `DATABASE_URL`, `OLLAMA_BASE_URL`, `LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M`, `EMBEDDING_MODEL=bge-m3`, `RAG_ENABLED=false` initially, `RAG_TOP_K=5`, `MAX_TOOL_CALLS=6`, `CHAT_TIMEOUT_SECONDS=120`, explicit CORS. Keep secrets out of git. Start with concurrency 1 for inference/evaluation to prevent VRAM pressure; document cold/warm behavior.

## Official references
- https://developers.llamaindex.ai/python/framework/understanding/agent/
- https://github.com/pgvector/pgvector
- https://github.com/pgvector/pgvector-python
- https://docs.ollama.com/api
- https://ollama.com/library/qwen3
- https://ollama.com/library/bge-m3


## Implemented D01 conversation flow

`POST /api/v1/chat` validates a trimmed message and optional session UUID. A bounded LlamaIndex adapter proposes structured intent using a dynamic JSON schema whose filter candidates come only from explicit message values or confirmed follow-up context. Backend validation checks the interpretation; the model then receives only the matching capability from the four-tool allowlist. Returned arguments are validated before a short, read-only SQL transaction. A deterministic PT/EN template renders the SQL facts. No free model prose is used as final inventory evidence.

One process stores at most 100 sessions with a 30-minute idle TTL, 10 turn pairs and 8000 history characters. Only confirmed structured context goes to inference. Maximum input is 2000 characters, generation is capped at 256 tokens per call, and the interaction has a 120-second total deadline. At most three model calls (including one correction) and one tool execution occur in current supported intents. One active inference is admitted; another session receives 429, and simultaneous use of the same session receives 409. D02 persists runtime counters and execution metadata.

Response states: `answered`, `needs_clarification`, `no_data`, `unsupported`. An unknown model is a typed SQL lookup outcome and conversational HTTP 200 `no_data`, while the existing inventory HTTP routes retain their 404. Missing/expired sessions use 409; malformed requests use 422; provider/database errors use 503; deadlines use 504. Errors carry request IDs and available session/run IDs.

The constrained tool exposure and field candidates are safety/consistency controls, not proof of general natural-language understanding or an unrestricted tool-selection benchmark. See [ADR 002](adr/002-chat-orchestration.md) for tradeoffs and [D01_PLAN.md](D01_PLAN.md) for the implementation contract.


## Implemented D02 browser and telemetry flow

The React client uses same-origin `/api/v1/chat` through Vite5173 (development) or Nginx8080 (Compose). It renders text, preserves up to ten question/answer pairs plus session in tab `sessionStorage`, marks pending requests interrupted on reload, and requires explicit new conversation after server expiry/restart. Inventory evidence is initially collapsed. The frontend never accesses Ollama or PostgreSQL directly. D03 bundles JetBrains Mono locally, with system fallbacks and its OFL notice; no runtime font CDN is used.

`ChatService.run` creates a per-request trace before admission/session checks. Context-local model spans receive only allowlisted Ollama counters through the pinned LlamaIndex adapter. Model validation failures remain model spans; only actual dispatcher executions create tool spans. A monotonic duration ends before persistence. Origins are `interactive` for HTTP and `evaluation` only through an internal keyword; production baselines remain forbidden.

A separate SQLTelemetry engine/transaction persists the run and its children atomically. Connection timeout is 3 seconds and each telemetry statement has a 1-second limit. Failure emits a sanitized run-ID warning without masking the answer/error. Ordinary async cancellation records cancelled spans on unwinding; process termination/repeated cancellation can prevent flush. Run totals require all corresponding model counters; no calls yields zero. Rejected requests that reached the validated service are traced; request-body validation failures occur before it and have no run.

`GET /api/v1/telemetry/runs/{run_id}` exposes typed metadata that omits conversation text and session identifiers. Nginx uses a resolver from its container's `/etc/resolv.conf` and a five-second DNS cache, so API address changes do not require restarting the frontend. Proxy/client read deadlines are 150 seconds; the configured chat deadline stays 120. See [D02 plan](D02_PLAN.md) for scope and [D02 verification](D02_VALIDATION.md) for actual evidence.

D02 frontend file layout is intentionally flat (`App.tsx`, `Evidence.tsx`, `api.ts`, `storage.ts`, `types.ts`, `style.css`); D05 adds `Dashboard.tsx` to that layout. Telemetry remains in `services/telemetry.py`, `schemas/telemetry.py`, `api/telemetry.py` and `db/models.py`, without an extra package.

Proxy configuration references: [Vite server.proxy](https://vite.dev/config/server-options.html#server-proxy) and [Nginx proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout).


## D03 reliability and presentation refinements

The candidate requested a CLI-inspired presentation, following Hack Brasil's restrained monochrome/monospaced direction. Four inventory shortcuts and chat behavior remain; decorative slogans, repeated badges and exposed implementation labels were removed. See [UI guidelines](UI_GUIDELINES.md) and [demo guide](DEMO.en.md). Runtime guards reject malformed nested device evidence, and error identifiers remain expandable.

SQLAlchemy pool checkout and libpq connection establishment are limited to three seconds. Client-side TCP keepalives use idle2s/interval1s/count2 and `tcp_user_timeout=3000ms` to detect lost established connections on supported systems. The API Compose service also uses resolver options `timeout:1`, `attempts:1`, `ndots:0`; connection timeout alone does not adequately bound missing-service DNS lookups in the tested rootless network. These network controls complement, rather than replace, the PostgreSQL statement timeout. Verified behavior and limits are recorded in D03_VALIDATION.md.

Ollama Compose now permits a configurable host port/cache path for isolated reproduction, keeping internal service DNS unchanged. D03 validates a new code/dependency environment and database volume while explicitly reusing existing image/weight caches. It does not claim a fresh operating system or a completed comparative benchmark.

References for the connection controls: [PostgreSQL16 libpq parameters](https://www.postgresql.org/docs/16/libpq-connect.html#LIBPQ-PARAMKEYWORDS), [Compose DNS options](https://docs.docker.com/reference/compose-file/container-spec/#dns_opt).


## D04 technical retrieval

The optional extension uses a bilingual curated corpus in `knowledge/`. Each Markdown section has a stable ID and explicit source metadata. Sections are concise and are embedded together with their document title in both languages. PostgreSQL stores the content, document checksum, source URL/revision, embedding digest and 1024-dimensional vector.

An explicit CLI ingestion validates the whole corpus and embedding dimensions. It skips an identical corpus and model. When either changes, it prepares all vectors before writing and atomically replaces only the technical corpus. The query retrieves against a read-only snapshot, verifies the digest and uses the pgvector cosine distance with stable chunk IDs for tie-breaking.

The chat routes explicit technical signals before the inventory interpreter. Inventory-only questions still use the D03 interpreter and SQL dispatcher. Technical lookups filter by topic and explicit GPU. Combined questions validate the filters, query available devices, then rank technical excerpts within the matching GPU models. The Qwen3 source selection schema permits only IDs from the retrieved set. The backend renders the curated excerpts and their citation numbers. Available quantities and VRAM per device come from SQL. Technical questions do not overwrite the prior inventory intent kept for short follow-ups.

The existing chat response includes a new discriminator value, `search_technical_docs`, with a source of `technical_corpus`. The frontend accepts both evidence types and hides details until opened. The RAG stages log durations and source IDs through the existing telemetry. Raw questions and excerpts are excluded from persisted telemetry. The flag starts disabled. A technical outage can leave verified SQL facts available in a mixed response.

The initial scope covers the curated topics and one workload per question. Mixed answers support one named GPU or an inclusive per-device VRAM minimum for a broad candidate search. Exact eligibility for a model or runtime configuration needs further evidence. Unknown model, unsupported filters and missing workload constraints can trigger clarification or abstention. Approximate indexing and comparative benchmark results stay outside D04.

## D05 dashboard and offline evaluation

The dashboard queries `/api/v1/gpus/summary`, `/api/v1/gpus/devices` and interactive aggregates from `/api/v1/metrics/overview`. PostgreSQL aggregates a window of 1 to 720 hours. The summary includes the number of runs, errors, cancellations, mean, P95, reported tokens and tool counts. Input and output token coverage are reported separately.

The offline runner compares the four modes on a fixed fixture. It invokes the production chat service in process for the tool modes and writes its traces to offline artifacts. `/api/v1/evaluations/latest` serves the validated packaged summary or reports `not_run` when the file is absent. See the [methodology](EVALUATION.md) and [measured results](BENCHMARK.md).
