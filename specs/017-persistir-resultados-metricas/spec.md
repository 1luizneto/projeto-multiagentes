# Feature Specification: Persistir Resultados de Métricas

**Feature Branch**: `017-persistir-resultados-metricas`

**Created**: 2026-08-11 (documentação retroativa — implementado antes desta data)

**Status**: Implemented — documentação SDD escrita depois da implementação (feita por Arthur Taveira, sem seguir o processo Spec Kit), a pedido do usuário.

**Input**: User description: "US-17 — Persistir resultados de métricas. Como sistema, quero persistir todos os resultados de forma estruturada, para permitir análise e reprodutibilidade. Critérios de aceitação (Backlog Edge AI PDF, EP-04/US-17): (1) Todas as N repetições são armazenadas (não apenas médias/medianas); (2) Cada registro referencia config, perfil, modelo+versão, prompt e índice de repetição; (3) O esquema de persistência permite exportação posterior (CSV/JSON)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Armazenar todas as N repetições individualmente (Priority: P1)

Cada repetição de cada célula (modelo × perfil × prompt × tentativa) vira um registro próprio no banco — nunca um agregado calculado antecipadamente. Isso vale tanto para o resultado da execução em si (`benchmarks.Execution`) quanto para as métricas associadas (`OllamaMetric`, `ResourceUsageSample`, US-14/15).

**Why this priority**: É o requisito estrutural de que toda a análise estatística futura (US-20, mediana/IQR/p95) depende — sem os dados crus por repetição, não há distribuição pra analisar, só uma média que já perdeu informação.

**Independent Test**: Preparar um benchmark com N=5 repetições para uma célula; verificar que 5 registros `Execution` distintos são criados (`prepare_executions`), um por `attempt_number`.

**Acceptance Scenarios**:

1. **Given** um benchmark com N repetições configuradas para uma célula (modelo × perfil × prompt), **When** as execuções são preparadas, **Then** exatamente N registros `Execution` são criados, com `attempt_number` de 1 a N.
2. **Given** N repetições executadas com sucesso, **When** consultadas depois, **Then** cada uma tem seu próprio `response_time`/`generated_tokens`/`generated_response`/`metrics`, sem nenhuma agregação prematura.

---

### User Story 2 - Cada registro referenciar config, perfil, modelo+versão, prompt e repetição (Priority: P1)

Todo registro de resultado carrega, de forma rastreável (foreign keys, não texto livre), a configuração de benchmark, o perfil de hardware, o modelo (com sua versão exata) e o prompt usados, além do índice da repetição.

**Why this priority**: É o critério de aceite explícito da US e o que torna os dados reprodutíveis/auditáveis — sem essas referências, um resultado isolado não tem contexto suficiente pra ser interpretado corretamente depois.

**Independent Test**: Consultar um `Execution` qualquer e navegar suas FKs; verificar que benchmark, modelo (com `exact_version`), perfil de hardware e prompt são todos acessíveis e corretos.

**Acceptance Scenarios**:

1. **Given** um `Execution` persistido, **When** suas relações são seguidas, **Then** `benchmark` (config), `model` (com `exact_version`/tag), `hardware_profile`, `prompt` e `attempt_number` estão todos corretamente associados.
2. **Given** um perfil de hardware é excluído depois que benchmarks já o usaram (US-03), **When** os resultados antigos são consultados, **Then** `hardware_profile` vira `NULL` (`on_delete=SET_NULL`) sem apagar o registro do resultado em si — preserva o histórico mesmo com a exclusão do perfil original.

---

### User Story 3 - Esquema permitir exportação posterior em CSV/JSON (Priority: P2)

O esquema de persistência é relacional simples (sem campos binários opacos além de `metrics`, que é um `JSONField` estruturado), o que permite serializar qualquer subconjunto de resultados para CSV ou JSON sem transformação complexa.

**Why this priority**: É um critério de aceite explícito da US, mas o mecanismo de exportação em si (endpoints/comandos de export) é escopo de US-18/US-19 (fora desta US) — aqui só é exigido que o **esquema** seja compatível com esse uso futuro, o que já é o caso hoje.

**Independent Test**: Serializar um `Execution` via `ExecutionSerializer` (já existente, US consumida pela API); verificar que o resultado é um dict plano, diretamente serializável em JSON, sem campos não-serializáveis.

