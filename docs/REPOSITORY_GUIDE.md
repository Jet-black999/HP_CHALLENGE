# Guia do repositório e da implementação atual

Este guia descreve a fundação de inventário **D00**, o backend conversacional **D01** o chat/telemetria **D02** e a revisão do MVP **D03**. As verificações são registradas por entrega. Foi preparado a partir da leitura dos arquivos do projeto. O histórico dos comandos e resultados está em [D00_VALIDATION.md](D00_VALIDATION.md), [D01_VALIDATION.md](D01_VALIDATION.md) e [D02_VALIDATION.md](D02_VALIDATION.md); instalação e execução estão no [README](../README.md).

**Atualização de 25/11:** a D01 foi concluída com 81 testes automatizados, 11 casos funcionais reais e quatro cenários reais de falhas aprovados. Consulte [D01_VALIDATION.md](D01_VALIDATION.md) para o estado de aceite e [ADR 002](adr/002-chat-orchestration.md) para as decisões do fluxo conversacional.

**D02/D03:** interface em `http://localhost:8080`, histórico na aba e metadados de execução persistidos; detalhes e limitações em [D02_VALIDATION.md](D02_VALIDATION.md).

## 1. O que já está implementado

Temos uma API de consulta a um inventário simulado de GPUs, com PostgreSQL, migrações, carga inicial e testes. A API pode listar modelos, filtrar dispositivos, resumir o inventário e verificar se existe a quantidade disponível solicitada.

| Componente | Implementação existente |
|---|---|
| Aplicação HTTP | FastAPI, criação configurável da aplicação e documentação OpenAPI |
| Configuração | Pydantic Settings, variáveis de ambiente e leitura de `.env` |
| Banco | PostgreSQL, extensão pgvector habilitada e tabelas de modelos/dispositivos |
| Evolução do banco | Migrações Alembic `0001_inventory` e `0002_telemetry` |
| Dados simulados | Seed `inventory-v1`, repetível sem sobrescrever registros existentes |
| Consultas | SQLAlchemy com parâmetros vinculados, filtros e contagens SQL |
| Regras | Disponibilidade por quantidade, VRAM por dispositivo, exclusão de manutenção e distinção de modelo desconhecido |
| Respostas | Schemas Pydantic, indicação de simulação e horário de consulta |
| Tratamento de falhas | Envelope de erro, identificador de requisição e mensagens sem detalhes internos |
| Execução | Imagens da API/frontend e Compose com banco, preparação, API e frontend |
| Chat visual | React/TypeScript, evidências SQL e histórico em `sessionStorage` |
| Telemetria | Execuções, ferramentas e chamadas ao modelo, sem conteúdo de conversas |
| Verificação | Testes unitários/de integração, lint, formatação e checagem do schema |
| Compatibilidade com IA | Script opcional que pede uma seleção real de ferramenta ao Qwen3 e executa o serviço SQL |

O inventário inicial possui:

| Modelo | Total | VRAM por unidade | Disponíveis | Em uso | Manutenção |
|---|---:|---:|---:|---:|---:|
| NVIDIA A100 | 4 | 80 GB | 2 | 2 | 0 |
| NVIDIA L40S | 6 | 48 GB | 3 | 3 | 0 |
| NVIDIA RTX 4090 | 3 | 24 GB | 2 | 1 | 0 |
| NVIDIA H100 | 2 | 80 GB | 1 | 0 | 1 |
| NVIDIA A40 | 4 | 48 GB | 2 | 2 | 0 |
| Total | 19 | — | 10 | 8 | 1 |

Os modelos, quantidades e memórias vêm do enunciado; os estados e identificadores são escolhas da simulação. Esses dados não representam o hardware da máquina de desenvolvimento.

## 2. Mapa dos arquivos do projeto

