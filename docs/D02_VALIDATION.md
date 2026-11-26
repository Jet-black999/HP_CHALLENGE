# D02 — verificação de chat e telemetria

Verificada em **25/11/2026**, após autorização do candidato. D02 implementada e pronta para revisão. D03, RAG, dashboard e benchmark comparativo não foram iniciados nesta entrega. Não houve commit, push ou publicação.

## Resultado

| Verificação | Resultado efetivo |
|---|---|
| Regressão D00/D01 + telemetria, PostgreSQL real de teste | **93 testes passaram**, nenhum skip |
| Frontend: componentes e cliente HTTP | **13 testes passaram** |
| Chromium com Ollama/PostgreSQL reais | **2 cenários passaram**, nenhum skip/retry |
| TypeScript, build Vite e formatação frontend | Aprovados |
| Ruff lint/formatação backend | Aprovados; 43 arquivos formatados |
| Build de API e frontend em Compose/Podman | Aprovado, serviços saudáveis |
| `alembic check` | Sem diferenças ORM/migração |
| Inventário antes/depois da migração | Preservado: 19 dispositivos, 10 disponíveis, 8 em uso, 1 em manutenção |
| Consulta de registro após reiniciar somente API | Registro idêntico, proxy recuperou sem reiniciar frontend |
| Sessão antiga depois do reinício | 409 `session_unknown`, com rejeição também persistida |
| Proxy de desenvolvimento Vite5173 | Tela servida e `/health` encaminhado à API real |

As verificações são funcionais, não resultados de acurácia nem experimentos EXP-01–EXP-04. [BENCHMARK.md](BENCHMARK.md) permanece sem resultados.

## O que foi entregue

- Tela React/TypeScript Matrix Minimalist em inglês, com quatro sugestões, envio, histórico, loading, nova conversa e tratamento explícito de erros. Respostas PT/EN do backend preservadas.
- Enter envia; Shift+Enter quebra linha. Limite de 2000 caracteres, bloqueio de envio duplicado, retries manuais e respeito a `Retry-After`. Respostas renderizadas como texto.
- Histórico/session em `sessionStorage` da aba, limitado a dez pares. Reload restaura conversa; uma pendência vira interrompida, sem reenvio automático. Erros de sessão encerrada exigem nova conversa. Falha do armazenamento é informada.
- Evidência SQL inicialmente recolhida, com ferramenta/filtros, fatos, identificadores, timestamp, JSON e link ao registro persistido.
- Migração `0002_telemetry` com `chat_runs`, `llm_calls` e `tool_calls`. Writer isolado das consultas read-only do inventário; contadores reais do Ollama, status, origem, tempos e argumentos validados. Nenhum texto de conversa/prompt/resposta bruta é persistido.
- `GET /api/v1/telemetry/runs/{run_id}`: 200 com metadados, 404 ausente, 422 UUID inválido, 503 banco indisponível. O contrato público do chat permaneceu inalterado.
- Frontend estático Nginx em localhost8080, API/Swagger8000 preservados. Vite5173 oferece proxy equivalente no desenvolvimento. Browser não acessa Postgres/Ollama diretamente.

## Ambiente e versões

Backend e modelo mantêm a configuração verificada na D01: Python 3.12.16, FastAPI0.165.0, SQLAlchemy2.0.58, LlamaIndex core0.14.26/adapter Ollama0.12.0, Ollama0.40.18 e `qwen3:4b-instruct-2507-q4_K_M`. Não houve troca do modelo ou do fluxo de seleção.

Frontend testado com Node22.22.2/npm10.9.7 no host e Node22.23.5 no build de contêiner. Dependências exatas estão no `package-lock.json`: React19.3.1, Vite8.3.8, TypeScript7.0.2, Tailwind4.3.5, Lucide1.80.0, Vitest5.1.2 e Playwright1.65.1. Nginx1.30.8. Imagens Node/Nginx foram baixadas, executadas e fixadas por digest no Dockerfile antes do build final.

No Fedora desta máquina, o Playwright utilizou seu Chromium fallback para Ubuntu24.04; os testes efetivamente passaram. Não foi verificada uma matriz de outros navegadores/sistemas. O pytest emite um aviso já existente de depreciação Starlette/httpx; não houve falha associada.

## Comandos executados

Da raiz, usando o ambiente Python existente e banco exclusivo de testes em 55432:

```bash
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:55432/gpu_assistant_test backend/.venv/bin/pytest backend/tests -q
backend/.venv/bin/ruff check backend
backend/.venv/bin/ruff format --check backend
```

Resultado final: `93 passed, 1 warning` em 2,56 segundos. O fixture rejeita URLs que não sejam PostgreSQL ou cujo banco não termine em `_test`. Testes antigos injetam sink nulo explicitamente; o teste SQL de telemetria usa apenas esse engine de teste e remove seus registros.

```bash
npm --prefix frontend run typecheck
npm --prefix frontend run format:check
npm --prefix frontend test
npm --prefix frontend run build
```

