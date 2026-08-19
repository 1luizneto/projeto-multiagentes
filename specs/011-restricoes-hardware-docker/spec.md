# Feature Specification: Aplicar Restrições de Hardware via Docker

**Feature Branch**: `011-restricoes-hardware-docker`

**Created**: 2026-08-11 (documentação retroativa — implementado antes desta data)

**Status**: Implemented — documentação SDD escrita depois da implementação (feita por Arthur Taveira, sem seguir o processo Spec Kit), a pedido do usuário, pra preencher a lacuna de rastreabilidade em `specs/`.

**Input**: User description: "US-11 — Aplicar restrições de hardware via Docker. Como sistema, quero aplicar as restrições de CPU/RAM do perfil via Docker, para simular fielmente o hardware edge. Critérios de aceitação (Backlog Edge AI PDF, EP-03/US-11): (1) As flags --cpus e --memory (ou docker update) são aplicadas conforme o perfil; (2) O limite de memória é efetivamente imposto pelo cgroup (verificável); (3) Casos de swap/OOM provocados pelo limite são detectados e registrados; (4) O container é derrubado e limpo ao fim de cada célula."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Simular fielmente o hardware edge de um perfil (Priority: P1)

O framework precisa medir modelos SLM sob restrições reais de CPU/RAM equivalentes a um dispositivo edge (ex.: 2 vCPUs / 2GB), não no hardware irrestrito da máquina que roda o benchmark. Toda inferência precisa acontecer dentro de um container Docker cujos limites de CPU e memória batem exatamente com o perfil de hardware selecionado.

**Why this priority**: É o núcleo de valor da US e pré-requisito de toda a Constitution (Princípio IV — Simulação Reproduzível via Docker + cgroups). Sem isso, US-10 (iniciar execução) não tem como simular hardware restrito de verdade.

**Independent Test**: Criar um container com um perfil de hardware (ex.: 2 vCPUs, 2048MB) e inspecionar os limites reais impostos pelo Docker (`nano_cpus`, `mem_limit`) batendo com o perfil.

**Acceptance Scenarios**:

1. **Given** um perfil de hardware com `cpu=2.0` e `memoria_mb=2048`, **When** um container é criado a partir desse perfil, **Then** o container é criado com `nano_cpus=2_000_000_000` e `mem_limit="2048m"`.
2. **Given** um perfil com `permite_swap=False`, **When** o container é criado, **Then** `memswap_limit` é igual a `mem_limit` (sem swap adicional além do limite de memória).
3. **Given** um perfil com `permite_swap=True`, **When** o container é criado, **Then** `memswap_limit` é o dobro de `mem_limit`.

---

### User Story 2 - Detectar quando o limite de memória mata o processo (Priority: P1)

Quando um modelo excede o limite de RAM do perfil, o container é morto pelo cgroup (OOM killer) — o sistema precisa detectar isso de forma confiável, sem confundir com uma falha genérica de inferência.

**Why this priority**: Sem essa detecção, uma falha por hardware insuficiente (esperada em perfis edge pequenos) seria indistinguível de um bug de código — informação essencial para a análise de resultados e para o tratamento de falhas (US-12).

**Independent Test**: Rodar um container com um comando que estoura o limite de memória do perfil; verificar que `verificou_oom()` retorna `True` após o container morrer.

**Acceptance Scenarios**:

1. **Given** um container cujo processo excedeu o `mem_limit` do perfil, **When** o container é consultado após terminar, **Then** `container.attrs["State"]["OOMKilled"]` é `True` e isso é exposto via `ExecutorDeContainer.verificou_oom(container)`.

---

### User Story 3 - Garantir que nenhum container restrito sobra rodando (Priority: P2)

Containers restritos precisam ser limpos de forma confiável, mesmo quando a célula termina com erro — para não deixar processos órfãos consumindo recursos do host entre execuções.

**Why this priority**: Vazamento de containers degradaria a máquina do usuário ao longo de um benchmark longo (múltiplos perfis/modelos), mas não é o valor central da US (que é a restrição de recursos em si).

**Independent Test**: Rodar um container (via `rodar_container`/`iniciar_servico_restrito`) que levanta uma exceção durante o uso; verificar que o container é parado e removido mesmo assim (bloco `finally`).

**Acceptance Scenarios**:

1. **Given** um bloco `with executor.rodar_container(...)` ou `with executor.iniciar_servico_restrito(...)`, **When** uma exceção é levantada dentro do bloco, **Then** o container é parado (se ainda rodando) e removido (`remove(force=True)`) de qualquer forma.

---

### Edge Cases

