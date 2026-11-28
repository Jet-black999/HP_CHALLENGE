# D04 — RAG técnico com recomendações baseadas no inventário

A entrega adiciona consultas técnicas com fontes e sugestões de candidatas entre as GPUs disponíveis. A escolha aprovada permite recomendar modelos mesmo quando a pergunta informa apenas a carga e um filtro, como o mínimo de VRAM por placa.

## Comportamento

| Pergunta | Caminho |
|---|---|
| “Existem duas A100 disponíveis?” | Fluxo existente de ferramentas e SQL. |
| “Como a quantização afeta a memória na inferência?” | Embedding, recuperação de um trecho técnico e resposta em português com fonte. |
| “Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?” | SQL filtra dispositivos disponíveis. Cada candidata aparece com um trecho aplicável ao seu modelo. |
| “Qual GPU roda meu modelo?” | Esclarece os detalhes da carga necessários para avaliar compatibilidade. |

A resposta mista usa estado, quantidade e VRAM da consulta SQL atual. As fontes técnicas sustentam apenas a justificativa e os limites da recomendação. A similaridade ordena trechos recuperados. As candidatas são apresentadas por modelo, com contagem e VRAM por unidade.

## Implementação

1. Sete notas originais em Markdown, com fontes públicas da NVIDIA, versões ou datas de consulta e trechos revisados em PT/EN. Cada seção é um trecho semântico, identificado por arquivo e título estável.
2. Migração Alembic com documentos, trechos e `vector(1024)`. A ingestão explícita valida o modelo BGE-M3 pelo digest, calcula hashes das notas e publica o corpus completo em uma única transação. Uma repetição idêntica é idempotente.
3. Recuperação exata por cosseno. Consultas técnicas aplicam o tópico e os modelos mencionados, com `RAG_TOP_K=5` por padrão. Consultas mistas recuperam o melhor trecho aplicável por modelo retornado pelo SQL, aproveitando um único embedding da pergunta. O Qwen3 seleciona apenas IDs retornados pela busca. O backend valida os IDs e usa os trechos revisados na resposta.
4. O contrato de entrada do chat permanece o mesmo. `evidence` passa a admitir a variante `search_technical_docs` com fontes, URLs, revisões e trechos. O frontend apresenta as evidências técnica e SQL separadamente e restaura o histórico anterior da aba.
5. As falhas técnicas isolam o RAG. Perguntas de inventário mantêm o fluxo existente. Perguntas mistas com SQL confirmado ainda podem apresentar esses fatos e informar a indisponibilidade das fontes técnicas.

## Aceite

- Migração real, ingestão repetível, verificação de dimensão/digest, reindexação atômica e busca estável.
- Cenários PT/EN com Ollama e PostgreSQL reais, incluindo fontes ausentes, esclarecimento, uma GPU nomeada e busca por candidatas.
- Regressão da D03 com RAG desligado, ligado e com modelo de embeddings ausente. Chat no navegador com ambas as evidências e recarga de histórico.
- Comandos, versões, latência observada e limites registrados. Corpus e configuração congelados para avaliação posterior.

O padrão do projeto é `RAG_ENABLED=false`. A ativação exige ingestão e validação no ambiente em que a aplicação será executada. Dashboard e benchmark comparativo pertencem à D05.
