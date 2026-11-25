# Next delivery — D02, when requested

Read AGENTS.md, docs/IMPLEMENTATION_PLAN.md, docs/D01_VALIDATION.md and docs/REPOSITORY_GUIDE.md. D00 and D01 are complete. D01 was verified with Qwen3 4B Instruct, 81 automated tests, 11 real-model functional cases and four real dependency-failure cases. The old D01_RESUME checkpoint is historical; do not repeat or recreate completed implementation.

When the candidate requests D02, inspect current code and implement only minimal React/TypeScript Matrix Minimalist chat plus basic persisted run/tool telemetry from the delivery plan. Reuse the existing POST chat contract and evidence types. Preserve fresh SQL evidence, bounded sessions, validated tool calls and deterministic facts. Persist missing model counters as null, distinguish interactive/evaluation origins and avoid fabricated metrics. Full dashboard, benchmark runner and RAG remain separate deliveries.

Use docs/UI_GUIDELINES.md and existing architecture. Verify API/Compose/model configuration, including the tested optional compose.ollama.yaml. Local Podman Compose sometimes requires explicit API recreation after an image rebuild. Run relevant checks, report actual results/limitations, update only verified checklist items and stop for review unless progression is already authorized. Do not commit or publish without authorization. This prompt does not itself authorize D02.
