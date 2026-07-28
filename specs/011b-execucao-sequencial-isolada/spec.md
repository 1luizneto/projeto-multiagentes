# Feature Specification: Garantir Execução Sequencial e Isolada

**Feature Branch**: `feature-US11b-Garantir_Execução_Sequencial_e_Isolada`

**Created**: 2026-07-22

**Status**: Draft

**Input**: User description: "US-11b — Garantir Execução Sequencial e Isolada (EP-03). Como sistema, quero executar os testes de forma estritamente sequencial e isolada, para não contaminar as medições por concorrência de recursos. Critérios de aceitação (backlog oficial, EP-03/US-11b): (1) Apenas um container de teste roda por vez; (2) O sistema não inicia a próxima célula antes de a anterior encerrar e liberar recursos; (3) É documentado/avisado que processos pesados do host devem estar fechados durante a coleta. Contexto adicional: durante o `/speckit-clarify` da US-10, já foi decidido que a execução deve ser estritamente sequencial sempre que há perfis de hardware associados ao benchmark — precisamente para não ter containers restritos concorrendo por recursos reais do host. Isso já satisfaz, na prática, boa parte dos critérios 1 e 2 desta US. O que resta é validar formalmente esse comportamento (garantir que não há regressão futura) e cobrir o critério 3, que ainda não foi endereçado (aviso/documentação sobre processos pesados do host)."

## Clarifications

### Session 2026-07-22

- Q: A US-10 já implementa execução sequencial por perfil de hardware (nunca dois perfis com containers ativos ao mesmo tempo), mas mantém o mesmo container vivo para múltiplas células (modelo × prompt × repetição) do mesmo perfil, sem derrubá-lo entre cada uma — isso está em aberto como decisão a ser revisitada na US-11 (ainda não decidida, conforme combinado anteriormente com o usuário). Esta US (11b) deve forçar a revisão dessa granularidade agora, ou tratar isso como fora de escopo (herdado da US-10/US-11, não desta US)? → A: Fora de escopo desta US — a granularidade de reuso de container entre células do mesmo perfil é uma decisão já registrada como pendente na US-11; a US-11b foca exclusivamente em garantir que não há **concorrência** (dois containers ativos ao mesmo tempo) e em cobrir o critério de aviso ainda não implementado, sem reabrir a decisão de granularidade.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Garantir Isolamento Total Entre Execuções (Priority: P1)

O sistema garante que, durante toda a execução de um benchmark, nunca há mais de um container de inferência restrito ativo ao mesmo tempo — mesmo que o benchmark tenha múltiplos perfis de hardware e múltiplos modelos.

**Why this priority**: É o objetivo central da US e o critério de aceitação mais crítico — se dois containers restritos rodassem ao mesmo tempo, eles competiriam por CPU/RAM reais do host, invalidando cientificamente as métricas coletadas (o objetivo inteiro do framework).

**Independent Test**: Pode ser testado de forma independente rodando um benchmark com 2+ perfis de hardware e 2+ modelos, e verificando (via timestamps de início/fim registrados em log, ou observação direta do Docker) que nunca dois containers de execução aparecem simultaneamente ativos.

**Acceptance Scenarios**:

1. **Given** um benchmark com múltiplos perfis de hardware associados, **When** a execução roda do início ao fim, **Then** em nenhum momento há mais de um container de inferência restrito em execução simultânea.
2. **Given** uma execução em andamento processando o perfil A, **When** a última célula do perfil A termina, **Then** o container do perfil A é completamente encerrado antes que qualquer container do próximo perfil seja iniciado.

---

### User Story 2 - Garantir Liberação de Recursos Antes da Próxima Célula (Priority: P1)

O sistema só inicia o processamento de uma nova célula (uma repetição de modelo × perfil × prompt) depois que a célula anterior foi totalmente concluída — incluindo a coleta de suas métricas — e, ao trocar de perfil de hardware, depois que os recursos do perfil anterior (CPU/RAM do container) foram efetivamente liberados.

**Why this priority**: Junto com a US1, é o que garante que uma célula não "vaza" custo computacional pra próxima, o que enviesaria as métricas de tempo de resposta e consumo de recursos da célula seguinte.

**Independent Test**: Pode ser testado de forma independente inspecionando os logs de uma execução completa e confirmando que cada célula tem um registro de início e fim, sem sobreposição de intervalos entre células de perfis diferentes, e que a métrica de uma célula não é registrada antes do processamento da célula anterior ter sido concluído.

**Acceptance Scenarios**:

1. **Given** uma execução processando várias células em sequência, **When** uma célula termina de ser processada (resultado e métricas persistidos), **Then** somente então o processamento da próxima célula pendente começa.
2. **Given** uma execução que está prestes a trocar de perfil de hardware, **When** o container do perfil atual é encerrado, **Then** os recursos de CPU/RAM associados a esse container são liberados antes do container do próximo perfil ser criado.

---

### User Story 3 - Avisar Sobre Processos Pesados do Host Durante a Coleta (Priority: P2)

