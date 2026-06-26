# Feature Specification: Validação de Perfil contra Hardware Real

**Feature Branch**: `feature-US4-Validar_Perfil_Hardware`

**Created**: 2026-06-26

**Status**: Draft

**Input**: User description: "Como usuário, quero que o perfil seja validado contra o hardware real da máquina, para evitar configurar restrições impossíveis de executar."

## Clarifications

### Session 2026-06-26

- Q: Qual o valor da margem de reserva de SO? → A: 10% da RAM total ou 512 MB, o que for maior; definida como constante nomeada no código para permitir ajuste futuro.
- Q: O que acontece se a detecção de hardware falhar? → A: Fail-closed — rejeitar criação com HTTP 503 ("validação de hardware indisponível") e registrar o erro no log.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Criar Perfil com Validação de Hardware (Priority: P1)

Ao criar um perfil de hardware, o sistema verifica automaticamente se os recursos solicitados (vCPUs e RAM) estão dentro da capacidade real disponível no host, descontada uma margem de reserva para o sistema operacional. Se o perfil exceder os recursos disponíveis, o sistema informa o usuário com clareza, indicando os valores reais disponíveis.

**Why this priority**: Segurança fundamental — impede configurações que não podem ser executadas fisicamente no host, o que causaria falhas silenciosas na camada de simulação Docker/cgroups.

**Independent Test**: Pode ser testado independentemente criando um perfil com vCPUs ou RAM acima da capacidade do host e verificando se o sistema responde com a restrição correta e os valores disponíveis.

**Acceptance Scenarios**:

1. **Given** um host com 4 vCPUs e 8 GB de RAM, **When** o usuário cria um perfil com 2 vCPUs e 4 GB, **Then** o perfil é criado com sucesso.
2. **Given** um host com 4 vCPUs e 8 GB de RAM (com margem de reserva de SO aplicada → ex. 7.2 GB utilizáveis), **When** o usuário cria um perfil com 2 vCPUs e 8 GB de RAM, **Then** o sistema rejeita a criação com erro, informando que a RAM utilizável disponível é 7.2 GB.
3. **Given** um host com 4 vCPUs, **When** o usuário cria um perfil solicitando 8 vCPUs, **Then** o sistema rejeita a criação com erro informando que o host possui apenas 4 vCPUs disponíveis.
4. **Given** qualquer perfil válido em termos de formato, **When** o perfil é criado com sucesso (dentro dos limites), **Then** a resposta não contém nenhum campo de alerta de hardware.

---

### User Story 2 - Consultar Recursos Disponíveis do Host (Priority: P2)

O usuário pode consultar os recursos de hardware real disponíveis no host — vCPUs detectadas, RAM total, margem de reserva de SO aplicada e RAM utilizável resultante. Isso permite decisões informadas antes de criar perfis.

**Why this priority**: Complementa a validação — sem esse endpoint o usuário não sabe de antemão quais são os limites, dependendo de tentativa e erro.

**Independent Test**: Pode ser testado independentemente consultando o endpoint sem criar nenhum perfil, validando que os valores refletem o hardware real do host.

**Acceptance Scenarios**:

1. **Given** o sistema em execução em qualquer host, **When** o usuário consulta os recursos disponíveis, **Then** o sistema retorna vCPUs totais, RAM total, margem de reserva aplicada e RAM utilizável (total menos reserva).
2. **Given** o sistema em execução, **When** o usuário consulta os recursos disponíveis, **Then** os valores refletem o hardware real do host, não valores fixos ou estimativas.

---

### Edge Cases

- O que acontece quando a RAM do host é menor do que a margem de reserva mínima?
- Se o sistema não consegue detectar o hardware (ambiente virtualizado com restrições de permissão): rejeita a criação com HTTP 503 e registra o erro no log. O endpoint de consulta também retorna 503 nesse caso.
- O que acontece ao criar um perfil com exatamente o limite máximo utilizável (condição de fronteira)?
- Perfis já criados antes da feature são invalidados retroativamente se o host mudar? (Não — apenas novas criações são validadas.)

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST detectar o número total de vCPUs disponíveis no host no momento da requisição.
- **FR-002**: O sistema MUST detectar a RAM total disponível no host no momento da requisição.
- **FR-003**: O sistema MUST aplicar uma margem de reserva de SO à RAM total, garantindo que nunca seja possível alocar 100% da RAM física em um perfil. A margem é calculada como 10% da RAM total ou 512 MB, o que for maior. Esse valor MUST ser definido como constante nomeada no código (não inline) para permitir ajuste futuro sem alterar a lógica de validação.
- **FR-004**: Ao criar um perfil de hardware, o sistema MUST validar os vCPUs solicitados contra os vCPUs detectados no host.
- **FR-005**: Ao criar um perfil de hardware, o sistema MUST validar a RAM solicitada contra a RAM utilizável do host (RAM total menos margem de reserva).
- **FR-006**: Quando os recursos solicitados excedem a capacidade do host, o sistema MUST rejeitar a criação com erro claro (HTTP 400), incluindo na resposta os valores reais disponíveis.
- **FR-007**: Toda resposta de validação que detectar excesso (erro ou alerta) MUST incluir os valores reais disponíveis: vCPUs do host e RAM utilizável.
- **FR-008**: O sistema MUST expor um endpoint para consulta dos recursos detectados no host, incluindo a margem de reserva aplicada.
- **FR-009**: Toda operação de validação MUST gerar log estruturado (JSON) contendo: nome do perfil, recursos solicitados, recursos detectados, margem de reserva, resultado da validação.
- **FR-010**: Se a detecção de hardware falhar, o sistema MUST retornar HTTP 503 com mensagem indicando que a validação está indisponível, e MUST registrar o erro no log estruturado. Nenhum perfil é criado nessa condição.

### Key Entities

- **HostHardware**: Representa os recursos detectados do host — vCPUs totais, RAM total, margem de reserva de SO, RAM utilizável (derivada: RAM total menos reserva).
- **HardwareProfile**: Entidade existente (US-01); a validação é aplicada no momento da criação usando os dados do HostHardware.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dos perfis com recursos acima da capacidade do host são bloqueados (HTTP 400) antes de chegar à camada de simulação.
- **SC-002**: O usuário recebe os valores reais disponíveis em toda resposta de validação (sucesso ou falha), sem ambiguidade sobre os limites.
- **SC-003**: A margem de reserva de SO é aplicada consistentemente em todas as validações — nenhum perfil pode reclamar 100% da RAM física.
- **SC-004**: A detecção de hardware completa em menos de 1 segundo.

## Assumptions

- A margem de reserva de SO é **10% da RAM total ou 512 MB, o que for maior**. Definida como constante nomeada no código para facilitar ajuste futuro pela equipe sem alterar a lógica de validação.
- A detecção de hardware lê o host real (máquina que executa o framework), não metadados de container ou VM.
- Os valores de hardware são lidos a cada requisição (não cacheados no startup), para refletir condições atuais.
- Sem autenticação nesta US — consistente com a Assumption da US-01.
- Perfis já existentes não são retroativamente invalidados se o hardware do host mudar; a validação se aplica apenas a novas criações.
- Integração com Docker/cgroups está fora do escopo desta US — será tratada no épico de simulação.
- Implementação exclusivamente no backend Django; sem interface frontend nesta US.
- Toda interação ocorre via API REST.
