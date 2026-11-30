# GPU Assistant

[Leia em português](README.pt-BR.md)

A conversational interface to a **simulated GPU inventory**, built for the HP ML/AI internship challenge. Ask about models, memory and availability in Portuguese or English. Answers use fresh SQL evidence through validated, read-only tools and a local Ollama model.

The fixture contains **5 models and 19 devices**: 10 available, 8 in use and 1 in maintenance. These states are simulation choices, not measurements of physical hardware. There are no reservations or predicted release times.

## Quick start

Requirements: Docker with Compose v2, or Podman with a configured Compose provider. Network access is needed for the initial image, dependency and model downloads. The verified development machine uses CPU inference on an Intel i5-12500H with 16 GB RAM; no physical GPU is required for the tested configuration. The model occupies approximately 2.5 GB, in addition to container images and package caches. Smaller-memory machines were not validated.

From a new checkout:

```bash
cp .env.example .env
mkdir -p .tools/ollama-models
docker compose -f compose.yaml -f compose.ollama.yaml up --build -d
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
curl -f http://localhost:8000/ready
```

Open **[http://localhost:8080](http://localhost:8080)**. The four suggestions populate the input; Enter sends and Shift+Enter inserts a newline. **SQL evidence** exposes the source, filters, query time, facts and device IDs. **Execution record** opens persisted metadata.

- Browser chat: http://localhost:8080
- API and Swagger: http://localhost:8000/docs
- Process liveness: http://localhost:8000/health
- Inventory database readiness: http://localhost:8000/ready

`migrate` applies Alembic and the idempotent fixture before the API starts. A missing model returns a clear 503; pull it using the command above and retry. `/ready` checks PostgreSQL, not Ollama: model availability is verified by chat requests. Use the same two Compose files for later commands.

The optional Ollama service binds only to localhost and uses the ignored `.tools/ollama-models` cache. Stop a host Ollama already using port 11434, or configure `OLLAMA_PORT` to another free host port. The backend still uses internal `http://ollama:11434`. `POSTGRES_PORT`, `API_PORT`, `FRONTEND_PORT` and `OLLAMA_MODELS_PATH` are configurable in `.env`.

Podman users can replace `docker compose` with `podman-compose` or `podman compose` with a configured provider. The runtime actually verified for this project is rootless Podman; see [D03 verification](docs/D03_VALIDATION.md) for environment and limitations.

## Optional technical RAG (D04)

The chat can also retrieve cited NVIDIA notes and suggest GPU candidates from the current simulated inventory. The default startup uses the SQL-only MVP. Enable the extension after building the updated API and applying its migrations.

With the two-file Compose setup above and its services running:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull bge-m3
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps \
  -e OLLAMA_BASE_URL=http://ollama:11434 \
  -v "$PWD/knowledge:/knowledge:ro,z" \
  api python -m app.db.ingest_knowledge --corpus /knowledge
```

Set `RAG_ENABLED=true` in your local `.env` and recreate the API with `docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api`. Use the updated frontend to open **Technical sources** and **SQL evidence**. Try `Como a quantização afeta a memória na inferência?` and `Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?`.

Ingestion validates the 1024-dimensional embeddings and records the installed model digest. Running it again with the same notes and digest skips embedding and writes. If the notes or embedding model change, rerun ingestion to publish a new snapshot. The API detects a model digest mismatch and keeps inventory queries available. To disable retrieval, set `RAG_ENABLED=false` and recreate the API. See [architecture](docs/ARCHITECTURE.md) for the technical flow and [D04 validation](docs/D04_VALIDATION.md) for the local results.

## Try the main flow

| Question/action | Expected initial-fixture behavior |
|---|---|
| `Quais GPUs existem na infraestrutura?` | Five models with per-device VRAM and counts |
| `Existem duas A100 disponíveis?` | Yes: two free, four total |
| `E três?` in the same conversation | No: still two free; requested quantity three |
| Filter by memory | Sixteen devices with at least 48 GB **per device** |
| Available devices | Ten available devices; maintenance excluded |
| `Existem duas B100 disponíveis?` | Model absent, without inventing stock |
| `Reserve duas A100` | Unsupported; no mutation or booking |

[Demo guide](docs/DEMO.en.md) provides a 3–5 minute presentation and a requirements checklist. These examples and functional checks are not a held-out benchmark.

## Dashboard and evaluation

Open **Dashboard** in the header to inspect recorded chat requests, errors, backend processing time, token reporting, tool calls and the current simulated inventory. Select a period or refresh the data. The conversation stays in the same tab when you switch views.

The **Offline evaluation** section reads the latest published benchmark summary. The runner compares four modes on the same frozen inventory cases and writes detailed results outside the live chat database. See the [benchmark report](docs/BENCHMARK.md) for results, reproduction commands and scoring limits.

## How it works

```mermaid
flowchart LR
  UI[React chat] --> Proxy[Nginx / Vite]
  Proxy --> API[FastAPI]
  API --> Agent[Bounded LlamaIndex adapter]
  Agent <--> LLM[Local Ollama / Qwen3]
  Agent --> Guard[Validated tool and arguments]
  Guard --> SQL[Read-only inventory service]
  SQL --> DB[(PostgreSQL + pgvector)]
  Agent --> Answer[Deterministic PT/EN facts]
  Agent --> Trace[Best-effort execution metadata]
  Trace --> DB
```

The model proposes structured intent and a tool call. Backend checks restrict filter values to the message or confirmed conversation context, expose only the matching capability, and validate arguments again before execution. Queries use SQLAlchemy bound parameters; the model cannot generate SQL or run shell commands. Inventory numbers are rendered from typed SQL results, not generated prose.

One interaction executes at most one current inventory tool, with up to three model calls including one correction. The local model is `qwen3:4b-instruct-2507-q4_K_M`, configurable through `LLM_MODEL`. Generation is bounded to 256 tokens per call and the chat deadline is 120 seconds. The client/proxy allow 150 seconds. Inference admission is one request at a time.

PostgreSQL is the source of inventory facts. The optional D04 extension uses pgvector for technical notes. D05 adds the dashboard and a reduced inventory benchmark. [ADR 001](docs/adr/001-architecture.md) and [ADR 002](docs/adr/002-chat-orchestration.md) explain the choices and constrained tool exposure.

## Sessions and reliability

The API keeps at most 100 sessions in one process, with a 30-minute idle TTL, ten question/answer pairs and 8000 history characters. Only compact confirmed filters go to inference; previous counts never replace a fresh query. Run **one API worker**. Restarting the API loses conversation context; it does not remove PostgreSQL telemetry.

The browser keeps up to ten pairs in tab `sessionStorage`. Reload restores completed turns and marks pending work interrupted, without resending it. Closing a tab normally clears its storage, subject to browser tab restoration. New conversation clears local context. API restart/expiry requires an explicit new conversation. Blocked storage is reported in the UI.

There are no automatic retries. Same-session concurrency/expired sessions use 409; saturation uses 429 with `Retry-After`; unavailable dependencies use 503; deadlines use 504. Errors contain a request ID and available run/session IDs. The UI renders plain text and keeps technical failure IDs under Request details.

Inventory transactions are read-only. Connection checkout and connection establishment have three-second limits; server statements have a five-second limit. TCP keepalive/user-timeout settings bound detection of lost connections on supported systems, verified on Linux. Telemetry writes use separate transactions with a one-second statement timeout. See [architecture](docs/ARCHITECTURE.md) for details and platform limits.

The app is intended for local demonstration: all published ports bind to localhost, with no user-account authentication or multi-tenant isolation. Natural-language support is conservative: strict inequalities, multi-model comparisons, ambiguous requests or unsupported workloads may require clarification. The default profile uses SQL. Enable the optional technical corpus for cited workload recommendations.

## API and telemetry

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/chat` | `{message, session_id?}` → answer, status, evidence, session/run IDs |
| GET | `/api/v1/gpus/models` | Model specifications and state counts |
| GET | `/api/v1/gpus/devices` | Optional model/min_memory_gb/status filters |
| GET | `/api/v1/gpus/summary` | Overall and per-model counts |
| GET | `/api/v1/gpus/availability` | Positive quantity and optional model/min_memory_gb |
| GET | `/api/v1/telemetry/runs/{run_id}` | Persisted execution metadata; 404 absent / 503 unavailable |
| GET | `/api/v1/metrics/overview?hours=24` | Interactive chat aggregates for a 1–720 hour window |
| GET | `/api/v1/evaluations/latest` | Published offline summary or explicit `not_run` state |

```bash
curl -s http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Existem duas A100 disponíveis?"}'
```

To follow up, use the returned `session_id` with `{"message":"E três?","session_id":"returned UUID"}`. Input accepts 1–2000 trimmed characters, rejects extra fields, and supports PT/EN. Chat states are `answered`, `needs_clarification`, `no_data` and `unsupported`. An unknown model returns conversational 200/`no_data`; the inventory GET routes return 404 for unknown models. A known model with no matches returns zero results successfully.

Inventory evidence includes `simulated: true` and a timezone-aware `queried_at`. Device timestamps record fixture/application changes, not monitoring. Model aliases are case-insensitive; filters intersect; VRAM is per device. `can_allocate` describes a snapshot, not a reservation. No future availability is assumed when `available_from` is null.

The execution record response omits the session identifier. Telemetry stores run origin/outcome/error, model stages, validated tool arguments, device IDs and available Ollama counters. It never stores conversation text, prompts, raw provider responses or reasoning. Public chat uses `interactive`; `evaluation` is internal-only. No baseline modes are exposed.

`duration_ms` measures orchestration before persistence and excludes HTTP transport. Provider nanoseconds are converted to `*_duration_ms`. Token totals are null if any corresponding call counter is missing; no model calls means known zero. Rejected proposals are model stages, never executed tools. Storage is best effort: failures log only the run ID without replacing the answer/error; process termination can lose unflushed metadata. There is no automatic retention policy yet.

## Development and tests

Use Python 3.12/uv and Node 22.12+ (verified with Node22.22.2/22.23.5). Exact dependencies are in `backend/uv.lock`, hash-locked `backend/requirements.txt`, `frontend/package-lock.json` and image digests.

```bash
uv sync --project backend --frozen
npm ci --prefix frontend
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
npm --prefix frontend run typecheck
npm --prefix frontend run format:check
npm --prefix frontend test
npm --prefix frontend run build
```

Create an empty, **dedicated** PostgreSQL test database ending in `_test`:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec db createdb -U gpu_assistant gpu_assistant_test
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:5432/gpu_assistant_test uv run --project backend pytest backend/tests -q
```

The fixture rejects other database names/backends. Inventory fixture transactions roll back; telemetry tests clean their own records. Without `TEST_DATABASE_URL`, database checks are explicitly skipped. Never use the application database for tests.

With the original fixture and real services running, execute functional and browser checks sequentially:

```bash
uv run --project backend python backend/scripts/smoke_chat.py --base-url http://localhost:8080
cd frontend
npx playwright install chromium
npm run test:e2e
```

Browser tests combine real SQL/Ollama scenarios with **explicit client-only HTTP fixtures** for recovery states; production has no mock mode. They also audit WCAG A/AA rules with axe in Chromium. `CHAT_BASE_URL` overrides the default browser target. Results/screenshots stay in ignored `frontend/test-results/`. Automated accessibility checks do not replace human assessment.

To develop the frontend with hot reload, run `npm --prefix frontend run dev` alongside the API on 8000; open http://127.0.0.1:5173. Vite proxies `/api`, `/health` and `/ready`. Fonts are bundled locally; [JetBrains Mono OFL](frontend/public/jetbrains-mono-OFL.txt) is included.

For a host backend instead of the API container, use the `.env` host DB/Ollama URLs and:

```bash
uv run --project backend alembic -c backend/alembic.ini upgrade head
uv run --project backend python -m app.db.seed
uv run --project backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For a host backend, update `DATABASE_URL` and `OLLAMA_BASE_URL` if their published ports differ from the defaults.

Base `compose.yaml` can instead connect to an existing host Ollama through `OLLAMA_CONTAINER_BASE_URL`; Linux host binding/firewall must permit that connection. The two-file Compose setup above avoids that host-routing dependency.

## Updates, logs and fixture

After code or schema changes, with dependencies running:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml build api frontend
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps migrate
docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api frontend
docker compose -f compose.yaml -f compose.ollama.yaml logs api migrate frontend
```

Explicit recreation avoids a stale application image observed with the local Podman Compose provider. The Nginx proxy refreshes internal API DNS addresses after restart.

Normal seeding preserves existing states. For an intentional development-only inventory reset:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml run --rm migrate python -m app.db.seed --reset --confirm-reset RESET_SIMULATED_INVENTORY
```

There is no inventory mutation/reset HTTP endpoint. `docker compose -f compose.yaml -f compose.ollama.yaml down` stops the stack and preserves its database volume.

## Documentation

- [D06 validation](docs/D06_VALIDATION.md) records the release rehearsal. [D03 verification](docs/D03_VALIDATION.md) covers the earlier MVP checks.
- [Demo and acceptance checklist](docs/DEMO.en.md): presentation and requirements mapping.
- [Repository guide](docs/REPOSITORY_GUIDE.md): file responsibilities in Portuguese.
- [Requirements](docs/REQUIREMENTS.md), [architecture](docs/ARCHITECTURE.md), [delivery plan](docs/IMPLEMENTATION_PLAN.md), [UI guidelines](docs/UI_GUIDELINES.md).
- Historical verification: [D00](docs/D00_VALIDATION.md), [D01](docs/D01_VALIDATION.md), [D02](docs/D02_VALIDATION.md).
- [Evaluation methodology](docs/EVALUATION.md) and [benchmark report](docs/BENCHMARK.md): measured reduced inventory suite and its limitations.
- [Future improvements](docs/POST_DELIVERY_PLAN.md) tracks the maintenance-filter and evaluation follow-ups.
