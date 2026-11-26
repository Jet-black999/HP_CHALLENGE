# D03 — revisão e validação do MVP

Verificada em **25/11/2026, America/Sao_Paulo**. Os artefatos usam UTC e, por isso, alguns timestamps já são de 26/11. Escopo autorizado: revisar o frontend, exercitar o fluxo principal, verificar instalação e preparar a demonstração. D00–D03 estão prontos para revisão do candidato; publicação/submissão não foram realizadas.

## Resultado efetivo

| Verificação | Resultado |
|---|---|
| Backend e PostgreSQL real, ambiente existente | 93 testes passaram |
| Backend e PostgreSQL novos, após correção de conexão | 93 testes passaram; nenhum skip |
| Frontend, incluindo deadline e histórico malformado | 16 testes passaram, também no ambiente novo |
| Chromium contra o Compose isolado | 13 cenários passaram; nenhum skip/retry |
| Perguntas funcionais do script de smoke | 11 cenários reais passaram |
| Falhas pelo script existente de dependências | 4 cenários reais passaram |
| Interrupção/restauração física dos serviços isolados | 4 cenários passaram pela interface |
| axe WCAG2A/AA e WCAG2.1AA | Nenhuma violação nas páginas/estados auditados |
| Typecheck, build e formatação frontend | Aprovados |
| Ruff lint/formatação backend | Aprovados, 43 arquivos |
| Instalação isolada, migrações, seed repetido e comparação ORM | Aprovados, inventário preservado |
| Backend no host com uv, migração/seed e readiness | Aprovados no banco isolado |
| Inventário original antes/depois da validação | Idêntico, desconsiderando apenas `queried_at` |

Esses grupos têm objetivos e sobreposições diferentes; não são amostras independentes de acurácia. Não houve benchmark EXP-01–EXP-04, holdout ou medição de percentuais de alucinação. [BENCHMARK.md](BENCHMARK.md) continua NOT RUN.

## Revisão do frontend

