# Feature Specification: Tratar Falhas Durante a Execução

**Feature Branch**: `012-tratar-falhas-execucao`

**Created**: 2026-07-29

**Status**: Draft

**Input**: User description: "US-12 — Tratar falhas durante a execução. Como sistema, quero tratar falhas durante a execução, para que um erro pontual não invalide a bateria inteira. Critérios de aceitação (Backlog Edge AI PDF, EP-03/US-12): (1) Falhas de OOM, timeout ou modelo que não carrega são capturadas; (2) A célula que falhou é registrada com o motivo, e a execução continua nas demais; (3) O relatório final distingue células bem-sucedidas, puladas e falhadas."

## Clarifications

### Session 2026-07-29

- Q: Qual deve ser a duração do timeout fixo de inferência (FR-001)? → A: 120 segundos — folga generosa para hardware restrito (perfis edge de 2 vCPU/2GB) e respostas longas, evitando falsos positivos.
- Q: Como representar a categoria da falha no modelo de dados (FR-004/FR-005)? → A: Reaproveitar o status `TIMEOUT` já existente, adicionar um novo status `SKIPPED` para células puladas; OOM e falha de carregamento de modelo continuam como `FAILED`, com a categoria identificada por um motivo estruturado e consistente no campo de motivo já existente (sem novos valores de status para cada uma).
- Q: Após um timeout, o container restrito compartilhado do perfil deve ser recriado antes da próxima célula (FR-007)? → A: Sim, sempre recriar (restart) o container após qualquer timeout, mesmo que isso force a próxima célula do perfil a ser cold start novamente — prioriza evitar falhas em cascata por estado corrompido em vez de preservar o warm state.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Um modelo travado não trava a bateria inteira (Priority: P1)

Durante uma execução de benchmark, um dos modelos fica sem responder (trava, entra em loop, ou o daemon simplesmente não retorna). Hoje isso trava a execução inteira indefinidamente, pois nenhuma chamada de inferência tem limite de tempo. O sistema precisa detectar essa situação, marcar apenas aquela célula como falha por timeout, e seguir para as próximas células e perfis normalmente.

**Why this priority**: É o núcleo do valor da US — sem isso, "um erro pontual invalida a bateria inteira", exatamente o problema que a US existe para resolver. É também o único dos três tipos de falha (OOM, timeout, modelo não carrega) que hoje não tem nenhum tratamento no código.

**Independent Test**: Rodar um benchmark com N≥2 células onde uma delas usa um modelo que nunca responde (simulável via mock/stub que bloqueia indefinidamente); verificar que a execução termina, a célula travada aparece como falha por timeout, e as demais células foram processadas normalmente.

**Acceptance Scenarios**:

1. **Given** um benchmark em execução com uma célula cujo modelo não responde dentro do tempo máximo definido, **When** o tempo máximo é excedido, **Then** a célula é marcada como falha por timeout, com o motivo registrado, e a execução segue para a próxima célula pendente.
2. **Given** uma célula que falhou por timeout, **When** a execução do perfil continua, **Then** o container restrito do perfil é recriado antes da próxima célula, garantindo que nenhum resíduo da chamada travada anterior afete o processamento seguinte.

---

### User Story 2 - Distinguir células bem-sucedidas, puladas e falhadas no relatório final (Priority: P2)

Hoje, uma célula pulada (ex.: prompt multimodal atribuído a um modelo somente-texto, marcado como "pulável") é registrada com o mesmo status de uma célula bem-sucedida — a única diferença fica escondida dentro de um campo de métricas. Ao final da execução, o usuário não consegue diferenciar, sem inspecionar cada célula individualmente, quantas rodaram de verdade, quantas foram puladas por incompatibilidade, e quantas falharam.

**Why this priority**: É um critério de aceitação explícito da US e afeta diretamente a confiabilidade da leitura dos resultados — sem isso, uma célula pulada infla artificialmente a contagem de "sucesso". Depende logicamente da US1 existir (mais uma categoria de resultado a ser refletida no relatório), por isso vem em segundo lugar.

