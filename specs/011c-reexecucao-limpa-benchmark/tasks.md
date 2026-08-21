---

description: "Task list template for feature implementation"
---

# Tasks: Reexecução Limpa de Benchmark

**Input**: Design documents from `/specs/011c-reexecucao-limpa-benchmark/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Escopo**: Backend only (Django/DRF). Sem tasks de frontend.

**Tests**: Incluídos, mesmo critério das features anteriores (US-07, US-20a, US-20b, US-020c, US-022a).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivo diferente, sem dependência de tasks incompletas)
- **[Story]**: US1 ou US2 (spec.md)

## Path Conventions

Toda a feature fica em `Backend/`:
- `Backend/benchmarks/models/execution.py`
- `Backend/benchmarks/models/benchmark_config.py`
- `Backend/benchmarks/migrations/` (nova migração)
- `Backend/benchmarks/services/benchmark_executor.py`
- `Backend/benchmarks/services/comparative_matrix_service.py`
- `Backend/benchmarks/services/quality_judge_service.py`
- `Backend/benchmarks/services/results_export_service.py`
- `Backend/benchmarks/services/benchmark_comparison_service.py` (4 pontos de leitura distintos — `_validate`, `_compare_performance`, `_execution_ids`, e `_model_disk_sizes` — achado F1 do `/speckit-analyze`)
- `Backend/tests/benchmarks/test_model.py`
- `Backend/tests/benchmarks/test_executor.py`
- `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- `Backend/tests/benchmarks/test_quality_judge_service.py`
- `Backend/tests/benchmarks/test_results_export_service.py`
- `Backend/tests/benchmarks/test_benchmark_comparison_service.py`

---

## Phase 1: Setup

- [X] T001 Confirmar branch `011c-reexecucao-limpa-benchmark` / `feature-US20a_20b_20c` ativa e venv de `Backend/` já instalado (reaproveita o venv das features anteriores)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Adicionar os campos novos (`Execution.run_number`, `BenchmarkConfig.current_run_number`) e a property `current_run_executions` — pré-requisito de toda a US1/US2, já que tudo depende de conseguir distinguir/filtrar por rodada.

**⚠️ CRITICAL**: Nenhuma task de US1/US2 deve começar antes desta fase estar completa, incluindo a migração aplicada.

- [X] T002 [P] Teste: `Execution.run_number` e `BenchmarkConfig.current_run_number` existem e têm valor padrão `1` para instâncias criadas sem informar esses campos, em `Backend/tests/benchmarks/test_model.py` (classe `TestBenchmarkConfig` ou nova)
- [X] T003 [P] Teste: `BenchmarkConfig.current_run_executions` devolve só as execuções cujo `run_number` bate com `current_run_number` do benchmark, ignorando execuções de outra rodada (`run_number` diferente) associadas ao mesmo benchmark, em `Backend/tests/benchmarks/test_model.py`
- [X] T004 Implementar os campos `Execution.run_number` (`PositiveIntegerField`, default `1`) e `BenchmarkConfig.current_run_number` (`PositiveIntegerField`, default `1`), e a property `BenchmarkConfig.current_run_executions` (data-model.md), em `Backend/benchmarks/models/execution.py` e `Backend/benchmarks/models/benchmark_config.py` (depends on T002-T003 existirem como testes falhando)
- [X] T005 Gerar a migração (`makemigrations benchmarks`), aplicá-la (`migrate`) e confirmar que T002-T003 passam (depends on T004) — migração `0012_benchmarkconfig_current_run_number_and_more`, 20/20 em `test_model.py`

**Checkpoint**: Campos e migração disponíveis — US1 pode começar.

---

## Phase 3: User Story 1 - Reexecutar um benchmark já concluído sem misturar dados de rodadas diferentes (Priority: P1) 🎯 MVP

**Goal**: `prepare_executions()` cria uma rodada nova (incrementando `current_run_number`) só numa reexecução genuína, nunca na primeira execução; os pontos de leitura mapeados em research.md item 4 passam a usar `current_run_executions` em vez de `benchmark.executions`.

