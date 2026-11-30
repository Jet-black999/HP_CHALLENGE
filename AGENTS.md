# GPU Infrastructure Assistant — repository instructions

## Mission
Implement the HP ML/AI internship challenge: conversational access to a simulated GPU inventory, with reliable source-backed answers. Deliver a public, reproducible GitHub repository. The inventory foundation (D00), conversational backend (D01), chat/telemetry (D02) and MVP revision (D03) are implemented; see docs/validation/D00_VALIDATION.md, docs/validation/D01_VALIDATION.md, docs/validation/D02_VALIDATION.md and docs/validation/D03_VALIDATION.md for actual verification and limitations.

Internal MVP deadline: 26 November 2026, America/Sao_Paulo. Prioritize D00–D03 in docs/internal/IMPLEMENTATION_PLAN.md: inventory API, conversational SQL tools, minimal chat UI, basic telemetry and verified setup documentation. RAG/dashboard/full benchmarks are extensions. Candidate reports final submission on 30 November; the PDF gives no cutoff time.

D01 was completed on 25 November 2026 with Qwen3 4B Instruct, 81 automated tests, 11 real functional cases and 4 real dependency-failure cases passed. D02 was completed on 25 November with 93 backend tests, 13 frontend tests and two real browser scenarios. See docs/validation/D02_VALIDATION.md. D03 was verified on 25 November with 93 backend tests, 16 frontend tests, 13 browser scenarios and real dependency/recovery checks. Read docs/validation/D03_VALIDATION.md and docs/internal/DEMO.md. D04 is implemented and verified locally, with SQL-only operation as the default. See docs/validation/D04_VALIDATION.md. D05 includes the dashboard and a measured reduced inventory benchmark. D06 records the release rehearsal in docs/validation/D06_VALIDATION.md.

## Read before working
- `docs/internal/REPOSITORY_GUIDE.md`: current implementation walkthrough and file responsibilities; keep aligned when structure changes.
- `docs/REQUIREMENTS.md`: scope, business rules, acceptance criteria.
- `docs/ARCHITECTURE.md`: boundaries, schema, API, tools, configuration.
- `docs/internal/IMPLEMENTATION_PLAN.md`: delivery deadlines, acceptance criteria and completion checklist.
- `docs/internal/D04_PLAN.md` and `docs/validation/D04_VALIDATION.md`: technical retrieval scope, local verification and limits.
- `docs/validation/D06_VALIDATION.md`: release rehearsal and scope of verification.
- `docs/validation/D03_VALIDATION.md`: historical MVP verification, isolated setup and limitations.
- `docs/internal/DEMO.md`: presentation and FR01–FR07/minimal-FR11 checklist.
- `docs/validation/D02_VALIDATION.md`: current chat/telemetry verification and limitations.
- `docs/internal/D02_PLAN.md`: authorized scope and decisions for the completed D02.
- `docs/internal/D01_RESUME.md`: historical pause checkpoint; resolved by D01 completion.
- `docs/validation/D01_VALIDATION.md`: current D01 results, reproducible commands and limits.
- `docs/internal/D01_PLAN.md`: detailed conversational-backend implementation proposal; distinguish planned contracts from implemented APIs.
- `docs/EVALUATION.md`: dataset, metrics, experimental protocol.
- `docs/internal/UI_GUIDELINES.md`: Matrix Minimalist interface.
- `docs/adr/001-architecture.md`: rationale and trade-offs.
- `docs/BENCHMARK.md`: measured reduced benchmark, methodology and limitations.

## Development rules
- Work on one requested delivery at a time. Inspect existing files and preserve unrelated work. Follow user authorization for progression; extensions must not delay the Thursday MVP.
- Keep Python 3.12/FastAPI modular monolith; PostgreSQL/pgvector, SQLAlchemy/Alembic, LlamaIndex and local Ollama; minimal React/TypeScript chat at D02, dashboard at D05.
- Use English identifiers, API fields, comments and public README; assistant supports Portuguese and English. Write explanatory documentation clearly; ask user before changing stack/scope.
- Inventory truth lives in SQL. Never use generated or retrieved technical text as evidence of quantity/status. No LLM-generated SQL; parameterize queries. All agent tools are read-only and allowlisted. Validate tool arguments and return typed results. Do not answer inventory questions without fresh tool evidence. Render critical numbers deterministically from validated results, or fail closed.
- Keep simulated data explicitly labeled. Never infer real cluster status, benchmark performance, or future availability without evidence. No reservation or physical monitoring in MVP.
- Do not store secrets, private prompts, personal data, challenge email/PDF, weights or local datasets containing confidential content in public git. Do not commit/push/delete without user authorization. Use `.env.example` with placeholders.
- Pin dependencies/images after compatibility smoke tests, not guessed versions. Use type hints, focused modules, small tests, explicit errors, bounded tool calls/timeouts. Use injectable LLM and repositories for tests. Do not silently replace an unavailable model with a mock in production; label mock mode clearly.
- After each delivery: run relevant tests and report actual commands/results, files changed, known limitations, and acceptance criteria met/not met. Update checklist only for verified work. Do not report benchmarks unless run. Keep docs aligned with implementation.
- If a dependency/API or model integration fails, investigate the installed version and official documentation. Prefer a small compatibility fix over switching architectures; document any deviations.

## Delivery gate
Start at the first unfinished authorized delivery in `docs/internal/IMPLEMENTATION_PLAN.md` only when the user requests development. Finish that delivery, report results, and stop for review unless progression is already authorized. Planning updates do not authorize implementation.

Production inventory answers require fresh matching SQL evidence. EXP-01/EXP-02 deliberately omit tools and are allowed only in the offline evaluation runner; do not expose baseline modes through production chat.
