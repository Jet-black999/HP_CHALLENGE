# GPU Assistant

Read-only API for a **simulated** GPU inventory, developed for the HP ML/AI internship challenge. D00 inventory foundation and D01 conversational backend are verified. The D01 conversational backend adds validated tool calling and isolated session context; see [D01 verification](docs/D01_VALIDATION.md) for acceptance results and limits. RAG, persisted telemetry, frontend and dashboard follow the delivery plan.

The database is the source of inventory facts. The fixture contains 5 models and 19 devices: 10 available, 8 in use and 1 in maintenance. Device states are simulation choices, not measurements of physical hardware. There are no reservations or predicted release times.

## Conversational chat

`POST /api/v1/chat` accepts a message and an optional session UUID. Start in [Swagger](http://localhost:8000/docs) or use:

```bash
curl -s http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Existem duas A100 disponíveis?"}'
```

To continue, copy `session_id` from the response:

```json
{"message": "E três?", "session_id": "UUID returned by the first response"}
```

Responses include `answer`, `session_id`, `run_id`, `status` and `evidence`. Each factual answer uses a new read-only SQL tool result; evidence contains arguments, typed data and a query timestamp. The backend renders PT/EN factual text from those results. Unknown models return conversational `no_data` with HTTP 200; existing models with zero free units return `answered`. Other states are `needs_clarification` and `unsupported`. D00 inventory routes retain their existing status codes.

The model proposes intent through LlamaIndex. Conservative checks compare explicit model/count/memory/state and confirmed context. Only the matching capability from the four-tool allowlist is exposed in the next real Function Calling request. The returned name and arguments are validated again before SQL execution. At most one corrective model call is allowed. Current intents execute one tool per answered query; configured ceilings are not target counts.

Sessions are in memory with a 30-minute idle TTL and a maximum of 100 sessions. History retains up to 10 user/answer pairs and 8000 characters; inference receives compact confirmed structured context, rather than old inventory results. Restarting the API clears sessions. Deploy with **one worker**. Session UUIDs provide local continuity, not account authentication. A request that fails does not replace confirmed context.

Messages accept 1–2000 trimmed characters and reject extra fields. The total request deadline is 120 seconds, model output is bounded to 256 tokens per call, and inference admission is one request at a time. Same-session concurrency/unknown sessions return 409; capacity or inference saturation returns 429 with Retry-After; unavailable DB/model returns 503; timeout returns 504. Errors retain the request ID and may include session/run IDs. Run IDs are not persisted telemetry in D01.

Supported examples: model listing; overall summary; minimum per-device memory; model/state filtering; availability of a positive quantity; brief follow-ups such as “E três?”. Strict inequalities, multiple-model comparisons, negative/complement state filters and unclear expressions may request clarification. Reservations, SQL/shell commands and technical recommendations are outside this delivery. Future availability uses recorded estimates only. The semantic checks do not guarantee understanding of all natural language.

### Local model in Compose

An optional [compose.ollama.yaml](compose.ollama.yaml) runs the official Ollama image in the application network. It reuses `.tools/ollama-models` and binds the model API only to localhost:11434. Stop an existing host Ollama using that port before choosing this option.

```bash
docker compose -f compose.yaml -f compose.ollama.yaml up --build -d
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
```

The model must be present before chat can succeed; otherwise requests return 503. Use the same two Compose files for logs/down/restarts. In this workspace the tested provider is `.tools/uv-env/bin/podman-compose`, substituted for `docker compose`.

The configured D01 model variant is `qwen3:4b-instruct-2507-q4_K_M`, with `LLM_MODEL` configurable. The D00 `qwen3:4b` digest points to a Thinking variant and produced truncation/tool-selection failures in the bounded chat pipeline. Verification results, observed failures and configuration are recorded in [D01 validation](docs/D01_VALIDATION.md) and [ADR 002](docs/adr/002-chat-orchestration.md).

For real functional scenarios after startup:

```bash
backend/.venv/bin/python backend/scripts/smoke_chat.py --base-url http://localhost:8000
```

The verified run passed all 11 synthetic functional cases; these are not the held-out comparative benchmark. They cover PT/EN, fresh evidence, session continuity/isolation, filters, unknown models, future dates and unsupported actions.

For dependency/cancellation checks using real local dependencies:

```bash
backend/.venv/bin/python backend/scripts/smoke_chat_dependencies.py
```

The final automated suite passed 81 tests with PostgreSQL. The dependency script passed four scenarios (unreachable Ollama, absent model, unreachable database, one-second test deadline). See the D01 verification report for artifacts, prior failures and limitations.

## Start with Compose 

Requirements: Docker with Compose v2 and a working daemon, or Podman with a Compose provider. First startup needs network access to download images and Python dependencies. All published ports bind to localhost.

From the repository root:

```bash
cp .env.example .env
docker compose up --build -d
```

The one-shot `migrate` service applies migrations and an idempotent seed before starting the API. Subsequent starts preserve existing inventory state. API requests never migrate or reset the database.

- Interactive API documentation: http://localhost:8000/docs
- Liveness: http://localhost:8000/health
- Database readiness: http://localhost:8000/ready

For Podman, replace `docker compose` with `podman-compose` (or `podman compose` with a configured provider). See [local verification](docs/D00_VALIDATION.md) for the exact environment used during development.

```bash
docker compose logs api migrate
docker compose down
```

`down` preserves the named database volume. An explicit inventory reset command is documented below.

For local development with the verified Podman Compose provider, rebuilding an image did not always replace the running API container. After code changes, explicitly recreate only the API:

```bash
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml up --build -d
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api
```

## Run the backend on the host

Use Python 3.12 and uv. `backend/uv.lock` records exact resolved versions; the container installs the runtime-only, hash-locked `backend/requirements.txt` export.

```bash
cp .env.example .env
docker compose up -d db
uv sync --project backend --frozen
uv run --project backend alembic -c backend/alembic.ini upgrade head
uv run --project backend python -m app.db.seed
uv run --project backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`DATABASE_URL` in `.env` must point to the local DB port. Compose sets the internal database host to `db` independently. Defaults are local development credentials; use matching URL-encoded credentials if changing the connection URL. `POSTGRES_PORT` controls the published database port, not the internal container port.

## Inventory API

All endpoints below are read-only. OpenAPI at `/docs` includes query parameters and typed successful responses.

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Process liveness; does not require PostgreSQL or Ollama |
| GET | `/ready` | Checks inventory tables and pgvector; Ollama is not required in D00 |
| GET | `/api/v1/gpus/models` | Canonical models, VRAM per device and counts by state |
| GET | `/api/v1/gpus/devices` | Devices filtered by model, inclusive minimum VRAM and state |
| GET | `/api/v1/gpus/summary` | Overall and per-model inventory counts |
| GET | `/api/v1/gpus/availability` | At-least quantity check and eligible device identifiers |

Examples:

```bash
curl http://localhost:8000/api/v1/gpus/summary
curl 'http://localhost:8000/api/v1/gpus/devices?model=A100&min_memory_gb=80&status=AVAILABLE'
curl 'http://localhost:8000/api/v1/gpus/availability?model=A100&quantity=2'
```

The last request returns the following facts, plus a real `queried_at` timestamp:

```json
{
  "simulated": true,
  "quantity": 2,
  "model": "NVIDIA A100",
  "min_memory_gb": null,
  "total": 4,
  "available": 2,
  "can_allocate": true,
  "eligible_identifiers": ["A100-01", "A100-02"]
}
```

`can_allocate` describes the snapshot; it is not a reservation. Models accept case-insensitive canonical names and short aliases such as `A100` or `RTX 4090`, with surrounding/repeated whitespace normalized. Unknown models return 404; a known model with no matching/free devices returns a successful response with zero counts. Filters intersect. Memory is always per device, never summed to satisfy a single-device requirement.

Valid states: `AVAILABLE`, `IN_USE`, `MAINTENANCE`. Quantity must be a positive integer; minimum VRAM must be a nonnegative integer. Invalid parameters return 422. Inventory responses contain `simulated: true` and a timezone-aware `queried_at` (query time). Device `updated_at` records the last database change through the application/fixture; it is not live monitoring. Unknown `available_from` values are null.

API transactions use PostgreSQL read-only mode and a repeatable snapshot. The database enforces memory, state, uniqueness and foreign-key constraints. Alembic and fixture commands use separate write sessions. Statement timeout is 5 seconds and connection timeout is 3 seconds. SQL is constructed through SQLAlchemy bound parameters; users cannot submit SQL.

Errors follow this envelope; request IDs are also returned in `X-Request-ID`:

```json
{"error": {"code": "unknown_model", "message": "The requested GPU model is not in the inventory.", "request_id": "request UUID"}}
```

Dependency errors return 503 and unexpected errors return a sanitized 500. Raw SQL, credentials and exception messages are not returned. CORS allows configured local frontend origins.

## Tests

```bash
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
uv run --project backend pytest backend/tests -m 'not integration'
```

For integration tests, first create an **empty dedicated PostgreSQL database** named `gpu_assistant_test` using the same pgvector-enabled server:

```bash
docker compose exec db createdb -U gpu_assistant gpu_assistant_test
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:5432/gpu_assistant_test uv run --project backend pytest backend/tests
```

Integration tests migrate that database and roll back each fixture transaction. The test connection must be PostgreSQL and the database name must end in `_test`; production/application databases are rejected. Without `TEST_DATABASE_URL`, integration tests are explicitly skipped. A skipped suite does not verify PostgreSQL acceptance. Never point tests to an existing populated database.

## Seed and explicit development reset

The standard seed inserts missing records without overwriting existing states:

```bash
docker compose run --rm migrate python -m app.db.seed
```

For an intentional reset of the **simulated development inventory**, use both flags:

```bash
docker compose run --rm migrate python -m app.db.seed --reset --confirm-reset RESET_SIMULATED_INVENTORY
```

There is no mutation or reset HTTP endpoint.

## Optional local model compatibility check

Ollama is not required for inventory HTTP endpoints. The original isolated tool-selection script remains available for diagnostics. For a host Ollama installation, start the service, pull the configured model and sync dependencies:

```bash
OLLAMA_MODELS="$PWD/.tools/ollama-models" ollama serve
```

In another terminal:

```bash
ollama pull qwen3:4b-instruct-2507-q4_K_M
uv sync --project backend --frozen --group smoke
uv run --project backend --group smoke python backend/scripts/smoke_tool_calling.py
```

Use the original fixture for this check. It requests a real tool selection from Qwen3 through the LlamaIndex Ollama adapter, validates tool name/model/quantity and executes the inventory service against PostgreSQL. It does not implement production chat or establish agent accuracy. Thinking is disabled; context is 4096 tokens; one tool is offered; the configured chat timeout bounds the model call. Output contains only validated calls/evidence and version metadata, with no reasoning trace.

`OLLAMA_BASE_URL` defaults to `http://localhost:11434` on the host. Base Compose uses `OLLAMA_CONTAINER_BASE_URL` (default `http://host.docker.internal:11434`) for chat; Linux host binding/firewall must allow that container connection before chat can use it. The D00 smoke script runs on the host. The optional Ollama Compose deployment uses internal service DNS instead of host routing. Ollama model memory and CPU/GPU requirements depend on the installed model and available hardware.

## Repository walkthrough

For a file-by-file explanation in Portuguese, implemented features and a request-flow diagram, see the [repository and implementation guide](docs/REPOSITORY_GUIDE.md).

## Project structure and decisions

```text
backend/app/api/             HTTP routing
backend/app/services/        Inventory rules and typed results
backend/app/repositories/    SQLAlchemy queries
backend/app/db/              Models, sessions and fixture commands
backend/app/schemas/         Validated input and response contracts
backend/alembic/             Versioned PostgreSQL migrations
backend/tests/               Unit and real PostgreSQL integration tests
backend/scripts/             Opt-in model compatibility check
docs/                       Requirements, architecture, delivery and evaluation plans
```

See [requirements](docs/REQUIREMENTS.md), [architecture](docs/ARCHITECTURE.md), [decision record](docs/adr/001-architecture.md), [delivery plan](docs/IMPLEMENTATION_PLAN.md) and [verification record](docs/D00_VALIDATION.md).

The application uses a Python/FastAPI modular monolith and PostgreSQL with pgvector. SQL handles inventory, and future vector retrieval handles technical notes. Qwen3/Ollama/LlamaIndex implement the bounded conversational integration; see ADR 002 for the constrained tool exposure. PostgreSQL keeps structured and future vector storage together; no separate vector database or distributed workers are needed. Experiment results remain [not run](docs/BENCHMARK.md) until the benchmark is implemented and executed.
