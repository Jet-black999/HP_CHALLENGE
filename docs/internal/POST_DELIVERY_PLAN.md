# Plano de melhorias após a entrega

As duas melhorias partiram do [benchmark reduzido](../BENCHMARK.pt-BR.md). A revisão da entrega valida o fluxo de inventário, a instalação e a documentação. As mudanças abaixo entram em uma revisão posterior, com testes próprios.

## Filtros explícitos de estado no chat

- Reproduzir o caso `RED-FIL-02` e registrar a intenção e os argumentos validados em um teste controlado. A pergunta é “List all GPUs in maintenance”. A resolução esperada é `search_gpu_devices(status="MAINTENANCE")` e o inventário inicial retorna H100-02.
- No pré-processamento da intenção, reconhecer listagens inequívocas com um único estado explícito. Reaproveitar a extração de estado e os formatos tipados existentes. Se houver um modelo ou um mínimo inclusivo de VRAM explícito, preservar o filtro combinado. Manter a validação e o despachante somente leitura.
- Reservar o caminho direto para listagens que possam ser interpretadas por completo. Pedidos com estados em conflito, negação, disponibilidade futura, quantidade ou contexto de conversa continuam pelo fluxo atual.
- Testar o pedido de manutenção em inglês e português, listagens por estado disponível e em uso, um filtro combinado, um caso ambíguo e os exemplos da HP. Aceite com PostgreSQL e Ollama reais inclui evidência SQL de H100-02 na pergunta de regressão.

## Avaliação de respostas equivalentes

- Preservar a rubrica, os dados brutos e as notas da execução `reduced-v1`. Usar a resposta sobre B200 como exemplo de falso negativo lexical documentado.
- Adicionar uma etapa de revisão de respostas livres com um rótulo por turno, justificativa curta e referência ao fato esperado. Aceitar equivalência de sentido e rejeitar contradições. Por exemplo, “não há B200 no inventário” e “B200 não consta no inventário” descrevem a mesma ausência. A afirmação de que uma B200 cadastrada está em uso descreve um estado diferente.
- Manter a pontuação automática reproduzível e calcular a pontuação revisada a partir de rótulos explícitos. Mostrar denominadores e quantidade de turnos sem revisão. Ferramentas e argumentos continuam sendo comparados ao resultado esperado.
- Preparar casos novos e congelar respostas esperadas antes de medir a próxima revisão. Usar as perguntas conhecidas como testes de regressão e registrar os dois conjuntos de resultados, com seus respectivos IDs de versão.