**Independent Test**: Rodar um benchmark que contenha ao menos uma célula pulável (modelo texto + prompt multimodal), uma célula que conclui normalmente e uma célula que falha; consultar o resumo/relatório final e confirmar que as três categorias aparecem com contagens separadas.

**Acceptance Scenarios**:

1. **Given** uma célula com prompt multimodal atribuída a um modelo somente-texto marcada como pulável, **When** a execução processa essa célula, **Then** ela é registrada numa categoria "pulada", distinta de "bem-sucedida" e de "falhada".
2. **Given** um benchmark concluído com uma mistura de células bem-sucedidas, puladas e falhadas, **When** o usuário consulta o relatório/resumo final, **Then** vê contagens separadas para cada uma das três categorias.

---

### User Story 3 - Motivo da falha é claro e identifica a categoria (Priority: P3)

Quando uma célula falha por OOM, por timeout ou porque o modelo não carregou no container restrito, o motivo registrado precisa deixar claro qual dessas categorias ocorreu — não apenas repassar o texto cru de uma exceção genérica. Isso já funciona parcialmente hoje para OOM; esta história formaliza e completa a cobertura para as três categorias.

**Why this priority**: Sem isso, o valor da US1 e da US2 fica parcialmente comprometido — mesmo que a execução continue e a célula termine na categoria "falhada", o usuário não consegue saber *por quê* sem investigar logs brutos. É priorizado por último porque parte do trabalho (OOM) já existe; o esforço remanescente é o menor dos três.

**Independent Test**: Provocar cada uma das três categorias de falha (OOM via perfil com RAM insuficiente, timeout via modelo que não responde, modelo inexistente/não carregável no container restrito) e verificar que o motivo registrado em cada célula identifica corretamente a categoria correspondente.

**Acceptance Scenarios**:

1. **Given** uma célula que estourou o limite de memória do perfil, **When** a falha é registrada, **Then** o motivo identifica claramente que foi um OOM.
2. **Given** uma célula que excedeu o tempo máximo de resposta, **When** a falha é registrada, **Then** o motivo identifica claramente que foi um timeout.
3. **Given** uma célula cujo modelo não pôde ser carregado pelo container restrito, **When** a falha é registrada, **Then** o motivo identifica claramente que foi uma falha de carregamento de modelo, distinta de um erro de inferência genérico.

---

### Edge Cases

- O que acontece quando o container restrito do perfil trava/some no meio do processamento (não é OOM, não é timeout de uma célula específica, mas o próprio serviço para de responder)? A execução deve tratar isso como falha de infraestrutura do perfil, não travar indefinidamente, e seguir para o próximo perfil (comportamento de fallback por perfil já existente deve continuar valendo).
- O que acontece se a mesma célula travada por timeout for a última célula pendente de um perfil? A execução deve encerrar o perfil normalmente e prosseguir para o próximo perfil (ou finalizar o benchmark), sem ciclo de espera adicional.
- O que acontece com uma célula pulada quando o benchmark inteiro só contém células puláveis (nenhuma célula "de verdade" é executada)? O relatório final deve mostrar 100% pulada e 0% bem-sucedida/falhada, sem erro.
- O que acontece quando um timeout ocorre repetidamente para o mesmo modelo em células diferentes dentro do mesmo perfil? Cada ocorrência é uma falha independente, registrada célula a célula — não há bloqueio automático do modelo para as próximas células.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST impor um tempo máximo de espera de 120 segundos para cada chamada de inferência a um modelo; se esse tempo for excedido, a célula correspondente MUST ser marcada como falha por timeout, sem interromper as demais células ou perfis.
- **FR-002**: Uma célula que falhar por timeout MUST NOT ser reexecutada automaticamente (retentar uma chamada que já travou tende a travar novamente e apenas multiplica o tempo perdido).
- **FR-003**: Após qualquer falha de célula (OOM, timeout, falha de carregamento de modelo ou erro genérico de inferência), a execução MUST continuar processando as demais células pendentes do mesmo perfil e dos perfis seguintes, sem interromper o benchmark como um todo.
- **FR-004**: Toda célula falhada MUST ter um motivo registrado que identifique de forma inequívoca a categoria da falha (OOM, timeout, falha de carregamento de modelo, ou erro de inferência genérico). Timeout usa o status dedicado já existente; OOM e falha de carregamento de modelo permanecem sob o status de falha genérico, mas com a categoria identificada de forma estruturada e consistente no motivo registrado — não apenas o texto cru de uma exceção interna.
- **FR-005**: Uma célula pulada por incompatibilidade (ex.: prompt multimodal em modelo somente-texto marcado como pulável) MUST ser registrada com um status próprio de "pulada", distinto de "bem-sucedida" e de "falhada".
- **FR-006**: O relatório final e o resumo de progresso de um benchmark MUST apresentar contagens separadas para células bem-sucedidas, puladas e falhadas.
- **FR-007**: Após uma célula falhar por timeout dentro de um perfil cuja execução usa um container restrito compartilhado entre células, o sistema MUST recriar (restart) o container/serviço restrito do perfil antes de processar a próxima célula pendente — mesmo que isso implique a próxima célula desse perfil ser tratada como cold start novamente.
- **FR-008**: Quando um modelo não puder ser carregado pelo container restrito durante uma célula (ex.: modelo não presente, corrompido ou incompatível com o runtime), o motivo registrado MUST distinguir explicitamente essa falha de um erro de inferência genérico (ex.: prompt malformado, erro de rede pontual).

