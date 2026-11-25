# Matrix Minimalist UI

React + TypeScript + Vite, Tailwind, Lucide, Recharts. English UI labels initially, PT/EN chat. Minimal, responsive, keyboard accessible. Avoid animated Matrix rain, excessive neon/glow, or decorative graphics. Use accessible contrast and labels beyond color.

Palette: background #090d0b; surface #101913; primary #22c55e; accent #86efac; text #dcfce7; muted #8da99a; border #244031. Inter for prose, JetBrains Mono for technical values/labels (local fallback if fonts not present; no remote asset requirement).

Chat home: top header GPU Assistant and simulated/local indicator; central prompt, 3–4 example queries (clickable), chat history, input/send, loading and clear error/retry, evidence/source details; optional run ID and timings. Keep navigation below chat to Assistant / Dashboard. Preserve session on view change. Non-streaming initial response; no fake typing/metrics.

Dashboard: Infrastructure (19 GPUs, availability, in-use, maintenance, by model, device table, last update, clearly simulated). AI Performance (live operational telemetry and separate benchmark results; accuracy, tool accuracy, hallucination, retrieval metrics, P50/P95, tokens, errors). Include sample counts, mode, run date, missing values as not measured, no fabricated values. If no runs show clear empty state. Chart labels and legend accessible.

Acceptance: mobile and desktop layout, keyboard navigation/focus, visible states for backend unavailable, clean UI build/typecheck, actual endpoint-driven values. UI cannot write to inventory. Keep minimal chat usable before dashboard.