**Independent Test**: Executar um benchmark até a conclusão, reexecutá-lo sem alterar a configuração, e confirmar que (a) a rodada anterior continua no banco intacta, (b) a contagem por célula da rodada atual bate exatamente com `number_of_executions` (SC-001), (c) resultados/matriz/progresso/comparação/avaliação/exportação refletem só a rodada nova, e (d) nenhum outro benchmark é afetado.

### Tests for User Story 1 ⚠️

> Escrever estes testes PRIMEIRO — devem falhar antes de T016-T021.

- [X] T006 [P] [US1] Teste: `prepare_executions()` numa 2ª chamada pra um benchmark que já tem execuções (reexecução genuína) incrementa `current_run_number`, cria as novas execuções com esse `run_number` atualizado, **e a contagem de execuções da rodada atual por célula é exatamente igual a `number_of_executions`** (SC-001 — achado F3 do `/speckit-analyze`, garantia central do bug original: não duplicar/acumular), em `Backend/tests/benchmarks/test_executor.py`
- [X] T007 [P] [US1] Teste: `prepare_executions()` na 1ª chamada pra um benchmark que nunca executou mantém `current_run_number == 1` (não incrementa) — mesmo comportamento de hoje, em `Backend/tests/benchmarks/test_executor.py`
- [X] T008 [P] [US1] Teste: reexecutar um benchmark concluído não apaga nem altera as execuções da rodada anterior — continuam no banco, com o `run_number` antigo, `ResponseEvaluation`/`ResourceUsageSample` associados intactos (FR-004/SC-004), em `Backend/tests/benchmarks/test_executor.py`
- [X] T009 [P] [US1] Teste: `get_progress()` conta só execuções da rodada atual — um benchmark reexecutado não soma o total da rodada anterior ao total/percentual exibido, em `Backend/tests/benchmarks/test_executor.py` (`TestBenchmarkExecutorProgressWithProfiles`)
- [X] T010 [P] [US1] Teste: `generate_results()` (US-20a) agrega estatísticas por célula só com execuções da rodada atual, em `Backend/tests/benchmarks/test_executor.py` (`TestGenerateResultsPorCelula`)
- [X] T011 [P] [US1] Teste: `ComparativeMatrixService.build_matrix()` (US-20c) ignora execuções de rodada anterior ao montar a matriz comparativa, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T012 [P] [US1] Teste: `QualityJudgeService.evaluate_benchmark()`/`_classify()` (US-22) classifica e avalia só execuções da rodada atual — execuções elegíveis de rodada anterior nunca aparecem em `evaluated`/`kept`/`missing_ground_truth`/`not_completed`, em `Backend/tests/benchmarks/test_quality_judge_service.py`
- [X] T013 [P] [US1] Teste: `ResultsExportService` (US-18/US-19) exporta só as execuções da rodada atual, em `Backend/tests/benchmarks/test_results_export_service.py`
- [X] T014 [P] [US1] Teste: `BenchmarkComparisonService` (US-21) — `_validate()`, `_compare_performance()` e `_execution_ids()` (reaproveitada por comparação de recurso e de qualidade) usam só a rodada atual de cada um dos dois benchmarks comparados, em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`
- [X] T015 [P] [US1] Teste: (a) `BenchmarkComparisonService._model_disk_sizes()` (US-16, achado F1 do `/speckit-analyze` — ponto de leitura distinto de `_execution_ids()`, não reaproveita ela) considera só a rodada atual de cada benchmark comparado; (b) reexecutar o benchmark A não altera execuções, avaliações nem métricas do benchmark B (FR-005/SC-005, edge case spec.md, achado F2 do `/speckit-analyze`), em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`

### Implementation for User Story 1

