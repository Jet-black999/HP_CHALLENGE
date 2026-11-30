> Plano histórico de Azure. O plano vigente para a demonstração está em [GOOGLE_CLOUD_DEPLOYMENT.md](GOOGLE_CLOUD_DEPLOYMENT.md).

Sim. Você pode hospedar o projeto de forma que os avaliadores da HP recebam apenas um link, abram a aplicação no navegador e interajam com o assistente **sem precisar instalar Python, Docker, PostgreSQL ou Ollama nos computadores deles**.

Isso seria um complemento interessante à entrega do código-fonte no GitHub. Facilitaria a avaliação e demonstraria que você também sabe realizar o deployment de uma aplicação de inteligência artificial.

# **1. Serviços disponíveis no GitHub Student Developer Pack**

Consultei os benefícios atualmente oferecidos pelo GitHub Education, em 28/11/2026.

| Serviço           | Benefício                          | Utilidade para o projeto         |
| ----------------- | ---------------------------------- | -------------------------------- |
| Microsoft Azure   | US$ 100 em créditos estudantis     | Hospedagem da aplicação completa |
| Heroku            | US$ 13 mensais durante 24 meses    | Backend e serviços web           |
| GitHub Pages      | Hospedagem estática                | Frontend                         |
| GitHub Codespaces | Ambiente de desenvolvimento remoto | Testes e desenvolvimento         |
| Namecheap         | Domínio `.me` gratuito por um ano  | Endereço personalizado           |
| Name.com          | Domínios selecionados gratuitos    | Endereço personalizado           |

O Azure for Students oferece US$ 100 em créditos, válidos por 12 meses, sem exigir cartão de crédito no cadastro.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://education.github.com\&sz=32)

GitHub Education+3



O DigitalOcean, que anteriormente oferecia créditos estudantis, não aparece mais na listagem oficial atual do pacote.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://education.github.com\&sz=32)

GitHub Education



Você pode consultar e resgatar os benefícios em [GitHub Student Developer Pack](https://education.github.com/pack?utm_source=chatgpt.com).

**Para a arquitetura que definimos, minha primeira escolha seria o Microsoft Azure.**

# **2. Por que nosso projeto exige uma hospedagem diferente?**

Uma aplicação convencional geralmente precisa hospedar apenas frontend, backend e banco de dados.

Nossa aplicação possui uma quarta camada: a inferência de modelos de inteligência artificial.

| Componente     | Tecnologia            | Demanda computacional estimada   |
| -------------- | --------------------- | -------------------------------- |
| Frontend       | React + TypeScript    | Baixa                            |
| Backend        | Python + FastAPI      | Baixa                            |
| Banco de dados | PostgreSQL + pgvector | Baixa para nosso volume de dados |
| Orquestração   | LlamaIndex            | Baixa                            |
| LLM            | Ollama + Qwen3 4B     | Alta                             |
| Embeddings     | BGE-M3                | Moderada                         |

O Qwen3 4B possui aproximadamente 2,5 GB de tamanho para download no Ollama, enquanto o BGE-M3 possui aproximadamente 1,2 GB. O consumo de memória durante a execução pode ser superior a esses valores.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://ollama.com\&sz=32)

Ollama+1



Portanto, não basta hospedar o FastAPI em um serviço gratuito qualquer. Precisamos também garantir que o modelo possa executar em algum servidor.

# **3. Alternativas de hospedagem**

Existem três abordagens que considero pertinentes para o nosso projeto.

## **Opção A — Microsoft Azure com máquina virtual**

Uma VM (*Virtual Machine*) funciona como um computador remoto disponibilizado pela Microsoft. Você escolhe o sistema operacional, quantidade de memória, processadores e armazenamento.

Depois, acessa esse computador por SSH e instala as ferramentas necessárias.

Toda a infraestrutura executada em um único servidor remoto.

### **Configuração inicial que eu testaria**

| Recurso             | Especificação           |
| ------------------- | ----------------------- |
| Sistema operacional | Ubuntu Server 24.04 LTS |
| CPU                 | 4 vCPUs                 |
| RAM                 | 16 GB                   |
| Armazenamento       | SSD de 64 GB            |
| GPU física          | Não obrigatória         |
| Software            | Docker + Docker Compose |
| Proxy reverso       | Caddy ou Nginx          |
| Comunicação externa | HTTPS                   |

O Ollama pode executar modelos utilizando CPU, embora a inferência possa ser consideravelmente mais lenta do que em uma GPU.

Também não contaria com a disponibilidade de máquinas virtuais com GPU na assinatura estudantil, pois existem restrições de acesso, região e cotas.

**Vantagens:** preservamos nossa arquitetura, não dependemos do seu computador pessoal ligado e mantemos os modelos sob nosso controle.

**Desvantagens:** consumo dos créditos, configuração inicial do servidor e possível lentidão da inferência por CPU.

## **Opção B — Hospedagem distribuída com API de inferência**

Nessa abordagem, cada componente seria hospedado em um serviço especializado.

O backend deixaria de executar o LLM localmente e passaria a consumir uma API de inferência externa, por exemplo, OpenRouter ou Ollama Cloud.

**Vantagens:** menor necessidade de memória no servidor do backend, possibilidade de utilizar modelos maiores e menor esforço de administração de máquinas virtuais.

**Desvantagens:** múltiplos serviços para configurar, dependência de APIs externas, limites de requisições e possíveis custos por tokens.

Além disso, precisaríamos validar novamente o Function Calling e a compatibilidade dos embeddings. Não poderíamos simplesmente trocar o modelo de embeddings sem verificar a necessidade de reindexar a base vetorial.

Para o nosso prazo, não considero interessante modificar toda a infraestrutura apenas para realizar o deployment.

## **Opção C — Utilizar seu próprio computador como servidor**

Essa alternativa é particularmente interessante porque você possui um desktop com RX 6750 XT de 12 GB de VRAM e um notebook com RTX 3050.

Poderíamos utilizar o Cloudflare Tunnel para disponibilizar a aplicação pela internet.

O Cloudflare Tunnel estabelece uma conexão de saída entre seu computador e a infraestrutura da Cloudflare, permitindo disponibilizar uma aplicação sem abrir diretamente portas de entrada no roteador.

Para um teste temporário, podemos utilizar um Quick Tunnel gratuito. Ele fornece uma URL temporária, mas possui limitações, incluindo ausência de suporte a Server-Sent Events (SSE). Para uma demonstração mais estável, utilizaríamos um túnel nomeado e um domínio.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developers.cloudflare.com\&sz=32)

