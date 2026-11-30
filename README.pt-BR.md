# GPU Assistant

[Read in English](README.md)

Interface conversacional para um **inventário simulado de GPUs**, desenvolvida para o desafio de estágio em ML/AI da HP. O assistente responde em português e inglês sobre modelos, memória e disponibilidade. Um modelo local no Ollama interpreta a pergunta e usa ferramentas validadas de leitura para obter evidências atuais no SQL.

O inventário inicial tem **5 modelos e 19 dispositivos**, com 10 disponíveis, 8 em uso e 1 em manutenção. Esses estados pertencem à simulação. A aplicação consulta o inventário e informa quando faltam estimativas de disponibilidade futura.

## Início rápido

Você precisa de Docker com Compose v2 ou Podman com um provedor Compose configurado. O primeiro download de imagens, dependências e modelos precisa de internet. O ambiente verificado executa inferência em CPU Intel i5-12500H com 16 GB de RAM. O modelo ocupa cerca de 2,5 GB em disco, além das imagens e caches.

A partir de um checkout novo:

```bash
cp .env.example .env
mkdir -p .tools/ollama-models
docker compose -f compose.yaml -f compose.ollama.yaml up --build -d
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
curl -f http://localhost:8000/ready
```

Abra **[http://localhost:8080](http://localhost:8080)**. Os quatro atalhos preenchem o campo. Enter envia a pergunta e Shift+Enter quebra a linha. **SQL evidence** mostra a origem, os filtros, o horário da consulta, os fatos e os identificadores dos dispositivos. **Execution record** abre os metadados da execução.

| Serviço | Endereço |
|---|---|
| Chat | [localhost:8080](http://localhost:8080) |
| Swagger | [localhost:8000/docs](http://localhost:8000/docs) |
| Verificação do processo | [localhost:8000/health](http://localhost:8000/health) |
| Prontidão do banco | [localhost:8000/ready](http://localhost:8000/ready) |

O serviço `migrate` executa Alembic e o seed idempotente antes da API. Se faltar o modelo, o chat responde com HTTP 503. Baixe o modelo com o comando acima e tente de novo. `/ready` verifica o banco, e o chat confirma a disponibilidade do modelo ao executar uma pergunta. Use os dois arquivos Compose nos comandos seguintes.

O Ollama do Compose atende em localhost e guarda os modelos em `.tools/ollama-models`, fora do Git. Se a porta `11434` estiver ocupada por outro Ollama, pare esse serviço ou defina uma porta livre em `OLLAMA_PORT`. O backend usa `http://ollama:11434` pela rede interna. `POSTGRES_PORT`, `API_PORT`, `FRONTEND_PORT` e `OLLAMA_MODELS_PATH` também podem ser configurados em `.env`.

Com Podman, substitua `docker compose` por `podman-compose` ou `podman compose` com provedor configurado. A [validação D03](docs/D03_VALIDATION.md) descreve a reprodução com Podman rootless e os limites do ambiente testado.

## RAG técnico opcional (D04)

O chat pode recuperar notas técnicas com fontes da NVIDIA e apresentar candidatas do inventário atual. A configuração padrão usa consultas SQL. Para habilitar a extensão, faça o build e aplique as migrações antes de indexar as notas.

Com os serviços Compose em execução:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull bge-m3
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps \
  -e OLLAMA_BASE_URL=http://ollama:11434 \
  -v "$PWD/knowledge:/knowledge:ro,z" \
  api python -m app.db.ingest_knowledge --corpus /knowledge
```

Defina `RAG_ENABLED=true` em `.env` e recrie a API com `docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api`. Pergunte “Como a quantização afeta a memória na inferência?” ou “Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?”. Abra **Technical sources** e **SQL evidence** quando presentes.

A ingestão valida a dimensão 1024 dos vetores e registra o digest do modelo. Repetir com as mesmas notas e digest dispensa novas gravações. Se mudar o corpus ou o modelo, rode novamente a ingestão. A API detecta um digest incompatível e preserva as consultas de inventário. Para desativar a extensão, defina `RAG_ENABLED=false` e recrie a API. [Arquitetura](docs/ARCHITECTURE.pt-BR.md) · [Validação D04](docs/D04_VALIDATION.md)

## Teste o fluxo principal

| Pergunta ou ação | Resultado esperado no inventário inicial |
|---|---|
| “Quais GPUs existem na infraestrutura?” | Cinco modelos, VRAM por dispositivo e contagens |
| “Existem duas A100 disponíveis?” | Sim, 2 disponíveis de 4 |
| “E três?” na mesma conversa | Não, continuam 2 disponíveis |
| Atalho **Filter by memory** | 16 dispositivos com pelo menos 48 GB por unidade |
| Atalho **Available devices** | 10 dispositivos disponíveis |
| “Existem duas B100 disponíveis?” | O modelo está ausente do inventário |
| “Reserve duas A100” | O assistente informa que a operação está fora do escopo |

O [roteiro de demonstração](docs/DEMO.md) traz a apresentação de 3 a 5 minutos e o mapa de requisitos. Os exemplos acima servem para verificar o funcionamento. A avaliação experimental usa o conjunto congelado descrito no relatório.

## Dashboard e avaliação

Abra **Dashboard** para inspecionar requisições, erros, tempo de processamento, tokens reportados, ferramentas e o inventário simulado. Selecione o período e use **Refresh** para atualizar os valores. O histórico da aba é preservado ao voltar para **Assistant**.

**Offline evaluation** exibe o resumo do benchmark. O runner compara quatro modos sobre o mesmo conjunto de perguntas e registra os resultados fora da base de telemetria interativa. [Relatório do benchmark](docs/BENCHMARK.pt-BR.md)

## Como funciona

```mermaid
flowchart LR
  UI[Chat React] --> Proxy[Nginx / Vite]
  Proxy --> API[FastAPI]
  API --> Agent[Adaptador LlamaIndex]
  Agent <--> LLM[Ollama local / Qwen3]
  Agent --> Guard[Ferramenta e argumentos validados]
  Guard --> SQL[Serviço de inventário somente leitura]
  SQL --> DB[(PostgreSQL + pgvector)]
  Agent --> Answer[Resposta determinística PT/EN]
  Agent --> Trace[Metadados de execução]
  Trace --> DB
```

O modelo propõe uma intenção estruturada e uma chamada de ferramenta. O backend restringe os filtros à pergunta ou ao contexto confirmado, expõe a ferramenta correspondente e valida os argumentos antes de executar. O SQLAlchemy vincula os parâmetros das consultas fixas. O backend monta a resposta de inventário a partir dos resultados tipados do SQL.

Uma consulta de inventário usa até uma ferramenta e três chamadas ao modelo, contando uma tentativa de correção. O padrão é `qwen3:4b-instruct-2507-q4_K_M`, configurável por `LLM_MODEL`. Cada chamada pode gerar até 256 tokens. O chat tem prazo de 120 segundos, com 150 segundos no proxy e no navegador. A API admite uma inferência ativa por vez.

O PostgreSQL guarda os fatos do inventário. A extensão D04 usa pgvector para as notas técnicas, e a D05 inclui o dashboard e uma avaliação reduzida. [ADR 001](docs/adr/001-architecture.md) · [ADR 002](docs/adr/002-chat-orchestration.md)

## Sessões e confiabilidade

A API mantém até 100 sessões em um processo, com expiração após 30 minutos de inatividade, limite de dez pares de pergunta e resposta e 8.000 caracteres de histórico. Use **um worker da API**. Só o contexto estruturado e confirmado vai para a inferência. Cada turno busca fatos atuais. Reiniciar a API encerra o contexto em memória e preserva a telemetria no PostgreSQL.

O navegador usa `sessionStorage` para manter até dez pares na aba. Recarregar restaura os turnos concluídos e indica como interrompidos os que estavam em andamento. O navegador só envia novamente mediante ação do usuário. **New conversation** limpa o histórico local. Após expiração ou reinício da API, inicie uma conversa nova. A interface avisa se o armazenamento estiver bloqueado.

Concorrência na mesma sessão ou sessão expirada usa HTTP 409. A saturação usa 429 com `Retry-After`, dependências indisponíveis usam 503 e o prazo excedido usa 504. Cada erro traz um identificador de requisição, com IDs de sessão ou execução quando disponíveis. A interface renderiza texto e mostra detalhes técnicos em **Request details**.

O inventário usa transações somente leitura. A abertura e a obtenção da conexão têm limites de três segundos e as instruções SQL têm cinco segundos. Configurações de TCP limitam a detecção de conexões perdidas em ambientes compatíveis, com verificação no Linux. A telemetria usa transações separadas e limite de um segundo por instrução.

Os serviços do Compose padrão atendem em localhost e destinam-se a uma demonstração local. Desigualdades estritas, comparações entre modelos, pedidos ambíguos e cargas fora do corpus podem exigir esclarecimento. [Arquitetura](docs/ARCHITECTURE.pt-BR.md)

## API e telemetria

| Método | Rota | Finalidade |
|---|---|---|
| POST | `/api/v1/chat` | Recebe `{message, session_id?}` e retorna resposta, estado, evidências e IDs de sessão e execução |
| GET | `/api/v1/gpus/models` | Especificações e contagem de estados por modelo |
| GET | `/api/v1/gpus/devices` | Dispositivos com filtros opcionais de modelo, VRAM mínima e estado |
| GET | `/api/v1/gpus/summary` | Contagens gerais e por modelo |
| GET | `/api/v1/gpus/availability` | Viabilidade para quantidade positiva e filtros opcionais de modelo e VRAM mínima |
| GET | `/api/v1/telemetry/runs/{run_id}` | Metadados persistidos. HTTP 404 quando ausente e 503 quando indisponível |
| GET | `/api/v1/metrics/overview?hours=24` | Agregados do chat interativo para uma janela de 1 a 720 horas |
| GET | `/api/v1/evaluations/latest` | Resumo da avaliação offline ou estado `not_run` |

```bash
curl -s http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Existem duas A100 disponíveis?"}'
```

Para continuar, use o `session_id` retornado no corpo `{"message":"E três?","session_id":"UUID devolvido"}`. O chat aceita de 1 a 2.000 caracteres após remover espaços das extremidades, rejeita campos extras e responde em PT/EN. Os estados são `answered`, `needs_clarification`, `no_data` e `unsupported`. Modelo desconhecido gera HTTP 200 com `no_data` no chat e HTTP 404 nas rotas de inventário. Modelo conhecido sem dispositivos correspondentes gera zero resultados.

As evidências de inventário incluem `simulated: true` e `queried_at` com fuso horário. Os horários dos dispositivos registram alterações na aplicação. O alias ignora maiúsculas e minúsculas, os filtros se combinam por interseção e a VRAM é por dispositivo. `can_allocate` descreve disponibilidade no instante consultado. Quando `available_from` é nulo, falta uma estimativa futura.

A telemetria registra origem, resultado e erro da execução, etapas do modelo, argumentos validados, IDs dos dispositivos e contadores do Ollama quando disponíveis. A resposta do registro omite o identificador de sessão. Perguntas, respostas, prompts e raciocínio ficam fora da telemetria. Requisições HTTP são `interactive`. Os modos de comparação pertencem ao runner offline.

`duration_ms` mede a orquestração antes da gravação, excluindo o transporte HTTP. Durações do provedor em nanossegundos são convertidas em milissegundos. Totais de tokens ficam nulos se faltar um contador correspondente. Uma execução sem chamadas ao modelo tem zero tokens registrados. Propostas rejeitadas aparecem como etapas do modelo. Se a gravação falhar, a API registra somente o ID da execução e entrega a resposta original. Encerrar o processo pode perder registros ainda pendentes. A retenção é manual.

## Desenvolvimento e testes

Use Python 3.12, uv e Node 22.12 ou posterior. As versões ficam nos lockfiles `backend/uv.lock`, `backend/requirements.txt` com hashes, `frontend/package-lock.json` e nos digests das imagens.

```bash
uv sync --project backend --frozen
npm ci --prefix frontend
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
npm --prefix frontend run typecheck
npm --prefix frontend run format:check
npm --prefix frontend test
npm --prefix frontend run build
```

Crie um banco PostgreSQL **dedicado a testes**, com nome terminado em `_test`:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec db createdb -U gpu_assistant gpu_assistant_test
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:5432/gpu_assistant_test uv run --project backend pytest backend/tests -q
```

A suíte exige PostgreSQL e sufixo `_test` para integração. As alterações das fixtures de inventário são revertidas, e os testes de telemetria limpam os registros que criam. Sem `TEST_DATABASE_URL`, os testes de banco são pulados.

Com a fixture original e os serviços reais em execução, rode as verificações funcionais e de navegador em sequência:

```bash
uv run --project backend python backend/scripts/smoke_chat.py --base-url http://localhost:8080
cd frontend
npx playwright install chromium
npm run test:e2e
```

O navegador usa SQL e Ollama reais nos fluxos principais e respostas HTTP controladas nos cenários de recuperação da interface. A suíte inclui verificações WCAG A/AA com axe em Chromium. `CHAT_BASE_URL` permite trocar o endereço de teste. Os resultados ficam em `frontend/test-results/`, fora do Git.

Para desenvolver com atualização automática, execute `npm --prefix frontend run dev` com a API na porta 8000 e abra [localhost:5173](http://127.0.0.1:5173). Vite encaminha `/api`, `/health` e `/ready`. A fonte JetBrains Mono é distribuída localmente com sua [licença OFL](frontend/public/jetbrains-mono-OFL.txt).

Para executar a API diretamente na máquina, use as URLs do PostgreSQL e do Ollama em `.env`:

```bash
uv run --project backend alembic -c backend/alembic.ini upgrade head
uv run --project backend python -m app.db.seed
uv run --project backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Ajuste `DATABASE_URL` e `OLLAMA_BASE_URL` se os serviços usarem portas diferentes. O Compose base também pode acessar um Ollama do host via `OLLAMA_CONTAINER_BASE_URL`. No Linux, o serviço e o firewall precisam permitir essa ligação. A configuração com os dois arquivos Compose usa o DNS interno para o Ollama.

## Atualização, logs e inventário

Após mudar código ou esquema, com as dependências em execução:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml build api frontend
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps migrate
docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api frontend
docker compose -f compose.yaml -f compose.ollama.yaml logs api migrate frontend
```

Recriar os contêineres força a troca para as imagens atualizadas. O proxy Nginx atualiza o endereço interno da API após reiniciar.

O seed normal conserva os estados gravados. O comando de reset destina-se a bancos de desenvolvimento e apaga as alterações do inventário:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml run --rm migrate python -m app.db.seed --reset --confirm-reset RESET_SIMULATED_INVENTORY
```

O reset é uma operação da linha de comando. `docker compose -f compose.yaml -f compose.ollama.yaml down` para a pilha e preserva seu volume PostgreSQL.

## Documentação

- [Requisitos](docs/REQUIREMENTS.pt-BR.md), [arquitetura](docs/ARCHITECTURE.pt-BR.md) e [guia do repositório](docs/REPOSITORY_GUIDE.md).
- [Demonstração](docs/DEMO.md), [verificação D03](docs/D03_VALIDATION.md), [plano de entregas](docs/IMPLEMENTATION_PLAN.md) e [diretrizes da interface](docs/UI_GUIDELINES.md).
- Verificações anteriores de [D00](docs/D00_VALIDATION.md), [D01](docs/D01_VALIDATION.md) e [D02](docs/D02_VALIDATION.md).
- [Metodologia de avaliação](docs/EVALUATION.pt-BR.md), [relatório do benchmark](docs/BENCHMARK.pt-BR.md) e [melhorias posteriores](docs/POST_DELIVERY_PLAN.md).

A [validação D06](docs/D06_VALIDATION.md#verificação-da-versão-candidata) registra a reprodução da versão candidata.