```text
HP_CHALLENGE/
├── AGENTS.md
├── CODEX_START.md
├── README.md
├── compose.yaml
├── compose.ollama.yaml        # execução opcional do modelo na rede interna
├── .env.example
├── .gitignore
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── requirements.txt
│   ├── .python-version
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── alembic.ini
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── agent/
│   │   │   ├── __init__.py
│   │   │   ├── prompts.py
│   │   │   ├── workflow.py
│   │   │   ├── validation.py
│   │   │   ├── tools.py
│   │   │   └── rendering.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py
│   │   │   ├── telemetry.py
│   │   │   └── inventory.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   └── errors.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── models.py
│   │   │   ├── session.py
│   │   │   └── seed.py
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   └── inventory.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py
│   │   │   ├── telemetry.py
│   │   │   └── inventory.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── chat.py
│   │       ├── telemetry.py
│   │       ├── sessions.py
│   │       └── inventory.py
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 0001_inventory.py
│   │       └── 0002_telemetry.py
│   ├── scripts/
│   │   ├── smoke_chat.py
│   │   ├── smoke_chat_dependencies.py
│   │   └── smoke_tool_calling.py
│   └── tests/
│       ├── conftest.py
│       ├── test_chat.py
│       ├── test_chat_inventory.py
│       ├── test_health.py
│       ├── test_inventory.py
│       ├── test_telemetry.py
│       └── test_validation.py
├── frontend/
│   ├── src/                  # interface, cliente HTTP, evidências e armazenamento
│   ├── tests/chat.spec.ts    # navegador com serviços reais
│   ├── package.json
│   ├── package-lock.json
│   ├── index.html
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── playwright.config.ts
│   ├── Dockerfile
│   ├── .dockerignore
│   └── nginx.conf
└── docs/
    ├── REPOSITORY_GUIDE.md
    ├── REQUIREMENTS.md
    ├── ARCHITECTURE.md
    ├── IMPLEMENTATION_PLAN.md
    ├── EVALUATION.md
    ├── UI_GUIDELINES.md
    ├── BENCHMARK.md
    ├── D00_VALIDATION.md
    ├── D01_PLAN.md
    ├── D01_RESUME.md
    ├── D01_VALIDATION.md
    ├── D02_PLAN.md
    ├── D02_VALIDATION.md
    ├── adr/
    │   ├── 001-architecture.md
    │   └── 002-chat-orchestration.md
    ├── Desafio_2026.pdf                         [referência local]
    └── Captura de tela de 2026-11-24 18-56-22.png [referência local]
```

A árvore mostra os arquivos de código, configuração e documentação. Ambientes Python, caches e ferramentas geradas localmente são explicados na seção 10.

## 3. Arquivos da raiz

| Arquivo | Responsabilidade |
|---|---|
| [README.md](../README.md) | Entrada principal: objetivo, execução em contêiner/host, endpoints, exemplos, testes, seed e limitações. |
| [AGENTS.md](../AGENTS.md) | Instruções de desenvolvimento: stack, regras do inventário, documentação de referência e critérios para avançar entre entregas. Não é executado pela API. |
| [CODEX_START.md](../CODEX_START.md) | Instruções da próxima entrega autorizada, atualizadas conforme o progresso. Sua existência não inicia implementação automaticamente. |
| [compose.yaml](../compose.yaml) | Define os serviços `db`, `migrate`, `api` e `frontend`, dependências de inicialização, portas locais, healthchecks e volume persistente. |
| [.env.example](../.env.example) | Modelo de configuração com valores locais de desenvolvimento. Pode ser copiado para `.env`. |
| [.gitignore](../.gitignore) | Exclui do versionamento `.env`, ambientes, caches, ferramentas, pesos locais, PDFs de contexto e imagens PNG. O arquivo `.env.example` permanece incluído. |

O Compose usa o volume `postgres_data` para persistir os dados fora da camada temporária do contêiner. Esse volume é administrado pelo runtime de contêineres e não aparece como uma pasta de dados dentro de `backend/`.

## 4. Código da aplicação: `backend/app/`

A aplicação é um monólito modular: um backend organizado por responsabilidade. Rotas e scripts podem reutilizar o mesmo serviço de inventário.

### `main.py`: criação e funcionamento da API

[main.py](../backend/app/main.py) expõe `create_app(settings)` e a instância `app` carregada pelo Uvicorn. Na inicialização cria o engine SQLAlchemy; no encerramento libera seus recursos. Também registra CORS, rotas de inventário, endpoints de saúde, identificadores de requisição e tratamento de erros.

O engine administra conexões com o PostgreSQL. Criá-lo não aplica migrações nem insere dados; a preparação do banco é responsabilidade de comandos separados.

### `api/`: entrada HTTP

[api/inventory.py](../backend/app/api/inventory.py) define os quatro endpoints de inventário. Recebe parâmetros de URL, valida limites básicos, obtém a sessão pela injeção de dependências do FastAPI e cria `InventoryService(InventoryRepository(session))`.

As funções `list_models`, `summary`, `devices` e `availability` chamam o serviço e devolvem os respectivos schemas. A lógica SQL fica no repositório.

### `core/`: configuração e erros compartilhados

| Arquivo | Conteúdo |
|---|---|
| [config.py](../backend/app/core/config.py) | Classe `Settings`, carregamento de variáveis/arquivos `.env`, URL do banco, origens CORS e parâmetros atuais/futuros da integração com modelos. `DATABASE_URL` usa `SecretStr` para ocultar sua representação comum. |
| [errors.py](../backend/app/core/errors.py) | Exceção `UnknownModelError`, usada quando um modelo solicitado não está no inventário. O tratamento HTTP converte essa condição em 404. |

Configurações de chat são usadas pela D01; as de embeddings/RAG permanecem reservadas à entrega correspondente.

### `db/`: estrutura e acesso às conexões

| Arquivo | Conteúdo |
|---|---|
| [models.py](../backend/app/db/models.py) | `Base`, enum `DeviceStatus` e modelos ORM `GPUModel`/`GPUDevice`, com colunas, relacionamento e restrições. |
| [session.py](../backend/app/db/session.py) | `build_engine` e dependência `get_session`. Configura conexão, timeouts e isolamento; inicia transações HTTP com `SET TRANSACTION READ ONLY`. |
| [seed.py](../backend/app/db/seed.py) | Fixture `inventory-v1`, função `seed_inventory(session)` e comando de terminal para carga inicial ou reset explícito. |

