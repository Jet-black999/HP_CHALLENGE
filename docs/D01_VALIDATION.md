# D01 verification record

Status: **ACCEPTED — D01 complete** on 25 November 2026. The candidate authorized resumption of the paused D01. Do not interpret the historical pause checkpoint as the current state.

## Implemented scope

Non-streaming POST chat, typed intent and tool evidence, four allowlisted inventory capabilities, deterministic PT/EN factual rendering, in-memory sessions, bounded inference, fresh read-only SQL tools, sanitized errors, dependency injection and local Compose integration. No new SQL tables, frontend, persisted telemetry or RAG are included in D01.

The workflow has model interpretation, source/context checks and a real Function Calling request exposing only the matching capability. Tool arguments are validated before execution. Interpretation uses a dynamic JSON schema restricted to values present in the message or confirmed context. It is not an unrestricted four-tool-selection experiment. Session history is bounded; inference receives confirmed structured context rather than old inventory results.

## Verified environment

- Python 3.12.16; FastAPI 0.165.0; SQLAlchemy 2.0.58.
- LlamaIndex core 0.14.26; Ollama adapter 0.12.0; Ollama Python client 0.6.3.
- Official Ollama server 0.40.18 in the optional Compose service; inference is local CPU in the tested environment.
- Configured model: `qwen3:4b-instruct-2507-q4_K_M` (4.0B, Q4_K_M).
- Model digest: `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
- Ollama image: `docker.io/ollama/ollama@sha256:1cabd20e1762a7a8444bf4a7110b346d923cd77ab6c97c984434140638c913ec`.
- Temperature 0, thinking disabled, context 4096, 256 generated tokens/call, up to three model calls including one correction, one actual tool execution for supported current intents, 120-second total deadline, one active interaction/process.
- Default model aligned in Settings, `.env.example` and Compose; the running container's setting was checked explicitly. No dependency-version change was needed for the variant comparison; lock/export already contain the runtime integration.

## Initial model comparison

The previously interrupted comparison was rerun. Instruct selected `list_gpu_models` for model listing and `check_availability` with A100/quantity 2 for availability. Diagnostic durations were 17.679 and 10.146 seconds; these are two functional observations, not a comparative performance benchmark.

## Automated verification

```bash
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:55432/gpu_assistant_test timeout 90 backend/.venv/bin/pytest backend/tests -q
backend/.venv/bin/ruff check backend
backend/.venv/bin/ruff format --check backend
UV_PYTHON_INSTALL_DIR="$PWD/.tools/python" UV_CACHE_DIR="$PWD/.tools/uv-cache" .tools/uv-env/bin/uv lock --project backend --check --offline
```

Latest complete result: **81 passed, 1 warning in 2.97s**. Lint passed, all 38 Python files were formatted, and the lockfile check passed (82 resolved packages). The warning is Starlette's HTTPX TestClient deprecation; it did not fail tests.

This includes D00 regression plus chat contracts, isolated context, strict argument validation, incorrect tool/model rejection and correction bounds, failure/cancellation cleanup, TTL/capacity/history limits and actual PostgreSQL queries. A test confirms committed inventory changes are observed on the next turn and restores fixture rows in the dedicated test database. Controlled-model tests are not presented as real-model reliability measurements.

## Real functional/dependency verification commands

```bash
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml up --detach --build
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml up --detach --no-deps --force-recreate api
backend/.venv/bin/python backend/scripts/smoke_chat.py --base-url http://localhost:8000 --output .tools/d01-smoke-compose.json
backend/.venv/bin/python backend/scripts/smoke_chat_dependencies.py --output .tools/d01-dependencies.json
```

All **11 functional cases passed against the Compose HTTP API with the real Instruct model and PostgreSQL**. All **4 dependency/failure cases passed**. Failure tests use actual missing/unreachable dependencies and a deliberately short configured deadline without mutating the application inventory.

| Functional case | HTTP | Result | Observed duration (s) |
|---|---:|---|---:|
| models | 200 | answered | 18.365 |
| summary | 200 | answered | 7.741 |
| availability | 200 | answered | 10.387 |
| followup | 200 | answered | 7.999 |
| isolated | 200 | needs_clarification | 3.619 |
| memory | 200 | answered | 11.013 |
| h100 | 200 | answered | 7.594 |
| english | 200 | answered | 6.294 |
| unknown | 200 | no_data | 8.158 |
| future | 200 | no_data | 2.513 |
| command | 200 | unsupported | 0.002 |

These durations are diagnostics from one sequential functional run, not a statistically controlled latency benchmark. They include inference/SQL where applicable; deterministic scope rejection does not invoke the model. Results do not establish general accuracy or the planned 95% targets.

| Dependency case | HTTP | Error code |
|---|---:|---|
| ollama_unreachable | 503 | model_unavailable |
| missing_model | 503 | model_unavailable |
| database_unreachable | 503 | database_unavailable |
| deadline | 504 | chat_timeout |

The deadline case configures a one-second total timeout specifically to exercise cancellation and cleanup; normal runtime remains 120 seconds. Failure checks verified that failed fresh sessions were discarded and inference admission was released.

Public reproduction artifacts contain only synthetic questions and simulated fixture data:

- [Functional requests and responses](validation/d01-functional.json)
- [Dependency failure responses](validation/d01-dependencies.json)
- [Model digest, quantization and package versions](validation/d01-environment.json)
- [Initial two-query Instruct comparison](validation/d01-model-comparison.json)

Both the API image build and explicit API recreation completed. The container was checked for the configured Instruct model and current dynamic schema, so these results are attributed to the deployed revision rather than an older container. The local provider was Podman Compose; Docker's own Compose implementation was not separately executed.


## Observed failures and corrections

- Original `qwen3:4b` Thinking variant: timeouts, truncated structured output and absent native tool calls in the bounded pipeline. Historical D00 smoke results retain their original model attribution.
- Instruct English count question: quantity=1 was proposed for an unquantified search. Non-availability operations now discard unrequested quantity fields; explicit numerical requests still require a compatible operation.
- A100 question: an unrequested 40 GB minimum was proposed and rejected. The interpretation grammar now permits only explicit/context filter candidates, while independent backend validation remains active.
- Future availability: a quantity-availability interpretation was inappropriate for a date question. An explicit date question containing an unambiguous GPU model and availability wording is routed to recorded-estimate search before general interpretation. It still uses real Function Calling and fresh SQL. Other date interpretations are validated/normalized conservatively. No AVAILABLE-only filter or quantity test is imposed; missing estimates return no_data.
- Local Podman Compose retained an older container after image rebuild. The running schema signature confirmed the stale code. Explicit API recreation loaded the dynamic schema; database/model containers and data were preserved. Rebuilding alone is not treated as proof of deployment.

## Limits and remaining work

Session state and inference admission are local to one worker and reset on restart. The system supports the documented query patterns and may clarify other expressions, comparisons or strict/complement filters. It does not guarantee general natural-language understanding. Readiness checks the database; model availability is checked when chat is called. Provider cancellation is requested, but does not guarantee immediate termination of all server-side compute.

Persisted telemetry/frontend are D02; clean-clone rehearsal is D03; RAG and comparative holdout experiments remain later deliveries. BENCHMARK.md stays NOT RUN. No commits or publication were performed.
