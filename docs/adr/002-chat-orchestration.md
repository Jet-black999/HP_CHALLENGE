# ADR 002 — bounded conversational workflow

Date: 25 November 2026. Status: accepted and verified in D01.

D01 reuses D00's inventory service in a bounded LlamaIndex adapter. The model first proposes structured intent. Backend checks explicit model/quantity/memory/state and confirmed session context. The next real Ollama tool-calling request exposes only the matching capability from the four-tool allowlist. The returned name/arguments are validated before execution. A single correction is allowed; final factual text comes from typed SQL results and PT/EN templates.

Narrowing tool exposure reduces irrelevant choices and prompt size. Tool routing is therefore evaluated jointly with interpretation; successful selection among one exposed capability must not be described as an unrestricted four-tool selection benchmark. Schema-based interpretation is still model-dependent and can fail or misunderstand an unsupported expression. Conservative clarification, exact argument checks and real functional cases are required.

Language and context provenance are computed in the backend, rather than requested as generated metadata. Interpretation uses a reduced dynamic JSON schema with filter candidates restricted to values in the message/confirmed context; output generation is capped at 256 tokens per call. At most three model calls and one actual SQL tool execute in the current intent set, within the configurable 120-second interaction deadline. The broader configured tool ceiling remains a maximum, not a target. The history store retains bounded turns, but the model receives confirmed structured context rather than an expanding transcript of obsolete inventory results.

No database session remains open during inference. Tool execution creates/closes its own read-only session in a worker thread. No database migration is required. Sessions and inference admission are local to one process; deploy with one worker.

The host's Ollama build reports 0.0.0 and is not reachable from the existing container when bound to host loopback. An optional compose.ollama.yaml runs the official image in the internal application network, with its local model cache mounted and standard port bound only to localhost. This keeps Ollama as the inference engine and makes the deployment option explicit. Final versions, results and remaining limitations are recorded in the [D01 validation](../validation/D01_VALIDATION.md).

Alternatives: unrestricted FunctionAgent final text would require an additional evidence guard and can add model calls; pure rule-based routing would omit the requested real model/tool integration. The bounded adapter keeps both model interpretation and actual Function Calling while making authorization and factual rendering explicit in application code.


## Model compatibility decision

The initial `qwen3:4b` digest (`359d7dd4bcda...`) identifies a Thinking variant. It produced timeout, truncated-interpretation and missing-tool-call failures in the bounded workflow. The candidate authorized comparison with the already-downloaded Instruct variant on resumption. `qwen3:4b-instruct-2507-q4_K_M`, digest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`, passed the initial listing/availability comparison and became the configurable runtime default. This keeps the Qwen3 4B model family and architecture; it changes the explicit variant.

A real English count question exposed an irrelevant model-proposed quantity=1. Non-availability operations now discard that unrequested quantity, while explicit quantity requests still require a compatible operation. A separate A100 request exposed an invented 40 GB filter; that value was rejected, and the interpretation grammar was restricted to source/context values without weakening subsequent validation. These are development cases, not held-out benchmark results.

The model tags and variant mapping were checked against the [official Ollama catalog](https://ollama.com/library/qwen3/tags). Historical D00 results remain attributed to their actual original model. Final D01 observations belong in D01_VALIDATION.md.


A future-date request also exposed an availability-vs-date ambiguity: when the message explicitly asks when a device will be available, the backend normalizes an availability/search interpretation to a search for recorded `available_from` estimates, without a present-quantity test or an automatic AVAILABLE filter. Missing estimates produce `no_data`. A regression test covers this distinction.

During local iteration, Podman Compose reused a container built from an older image tag. Explicitly recreating only the API after rebuilding was necessary to verify the corrected source. The final report records container-level checks; rebuilding alone is not treated as proof that a new revision is running.


A narrow preflight route handles explicit questions about when a single named GPU becomes available, with no requested quantity: it selects recorded-estimate search before general model interpretation. Actual model Function Calling and backend argument checks still precede SQL execution. This avoids treating unknown future information as an ambiguous present-quantity request; missing estimates return no_data. General date/follow-up queries retain the bounded interpretation and conservative validation path. D01 verification completed with 81 automated tests, 11 real functional cases and 4 real dependency/failure scenarios; see the linked report for exact observations and limits.
