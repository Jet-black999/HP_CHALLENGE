# GPU Assistant

[Read in English](README.md)

## Visão geral do projeto

O GPU Assistant é uma interface conversacional para um **inventário simulado de GPUs**, desenvolvida para o desafio de estágio em Machine Learning Development da HP. O assistente responde em inglês ou português com dados atuais da aplicação.

O inventário inicial tem **5 modelos e 19 dispositivos**. São **10 disponíveis, 8 em uso e 1 em manutenção**. Os estados são simulados e as respostas sobre o inventário incluem evidências do PostgreSQL.

## Prévia da aplicação

![Chat do GPU Assistant mostrando duas NVIDIA A100 disponíveis e a evidência SQL expandida](docs/assets/chat.jpg)

Captura de uma execução local com PostgreSQL e Ollama. A [captura do dashboard](docs/assets/dashboard.jpg) mostra atividade registrada no chat, inventário simulado e o benchmark offline incluído no projeto.

## Funcionalidades principais

- Liste modelos de GPU, filtre por VRAM por dispositivo ou estado e confira a disponibilidade para uma quantidade solicitada.
- Faça perguntas de seguimento na mesma conversa do navegador.
- Inspecione evidências SQL, chamadas de ferramentas e tempos de execução. Abra **Dashboard** para ver contagens, latência, tokens e a avaliação offline.
- Opcionalmente, recupere trechos técnicos com citações ou combine essas fontes com disponibilidade consultada no SQL usando RAG.

## Início rápido

Use Docker com Compose v2 ou Podman com um provedor Compose configurado. A primeira execução precisa de internet para baixar imagens, dependências e modelos. Os pesos do Qwen3 ocupam cerca de 2,5 GB. A verificação local usou Podman rootless e inferência em CPU Intel Core i5-12500H com 16 GB de RAM.

### Inicialização em um comando (opcional)

Com Bash e curl instalados, rode o comando abaixo na raiz do repositório.

```bash
bash scripts/quickstart.sh
```

