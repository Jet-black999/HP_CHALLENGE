# Development, testing and maintenance

Follow the [Quick Start](../README.md#quick-start) for the local stack. Use both Compose files for stack operations. With Podman, substitute `podman-compose` or `podman compose` with a configured provider. Run the commands below from the repository root unless the command changes directory.

## Toolchain and checks

Use Python 3.12 with uv and Node 22.12 or later. Development used Node 22.22.2 on the host and 22.23.5 in the build image. Dependency versions are pinned in `backend/uv.lock`, the hashed `backend/requirements.txt`, `frontend/package-lock.json` and the Compose and Dockerfile image digests.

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

### PostgreSQL integration tests

Start the local stack, then create a separate, empty PostgreSQL database whose name ends in `_test`:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec db createdb -U gpu_assistant gpu_assistant_test
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:5432/gpu_assistant_test uv run --project backend pytest backend/tests -q
```

Use the port and credentials for your local setup. The fixture rejects other database engines and names without the `_test` suffix. Without `TEST_DATABASE_URL`, the database tests are skipped. Inventory fixture transactions roll back, and telemetry tests remove their own records from the dedicated database.

### Real-service and browser tests

With the initial fixture, PostgreSQL and Ollama running, run these checks sequentially:

```bash
uv run --project backend python backend/scripts/smoke_chat.py --base-url http://localhost:8080
cd frontend
npx playwright install chromium
npm run test:e2e
```

The browser suite exercises actual SQL and Ollama responses and uses intercepted HTTP responses to test browser recovery paths. The suite also runs an axe audit for WCAG A/AA rules. Set `CHAT_BASE_URL` to use a different local instance. Browser results are written under `frontend/test-results/`.

For RAG scenarios, first [enable and index the corpus](../README.md#enable-technical-rag). With the stack running, use the following commands from the repository root:

```bash
uv run --project backend python backend/scripts/smoke_rag.py --base-url http://localhost:8080
RAG_TEST=1 npm --prefix frontend run test:e2e -- rag.spec.ts
```

For the offline benchmark runner, use the [reproduction steps](BENCHMARK.md#reproduction). The [validation archive](validation/README.md) records which scenarios and environments were exercised.

## Run on the host with hot reload

With the database and model available, set `DATABASE_URL` and `OLLAMA_BASE_URL` in your local environment or `.env`. Use the actual published ports.

```bash
uv run --project backend alembic -c backend/alembic.ini upgrade head
uv run --project backend python -m app.db.seed
uv run --project backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From a separate terminal, run `npm --prefix frontend run dev` and open [localhost:5173](http://127.0.0.1:5173). Vite forwards `/api`, `/health` and `/ready`. The frontend includes the [JetBrains Mono OFL notice](../frontend/public/jetbrains-mono-OFL.txt).

When running only the base Compose file, point `OLLAMA_CONTAINER_BASE_URL` at a reachable host Ollama. On Linux, the Ollama bind address and firewall must allow that connection. The combined Compose configuration uses internal DNS for the Ollama service. Set `OLLAMA_MODELS_PATH` to change its model cache, which defaults to `.tools/ollama-models`.

## Rebuild, inspect logs and stop

After code or schema changes, rebuild and recreate the application containers while the dependencies are running:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml build api frontend
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps migrate
docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api frontend
docker compose -f compose.yaml -f compose.ollama.yaml logs api migrate frontend
```

Explicit recreation refreshes images with the tested Podman Compose provider. Nginx refreshes the API's internal DNS address on its own. To stop and remove the containers while retaining the database volume, use `docker compose -f compose.yaml -f compose.ollama.yaml down`.

## Restore the fixture in development

Normal seeding preserves existing device states. The explicit command below resets the simulated inventory and removes any inventory changes in that database. Use it only on a development database where those changes can be discarded.

```bash
docker compose -f compose.yaml -f compose.ollama.yaml run --rm migrate python -m app.db.seed --reset --confirm-reset RESET_SIMULATED_INVENTORY
```

The [HTTP API](API.md) exposes read-only inventory operations.
