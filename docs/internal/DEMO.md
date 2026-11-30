# Demonstração do GPU Assistant — 3 a 5 minutos

[Read in English](DEMO.en.md)

A demonstração usa o inventário simulado e as consultas SQL disponíveis na configuração padrão. O dashboard acompanha a atividade. O RAG técnico pode ser ativado para demonstrar respostas com citações.

## Preparação

1. Siga o [início rápido](../../README.pt-BR.md#início-rápido) com os dois arquivos Compose. Aguarde a migração e o seed.
2. Confira `/ready` e o modelo instalado no serviço Ollama. O primeiro pedido pode demorar mais enquanto o modelo carrega.
3. Abra [localhost:8080](http://localhost:8080) e selecione **New conversation** caso haja histórico. Mantenha o [Swagger](http://localhost:8000/docs) e o README disponíveis em outras abas.
4. Se aquecer o modelo antes da apresentação, inicie uma conversa nova e informe que o modelo já estava carregado ao medir uma resposta.

```bash
curl -f http://localhost:8000/ready
curl -f http://localhost:8000/api/v1/gpus/summary
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama list
```

O resumo inicial deve mostrar 19 dispositivos, 10 disponíveis, 8 em uso e 1 em manutenção. A consulta depende do estado inicial da fixture. Use um banco vazio quando precisar reproduzir esses números.

## Roteiro

| Tempo | Ação | O que explicar |
|---|---|---|
| 0:00–0:30 | Apresente a tela e a indicação **Simulated inventory**. | Os recursos e seus estados pertencem à simulação. |
| 0:30–1:00 | Pergunte “Quais GPUs existem na infraestrutura?”. | Os cinco modelos, contagens e VRAM por placa vêm do PostgreSQL. |
| 1:00–2:00 | Na mesma conversa, pergunte “Existem duas A100 disponíveis?” e “E três?”. | O chat mantém o modelo e consulta SQL a cada turno. As respostas são sim e não, com 2 disponíveis de 4. |
| 2:00–2:45 | Em nova conversa, use **Filter by memory** e pergunte “Existem duas B100 disponíveis?”. | São 16 placas com pelo menos 48 GB por dispositivo. A B100 está ausente do inventário. |
| 2:45–3:30 | Abra **SQL evidence** e **Execution record** em uma resposta factual. | Mostre filtros, horário, origem e metadados da execução. |
| 3:30–4:15 | Abra **Dashboard** e clique em **Refresh**. | Mostre contagens recentes, latência, ferramentas e o benchmark reduzido em **Offline evaluation**. |
| 4:15–5:00 | Explique as decisões e o escopo. | O modelo propõe uma ferramenta, a API verifica argumentos e o SQL produz os fatos. Se o RAG estiver ativo, mostre **Technical sources** em uma pergunta sobre quantização. |

Aguarde **Running query** se a inferência estiver em andamento. Se uma dependência falhar, restaure o serviço e use **Retry request**. Para demonstrar uma operação fora do escopo, pergunte “Reserve duas A100”.

## Checklist da apresentação

| Requisito | Verificação |
|---|---|
| FR01 | Cinco modelos e 19 GPUs com as especificações da fixture. |
| FR02 | VRAM inclusiva por placa e aliases. O pedido explícito de listar GPUs em manutenção em inglês pede esclarecimento no benchmark atual. |
| FR03 | A100 tem 2 disponíveis de 4. O pedido de três falha. |
| FR04 | Perguntas em PT e EN e seguimento na mesma sessão. |
| FR05 | Modelo desconhecido, ambiguidade e dependência indisponível produzem estados explícitos. |
| FR06 | Código, decisões e instruções reproduzíveis no GitHub público após a publicação. |
| FR07 | Metadados da execução com contadores de tokens quando reportados. |
| FR11 | Chat, histórico, evidências, navegação e dashboard com atividade registrada. |

## Perguntas técnicas

- **Por que SQL?** Os estados e contagens do inventário vêm de dados estruturados consultados naquele turno.
- **Onde está o modelo?** Ele interpreta as perguntas e faz Function Calling pelo adaptador LlamaIndex/Ollama. O backend valida as propostas e renderiza as quantidades do SQL.
- **Qual é o papel do RAG?** A extensão D04 usa notas bilíngues com fontes públicas e recuperação pelo pgvector. Perguntas mistas combinam texto técnico com disponibilidade atual do SQL.
- **O que ocorre no reinício?** O contexto da API fica em memória. Os metadados do PostgreSQL persistem e o chat precisa de uma sessão nova.
- **O que foi medido?** Os testes funcionais validam os fluxos executados. O benchmark cobre 10 casos de inventário em quatro modos com uma rubrica fixa. O [relatório](../BENCHMARK.pt-BR.md) descreve a amostra e as limitações.
