# GPU inventory console — UI guidelines

Current direction approved by the candidate in D03: a restrained CLI-inspired interface, using [Hack Brasil](https://hackbrasil.com/) as a reference for monochrome composition, monospaced typography and fine borders. This supersedes the earlier large slogan/green-surface treatment. Do not copy the reference brand, text, animation or assets.

## Visual system

- Background `#080908`, surface `#0d0f0d`, text `#e5e5df`, muted `#9b9e95`, accent `#4ade80`, border `#292e29`.
- JetBrains Mono 400/500 throughout, bundled via `@fontsource/jetbrains-mono`; no runtime font CDN. Include its SIL OFL notice in `public/jetbrains-mono-OFL.txt`.
- Flat surfaces, fine rectangular borders, minimal corner rounding. No gradients, marketing slogans, repeated badges, animated rain or fake typing.
- Header: `>_ gpu-assistant` and one explicit Simulated inventory label. Home: GPU inventory title, short usage sentence and four numbered shortcuts with useful descriptions.
- Keep existing shortcut behavior: click populates input, Enter sends. Preserve input/history/evidence/recovery functionality.
- Transcript uses user/assistant labels and plain text. Keep messages readable, with wrapping and comfortable spacing. Do not repeat internal response-state labels after every answer.
- Keep source details collapsed by default. Tool/filter/time/device IDs, raw JSON and execution metadata remain available on demand. Error IDs belong under Request details.
- Composer shows its prompt, send button, keyboard hint and character count or read-only indication. Avoid repeating model/framework/SQL stack labels in the primary task flow.

## Behavior and accessibility

English UI; backend supports PT/EN. Enter sends, Shift+Enter adds a newline; composition input must not submit prematurely. Trim input, enforce 2000 characters and prevent duplicate sends. Restore focus after completion. New conversation resets local context and is disabled during a pending request.

Retain ten pairs in tab sessionStorage. A pending request restores as interrupted and never resends automatically. Unknown/expired server sessions require an explicit new conversation. Display storage unavailability. Runtime response/storage guards must reject malformed nested evidence rather than crashing the screen.

Show loading and clear actionable errors; respect Retry-After, offer manual retry and expose request details when available. Never imply a successful query after a dependency failure. Process liveness does not prove model readiness.

Use semantic labels, visible keyboard focus and a skip-to-message link. Check 320/375/768/1440px layouts, no horizontal overflow, and normal document flow so the composer cannot cover cards or responses. Input uses 16px text on small screens to avoid mobile autozoom. Honor prefers-reduced-motion. Audit WCAG A/AA rules with axe, while documenting that automated checks do not replace human accessibility testing.

## Scope

The header links to Assistant and Dashboard. The dashboard follows the same typography and color palette. It uses one tool-frequency chart with a readable count list, compact cards and scrollable tables. Report the selected period and token coverage. Empty windows, unavailable data and unrun evaluations have explicit states. Keep offline results matched to the published run and dataset.