Cloudflare Docs+1



**Vantagens:** sem custos adicionais de hospedagem, preservação da arquitetura e possibilidade de utilizar sua GPU.

**Desvantagens:** seu computador precisa permanecer ligado, a conexão de internet precisa estar estável e precisamos validar a aceleração do Ollama na sua placa AMD.

É uma excelente alternativa de contingência para uma demonstração durante a entrevista.

# **4. Comparação das alternativas**

| Critério                    | Azure VM            | Hospedagem distribuída | PC + Cloudflare    |
| --------------------------- | ------------------- | ---------------------- | ------------------ |
| Preserva nossa arquitetura  | Sim                 | Parcialmente           | Sim                |
| Utiliza Docker Compose      | Sim                 | Parcialmente           | Sim                |
| Inferência própria          | Sim                 | Não                    | Sim                |
| Aproveita GPU pessoal       | Não                 | Não                    | Sim                |
| Independente do seu PC      | Sim                 | Sim                    | Não                |
| Complexidade de implantação | Moderada            | Alta                   | Baixa              |
| Disponibilidade contínua    | Boa                 | Depende dos serviços   | Depende do seu PC  |
| Custo                       | Créditos estudantis | Variável               | Energia e internet |

Também não escolheria GitHub Codespaces como hospedagem definitiva. Embora permita disponibilizar portas publicamente, trata-se de um ambiente de desenvolvimento sujeito a interrupções e limites de duração.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs+1



O Heroku seria interessante para hospedar o FastAPI isoladamente, mas seu plano Basic disponibiliza apenas 512 MB de RAM, insuficientes para executar o Qwen3 4B junto à aplicação.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://devcenter.heroku.com\&sz=32)

Heroku Dev Center



# **5. Quanto tempo durariam os créditos do Azure?**

Como o Azure cobra pela utilização dos recursos, os US$ 100 não correspondem necessariamente a um ano inteiro de servidor gratuito.

Montei uma calculadora para estimarmos a autonomia dos créditos conforme o preço da máquina virtual escolhida.

### **Simulador de hospedagem Azure**

Créditos disponíveis (US$)

Preço da VM por hora (US$)

Tempo de execução por dia

**23 horas**

1h

12h

24h

Disco, IP e outros custos mensais (US$)

Estimativa diária

# **US$ 3.72**

Estimativa mensal

# **US$ 111.50**

Consumo em 14 dias

# **US$ 52.03**

Autonomia dos créditos

# **26.9 dias**

Valores iniciais ilustrativos, não uma cotação oficial do Azure. Altere o preço conforme a máquina disponível na sua assinatura.

Um detalhe importante: ao desligar e desalocar a máquina virtual (*Stopped — Deallocated*), a cobrança pelo processamento é interrompida. Entretanto, recursos como discos e determinados IPs podem continuar gerando custos.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://learn.microsoft.com\&sz=32)

Microsoft Learn