`gpu_models` armazena fabricante, nome único e memória por dispositivo. `gpu_devices` armazena cada unidade física simulada, identificador único, referência ao modelo, estado, previsão opcional e horário de atualização.

O relacionamento é de um modelo para vários dispositivos: a especificação da A100 fica em uma linha de `gpu_models`, e suas quatro unidades ficam em quatro linhas de `gpu_devices`.

`session.py` configura isolamento `REPEATABLE READ`, timeout de conexão de 3 segundos e timeout de instrução SQL de 5 segundos. A sessão de uma requisição é fechada ao concluir seu uso. Migração e seed abrem sessões próprias que permitem escrita.

`seed.py` usa inserções com tratamento de conflito: registros existentes são preservados. Os identificadores são `A100-01` a `A100-04`, `L40S-01` a `L40S-06`, `RTX4090-01` a `RTX4090-03`, `H100-01`/`H100-02` e `A40-01` a `A40-04`. Para restaurar todo o inventário simulado é necessário invocar explicitamente `--reset --confirm-reset RESET_SIMULATED_INVENTORY`.

### `repositories/`: consultas SQL

[repositories/inventory.py](../backend/app/repositories/inventory.py) implementa `InventoryRepository`:

| Método | Responsabilidade |
|---|---|
| `queried_at()` | Obtém o horário da consulta pelo PostgreSQL. |
| `resolve_model(alias)` | Normaliza espaços/maiúsculas e procura o nome canônico ou alias curto. Ausência gera `UnknownModelError`. |
| `models()` | Consulta especificações e contagens SQL por modelo/estado, incluindo modelos sem dispositivos. |
| `devices(filters)` | Combina os filtros de modelo, memória mínima inclusiva e estado, retornando dispositivos em ordem estável. |
| `availability(query)` | Calcula total e disponibilidade em SQL e consulta os identificadores disponíveis, respeitando os mesmos filtros. |

Os valores são vinculados como parâmetros SQLAlchemy. Um texto recebido como modelo é tratado como dado de busca, sem ser concatenado como instrução SQL.

### `services/`: regras e montagem dos resultados

[services/inventory.py](../backend/app/services/inventory.py) implementa `InventoryService`:

| Método | Responsabilidade |
|---|---|
| `list_models()` | Monta a resposta de modelos com timestamp. |
| `summary()` | Soma deterministicamente os totais por modelo e monta o resumo geral. |
| `search(filters)` | Converte os dispositivos consultados em respostas tipadas. |
| `check_availability(query)` | Compara a quantidade disponível retornada pelo repositório com a quantidade solicitada e monta `can_allocate`. |

Essa camada pode ser chamada sem HTTP. O script de integração com o modelo já a reutiliza; as ferramentas do chat também a reutilizam na D01.

### `schemas/`: contratos de entrada e saída

[schemas/inventory.py](../backend/app/schemas/inventory.py) define os modelos Pydantic:

| Schema/tipo | Finalidade |
|---|---|
| `NonNegativeInt` / `PositiveInt` | Inteiros estritos para memória mínima e quantidade; impedem valores fracionários e booleanos nessas entradas do serviço. |
| `InventoryFilters` | Modelo, memória mínima e estado opcionais. |
| `AvailabilityQuery` | Quantidade obrigatória positiva, modelo e memória mínima opcionais. |
| `StateCounts` | Total, disponíveis, em uso e manutenção. |
| `ModelInventory` | Especificações de um modelo e suas contagens. |
| `EvidenceSnapshot` | Campos compartilhados `simulated=true` e `queried_at`. |
| `ModelsResponse` | Lista de modelos com evidência temporal. |
| `SummaryResponse` | Resumo global e por modelo. |
| `DeviceResponse` | Identificador, modelo, memória, estado e datas de um dispositivo. |
| `DevicesResponse` | Lista de dispositivos, quantidade e timestamp. |
| `AvailabilityResponse` | Quantidade solicitada, filtros, totais, viabilidade e identificadores elegíveis. |

Os modelos ORM de `db/models.py` descrevem a persistência. Os schemas Pydantic descrevem o que a aplicação aceita e retorna; uma resposta pode combinar informações de várias tabelas.

### Arquivos `__init__.py`

Os oito arquivos `__init__.py` de `app/` e de suas sete subpastas estão vazios. Marcam esses diretórios como pacotes Python e permitem imports organizados, como `from app.services.inventory import InventoryService`.

## 5. Migrações: `backend/alembic/`

Migração altera a estrutura do banco; seed insere os dados iniciais.