Resultado: 13 testes, build e checks aprovados. A instalação original passou em `npm audit` sem vulnerabilidades reportadas naquele momento; isso não substitui revisões futuras.

Build/start verificados com o provider local já utilizado na D01:

```bash
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml build api frontend
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps migrate
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api frontend
.tools/uv-env/bin/podman-compose -f compose.yaml -f compose.ollama.yaml exec api alembic check
```

Esse ambiente já possuía PostgreSQL, Ollama e o modelo baixado. Para instalação inicial, siga o README; a verificação completa em ambiente limpo pertence à D03. Em Docker, substitua o provider por `docker compose`; o runtime efetivamente testado aqui foi Podman.

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

O último teste foi executado também com reporter JSON: `npx playwright test --reporter=json`, salvo localmente em `.tools/d02-browser-report.json`. O resultado resumido versionável está em [d02-browser.json](validation/d02-browser.json). Ambos os cenários passaram em aproximadamente 29 segundos no último run; isso é duração da verificação, não benchmark de latência do agente.

## Verificação real e artefatos

Desktop1280×720: pergunta `Existem duas A100 disponíveis?` recebeu resposta afirmativa e evidência com `available=2` e `can_allocate=true`. O teste expandiu a evidência e consultou a telemetria, exigindo contadores de entrada/saída maiores que zero. Depois de reload, `E três?` manteve o mesmo `session_id`, consultou SQL novamente e recebeu `quantity=3`, `can_allocate=false`.

Mobile375×812: sem overflow horizontal; input/botão visíveis, Shift+Enter/Enter funcionando; solicitação de reserva foi recusada sem consulta ao inventário, e nova conversa restaurou o estado inicial. Screenshots desktop/mobile/conversa foram inspecionados visualmente. Os testes também verificam que o composer não cobre os atalhos nem a última resposta.

A primeira execução real gerou o run `b98cd730-e9cf-432e-b6c9-eac21005b674`, com 612 tokens de entrada e 79 de saída, somados dos contadores retornados pelo Ollama. O registro permaneceu idêntico após reinício da API. A sessão antiga deixou de existir e recebeu 409, com zero tokens e nenhuma ferramenta na telemetria da rejeição. Evidências: [d02-persistence.json](validation/d02-persistence.json).

São dados de perguntas sintéticas da verificação; não há conteúdo pessoal nem raciocínio do modelo nos artefatos públicos. Screenshots, relatórios completos e logs de build ficam nos diretórios ignorados `frontend/test-results/` e `.tools/`.

## Problemas encontrados e resolvidos

- O proxy Nginx inicial guardava o endereço antigo da API após `podman restart`, causando 504. A configuração agora usa o DNS do próprio contêiner, obtido pelo entrypoint oficial, com cache de cinco segundos. A recuperação foi verificada sem reiniciar o frontend.
- O composer inicialmente usava sticky positioning e cobria atalhos/respostas em viewports baixos. O layout agora segue o fluxo normal; assertions geométricas e screenshots verificam a separação.
- A declaração de tipos Vite/CSS foi adicionada após o primeiro typecheck apontar a importação CSS. Build final aprovado.

## Semântica e limitações

- `duration_ms` mede orquestração, terminando antes da gravação; não representa latência HTTP total. Tempos dos spans incluem adapter/validação; os campos `*_duration_ms` do provedor convertem nanossegundos para milissegundos.
- Totais de tokens ficam `null` se faltar qualquer contador correspondente. Sem chamadas ao modelo, são zero. Propostas rejeitadas geram spans de modelo com falha, não chamadas fictícias de ferramentas. Consulta a GPU desconhecida pode ter ferramenta executada com sucesso e outcome `no_data`.
- Origem pública sempre `interactive`; `evaluation` existe somente como argumento interno. Não há runner/aggregações de dashboard/baselines públicos.
- Gravação best effort: falha é registrada com `run_id`, sem mascarar resposta/erro. Transação separada, conexão limitada a três segundos e cada statement a um segundo. Encerramento abrupto do processo ou cancelamentos repetidos podem perder flushes. Não existe fila durável nem política automática de retenção nesta entrega.
- Requisições inválidas barradas pelo schema HTTP não entram no serviço e não têm run. Rejeições de sessão/capacidade que chegam ao serviço são registradas. O registro não contém a resposta completa nem um snapshot de fatos para auditoria histórica; ele contém metadados e IDs, enquanto o chat expõe a evidência daquela interação.
- Sessões seguem limitadas à memória de um worker, TTL30min. Telemetria persistente não restaura contexto. `sessionStorage` depende da aba/navegador e pode ser mantido pela restauração de abas; não oferece histórico entre dispositivos.
- Endpoints locais sem autenticação, conforme escopo. RAG, dashboard, métricas de acurácia/alucinação e avaliação comparativa seguem pendentes. Essa entrega não conclui a validação de instalação limpa da D03.

Todos os critérios D02 do plano foram verificados. Próxima entrega: D03, quando solicitada pelo candidato.