**Acceptance Scenarios**:

1. **Given** um `Execution` com métricas associadas, **When** serializado via `ExecutionSerializer`, **Then** o resultado é um dict JSON-serializável, sem objetos Python opacos.
2. **Given** o schema relacional de `Execution`/`OllamaMetric`/`ResourceUsageSample`, **When** consultado via ORM, **Then** é possível montar uma linha de CSV por repetição juntando esses 3 registros pela chave `execution_id` (texto) — sem exigir transformação de estrutura de dados.

---

### Edge Cases

- Uma célula tem 0 repetições configuradas (`number_of_executions` inválido): bloqueado antes da persistência pela validação de `BenchmarkConfig.clean()` (`number_of_executions < 1` levanta `ValidationError`), não chega a criar registros parciais.
- Uma execução é cancelada no meio do processamento (US-10): as execuções `PENDING`/`RUNNING` restantes viram `CANCELLED`, preservando o histórico das que já haviam completado — não há perda nem reescrita retroativa das já persistidas.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST persistir um registro individual por repetição de cada célula, nunca substituindo registros anteriores por um agregado.
- **FR-002**: O sistema MUST referenciar, em cada registro de resultado, a configuração de benchmark, o modelo (com versão exata), o perfil de hardware e o prompt usados, via chave estrangeira (não texto livre).
- **FR-003**: O sistema MUST registrar o índice da repetição (`attempt_number`) em cada registro.
- **FR-004**: O sistema MUST preservar registros de resultado mesmo quando uma entidade referenciada (perfil de hardware) é excluída depois — sem apagar em cascata o histórico de resultados.
- **FR-005**: O esquema de persistência MUST ser diretamente serializável em formatos estruturados (JSON), sem exigir transformação de dados opacos.

### Key Entities

- **Execution** (`benchmarks.models.Execution`): o registro central de resultado por repetição — FKs pra `BenchmarkConfig`, `SlmModel`, `HardwareProfile` (nullable, `SET_NULL`), `TextPrompt`; `attempt_number`; `generated_response`, `response_time`, `generated_tokens`, `metrics` (JSONField); `status`/`error` (US-12); `is_cold_start` (US-13b).
- **OllamaMetric**/**ResourceUsageSample** (`ollama_metrics`, US-14/15/15b/16): métricas complementares associadas à mesma repetição via `execution_id` (referência textual ao id de `Execution`, não FK direta — ver Assumptions).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das N repetições configuradas geram exatamente N registros `Execution` — nenhuma perdida, nenhuma agregada prematuramente.
- **SC-002**: 100% dos registros de resultado têm suas 4 referências (config, modelo, perfil, prompt) e o índice de repetição preenchidos corretamente.
- **SC-003**: Exclusão de um perfil de hardware não remove nenhum `Execution` histórico que o referenciava (`SET_NULL`, não `CASCADE`).

## Assumptions

- **`execution_id` como texto, não FK direta, entre `ollama_metrics` e `benchmarks.Execution`**: decisão deliberada (documentada no próprio código-fonte, `ollama_metrics/models.py`) para não acoplar o app `ollama_metrics` à estrutura interna do app `benchmarks` — o id de `Execution` (UUID) é armazenado como `CharField` em `OllamaMetric.execution_id`/`ResourceUsageSample.execution_id`. Isso significa que a integridade referencial entre esses dois apps **não é garantida pelo banco** (não há `ON DELETE CASCADE`/`SET_NULL` automático) — é mantida por convenção no código, não pelo schema.
- **Exportação CSV/JSON em si é escopo de US-18/US-19, não desta US**: esta US garante que o esquema já é compatível com exportação (relacional, sem campos opacos), mas não implementa nenhum endpoint ou comando de exportação de resultados — isso é trabalho futuro de outra US do mesmo épico (EP-05, Análise e Relatórios).
- **`ExecutionLog` (execucao_benchmark) não faz parte da cadeia de persistência de resultados usada hoje**: mesma observação já registrada nas US-11/US-14 — o vínculo real de rastreabilidade é `Execution` (benchmarks) + `execution_id` textual em `ollama_metrics`, não `ExecutionLog`.
