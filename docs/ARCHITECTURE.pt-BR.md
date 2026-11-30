# Arquitetura

[Read in English](ARCHITECTURE.md)

Monólito modular em Python 3.12 com FastAPI, Pydantic v2, SQLAlchemy, Alembic e PostgreSQL com pgvector. O adaptador LlamaIndex controla as chamadas ao Qwen3 4B Instruct local no Ollama. BGE-M3 gera vetores de 1024 dimensões para a extensão técnica opcional. O projeto usa Pytest, o módulo `statistics` do Python e React com TypeScript, Vite, Tailwind, Recharts e Lucide. As versões verificadas ficam nos lockfiles.

```mermaid
flowchart TD
  UI[Chat e dashboard React] --> API[FastAPI]
  API --> Agent[Adaptador LlamaIndex]
  Agent <--> Ollama[Modelo local Ollama]
  Agent --> Tools[Ferramentas de inventário validadas]
  Agent --> RAG[Recuperação técnica]
  Tools --> Service[Serviço e repositório de GPUs]
  API --> Service
  Service --> DB[(PostgreSQL + pgvector)]
  RAG --> Embed[Embeddings no Ollama]
  RAG --> DB
  Agent --> Trace[Serviço de telemetria]
  Trace --> DB
  Eval[Runner offline] --> Agent
  Eval --> DB
  API --> Trace
```

## Estado da implementação

D00 criou o inventário. D01 adicionou o backend conversacional. D02 trouxe chat e telemetria. D03 revisou o MVP. D04 acrescentou a recuperação técnica opcional. D05 trouxe o dashboard e a comparação reduzida de inventário. [D00](D00_VALIDATION.md) · [D01](D01_VALIDATION.md) · [D02](D02_VALIDATION.md) · [D03](D03_VALIDATION.md)

## Organização do repositório

```text
backend/
  app/{api,agent,services,repositories,db,schemas,core,data}/
  app/main.py
  alembic/, tests/, scripts/, pyproject.toml, Dockerfile
frontend/
  src/                  # chat, dashboard, cliente e estilos
knowledge/              # notas de fontes públicas
evaluation/             # casos versionados e medições JSONL/CSV
docs/, README.md, compose.yaml, compose.ollama.yaml, .env.example
```

A API chama os serviços, que usam os repositórios para acesso aos dados. As ferramentas do agente passam pelo serviço de inventário. A avaliação pode chamar o mesmo serviço de chat com uma fixture fixa. Cada sessão mantém histórico limitado no processo. Reiniciar o backend encerra esse contexto.

## Modelo de dados

O PostgreSQL guarda inventário, telemetria e corpus técnico. O runner offline exporta arquivos e a API disponibiliza um resumo empacotado.

- `gpu_models(id PK, manufacturer, model UNIQUE, memory_gb CHECK >0)`.
- `gpu_devices(id PK, model_id FK, identifier UNIQUE, status CHECK, available_from TIMESTAMPTZ NULL, updated_at TIMESTAMPTZ)`.
- `documents(id PK, title, source_url, source_version, checksum, embedding_digest)`.
- `document_chunks(id PK, document_id FK, content_en, content_pt, models[], topics[], embedding vector(1024))`. IDs estáveis derivam da nota e da seção. A ingestão compara hashes e o digest do modelo. O banco faz busca exata por cosseno.
- `chat_runs(run_id UUID PK, session_id NULL, origin, model, started_at TIMESTAMPTZ, duration_ms, status, outcome NULL, error_code NULL, input_tokens NULL, output_tokens NULL)`.
- `tool_calls` e `llm_calls` guardam ID, execução, ordem, nome, duração, estado, argumentos em JSONB e IDs de evidência. Os contadores opcionais são `prompt_eval_count`, `eval_count`, `load_duration_ms`, `prompt_eval_duration_ms` e `eval_duration_ms`. As chamadas SQL registram argumentos validados e IDs. As chamadas de modelo registram etapas e contadores. O texto da conversa e os prompts ficam fora da telemetria.