| Arquivo | Responsabilidade |
|---|---|
| [alembic.ini](../backend/alembic.ini) | Localiza o diretório de migrações e configura o caminho de importação. |
| [alembic/env.py](../backend/alembic/env.py) | Conecta Alembic às configurações, ao PostgreSQL e ao metadata dos modelos; permite URL específica nos testes e execução offline. |
| [alembic/script.py.mako](../backend/alembic/script.py.mako) | Template usado ao gerar futuras revisões. |
| [alembic/versions/0001_inventory.py](../backend/alembic/versions/0001_inventory.py) | Primeira revisão: habilita `vector`, cria as duas tabelas, restrições e índice de chave estrangeira. |

A revisão possui `upgrade()` para criar a estrutura e `downgrade()` para remover as tabelas de inventário. O downgrade conserva a extensão vetorial, que pode vir a ser compartilhada por outras tabelas. Alembic também mantém a tabela de controle `alembic_version`.

Ainda não existem tabelas de documentos, chunks, conversas, telemetria ou avaliação. A extensão vetorial está habilitada e foi verificada, mas a recuperação RAG continua planejada.

## 6. Dependências e construção do backend

| Arquivo | Responsabilidade |
|---|---|
| [pyproject.toml](../backend/pyproject.toml) | Identidade do pacote, requisito Python 3.12, dependências de execução, grupos `dev` e `smoke`, build Hatchling e configurações Pytest/Ruff. |
| [uv.lock](../backend/uv.lock) | Versões e artefatos resolvidos pelo uv para reproduzir o ambiente, incluindo os grupos opcionais. Deve ser atualizado pelo resolvedor. |
| [requirements.txt](../backend/requirements.txt) | Exportação gerada do conjunto de execução, com versões e hashes, consumida pelo Dockerfile. Não inclui o grupo de smoke ou as ferramentas de teste. |
| [.python-version](../backend/.python-version) | Indica Python 3.12 às ferramentas de ambiente. |
| [Dockerfile](../backend/Dockerfile) | Usa imagem Python fixada por digest, instala dependências, copia aplicação/migrações e inicia Uvicorn como usuário sem privilégios de root. |
| [.dockerignore](../backend/.dockerignore) | Exclui ambientes, caches, testes e `.env` do contexto de construção conforme seus padrões. |

As faixas declaradas no `pyproject.toml` expressam compatibilidade aceita; o `uv.lock` registra as versões efetivamente resolvidas. O procedimento de atualização deve regenerar o lock e a exportação de execução e verificar o resultado.

## 7. Testes e script de integração com o modelo

| Arquivo | O que contém |
|---|---|
| [tests/conftest.py](../backend/tests/conftest.py) | Fixtures compartilhadas: exige PostgreSQL de teste com nome terminado em `_test`, aplica migrações, prepara dados e desfaz alterações por transação. Injeta a sessão nos testes HTTP de inventário. |
| [tests/test_inventory.py](../backend/tests/test_inventory.py) | Testes de integração: inventário, aliases, memória, filtros combinados, manutenção, disponibilidade, modelo inexistente, seed, restrições SQL, sessão real somente leitura, pgvector e readiness. |
| [tests/test_health.py](../backend/tests/test_health.py) | Liveness independente do banco, falha de readiness, IDs de requisição, rota ausente e erros internos sem exposição de detalhes. |
| [tests/test_validation.py](../backend/tests/test_validation.py) | Rejeição de quantidades e memórias incompatíveis com os contratos tipados. |
| [scripts/smoke_tool_calling.py](../backend/scripts/smoke_tool_calling.py) | Checagem opcional de compatibilidade Qwen3/Ollama/LlamaIndex e execução do serviço de inventário contra SQL. |

Os 43 testes registrados incluem as combinações geradas por parametrização. Os testes de integração são explicitamente pulados se `TEST_DATABASE_URL` não estiver definido; executar apenas os demais não verifica o PostgreSQL.

O script de smoke oferece uma ferramenta `check_availability`, pede ao modelo que consulte duas A100, valida a chamada, executa o serviço e confere o resultado contra a fixture. Registra versões, digest e evidência, sem imprimir raciocínio interno. Isso confirma um caminho real de seleção de ferramenta; a verificação completa do chat pertence ao script específico da D01.

## 8. Como uma requisição percorre o sistema

Exemplo:

```http
GET /api/v1/gpus/availability?model=A100&quantity=2
```

```mermaid
sequenceDiagram
    participant Client as Cliente HTTP
    participant API as api/inventory.py
    participant Schema as schemas/inventory.py
    participant Service as services/inventory.py
    participant Repo as repositories/inventory.py
    participant DB as PostgreSQL
    Client->>API: GET disponibilidade A100, quantidade 2
    Note over API,DB: get_session fornece transação somente leitura
    API->>Schema: Valida AvailabilityQuery
    API->>Service: check_availability(query)
    Service->>Repo: availability(query)
    Repo->>DB: Resolve modelo, conta unidades e lista disponíveis
    DB-->>Repo: NVIDIA A100, total 4, disponíveis 2, IDs
    Repo-->>Service: Dados da consulta
    Service->>Service: can_allocate = 2 >= 2
    Service->>Repo: queried_at()
    Repo->>DB: Horário da consulta
    DB-->>Repo: Timestamp
    Repo-->>Service: Timestamp
    Service-->>API: AvailabilityResponse
    API-->>Client: JSON, simulated=true, request ID
```

