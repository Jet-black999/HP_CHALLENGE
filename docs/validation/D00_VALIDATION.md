# D00 verification record

Verified on 24 November 2026. This records foundation checks, not benchmark results or production chat acceptance.

## Implemented scope

The workspace root is the implementation root. Planning documents were moved from `gpu-assistant-planning/` to root `AGENTS.md`, `CODEX_START.md` and `docs/`; original document contents were preserved except the implementation updates described here.

Implemented: Python/FastAPI inventory API, PostgreSQL/pgvector Compose, Alembic migration, idempotent seed and explicit development reset command, typed service/repository, bound SQL queries, API read-only transactions, validation/error responses, local CORS and unit/integration tests. Added the read-only availability HTTP endpoint to expose the same service intended for the future agent.

## Environment and dependencies

- Host Python: 3.14.10. An isolated Python **3.12.16** was downloaded through uv for the backend; the host interpreter was not changed.
- uv: 0.13.10, bootstrapped in `.tools/uv-env/`; Python/cache/model files remain local and ignored by Git.
- Runtime versions tested: FastAPI 0.165.0, SQLAlchemy 2.0.58, Pydantic 2.14.4, pydantic-settings 2.16.3, psycopg 3.3.9, Alembic 1.20.1, Uvicorn 0.54.0.
- Tests: Pytest 9.2.0, HTTPX 0.28.1, Ruff 0.17.6. Exact dependency resolution is in `backend/uv.lock`; runtime export has hashes in `backend/requirements.txt`.
- Docker CLI exists, but daemon access is denied for this user, and the Docker Compose plugin is absent. Rootless Podman works; `podman-compose` 1.6.0 was installed in the local tools environment. The application stack was actually built and started through that provider.
- PostgreSQL image tested and pinned: `pgvector/pgvector:pg16@sha256:018b4a92e634c3a5715f613dd43497e3d8028ae051be7ba6fd127bcffb0e7957`.
- Python base tested and pinned: `python:3.12-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d`.

## Commands and observed results

Local uv setup resolved and installed dependencies successfully:

```bash
UV_PYTHON_INSTALL_DIR="$PWD/.tools/python" UV_CACHE_DIR="$PWD/.tools/uv-cache" .tools/uv-env/bin/uv sync --project backend --group smoke
```

A separate PostgreSQL container `gpu-assistant-d00-db` was started on localhost:55432. Its application database was migrated/seeded and a separate empty `gpu_assistant_test` database was created for integration tests.

```bash
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:55432/gpu_assistant_test timeout 90 backend/.venv/bin/pytest backend/tests -q
```

Final result: **43 passed, 1 warning in 1.17s**. Coverage includes fixture counts/specifications, idempotent seed preserving status changes, aliases, inclusive/intersecting filters, unknown/injection-like models, zero availability, maintenance, per-device memory, invalid quantities, SQL constraints, actual API session write rejection, vector operation, readiness and sanitized failures. The remaining warning is Starlette's deprecation notice for its HTTPX TestClient backend; it did not cause a test failure. The initial sandbox-only TestClient attempt stalled and was interrupted; the successful suite ran with local network access outside that sandbox.

```bash
backend/.venv/bin/ruff check backend
backend/.venv/bin/ruff format --check backend
```

Result: lint passed; all 24 Python files formatted. The initial lint findings were fixed before these final checks.

```bash
podman build --tag localhost/gpu-assistant-api:d00 backend
.tools/uv-env/bin/podman-compose --file compose.yaml config --quiet
.tools/uv-env/bin/podman-compose --file compose.yaml up --detach --build
```

Result: image built; Compose parsed successfully; fresh Compose DB, one-shot migration/seed and API started. An actual HTTP client checked:

| Check | Observed |
|---|---|
| GET /health | 200 |
| GET /ready | 200 |
| GET /docs | 200 |
| GET /api/v1/gpus/summary | 19 total, 10 available, 8 in use, 1 maintenance; five correct model specifications |
| GET /api/v1/gpus/availability?model=A100&quantity=3 | 4 total, 2 available, can_allocate=false; A100-01 and A100-02 eligible |
| GET /api/v1/gpus/devices?model=B100 | 404 |
| POST /api/v1/gpus/devices | 405 |

```bash
DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:5432/gpu_assistant backend/.venv/bin/alembic -c backend/alembic.ini check
```

Result: `No new upgrade operations detected.` The ORM metadata matches the migrated Compose database.

## Real model tool-calling smoke check

Ollama was started on localhost:11434 with `OLLAMA_MODELS` pointing to `.tools/ollama-models`, parallelism 1 and keep-alive 0. `ollama pull qwen3:4b` completed. Ollama detected CPU execution and no available inference GPU; the simulated inventory is unrelated to host hardware.

From `backend/`, after migration and seed on the isolated development DB:

```bash
export DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:55432/gpu_assistant
.venv/bin/alembic upgrade head
.venv/bin/python -m app.db.seed
timeout 150 .venv/bin/python scripts/smoke_tool_calling.py
```

Result: **passed**. The real model selected `check_availability` with `model=A100` and integer `quantity=2`. Validated execution through the inventory service returned 4 total, 2 available, can_allocate=true and identifiers A100-01/A100-02. Evidence query time: `2026-11-24T23:49:55.635589Z`.

- LlamaIndex core: 0.14.26; Ollama adapter: 0.12.0.
- Model digest: `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`.
- Thinking disabled, context 4096, temperature 0, request timeout 120 seconds.
- Ollama reports version `0.0.0`; this is the actual installed build's reported value, not a verified upstream release identifier.

This checks a real LlamaIndex adapter/tool-selection path and SQL evidence. A complete FunctionAgent conversation loop, repeated reliability, session handling and PT/EN behavior remain D01 acceptance work. No accuracy, throughput or latency benchmark is inferred from this check.

## Local services and limitations

The Compose API is available at http://localhost:8000/docs and its database at localhost:5432. The separate integration/development database container uses localhost:55432. To stop services while retaining their data:

```bash
.tools/uv-env/bin/podman-compose --file compose.yaml down
podman stop gpu-assistant-d00-db
```

The temporary host Ollama service was stopped after verification; downloaded model files remain local in `.tools/ollama-models`. Restart with `OLLAMA_MODELS="$PWD/.tools/ollama-models" ollama serve` from the repository root when needed. Neither container-to-host Ollama access nor Docker's own Compose implementation was verified; the checked Compose provider was Podman. A final clean-clone rehearsal remains D03. No commits, public publication, recruitment contact or benchmark execution was performed.
