# Feature Specification: Coletar Métricas de Consumo de Recursos

**Feature Branch**: `015-metricas-consumo-recursos`

**Created**: 2026-08-11 (documentação retroativa — implementado antes desta data)

**Status**: Implemented. Gap de integração real (abaixo) identificado na documentação retroativa em 2026-08-11 e **corrigido em 2026-08-17** — ver "✅ Gap Resolvido".

**Input**: User description: "US-15 — Coletar métricas de consumo de recursos. Como sistema, quero coletar RAM pico e CPU% durante a inferência, para avaliar o custo computacional. Critérios de aceitação (Backlog Edge AI PDF, EP-04/US-15): (1) RAM pico e CPU% médio são amostrados durante cada inferência (loop de amostragem via cgroup/docker stats); (2) A frequência de amostragem é suficiente para captar o pico; (3) Os valores são associados à célula e repetição corretas."

## ✅ Gap Resolvido (achado em 2026-08-11, corrigido em 2026-08-17)

O mecanismo de amostragem (`ResourceSampler`) **está implementado e testado com mocks**, mas até 2026-08-17 a configuração real de execução do benchmark (container por perfil, US-10/US-11b) **nunca conseguia coletar uma amostra de verdade**:

- A estratégia `docker_stats` depende de um `container_ref` apontando para o container certo — mas `benchmark_executor.py` nunca passava `container_ref` explicitamente para `medir_recursos_durante`, e cada execução cria um container Ollama com um **ID dinâmico diferente**, então não havia como resolver o container certo.
- O fallback via `psutil` no host procura um processo chamado "ollama" **no host** — mas o Ollama roda **dentro** do container Docker, num namespace de processo separado que o `psutil` do host não enxerga.
- Resultado: `ResourceSampler._resolve_target()` sempre caía em `sampling_method="unavailable"`, e `peak_ram_mb`/`avg_cpu_percent` ficavam `None` em toda execução real.
- **Confirmado empiricamente** durante a documentação retroativa: o log `"Nenhuma fonte de métricas de recursos disponível (nem Docker, nem processo local do Ollama)."` apareceu em toda inferência real durante a validação manual da US-13b (2026-08-11).

**Correção**: `BenchmarkExecutor._run_profile_cells` agora repassa `container.id` (do container Docker recém-criado para o perfil, já disponível no `with executor_container.iniciar_servico_restrito(...) as container:`) como `container_ref` para `_process_task`, que por sua vez o repassa para as duas chamadas de `medir_recursos_durante` (texto e multimodal). Isso permite que `_resolve_target()` resolva `docker_stats` com sucesso no fluxo real, já que `client.containers.get()` aceita tanto nome quanto ID de container. Coberto por `test_process_task_repassa_container_id_real_para_o_resource_sampler` em `Backend/tests/benchmarks/test_executor.py`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Amostrar RAM e CPU durante a inferência, sem travar o fluxo (Priority: P1)

Enquanto uma chamada de inferência ao Ollama está em andamento, o sistema roda um loop de amostragem em paralelo (thread separada), coletando RAM e CPU% em intervalos regulares, sem bloquear a chamada em si.

**Why this priority**: É o mecanismo central da US — sem ele, não há dado de consumo de recursos nenhum pra associar às células.

**Independent Test**: Chamar `medir_recursos_durante(func, ...)` com uma função simulada; verificar que a função é executada normalmente e que o resultado da amostragem é retornado junto.

**Acceptance Scenarios**:

1. **Given** uma função de inferência sendo executada, **When** `medir_recursos_durante` a envolve, **Then** a função roda normalmente (seu resultado é retornado sem alteração) e uma amostragem em paralelo é coletada durante sua execução.
2. **Given** que a função de inferência levanta uma exceção, **When** isso acontece dentro de `medir_recursos_durante`, **Then** a amostragem é finalizada corretamente e a exceção original é repropagada (não mascarada).

---

### User Story 2 - Calcular pico de RAM e média de CPU a partir das amostras (Priority: P1)

A partir das amostras individuais coletadas durante uma inferência, o sistema calcula o pico de RAM (máximo observado) e a média de CPU%.

**Why this priority**: É a métrica de negócio que o usuário efetivamente consulta — amostras brutas sozinhas não respondem "quanto de recurso esse modelo consumiu".

**Independent Test**: Simular uma lista de amostras com valores conhecidos de RAM/CPU; verificar que o pico e a média batem com o cálculo esperado.

**Acceptance Scenarios**:

1. **Given** uma sequência de amostras de RAM, **When** a amostragem é finalizada, **Then** `peak_ram_mb` é o valor máximo observado entre as amostras.
2. **Given** uma sequência de amostras de CPU%, **When** a amostragem é finalizada, **Then** `avg_cpu_percent` é a média aritmética das amostras.
3. **Given** nenhuma fonte de métricas disponível (nem Docker nem processo local encontrado), **When** a amostragem é finalizada, **Then** o resultado retorna `sampling_method="unavailable"` e valores `None`, sem lançar exceção (comportamento que, na configuração atual do sistema, é o caminho executado em toda inferência real — ver Gap Conhecido acima).

