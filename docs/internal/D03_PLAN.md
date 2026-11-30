# D03 — revisão do MVP e demonstração

Autorizada pelo candidato em 25/11/2026, incluindo refinamento visual inspirado em [Hack Brasil](https://hackbrasil.com/) e em interfaces CLI. Preservar os quatro atalhos e o comportamento do chat. A referência orienta tipografia, contraste e composição; não copiar marca, conteúdo ou ativos do site.

## Entregas desta revisão

1. Substituir slogans e badges repetidos por uma interface de consulta: fonte monoespaçada local, fundo neutro, bordas finas, quatro atalhos descritos, estados claros e evidências recolhidas. Simulação permanece explicitamente indicada.
2. Rodar regressão backend/PostgreSQL, frontend/build e navegador real. Ampliar verificações para listar GPUs, disponibilidade, filtros, continuidade, dados inexistentes, teclado, sessão interrompida, erros/retry e acessibilidade. Corrigir falhas observadas.
3. Verificar instalação em ambiente isolado: diretório de código sem caches, dependências instaladas dos lockfiles e Compose com banco/volume novos e portas próprias. Imagens e pesos já baixados podem ser reutilizados; declarar essa limitação. Não alterar nem apagar o inventário original.
4. Preparar README, checklist FR01–FR07/parte chat de FR11 e roteiro de demonstração de 3–5 minutos, com comandos/resultados efetivamente verificados.

RAG, dashboard e benchmarks comparativos não fazem parte desta entrega. Não realizar commit, push, publicação ou contato com recrutamento. Resultados e limites serão registrados na [validação D03](../validation/D03_VALIDATION.md); fechar apenas itens verificados.
