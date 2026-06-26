# Feature Specification: Criar Perfil de Hardware

**Feature Branch**: `feature-US1-Criar_Perfil_de_Hardware`

**Created**: 2026-06-25

**Status**: Draft

**Input**: User description: "US-01: Criar perfil de Hardware — Como usuário do framework, quero criar um perfil de hardware com nome, número de vCPUs e quantidade de RAM, para simular um dispositivo edge específico nos testes."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Criar Perfil de Hardware (Priority: P1)

O pesquisador do framework deseja registrar um novo perfil de hardware informando nome,
número de vCPUs e quantidade de RAM, para representar um dispositivo edge a ser simulado.
O sistema valida as informações, rejeita entradas inválidas ou duplicadas com mensagem
clara, e persiste o registro para uso nos benchmarks.

**Why this priority**: Sem perfis de hardware cadastrados não é possível iniciar nenhuma
simulação ou benchmark de SLMs. Esta é a funcionalidade-base de todo o fluxo de
experimentos do framework.

**Independent Test**: O usuário cria um perfil "2cpu-1gb" com 2 vCPUs e 1 GB de RAM
e verifica que o perfil passa a constar na lista de perfis disponíveis. Isso entrega
valor imediato e isolado: o sistema é capaz de armazenar e recuperar configurações de
hardware sem depender de nenhuma outra funcionalidade.

**Acceptance Scenarios**:

1. **Given** nenhum perfil existe, **When** o usuário cria um perfil com nome "2cpu-4gb", 2 vCPUs e 4 GB de RAM, **Then** o sistema confirma o registro e o perfil aparece na listagem de perfis disponíveis.
2. **Given** um perfil "4cpu-2gb" já existe, **When** o usuário tenta criar outro perfil com o mesmo nome, **Then** o sistema rejeita a operação com mensagem de erro identificando que o nome já está em uso.
3. **Given** o formulário de criação está sendo preenchido, **When** o usuário informa vCPUs com valor negativo (-1), **Then** o sistema bloqueia a operação com mensagem de validação específica para o campo vCPUs.
4. **Given** o formulário de criação está sendo preenchido, **When** o usuário informa RAM com valor não-numérico ("abc"), **Then** o sistema bloqueia a operação com mensagem de validação específica para o campo RAM.
5. **Given** nenhum perfil existe, **When** os 6 perfis-base do projeto são criados sequencialmente (2cpu-1gb, 2cpu-2gb, 2cpu-4gb, 4cpu-1gb, 4cpu-2gb, 4cpu-4gb), **Then** todos os 6 são persistidos sem erros e aparecem na listagem.

---

### User Story 2 - Listar Perfis de Hardware Disponíveis (Priority: P2)

O pesquisador deseja consultar todos os perfis de hardware cadastrados no sistema para
saber quais ambientes de simulação estão disponíveis antes de iniciar um experimento.

**Why this priority**: A listagem é pré-requisito para qualquer funcionalidade que precise
selecionar um perfil (associação a experimentos, escolha de ambiente de simulação). Depende
de US1 estar implementada e entrega visibilidade sobre o estado do sistema.

**Independent Test**: Após a criação dos 6 perfis-base, o usuário consulta a lista e
visualiza os 6 perfis com seus respectivos atributos (nome, vCPUs, RAM).

**Acceptance Scenarios**:

1. **Given** 3 perfis foram criados, **When** o usuário solicita a listagem, **Then** os 3 perfis são retornados com nome, número de vCPUs e quantidade de RAM de cada um.
2. **Given** nenhum perfil existe, **When** o usuário solicita a listagem, **Then** o sistema retorna uma lista vazia sem erro.

---

### Edge Cases

