# Feature Specification: Exclusão de Perfil de Hardware

**Feature Branch**: `feature-US3-Excluir_Perfil_de_Hardware`

**Created**: 2026-07-08

**Status**: Draft

**Input**: User description: "US-03 — Excluir Perfil de Hardware. Como usuário do framework, quero excluir um perfil de hardware existente, para manter a lista de perfis limpa e organizada. Critérios de aceitação (backlog oficial, EP-01/US-03): (1) É possível excluir um perfil de hardware existente; (2) Deve haver confirmação explícita do usuário antes da exclusão ser efetivada; (3) Excluir um perfil NÃO deve apagar resultados de benchmarks anteriores que utilizaram aquele perfil."

## Clarifications

### Session 2026-07-08

- Q: Como a "confirmação explícita antes da exclusão" (critério do backlog) deve ser implementada, dado que esta US não inclui interface frontend? → A: Confirmação via parâmetro explícito na própria requisição DELETE (ex.: `confirm=true`) — uma única chamada, rejeitada se o parâmetro estiver ausente/inválido.
- Q: `execucao_benchmark.ExecutionLog` possui uma FK real para `HardwareProfile` com `on_delete=CASCADE` (apaga os logs junto com o perfil) — contradiz FR-006. Qual estratégia adotar? → A: Mudar `on_delete` para `SET_NULL` (campo `profile` passa a ser nullable). O registro de execução é preservado com todas as métricas; apenas o vínculo direto ao perfil vira nulo após a exclusão.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Excluir um Perfil Existente (Priority: P1)

O usuário remove definitivamente um perfil de hardware que não é mais necessário, para manter a lista de perfis disponíveis limpa e organizada.

**Why this priority**: É o objetivo central da US — sem essa capacidade, perfis obsoletos ou criados por engano se acumulam indefinidamente na lista.

**Independent Test**: Pode ser testado de forma independente excluindo um perfil existente via API e verificando que ele deixa de aparecer na listagem de perfis.

**Acceptance Scenarios**:

1. **Given** um perfil de hardware existente e não referenciado por nenhuma execução, **When** o usuário solicita e confirma a exclusão, **Then** o perfil é removido e deixa de aparecer na listagem de perfis.
2. **Given** um perfil de hardware existente, **When** o usuário confirma a exclusão, **Then** a operação retorna sucesso e o perfil não pode mais ser recuperado pelo seu identificador.

---

### User Story 2 - Exigir Confirmação Antes de Excluir (Priority: P1)

O sistema exige uma confirmação explícita antes de efetivar a exclusão de um perfil, para evitar que o usuário perca um perfil por engano.

**Why this priority**: É um critério de aceitação explícito do backlog e uma proteção crítica contra perda de dados acidental — sem ela, uma única chamada indevida apaga um perfil permanentemente.

**Independent Test**: Pode ser testado de forma independente tentando excluir um perfil sem enviar a confirmação e verificando que o perfil permanece intacto; em seguida repetindo a chamada com a confirmação e verificando que o perfil é removido.

**Acceptance Scenarios**:

1. **Given** um perfil de hardware existente, **When** o usuário solicita a exclusão sem fornecer a confirmação explícita, **Then** o sistema rejeita a operação, o perfil permanece intacto e uma mensagem indica que a confirmação é necessária.
2. **Given** um perfil de hardware existente, **When** o usuário solicita a exclusão fornecendo a confirmação explícita, **Then** o perfil é removido.

---

### User Story 3 - Preservar Resultados de Benchmarks Anteriores (Priority: P2)

A exclusão de um perfil não apaga nem corrompe os resultados de benchmarks já executados que referenciaram esse perfil no passado.

**Why this priority**: Garante integridade científica — resultados de experimentos passados são um registro histórico que não deve depender da existência contínua do perfil que os originou. É um critério de aceitação explícito do backlog, mas depende de dados de execução que ainda não existem neste app, por isso vem depois das duas histórias centrais de exclusão.

**Independent Test**: Pode ser testado de forma independente associando registros de execução (quando existirem) a um perfil, excluindo o perfil e verificando que os registros de execução permanecem acessíveis e íntegros.

**Acceptance Scenarios**:

1. **Given** um perfil que foi referenciado por execuções de benchmark anteriores (`ExecutionLog`), **When** o usuário exclui o perfil, **Then** os registros de execução existentes continuam acessíveis e íntegros — nenhum é removido junto com o perfil.
2. **Given** um perfil excluído que possuía execuções associadas, **When** o usuário consulta os resultados dessas execuções, **Then** todas as métricas e dados da execução (container, duração, exit code, logs) continuam disponíveis; o vínculo direto ao perfil (`profile`) fica nulo, já que o perfil de origem não existe mais.