As contagens vêm do SQL. A comparação entre quantidade disponível e solicitada acontece deterministicamente em Python. O resultado inclui quatro unidades totais, duas disponíveis, `can_allocate=true` e os identificadores `A100-01`/`A100-02`. Com `quantity=3`, a viabilidade é falsa.

Esse caminho HTTP funciona sem carregar um LLM. A integração conversacional reutilizará os serviços existentes.

## 9. Endpoints e inicialização

| Endpoint | Função |
|---|---|
| `GET /health` | Confirma que o processo responde; não depende de banco ou modelo. |
| `GET /ready` | Verifica acesso às tabelas de inventário e presença de pgvector; não exige LLM na D00. |
| `GET /api/v1/gpus/models` | Lista modelos, especificações e contagens. |
| `GET /api/v1/gpus/devices` | Lista dispositivos e aplica filtros. |
| `GET /api/v1/gpus/summary` | Resume o inventário. |
| `GET /api/v1/gpus/availability` | Verifica quantidade disponível. |
| `/docs`, `/redoc` e `/openapi.json` | Interfaces/especificação geradas pelo FastAPI. A verificação histórica incluiu `/docs`; as outras duas são fornecidas pela configuração padrão da aplicação. |

Modelo desconhecido retorna 404; parâmetros inválidos, 422; falhas SQL, 503; erros inesperados, 500 com mensagem genérica. Um modelo existente sem unidades livres retorna sucesso com disponibilidade zero.

Cada requisição recebe um UUID em `X-Request-ID`. Isso ajuda a correlacionar erros; persistência de telemetria e métricas operacionais ainda estão no backlog. As respostas de inventário incluem horário da consulta (`queried_at`); cada dispositivo também possui horário de alteração (`updated_at`).

No Compose, a sequência é:

1. `db` inicia PostgreSQL e passa no healthcheck.
2. `migrate` executa `alembic upgrade head` e o seed; termina ao concluir.
3. `api` inicia Uvicorn e disponibiliza as rotas.

As portas publicadas são locais: API 8000 e PostgreSQL 5432 por padrão. O banco separado usado nos testes da D00 foi iniciado em 55432. A configuração foi validada com Podman/Podman Compose porque o ambiente não permitia acesso ao daemon Docker e não tinha o plugin Docker Compose.

## 10. Arquivos e diretórios locais gerados

| Caminho | Conteúdo e finalidade |
|---|---|
| `backend/.venv/` | Ambiente Python isolado e dependências instaladas. |
| `.tools/uv-env/` | Ambiente usado para instalar uv e o provedor Podman Compose. |
| `.tools/python/` | Distribuição Python 3.12 baixada para o projeto. |
| `.tools/uv-cache/` | Cache de downloads/builds do uv. |
| `.tools/ollama-models/` | Arquivos e pesos do Qwen3 usados no smoke test. |
| `.ruff_cache/`, `backend/.ruff_cache/` | Cache do linter, quando gerado. |
| `backend/.pytest_cache/` | Cache de execução do Pytest, quando gerado. |
| `__pycache__/` | Bytecode Python gerado automaticamente, em diferentes pastas. |
| `.env` | Configuração local, quando criada a partir do exemplo; não é incluída no versionamento. |
| `gpu-assistant-planning/` | Pasta original do pacote de planejamento; ficou vazia após a transferência dos documentos para a raiz. |

Ambientes e caches são excluídos pelo `.gitignore` e podem ser reconstruídos com as ferramentas de instalação. Pesos do modelo ficam separados do código. Os diretórios reservados `.git/`, `.agents/`, `.codex/` e `.aws/` presentes no workspace pertencem ao ambiente e não contêm código implementado para a API. Não houve criação de commits nem publicação do repositório nesta entrega.

## 11. Documentos em `docs/`

| Arquivo | Para que consultar |
|---|---|
| [REPOSITORY_GUIDE.md](REPOSITORY_GUIDE.md) | Este mapa da implementação e dos arquivos. |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Funcionalidades, prioridades, dados simulados, regras e limites do produto. |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Arquitetura completa pretendida, componentes, tabelas, contratos e configuração. O documento distingue a D00 implementada dos componentes futuros. |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | Entregas D00–D06, datas, checklists e critérios de aceite. |
| [D01_PLAN.md](D01_PLAN.md) | Contratos, ferramentas, sessões, limites e critérios que orientam a D01; resultados estão no registro de validação. |
| [EVALUATION.md](EVALUATION.md) | Protocolo experimental, métricas, desenho do dataset e avaliação reduzida. |
| [UI_GUIDELINES.md](UI_GUIDELINES.md) | Diretrizes Matrix Minimalist para chat D02 e dashboard futuro. |
| [BENCHMARK.md](BENCHMARK.md) | Template de resultados experimentais; permanece `NOT RUN`. |
| [D00_VALIDATION.md](D00_VALIDATION.md) | Evidências históricas: versões, comandos, 43 testes, Compose, smoke test e limitações. |
| [adr/001-architecture.md](adr/001-architecture.md) | Motivos das escolhas arquiteturais e seus custos. |
| `Desafio_2026.pdf` | Enunciado fornecido para consulta local, excluído pelo `.gitignore`. |
| `Captura de tela de 2026-11-24 18-56-22.png` | Referência visual da arquitetura, atualmente em `docs/` e excluída pelo padrão de PNGs no `.gitignore`. |

