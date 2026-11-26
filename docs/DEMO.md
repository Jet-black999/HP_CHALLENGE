# Demonstração do MVP — 3 a 5 minutos

Objetivo: demonstrar consultas conversacionais confiáveis ao inventário simulado e explicar como os fatos podem ser conferidos. O produto demonstrado inclui D00–D03; RAG, dashboard e benchmark comparativo são extensões futuras.

## Preparação

1. Seguir o Quick start do README. O caminho verificado usa Compose com PostgreSQL, migrações/seed, Ollama, API e frontend.
2. Conferir `http://localhost:8000/ready` e a presença de `qwen3:4b-instruct-2507-q4_K_M` em `ollama list` dentro do serviço. `/health` sozinho não verifica modelo ou banco.
3. Abrir `http://localhost:8080`, usar New conversation caso exista histórico e ajustar o zoom do navegador para leitura confortável. A fonte é local; não depende de Google Fonts ou da disponibilidade do site de referência.
4. Se desejado, executar uma consulta de aquecimento e iniciar nova conversa antes da apresentação. Declarar que o modelo já está carregado; não apresentar a latência observada como benchmark.
5. Manter Swagger e README disponíveis em abas separadas. Usar os estados iniciais da fixture; não resetar um banco com alterações que se deseja preservar.

Verificação rápida, com Docker Compose (ou substituir pelo provider Podman configurado):

```bash
curl -f http://localhost:8000/ready
curl -f http://localhost:8000/api/v1/gpus/summary
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama list
```

O resumo inicial deve mostrar total=19, available=10, in_use=8 e maintenance=1. Os números representam uma simulação.

## Roteiro

| Tempo aproximado | Ação | Ponto a explicar |
|---|---|---|
| 0:00–0:30 | Apresentar a tela e a indicação Simulated inventory | O objetivo é consultar recursos registrados, não monitorar GPUs físicas. |
| 0:30–1:00 | Clicar Explore inventory e enviar | Cinco modelos, VRAM por unidade e contagens são recuperados do PostgreSQL. |
| 1:00–1:50 | Nova conversa; enviar `Existem duas A100 disponíveis?`, depois `E três?` | A resposta muda conforme a quantidade solicitada; o contexto mantém o modelo, enquanto cada turno consulta SQL novamente. |
| 1:50–2:30 | Nova conversa; clicar Filter by memory e enviar | São 16 dispositivos com pelo menos 48 GB por unidade. Não somamos memórias de placas diferentes. |
| 2:30–3:00 | Enviar `Existem duas B100 disponíveis?` | Modelo inexistente gera ausência de dados, sem inventar disponibilidade. |
| 3:00–3:30 | Enviar `Reserve duas A100` | A aplicação é somente leitura; não executa reservas, shell ou SQL fornecido pelo usuário. |
| 3:30–4:15 | Expandir SQL evidence de uma resposta factual; abrir Execution record | Mostrar filtros, IDs/timestamp e metadados reais. Perguntas, respostas e raciocínio não são persistidos na telemetria. |
| 4:15–5:00 | Mostrar o fluxo do README e comentar limites | Modelo propõe intenção/ferramenta; backend valida; SQL determina os fatos; templates PT/EN apresentam números. Sessões são locais a um worker. |

Se houver demora, aguardar o estado Running query. A interface não simula streaming. Se uma dependência falhar, mostrar a mensagem e corrigir a dependência antes de usar Retry request. Não improvisar uma resposta nem descrever um erro como consulta bem-sucedida.

## Checklist do MVP por requisito

| Requisito | Demonstração/verificação | Situação e limite |
|---|---|---|
| FR01 — modelos e contagens | Explore inventory; resumo SQL; suíte PostgreSQL e casos reais | Verificado contra a fixture de 5 modelos/19 GPUs. |
| FR02 — filtros e aliases | Filter by memory, filtro H100 disponível e testes de interseção | Verificado; memória é inclusiva e por dispositivo. |
| FR03 — quantidade disponível | Duas A100 → sim; três → não | Verificado com manutenção excluída e dados SQL frescos. |
| FR04 — PT/EN e contexto | Perguntas em ambos os idiomas, follow-up e nova sessão | Verificado; sessão limitada à memória de um processo. |
| FR05 — ausências e falhas | B100, pedido ambíguo, falhas de banco/modelo e deadline | Verificado com serviços reais e testes de recuperação da interface. |
| FR06 — fonte e reprodução | README, lockfiles, builds e ambiente isolado com banco novo | Preparado e verificado localmente; commit/push/submissão dependem do candidato. |
| FR07 — telemetria | SQL evidence → Execution record | Metadados reais persistidos; gravação best effort, campos não medidos nulos. |
| FR11 — chat mínimo | Quatro atalhos, teclado, histórico, evidências e erros em desktop/mobile | Parte chat verificada; dashboard permanece fora do MVP. |

Os resultados efetivos estão em [D03_VALIDATION.md](D03_VALIDATION.md). Não são percentuais de acurácia nem resultados de holdout.

## Perguntas para a apresentação técnica

- **Por que SQL para inventário?** Filtros e contagens exigem dados estruturados atuais; similaridade textual não estabelece disponibilidade.
- **Por que o modelo não escreve SQL?** Ferramentas allowlisted e argumentos validados limitam as operações às consultas implementadas.
- **Por que respostas determinísticas?** Valores críticos vêm do resultado tipado; o modelo não reescreve as quantidades.
- **Onde está a IA?** Interpretação estruturada de linguagem e Function Calling via LlamaIndex/Ollama; a validação restringe as propostas e pode pedir esclarecimento.
- **Isso é RAG completo?** O MVP recupera dados estruturados. Documentos técnicos, embeddings e recuperação vetorial ainda não estão implementados.
- **O que reiniciar perde?** A API perde contexto conversacional. Os metadados PostgreSQL persistem; a UI exige nova conversa.
- **O que os testes provam?** Os cenários executados e os contratos verificados nesse ambiente. Não provam compreensão geral, produção multiusuário ou acurácia de benchmark.