## API HTTP

| Método | Rota | Contrato |
|---|---|---|
| GET | `/health` | Liveness do processo. |
| GET | `/ready` | Prontidão do PostgreSQL. O estado do modelo é verificado no chat. |
| GET | `/api/v1/gpus/models` | Especificações e contagens por modelo. |
| GET | `/api/v1/gpus/devices` | Dispositivos com filtros opcionais `model`, `min_memory_gb` e `status`. |
| GET | `/api/v1/gpus/summary` | Contagens por estado e modelo, VRAM e horário da consulta. |
| GET | `/api/v1/gpus/availability` | Quantidade positiva, modelo e VRAM mínima opcionais. Retorna total, disponíveis, `can_allocate` e IDs elegíveis. |
| POST | `/api/v1/chat` | Recebe `{message, session_id?}` e retorna `{answer, session_id, run_id, evidence[], status}`. |
| GET | `/api/v1/telemetry/runs/{run_id}` | Metadados persistidos. HTTP 404 quando ausentes e 503 quando indisponíveis. |
| GET | `/api/v1/metrics/overview` | Agregados interativos por período, com tamanho de amostra e tokens opcionais. |
| GET | `/api/v1/evaluations/latest` | Agregados versionados por experimento ou estado `not_run`. |

Pydantic valida os contratos JSON. Erro de parâmetros retorna 422, indisponibilidade de dependência retorna 503, prazo excedido retorna 504 e erro inesperado retorna 500 com ID de requisição. Esclarecimento e ausência de dados são resultados conversacionais. O Compose padrão atende em localhost com origens CORS explícitas.

As respostas de inventário incluem `simulated: true` e `queried_at` com fuso horário. Dispositivos incluem `updated_at` e `available_from` opcional. Modelo desconhecido gera 404 com `unknown_model` nas rotas de inventário. Uma consulta válida sem dispositivos correspondentes retorna 200 com zero resultados. A consulta de inventário usa transação somente leitura com snapshot repetível. As gravações de telemetria usam transações separadas. Erros usam `{error: {code, message, request_id}}` e `X-Request-ID`.

## Ferramentas autorizadas

- `list_gpu_models()` lista os modelos canônicos, a VRAM e o total por modelo.
- `get_inventory_summary()` retorna totais e estados por modelo.
- `search_gpu_devices(model=None, min_memory_gb=None, status=None)` lista correspondências exatas, quantidade e horário. Aplica o filtro de disponibilidade quando a pergunta o solicita.
- `check_availability(quantity, model=None, min_memory_gb=None)` retorna o total correspondente, o número disponível, `can_allocate`, IDs elegíveis e horário. Modelo inexistente é um resultado tipado. A ferramenta consulta o inventário.
- `search_technical_docs` retorna trechos ordenados, IDs, URLs e escores. O valor inicial de `RAG_TOP_K` é 5. Sem evidência suficiente, o chat informa a ausência ou pede esclarecimento.

A seleção passa pelo adaptador LlamaIndex e pela lista de ferramentas autorizadas. A aplicação valida argumentos com Pydantic e executa consultas parametrizadas. As respostas factuais usam filtros confirmados, evidência SQL do turno e formatação determinística. Uma escolha de ferramenta inválida pode ter uma tentativa de correção. Respostas técnicas citam fontes. Respostas combinadas trazem as duas fontes quando disponíveis. O limite inicial de ferramentas é 6 e o prazo total é 120 segundos.

## Configuração local

O Compose usa a imagem PostgreSQL com pgvector fixada por digest. O navegador acessa o Nginx na porta 8080, que encaminha solicitações à API na porta 8000. O arquivo opcional `compose.ollama.yaml` adiciona o Ollama à rede interna com cache local dos modelos. Também é possível executar o Ollama no host e definir um endereço acessível ao backend. No Linux, a ligação precisa ser permitida pelo serviço e pelo firewall.

