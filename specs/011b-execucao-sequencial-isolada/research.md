# Phase 0 Research: Garantir Execução Sequencial e Isolada

Nenhum `NEEDS CLARIFICATION` restou no Technical Context — a US reaproveita integralmente a arquitetura de execução da US-10. As decisões técnicas abaixo resolvem como formalizar/validar essa garantia sem introduzir código novo além do estritamente necessário.

## Decisão 1: Como provar "nunca mais de um container ativo" num teste

- **Decision**: O teste dedicado usa um contador compartilhado incrementado no `__enter__` do mock de `iniciar_servico_restrito` e decrementado no `__exit__`, com uma asserção de que o contador nunca excede 1 em nenhum ponto durante um `execute_all` completo (2+ perfis, incluindo um reinício de container por OOM no meio de um perfil).
- **Rationale**: `execute_all`/`_run_profile_cells` não usam nenhuma primitiva de concorrência (thread, processo, corrotina) — a sequencialidade é uma garantia estrutural do próprio fluxo de controle Python (`for`/`while` síncronos), não algo que dependa de sincronização em tempo de execução. Um contador de entradas/saídas do context manager é a forma mais direta de expressar essa garantia como teste automatizado, e detecta regressão imediata se algum dia alguém reintroduzir paralelismo (ex.: reviver o `ThreadPoolExecutor` removido na US-10) sem atualizar este teste.
- **Alternatives considered**: Inspecionar timestamps de logs após a execução (parsing de log) — mais frágil (depende de formato de log, granularidade de tempo) e testa o efeito colateral (log) em vez do comportamento real (containers). Rejeitado como mecanismo principal, mas o log continua existindo para auditoria em ambiente real (não em teste), conforme FR-004.

## Decisão 2: Correlação de logs de início/fim de container

- **Decision**: `iniciar_servico_restrito` passa a logar explicitamente o início do container (`container.id`, `hardware_profile_id`) logo após a criação, e o log de encerramento (já existente) passa a incluir o mesmo `container_id`.
- **Rationale**: Hoje só existe o log de encerramento ("Container de serviço restrito finalizado"), sem `container_id` — não dá pra correlacionar qual container específico começou e terminou quando, especialmente no caso de reinício por OOM dentro do mesmo perfil (onde múltiplos containers existem em sequência para o mesmo `hardware_profile_id`). Com `container_id` nos dois logs, um operador consegue reconstruir manualmente a linha do tempo de qualquer execução real e confirmar ausência de sobreposição — satisfaz FR-004 diretamente.
- **Alternatives considered**: Adicionar uma tabela/modelo novo no banco pra registrar ciclo de vida de containers — rejeitado por violar o Princípio VI (simplicidade); log estruturado já é o mecanismo de auditoria padrão do projeto (Princípio III), não há necessidade de persistência adicional pra esse propósito.

## Decisão 3: Onde documentar o aviso sobre processos pesados do host (FR-005)

- **Decision**: Adicionar uma linha nos "Pré-requisitos" de `specs/010-iniciar-execucao-benchmark/quickstart.md` (o único documento de "como rodar uma execução" que existe no projeto).
- **Rationale**: Não existe um README de uso geral no projeto — o quickstart da US-10 já é o ponto de entrada natural pra qualquer pessoa que for iniciar uma execução de benchmark. Criar um arquivo novo só pra esse aviso seria desnecessário (Princípio VI).
- **Alternatives considered**: Criar um `quickstart.md` próprio para esta US, duplicando os pré-requisitos já documentados na US-10 — rejeitado por duplicação de conteúdo sem necessidade.
