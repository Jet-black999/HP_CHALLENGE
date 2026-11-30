# Start here

Read [AGENTS.md](AGENTS.md) and the [implementation plan](docs/internal/IMPLEMENTATION_PLAN.md). The [release rehearsal](docs/validation/D06_VALIDATION.md) verifies the default SQL-backed chat and dashboard with a fresh database and a local Ollama model.

D04 adds opt-in technical retrieval. Corpus checksums and source IDs are in the [corpus record](docs/validation/d04-corpus.json). D05 includes an offline runner and a measured reduced inventory benchmark. See the [benchmark](docs/BENCHMARK.md) and [evaluation methodology](docs/EVALUATION.md) for measured results and the remaining technical evaluation.

Make requested changes in the current delivery only. The [post-delivery plan](docs/internal/POST_DELIVERY_PLAN.md) records the next maintenance-filter and response-scoring improvements. Keep inventory evidence in SQL, baseline modes in the offline runner, and preserve reproducible commands. Commit, push and publication require authorization.
