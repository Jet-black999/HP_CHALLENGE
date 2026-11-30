# Requisitos

[Read in English](REQUIREMENTS.md)

O desafio de estágio em ML/AI da HP pede um assistente conversacional que consulte dados simulados de GPUs e use fatos da aplicação. A entrega inclui código-fonte e documentação de decisões e execução em um GitHub público. O enunciado incentiva o frontend, permite modelo local e avalia a integração do modelo. Os requisitos adicionais abaixo são escolhas do projeto.

## Inventário simulado

| Modelo | Unidades | VRAM por unidade (GB) | Disponíveis | Em uso | Em manutenção |
|---|---:|---:|---:|---:|---:|
| NVIDIA A100 | 4 | 80 | 2 | 2 | 0 |
| NVIDIA L40S | 6 | 48 | 3 | 3 | 0 |
| NVIDIA RTX 4090 | 3 | 24 | 2 | 1 | 0 |
| NVIDIA H100 | 2 | 80 | 1 | 0 | 1 |
| NVIDIA A40 | 4 | 48 | 2 | 2 | 0 |
| Total | 19 | — | 10 | 8 | 1 |

As três primeiras colunas vêm do enunciado. Os estados e identificadores são simulados. O seed gera IDs ordenados como `A100-01` e atribui primeiro os estados disponíveis, depois em uso e em manutenção. A inicialização é idempotente e preserva alterações. O reset explícito serve a desenvolvimento e avaliação. Nenhuma estimativa de liberação futura vem preenchida no inventário inicial. Quando informado, `available_from` é um horário simulado com fuso. Dispositivos em manutenção ficam fora da contagem de disponibilidade.

## Requisitos funcionais

| ID | Prioridade | Requisito e critério |
|---|---|---|
| FR01 | P0 | Listar os cinco modelos com 19 unidades no total e VRAM por dispositivo conforme o inventário. |
| FR02 | P0 | Consultar por alias, VRAM mínima inclusiva e estado, com resultados exatos do SQL. |
| FR03 | P0 | Verificar se há pelo menos a quantidade solicitada e retornar o total, a disponibilidade e a viabilidade. Distinguir modelo desconhecido de zero disponíveis. |
| FR04 | P0 | Responder em PT/EN com nova consulta para fatos do inventário. Resgatar o modelo anterior em um seguimento na mesma sessão e isolar outras sessões. |
| FR05 | P0 | Explicar a ausência de dados ou pedir esclarecimento. Sinalizar falhas de banco ou modelo. |
| FR06 | P0 | Disponibilizar código-fonte público, instruções reproduzíveis, testes e decisões documentadas. |
| FR07 | P1 | Registrar ferramentas, argumentos, durações, estado e tokens quando reportados. |
| FR08 | P1 | Ingerir notas técnicas em Markdown, gerar embeddings e recuperar trechos ordenados com fonte e ID. |
| FR09 | P1 | Combinar evidência técnica e disponibilidade SQL atual. Solicitar restrições da carga quando faltarem e sustentar afirmações de capacidade em evidências. |
| FR10 | P1 | Executar benchmark offline com resultados persistidos e exportáveis. Identificar métricas medidas e pendentes. |
| FR11 | P2 | Oferecer chat minimalista e dashboard com inventário, telemetria e resultados efetivos. |

## Regras

- Os estados da simulação são `AVAILABLE`, `IN_USE` e `MAINTENANCE`. Se faltar `available_from`, informe que a previsão é desconhecida. O estado muda somente por configuração da simulação.
- A quantidade é inteira positiva e a VRAM mínima é não negativa. O alias é exato e ignora capitalização. Filtros são combinados por interseção. O SQL resolve a quantidade disponível por dispositivo e o modelo desconhecido.
- O estado atual vem do snapshot simulado no PostgreSQL, com horário da evidência. Quando o período solicitado não estiver modelado, explique a limitação.
- Recomendações dependem do tamanho do modelo, precisão, carga e outras restrições pertinentes. O corpus dá suporte a fatos técnicos, e o SQL determina a disponibilidade.
- O chat é somente leitura, com ferramentas tipadas e autorizadas e limites de entrada e execução. A execução local dispensa credenciais de nuvem ou serviços pagos de IA.
- Alterações de estado para uma demonstração usam o seed/reset de desenvolvimento. As rotas públicas do chat e do inventário consultam os registros.

## Escopo futuro e exclusões

Reservas, contas de usuário, produção multi-inquilino, monitoramento de GPUs físicas, agendamento, múltiplos agentes, fine-tuning, Celery, Redis, Kubernetes e modelos pagos ficam fora deste projeto. O corpus atual usa busca exata e tem tamanho suficiente para dispensar um índice vetorial aproximado.