- O Docker não está rodando no host: `ExecutorDeContainer.__init__` levanta exceção explícita ("Docker não está rodando no seu PC") antes de tentar qualquer operação de container.
- A porta publicada do container de serviço restrito (`iniciar_servico_restrito`) ainda não está disponível logo após o container subir (condição de corrida real do Docker Desktop): `obter_porta_publicada` retenta com backoff fixo (5 tentativas, 0.5s de intervalo) antes de desistir com erro explícito.
- Erro ao limpar um container (`stop`/`remove` falha): a limpeza é best-effort — logga um `warning` e não propaga a exceção, para não mascarar o erro original que estava sendo tratado no bloco `finally`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST criar containers Docker com limite de CPU (`nano_cpus`, derivado de `perfil.cpu`) e limite de memória (`mem_limit`, derivado de `perfil.memoria_mb`) — implementado em `ExecutorDeContainer.rodar_container`/`iniciar_servico_restrito`.
- **FR-002**: O sistema MUST impedir uso de swap além do limite de memória quando o perfil não permite swap (`memswap_limit == mem_limit`), e permitir o dobro do limite quando o perfil permite.
- **FR-003**: O sistema MUST detectar quando um container morreu por OOM, consultando `container.attrs["State"]["OOMKilled"]` via Docker SDK.
- **FR-004**: O sistema MUST garantir que todo container criado (one-shot via `rodar_container`, ou de longa duração via `iniciar_servico_restrito`) seja parado e removido ao final do seu uso, mesmo em caso de exceção.
- **FR-005**: O sistema MUST detectar, antes de qualquer operação, se o Docker não está disponível no host, e falhar de forma explícita e imediata (não silenciosa).

### Key Entities

- **ExecutionLog** (`execucao_benchmark.models.ExecutionLog`): entidade de dados existente no schema (FK pra `HardwareProfile`, campos `container_id`, `exit_code`, `oom_killed`, `cgroup_memory_limit_bytes`, `duration_seconds`, `logs`) — **ver Assumptions**: não é populada pelo fluxo de execução real hoje (US-10/US-11b/US-12 tratam OOM diretamente via `verificou_oom()` + tag `"(OOM)"` em `Execution.error`, sem persistir em `ExecutionLog`).
- **HardwareSimples** (dataclass, não persistida): `cpu`, `memoria_mb`, `permite_swap` — representação simplificada de `HardwareProfile` usada só pela camada de execução de container.
- **ResultadoExecucao** (dataclass, não persistida): resultado de uma execução one-shot via `rodar_container`/`executar_tarefa` (`container_id`, `codigo_saida`, `morreu_por_falta_de_memoria`, `logs`, `tempo_execucao`) — usado pelo caminho legado de job one-shot, não pelo caminho real de execução de benchmark (que usa `iniciar_servico_restrito`, container de longa duração).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dos containers criados para rodar inferência têm limites de CPU/RAM efetivamente aplicados pelo cgroup do Docker, verificáveis via `docker inspect`/`container.attrs`.
- **SC-002**: Um processo que excede o limite de memória do perfil é detectado como OOM em até 1 consulta ao estado do container após ele terminar (sem depender de parsing de logs).
- **SC-003**: 0% de containers restritos remanescentes no host após uma execução (bem-sucedida ou com erro) — confirmado pela suíte de testes (`execucao_benchmark/tests.py`, mocks de `stop`/`remove`).

## Assumptions

- **`ExecutionLog` não é usado no fluxo real (achado durante a documentação retroativa)**: o model existe no schema desde a implementação original da US-11, mas nenhum código de produção (`benchmark_executor.py`, `services.py` de `execucao_benchmark`) cria uma instância dele — `grep` por `ExecutionLog.objects.create` no código de produção não retorna nenhum resultado. A detecção/registro de OOM exigida pelo critério de aceite **é** satisfeita, mas por outro caminho: `verificou_oom()` (booleano, consultado ao vivo) + a tag `"(OOM)"` gravada em `Execution.error` (US-12), não por persistência em `ExecutionLog`. Isso é aceitável frente ao critério de aceite (que não exige uma tabela específica), mas é uma divergência entre o schema modelado e o fluxo real que vale registro para quem for mexer nessa área depois.
- **Container por perfil, não por célula (evolução via US-10/US-11b)**: o critério de aceite original diz "o container é derrubado e limpo ao fim de cada célula". A implementação evoluiu (US-10/US-11b, depois desta US) para reaproveitar um único container por perfil de hardware ao longo de todas as suas células (mais eficiente — evita recriar o container e reiniciar o modelo do zero a cada célula), derrubando-o só ao fim do processamento do perfil inteiro ou quando um reinício é forçado (OOM/timeout, US-12). A garantia de limpeza (FR-004) continua válida — só a granularidade de "quando" mudou.
- **Comando implícito no container de longa duração**: `iniciar_servico_restrito` não recebe um `comando` que termina sozinho — o container roda o `ollama serve` padrão da imagem `ollama/ollama` até ser explicitamente parado pelo `with`, diferente do `rodar_container` (job one-shot, usado hoje só por `executar_tarefa`, que não é chamado por nenhum fluxo real do sistema).
