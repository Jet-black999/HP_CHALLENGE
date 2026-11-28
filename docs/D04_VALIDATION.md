# D04 — validação da extensão técnica

Validação em 28/11/2026, no ambiente local isolado PostgreSQL 16 com pgvector e Ollama 0.40.18 em CPU. O modelo de conversa foi o Qwen3 4B Instruct quantizado já validado na D03. Para embeddings, BGE-M3 produziu vetores de 1024 dimensões com o digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`.

## Resultado

| Verificação | Resultado |
|---|---|
| Backend com PostgreSQL real | 101 testes passaram |
| Frontend | 16 testes passaram, build e formatação aprovados |
| Casos reais de desenvolvimento | 10 passaram, incluindo perguntas técnicas em PT/EN e dois modos de recomendar candidatas |
| Inventário com RAG desligado, ligado e BGE-M3 ausente | 11 casos passaram em cada configuração, sempre com evidências SQL |
| Falha isolada do BGE-M3 | A pergunta puramente técnica informou indisponibilidade. A pergunta mista manteve os fatos confirmados por SQL. |
| Navegador | Consulta SQL e mista em sequência. As duas evidências ficaram acessíveis e o histórico foi restaurado após recarregar a aba. |

O resumo dos resultados está em [d04-functional.json](validation/d04-functional.json). O [manifesto do corpus](validation/d04-corpus.json) congela os IDs dos trechos, hashes, versões das fontes, digest e configuração da busca para a D05.

## Banco e ingestão

A migração `0003_technical_corpus` criou as tabelas da extensão no banco isolado. A leitura do tipo `vector` pelo Alembic agora conserva a dimensão da coluna. Após o ajuste, `alembic check` concluiu sem operações pendentes.

A primeira ingestão gravou sete documentos e oito trechos. A segunda execução retornou `changed: False`, com os mesmos totais e digest. O teste de integração verificou corpus vazio, dimensão, ranking e desempate estável, top-k, filtro por modelo, rejeição de um digest diferente, reindexação e preservação do índice anterior quando um embedding falha.

## Reprodução

Com serviços locais e modelos instalados, a partir da raiz do projeto:

```bash
uv run --project backend alembic -c backend/alembic.ini upgrade head
uv run --project backend alembic -c backend/alembic.ini check
uv run --project backend python -m app.db.ingest_knowledge --corpus knowledge
uv run --project backend python -m app.db.ingest_knowledge --corpus knowledge
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run format:check
```

Na validação, os comandos Python foram executados com os equivalentes em `backend/.venv/bin/`. A suíte de backend usou `TEST_DATABASE_URL` apontando para um banco separado cujo nome termina em `_test`, conforme README.

Para a regressão de inventário, iniciar a API uma vez com `RAG_ENABLED=false`, outra com `RAG_ENABLED=true` e repetir com RAG ligado e `EMBEDDING_MODEL` apontando para um nome inexistente local:

```bash
uv run --project backend python backend/scripts/smoke_chat.py --base-url http://127.0.0.1:8000
```

Com RAG ligado e BGE-M3 disponível, executar os casos reais de desenvolvimento. O teste de navegador requer frontend iniciado com proxy para a API e um navegador Playwright instalado:

```bash
uv run --project backend python backend/scripts/smoke_rag.py --base-url http://127.0.0.1:8000 \
  --ollama-url http://127.0.0.1:11434
cd frontend
RAG_TEST=1 CHAT_BASE_URL=http://127.0.0.1:5173 npm run test:e2e -- rag.spec.ts
```

O comando abaixo confirma a falha técnica e a resposta parcial com fatos de SQL. Para reproduzir, executar contra a API com RAG habilitado e nome de embedding inexistente, mantendo o Qwen3 de conversa disponível:

```bash
uv run --project backend python backend/scripts/smoke_rag.py --base-url http://127.0.0.1:8000 \
  --embedding-unavailable --case quantization_pt --case candidates_pt
```

Use as instruções de ativação do README para configurar seu ambiente. O banco e o Ollama da verificação foram isolados dos serviços usados na demo D03.

## Latência e memória observadas

| Consulta de desenvolvimento | Estado dos modelos no início | Tempo de resposta |
|---|---|---:|
| Quantização e memória na inferência | Nenhum modelo residente no Ollama | 8,339 s |
| Candidatas disponíveis com pelo menos 48 GB | Qwen3 e BGE-M3 residentes | 19,985 s |
| Repetição da mesma pergunta mista | Qwen3 e BGE-M3 residentes | 6,461 s |

O contêiner do Ollama usava 119,6 MB na amostra após descarregar os modelos e 4,825 GB na amostra ao fim do roteiro com ambos residentes. Esses valores são amostras pontuais do contêiner, incluindo uso atribuído pelo runtime. A latência foi medida pela chamada HTTP ao backend no mesmo computador e variou mesmo com os modelos carregados. O desempenho em VPS, o pico de memória sob carga e os benchmarks comparativos ficam para verificações específicas.

O RAG permanece desativado por padrão. A cobertura técnica fica limitada aos tópicos e modelos do corpus. Filtros ambíguos pedem esclarecimento e a aplicação evita prometer a execução de uma configuração de IA específica sem evidência.
