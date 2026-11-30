# Benchmark reduzido de inventário

[Read in English](BENCHMARK.md)

A execução terminou em 29 de novembro de 2026 às 23h25 no horário de São Paulo. Cada configuração recebeu os mesmos 10 casos e 12 turnos em português e inglês, com um aquecimento excluído. Os artefatos mostram perguntas, critérios, respostas observadas e medições. [Dataset](../evaluation/reduced-v1.json) · [JSONL](../evaluation/results/reduced-v1/turns.jsonl) · [CSV](../evaluation/results/reduced-v1/turns.csv) · [Resumo](../backend/app/data/evaluation_summary.json)

| Configuração | Rubrica de texto | Sucesso da tarefa | Seleção de ferramenta | Argumentos | Abstenção | P50 | P95 | Erros |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EXP-01 · LLM sem inventário | 0/10 | 0/10 | — | — | 0/2 | 12,06 s | 18,40 s | 0 |
| EXP-02 · Snapshot SQL no prompt | 6/10 | 6/10 | — | — | 1/2 | 11,17 s | 29,60 s | 0 |
| EXP-03 · Function Calling e SQL | 9/10 | 9/10 | 9/10 | 11/12 | 2/2 | 7,37 s | 10,35 s | 0 |
| EXP-04 · Function Calling, SQL e RAG ativo | 9/10 | 9/10 | 9/10 | 11/12 | 2/2 | 6,80 s | 7,59 s | 0 |

A rubrica usa padrões definidos antes da execução para o texto final. Os modos com ferramentas também verificam estado, ferramenta, argumentos normalizados e campos esperados na evidência SQL. Uma conversa passa quando todos os seus turnos passam. Os percentis usam 12 turnos concluídos por modo. [Metodologia](EVALUATION.pt-BR.md)

## Observações

- Os modos com SQL passaram nos mesmos nove casos. Em “List all GPUs in maintenance”, ambos pediram esclarecimento antes de executar a ferramenta. O inventário tinha uma correspondência, `H100-02`.
- O snapshot estático produziu totais contraditórios. Também descreveu corretamente a ausência de B200 usando uma frase fora do padrão automático. A pontuação original foi preservada.
- Os casos de inventário em EXP-04 seguiram pelo SQL. A recuperação técnica, a alucinação e o embasamento por afirmação e os 30 casos reservados ainda não foram medidos. O conjunto usado foi congelado antes da execução e aguarda revisão independente.
- A execução foi sequencial em uma instância Ollama dedicada, em CPU Intel Core i5-12500H com cerca de 16 GB de RAM. Os testes de navegador compartilharam o host durante parte do experimento. As latências descrevem as condições dessa execução.

## Reprodução

Use o inventário inicial `inventory-v1` e o modelo `qwen3:4b-instruct-2507-q4_K_M`. A execução usou Python 3.12.16, Ollama 0.40.18, adaptador LlamaIndex Ollama 0.12.0, temperatura 0, contexto de 4.096 tokens, limite de 256 tokens de saída por chamada e prazo de 120 segundos. O resumo tem os digests completos. Inicie PostgreSQL e Ollama conforme o [README](../README.pt-BR.md). Na raiz do projeto, com as dependências instaladas:

```bash
cd backend
uv run --frozen python -m scripts.run_evaluation \
  --output-dir ../.tools/evaluation-reduced-new
```

Ajuste `DATABASE_URL` e `OLLAMA_BASE_URL` quando necessário. A execução registrada usou a porta `11435` para o Ollama. Escolha um diretório de saída novo por execução. O runner grava `turns.jsonl`, `turns.csv` e `summary.json`. As consultas ao inventário são somente leitura, e o runner guarda os registros fora da telemetria interativa. Para exibir outra execução verificada, preserve seus artefatos e copie o resumo para `backend/app/data/evaluation_summary.json`. Em contêiner, reconstrua a imagem da API.

## Verificação do dashboard

Pytest aprovou 109 testes com PostgreSQL dedicado. Vitest aprovou 16 testes. Build, Ruff e Prettier passaram. Chromium aprovou os 14 cenários de chat e RAG existentes. O cenário do dashboard passou após ajustar o seletor de teste que também encontrava o link inicial.

O cenário do dashboard enviou uma pergunta real e verificou o aumento da contagem persistida. Também conferiu mudanças de período, atualização, detalhes de dispositivos, resultados experimentais, acessibilidade automatizada em 375 px e retorno à conversa. O resumo foi lido por HTTP enquanto o chat usava Ollama local.
