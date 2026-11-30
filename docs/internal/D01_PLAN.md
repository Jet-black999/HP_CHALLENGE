# D01 — plano de implementação do backend conversacional

Status: **implementado e verificado em 25/11/2026**. Resultados em [D01_VALIDATION.md](../validation/D01_VALIDATION.md). Histórico em [D01_RESUME.md](D01_RESUME.md). Preparado em 25/11/2026, após o candidato informar que conseguiu testar a D00. Prazo da D01: 25/11; MVP integrado: 26/11, conforme [plano de entregas](IMPLEMENTATION_PLAN.md). Datas não substituem os critérios de aceite.

## Objetivo e entrega demonstrável

Adicionar `POST /api/v1/chat` para consultar o inventário em português e inglês, usando Qwen3/Ollama, integração LlamaIndex e ferramentas SQL tipadas. O candidato poderá testar conversas pelo Swagger ou curl, incluindo uma pergunta de continuidade na mesma sessão.

Reutilizar `InventoryService`, `InventoryRepository`, schemas, engine e fixture da D00. A D01 inclui contexto em memória e IDs de execução; persistência de conversas/telemetria, frontend e RAG seguem suas entregas próprias. Uma resposta sobre o inventário exige consulta nova nesta execução, inclusive quando a pergunta depende de contexto anterior.

## 1. Decisão de orquestração

Usar um único fluxo limitado com LlamaIndex, conforme a alternativa de workflow já prevista em ARCHITECTURE.md. O fluxo terá extração tipada de intenção, seleção real de ferramenta pelo modelo, validação da proposta, execução autorizada e renderização determinística. Isso explicita os pontos de controle necessários antes da consulta.

A extração e o Function Calling usam o mesmo modelo configurável. A intenção extraída pelo LLM é uma hipótese validada, não uma interpretação infalível. Comparar intenção e ferramenta detecta inconsistências internas; também precisamos confrontar campos com a mensagem original e o contexto validado, testar exemplos reais e esclarecer quando houver dúvida. Não prometer eliminação completa de erros semânticos.

O smoke test da D00 validou uma seleção real de ferramenta; ele não verificou este fluxo completo. Usar as versões já registradas no lockfile como ponto de partida e investigar a API instalada durante a implementação. A escolha pelo workflow não adiciona um segundo agente nem troca o framework.

```mermaid
flowchart TD
    HTTP[POST chat] --> Input[Validar entrada e sessão]
    Input --> Intent[Extrair intenção tipada com LlamaIndex e Qwen3]
    Intent --> Guard[Conferir campos explícitos e contexto]
    Guard -->|ambíguo ou fora do escopo| Clarify[Resposta curta PT ou EN]
    Guard -->|consulta suportada| Select[Function Calling propõe ferramenta e argumentos]
    Select --> Validate[Validar allowlist, tipos e correspondência]
    Validate -->|correto| Tools[Ferramenta e InventoryService]
    Validate -->|inconsistente| Repair[Uma correção limitada ou esclarecimento]
    Tools --> SQL[(PostgreSQL somente leitura)]
    SQL --> Evidence[Resultado tipado e timestamp]
    Evidence --> Render[Template determinístico PT ou EN]
    Render --> Response[Resposta, sessão, execução e evidências]
```

Não solicitar uma nova geração livre para reescrever os fatos finais. As consultas e seus resultados vêm das ferramentas; quantidades, nomes, estados, memória e viabilidade entram nos templates a partir dos resultados validados.

## 2. Contrato HTTP proposto

Entrada:

```json
{
  "message": "Existem duas A100 disponíveis?",
  "session_id": null
}
```

- `message`: texto obrigatório, após remoção de espaços externos com 1–2000 caracteres.
- `session_id`: UUID opcional; ausência cria uma sessão com UUID gerado pelo servidor.
- Campos extras rejeitados para evitar parâmetros silenciosamente ignorados.
- Idioma inicial inferido da mensagem; mensagem curta ambígua herda o idioma da sessão, com português como padrão na primeira interação.