## 12. Resultado verificado e trabalho seguinte

O registro da D00 informa **43 testes aprovados** naquela entrega, lint e formatação aprovados, comparação ORM/migração sem diferenças e execução HTTP do Compose verificada. Também foi validada uma chamada real do Qwen3 pela integração LlamaIndex, com consulta SQL correta. São resultados anteriores documentados; a criação deste guia não repetiu esses testes.

O chat PT/EN, o contexto estruturado entre turnos e a pasta `agent/` integram a D01. A D02 adiciona frontend e telemetria persistida. Permanecem planejados documentos/chunks/embeddings para RAG, dataset/runner completos e dashboard. As pastas `knowledge/` e `evaluation/` serão criadas quando necessárias; a telemetria atual está em arquivos de `api/`, `schemas/` e `services/`.

Para estudar o código, siga esta ordem: `main.py` → `api/inventory.py` → `schemas/inventory.py` → `services/inventory.py` → `repositories/inventory.py` → `db/models.py` e `db/session.py`. Depois leia seed, migração e testes. Para executar, use o README; para interpretar a verificação realizada, use D00_VALIDATION.


## 13. Arquivos do chat adicionados na D01

| Arquivo | Função |
|---|---|
| [api/chat.py](../backend/app/api/chat.py) | Endpoint POST e obtenção do serviço conversacional. |
| [schemas/chat.py](../backend/app/schemas/chat.py) | Mensagem/sessão, intenção, proposta de ferramenta, evidências tipadas e resposta final. |
| [agent/prompts.py](../backend/app/agent/prompts.py) | Prompts versionados de interpretação e chamada de ferramenta. |
| [agent/workflow.py](../backend/app/agent/workflow.py) | Adapter LlamaIndex/Ollama: interpretação JSON, schema dinâmico limitado aos valores explícitos/contexto e Function Calling. |
| [agent/validation.py](../backend/app/agent/validation.py) | Reconhecimento conservador de valores, idioma, continuidade, compatibilidade de intenção e ferramenta. |
| [agent/tools.py](../backend/app/agent/tools.py) | Quatro definições de ferramenta e dispatcher que abre/fecha sessão SQL somente durante a consulta. |
| [agent/rendering.py](../backend/app/agent/rendering.py) | Templates PT/EN com fatos provenientes dos resultados SQL. |
| [services/chat.py](../backend/app/services/chat.py) | Coordena modelo/ferramenta, deadline, limite global, evidências e atualização da sessão após sucesso. |
| [services/sessions.py](../backend/app/services/sessions.py) | Store em memória: UUID, idioma, intenção confirmada, histórico, TTL, capacidade e lock por sessão. |
| [tests/test_chat.py](../backend/tests/test_chat.py) | Contratos HTTP, isolamento, validação semântica, concorrência, falhas e regressões observadas. |
| [tests/test_chat_inventory.py](../backend/tests/test_chat_inventory.py) | Reuso do inventário real PostgreSQL no chat, alteração confirmada entre turnos e restauração da fixture de testes. |
| [scripts/smoke_chat.py](../backend/scripts/smoke_chat.py) | Cenários funcionais reais contra o endpoint, com perguntas sintéticas e verificação das evidências. |
| [scripts/smoke_chat_dependencies.py](../backend/scripts/smoke_chat_dependencies.py) | Checagens opt-in de modelo ausente, Ollama/banco inacessível e deadline, usando dependências reais. |
| [compose.ollama.yaml](../compose.ollama.yaml) | Opção de Ollama no mesmo Compose, cache local compartilhado e porta de modelo somente em localhost. |
| [D01_VALIDATION.md](D01_VALIDATION.md) | Resultados efetivos do aceite e limitações da D01. |
| [D01_RESUME.md](D01_RESUME.md) | Checkpoint histórico de pausa e retomada. |
| [adr/002-chat-orchestration.md](adr/002-chat-orchestration.md) | Justificativa do fluxo limitado, schema dinâmico e exposição restrita das ferramentas. |

O `main.py` também passou a registrar a rota de chat, permitir CORS POST, criar/fechar o adapter e tratar erros do chat. Na D01, os IDs de execução eram apenas retornados; a D02 passa a persistir os metadados correspondentes. A memória usa um processo/worker e é perdida no reinício. A D01 não adicionou schema SQL; a D02 adiciona três tabelas de telemetria.

