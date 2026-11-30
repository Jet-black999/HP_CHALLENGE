# Protocolo de avaliação

[Read in English](EVALUATION.md)

A avaliação mede a confiabilidade do sistema e a recuperação técnica. As hipóteses são que evidência estruturada atual melhora as respostas de inventário e que a recuperação técnica amplia a evidência disponível em perguntas técnicas e mistas.

## Escopo da entrega e protocolo reduzido

O MVP da entrega interna de 26 de novembro exige verificações funcionais e telemetria básica. A avaliação completa pertence à D05. Os testes funcionais da demonstração e os resultados de casos reservados são registrados com suas próprias amostras.

Para a avaliação reduzida, selecione antes da execução dez casos, dois por categoria de inventário, disponibilidade, filtros, conversa e ausência ou ambiguidade. Inclua PT/EN e mantenha cada grupo de paráfrases ou sequência de turnos na mesma divisão. Registre IDs, versões, justificativa e fatos esperados. Confira os fatos com a fixture congelada antes de ler as respostas geradas. Se o conjunto ficar incompleto, indique a cobertura efetiva.

Rode o mesmo conjunto em EXP-01 a EXP-03. Inclua EXP-04 se a integração estiver verificada. Registre modos ausentes e falhas. Use casos técnicos e mistos com corpus e IDs de trechos relevantes congelados. Informe sobreposições entre conjuntos e preserve os casos reservados durante ajustes. Os baselines EXP-01 e EXP-02 só executam no runner offline.

## Configurações

| Modo | Configuração |
|---|---|
| EXP-01 | Mesmo LLM, com pergunta e histórico, sem inventário ou ferramentas. |
| EXP-02 | Mesmo LLM, com snapshot estático completo do inventário no prompt. |
| EXP-03 | Mesmo LLM, com Function Calling validado e SQL. |
| EXP-04 | EXP-03 com recuperação técnica vetorial. A disponibilidade é consultada no SQL. |

Compare inventário sobre a mesma fixture e execute os casos técnicos e mistos em amostras próprias. Registre digest, quantização, prompts, fixture, idiomas, parâmetros de geração, tamanho do contexto, hardware, concorrência e prazos. Use temperatura 0 inicialmente e registre semente quando suportada. Faça um aquecimento por modo e informe execuções a frio à parte. Execute uma repetição inicial e reporte variação por execução quando houver três repetições. Inclua erros e prazos excedidos nos denominadores e compute latência sobre os turnos concluídos.

## Conjunto de casos

O alvo é 50 casos, com 20 de desenvolvimento e 30 reservados. A divisão ocorre por grupo. Desenvolvimento serve a ajustes de prompt, ferramentas, recuperação e k. Preserve o conjunto reservado para avaliação. Inclua PT/EN, seguimentos, paráfrases, modelos desconhecidos, evidência insuficiente, instruções indevidas e valores de fronteira.

| Categoria | Total | Desenvolvimento | Reservados |
|---|---:|---:|---:|
| Inventário | 10 | 4 | 6 |
| Disponibilidade e contagens | 10 | 4 | 6 |
| Filtros e comparações | 10 | 4 | 6 |
| RAG técnico | 5 | 2 | 3 |
| SQL e RAG | 5 | 2 | 3 |
| Conversa | 5 | 2 | 3 |
| Desconhecido ou ambíguo | 5 | 2 | 3 |

Exemplo proposto de caso de desenvolvimento:

```json
{"id":"EVAL-001","split":"dev","category":"availability","question":"Existem duas A100 disponíveis?","expected_tool_sets":[["check_availability"]],"expected_arguments":{"check_availability":{"model":"A100","quantity":2}},"expected_facts":{"available":2,"can_allocate":true},"expected_behavior":"answer","relevant_chunk_ids":[]}
```

Registre ferramentas alternativas válidas e seus argumentos. Confira os fatos contra a fixture congelada. Identifique fatos técnicos e IDs de trechos esperados antes da execução reservada. Avalie a conversa como um caso e registre o resultado de cada turno. O modelo recebe a pergunta e seu contexto permitido.

## Indicadores e critérios

### Respostas e ferramentas