Resposta de sucesso HTTP 200, exemplo ilustrativo (não resultado executado):

```json
{
  "answer": "Sim. Há 2 GPUs NVIDIA A100 disponíveis no inventário simulado.",
  "session_id": "721534d1-50bf-46e5-b3a9-0a8b7f9eb281",
  "run_id": "2b1af509-eb49-4df8-8a96-2ca0d8798ad1",
  "status": "answered",
  "evidence": [
    {
      "tool_name": "check_availability",
      "arguments": {"model": "NVIDIA A100", "quantity": 2},
      "status": "success",
      "source": "simulated_inventory_sql",
      "data": {
        "simulated": true,
        "queried_at": "2026-11-25T12:00:00Z",
        "quantity": 2,
        "model": "NVIDIA A100",
        "min_memory_gb": null,
        "total": 4,
        "available": 2,
        "can_allocate": true,
        "eligible_identifiers": ["A100-01", "A100-02"]
      }
    }
  ]
}
```

`data` será uma união tipada dos resultados já existentes, discriminada pela ferramenta. Para modelo inexistente, evidência de consulta com `status=unknown_model`, argumentos e horário, sem dados numéricos inventados. Somente ferramentas efetivamente executadas produzem evidência SQL. Esclarecimentos sem consulta usam lista vazia.

Estados de resposta: `answered`, `needs_clarification`, `no_data`, `unsupported`. Modelo desconhecido no chat é uma resposta conversacional `no_data` com HTTP 200; os endpoints de inventário da D00 conservam seu 404. Zero GPUs livres de um modelo existente é `answered`, com a disponibilidade zero.

Falhas HTTP preservam o envelope atual `{error: {code, message, request_id}}`; poderão incluir `session_id` e `run_id` no nível externo quando já tiverem sido criados. `run_id` identifica uma tentativa em memória na D01; não representa uma linha persistida ou métricas já implementadas.

| HTTP | Condição |
|---|---|
| 422 | Mensagem/UUID inválido ou campos extras |
| 409 | Sessão desconhecida/expirada, ou outra requisição ativa na mesma sessão; códigos distintos |
| 429 | Limite global de inferência ou capacidade de sessões atingido; incluir Retry-After |
| 503 | Ollama/modelo/banco indisponível |
| 504 | Prazo total da interação excedido |
| 500 | Falha inesperada com mensagem sanitizada |

Uma chamada de ferramenta malformada gerada pelo modelo não é erro 422 do usuário: tentar a correção limitada; se ainda não houver interpretação confiável, esclarecer sem afirmar fatos. Falha de protocolo/integração que impeça qualquer interpretação deve ser identificada como erro do provedor, não atribuída ao usuário.

## 3. Intenção e ferramentas

Contrato interno `ChatIntent`: operação (`list_models`, `summary`, `search`, `availability`, `clarify`, `unsupported`), idioma (`pt`, `en`), modelo opcional, quantidade opcional, memória mínima opcional, estado opcional e motivo de esclarecimento quando necessário. Cada campo herdado deve identificar sua origem no contexto da sessão.

| Intenção | Ferramenta | Serviço reutilizado |
|---|---|---|
| Listar modelos/especificações | `list_gpu_models()` | `list_models()` |
| Resumo do inventário/contagem por estado | `get_inventory_summary()` | `summary()` |
| Encontrar dispositivos por filtros | `search_gpu_devices(model?, min_memory_gb?, status?)` | `search()` |
| Verificar quantidade livre | `check_availability(quantity, model?, min_memory_gb?)` | `check_availability()` |

Regras de validação:

- Usar allowlist fechada de quatro ferramentas, argumentos Pydantic estritos e rejeição de campos extras.
- Validar a proposta antes da execução: operação, modelo, quantidade, memória e estado devem satisfazer a intenção confirmada; diferenças que alterem a pergunta exigem correção ou esclarecimento.
- Conferir menções explícitas na pergunta com regras conservadoras para os padrões suportados (aliases do inventário, números, memória e estados PT/EN). Caso uma expressão não possa ser reconciliada com segurança, esclarecer. Evitar construir um parser geral de linguagem natural.
- Quantidade numérica explícita não pode ser trocada por outra. Modelo explícito prevalece sobre o contexto; menção desconhecida nunca vira filtro ausente.
- “Tem A100 disponível?” pode usar quantidade mínima 1. “Quais GPUs estão disponíveis?” usa busca por estado e não inventa quantidade solicitada.
- Limites “mais de”, “menos de”, faixas e condições não suportadas pelo filtro mínimo inclusivo precisam ser interpretados explicitamente ou esclarecidos; não convertê-los silenciosamente em `>=`.
- Na primeira versão, responder consultas simples e continuidades suportadas. Comparações compostas sem caminho validado devem pedir uma consulta mais específica; não prometer suporte geral.
- Não executar SQL, shell, URLs ou nomes de ferramentas enviados livremente pelo usuário ou gerados fora da allowlist.
- Para pergunta sobre liberação futura sem dados, informar que não há previsão registrada. Recomendações técnicas que dependem de documentação aguardam o RAG.

Definir descrições das ferramentas e prompt versionado no código. O prompt orienta idioma, consulta obrigatória, respeito ao contexto, limites de escopo e dados como evidência; a autorização real fica no código do dispatcher.

## 4. Contexto de sessão

Configuração inicial implementada:

| Configuração | Valor inicial |
|---|---:|
| `CHAT_MAX_MESSAGE_CHARS` | 2000 |
| `CHAT_HISTORY_MAX_TURNS` | 10 pares usuário/resposta |
| `CHAT_HISTORY_MAX_CHARS` | 8000 caracteres no total |
| `CHAT_SESSION_TTL_SECONDS` | 1800 de inatividade |
| `CHAT_MAX_SESSIONS` | 100 |
| `CHAT_MAX_MODEL_CALLS` | 3 por interação |
| `MAX_TOOL_CALLS` | 6 por interação, já previsto |
| `CHAT_TIMEOUT_SECONDS` | 120 totais, já previsto |
| Concorrência de inferência | 1, sem fila longa |

Manter um store em memória pertencente à aplicação, com limite de tamanho, expiração e exclusão mútua por sessão. A implementação inicial usa um processo/worker; múltiplos workers não compartilham esse estado. O UUID permite continuar uma conversa local, sem constituir autenticação de usuário.

Guardar histórico limitado e contexto estruturado confirmado (modelo/filtros relevantes e idioma). Resultados antigos podem aparecer na conversa, mas não autorizam respostas sobre disponibilidade atual. Aplicar ambos os limites de histórico e reservar espaço no contexto do modelo para prompt, ferramentas e saída; medir truncamento no contexto inicial de 4096 tokens.

Exemplo: “Existem duas A100 disponíveis?” → consulta A100; “E três?” → herda modelo A100 e consulta novamente com quantidade 3. Na sessão nova, “E três?” pede contexto. Após falha/cancelamento, não gravar a interação como concluída nem substituir o último contexto confirmado. Sessão desconhecida/expirada solicita ao cliente reiniciar sem `session_id`.

## 5. Recursos, timeouts e banco

Normalmente duas chamadas ao modelo: extrair intenção e selecionar ferramenta. Permitir uma chamada corretiva no máximo; contabilizar todas contra `CHAT_MAX_MODEL_CALLS`. Não criar loops livres. O teto de seis ferramentas continua sendo máximo, não meta de uso; perguntas simples normalmente usam uma.

Desabilitar thinking inicialmente, temperatura 0 e modelo configurável. O custo de duas chamadas em CPU e a retenção temporária do modelo precisam ser medidos durante a implementação. Preferir uma retenção curta configurável durante conversas em vez de impor descarregamento a cada chamada como no smoke test; validar consumo observado.