Fluxo do chat: mensagem e sessão → intenção estruturada com valores possíveis restritos → validação → Function Calling com uma capacidade autorizada → verificação dos argumentos → serviço de inventário/SQL fresco → template PT/EN → resposta com evidência. O modelo recebe contexto confirmado; contagens anteriores não são usadas como fonte de disponibilidade atual.


Artefatos sintéticos da D01 em `docs/validation/`: `d01-functional.json` registra requisições e respostas reais, `d01-dependencies.json` registra as falhas controladas, `d01-environment.json` identifica versões e modelo e `d01-model-comparison.json` preserva a comparação inicial da variante. São evidências funcionais, não o benchmark experimental.


## 14. Arquivos e funcionamento da D02

| Arquivo | Responsabilidade |
|---|---|
| `frontend/src/main.tsx` | Monta React e carrega o CSS. |
| `frontend/src/App.tsx` | Tela de chat, sugestões, envio, estados e nova conversa. |
| `frontend/src/Evidence.tsx` | Detalhes recolhíveis de SQL, filtros, dispositivos, timestamp, JSON e link de execução. |
| `frontend/src/api.ts` | Cliente HTTP com limite de 150 segundos e tradução dos erros para a interface; nunca reenvia sozinho. |
| `frontend/src/storage.ts` | Restaura/valida/salva até dez pares na mesma aba, convertendo pendências em interrupções. |
| `frontend/src/types.ts` | Contratos TypeScript e guarda de validação da resposta/histórico. |
| `frontend/src/style.css` | Tailwind e aparência CLI sóbria, responsividade e redução de movimento. JetBrains Mono é incluída no bundle, com fallbacks locais. |
| `frontend/src/vite-env.d.ts` | Tipagem das importações CSS/Vite. |
| `frontend/src/test-setup.ts`, `App.test.tsx`, `api.test.ts` | Testes isolados de teclado, histórico, envio, erros/retry, evidência e texto seguro. |
| `frontend/index.html` | Documento inicial, metadados e entrada do React. |
| `frontend/tsconfig.json`, `vite.config.ts` | TypeScript estrito, plugins React/Tailwind, Vitest e proxy de desenvolvimento. |
| `frontend/package.json`, `package-lock.json` | Comandos e dependências exatas; `npm ci` reproduz a instalação. |
| `frontend/playwright.config.ts`, `tests/chat.spec.ts` | Chromium, alvo configurável e cenários reais desktop/mobile; saída local ignorada. |
| `frontend/Dockerfile`, `.dockerignore` | Build Node e imagem estática Nginx, sem copiar dependências/artefatos do host. |
| `frontend/nginx.conf` | Template de proxy; resolve `api` pelo DNS do contêiner e acompanha reinícios. |
| `backend/alembic/versions/0002_telemetry.py` | Adiciona `chat_runs`, `tool_calls`, `llm_calls`; não altera o inventário. |
| `backend/app/schemas/telemetry.py` | Contrato tipado dos metadados retornados pela API. |
| `backend/app/services/telemetry.py` | Spans por execução, contadores permitidos, transação SQL isolada, leitura por UUID e log sanitizado em falha. |
| `backend/app/api/telemetry.py` | `GET /api/v1/telemetry/runs/{run_id}`: 404 ausente, 503 banco indisponível. |
| `backend/tests/test_telemetry.py` | Totais completos/ausentes, falhas, cancelamento, rejeições, origens, isolamento e durabilidade SQL. |
| `docs/D02_PLAN.md`, `docs/D02_VALIDATION.md` | Escopo autorizado e verificação efetiva da entrega. |
| `docs/validation/d02-persistence.json`, `d02-browser.json` | Evidências sintéticas da persistência/reinício e testes reais de navegador; não são benchmarks. |

`db/models.py` contém também os modelos ORM da telemetria. `services/chat.py` mede a execução antes das rejeições de sessão/admissão e registra o resultado em um writer separado; `agent/workflow.py` copia somente os contadores autorizados da resposta real do Ollama. `main.py` cria/fecha os engines e injeta o sink persistente. Os testes anteriores injetam explicitamente um sink nulo, para não gravar telemetria acidentalmente no banco da aplicação.

O fluxo completo é navegador → proxy → API → modelo/ferramenta → SQL fresco → resposta determinística → persistência best effort → navegador. Mensagens/respostas são mantidas em memória no backend e na aba; não entram nas tabelas de telemetria. `duration_ms` mede orquestração antes da gravação, sem latência HTTP. Campos desconhecidos ficam `null`; nenhuma chamada ao modelo equivale a zero tokens conhecidos.

`frontend/node_modules/` contém pacotes instalados, `frontend/dist/` contém o bundle gerado, `frontend/test-results/` contém screenshots/artefatos e `*.tsbuildinfo` é cache do TypeScript. Todos são gerados e ignorados no Git. O cache de navegador Playwright fica fora do código, em `~/.cache/ms-playwright` nesta máquina. Nenhum desses diretórios contém modelos do Ollama; os pesos continuam em `.tools/ollama-models/`.

