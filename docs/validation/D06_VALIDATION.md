# D06 — Release candidate verification

[Português](#verificação-da-versão-candidata)

The 30 November 2026 rehearsal used an isolated snapshot of the release candidate based on `54a6f6f`. I copied the candidate files without local settings, installed packages or model weights. Podman Compose built the API and frontend and ran PostgreSQL migrations and seed against a new volume. The rehearsal reused cached base images and the installed Qwen3 model. The default profile ran with RAG disabled. The browser test used Chromium against the Nginx site.

The 98 candidate runtime and verification files were compared byte for byte with the snapshot. Their SHA-256 fingerprint was `91077644ebc6657f17ab5f7c07887b796cd73d047515461e4767864db06aec1f`. The file set includes `backend/`, `frontend/`, `.github/workflows/`, the two local Compose files and `.env.example`. It excludes the documentation edits completed during the run.

## Rehearsal results

| Turn | Checked response and evidence |
|---|---|
| “Quais GPUs existem na infraestrutura?” | Five models and correct quantities and per-device VRAM, with `list_gpu_models`. |
| “Existem duas A100 disponíveis?” | Yes. Two available out of four, with `check_availability` and `can_allocate=true`. |
| “E três?” | No. Two available out of four, with `can_allocate=false` and the A100 carried forward in the same session. |
| Open Dashboard | Three interactive requests, two availability calls and one model-listing call. The reduced benchmark was visible. |

All 109 backend tests passed using a separate PostgreSQL test database. The PostgreSQL fixture and the browser verification did not change the existing development inventory. A fresh frontend install from the npm lockfile passed all 16 tests, formatting and build. Ruff and actionlint passed. Both language versions were checked for relative links, identical shell commands and matching benchmark numbers. The secret scan covered the candidate snapshot and three historical commits. Its alerts matched local or CI test values and documented hashes.

To reproduce the main flow, use the [quick start](../../README.md#quick-start) from a clean checkout and repeat the [validated examples](../../README.md#try-it-yourself) on the initial fixture. This is a local rehearsal. Anonymous repository access and the exact published commit are the publication checks.

## Verificação da versão candidata

Na reprodução de 30 de novembro de 2026, usei uma cópia isolada dos arquivos candidatos, baseada em `54a6f6f`, sem configurações locais, dependências instaladas ou pesos dentro da cópia. O Podman Compose construiu a API e o frontend, executou as migrações e criou o inventário num volume PostgreSQL novo. As imagens base e o Qwen3 já baixados foram reutilizados. O perfil padrão rodou com RAG desativado. O Chromium acessou a aplicação pelo Nginx.

A impressão digital SHA-256 acima cobre os 98 arquivos de execução e verificação comparados com a cópia. Os dois exemplos da HP passaram na mesma conversa. O primeiro listou os cinco modelos com evidência `list_gpu_models`. O segundo confirmou duas A100 disponíveis de quatro. O seguimento “E três?” manteve o contexto e respondeu que duas unidades são insuficientes. O dashboard mostrou três execuções, duas chamadas de disponibilidade, uma listagem e o benchmark reduzido.

A suíte passou nos 109 testes de backend em um banco PostgreSQL separado. A instalação do frontend a partir do lockfile passou nos 16 testes, na formatação e no build. Ruff e actionlint passaram. Os alertas da varredura da cópia candidata e dos três commits históricos correspondiam a valores de teste ou hashes documentados. Os documentos em inglês e português foram conferidos quanto a links relativos, paridade de comandos e valores do benchmark. Para reproduzir, siga o [início rápido](../../README.pt-BR.md#início-rápido) e o [exemplos validados](../../README.pt-BR.md#experimente-você-mesmo) em um checkout novo com a fixture inicial. Na publicação, resta verificar o acesso anônimo e a revisão publicada.