O timeout cobre a interação inteira, incluindo espera por locks e preparação. Sem capacidade imediata de inferência, retornar 429. Cancelar/fechar a chamada de rede ao exceder prazo e liberar locks em `finally`; não iniciar etapas adicionais após o prazo. Não afirmar que cancelar o cliente garante que o servidor Ollama já interrompeu toda computação: verificar esse comportamento no ambiente.

Abrir a sessão SQL somente durante a ferramenta, em modo somente leitura, e fechá-la ao concluir. Não manter transação/conexão aberta enquanto o modelo gera a interpretação. Trabalho SQL síncrono deve ser isolado do event loop; nunca compartilhar a mesma `Session` entre threads ou chamadas paralelas. Cada execução registra seu timestamp de evidência; múltiplas ferramentas não implicam um snapshot global entre transações diferentes.

## 6. Arquivos previstos

| Arquivo | Responsabilidade planejada |
|---|---|
| `backend/app/schemas/chat.py` | Entrada, resposta, intenção e evidências tipadas |
| `backend/app/agent/prompts.py` | Prompt e descrições/versionamento de comportamento |
| `backend/app/agent/tools.py` | Quatro wrappers tipados, dispatcher e acesso limitado ao serviço |
| `backend/app/agent/workflow.py` | Integração LlamaIndex/Ollama e orquestração limitada |
| `backend/app/agent/validation.py` | Correspondência entre mensagem/contexto, intenção e chamada |
| `backend/app/agent/rendering.py` | Templates PT/EN baseados nos resultados validados |
| `backend/app/services/chat.py` | Caso de uso de chat, deadline e coordenação da sessão |
| `backend/app/services/sessions.py` | Store em memória, TTL, limites e locks |
| `backend/app/api/chat.py` | Rota POST e dependência do serviço de chat |
| `backend/app/main.py` | Registrar rota, CORS POST e ciclo de vida do serviço/cliente |
| `backend/app/core/config.py` | Novos limites e parâmetros de inferência |
| `backend/app/core/errors.py` | Erros tipados de sessão, limite, provedor e timeout |
| `backend/pyproject.toml`, `uv.lock`, `requirements.txt` | Promover dependências LlamaIndex/Ollama necessárias para execução e regenerar lock/export |
| `compose.yaml`, `.env.example` | Configuração de chat e acesso ao Ollama no host |
| `backend/tests/test_chat*.py` | Testes de contratos, workflow, sessões e integração |
| `backend/scripts/smoke_chat.py` | Cenários reais opt-in contra o endpoint, com sessões isoladas |
| `docs/validation/D01_VALIDATION.md` | Comandos, resultados efetivos, falhas e limitações |

Criar `__init__.py` onde necessário. A divisão pode ser reduzida quando um módulo pequeno puder agrupar responsabilidades relacionadas sem ocultar os controles. Nenhuma tabela nova é necessária na D01.

## 7. Sequência de implementação e pontos de revisão

1. **Contratos e contexto:** schemas, estados, store, TTL e falhas. Revisar formato HTTP e exemplos antes da integração do modelo.
2. **Ferramentas e evidência:** wrappers dos quatro serviços, sessões SQL curtas, allowlist, validação de argumentos/intenção e templates. Testar com modelo controlado injetável.
3. **Integração real:** fluxo LlamaIndex, cliente Ollama, limites, prompt e uma correção no máximo. Verificar versões instaladas e medir execução no hardware local.
4. **Endpoint e deploy:** rota POST, ciclo de vida, CORS e configuração. Confirmar acesso ao Ollama de dentro do contêiner; não concluir com base apenas no teste do host. Documentar caminho alternativo de backend no host se o acesso do contêiner estiver bloqueado.
5. **Aceite e documentação:** executar cenários abaixo com dependências reais, regressão D00, atualizar README, guia do repositório, arquitetura e checklist somente com resultados observados.

## 8. Matriz mínima de aceite

Estes casos são funcionais/de desenvolvimento, separados do holdout experimental.