### Key Entities

- **Execução de célula (Execution)**: registro de uma repetição individual dentro de um benchmark (modelo × perfil × prompt × tentativa). Já existe no sistema; esta feature adiciona um novo status "pulada" às categorias possíveis de seu status final (bem-sucedida, pulada, falha por timeout — status já existente —, falhada por outros motivos) e garante que, para falhas registradas sob o status genérico de falha (OOM, falha de carregamento de modelo, erro genérico), o motivo identifique a categoria de forma estruturada e consistente.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Num benchmark com múltiplas células em que uma delas trava (não responde), todas as demais células ainda são executadas e persistidas — a execução não fica parada esperando indefinidamente por uma única célula.
- **SC-002**: Ao final de qualquer execução de benchmark, é possível saber, sem inspecionar registros individuais um a um, quantas células foram bem-sucedidas, quantas foram puladas e quantas falharam.
- **SC-003**: Para toda célula falhada, é possível identificar a categoria da falha (OOM, timeout, falha de carregamento de modelo, ou erro genérico) sem precisar ler stack traces ou logs brutos do sistema.
- **SC-004**: Uma célula travada é sempre resolvida (sucesso, pulada ou falha) em até 120 segundos — nenhuma célula permanece indefinidamente em processamento.

## Assumptions

- Esta US define um tempo máximo de espera fixo/interno de 120 segundos para viabilizar a categoria de falha "timeout" exigida pelo critério de aceitação. A US-13 ("Configurar timeout por execução"), já prevista no backlog para o mesmo sprint, é quem torna esse valor configurável pelo usuário — esta US não expõe configuração de timeout na interface/API, apenas garante que a categoria de falha exista e funcione.
- O tratamento de OOM (via detecção de container morto por falta de memória) e o fallback de falha de infraestrutura por perfil (container que não sobe) já existem no sistema; esta US formaliza, testa e completa a cobertura desses casos, sem reimplementá-los do zero.
- "Modelo que não carrega" refere-se a uma falha ocorrida no momento da inferência dentro do container restrito (modelo ausente, corrompido ou incompatível) — não à validação de seleção de modelos feita na configuração do benchmark (US-05), que é anterior à execução.
- Nenhuma nova entidade de persistência é necessária; a feature reutiliza e refina os status e o campo de motivo já existentes no registro de execução de célula.
- Retentativas automáticas continuam válidas apenas para falhas transitórias de inferência que não sejam timeout nem OOM (ex.: erro de rede pontual) — comportamento já existente e fora do escopo de mudança desta US.
- FR-001 (timeout de 120s) aplica-se ao caminho de execução real de um benchmark (`execute_all`/`_run_profile_cells`, contra o container Ollama restrito por perfil) — é o único caminho usado em produção hoje. Um método legado (`execute_next`, chamada avulsa a uma única célula contra o client Ollama global do host, sem perfil) não é exercitado por nenhum fluxo atual do sistema; esta US não estende o timeout a ele.