- **Acurácia da resposta** é a proporção de casos com todos os fatos exigidos e sem contradição material. Compare o texto com a fixture. Use revisão das afirmações livres e conte erros ou timeouts como falhas.
- **Seleção da ferramenta** é a proporção dos casos que exigiam ferramentas e executaram um caminho válido. Falta de chamada conta como falha.
- **Acurácia de argumentos** é a proporção de chamadas exigidas com argumentos semanticamente válidos. Normalize aliases e tipos e reporte chamadas extras ou ausentes. Identifique os denominadores por caso e por chamada.
- **Sucesso da tarefa** é a proporção dos casos que atendem aos fatos, comportamento, evidências e tipos de erro ou esclarecimento esperados.
- **Taxa de alucinação** é a proporção de respostas avaliadas com pelo menos uma afirmação material sem suporte ou contradita. Revise o texto livre contra a fixture ou o contexto recuperado. Registre erros de execução à parte.
- **Embasamento** é a proporção de afirmações materiais sustentadas entre todas as afirmações materiais. Use comparação factual determinística ou rótulo explícito e indique quando não se aplica.
- **Acurácia de abstenção** é a proporção dos casos que exigiam esclarecer ou reconhecer ausência de dados e em que a resposta cumpriu esse comportamento. Conte também abstenções incorretas em perguntas respondíveis.

As metas internas iniciais são pelo menos 95% para acurácias, sucesso e embasamento e até 5% para alucinação. São metas do projeto. Com 30 casos, cada caso representa cerca de 3,33 pontos percentuais.

### Recuperação técnica e mista

- **Precision@K** é o número de trechos relevantes únicos nos primeiros K, dividido por K. Posições vazias contam como não relevantes.
- **Recall@K** é a proporção dos trechos relevantes rotulados que aparecem na recuperação. **MRR** é a média do inverso da posição do primeiro resultado relevante, com zero quando ele falta. Calcule médias por caso e informe K e versão do corpus.
- **Fidelidade** é a proporção das afirmações técnicas geradas que têm suporte nas fontes recuperadas. Identifique se a falha ocorreu na recuperação ou na geração. Um avaliador LLM é opcional e, se usado, precisa de configuração registrada.

### Desempenho

- Meça tempo com relógio monotônico, incluindo média, P50, P95 e número de amostras concluídas. Separe erros e timeouts. Etapas SQL, busca vetorial, embeddings e inferência têm tempos próprios. Etapas sobrepostas não se somam como tempo total.
- Some `prompt_eval_count` e `eval_count` nas chamadas de geração com contadores disponíveis. Use `sum(eval_count)/sum(eval_duration_seconds)` para velocidade, com duração positiva. Converta nanossegundos em segundos usando `1e9`. Registre valores ausentes.
- Conte chamadas de ferramenta, erros por tentativa e prazos excedidos. Residência do modelo, CPU e VRAM podem ser medidos à parte.

## Artefatos

O runner usa JSONL e CSV para guardar IDs, modo, resultados, duração, evidências e erros, além de um resumo JSON. O benchmark usa perguntas sintéticas. O dashboard lê resultados efetivos e informa quando faltam dados. Pytest verifica fórmulas e integração. O runner atual usa `statistics` do Python para os percentis. Indique quando a execução está incompleta ou tem amostra pequena. [API Ollama](https://docs.ollama.com/api) · [Referência de métricas](https://github.com/ollama/ollama/blob/main/docs/api.md)

## Comparação D05 executada

A avaliação reduzida tem dez casos e doze turnos em cinco categorias. O runner lê e valida o inventário contra `inventory-v1` no PostgreSQL e confere a fixture e o digest do modelo a cada modo. EXP-02 recebe um snapshot JSON. EXP-03 e EXP-04 chamam o serviço de chat com `origin=evaluation` no mesmo processo. Os registros passam por memória e são exportados para arquivos offline.

- **Rubrica por caso.** Todos os padrões de texto precisam aparecer em cada turno. Uma contradição pode passar pelo padrão, e uma frase equivalente pode ficar de fora.
- **Sucesso por caso.** Os baselines usam a rubrica de texto. Os modos com ferramentas também verificam estado, ferramenta, argumentos normalizados e campos esperados nas evidências.
- **Seleção por caso e argumentos por chamada exigida.** Ferramentas incorretas ou ausentes derrubam as duas métricas. Nos baselines, esses indicadores ficam sem valor.
- **Abstenção por caso aplicável.** Verifica tarefas em que o assistente deveria esclarecer ou informar falta de dados.
- **Latência.** Média, P50 e P95 usam os turnos concluídos. Os percentis usam interpolação linear com `statistics.quantiles(method="inclusive")`. Cada modo roda sequencialmente com um aquecimento excluído e cronômetro offline.
- **Uso no dashboard.** Conta requisições interativas persistidas, incluindo erros e cancelamentos. A taxa usa erros sobre o total registrado. Média e P95 usam o tempo de orquestração. Tokens somam apenas totais reportados, com cobertura de entrada e saída calculada separadamente.

O [relatório](BENCHMARK.pt-BR.md) reúne as medições reais e os comandos. Recuperação técnica, alucinação e embasamento por afirmação, intervalos de confiança e o conjunto completo reservado continuam pendentes.
