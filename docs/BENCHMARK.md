# Reduced inventory benchmark

[Leia em português](BENCHMARK.pt-BR.md)

Run completed on 29 November 2026 at 23:25 in America/Sao_Paulo. Each configuration used the same 10 cases and 12 turns in Portuguese and English, with one excluded warmup. The versioned [dataset](../evaluation/reduced-v1.json), [JSONL](../evaluation/results/reduced-v1/turns.jsonl), [CSV](../evaluation/results/reduced-v1/turns.csv) and [summary](../backend/app/data/evaluation_summary.json) record the questions, expected results, observed answers and measurements.

| Configuration | Cases passing the text rubric | Task success | Tool selection | Arguments | Abstention | P50 | P95 | Errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EXP-01 · LLM alone | 0/10 | 0/10 | — | — | 0/2 | 12.06 s | 18.40 s | 0 |
| EXP-02 · Static SQL snapshot in the prompt | 6/10 | 6/10 | — | — | 1/2 | 11.17 s | 29.60 s | 0 |
| EXP-03 · Function Calling and SQL | 9/10 | 9/10 | 9/10 | 11/12 | 2/2 | 7.37 s | 10.35 s | 0 |
| EXP-04 · Function Calling, SQL and RAG enabled | 9/10 | 9/10 | 9/10 | 11/12 | 2/2 | 6.80 s | 7.59 s | 0 |

The text rubric checks frozen patterns in the final answer. The tool modes also check status, selected tools, normalized arguments and expected fields in SQL evidence. A conversation passes only when every turn passes. Percentiles are computed over 12 completed turns per mode. See [evaluation methodology](EVALUATION.md) for denominators.

## Observations

- The SQL-enabled modes passed the same nine cases. Both asked for clarification on “List all GPUs in maintenance” before calling a tool. The fixture has one matching device, `H100-02`.
- The static snapshot mode gave conflicting totals on the inventory count. It also correctly stated that the inventory had no B200 devices, using wording outside the frozen abstention pattern. The automated score retains that miss. Treat the table as rubric coverage on this sample.
- EXP-04 handled this inventory suite through the SQL path. Technical retrieval, claim-level hallucination and groundedness, and the full 30-case holdout remain unmeasured. The case set was frozen before execution and still awaits an independent review.
- The benchmark ran sequentially in its own Ollama instance on an Intel Core i5-12500H host with approximately 16 GB RAM and CPU inference. Browser regression tests shared the host during part of the run. The latencies describe this run under that load.

## Reproduction

Use the unchanged `inventory-v1` seed and the model `qwen3:4b-instruct-2507-q4_K_M`. The run used Python 3.12.16, Ollama 0.40.18, the LlamaIndex Ollama adapter 0.12.0, temperature 0, 4096 context tokens, up to 256 output tokens per model call and a 120-second deadline. The full model and fixture digests are in the summary. Start PostgreSQL and Ollama as described in the [README](../README.md). Run from the repository root with the backend dependencies installed.

```bash
cd backend
uv run --frozen python -m scripts.run_evaluation \
  --output-dir ../.tools/evaluation-reduced-new
```

Set `DATABASE_URL` and `OLLAMA_BASE_URL` if your services listen on other ports. For the recorded run, the isolated Ollama port was `11435`. Choose a new output directory each time. The runner writes `turns.jsonl`, `turns.csv` and `summary.json`. The database inventory is read-only during evaluation, and the trace sink keeps experiments out of live usage. To surface another verified run on the dashboard, preserve its artifacts and copy its summary to `backend/app/data/evaluation_summary.json`. Rebuild the API image when running in a container.

## Dashboard verification

Pytest passed 109 tests with a dedicated PostgreSQL test database. Vitest passed 16 tests. The build, Ruff and Prettier checks passed. Chromium passed the 14 existing chat and RAG scenarios. The dashboard scenario passed on rerun after fixing a test locator that also matched the home link.

The dashboard test checks that a real chat request increases the persisted count. It also verifies period changes, refresh, device details, benchmark rendering, an automated accessibility pass at 375 px and a return to the existing conversation. The dashboard read the evaluation summary over HTTP while the chat used the local Ollama instance.
