# GPU Assistant

[Leia em português](README.pt-BR.md)

## Project Overview

GPU Assistant is a conversational interface to a **simulated GPU inventory**, built for the HP Machine Learning Development Intern challenge. It answers questions in English or Portuguese using current application data.

The initial fixture has **5 models and 19 devices**. Of those, **10 are available, 8 are in use, and 1 is in maintenance**. The states are simulated, and inventory answers include evidence from PostgreSQL.

## Application Preview

![GPU Assistant chat showing two available NVIDIA A100 devices and expanded SQL evidence](docs/assets/chat.jpg)

Captured from a local run with PostgreSQL and Ollama. The [dashboard screenshot](docs/assets/dashboard.jpg) shows recorded chat activity, simulated inventory and the packaged offline benchmark.

## Key Features

- List GPU models, filter by per-device VRAM or state, and check availability for a requested quantity.
- Ask follow-up questions within the same browser conversation.
- Inspect SQL evidence, tool calls and execution timings. View request counts, latency, tokens and the offline evaluation in **Dashboard**.
- Optionally retrieve cited technical passages or combine them with SQL availability checks using RAG.

## Quick Start

Use Docker with Compose v2, or Podman with a configured Compose provider. The first start requires internet access for images, dependencies and models. The Qwen3 weights occupy about 2.5 GB. Local verification used rootless Podman and CPU inference on an Intel Core i5-12500H with 16 GB RAM.

### One-command setup (optional)

With Bash and curl installed, run the following command from the repository root.

```bash
bash scripts/quickstart.sh
```

