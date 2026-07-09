# Feature Specification: Edição de Perfil de Hardware

**Feature Branch**: `feature-US2-Editar_Perfil_de_Hardware`

**Created**: 2026-06-30

**Status**: Draft

**Input**: User description: "vamos fazer a US02 que eh so editar o perfil de hardware entt acho que vai ser mais tranquilo"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Editar Campos de um Perfil Existente (Priority: P1)

O usuário pode alterar o nome, o número de vCPUs e a quantidade de RAM de um perfil de hardware já criado. Todas as validações de formato e de limites do hardware real do host são reaplicadas na edição, da mesma forma que na criação.

**Why this priority**: É o objetivo central da US — sem essa capacidade o usuário precisaria excluir e recriar o perfil para corrigir qualquer valor.

**Independent Test**: Pode ser testado de forma independente editando um perfil existente via API e verificando se os novos valores são persistidos corretamente.

**Acceptance Scenarios**:

1. **Given** um perfil existente com nome "2cpu-2gb", **When** o usuário altera o nome para "2cpu-2gb-v2" e mantém vCPUs e RAM, **Then** o perfil é atualizado com o novo nome e os demais campos permanecem inalterados.
2. **Given** um perfil existente, **When** o usuário altera vCPUs para um valor maior dentro da capacidade do host, **Then** o perfil é atualizado com o novo valor de vCPUs.
3. **Given** um perfil existente, **When** o usuário altera a RAM para um valor dentro da capacidade utilizável do host, **Then** o perfil é atualizado com o novo valor de RAM.
4. **Given** um perfil existente, **When** o usuário altera nome, vCPUs e RAM simultaneamente com valores válidos, **Then** todos os campos são atualizados em uma única operação.
5. **Given** um perfil existente, **When** o usuário envia apenas os campos que deseja alterar (atualização parcial), **Then** apenas os campos enviados são modificados; os demais permanecem inalterados.

---

### User Story 2 - Rejeitar Edição com Dados Inválidos (Priority: P2)

O sistema rejeita tentativas de edição que violem as mesmas regras de validação aplicadas na criação: formato de nome inválido, valores não-numéricos ou negativos, nome duplicado, e recursos que excedam a capacidade real do host.

**Why this priority**: Garante integridade dos dados — um perfil inválido poderia causar falhas silenciosas na simulação Docker.

**Independent Test**: Pode ser testado de forma independente tentando editar um perfil com cada tipo de dado inválido e verificando que o sistema rejeita e retorna mensagem clara.

**Acceptance Scenarios**:

1. **Given** um perfil existente, **When** o usuário tenta renomear para um nome já usado por outro perfil, **Then** a edição é rejeitada com mensagem indicando que o nome já existe.
2. **Given** um perfil existente, **When** o usuário tenta renomear para um nome com formato inválido (letras maiúsculas, espaços, caracteres especiais), **Then** a edição é rejeitada com mensagem de formato inválido.
3. **Given** um perfil existente, **When** o usuário tenta definir vCPUs como zero ou valor negativo, **Then** a edição é rejeitada com mensagem clara.
4. **Given** um perfil existente, **When** o usuário tenta definir RAM superior à capacidade utilizável do host, **Then** a edição é rejeitada informando a RAM utilizável disponível.
5. **Given** um perfil existente, **When** o usuário tenta definir vCPUs superior ao total de vCPUs do host, **Then** a edição é rejeitada informando o total de vCPUs disponíveis.
6. **Given** qualquer edição, **When** a detecção de hardware do host falha, **Then** a edição é rejeitada com indicação de que a validação está temporariamente indisponível (sem alterar o perfil).

---

### User Story 3 - Preservar Resultados de Benchmarks Anteriores (Priority: P3)

A edição de um perfil não altera nem corrompe os resultados de benchmarks já executados que referenciam esse perfil. Os resultados históricos preservam os valores de configuração vigentes no momento da execução.

**Why this priority**: Garante integridade científica — resultados de experimentos passados devem refletir as condições reais em que foram coletados.

**Independent Test**: Pode ser testado de forma independente verificando que registros de execução anteriores ao perfil ainda apresentam os mesmos valores após a edição.

**Acceptance Scenarios**:

1. **Given** um perfil que foi referenciado em execuções anteriores, **When** o usuário edita qualquer campo do perfil, **Then** os registros de execução existentes continuam acessíveis e associados ao perfil.
2. **Given** um perfil editado, **When** o usuário consulta resultados de execuções anteriores ao perfil, **Then** os resultados estão intactos e não foram corrompidos pela edição.