O usuário é avisado, na documentação de uso do framework, que processos pesados rodando no host (fora do benchmark) devem estar fechados durante a coleta de métricas, para não contaminar as medições de CPU/RAM com atividade alheia ao benchmark.

**Why this priority**: É um critério de aceitação explícito do backlog, mas é um aviso informativo — não bloqueia nem altera o comportamento de execução em si, por isso vem depois das duas histórias centrais desta US (que tratam do isolamento técnico de fato).

**Independent Test**: Pode ser testado de forma independente conferindo que a documentação de uso (quickstart) contém uma seção visível avisando sobre isso, antes das instruções de como iniciar uma execução.

**Acceptance Scenarios**:

1. **Given** um usuário lendo a documentação de uso do framework antes de rodar um benchmark, **When** ele chega na seção de pré-requisitos ou instruções de execução, **Then** encontra um aviso explícito recomendando fechar processos pesados do host antes de iniciar a coleta de métricas.

---

### Edge Cases

- O que acontece se o processamento de uma célula falhar (ex.: OOM) no meio da execução? → O comportamento de detecção de OOM e não-retry já implementado na US-10 continua valendo; esta US não altera esse tratamento, apenas garante que a célula seguinte (do mesmo perfil, após reinício do container, ou de outro perfil) só começa depois que o container anterior foi efetivamente encerrado/reiniciado.
- O que acontece se o benchmark tiver apenas 1 perfil e 1 modelo (matriz pequena)? → O comportamento sequencial já é trivialmente satisfeito (não há concorrência possível com uma única célula por vez); esta US garante que isso continua verdadeiro conforme a matriz cresce.
- O que acontece durante a troca de perfil — existe uma janela de tempo em que nenhum container está ativo? → Sim, esperado e correto: entre o encerramento do container do perfil anterior e a criação do container do próximo perfil, não há nenhum container de inferência ativo. Essa janela não viola nenhum critério de aceitação (o critério exige *no máximo* um container ativo por vez, não continuidade ininterrupta).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST garantir que, durante toda a execução de um benchmark, nunca haja mais de um container de inferência restrito por perfil de hardware ativo ao mesmo tempo.
- **FR-002**: O sistema MUST concluir totalmente o processamento de uma célula (resultado e métricas persistidos) antes de iniciar o processamento da célula pendente seguinte.
- **FR-003**: Ao trocar de perfil de hardware durante uma execução, o sistema MUST encerrar completamente o container do perfil anterior — liberando seus recursos de CPU/RAM — antes de criar o container do próximo perfil.
- **FR-004**: O sistema MUST registrar, de forma auditável (log estruturado), o início e o fim de cada container de execução, permitindo confirmar posteriormente que não houve sobreposição entre containers de perfis diferentes.
- **FR-005**: A documentação de uso do framework (quickstart/README relevante) MUST conter um aviso explícito, visível antes das instruções de execução, recomendando que processos pesados do host sejam fechados durante a coleta de métricas.

### Key Entities

- **Execução de Benchmark** (fluxo já existente desde a US-10, `BenchmarkExecutor.execute_all`/`_run_profile_cells`): processa a matriz modelo × perfil × prompt × N de forma sequencial. Esta US formaliza e valida — via testes e logs auditáveis — que essa sequencialidade garante isolamento de recursos entre células e entre perfis, sem introduzir nova entidade de dados.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em 100% das execuções de benchmark com 2 ou mais perfis de hardware, os logs de início/fim de container não mostram nenhuma sobreposição temporal entre containers de perfis diferentes.
- **SC-002**: Em 100% das execuções, o intervalo de tempo entre o fim do processamento de uma célula e o início da célula seguinte não inclui nenhum container de um perfil diferente ainda ativo.
- **SC-003**: Um usuário lendo a documentação de uso do framework, antes de iniciar sua primeira execução, encontra o aviso sobre processos pesados do host sem precisar procurar em outras fontes.

## Assumptions

- A execução estritamente sequencial entre perfis de hardware (nunca dois containers restritos simultâneos) já foi implementada na US-10 (decisão tomada em `/speckit-clarify` daquela US) — esta US formaliza esse comportamento com testes/validação dedicados e cobre a lacuna documental (aviso sobre processos do host) que ainda não existia.
- A granularidade de reuso do container entre células do mesmo perfil (um container atende várias repetições antes de ser encerrado, em vez de um container por célula individual) é uma decisão já registrada como pendente de revisão na US-11 — está deliberadamente **fora do escopo** desta US (ver Clarifications). Esta US assume essa granularidade como está hoje e foca exclusivamente em garantir ausência de concorrência entre perfis.
- Sem interface frontend nesta US — validação e documentação no backend, consistente com as demais US implementadas via SDD neste projeto.
- O aviso sobre processos pesados do host (FR-005) é uma adição de documentação (quickstart/README), não um mecanismo técnico de enforcement (o sistema não impede nem detecta automaticamente se o usuário está com outros processos pesados abertos).