- [X] T016 [US1] Em `prepare_executions()`: incrementar `benchmark.current_run_number` só quando `benchmark.executions.exists()` já for verdadeiro antes da chamada (research.md item 2); usar `benchmark.current_run_number` como `run_number` de todas as execuções criadas na chamada; `benchmark.save()` já existente passa a persistir também o `current_run_number` atualizado, em `Backend/benchmarks/services/benchmark_executor.py` (depends on T004, T006-T008 existirem como testes falhando)
- [X] T017 [US1] Trocar `benchmark.executions` por `benchmark.current_run_executions` em `get_progress()` e `generate_results()`, em `Backend/benchmarks/services/benchmark_executor.py` (depends on T009-T010 existirem como testes falhando)
- [X] T018 [US1] Trocar `benchmark.executions` por `benchmark.current_run_executions` em `ComparativeMatrixService.build_matrix()`, em `Backend/benchmarks/services/comparative_matrix_service.py` (depends on T011 existir como teste falhando)
- [X] T019 [US1] Trocar `benchmark.executions` por `benchmark.current_run_executions` em `QualityJudgeService._classify()`, em `Backend/benchmarks/services/quality_judge_service.py` (depends on T012 existir como teste falhando)
- [X] T020 [US1] Trocar `benchmark.executions` por `benchmark.current_run_executions` no ponto de montagem de resultados de `ResultsExportService`, em `Backend/benchmarks/services/results_export_service.py` (depends on T013 existir como teste falhando)
- [X] T021 [US1] Trocar `benchmark(_a/_b)?.executions` por `.current_run_executions` em `_validate()`, `_compare_performance()`, `_execution_ids()` **e em `_model_disk_sizes()`** (achado F1 do `/speckit-analyze` — 4 pontos de leitura, não 3), em `Backend/benchmarks/services/benchmark_comparison_service.py` (depends on T014-T015 existirem como testes falhando)
- [X] T022 [US1] Rodar `pytest tests/benchmarks/test_model.py tests/benchmarks/test_executor.py tests/benchmarks/test_comparative_matrix_service.py tests/benchmarks/test_quality_judge_service.py tests/benchmarks/test_results_export_service.py tests/benchmarks/test_benchmark_comparison_service.py` e confirmar que T002-T003 e T006-T015 passam (depends on T016-T021) — 129/129 passando

**Checkpoint**: User Story 1 completa e testável de forma independente — MVP alcançado.

---

## Phase 4: User Story 2 - Retomar um benchmark interrompido sem perder progresso (Priority: P2)

**Goal**: Confirmar que retomar um benchmark com células ainda pendentes da rodada atual não cria uma rodada nova nem separa nada — comportamento de não-regressão.

**Independent Test**: Interromper a execução de um benchmark com células ainda pendentes, retomar a execução, e confirmar que nenhuma execução já concluída daquela mesma rodada foi movida para "rodada anterior" ou recriada.

### Tests for User Story 2 ⚠️

- [X] T023 [US2] Teste: um benchmark com execuções `COMPLETED` e `PENDING` (execução interrompida no meio) — disparar a execução de novo (`execute_all`) NÃO incrementa `current_run_number` nem cria execuções novas, apenas continua processando as `PENDING` já existentes da mesma rodada, em `Backend/tests/benchmarks/test_executor.py`

### Implementation for User Story 2

- [X] T024 [US2] Rodar T023 contra a implementação de T016 (que, por só chamar `prepare_executions()` quando não há `PENDING` restante — guarda já existente em `execute_all()` — já deveria preservar esse comportamento) e confirmar que passa sem código adicional; se falhar, ajustar `Backend/benchmarks/services/benchmark_executor.py` (depends on T016, T023)