---

### Edge Cases

- O que acontece ao tentar excluir um perfil que não existe (id inválido)? → Deve retornar erro indicando que o recurso não foi encontrado.
- O que acontece ao tentar excluir o mesmo perfil duas vezes seguidas? → A segunda tentativa deve retornar erro de recurso não encontrado, pois o perfil já foi removido.
- O que acontece ao excluir um perfil que está referenciado por execuções de benchmark já concluídas? → A exclusão é permitida; os registros de execução (`ExecutionLog`) não são removidos, apenas perdem o vínculo direto com o perfil excluído (ver User Story 3).
- O que acontece se a confirmação for enviada com um valor inválido (nem verdadeiro nem falso)? → A operação é rejeitada como se a confirmação não tivesse sido fornecida.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir a exclusão de um perfil de hardware existente, identificado pelo seu identificador único.
- **FR-002**: O sistema MUST exigir um parâmetro de confirmação explícito (`confirm=true`) na própria requisição de exclusão; a exclusão MUST ser rejeitada se esse parâmetro estiver ausente ou com valor diferente de `true`.
- **FR-003**: Quando a confirmação estiver ausente ou inválida, o sistema MUST retornar uma mensagem clara indicando que a confirmação é obrigatória, sem alterar o perfil.
- **FR-004**: Quando a confirmação for válida, o sistema MUST remover permanentemente o perfil da lista de perfis disponíveis.
- **FR-005**: Ao tentar excluir um perfil inexistente, o sistema MUST retornar erro indicando que o recurso não foi encontrado.
- **FR-006**: A exclusão de um perfil MUST preservar a integridade de quaisquer registros de execução de benchmark (`ExecutionLog`) existentes que o referenciem — nenhum resultado histórico pode ser removido ou corrompido como efeito colateral da exclusão do perfil. A FK de `ExecutionLog.profile` para `HardwareProfile` MUST usar uma estratégia de exclusão que não propague a remoção para os registros de execução (não pode ser `CASCADE`).
- **FR-007**: Toda operação de exclusão (bem-sucedida ou rejeitada) MUST gerar log estruturado contendo: identificador do perfil, nome do perfil, se a confirmação foi fornecida e o resultado final da operação.

### Key Entities

- **HardwareProfile**: Perfil de hardware excluível — nome (único, formato slug), vCPUs (inteiro positivo), RAM (valor positivo). Entidade existente desde US-01. Removido permanentemente do armazenamento quando a exclusão é confirmada.
- **ExecutionLog** (app `execucao_benchmark`, entidade existente desde US-11): registro de uma execução de benchmark, com FK `profile` para `HardwareProfile`. Não é criado nem editado por esta US, mas sua integridade após a exclusão do perfil referenciado é um requisito direto (FR-006).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das tentativas de exclusão sem confirmação explícita são rejeitadas sem alterar o perfil.
- **SC-002**: 100% das exclusões confirmadas resultam na remoção do perfil, verificável pela ausência imediata na listagem de perfis.
- **SC-003**: A exclusão de um perfil nunca remove ou altera registros de execução de benchmark já existentes associados a ele.
- **SC-004**: O usuário recebe mensagem clara sempre que uma exclusão é rejeitada, seja por falta de confirmação ou por perfil inexistente.

## Assumptions

- Sem interface frontend nesta US — implementação exclusiva no backend via API REST, consistente com US-01, US-02 e US-04.
- Sem autenticação nesta US — consistente com as demais US do épico EP-01.
- A UI de confirmação visual (modal, etc.) é responsabilidade da US-23 (telas de gestão de perfis), fora do escopo desta US — ver decisão sobre o mecanismo de confirmação em Clarifications.
- `execucao_benchmark.ExecutionLog` possui uma FK real para `hardware_profiles.HardwareProfile` (consolidada no commit `6e0946b`, que removeu uma duplicação anterior do model). A estratégia de exclusão dessa FK foi decidida em Clarifications: `SET_NULL`. Snapshot de configuração (nome/vCPUs/RAM preservados no próprio `ExecutionLog` mesmo após a exclusão do perfil) fica fora do escopo desta US — é responsabilidade de US-17 (persistir resultados), mesma decisão de "diferir para US futura" já tomada na US-02.
- Perfis inexistentes retornam HTTP 404.
- A exclusão é permanente (hard delete) — soft delete não é exigido pelo backlog e não há requisito de "restaurar" um perfil excluído.