A referência [Hack Brasil](https://hackbrasil.com/) foi aberta e inspecionada no navegador. A revisão usa tipografia monoespaçada, contraste sóbrio, bordas finas e detalhes verdes, sem copiar marca, conteúdo ou ativos do site.

- JetBrains Mono 400/500 incluída no bundle por `@fontsource/jetbrains-mono@5.3.0`; licença SIL OFL disponível em `frontend/public/jetbrains-mono-OFL.txt`.
- Slogans, gradientes, badges repetidos e informação de stack foram retirados da tela principal. A simulação permanece explicitamente indicada no cabeçalho.
- Quatro atalhos e descrições preservados, agora em uma composição numerada, com campos e mensagens no estilo de uma CLI.
- Histórico, carregamento, teclado, erros, retry manual, fonte SQL e telemetria mantidos. Identificadores de falha ficam em Request details.
- Guardas de resposta/histórico rejeitam arrays de dispositivos malformados antes de renderizar. Deadline do cliente é testado sem aguardar 150s reais.
- Não há métricas decorativas, navegação inativa ou indicação falsa de disponibilidade de modelo/banco.

Arquivos principais: `frontend/src/App.tsx`, `style.css`, `main.tsx`, `api.ts`, `types.ts`, testes, `index.html`, dependências/lockfile e licença da fonte. Diretrizes atualizadas em [UI_GUIDELINES.md](UI_GUIDELINES.md).

## Ambiente e reprodução limpa

Host Linux/Fedora, CPU Intel i5-12500H, aproximadamente 16 GB RAM; inferência CPU no contêiner Ollama, sem GPU passada ao serviço. Rootless Podman 5.8.9 com podman-compose 1.6.0. Python 3.12.16; Node 22.22.2 no host e 22.23.5 no build; Nginx 1.30.8. O Chromium usado é o fallback Playwright já validado neste host.

Foi criada uma cópia temporária somente de código/configuração em `/tmp`, sem `.env` privado, `.venv`, `node_modules`, banco ou caches de build do checkout. Um `.env` de validação separado definiu:

```dotenv
POSTGRES_PORT=55433
API_PORT=18000
FRONTEND_PORT=18080
OLLAMA_PORT=11435
OLLAMA_MODELS_PATH=/absolute/path/to/existing/ollama-models
```

Os padrões de `OLLAMA_PORT` e `OLLAMA_MODELS_PATH` continuam 11434 e `.tools/ollama-models`. A parametrização permite isolar a validação mantendo DNS interno do modelo em `ollama:11434`.

O projeto Compose `gpu-assistant-d03` criou rede/volume/banco próprios. A instalação dos pacotes foi feita em novos diretórios, pelos lockfiles:

```bash
uv sync --project backend --frozen --python /path/to/python3.12
npm ci --prefix frontend
podman-compose -p gpu-assistant-d03 -f compose.yaml -f compose.ollama.yaml up --build -d
podman exec gpu-assistant-d03_ollama_1 ollama pull qwen3:4b-instruct-2507-q4_K_M
```

O executável do provider neste workspace foi `.tools/uv-env/bin/podman-compose` do checkout principal; os blocos usam o nome portátil do comando. O interpretador Python 3.12 já instalado foi reutilizado, mas o ambiente de pacotes foi criado novamente. A referência primária para um novo usuário é o Quick start do README.

O comando de pull concluiu, reutilizando os blobs existentes e verificando seu digest. Modelo mantido: `qwen3:4b-instruct-2507-q4_K_M`, digest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`, aproximadamente 2,5 GB. Não houve mudança de modelo/quantização.

A migração criou a fixture de 5 modelos/19 dispositivos, nos estados 10/8/1. Repetir o seed, inclusive pelo comando host `uv run --project backend python -m app.db.seed`, não alterou IDs, estados ou timestamps dos dispositivos. `alembic check` informou ausência de diferenças. O host backend também foi iniciado com uv/Uvicorn em 18001 e consultado com sucesso, usando apenas o banco isolado.

Artefato: [d03-setup.json](validation/d03-setup.json).

**Limites dessa reprodução:** imagens/layers já baixadas e o cache de pesos foram reutilizados; o pull não transferiu novamente todos os 2,5 GB. O host/sistema operacional/runtime não foram reinstalados. Docker daemon, outros sistemas e aceleração GPU não foram validados nesta entrega. Isso não é um teste em outra máquina nem um clone de uma revisão já publicada, pois o trabalho ainda aguarda revisão/commit do candidato.

## Testes executados

### Backend e banco exclusivos

Um banco novo `gpu_assistant_test` foi criado no PostgreSQL isolado. Após o último ajuste de conexão:

```bash
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:55433/gpu_assistant_test backend/.venv/bin/pytest backend/tests -q
backend/.venv/bin/ruff check backend
backend/.venv/bin/ruff format --check backend
```

Resultado no ambiente novo: `93 passed, 1 warning`, em 3,49 s. O aviso é a depreciação Starlette/httpx já registrada na D02, sem falha associada. O banco original nunca foi utilizado como fixture de testes.

### Frontend e navegador

```bash
npm --prefix frontend run typecheck
npm --prefix frontend run format:check
npm --prefix frontend test
npm --prefix frontend run build
cd frontend
CHAT_BASE_URL=http://127.0.0.1:18080 npx playwright test --reporter=json
```

Resultado: 16 testes de componente/cliente e 13 cenários Chromium aprovados. O relatório completo ficou em `.tools/d03-browser-report.json`; resumo versionável em [d03-browser.json](validation/d03-browser.json).

`chat.spec.ts` contém três cenários contra serviços reais: conversa A100/follow-up com reload e telemetria; mobile/teclado/nova conversa; e as quatro sugestões com ferramenta, contagem e timestamp correspondentes. `reliability.spec.ts` contém dez cenários de layout/cliente, usando respostas HTTP explicitamente controladas quando precisa testar falhas. Não existe mock de produção.

A auditoria axe foi executada na home em 320/375/768/1440 px, nos erros 503/504 e na evidência expandida. Teclado, foco, skip link, wrapping, ausência de overflow e fonte local foram conferidos. Screenshots foram inspecionados; são artefatos locais ignorados. Nenhuma regra auditada apresentou violação; leitores de tela e navegadores adicionais não foram avaliados manualmente.

### Fluxo principal real

```bash
backend/.venv/bin/python backend/scripts/smoke_chat.py --base-url http://127.0.0.1:18080 --output docs/validation/d03-functional.json
```

Os 11 casos passaram: modelos, resumo, duas A100, follow-up para três, isolamento da sessão, mínimo 48 GB, H100 disponível, consulta em inglês, modelo desconhecido, data futura desconhecida e reserva recusada. Cada resposta factual usa SQL novo e simulado. Artefato: [d03-functional.json](validation/d03-functional.json).

### Falhas reais e recuperação

```bash
OLLAMA_BASE_URL=http://127.0.0.1:11435 DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@127.0.0.1:55433/gpu_assistant backend/.venv/bin/python backend/scripts/smoke_chat_dependencies.py --output docs/validation/d03-dependencies.json
```

Casos: Ollama inacessível, modelo inexistente, banco inacessível e deadline de 1 s. Todos passaram sem devolver `answer` inventada, liberando os recursos do serviço. A falha de persistência com banco indisponível gerou o log sanitizado esperado. Artefato: [d03-dependencies.json](validation/d03-dependencies.json).

Além disso, um roteiro automatizado auxiliar exercitou interrupções físicas na tela, com guarda de labels para modificar somente o projeto `gpu-assistant-d03`:

| Ação no projeto isolado | Resultado final |
|---|---|
| `podman stop gpu-assistant-d03_ollama_1` e enviar consulta | HTTP503/model_unavailable, mensagem clara e ausência de answer |
| Restaurar Ollama, aquecer readiness e parar `gpu-assistant-d03_db_1` | `/health`200, `/ready`503; chat503/database_unavailable, sem fatos inventados |
| Restaurar banco e clicar Retry request | Resposta real com duas A100 disponíveis |
| Reiniciar `gpu-assistant-d03_api_1` | Registro persistido idêntico; sessão antiga409/session_unknown; New conversation recupera a entrada |

Os serviços foram restaurados em `finally`, inclusive nas tentativas que falharam. Resultado final: quatro casos aprovados. Artefato: [d03-live-dependencies.json](validation/d03-live-dependencies.json).

## Problema encontrado e corrigido

A parada real do banco inicialmente produziu 504 no proxy de readiness, que espera 10 s, embora a aplicação permanecesse viva. A primeira tentativa de limitar apenas TCP/pool ainda reproduziu o problema: o nome do serviço desaparecido também demorava a resolver no DNS rootless.

A correção combina checkout limitado a 3 s, connect_timeout 3 s, keepalives TCP 2 s/1 s/2 tentativas, `tcp_user_timeout=3000ms` e opções DNS da API `timeout:1`, `attempts:1`, `ndots:0`. No roteiro final, readiness retornou 503 em aproximadamente 2 s após a parada do banco; chat e retry também passaram. É uma observação desse caso, não um SLO ou benchmark de latência. A recuperação foi verificada sem inventar respostas e sem resetar o inventário.

Referências consultadas: [parâmetros libpq do PostgreSQL16](https://www.postgresql.org/docs/16/libpq-connect.html#LIBPQ-PARAMKEYWORDS) e [dns_opt do Compose](https://docs.docker.com/reference/compose-file/container-spec/#dns_opt). Os controles TCP dependem do suporte do SO e não substituem um projeto de resiliência para redes remotas.

## Entrega e limites restantes

O [README](../README.md) agora prioriza instalação, exemplos, configuração, testes e limites. O [roteiro de demonstração](DEMO.md) tem 3–5 min e checklist FR01–FR07/parte chat de FR11. O [guia do repositório](REPOSITORY_GUIDE.md) e a arquitetura foram atualizados. Os checkboxes D03 representam somente verificações executadas.

Permanecem os limites do MVP: um worker com sessões em memória, telemetria best effort, endpoints locais sem contas, entendimento conservador de linguagem, ausência de RAG/dashboard/benchmark. Não foi feito teste de carga geral, matriz multi-browser ou avaliação manual completa de acessibilidade. Publicação, commit/push e submissão permanecem ações do candidato.

O frontend final está no endereço local habitual 8080, com API 8000. Uma última consulta A100 pelo navegador nesse ambiente principal também passou, com fonte local, evidência real e nenhum erro JavaScript. A validação isolada foi encerrada sem remover seu volume, e o inventário original foi comparado e preservado. Próxima extensão: D04, somente quando solicitada.
