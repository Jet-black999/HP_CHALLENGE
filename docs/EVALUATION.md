# Evaluation protocol

[Leia em português](EVALUATION.pt-BR.md)

Goal: measure system reliability and retrieval, not claim model training or general intelligence. Hypothesis: fresh structured evidence improves inventory factual accuracy over a bare LLM/static prompt; technical retrieval improves evidence coverage for technical and mixed questions.

## Delivery scope and reduced protocol
The Thursday 26 November MVP requires functional acceptance checks and basic telemetry. Full comparative evaluation is D05 in the [implementation plan](internal/IMPLEMENTATION_PLAN.md). Keep acceptance tests distinct from held-out results.

If full evaluation cannot be completed, select a fixed subset before examining results: 10 holdout cases, two each from inventory, availability/counts, filters/comparisons, conversation and unknown/ambiguity. Preserve group/session isolation and include PT/EN. Record exact IDs, versions, rationale and expected outcomes before execution; review expected facts against the frozen fixture independently of generated answers. Never move development cases into holdout to fill quotas. If that subset cannot be prepared, disclose actual coverage rather than claiming this protocol ran.

Run the same subset once for EXP-01–EXP-03, adding EXP-04 only if verified. Report failures and missing modes; this is neither the full 30-case holdout nor a RAG evaluation. Add technical/mixed cases after corpus and gold chunk IDs exist and are frozen. Report full and reduced coverage separately, identify overlap and do not treat overlapping results as independent evidence. No tuning on holdout results.

EXP-01/EXP-02 bypass production evidence guards inside the offline runner only. Freeze final corpus/chunk/retrieval configuration after development tuning and before final technical holdout evaluation.

## Modes
- EXP-01: same LLM, question/history only, no inventory/tools/docs.
- EXP-02: same LLM with complete static inventory snapshot captured at start, no tools. Fair comparison on same unchanged fixture; separate stale-snapshot mutation stress test if time.
- EXP-03: same LLM + validated Function Calling/SQL (production MVP), no technical retrieval.
- EXP-04: EXP-03 + technical vector RAG. SQL remains source of truth.
Do not conflate prompt differences necessary for modes with model improvement. Compare all on inventory cases; technical/mixed subsets separately, mark unsupported modes appropriately and include their abstentions/failures. Same model digest, quantization, prompts/version, fixture, language mix, generation settings, context size, hardware, concurrency and timeout. Record actual parameters, software versions, model load behavior; temperature=0 initially, seed if supported; avoid implying determinism. Warm-up once per mode; report warm sequential runs, cold load separately. Initially one repetition per holdout case per mode; repeat 3 times if time allows and report per-run variation, not independent samples. Report errors/timeouts in denominators; latency percentiles for completed and timeout counts separately.

## Dataset
50 cases planned, split 20 dev / 30 holdout by case groups (all paraphrases and conversation turns together). Counts below are targets; actual distribution documented. Dev used for prompt/tool descriptions and retrieval threshold/k, holdout frozen before tuning. Store dataset/version and fixture version; if holdout used to tune, replace or disclose. Include PT/EN, multi-turn, paraphrases, unknown models, insufficient evidence, malicious instructions and boundary values.
| Category | Total | Dev | Holdout |
|---|---:|---:|---:|
| Inventory | 10 | 4 | 6 |
| Availability/counts | 10 | 4 | 6 |
| Filters/comparisons | 10 | 4 | 6 |
| Technical RAG | 5 | 2 | 3 |
| Mixed SQL/RAG | 5 | 2 | 3 |
| Conversation | 5 | 2 | 3 |
| Unknown/ambiguity | 5 | 2 | 3 |

Example (proposed fixture, not observed result):
```json
{"id":"EVAL-001","split":"dev","category":"availability","question":"Existem duas A100 disponíveis?","expected_tool_sets":[["check_availability"]],"expected_arguments":{"check_availability":{"model":"A100","quantity":2}},"expected_facts":{"available":2,"can_allocate":true},"expected_behavior":"answer","relevant_chunk_ids":[]}
```
Annotate alternate valid tool paths with their own argument constraints; no penalty for equivalent valid queries. Expected facts generated from frozen fixtures and independently checked. Technical gold claims and relevant chunk IDs labeled before holdout runs; use stable chunk IDs/corpus revision. Conversation case consists of isolated session and ordered turns; score whole case plus turn-level diagnostics. Do not expose expected answers to model. A test case is not training data; no fine-tuning.

