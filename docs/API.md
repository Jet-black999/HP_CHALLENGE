# HTTP API

Use the [Quick Start](../README.md#quick-start) to run the stack. The API is at [localhost:8000](http://localhost:8000) by default. [Swagger](http://localhost:8000/docs) shows request and response schemas. The frontend calls the same API through its local proxy.

## Routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Check that the API process is running. |
| GET | `/ready` | Check PostgreSQL and the inventory schema. The chat checks model availability when a query runs. |
| POST | `/api/v1/chat` | Ask a question or continue a conversation. |
| GET | `/api/v1/gpus/models` | List model specifications and counts by state. |
| GET | `/api/v1/gpus/devices` | Filter devices by `model`, `min_memory_gb` and `status`. |
| GET | `/api/v1/gpus/summary` | Return overall and per-model inventory counts. |
| GET | `/api/v1/gpus/availability` | Check a positive `quantity` with optional `model` and `min_memory_gb`. |
| GET | `/api/v1/telemetry/runs/{run_id}` | Inspect the recorded stages of a chat request. |
| GET | `/api/v1/metrics/overview?hours=24` | Aggregate persisted interactive runs over 1–720 hours. |
| GET | `/api/v1/evaluations/latest` | Read the packaged offline evaluation summary. |

## Chat

```bash
curl -fsS http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Existem duas A100 disponíveis?"}'
```

Send a `message` in English or Portuguese. Trimming must leave 1–2,000 characters. The only optional field is `session_id`, a UUID returned with the first answer. To follow up, send `{"message":"E três?","session_id":"<returned UUID>"}`. Use the same session for follow-ups and omit the ID to start a new conversation.

The response contains `answer`, `session_id`, `run_id`, `status` and `evidence`. The status is one of `answered`, `needs_clarification`, `no_data` or `unsupported`. These are chat outcomes returned with HTTP 200. An unknown model returns `no_data` with typed evidence. The direct inventory route returns 404 for an unknown model and returns zero results for a valid filter without matches.

### Evidence

| Source | Tool or outcome | Contents |
|---|---|---|
| `simulated_inventory_sql` | `list_gpu_models`, `get_inventory_summary`, `search_gpu_devices`, `check_availability` | Validated arguments, `simulated: true`, a timezone-aware `queried_at` and typed SQL results. |
| `simulated_inventory_sql` | `unknown_model` | The unknown model, requested tool and query timestamp. |
| `technical_corpus` | `search_technical_docs` | Retrieved excerpts, chunk IDs, source URLs, revision and similarity. Available with RAG enabled. |

Inventory model aliases are exact and case-insensitive. Combined filters intersect, and `min_memory_gb` specifies an inclusive minimum per device. Device states are `AVAILABLE`, `IN_USE` and `MAINTENANCE`. The availability response includes total matches, available count, `can_allocate` and eligible identifiers. `can_allocate` describes the current snapshot. A null `available_from` means there is no recorded estimate. Device results include `updated_at`, which records application updates.

```bash
curl -fsS 'http://localhost:8000/api/v1/gpus/devices?min_memory_gb=48&status=AVAILABLE'
curl -fsS 'http://localhost:8000/api/v1/gpus/availability?model=A100&quantity=2'
```

### Errors

| HTTP status | Condition |
|---|---|
| 404 | Inventory model or execution record missing. |
| 409 | Session unknown, expired or in a conflicting request. |
| 422 | Invalid request body or parameters. |
| 429 | Inference busy or session capacity reached. Check `Retry-After`. |
| 500 | Unexpected server error with a sanitized message. |
| 503 | Required database or model unavailable, or the packaged evaluation summary cannot be read. |
| 504 | Chat deadline exceeded. |

Errors include `{error: {code, message, request_id}}` and the `X-Request-ID` response header. Chat errors may also return a run ID and a session ID. See the [architecture](ARCHITECTURE.md) for session bounds and timeouts.

## Execution records and dashboard data

- **Execution record.** Fetch `/api/v1/telemetry/runs/{run_id}` with the chat response's run UUID. The response includes origin, outcome, errors, observed model counters and actual tool invocations with validated arguments and evidence IDs. It omits the session ID. The database records metadata without messages, prompts, raw model responses or reasoning. Production chat records use `interactive`. Baselines run through the offline evaluator.
- **Timing and tokens.** `duration_ms` measures backend orchestration and excludes HTTP transport and persistence. Ollama nanoseconds are converted to milliseconds. Missing provider counters leave the corresponding total null. A request with no model calls has zero model tokens. Persistence is best effort and the API logs the run ID if storage fails. Process termination can lose pending records. Retention is manual.
- **Live metrics.** The overview counts persisted interactive runs, errors, cancellations and tool calls. It reports mean and P95 processing time, input and output tokens, and how many runs reported each token counter. Offline benchmark runs stay in the evaluator's artifacts.
- **Offline evaluation.** The API serves the recorded summary bundled with the application. An absent summary returns `not_run`. See the [benchmark report](BENCHMARK.md) for interpretation and reproduction.
