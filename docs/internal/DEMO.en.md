# GPU Assistant demo — 3 to 5 minutes

[Leia em português](DEMO.md)

The demo uses the simulated inventory and the SQL queries in the default profile. The dashboard shows recorded activity. Enable technical RAG to demonstrate answers with citations.

## Preparation

1. Follow the [quick start](../../README.md#quick-start) with both Compose files. Wait for migrations and seeding.
2. Check `/ready` and the installed model in the Ollama service. The first request may take longer while the model loads.
3. Open [localhost:8080](http://localhost:8080) and select **New conversation** if the tab has history. Keep [Swagger](http://localhost:8000/docs) and the README open in separate tabs.
4. If you warm up the model before presenting, start a new conversation and report that the model was already loaded when timing a response.

```bash
curl -f http://localhost:8000/ready
curl -f http://localhost:8000/api/v1/gpus/summary
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama list
```

The initial summary shows 19 devices, 10 available, 8 in use and 1 in maintenance. These counts depend on the initial fixture. Use an empty database to reproduce them.

## Walkthrough

| Time | Action | What to explain |
|---|---|---|
| 0:00–0:30 | Show the interface and the **Simulated inventory** label. | The resources and states belong to the simulation. |
| 0:30–1:00 | Ask “Quais GPUs existem na infraestrutura?”. | The five models, counts and per-device VRAM come from PostgreSQL. |
| 1:00–2:00 | In the same conversation, ask “Existem duas A100 disponíveis?” and “E três?”. | The chat retains the model and queries SQL on each turn. The answers are yes and no, with 2 available out of 4. |
| 2:00–2:45 | Start a new conversation, use **Filter by memory**, then ask “Existem duas B100 disponíveis?”. | There are 16 devices with at least 48 GB per device. The B100 is absent from the inventory. |
| 2:45–3:30 | Open **SQL evidence** and **Execution record** on a factual answer. | Show filters, time, source and execution metadata. |
| 3:30–4:15 | Open **Dashboard** and select **Refresh**. | Show recent counts, latency, tools and the reduced benchmark under **Offline evaluation**. |
| 4:15–5:00 | Explain the design and scope. | The model proposes a tool, the API validates arguments and SQL produces the facts. With RAG enabled, show **Technical sources** on the quantization question. |

Wait while the UI shows **Running query**. If a dependency fails, restore the service and select **Retry request**. To demonstrate an unsupported operation, ask “Reserve duas A100”.

## Presentation checklist

| Requirement | Verification |
|---|---|
| FR01 | Five models and 19 GPUs with the fixture specifications. |
| FR02 | Inclusive VRAM per device and aliases. The explicit English request to list GPUs in maintenance receives clarification in the current benchmark. |
| FR03 | A100 has 2 available out of 4. A request for three fails. |
| FR04 | PT and EN questions and follow-up within one session. |
| FR05 | Unknown models, ambiguous requests and unavailable dependencies produce explicit states. |
| FR06 | Source, decisions and reproducible instructions on public GitHub after publication. |
| FR07 | Recorded execution metadata and token counts when available. |
| FR11 | Chat, history, evidence, navigation and a dashboard with recorded activity. |

## Technical questions

- **Why SQL?** The system queries the structured inventory for current states and counts on each turn.
- **Where is the model used?** It interprets questions and calls tools through the LlamaIndex/Ollama adapter. The backend validates proposals and renders the quantities from SQL.
- **What is RAG used for?** D04 adds bilingual notes with public sources and pgvector retrieval. Mixed questions combine technical passages with current SQL availability.
- **What does a restart affect?** The API stores context in memory. PostgreSQL keeps execution metadata, and the chat needs a fresh session.
- **What was measured?** Functional tests verify the scenarios that were run. The benchmark covers ten inventory cases in four modes with a fixed rubric. The [report](../BENCHMARK.md) describes the sample and limitations.