---

### Edge Cases

- O que acontece ao tentar editar um perfil que não existe? → Deve retornar erro indicando que o recurso não foi encontrado.
- O que acontece ao enviar um payload vazio (sem campos para alterar)? → Deve retornar erro de validação indicando que ao menos um campo deve ser fornecido, ou aceitar como no-op, conforme padrão REST adotado pelo projeto.
- O que acontece ao editar o nome de um perfil para o mesmo nome que ele já possui (sem mudança real)? → Deve ser aceito normalmente, pois não viola a unicidade.
- O que acontece se o host mudar de hardware entre a criação e a edição do perfil? → A validação usa o hardware atual do host no momento da edição.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir alterar o nome, o número de vCPUs e a quantidade de RAM de um perfil de hardware existente, identificado pelo seu identificador único.
- **FR-002**: O sistema MUST suportar atualização parcial — o usuário pode enviar apenas os campos que deseja alterar, sem precisar reenviar todos os campos do perfil.
- **FR-003**: O sistema MUST reaplicar a validação de unicidade de nome ao editar: se o novo nome já pertence a outro perfil, a edição MUST ser rejeitada com mensagem clara.
- **FR-004**: O sistema MUST reaplicar a validação de formato de nome: apenas letras minúsculas, números e hífens são aceitos; o nome não pode iniciar ou terminar com hífen.
- **FR-005**: O sistema MUST reaplicar a validação de valores de vCPUs: deve ser um inteiro positivo (mínimo 1).
- **FR-006**: O sistema MUST reaplicar a validação de RAM: deve ser um valor positivo.
- **FR-007**: O sistema MUST reaplicar a validação contra o hardware real do host: vCPUs e RAM solicitados não podem exceder a capacidade disponível (com margem de reserva de SO aplicada à RAM).
- **FR-008**: Quando a edição é rejeitada por excesso de recursos, o sistema MUST informar na resposta os valores reais disponíveis no host (vCPUs totais e RAM utilizável).
- **FR-009**: Se a detecção de hardware do host falhar durante a edição, o sistema MUST rejeitar a operação sem alterar o perfil, retornando indicação de indisponibilidade temporária.
- **FR-010**: A edição de um perfil MUST preservar a integridade dos registros de execução existentes que referenciam esse perfil — nenhum resultado histórico pode ser alterado ou corrompido.
- **FR-011**: Toda operação de edição MUST gerar log estruturado contendo: identificador do perfil, campos alterados (antes e depois), resultado da validação de hardware e resultado final da operação.

### Key Entities

- **HardwareProfile**: Perfil de hardware editável — nome (único, formato slug), vCPUs (inteiro positivo), RAM (valor positivo). Entidade existente desde US-01.
- **HostHardware**: Recursos detectados do host no momento da edição — vCPUs totais, RAM utilizável (total menos margem de reserva de SO). Usada para revalidar os novos valores.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das edições com dados inválidos (formato, unicidade, excesso de recursos) são rejeitadas antes de alterar o banco de dados.
- **SC-002**: 100% das edições válidas resultam em perfil atualizado persistido, verificável na listagem de perfis imediatamente após a operação.
- **SC-003**: A edição de um perfil nunca altera nem remove registros de execução existentes associados a ele.
- **SC-004**: O usuário recebe mensagem clara e os valores reais disponíveis em toda resposta de rejeição por excesso de recursos — sem ambiguidade sobre os limites.
- **SC-005**: A validação de hardware completa em menos de 1 segundo, igual ao padrão estabelecido na US-04.

## Assumptions

- A edição expõe os mesmos campos editáveis da criação: nome, vCPUs e RAM. Campos como `created_at` e `id` são imutáveis.
- O padrão REST adotado para atualização parcial é PATCH (para campos específicos) e PUT (para substituição completa do recurso); ambos aplicam as mesmas validações.
- A margem de reserva de SO para validação de RAM é a mesma definida na US-04: 10% da RAM total ou 512 MB, o que for maior.
- Sem autenticação nesta US — consistente com US-01 e US-04.
- Implementação exclusivamente no backend via API REST; sem interface frontend nesta US.
- "Preservar resultados históricos" significa que os registros de execução existentes (FK para o perfil) não são afetados pela edição — a responsabilidade de snapshot dos valores usados em cada execução será tratada na US de execução (US-10).
- Perfis inexistentes retornam HTTP 404.
