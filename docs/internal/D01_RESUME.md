# Retomada da D01 — checkpoint histórico

**Resolvido em 25/11/2026:** o candidato autorizou a retomada, a variante Instruct foi validada e a D01 foi concluída. Consulte [D01_VALIDATION.md](../validation/D01_VALIDATION.md) para o estado atual. O texto abaixo preserva o checkpoint da pausa e não é uma instrução para repetir trabalho concluído.

**Desenvolvimento pausado por solicitação do candidato em 25/11/2026.** A D00 está concluída. A D01 tem código implementado parcialmente, mas **não passou pelo aceite completo com modelo real**. Retomar somente quando o candidato solicitar.

## Próximo passo exato

**Validar `qwen3:4b-instruct-2507-q4_K_M` com o adapter atual, primeiro nas perguntas de listagem e disponibilidade.** A variante foi baixada com sucesso no Ollama em contêiner. O comando de comparação foi interrompido pelo candidato; não há resultado confirmado dessa comparação. Não presumir aprovação nem falha da variante Instruct.

A configuração padrão ainda é `qwen3:4b` em `config.py`, `.env.example` e `compose.yaml`. O README já menciona a alternativa Instruct como proposta. Não promover a alternativa a padrão antes de verificar as chamadas reais. Se passar, alinhar esses arquivos, o lock/export se necessário, os documentos e a configuração da instância em execução.

## Estado do código existente

Foram adicionados:

- `backend/app/schemas/chat.py`: request/response, intenção, argumentos estritos e evidências discriminadas.
- `backend/app/agent/prompts.py`: prompts versionados de interpretação e chamada de ferramenta.
- `backend/app/agent/tools.py`: quatro wrappers de inventário e dispatcher com sessão SQL somente leitura criada durante a execução.
- `backend/app/agent/validation.py`: confronto conservador de modelo/quantidade/memória/estado, contexto confirmado e proposta de ferramenta.
- `backend/app/agent/rendering.py`: respostas PT/EN determinísticas a partir de evidência SQL.
- `backend/app/agent/workflow.py`: adapter LlamaIndex/Ollama com interpretação JSON e Function Calling limitados.
- `backend/app/services/sessions.py`: sessões em memória com TTL, capacidade, histórico limitado e lock por sessão.
- `backend/app/services/chat.py`: deadline, admissão global de uma interação, correção limitada, execução em thread e atualização de contexto após sucesso.
- `backend/app/api/chat.py`: `POST /api/v1/chat`.
- `backend/tests/test_chat.py`: contratos, sessão, limites, argumentos incorretos, falhas e concorrência com modelo controlado.
- `backend/tests/test_chat_inventory.py`: chat com modelo controlado e PostgreSQL real, incluindo mudança de estado confirmada e restauração dos dados no banco exclusivo de testes.
- `backend/scripts/smoke_chat.py`: dez cenários funcionais reais, não um benchmark de holdout.
- `compose.ollama.yaml`: configuração opcional com Ollama oficial na rede interna, cache local de modelos e porta 11434 publicada somente em localhost.
- `docs/adr/002-chat-orchestration.md`: decisões e limitações do fluxo limitado.

Também foram alterados `main.py` (lifespan, injeção de dependências, CORS POST, handler ChatError), `core/config.py`, `core/errors.py`, dependências runtime/lock/requirements, Compose, `.env.example` e documentação. Nenhuma migração ou tabela nova foi adicionada. A D01 não persiste telemetria; isso continua na D02.

O adapter atual:

1. Interpreta a mensagem com JSON schema reduzido: idioma e origem do contexto são determinados pelo backend, sem lista de campos herdados gerada pelo modelo.
2. Confere a intenção com os campos explícitos e o contexto da sessão.
3. Expõe somente a ferramenta correspondente, dentre quatro capacidades autorizadas.
4. Solicita uma chamada real ao modelo e valida nome/argumentos; permite uma correção.
5. Executa o serviço SQL e monta a resposta com template.

Limites: 256 tokens por chamada, contexto 4096, thinking=False, temperatura 0, prazo total 120 segundos, normalmente duas chamadas ao modelo, no máximo três, uma ferramenta executada por consulta suportada. Histórico é limitado, mas o modelo recebe apenas contexto estruturado confirmado. A restrição a uma ferramenta exposta precisa ser explicada na avaliação; não equivale a seleção irrestrita entre quatro ferramentas.

## O que foi efetivamente verificado

- A primeira conversa real com `qwen3:4b` no host retornou HTTP 200 para duas A100: total 4, disponíveis 2, viabilidade positiva, com evidência SQL.
- A primeira rodada automatizada teve 69 aprovações e uma falha de preparação do modelo fake (quantidade incompatível com o follow-up). O cenário foi corrigido.
- A rodada seguinte teve 70 aprovações.
- Com os testes adicionais de integração, a última suíte completa executada teve **77 passed, 1 warning in 2.77s**, usando PostgreSQL real no banco `gpu_assistant_test` em 55432. O warning é a depreciação de HTTPX no TestClient do Starlette.
- Houve pequenas alterações posteriores em prompts/guardas e no schema usado pelo adapter; essa suíte deverá ser repetida depois de estabilizar a integração real. Não atribuir os 77 testes à revisão final ainda não verificada.
- Lint/formatação passaram em revisões intermediárias; conferir a revisão final.
- O Compose com a D01 chegou a construir/subir. A imagem em execução pode ser anterior aos últimos ajustes do adapter; reconstruir antes do aceite final.
- Acesso do contêiner ao Ollama do host, ligado em 127.0.0.1, falhou com conexão recusada. Foi adicionada a opção de Ollama em contêiner.
- O Ollama oficial em contêiner reportou **0.40.18**, em contraste com o build do host que reportava 0.0.0.
- A imagem oficial foi fixada em `docker.io/ollama/ollama@sha256:1cabd20e1762a7a8444bf4a7110b346d923cd77ab6c97c984434140638c913ec`.
- O download de `qwen3:4b-instruct-2507-q4_K_M` terminou com sucesso. A comparação dessa variante **não tem resultado confirmado**.