**Checkpoint**: Todas as user stories completas.

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T025 [P] Rodar a suíte completa (`cd Backend && venv\Scripts\python.exe -m pytest -q`) e confirmar zero regressão — em particular que benchmarks nunca reexecutados (rodada única) continuam se comportando exatamente como antes (contrato interno de `current_run_executions`, ver `contracts/current-run-scoping.md`) — confirmado: 370 passed, 1 xfailed (era 354 passed, 1 xfailed antes desta feature — +16 testes novos, zero regressão)
- [X] T026 Rodar `python manage.py makemigrations --check` e confirmar que nenhuma alteração de modelo ficou fora da migração de T005 — confirmado: "No changes detected"
- [X] T027 Rodar a validação completa de `quickstart.md`: os 4 cenários via testes automatizados equivalentes (depends on T001-T026); checagem manual via Postman/curl fica por sua conta, como de costume — cenário 1 = T006, cenário 2 = T023, cenário 3 = T012, cenário 4 = T011/T014

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências.
- **Foundational (Phase 2)**: Depende do Setup — BLOQUEIA US1 e US2 (campos e migração são a base de tudo).
- **User Story 1 (Phase 3)**: Depende do Foundational. É o MVP.
- **User Story 2 (Phase 4)**: Depende de US1 (T016) — a guarda de não-criar-rodada-nova em resume já é parte da própria implementação de T016, não um código separado.
- **Polish (Phase 5)**: Depende de US1 e US2 completas.

### Within Each User Story

- Testes escritos e falhando antes da implementação (T002-T003 antes de T004; T006-T015 antes de T016-T021; T023 antes de T024).

### Parallel Opportunities

- T002-T003 (mesmo arquivo, casos independentes) podem ser escritos em paralelo entre si.
- T006-T015 (6 arquivos de teste diferentes, um por serviço afetado — T014/T015 no mesmo arquivo mas casos independentes) podem ser escritos em paralelo entre si — é o maior bloco de paralelismo desta feature.
- T025 (Polish, suíte completa) é o único candidato a `[P]` na fase final.

---

## Parallel Example: User Story 1

```bash
# Testes de US1 podem ser escritos em paralelo (um arquivo por serviço afetado):
Task: "Teste prepare_executions() incrementa run_number em test_executor.py"
Task: "Teste build_matrix() ignora rodada anterior em test_comparative_matrix_service.py"
Task: "Teste evaluate_benchmark() ignora rodada anterior em test_quality_judge_service.py"
Task: "Teste ResultsExportService ignora rodada anterior em test_results_export_service.py"
Task: "Teste BenchmarkComparisonService ignora rodada anterior (4 pontos) e isola outros benchmarks em test_benchmark_comparison_service.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 apenas)

1. Phase 1: Setup (T001)
2. Phase 2: Foundational (T002-T005) — CRÍTICO, inclui a migração, bloqueia tudo
3. Phase 3: User Story 1 (T006-T022)
4. **PARAR e VALIDAR**: rodar os cenários 1, 3 e 4 do `quickstart.md` manualmente (reexecutar um benchmark real e conferir resultados/matriz/avaliação/exportação)
5. Esse ponto já é um incremento demonstrável (reexecução limpa funcionando, histórico preservado)

### Incremental Delivery

1. Setup + Foundational → campos e migração disponíveis
2. User Story 1 → testar isoladamente → MVP (reexecução cria rodada nova, serviços passam a filtrar por rodada atual, isolamento entre benchmarks confirmado)
3. User Story 2 → testar isoladamente → confirma que resume não regride
4. Polish (T025-T027) → confirma zero regressão em benchmarks de rodada única (o caso mais comum hoje) e valida o quickstart completo

## Phase 6: Convergence

- [X] T028 Adicionar teste com 3-4 chamadas consecutivas de `prepare_executions()` no mesmo benchmark, confirmando `run_number` incremental a cada rodada e que todas as rodadas anteriores permanecem preservadas e distinguíveis entre si (não só "atual" vs. "uma anterior" genérica) per spec.md Edge Cases ("reexecutado múltiplas vezes seguidas") (partial) — 4 rodadas testadas, ids nunca sobrepõem
- [X] T029 Incluir `"run_number": benchmark.current_run_number` no `extra=` do log `"Iniciando execução do benchmark"` em `Backend/benchmarks/services/benchmark_executor.py` (`execute_all()`, linha ~145) — compromisso já registrado no Constitution Check do plan.md (Princípio III), nunca implementado, per plan.md: "Constitution Check" (partial) — suíte completa: 371 passed, 1 xfailed (era 370), zero regressão
