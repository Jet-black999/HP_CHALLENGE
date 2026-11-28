# Next extension — D05, when requested

Read AGENTS.md, docs/IMPLEMENTATION_PLAN.md, docs/EVALUATION.md and docs/D04_VALIDATION.md. D00–D03 form the verified SQL-backed MVP. D04 adds opt-in technical RAG with BGE-M3 and an eight-chunk curated corpus. The inputs, source IDs and vector settings are recorded in docs/validation/d04-corpus.json. The recorded D04 outcomes cover functional and regression checks.

When authorized, implement the D05 evaluation runner, scored dataset and dashboard as described in the plan. Validate the expected inventory facts and technical citations independently. Freeze the corpus and development choices before judging held-out cases. Keep comparative baselines in the offline runner, and report only measured data with applicable denominators and explicitly missing cases.

Continue to use fresh SQL for inventory. Preserve the opt-in release flag, reproducible demo commands and existing frontend. Commit, push and publication require authorization.