## Falhas observadas e diagnóstico

O modelo `qwen3:4b`, digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`, corresponde à variante Thinking. A consulta de tags oficiais confirmou a existência da alternativa Instruct na mesma família/tamanho:

- https://ollama.com/library/qwen3/tags
- https://ollama.com/library/qwen3:4b

A sequência real de cenários não passou: listagem excedeu 120 segundos em uma tentativa e retornou erro de interpretação truncada em outra. Um diagnóstico teve 256 tokens e `done_reason=length`. Chamadas isoladas de seleção chegaram a retornar nenhuma ferramenta. A interpretação com schema reduzido passou em uma tentativa (~2,68 s), mas a seleção ainda falhou com a variante Thinking. Não registrar raciocínio interno ou texto livre desses diagnósticos.

`.tools/d01-smoke-host.json` contém resultados de uma tentativa falha anterior, não um relatório de aprovação. O smoke script para no primeiro cenário que falha. Reexecutar após estabilização.

## Comandos de retomada

Todos os comandos partem da raiz `/home/eduardo/Programaçao/HP_CHALLENGE`. Usar ferramentas locais; `uv` e `podman-compose` não estavam instalados globalmente.

Primeiro conferir os serviços e os modelos disponíveis (as condições podem mudar entre sessões):

```bash
podman ps
podman exec gpu-assistant_ollama_1 ollama list
```

Comparação mínima que estava pendente, antes de alterar defaults:

```bash
LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M backend/.venv/bin/python - <<'PYCOMPARE'
import asyncio
from app.agent.workflow import OllamaAdapter
from app.agent.validation import validate_proposal
from app.core.config import Settings

async def main():
    adapter = OllamaAdapter(Settings(_env_file=None))
    try:
        for message in (
            'Quais GPUs existem na infraestrutura?',
            'Existem duas A100 disponíveis?',
        ):
            intent = await adapter.interpret(message, {'language': 'pt', 'last_intent': None})
            proposal = validate_proposal(await adapter.select(intent), intent)
            print(proposal.model_dump(mode='json'), flush=True)
    finally:
        await adapter.close()

asyncio.run(main())
PYCOMPARE
```

Esse comando confere interpretação/Function Calling; o aceite também exige executar o endpoint com SQL real. Se a alternativa passar, para testar o backend no host sem depender de um contêiner de API desatualizado:

```bash
LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Em outro terminal:

```bash
backend/.venv/bin/python backend/scripts/smoke_chat.py --base-url http://localhost:8001 --output .tools/d01-smoke-instruct.json
```

Após escolher/alinhar a configuração testada, reconstruir o Compose e validar o endpoint em 8000:

```bash
.tools/uv-env/bin/podman-compose --file compose.yaml --file compose.ollama.yaml up --detach --build
backend/.venv/bin/python backend/scripts/smoke_chat.py --base-url http://localhost:8000 --output .tools/d01-smoke-compose.json
```

Não rodar as verificações com modelo real em paralelo: o host tem execução CPU e a concorrência entre instâncias de teste não é controlada pelo lock de uma única aplicação.

Ao terminar as correções, executar:

```bash
TEST_DATABASE_URL=postgresql+psycopg://gpu_assistant:local-development-only@localhost:55432/gpu_assistant_test timeout 90 backend/.venv/bin/pytest backend/tests -q
backend/.venv/bin/ruff check backend
backend/.venv/bin/ruff format --check backend
```

## Antes de declarar a D01 concluída

- Verificar os dez cenários reais, incluindo PT/EN, follow-up e isolamento, filtros, modelo desconhecido e ausência de datas futuras.
- Conferir a execução do chat de dentro do Compose e falhas de banco/provedor/timeout conforme os casos de aceite.
- Se a variante Instruct passar, alinhar `LLM_MODEL` em Settings, `.env.example`, Compose, README, plano/arquitetura e ADR. Conferir eventual `.env` local, sem imprimir segredos.
- Finalizar `docs/validation/D01_VALIDATION.md` com comandos/resultados reais, falhas iniciais, versão/digest e limitações.
- Atualizar o guia do repositório para os arquivos novos e o status da arquitetura.
- Marcar somente os critérios efetivamente aprovados no [plano de implementação](IMPLEMENTATION_PLAN.md).
- Não iniciar D02 nem publicar/commitar sem a autorização aplicável.

## Serviços na pausa

A instância temporária de teste no host em 8001 foi encerrada ao salvar este checkpoint. O Ollama original do host já havia sido encerrado; o modelo passou a ser servido pelo contêiner opcional. Os contêineres Compose e o banco separado de testes não foram encerrados por esta pausa; verificar seu estado ao retornar. O teste de comparação interrompido pode ter iniciado antes da interrupção, mas não há resultado/sessão de processo confirmados: conferir atividade antes de iniciar nova inferência.

Nenhum teste novo nem desenvolvimento de funcionalidade foi executado para registrar esta pausa. Não houve commit ou publicação.