Fechar/reiniciar a API apaga contexto conversacional, mas preserva os registros PostgreSQL. Fechar a aba normalmente encerra o histórico local, embora restauração de abas dependa do navegador. Se o armazenamento estiver indisponível, a tela avisa. A D03 revisa o fluxo e prepara a demonstração; resultados em D03_VALIDATION.md. A próxima extensão é D04, quando solicitada pelo candidato.


## 15. Revisão D03 e apresentação

O refinamento autorizado mantém os quatro atalhos e o fluxo do chat. `App.tsx` remove slogans, badges repetidos e informações de stack na tela principal; IDs de falha ficam em Request details. `style.css` usa fundo quase preto, bordas discretas e JetBrains Mono em toda a interface. `main.tsx` importa a fonte pelo pacote `@fontsource/jetbrains-mono`, e `frontend/public/jetbrains-mono-OFL.txt` preserva sua licença no build.

`frontend/tests/reliability.spec.ts` acrescenta auditorias axe em quatro larguras e cenários explícitos de cliente: 429/503/504, rede desconectada, sessão expirada, interrupção, teclado e evidência. As respostas simuladas desses testes são declaradas no próprio arquivo; não são um modo da aplicação. `chat.spec.ts` continua usando Ollama/PostgreSQL reais e verifica também os quatro atalhos com os respectivos filtros/resultados.

`api.ts`, `types.ts` e seus testes foram reforçados para tratar deadline do navegador e evidência/histórico malformados sem quebra da tela. `db/session.py` limita checkout do pool e configura detecção TCP de conexões perdidas; `compose.yaml` limita as tentativas de DNS da API. A combinação foi investigada com interrupções reais no ambiente isolado. Os limites TCP dependem do suporte do sistema operacional.

`compose.ollama.yaml` aceita `OLLAMA_PORT` e `OLLAMA_MODELS_PATH`, preservando os padrões anteriores. Isso permite executar a instalação de validação em portas/volume independentes, compartilhando somente o cache de pesos já baixado. O inventário original permanece separado.

| Documento/artefato | Responsabilidade |
|---|---|
| `docs/D03_PLAN.md` | Escopo autorizado de revisão, reprodução e demonstração. |
| `docs/D03_VALIDATION.md` | Comandos efetivos, cobertura, problemas encontrados e limitações. |
| `docs/DEMO.md` | Roteiro de 3–5 min e checklist FR01–FR07/parte chat de FR11. |
| `docs/validation/d03-functional.json` | Consultas reais do fluxo principal, com perguntas sintéticas. |
| `docs/validation/d03-dependencies.json` | Falhas reais exercitadas pelo script existente de dependências. |
| `docs/validation/d03-live-dependencies.json` | Interrupções/restauração de serviços no Compose isolado, conferidas pela tela. |
| `docs/validation/d03-browser.json`, `d03-setup.json` | Resumo dos testes de navegador e da instalação isolada. |

Os relatórios completos, screenshots e scripts auxiliares da verificação ficam em `.tools/` e `frontend/test-results/`, ignorados no Git. A cópia de instalação em `/tmp` não é uma nova raiz do projeto nem entra no versionamento. Não copiar `.env`, `.venv`, pesos ou `node_modules` para o repositório público. O README explica a configuração para um checkout novo; a validação distingue o que foi executado de instruções ainda não exercitadas em outras plataformas.


## 16. Extensão D04 de conhecimento técnico

- `knowledge/` guarda as notas com fontes e os trechos originais em inglês e português.
- `backend/app/db/ingest_knowledge.py` valida os arquivos, gera embeddings e publica o corpus. A migração `0003_technical_corpus` cria as tabelas técnicas.
- `backend/app/services/knowledge.py` integra o BGE-M3 e consulta o pgvector. `technical_intent.py` e `technical_chat.py` tratam o roteamento e a resposta com fontes.
- `frontend/src/Evidence.tsx` mostra fontes técnicas e evidência SQL separadamente. `backend/scripts/smoke_rag.py` executa cenários de desenvolvimento com os serviços reais.
- [D04_PLAN.md](D04_PLAN.md) descreve comportamento e critérios. O README documenta como indexar e ativar a extensão.


## 17. Dashboard e avaliação reduzida

- `frontend/src/Dashboard.tsx` reúne a telemetria interativa, o inventário simulado e o resumo de avaliação. O chat mantém o estado durante a navegação.
- `backend/app/api/metrics.py` agrega tempos, erros, tokens e ferramentas do PostgreSQL em uma janela de 1 a 720 horas. Cada sessão de leitura vê uma única versão do banco durante a consulta.
- `backend/app/api/evaluations.py` retorna o resumo empacotado em `backend/app/data/evaluation_summary.json`. Na ausência do arquivo, retorna `not_run`.
- `evaluation/reduced-v1.json` guarda os casos congelados. `backend/scripts/run_evaluation.py` executa a comparação offline e exporta JSONL, CSV e um resumo JSON.
- `backend/app/evaluation_scoring.py` calcula os indicadores automáticos. O [relatório](BENCHMARK.md) registra critérios, amostra e limitações.