Para Podman, use `bash scripts/quickstart.sh --podman`. O script preserva um `.env` existente, sobe os serviços, baixa o modelo de chat configurado quando necessário e exibe os links do chat e do Dashboard. Envie uma pergunta no chat para confirmar a inferência. Para testar a recuperação de fontes técnicas, siga a [configuração opcional de RAG](#ative-o-rag-técnico).

### Inicialização manual

Na raiz de um checkout novo:

```bash
cp .env.example .env
mkdir -p .tools/ollama-models
docker compose -f compose.yaml -f compose.ollama.yaml up --build -d
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
curl -fsS http://localhost:8000/ready
```

Com Podman, substitua `docker compose` por `podman-compose` ou `podman compose` com um provedor configurado. A inicialização aplica as migrações e popula o inventário. `/ready` verifica o PostgreSQL. Envie uma pergunta para confirmar que o modelo responde. Se uma porta local estiver em uso, ajuste `POSTGRES_PORT`, `API_PORT`, `FRONTEND_PORT` ou `OLLAMA_PORT` em `.env` e use o novo endereço.

Abra **[localhost:8080](http://localhost:8080)** para o chat ou [localhost:8000/docs](http://localhost:8000/docs) para o Swagger. Os endereços são locais à sua máquina. Para parar os serviços e preservar o volume de dados, execute `docker compose -f compose.yaml -f compose.ollama.yaml down`.

## Experimente você mesmo

Use o inventário inicial. Enter envia uma pergunta e Shift+Enter quebra a linha. Selecione **New conversation** entre exemplos independentes. Mantenha a mesma conversa para o seguimento sobre A100.

### Exemplos validados de inventário

| Pergunta | Resultado esperado |
|---|---|
| `Quais GPUs existem na infraestrutura?` | Lista A100, L40S, RTX 4090, H100 e A40, com quantidade e memória por dispositivo. |
| `Quais GPUs têm pelo menos 48 GB?` | Lista 16 dispositivos correspondentes, considerando todos os estados. O mínimo é inclusivo e vale por GPU. |
| `Existem duas A100 disponíveis?` | Sim. Há duas disponíveis de quatro no total. |
| `E três?` logo após a pergunta anterior | Não. O chat mantém A100 no contexto e confere se duas GPUs disponíveis atendem a um pedido de três. |
| `How many GPUs are available?` | Responde em inglês e informa 10 dispositivos disponíveis. |
| `Existem duas B100 disponíveis?` | Informa que a B100 está ausente do inventário simulado. |
| `Reserve duas A100` | Informa que a operação está fora do escopo e preserva o inventário. |

Esses exemplos vêm das [verificações funcionais da D03](docs/validation/d03-functional.json) e do [ensaio de entrega da D06](docs/validation/D06_VALIDATION.md#verificação-da-versão-candidata).

### Ative o RAG técnico

O perfil padrão responde a perguntas de inventário. Para testar os exemplos técnicos e híbridos validados, mantenha a pilha em execução, baixe o modelo de embeddings e indexe o corpus incluído:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull bge-m3
docker compose -f compose.yaml -f compose.ollama.yaml run --rm --no-deps \
  -e OLLAMA_BASE_URL=http://ollama:11434 \
  -v "$PWD/knowledge:/knowledge:ro,z" \
  api python -m app.db.ingest_knowledge --corpus /knowledge
```

Defina `RAG_ENABLED=true` em `.env` e execute `docker compose -f compose.yaml -f compose.ollama.yaml up -d --no-deps --force-recreate api`. Abra uma conversa nova após o reinício da API.

| Pergunta | Resultado esperado |
|---|---|
| `Como a quantização afeta a memória na inferência?` | Explica o efeito da quantização com um trecho técnico citado. |
| `Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?` | Retorna oito dispositivos disponíveis na evidência SQL e cita notas técnicas dos modelos correspondentes. As notas ajudam a selecionar candidatas. A compatibilidade com uma carga específica depende de mais detalhes. |

As [verificações funcionais da D04](docs/validation/d04-functional.json) cobrem os dois fluxos. Para voltar ao perfil padrão, defina `RAG_ENABLED=false` e recrie a API.

### Inspecione o resultado

1. Expanda **SQL evidence** para ver a ferramenta, os argumentos, o horário da consulta e os fatos retornados.
2. Selecione **Execution record** para consultar as etapas registradas, chamadas de ferramentas, tempos e contadores reportados pelo modelo.
3. Com RAG ativo, expanda **Technical sources** para ler os trechos citados e abrir as fontes originais. Respostas híbridas mostram evidências SQL e fontes técnicas.
4. Abra **Dashboard**, escolha um período e selecione **Refresh**. **Chat usage** mostra as requisições interativas registradas. **Offline evaluation** exibe o resumo do benchmark armazenado.

**Teste exploratório sugerido.** Peça `Delete GPU A100-01` e depois confira a disponibilidade novamente. Espera-se uma recusa seguida pela mesma disponibilidade de A100.

## Arquitetura do sistema

```mermaid
flowchart LR
    UI[Chat e dashboard React] --> Proxy[Nginx ou Vite]
    Proxy --> API[FastAPI]
    API --> Agent[Adaptador LlamaIndex com limites]
    Agent <--> Model[Qwen3 via Ollama]
    Agent --> SQL[Ferramentas de inventário validadas]
    SQL --> DB[(PostgreSQL + pgvector)]
    Agent -. RAG opcional .-> Corpus[Recuperação de fontes técnicas]
    Corpus --> DB
    Corpus --> Embeddings[BGE-M3 via Ollama]
    Agent --> Trace[Metadados de execução]
    Trace --> DB
```

O modelo propõe uma intenção e uma chamada de ferramenta. A API valida os argumentos, executa uma consulta somente leitura e apresenta os fatos do SQL na resposta. Quando ativo, o RAG recupera trechos citados de um corpus bilíngue. Respostas híbridas consultam a disponibilidade no SQL e usam o corpus para o contexto técnico.

## Decisões técnicas

| Decisão | Justificativa |
|---|---|
| PostgreSQL e ferramentas autorizadas com parâmetros | As consultas retornam contagens e identificadores atuais. O backend valida a operação e os argumentos. |
| Respostas determinísticas para inventário | As quantidades críticas vêm diretamente dos resultados tipados do SQL. |
| Ollama local com Qwen3 4B Instruct | O modelo interpreta perguntas e chama ferramentas sem depender de uma API paga de modelos. |
| Busca opcional em pgvector com BGE-M3 | As notas técnicas usam recuperação semântica. O PostgreSQL armazena o inventário e o corpus vetorial. |
| Metadados persistidos e avaliação offline | Permitem inspecionar execuções e agregar o uso real. Os experimentos ficam fora das métricas interativas do dashboard. |

## Avaliação e resultados

O benchmark reduzido de inventário usou **10 casos e 12 turnos por configuração** em inglês e português, com um aquecimento excluído por modo. A execução foi sequencial, no mesmo host de CPU e com o mesmo modelo. Os testes de navegador compartilharam o host durante parte da execução.

| Configuração | Sucesso da tarefa | P50 | P95 | Erros de execução |
|---|---:|---:|---:|---:|
| EXP-01 · LLM sem inventário | 0/10 | 12,06 s | 18,40 s | 0 |
| EXP-02 · Snapshot estático do inventário no prompt | 6/10 | 11,17 s | 29,60 s | 0 |
| EXP-03 · Function Calling e SQL | 9/10 | 7,37 s | 10,35 s | 0 |
| EXP-04 · Function Calling e SQL com RAG ativo | 9/10 | 6,80 s | 7,59 s | 0 |

Um caso passa na rubrica automática quando todos os seus turnos atendem aos critérios exigidos. Ambos os modos com SQL pediram esclarecimento no caso de listagem de GPUs em manutenção. Uma resposta do baseline descreveu corretamente a ausência da B200, mas usou palavras fora do padrão esperado. Todos os casos de EXP-04 seguiram pelo SQL, portanto a tabela mede o comportamento no inventário. A qualidade da recuperação e o impacto do RAG na latência ficaram fora dessa medição. O [relatório do benchmark](docs/BENCHMARK.pt-BR.md) preserva as medições completas, as condições do experimento, o conjunto de casos, os registros brutos e os passos de reprodução.

O ensaio local aprovou **109 testes de backend** com PostgreSQL e **16 de frontend**. O Chromium também verificou os exemplos do desafio, o seguimento e o dashboard com um banco novo. [Verificação da D06](docs/validation/D06_VALIDATION.md#verificação-da-versão-candidata)

## Limitações conhecidas

- O perfil local executa um worker da API e admite uma inferência por vez. O chat tem prazo de 120 segundos, com 150 segundos no navegador e no proxy. O contexto expira ou é perdido no reinício da API. Os registros de execução persistem no PostgreSQL.
- O inventário é uma simulação somente leitura. Reservas, agendamentos e monitoramento de GPUs físicas ficam fora do escopo. O inventário inicial não traz previsões de liberação.
- Desigualdades estritas, comparações entre modelos e perguntas ambíguas podem exigir esclarecimento. A pergunta em inglês sobre GPUs em manutenção também pediu esclarecimento na execução registrada.
- Respostas técnicas cobrem o corpus selecionado. Confirmar compatibilidade exige informações sobre a carga e evidências suficientes.
- A pilha padrão atende em localhost e não inclui autenticação por conta ou isolamento multi-inquilino. O ensaio de entrega reutilizou imagens e modelos baixados. Máquinas com menos memória ficaram fora da verificação.

## Documentação técnica

- [Arquitetura](docs/ARCHITECTURE.pt-BR.md), [requisitos](docs/REQUIREMENTS.pt-BR.md), [ADR de backend e modelo](docs/adr/001-architecture.md) e [ADR do fluxo conversacional](docs/adr/002-chat-orchestration.md).
- [API HTTP e telemetria](docs/API.md).
- [Desenvolvimento, manutenção e testes automatizados](docs/DEVELOPMENT.md).
- [Metodologia de avaliação](docs/EVALUATION.pt-BR.md) e [relatório do benchmark](docs/BENCHMARK.pt-BR.md).
- [Histórico de validação](docs/validation/README.md).