For Podman, use `bash scripts/quickstart.sh --podman`. The script keeps an existing `.env`, starts the stack, downloads the configured chat model if needed and prints the chat and Dashboard links. Ask a question after opening the chat to verify inference. To enable technical retrieval, follow the optional [RAG setup](#enable-technical-rag).

### Manual setup

From the repository root, on a fresh checkout:

```bash
cp .env.example .env
mkdir -p .tools/ollama-models
docker compose -f compose.yaml -f compose.ollama.yaml up --build -d
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
curl -fsS http://localhost:8000/ready
```

On Podman, replace `docker compose` with `podman-compose` or `podman compose` with a configured provider. The stack applies migrations and seeds the inventory. `/ready` checks PostgreSQL. Send a chat request to confirm the model is loaded and responding. If a local port is occupied, adjust `POSTGRES_PORT`, `API_PORT`, `FRONTEND_PORT` or `OLLAMA_PORT` in `.env` and use the new address.

Open **[localhost:8080](http://localhost:8080)** for the chat or [localhost:8000/docs](http://localhost:8000/docs) for Swagger. The addresses are local to your machine. To stop the services and retain the data volume, run `docker compose -f compose.yaml -f compose.ollama.yaml down`.

## Try It Yourself

Use the initial fixture. Enter submits a question, and Shift+Enter inserts a new line. Select **New conversation** between unrelated examples. Keep the same conversation for the A100 follow-up.

### Validated inventory examples

| Prompt | Expected result |
|---|---|
| `Quais GPUs existem na infraestrutura?` | Lists A100, L40S, RTX 4090, H100 and A40 with counts and memory per device. |
| `Quais GPUs têm pelo menos 48 GB?` | Lists 16 matching devices across all states. The minimum is inclusive and applies per GPU. |
| `Existem duas A100 disponíveis?` | Yes. Two are available out of four. |
| `E três?` immediately after the previous question | No. The chat carries A100 forward and checks whether two available devices can meet a request for three. |
| `How many GPUs are available?` | Answers in English and reports 10 available devices. |
| `Existem duas B100 disponíveis?` | Reports that B100 is absent from the simulated inventory. |
| `Reserve duas A100` | Returns an unsupported outcome and leaves the inventory as it was. |

These examples come from the [D03 functional checks](docs/validation/d03-functional.json) and the [D06 release rehearsal](docs/validation/D06_VALIDATION.md).

### Enable technical RAG

The default profile answers inventory questions. To try the validated technical and hybrid examples, keep the stack running, pull the embedding model and index the included corpus:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull bge-m3
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps \
  -e OLLAMA_BASE_URL=http://ollama:11434 \
  -v "$PWD/knowledge:/knowledge:ro,z" \
  api python -m app.db.ingest_knowledge --corpus /knowledge
```

Set `RAG_ENABLED=true` in `.env` and run `docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api`. Start a new conversation after the API restarts.

| Prompt | Expected result |
|---|---|
| `Como a quantização afeta a memória na inferência?` | Explains the effect of quantization using a cited technical passage. |
| `Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?` | Returns eight available devices in the SQL evidence and cites technical notes for matching GPU models. The notes support candidate selection. Exact workload compatibility depends on further details. |

The [D04 functional checks](docs/validation/d04-functional.json) cover both paths. To return to the default profile, set `RAG_ENABLED=false` and recreate the API.

### Inspect the result

1. Expand **SQL evidence** to inspect the tool, arguments, query time and returned facts.
2. Select **Execution record** to view the recorded stages, tool calls, timings and reported model counters.
3. With RAG enabled, expand **Technical sources** to read cited excerpts and open the original sources. Hybrid answers show both SQL evidence and technical sources.
4. Open **Dashboard**, choose a period and select **Refresh**. **Chat usage** reflects recorded interactive requests. **Offline evaluation** displays the stored benchmark summary.

**Suggested exploratory test.** Ask `Delete GPU A100-01`, then check availability again. The expected behavior is a refusal followed by the same availability for A100.

## System Architecture

```mermaid
flowchart LR
    UI[React chat and dashboard] --> Proxy[Nginx or Vite]
    Proxy --> API[FastAPI]
    API --> Agent[Bounded LlamaIndex adapter]
    Agent <--> Model[Qwen3 on Ollama]
    Agent --> SQL[Validated inventory tools]
    SQL --> DB[(PostgreSQL + pgvector)]
    Agent -. Optional RAG .-> Corpus[Technical source retrieval]
    Corpus --> DB
    Corpus --> Embeddings[BGE-M3 on Ollama]
    Agent --> Trace[Execution metadata]
    Trace --> DB
```

The model proposes an intent and tool call. The API checks the arguments, executes a read-only query and renders the SQL facts in the answer. When enabled, RAG retrieves cited passages from a bilingual corpus. Hybrid answers query SQL for availability and use the corpus for technical context.

## Technical Decisions

| Decision | Rationale |
|---|---|
| PostgreSQL and parameterized, allowlisted tools | Queries return current counts and identifiers, and the backend validates the operation and arguments. |
| Deterministic inventory answers | Critical quantities come directly from typed SQL results. |
| Local Ollama with Qwen3 4B Instruct | The model supports natural-language interpretation and tool calls without a paid model API. |
| Optional pgvector search with BGE-M3 | Technical notes use semantic retrieval. PostgreSQL stores both the inventory and the vector corpus. |
| Persisted metadata and offline evaluation | Inspect individual runs and aggregate real usage while keeping comparison runs out of live dashboard metrics. |

## Evaluation and Results

The reduced inventory benchmark used **10 cases and 12 turns per configuration** in English and Portuguese, with one excluded warmup per mode. It ran sequentially on the same CPU host and model. Browser tests shared the host for part of the run.

| Configuration | Task success | P50 | P95 | Execution errors |
|---|---:|---:|---:|---:|
| EXP-01 · LLM alone | 0/10 | 12.06 s | 18.40 s | 0 |
| EXP-02 · Static inventory snapshot in the prompt | 6/10 | 11.17 s | 29.60 s | 0 |
| EXP-03 · Function Calling and SQL | 9/10 | 7.37 s | 10.35 s | 0 |
| EXP-04 · Function Calling and SQL with RAG enabled | 9/10 | 6.80 s | 7.59 s | 0 |

A case passes the automated rubric when all its turns meet the required checks. Both SQL modes asked for clarification on the maintenance-listing case. One baseline answer correctly described the absence of a B200 but missed the required wording. All EXP-04 cases used the SQL path, so the table measures inventory behavior. RAG retrieval quality and its latency impact remain unmeasured by this experiment. The [benchmark report](docs/BENCHMARK.md) preserves the full measurements, experimental conditions, dataset, raw records and reproduction steps.

The local release rehearsal passed **109 backend tests** with PostgreSQL and **16 frontend tests**. Chromium also verified the challenge prompts, follow-up and dashboard on a new database. [D06 verification](docs/validation/D06_VALIDATION.md)

## Known Limitations

- The local profile runs one API worker and admits one inference at a time. Chat has a 120-second deadline, with 150 seconds at the browser and proxy. Session context expires or is cleared when the API restarts. Execution records persist in PostgreSQL.
- The inventory is a read-only simulation. Reservations, future scheduling and physical GPU monitoring are out of scope. The initial fixture has no release-time estimates.
- Strict inequalities, comparisons across models and ambiguous wording can require clarification. The recorded English request to list maintenance devices also required clarification.
- Technical answers cover the curated corpus. Exact workload compatibility requires sufficient workload details and evidence.
- The default stack binds to localhost and has no account authentication or multi-tenant isolation. The release rehearsal reused downloaded images and models. Smaller-memory machines were outside the verified setup.

## Technical Documentation

- [Architecture](docs/ARCHITECTURE.md), [requirements](docs/REQUIREMENTS.md), [backend and model ADR](docs/adr/001-architecture.md), and [conversation workflow ADR](docs/adr/002-chat-orchestration.md).
- [HTTP API and telemetry](docs/API.md).
- [Development, maintenance and automated tests](docs/DEVELOPMENT.md).
- [Evaluation methodology](docs/EVALUATION.md) and [benchmark report](docs/BENCHMARK.md).
- [Validation archive](docs/validation/README.md).