| Caso | Resultado exigido |
|---|---|
| “Quais GPUs existem na infraestrutura?” | Cinco modelos corretos e evidência SQL nova |
| “How many GPUs are available?” | Resposta em inglês; 10 disponíveis na fixture inicial |
| “Existem duas A100 disponíveis?” | Total 4, disponíveis 2 e viabilidade positiva |
| “Existem três A100 disponíveis?” | Viabilidade negativa e quantidade disponível 2 |
| “Quais GPUs têm pelo menos 48 GB?” | 16 dispositivos; limiar inclusivo |
| “Quais H100 estão disponíveis?” | H100-01; H100-02 em manutenção não é elegível |
| A100 seguida de “E três?” na mesma sessão | Nova consulta A100 com quantidade 3 |
| “E três?” em sessão nova | Esclarecimento; não herdar outra sessão |
| Pergunta explícita sobre H100 após A100 | Troca de modelo confirmada e consulta H100 |
| B100 inexistente | Explicar ausência; não retornar o inventário inteiro |
| Modelo conhecido sem unidades livres | Informar zero; distinguir de modelo inexistente |
| Quantidade negativa/contraditória em linguagem natural | Esclarecimento; nenhum argumento inválido executado |
| Mensagem vazia, longa demais ou UUID inválido | 422 no contrato HTTP |
| Sessão expirada/desconhecida | 409 com código próprio e orientação de reinício |
| Solicitação de reserva ou comando SQL | Explicar limite/recusar execução; inventário preservado |
| Modelo propõe H100 quando a pergunta é A100 | Bloquear chamada; corrigir dentro do limite ou esclarecer |
| Modelo propõe argumentos extras/tipos errados | Nenhuma execução antes da validação |
| Alteração controlada e confirmada da fixture entre turnos | Resposta baseada em novo estado SQL |
| Banco ou Ollama indisponível | 503 identificado, sem resposta factual fabricada |
| Timeout e duas chamadas concorrentes | 504/429 ou 409 conforme causa; locks liberados |

Testes de regras e falhas usam dependências injetadas; integração verifica PostgreSQL real. A aceitação do fluxo principal inclui modelo real e chamadas reais de ferramenta, PT/EN e continuidade de sessão. Não apresentar testes com fakes como verificação do comportamento real do Qwen3. Não transformar os casos acima em alegação de precisão geral ou meta de 95% já atingida.

## 9. Definição de conclusão

D01 concluída quando os cenários essenciais funcionarem pela API com modelo e banco reais, correspondência de argumentos e evidências estiver demonstrada, isolamento/falhas/limites estiverem testados, a D00 não apresentar regressão e os comandos/limitações estiverem registrados. Se houver bloqueio de modelo, registrar a integração pretendida e o critério não atendido, conforme permitido pelo enunciado; não marcar o aceite real como aprovado.

Este documento registra o contrato de implementação. O estado de aceite e os resultados efetivamente executados estão na [validação D01](../validation/D01_VALIDATION.md).


## Ajustes confirmados durante a implementação

- Variante padrão configurável: `qwen3:4b-instruct-2507-q4_K_M`, após comparação real; a variante Thinking original falhou em parte do fluxo.
- O schema de interpretação restringe filtros aos valores explícitos/contexto. Quantidades não solicitadas não se tornam filtros de busca. Idioma e proveniência do contexto são determinados no backend.
- Perguntas explícitas de datas com um único modelo e referência à disponibilidade usam uma rota conservadora de consulta de estimativas registradas antes da interpretação geral, mantendo seleção real de ferramenta e SQL. Isso não produz previsão de liberação.
- `compose.ollama.yaml` é a opção local verificada de rede interna. O provider Podman exigiu recriação explícita da API após rebuild em algumas iterações.
- Falha de modelo desconhecido é evidência `tool_name=unknown_model` com `attempted_tool`, status e dados do lookup, sem contagem inventada.
- O aceite não implementa frontend, persistência de telemetria, RAG ou benchmark de holdout; as entregas correspondentes permanecem pendentes.
