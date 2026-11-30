# D02 — chat utilizável e telemetria básica

Autorizada pelo candidato em 25/11/2026, após D00/D01 e envio dessas entregas ao GitHub. Escopo: tela React/TypeScript integrada ao contrato existente, evidências SQL inspecionáveis e persistência de metadados. RAG, dashboard, agregações de métricas e runner comparativo ficam nas próximas entregas.

## Decisões de execução

- Preservar `POST /api/v1/chat`: nenhum modo baseline ou campo público de origem.
- Guardar sessão e até dez pares de mensagens em `sessionStorage`; recarregar a mesma aba restaura o histórico. Uma requisição pendente vira interrompida, sem reenvio automático. Fechar a aba encerra o armazenamento local, sujeito à restauração de abas do navegador.
- Histórico do backend continua em memória, com limites da D01. Reinício/expiração requer nova conversa explícita.
- Telemetria best effort em transação separada: falha de gravação produz log sanitizado com `run_id`, sem substituir a resposta ou erro do chat.
- Persistir origem, estado, tempos, ferramenta executada, argumentos validados, identificadores de dispositivos e contadores do Ollama. Não persistir perguntas, respostas, contexto ou conteúdo bruto do provedor.
- Contadores ausentes permanecem `null`; nenhuma chamada ao modelo corresponde a zero tokens conhecidos. Somar apenas contadores completos. Tempos monotônicos de orquestração excluem persistência e transporte HTTP.
- Migração `0002_telemetry` adiciona `chat_runs`, `tool_calls` e `llm_calls`, preservando inventário. Inspeção por `GET /api/v1/telemetry/runs/{run_id}`. Origem `evaluation` apenas para chamada interna futura.
- UI Matrix Minimalist em inglês; respostas em português/inglês. Entrada limitada a 2000 caracteres; Enter envia, Shift+Enter quebra linha. Evidências recolhidas inicialmente, opção JSON e link ao registro real.
- Erros 409 de sessão encerrada exigem nova conversa; 429 respeita `Retry-After`; 503/504 e interrupções permitem tentativa manual. Nenhum retry automático. Prazo do navegador e proxy: 150 segundos; backend: 120 segundos.
- Vite local em 5173 com proxy para API8000; Compose com frontend estático Nginx em localhost8080 e proxy para API. Banco e Ollama não recebem chamadas do navegador.

## Sequência e critérios

1. Criar migração e schemas, instrumentar modelo/ferramentas e isolar o writer das leituras de inventário.
2. Verificar sucesso, falhas, cancelamento, rejeições, contadores incompletos, origem e persistência no PostgreSQL de teste. Injetar sink nulo explicitamente nos testes anteriores.
3. Implementar chat, restauração na aba, erros, evidências e estilo responsivo. Verificar comportamento com testes de componentes e build TypeScript/Vite.
4. Construir imagens com dependências verificadas/fixadas, aplicar migração sem alterar inventário e testar conversa real pelo navegador em desktop e 375px.
5. Verificar registro persistente após reinício da API; atualizar guia, arquitetura, README e relatório com resultados efetivos.

Aceite final e comandos: [D02_VALIDATION.md](../validation/D02_VALIDATION.md). Entrega termina para revisão do candidato; D03 depende de autorização.
