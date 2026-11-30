# Delivery plan — November 2026

Internal MVP deadline: Thursday, **26 November 2026**, end of day in America/Sao_Paulo. Final submission date: **30 November 2026**, as reported by the candidate; the challenge PDF specifies no date or cutoff time. Earlier recruitment feedback is possible, not guaranteed.

This is a delivery backlog. Dates are planning targets, not evidence of completion or estimates validated on this machine. All checkboxes remain unchecked until acceptance is verified. Development starts only when requested by the user. A date passing never authorizes skipping acceptance checks.

## Deliveries and deadlines

| Delivery | Reviewable result | Target / deadline | Required for Thursday MVP |
|---|---|---|---|
| D00 | Reproducible database and inventory API | 24 Nov | Yes |
| D01 | Conversational assistant using fresh SQL evidence | Target 24 Nov; deadline 25 Nov | Yes |
| D02 | Minimal chat UI and basic execution telemetry | 25 Nov | Yes |
| D03 | Verified setup, reliability checks and demo package | 26 Nov | Yes |
| D04 | Technical RAG and mixed SQL/RAG answers | Stretch target 25–26 Nov; deadline 28 Nov | Extension |
| D05 | Dashboard and comparative benchmark report | Stretch target 26 Nov; deadline 29 Nov | Extension |
| D06 | Candidate-reviewed final repository and submission package | 30 Nov | Final delivery |

Prioritize D00–D03. D04/D05 may be brought forward after the conversational path works and remaining MVP work is accounted for. Keep incomplete extensions disabled or clearly identified. The complete architecture remains the target; Thursday acceptance is based on the MVP below.

## D00 — database and inventory API

- [x] Establish the implementation root before creating application files; keep AGENTS.md, docs/, backend/ and compose.yaml relative to the same root. Inspect environment and preserve existing work.
- [x] Create Python 3.12/FastAPI foundation, .gitignore, .env.example, README draft, PostgreSQL/pgvector Compose and health checks.
- [x] Implement Alembic migrations, idempotent seed and explicit development reset.
- [x] Implement typed inventory service/repository and read-only models/devices/summary endpoints with aliases and intersecting filters.
- [x] Check Ollama/Qwen3 and real LlamaIndex tool calling early; document actual compatibility and pin tested dependencies. Report missing prerequisites precisely.

Acceptance: fresh PostgreSQL migration/seed produce 5 models, 19 devices, 10 available, 8 in use and 1 maintenance. Repeating seed preserves existing state. Actual PostgreSQL tests cover counts, aliases, inclusive memory filters, combined filters and unknown models. Report real inference smoke-test results separately; DB completion does not imply model integration works.

D00 verified on 24 Nov 2026: 43 tests passed against real PostgreSQL; Compose build/start and real Qwen3/LlamaIndex tool selection passed. See [D00 verification](../validation/D00_VALIDATION.md) for commands, environment and limitations.

## D01 — conversational backend

Detailed implementation proposal: [D01_PLAN.md](D01_PLAN.md), prepared 25 Nov. Status: verified complete on 25 Nov. See [D01_VALIDATION.md](../validation/D01_VALIDATION.md): 81 automated tests, 11 real-model functional cases and 4 real dependency-failure cases passed. The pause checkpoint [D01_RESUME.md](D01_RESUME.md) is historical.

- [x] Implement agent adapter and four validated inventory tools, bounded execution and explicit dependency failures.
- [x] Define structured intent, tool-result/evidence contracts and deterministic formatting. Check correspondence between requested and queried model, quantity, memory and state; clarify when uncertain.
- [x] Implement non-streaming PT/EN chat and isolated bounded session context; document limits and reset on restart.
- [x] Verify listing, two available A100s, rejection of three A100s, inclusive ≥48 GB filtering, follow-up context, unknown model, ambiguity and unavailable dependencies.
- [x] Verify a controlled fixture change is reflected by fresh queries; test injected instructions and absence of arbitrary SQL/tool execution.

Acceptance: actual local model and PostgreSQL answer supported inventory scenarios using matching fresh evidence; dependency failures never become fabricated answers. Record evidence timestamps and actual verification commands. If a technical limitation prevents LLM use, document cause and intended integration as allowed by the challenge; identify the unmet real-model check explicitly.

## D02 — usable chat and basic telemetry

- [x] Build React/TypeScript Matrix Minimalist chat with input, history, loading, error/retry and evidence details; preserve session during navigation.
- [x] Connect the real backend, label simulated inventory/local execution, and verify keyboard use and mobile/desktop layouts.
- [x] Persist run/tool status, durations, arguments and evidence IDs; collect model counters when exposed, with missing values null.
- [x] Distinguish interactive and evaluation origins in telemetry. Dashboard aggregation and the complete benchmark runner belong to D05.

Acceptance: a browser question receives the actual backend response. Frontend build/typecheck and connected chat smoke check pass. At least one real run has inspectable execution records; no fabricated telemetry is shown.