As principais opções são `DATABASE_URL`, `OLLAMA_BASE_URL`, `LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M`, `EMBEDDING_MODEL=bge-m3`, `RAG_ENABLED=false`, `RAG_TOP_K=5`, `MAX_TOOL_CALLS=6` e `CHAT_TIMEOUT_SECONDS=120`. Use um worker com uma inferência ativa por vez. Registre se o modelo estava carregado ao medir tempos.

Referências oficiais [LlamaIndex](https://developers.llamaindex.ai/python/framework/understanding/agent/) · [pgvector](https://github.com/pgvector/pgvector) · [pgvector para Python](https://github.com/pgvector/pgvector-python) · [API Ollama](https://docs.ollama.com/api) · [Qwen3](https://ollama.com/library/qwen3) · [BGE-M3](https://ollama.com/library/bge-m3)

## D01 conversa com evidência SQL

`POST /api/v1/chat` valida a mensagem e o UUID opcional da sessão. O adaptador propõe uma intenção em um esquema JSON cujos valores de filtro vêm da pergunta ou do contexto confirmado. A API valida a intenção e expõe a ferramenta correspondente. Após validar os argumentos da chamada, consulta o SQL somente leitura. A resposta em PT/EN usa um template com os fatos retornados.

A API mantém até 100 sessões, com expiração após 30 minutos sem uso, dez pares de pergunta e resposta e 8.000 caracteres de histórico. A entrada tem limite de 2.000 caracteres. Cada chamada ao modelo pode gerar até 256 tokens. O fluxo de inventário admite até três chamadas ao modelo, com uma correção, e uma execução de ferramenta. Outra sessão recebe 429 durante a inferência. Uma requisição simultânea na mesma sessão recebe 409.

Os estados do chat são `answered`, `needs_clarification`, `no_data` e `unsupported`. Um modelo ausente gera HTTP 200 com `no_data` no chat. Sessão desconhecida ou expirada usa 409. O erro inclui os IDs disponíveis de requisição, sessão e execução. [ADR 002](adr/002-chat-orchestration.md) · [Plano D01](D01_PLAN.md)

## D02 navegador e telemetria

O React usa a mesma origem para chamar `/api/v1/chat` pelo Vite na porta 5173 ou pelo Nginx na 8080. O navegador guarda até dez pares e a sessão em `sessionStorage`. Recarregar marca pedidos em andamento como interrompidos. Depois de expiração ou reinício da API, abra uma conversa nova. A evidência começa recolhida. A fonte JetBrains Mono e seu aviso OFL estão no repositório.

`ChatService.run` cria um registro antes dos controles de admissão e sessão. O adaptador registra contadores permitidos do Ollama nas etapas do modelo. Só a execução do despachante gera uma chamada de ferramenta. A duração monotônica termina antes da persistência. HTTP usa `interactive`. O runner usa `evaluation` por um parâmetro interno.

`SQLTelemetry` guarda atomicamente a execução e suas chamadas em uma transação separada, com conexão em até três segundos e instruções de até um segundo. Uma falha registra o ID da execução e preserva a resposta original. Cancelamento assíncrono pode registrar etapas interrompidas. Encerrar o processo pode perder dados ainda pendentes. Totais de tokens dependem dos contadores de todas as chamadas correspondentes. Sem chamadas, o total é zero. Erros de validação do corpo ocorrem antes de registrar a execução.

O registro consultado pela API omite texto e identificadores de sessão. O Nginx usa o resolver de `/etc/resolv.conf` com cache de cinco segundos para acompanhar mudanças do endereço da API. O prazo do proxy e do cliente é de 150 segundos. O prazo de chat fica em 120. A interface usa arquivos como `App.tsx`, `Evidence.tsx`, `Dashboard.tsx`, `api.ts`, `storage.ts`, `types.ts` e `style.css`. [Plano D02](D02_PLAN.md) · [Validação D02](D02_VALIDATION.md) · [Vite](https://vite.dev/config/server-options.html#server-proxy) · [Nginx](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)

## D03 confiabilidade e apresentação

A interface segue um estilo de terminal monoespaçado, com quatro atalhos de inventário e evidências expansíveis. A UI valida a forma das evidências e mostra IDs de erro nos detalhes. [Diretrizes](UI_GUIDELINES.md) · [Roteiro](DEMO.md)

A obtenção e a abertura de conexões PostgreSQL têm prazo de três segundos. TCP usa keepalives com inatividade de 2 segundos, intervalo de 1 segundo, contagem 2 e `tcp_user_timeout=3000ms` em sistemas compatíveis. A API do Compose usa DNS com `timeout:1`, `attempts:1` e `ndots:0`. Esses ajustes complementam o limite das instruções SQL. O Ollama no Compose aceita porta e caminho de cache configuráveis. A reprodução D03 usou ambiente de código e volume PostgreSQL novos com cache de imagens e pesos existente. [Validação D03](D03_VALIDATION.md) · [libpq](https://www.postgresql.org/docs/16/libpq-connect.html#LIBPQ-PARAMKEYWORDS) · [Compose DNS](https://docs.docker.com/reference/compose-file/services/#dns_opt)

## D04 recuperação técnica

O corpus em `knowledge/` cobre os cinco modelos, memória de inferência e fine-tuning. As notas bilíngues em Markdown têm fonte, revisão e seções com IDs estáveis. O embedding combina cada seção nos dois idiomas com o título do documento. O PostgreSQL guarda vetores de dimensão 1024, texto, checksum e digest.

A ingestão explícita pela linha de comando valida o corpus e prepara todos os vetores antes de substituir os dados em uma única transação. Se corpus e digest já estiverem presentes, preserva o estado. A consulta valida o digest e faz busca exata pelo cosseno em um snapshot de leitura. IDs de trecho estabilizam empates.

O chat trata sinais técnicos explícitos antes do interpretador de inventário. Perguntas mistas consultam dispositivos disponíveis e limitam a recuperação aos modelos encontrados. A seleção de fontes do Qwen3 fica restrita a IDs retornados. O backend monta os trechos e suas citações. Quantidades disponíveis e VRAM por unidade vêm do SQL. Perguntas técnicas preservam a intenção de inventário usada em seguimentos.

O chat retorna evidência técnica com discriminador `search_technical_docs` e fonte `technical_corpus`. O frontend mostra detalhes em seções expansíveis. A telemetria registra tempos e IDs de trechos. A opção vem desativada. Uma falha técnica ainda permite retornar o SQL verificado em uma pergunta mista.

O corpus cobre os tópicos selecionados e uma carga por questão. Uma pergunta mista pode incluir um modelo de GPU ou VRAM mínima inclusiva. Para dizer se uma carga específica cabe, é preciso ter evidência sobre tamanho, precisão e configuração. O sistema pede esclarecimento ou informa a ausência em casos sem suporte suficiente.

## D05 dashboard e avaliação offline

O painel consulta `/api/v1/gpus/summary`, `/api/v1/gpus/devices` e agregados interativos em `/api/v1/metrics/overview`. O PostgreSQL agrega janelas de 1 a 720 horas. A resposta inclui solicitações, erros, cancelamentos, média, P95, tokens reportados e chamadas de ferramenta. A cobertura de tokens é calculada para entrada e saída.

O runner compara quatro modos com a mesma fixture. Nos modos com ferramentas, chama o serviço de chat no mesmo processo e grava os registros em artefatos offline. `/api/v1/evaluations/latest` serve o resumo empacotado validado ou retorna `not_run` quando o arquivo está ausente. [Metodologia](EVALUATION.pt-BR.md) · [Resultados medidos](BENCHMARK.pt-BR.md)
