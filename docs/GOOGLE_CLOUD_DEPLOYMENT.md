# Plano de hospedagem no Google Cloud

Status em 30/11/2026: planejamento. O objetivo é entregar um endereço HTTPS para demonstrar a revisão do projeto enviada ao GitHub. A instalação local via Compose continua sendo o caminho de reprodução documentado.

## Infraestrutura

Usar uma VM Linux no **Compute Engine**, inicialmente em `us-central1`, com `e2-standard-4` sob demanda (4 vCPUs, 16 GiB de RAM) e 40 GiB de disco persistente `pd-balanced`. Verificar preço e cota disponíveis antes de criar. Usar CPU para inferência, como na validação local. Os 16 GiB são um ponto de partida para o conjunto de serviços, sujeito a medição de memória e latência na VM. [Máquinas E2](https://docs.cloud.google.com/compute/docs/general-purpose-machines) · [Validação da D04](validation/D04_VALIDATION.md)

Executar os dois arquivos Compose já existentes na VM. O FastAPI consulta PostgreSQL com pgvector e chama o Ollama pela rede interna. O Nginx do frontend serve o React e encaminha `/api/` ao FastAPI. Um proxy HTTPS no host encaminha o domínio da demo a `127.0.0.1:8080`. Usar Caddy com um domínio ou subdomínio disponível para DNS e certificado automático. Para o ensaio privado, acessar a porta 8080 por túnel SSH com ingresso restrito ao administrador. [Compose](../compose.yaml) · [Ollama](../compose.ollama.yaml) · [Configuração do frontend](../frontend/nginx.conf)

## Crédito e janela da demo

O Free Trial oferece US$ 300 por 90 dias a partir da inscrição. Conferir no Console o saldo, a data de expiração e se a conta permanece no Free Trial. Uma migração para conta paga deve ser uma decisão explícita. [Regras do Free Trial](https://docs.cloud.google.com/free/docs/free-cloud-features)

Em Iowa, a referência sob demanda é **US$ 0,134/h** pela e2-standard-4, **US$ 0,005/h** pelo IPv4 externo em uso e **US$ 4/mês** pelo disco de 40 GiB. O total estimado é **US$ 24,29 por sete dias** ou **US$ 104,10 por 30 dias** ligados 24 horas, considerando disco provisionado durante a mesma janela. Conferir no Console os valores da região e acrescentar tráfego de saída, eventuais backups e tributos aplicáveis. A janela inicial proposta é de sete dias, ajustável conforme a avaliação. O disco continua gerando custo quando a VM está parada, e um IPv4 estático também pode continuar sendo cobrado. [Preço da VM](https://cloud.google.com/products/compute/pricing/general-purpose) · [Preço do IPv4 e rede](https://cloud.google.com/vpc/pricing) · [Preço de disco](https://cloud.google.com/products/block-storage)

Criar um alerta de orçamento de US$ 40 para o projeto, inicialmente em 50%, 80% e 100%, configurado para acompanhar o gasto bruto sem descontar o crédito. Conferir o consumo no Console. Alertas informam o gasto e não encerram a VM. [Orçamentos e alertas](https://docs.cloud.google.com/billing/docs/how-to/budgets)

## Ordem de execução

1. Criar um projeto dedicado e habilitar Compute Engine. Conferir disponibilidade da máquina e registrar a data para revisar ou encerrar a demo. Preparar SSH com origem restrita ao administrador ou via IAP.
2. Instalar Docker com Compose v2 na VM. Fazer checkout do commit revisado, preparar `.env` local com uma senha própria para o PostgreSQL e seguir o [Quick start](../README.md#quick-start). Usar o Qwen3 Instruct já validado e começar com `RAG_ENABLED=false`. O serviço `migrate` aplica Alembic e a carga inicial.
3. Validar `/health` e `/ready` e testar o chat pelo navegador via túnel SSH. Confirmar uma consulta de disponibilidade, um follow-up, evidência SQL e a recuperação após reiniciar os serviços. Verificar a memória, o disco e os tempos de resposta com o modelo frio e carregado. Consultar o painel e os resultados de avaliação se estiverem disponíveis na revisão escolhida.
4. Baixar o BGE-M3, ingerir o corpus e ativar `RAG_ENABLED=true` conforme o [README](../README.md#enable-technical-rag). Testar uma pergunta técnica com fonte, uma pergunta mista com fonte e evidência SQL e uma nova consulta apenas de inventário. Se o caminho técnico comprometer a estabilidade da demo, voltar temporariamente ao modo padrão enquanto se investiga a causa.
5. Para publicar, configurar DNS e HTTPS no proxy do host. Abrir apenas `80/443` para o proxy e manter `5432`, `8000`, `8080` e `11434` restritas à VM. Aplicar limite de requisições ao chat e timeout do proxy compatível com o prazo do backend. Se a demonstração for restrita aos avaliadores, usar autenticação no proxy para toda a aplicação, inclusive `/api/`.
6. Testar o endereço de uma rede externa, inclusive chat, fontes e evidências. Registrar o commit, modo ativo, latências observadas e a janela de disponibilidade. Após a avaliação, parar a VM durante pausas e, ao encerrar a demo, revisar quais discos e IPs precisam ser mantidos e quais podem ser liberados.
