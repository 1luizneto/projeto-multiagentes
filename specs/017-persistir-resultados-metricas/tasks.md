---
description: "Task list (reconstrução retroativa) for US-17 — Persistir Resultados de Métricas"
---

# Tasks: Persistir Resultados de Métricas

**Input**: Design documents from `specs/017-persistir-resultados-metricas/`

**Nota**: Implementada por Arthur Taveira sem Spec Kit. Tasks reconstruídas retroativamente a partir de `Backend/benchmarks/models/execution.py` e `benchmark_executor.py` — todas já concluídas. Esta US se sobrepõe parcialmente com o trabalho de US-10 (Luiz, já documentado em `specs/010-iniciar-execucao-benchmark/`) — as tasks abaixo cobrem especificamente a parte de **esquema de persistência** (o critério de aceite desta US), não o motor de execução em si.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: User Story 1 — Armazenar todas as N repetições individualmente (Priority: P1)

### Implementação — US1

- [X] T001 [US1] `Backend/benchmarks/models/execution.py`: model `Execution` — `attempt_number`, sem nenhum campo agregado (média/mediana) no schema
- [X] T002 [US1] `Backend/benchmarks/services/benchmark_executor.py`: `prepare_executions` — monta a matriz completa (perfil × modelo × prompt × tentativa) e usa `Execution.objects.bulk_create` (1 registro por combinação, incluindo todas as N tentativas) (depende de T001)

### Testes — US1

- [X] T003 [P] [US1] `test_prepare_executions_creates_bulk` (`Backend/tests/benchmarks/test_executor.py`)
- [X] T004 [P] [US1] `test_prepare_executions_creates_full_matrix_with_profiles`

**Checkpoint**: N repetições configuradas geram exatamente N registros `Execution`.

---

## Phase 2: User Story 2 — Referenciar config, perfil, modelo+versão, prompt e repetição (Priority: P1)

### Implementação — US2

- [X] T005 [US2] `Backend/benchmarks/models/execution.py`: FKs `benchmark` (→ `BenchmarkConfig`, `CASCADE`), `model` (→ `SlmModel`, `PROTECT`), `hardware_profile` (→ `HardwareProfile`, `SET_NULL`, nullable), `prompt` (→ `TextPrompt`, `CASCADE`) (depende de T001)

### Testes — US2

- [X] T006 [P] [US2] Cobertura implícita via testes de US-02/US-03 (`hardware_profiles`) que exercitam a preservação de `Execution` após exclusão de perfil (`on_delete=SET_NULL`)

**Checkpoint**: Todo `Execution` referencia corretamente config/modelo/perfil/prompt/repetição, mesmo após exclusão de entidades relacionadas.

---

## Phase 3: User Story 3 — Esquema permitir exportação futura em CSV/JSON (Priority: P2)

### Implementação — US3

- [X] T007 [US3] `Backend/benchmarks/serializers/execution_serializer.py`: `ExecutionSerializer` — contrato JSON plano, sem campos opacos (depende de T001, T005)

### Testes — US3

- [X] T008 [P] [US3] `test_execution_serializer_includes_hardware_profile`
- [X] T009 [P] [US3] `test_execution_serializer_handles_null_profile`

**Checkpoint**: Esquema serializável diretamente em JSON, sem transformação de dados opacos.

---

## Notas

- Todas as 9 tasks acima já estavam concluídas antes desta documentação retroativa ser escrita.
- Exportação CSV/JSON em si (endpoints de export de resultados) é escopo de US-18/US-19 — fora desta lista, ver spec.md Assumptions.