D02 verified on 25 Nov 2026: 93 backend tests, 13 frontend tests and 2 real Chromium scenarios passed. Trace persistence/restart, unchanged inventory and Compose UI verified. See [D02 verification](../validation/D02_VALIDATION.md) and [implementation scope](D02_PLAN.md).

## D03 — Thursday MVP release candidate

- [x] Run relevant backend tests, frontend build and an end-to-end demonstration with actual dependencies; repair failures affecting the core path.
- [x] Verify setup from a clean database/environment; document exact install/start, model pull, migration/seed and test commands.
- [x] Finish README with decisions, sample questions, simulated-state explanation, resource prerequisites, session behavior and limitations.
- [x] Prepare a 3–5 minute demo and acceptance checklist mapped to FR01–FR07 plus minimal chat from FR11.
- [x] Present the candidate with runnable MVP and verification evidence by 26 Nov. Publication/submission follows user authorization; requesting recruitment feedback is a candidate action.

Acceptance: another developer can follow verified instructions and demonstrate inventory listing, availability, memory filtering, follow-up and unknown-model/error handling. No open defect corrupts inventory facts or prevents the core demonstration. Benchmark percentages, RAG and dashboard are extensions. Record any unmet check explicitly.

D03 verified on 25 Nov 2026: terminal-style UI refinement, 93 backend tests, 16 frontend tests, 13 browser scenarios, 11 real functional cases and two groups of four dependency/recovery checks passed. Isolated setup with fresh package environments/database and preserved original inventory verified. See [D03 validation](../validation/D03_VALIDATION.md) and [demo/checklist](DEMO.md). Images/weights were reused; publication remains candidate-controlled.

## D04 — technical RAG extension

- [x] Curate 5–10 original notes with official public sources, versions/dates and model tags; review claims.
- [x] Implement vector migration, stable chunk provenance, idempotent ingest and BGE-M3 dimension/model checks.
- [x] Implement exact cosine retrieval, citations, insufficient-evidence handling and mixed SQL/RAG answers; enable after verification.
- [x] Define technical cases against the corpus. Tune on development cases; freeze corpus/chunk IDs and retrieval configuration before final holdout runs.

Acceptance: known queries retrieve labeled evidence, technical claims cite sources, mixed answers also query fresh SQL, and SQL-only chat works with RAG disabled or embeddings unavailable. Test ingest/retrieval/provenance and record actual local-model results.

D04 verified locally on 28 Nov 2026. Seven notes and eight chunks indexed, 101 backend tests, 16 frontend tests, 10 real development cases and the live browser scenario passed. The 11 inventory cases passed under all three retrieval configurations. See [D04 verification](../validation/D04_VALIDATION.md) and [frozen corpus](../validation/d04-corpus.json).

## D05 — dashboard and comparative evaluation

- [ ] Complete versioned 50-case dataset (20 development / 30 holdout); review expected facts independently of implementation output.
- [x] Build runner, scoring tests and JSONL/CSV/summary export, isolated from interactive telemetry.
- [ ] Freeze generation/configuration and applicable fixture/corpus before final runs. Execute EXP-01–EXP-04 on comparable subsets; use reduced protocol from EVALUATION.md if necessary.
- [x] Add inventory dashboard and actual operational/benchmark panels with periods, sample sizes and not-run states.
- [x] Record the reduced inventory benchmark in BENCHMARK.md with real artifacts and limitations.

The reduced inventory comparison ran on 29 Nov 2026 across four modes, ten cases and twelve turns. Full dataset preparation, independent review and technical holdout remain open. See [BENCHMARK.md](../BENCHMARK.md).

Acceptance: dashboard values trace to API/persisted results. Metrics use documented denominators and final rendered answers. Holdout results do not tune the submitted configuration. Incomplete comparisons are labeled partial; never invent missing results.

## D06 — final delivery

- [x] Validate the local release candidate with a fresh database, the exact challenge examples and relevant tests.
- [x] Review candidate documentation and provide bilingual setup, architecture, requirements, demo and evaluation material.
- [ ] Verify anonymous GitHub access and confirm the published commit and release contents.
- [ ] Candidate reviews publication/submission before reported 30 Nov deadline. Confirm actual cutoff/channel from recruitment communications; do not infer them from the PDF.

Acceptance: reviewed final artifact and working public GitHub URL, with candidate prepared to explain the solution. Publication/submission requires user authorization; no automatic contact with recruitment.

Local rehearsal and remaining publication checks are recorded in [D06 validation](../validation/D06_VALIDATION.md). Maintenance routing and equivalent-answer scoring are tracked in the [future improvements plan](POST_DELIVERY_PLAN.md).

## Completion and contingency

For each delivery report files changed, actual commands/results, acceptance met/unmet and blockers. Update only verified checkboxes. Keep tests/docs aligned and preserve unrelated work. Commits and progression follow user authorization and review instructions.

If a deadline is at risk, prioritize the conversational path, reliability fixes and setup docs. Defer RAG, dashboard polish, full benchmark coverage and repeated experiments as needed. Record reduced scope and revised status; never declare unverified work complete. Keep 27–30 Nov available for extensions, feedback and fixes without assuming feedback will arrive.