---

### User Story 3 - Associar as métricas de consumo à célula e repetição corretas (Priority: P1)

Cada amostragem persistida precisa referenciar exatamente qual célula (modelo × prompt) e qual repetição ela pertence, para permitir cruzar consumo de recursos com latência (US-14) pela mesma chave.

**Why this priority**: Sem essa associação correta, o dado de consumo de recursos não é utilizável de forma confiável na análise — é literalmente um critério de aceite explícito da US.

**Independent Test**: Persistir uma amostragem com um `execution_id`/`repetition_number` específicos; verificar que o registro criado tem exatamente esses valores.

**Acceptance Scenarios**:

1. **Given** o resultado de uma amostragem, um `execution_id` e um `repetition_number`, **When** `registrar_amostragem_recursos` é chamado, **Then** o `ResourceUsageSample` criado tem esses valores associados corretamente.
2. **Given** N repetições da mesma célula, **When** cada uma é amostrada e registrada, **Then** N registros `ResourceUsageSample` distintos são criados (não um agregado).

---

### Edge Cases

- Docker indisponível e nenhum processo "ollama" encontrado no host: `sampling_method="unavailable"`, sem exceção (ver Gap Conhecido — é o caminho real hoje).
- A primeira chamada de `psutil.Process.cpu_percent()` sempre retorna `0.0` (comportamento documentado do `psutil`): mitigado com uma chamada de "prime" antes de iniciar a amostragem de verdade.
- Um processo psutil monitorado morre no meio da amostragem (`psutil.NoSuchProcess`): removido da lista de processos monitorados, sem quebrar o loop.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST amostrar RAM e CPU% em um loop paralelo (thread separada) durante toda a duração de uma chamada de inferência, sem bloquear essa chamada.
- **FR-002**: O sistema MUST calcular o pico de RAM (`peak_ram_mb`, valor máximo) e a média de CPU% (`avg_cpu_percent`) a partir das amostras coletadas.
- **FR-003**: O sistema MUST associar cada amostragem persistida à célula (`execution_id`) e repetição (`repetition_number`) corretas.
- **FR-004**: O sistema MUST repropagar qualquer exceção da função de inferência monitorada, sem mascará-la com um erro de amostragem.
- **FR-005**: O sistema MUST degradar sem quebrar quando nenhuma fonte de métricas de recursos está disponível, retornando `sampling_method="unavailable"` em vez de lançar exceção.

### Key Entities

- **ResourceUsageSample**: uma amostragem de consumo de recursos associada a uma repetição — `peak_ram_mb`, `avg_cpu_percent`, `sample_count`, `sampling_interval_ms`, `sampling_method` (`docker_stats`/`psutil_host`/`unavailable`), `execution_id`, `model_name`, `repetition_number`, `raw_samples` (opcional, JSON).
- **ResourceSampler** (classe de serviço, não persistida): gerencia o loop de amostragem em thread separada, resolve qual fonte usar (`docker_stats` → `psutil_host` → `unavailable`, em ordem de preferência).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Amostragem nunca bloqueia nem atrasa perceptivelmente a chamada de inferência que está sendo monitorada (roda em thread separada, intervalo de 200ms).
- **SC-002**: 100% das amostragens persistidas referenciam corretamente sua célula e repetição.
- **SC-003**: 0% de exceções não tratadas por falta de fonte de métricas disponível.
- **SC-004 (não atingido na configuração atual — ver Gap Conhecido)**: RAM pico e CPU% real deveriam ser coletados em pelo menos uma execução real de benchmark; hoje isso não acontece, pois `sampling_method` sempre resolve para `unavailable`.

## Assumptions

- **Ordem de preferência de fonte de dados**: `docker_stats` (se `OLLAMA_CONTAINER_NAME` estiver configurado e o container existir) tem prioridade sobre `psutil_host` (processo local), que por sua vez tem prioridade sobre `unavailable`. Essa ordem nunca chega a testar `docker_stats`/`psutil_host` com sucesso no fluxo real hoje (ver Gap Conhecido).
- **Intervalo de amostragem fixo em 200ms** (`DEFAULT_SAMPLE_INTERVAL_SECONDS`): considerado "rápido o bastante pra pegar picos curtos" pelo critério de aceite, não configurável nesta US.
- **`raw_samples` só é persistido quando `save_raw_samples=True`** é passado explicitamente para `registrar_amostragem_recursos` — o fluxo real de `benchmark_executor.py` não passa esse parâmetro, então as amostras brutas individuais não ficam persistidas hoje (só os agregados: pico/média).