## Metrics and scoring
### Agent correctness
- Answer Accuracy = number of cases with all required facts correct and no material contradiction / all evaluated cases. Score final answer, not merely correct tool output. Deterministic structured facts checked programmatically; compare actual rendered text to facts, manually review free-text claims using rubric. Errors/timeouts fail. Report counts, sample size, category.
- Tool Selection Accuracy = cases with an acceptable complete tool path and no prohibited tool / cases requiring tools. Only applicable to tool-enabled modes. Report missing tool calls as failures, not exclusions.
- Argument Accuracy = valid semantically correct calls / evaluated required calls; missing required calls counted as incorrect in case-level diagnostic, report both call and case denominators. Normalize aliases/types. Avoid hiding extra wrong calls.
- Task Success Rate = cases meeting all required behavior, facts, evidence and error/clarification conditions / all cases.
- Hallucination Rate = responses with >=1 unsupported or contradicted material factual claim / responses evaluated; separately report errors/no-response and count failures in task success. Score final answer against fixture/retrieved evidence, not external knowledge alone. Review manually for free-text claims; no automatic assertion of correctness based on tool call.
- Groundedness = supported factual claims / all material factual claims, human-labeled or deterministic fact comparison; exclude pure conversational statements; N/A if no claims. Report micro counts.
- Abstention Accuracy = correctly clarifies or reports insufficient data / cases requiring abstention; separately count false abstention on answerable cases.
Initial aspirational targets: >=95% accuracy, selection, argument accuracy, task success, groundedness, abstention; <=5% hallucination. Not HP thresholds or observed values; small denominators yield coarse estimates (30 cases -> 3.33 percentage points per case).

### Retrieval (technical/mixed only)
- Precision@K = relevant unique chunks among first K / K (missing slots count nonrelevant; report effective returned count). Recall@K = relevant unique retrieved / all gold relevant chunks. MRR = mean reciprocal rank of first relevant chunk, 0 if absent. For cases without gold relevant chunks, report abstention separately; metrics N/A. Macro-average over applicable cases and report K and corpus version.
- Faithfulness = supported technical claims / technical claims in generated answer, same evidence-based rubric; distinguish incorrect retrieval from unsupported generation. No LLM-as-judge required. Optional Ragas only after MVP, report judge/config if used.

### Operational performance
- End-to-end latency: monotonic clock around whole request; mean, P50, P95 with documented interpolation, sample sizes; completed vs failures/timeouts reported. SQL, vector retrieval, query embedding, LLM load/generation timings measured separately; avoid summing overlapping stages as wall-clock.
- Token counts: sum prompt_eval_count/eval_count over every Ollama generation call within run; do not estimate missing counters silently. `tokens/s = sum(eval_count)/sum(eval_duration_seconds)` for calls with both counters, positive duration. Ollama durations nanoseconds; divide by 1e9 for seconds. If adapter discards fields, instrument Ollama wrapper or mark unavailable. Do not substitute wall time for generation duration without label.
- Tool calls per run, errors / attempted runs, timeout counts, optional model residency info if measured. CPU/VRAM utilization optional, not required; don't infer from simulated inventory.

## Runner outputs
Store raw JSONL/CSV (case_id, run_id, mode, config, scores, evidence IDs, expected/observed fields, durations, error), summary JSON/CSV, benchmark markdown. Offline benchmark data separate from live telemetry. Dashboard only shows persisted actual results; not-run -> null/N/A. No personal prompts in public results; synthetic eval questions only. Use Pytest for scoring math, fixtures, mocks and DB integration; real Ollama integration tests opt-in. The present runner aggregates cases and uses the Python statistics module for percentiles. Use confidence intervals optionally, never overinterpret tiny datasets. Keep results reproducible and record incomplete runs.

Official Ollama metrics reference: https://docs.ollama.com/api and https://github.com/ollama/ollama/blob/main/docs/api.md


## Implemented D05 comparison

The reduced inventory suite defines ten cases and twelve turns across five categories. The runner reads the seeded inventory in PostgreSQL, validates its contents against `inventory-v1` and checks the fixture and model digest at each experiment boundary. EXP-02 receives a frozen JSON snapshot of models and devices. EXP-03 and EXP-04 call the production service in process with `origin=evaluation`. Their traces go to an in-memory sink and then to offline artifacts. The API and the live chat metrics do not receive those runs.

- **Rubric pass per case.** All required text patterns must appear in every turn. The patterns are fixed before the run. This check can miss contradictions or reject semantically equivalent wording.
- **Task success per case.** Baselines use the text rubric. Tool modes also check expected status, tool, normalized arguments and required fields in actual evidence.
- **Tool selection per case and argument accuracy per required call.** Missing or incorrect tools fail both checks. The two baseline modes have no tool scores.
- **Abstention per applicable case.** The automated task checks apply to questions that require clarification or report missing information.
- **Latency.** Mean, P50 and P95 cover completed turns. Percentiles use linear interpolation as in Python's `statistics.quantiles(method="inclusive")`. Each mode runs sequentially with one excluded warmup. The timer spans the offline call with no browser or HTTP proxy.
- **Usage metrics.** The dashboard counts persisted interactive requests, including errors and cancellations. Its error rate uses errors divided by all recorded requests. The mean and P95 use stored orchestration times for that same window. Tokens are summed only across requests with a reported total, with independent input/output coverage.

The reduced results cover the inventory task. Claim-level hallucination, groundedness, technical retrieval and statistical confidence intervals remain unmeasured. The [benchmark report](BENCHMARK.md) records actual results and reproduction. Browser smoke runs remain functional checks.