- O que acontece quando vCPUs é informado como 0? → Deve ser bloqueado; o mínimo aceito é 1 vCPU.
- O que acontece quando `seed_hardware_profiles` é executado mais de uma vez? → O comando é idempotente: verifica se cada perfil-base já existe e pula os existentes, criando apenas os ausentes. Nenhum erro é lançado nem perfil existente é alterado.
- O que acontece quando RAM é informada como 0? → Deve ser bloqueado; o mínimo aceito é 1 MB (ou 1 GB, conforme unidade informada).
- O que acontece quando o nome contém espaços ou caracteres especiais além de hífens? → O sistema rejeita com mensagem indicando o formato aceito (letras minúsculas, números e hífens).
- O que acontece quando nomes diferem apenas em maiúsculas (ex: "2CPU-1GB" vs "2cpu-1gb")? → A verificação de unicidade é case-insensitive; ambos são considerados o mesmo nome e o segundo é rejeitado.
- O que acontece quando RAM é fornecida sem unidade? → O sistema rejeita a entrada solicitando que a unidade (MB ou GB) seja especificada.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir o registro de um perfil de hardware contendo: nome (texto, identificador único do perfil), vCPUs (número inteiro) e RAM (número com unidade: MB ou GB).
- **FR-002**: O sistema MUST rejeitar a criação de um perfil cujo nome já exista no sistema (comparação case-insensitive), retornando mensagem de erro que identifica o campo e a causa do conflito.
- **FR-003**: O sistema MUST rejeitar valores não-numéricos para os campos vCPUs e RAM, retornando mensagem de validação específica por campo.
- **FR-004**: O sistema MUST rejeitar valores zero ou negativos para os campos vCPUs e RAM, retornando mensagem de validação específica por campo.
- **FR-005**: O sistema MUST rejeitar nomes de perfil que contenham caracteres além de letras minúsculas, números e hífens, retornando mensagem que descreve o formato aceito.
- **FR-006**: O sistema MUST persistir o perfil criado de forma durável, de modo que o registro sobreviva a reinicializações do sistema.
- **FR-007**: O sistema MUST disponibilizar a listagem de todos os perfis de hardware cadastrados (incluindo perfis-base e quaisquer perfis adicionais criados pelo usuário), expondo nome, vCPUs e RAM de cada perfil, ordenados alfabeticamente pelo nome.
- **FR-008**: O sistema MUST registrar em log estruturado cada operação de criação de perfil — incluindo tentativas rejeitadas — com: timestamp, nome do perfil tentado, resultado (sucesso ou motivo da rejeição).
- **FR-009**: Os 6 perfis-base do projeto (2cpu-1gb, 2cpu-2gb, 2cpu-4gb, 4cpu-1gb, 4cpu-2gb, 4cpu-4gb) MUST poder ser criados via Django management command (`seed_hardware_profiles`) sem erros.

### Key Entities

- **Perfil de Hardware**: Representa a configuração de recursos de um dispositivo edge simulado. Atributos: nome (identificador único, slug-format), vCPUs (inteiro positivo), ram_mb (inteiro positivo, armazenado em MB; entrada aceita MB ou GB e é convertida), data de criação. Exibição da RAM: convertida automaticamente para a unidade mais legível (valores ≥ 1024 MB exibidos em GB). Não possui relacionamentos com outras entidades nesta US.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A criação de um perfil de hardware com dados válidos conclui com confirmação em menos de 2 segundos a partir do envio da solicitação.
- **SC-002**: 100% das tentativas de criação com dados inválidos (nome duplicado, valores negativos, valores não-numéricos, formato de nome inválido) são rejeitadas com mensagem de erro que identifica o campo e o motivo.
- **SC-003**: Nenhuma duplicata de nome de perfil pode existir no sistema após qualquer sequência de operações de criação, incluindo tentativas concorrentes.
- **SC-004**: Os 6 perfis-base são criados com sucesso em operação de inicialização automatizada, sem intervenção manual, em qualquer ambiente corretamente configurado.
- **SC-005**: A listagem de perfis retorna todos os perfis cadastrados sem omissões, verificado com 0, 1 e 6 perfis presentes no sistema.

## Clarifications

### Session 2026-06-25

- Q: Como devem ser criados os 6 perfis-base (FR-009)? → A: Django management command (`python manage.py seed_hardware_profiles`)
- Q: Como a RAM é armazenada e exibida? → A: Armazenada em MB (inteiro); exibida convertida automaticamente (≥1024 MB → GB)
- Q: O que acontece se o command de seeding rodar duas vezes? → A: Idempotente — pula perfis já existentes, cria só os ausentes. Usuários podem criar perfis adicionais além dos 6 padrões.

## Assumptions

- O escopo desta US cobre apenas o backend: criação e listagem de perfis via interface de dados (sem frontend ou interface visual nesta iteração).
- Não há autenticação ou controle de acesso nesta US; qualquer operador com acesso ao sistema pode criar e listar perfis.
- Operações de edição e exclusão de perfis de hardware estão fora do escopo desta US.
- A integração dos perfis com o sistema de simulação Docker/cgroups está fora do escopo desta US; os perfis são persistidos mas não utilizados para configurar contêineres ainda.
- Os perfis-base são criados via Django management command (`python manage.py seed_hardware_profiles`), não de forma automática na inicialização do sistema.
- A unidade de RAM pode ser informada em MB ou GB; o sistema converte e armazena sempre em MB (inteiro). Na exibição, converte automaticamente: valores ≥ 1024 MB são mostrados em GB.
- Não há limite superior definido para vCPUs ou RAM nesta US; qualquer valor inteiro positivo é aceito.
