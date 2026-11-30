# Requirements

[Leia em português](REQUIREMENTS.pt-BR.md)

Source: HP ML/AI internship challenge provided by the candidate (two pages). It requires a conversational assistant that consults simulated GPU data, avoids invented infrastructure facts, and a public GitHub repository with source code and execution/decision documentation. Frontend encouraged, local model permitted, model quality not itself the focus. The following additional features are candidate-selected, not HP requirements.

## Inventory fixture
| Model | Units | VRAM per unit (GB) | Available | In use | Maintenance |
|---|---:|---:|---:|---:|---:|
| NVIDIA A100 | 4 | 80 | 2 | 2 | 0 |
| NVIDIA L40S | 6 | 48 | 3 | 3 | 0 |
| NVIDIA RTX 4090 | 3 | 24 | 2 | 1 | 0 |
| NVIDIA H100 | 2 | 80 | 1 | 0 | 1 |
| NVIDIA A40 | 4 | 48 | 2 | 2 | 0 |
| Total | 19 | — | 10 | 8 | 1 |

The first three columns are from the challenge; state distribution and IDs are invented simulation choices. Seed ordered IDs (`A100-01`, etc.), first available units then in-use then maintenance. Seed idempotently; normal startup does not overwrite changes. Explicit reset command only for dev/evaluation. No future release times known by default. Optional `available_from` is a simulated estimate (timezone-aware timestamp), not a reservation guarantee. Units in maintenance must not be counted as available.

## Functional requirements
| ID | Priority | Requirement / acceptance |
|---|---|---|
| FR01 | P0 | List all five models; counts sum to 19; per-unit VRAM matches fixture. |
| FR02 | P0 | Filter by model alias, minimum VRAM (inclusive), and status; exact SQL results. |
| FR03 | P0 | Check at-least quantity available, return total, available and feasibility; distinguish unknown model from zero free. |
| FR04 | P0 | Chat in PT/EN; fresh tool call for inventory facts; follow-up resolves prior model within session; never share context between sessions. |
| FR05 | P0 | Unknown GPU or missing data: explain absence/ask clarification; if DB/LLM unavailable report error, not made-up answer. |
| FR06 | P0 | Public source and reproducible setup docs, tests, documented decisions. |
| FR07 | P1 | Log execution traces, tool names/arguments, durations, status, tokens when available. |
| FR08 | P1 | Ingest cited technical Markdown notes, embed chunks and retrieve ranked evidence; cite source/chunk identifiers. |
| FR09 | P1 | Combined recommendations use technical evidence plus fresh SQL availability; ask for workload constraints if missing; no unsupported capacity promise. |
| FR10 | P1 | Offline benchmark runner and persisted/exportable results; distinguish measured from unmeasured. |
| FR11 | P2 | Minimalist chat and dashboard with inventory and actual telemetry/benchmark results. |

## Rules
- `AVAILABLE`, `IN_USE`, `MAINTENANCE` are the only initial states. `available_from` optional only; if no timestamp, say unknown. No automatic state transitions or bookings.
- Quantity must be a positive integer; minimum memory nonnegative; exact alias mapping case-insensitive (A100, NVIDIA A100 etc.). Unknown model is not a wildcard. Multiple filters intersect. Quantity threshold checks use SQL result, not LLM arithmetic. Do not treat summed VRAM as single-device memory.
- Current status means the simulated DB snapshot, not live physical hardware. Expose evidence timestamp. If asked for time windows not modeled, explain limitation.
- Technical recommendation is conditional on model size, precision, workload, and other relevant constraints; technical corpus never determines inventory.
- Read-only chat, allowlisted typed tools, bounded input and tool steps; no arbitrary shell/SQL/URL execution. No cloud credentials or external paid AI required.
- A demonstration status change can use a dev-only fixture/reset command; never expose public mutation API by default.

## Not in scope
Reservations, user accounts, multi-tenant production, actual GPU monitoring, scheduler, multiagents, fine-tuning, Celery/Redis/Kubernetes, paid model services. No need for vector indexing optimization at this dataset size.