Podemos verificar os valores exatos na [calculadora oficial do Azure](https://azure.microsoft.com/pricing/calculator/?utm_source=chatgpt.com).

# **6. Como realizaríamos o deployment no Azure?**

Como você já utiliza Docker no desenvolvimento de software, boa parte desse processo será familiar.

1. **Ativar o Azure for Students**

   Resgatar os US$ 100 utilizando sua condição de estudante.
2. **Criar uma máquina virtual**

   Selecionar Ubuntu, CPU, RAM, armazenamento e autenticação SSH.
3. **Acessar o servidor por SSH**

   Conectar seu terminal ao computador remoto.
4. **Instalar Docker e Docker Compose**

   Preparar o ambiente de execução.
5. **Clonar o repositório do GitHub**

   Transferir o código-fonte para o servidor.
6. **Inicializar os serviços**

   Configurar variáveis de ambiente, banco, modelos, migrações e seed.
7. **Configurar domínio e HTTPS**

   Disponibilizar a aplicação por meio de uma URL pública.
8. **Validar o deployment**

   Testar o chat, Function Calling, RAG, dashboard e desempenho remoto.

Idealmente, depois de preparar o servidor, a maior parte da inicialização da aplicação seria realizada pelo comando:

```
docker compose up -d --build
```

- `docker compose`: gerencia os serviços definidos no arquivo `compose.yaml`.
- `up`: cria e inicializa os serviços.
- `-d`: mantém os containers executando em segundo plano.
- `--build`: reconstrói as imagens necessárias antes da inicialização.

Precisaremos verificar o arquivo Compose efetivamente implementado para determinar se também será necessário executar comandos adicionais para baixar os modelos, aplicar migrações e popular o banco.

# **7. Segurança do deployment**

Como disponibilizaremos a aplicação na internet, precisamos considerar alguns cuidados adicionais.

| Serviço    | Porta | Acesso                             |
| ---------- | ----- | ---------------------------------- |
| HTTP       | 80    | Público, redirecionando para HTTPS |
| HTTPS      | 443   | Público                            |
| SSH        | 22    | Restrito ao administrador          |
| FastAPI    | 8000  | Interno, via proxy                 |
| PostgreSQL | 5432  | Interno                            |
| Ollama     | 11434 | Interno                            |

Também implementaria um limite de requisições, limite de tokens, timeout, controle de concorrência e, preferencialmente, uma senha de acesso à demonstração.

Isso evitará que terceiros utilizem indiscriminadamente o assistente e consumam os recursos do servidor.

# **8. Como apresentaria o projeto à HP**

Disponibilizaria três formas de avaliação no README.

**Live Demo**

Aplicação hospedada e acessível pelo navegador.

`https://gpu-assistant.example.com`

**Source Code**

Repositório público, documentação e arquitetura.

**Local Deployment**

Instruções para executar a aplicação de forma independente utilizando Docker Compose.

**Video Demonstration**

Vídeo curto demonstrando as funcionalidades caso a hospedagem esteja indisponível.

O endereço acima é apenas ilustrativo. Ainda não registramos um domínio nem realizamos o deployment.

# **9. Minha recomendação definitiva**

Considerando que o prazo oficial de entrega termina em 30/11 e que não quero comprometer o desenvolvimento com uma mudança arquitetural de última hora, adotaria:

- **Plano A:** Microsoft Azure for Students + VM + Docker Compose.
- **Plano B:** seu desktop + Cloudflare Tunnel.
- **Garantia de reprodutibilidade:** GitHub + documentação de execução local.
- **Contingência de apresentação:** vídeo demonstrativo.

Ainda não conheço o estado atual da implementação, o consumo real de memória do assistente ou as cotas disponíveis na sua assinatura Azure. Portanto, a configuração da VM é uma proposta inicial, não uma configuração validada.

## **10. Vamos começar pela ativação do Azure**

[image](https://www.google.com/s2/favicons?domain=https://education.github.com\&sz=32)

**GitHub Student Developer Pack**

Localize o benefício Microsoft Azure.

[Acessar benefícios estudantis](https://education.github.com/pack?utm_source=chatgpt.com)

[image](https://www.google.com/s2/favicons?domain=https://azure.microsoft.com\&sz=32)

**Azure for Students**

Ativação dos US$ 100 em créditos.

[Ativar assinatura estudantil](https://azure.microsoft.com/free/students/?utm_source=chatgpt.com)

[image](https://www.google.com/s2/favicons?domain=https://portal.azure.com\&sz=32)

**Azure Portal**

Painel de gerenciamento da infraestrutura.

[Acessar painel](https://portal.azure.com/?utm_source=chatgpt.com)

Primeiramente, sugiro ativar o benefício da Microsoft. Quando estiver com acesso ao Azure Portal, podemos fazer a configuração do servidor juntos, explicando cada recurso, comando e decisão de infraestrutura.

Dessa forma, além de entregar o desafio de Machine Learning, você também adquirirá experiência prática em **Cloud Computing, deployment, redes e infraestrutura de aplicações de IA**.
