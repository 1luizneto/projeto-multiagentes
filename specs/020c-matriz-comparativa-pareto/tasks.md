---

description: "Task list template for feature implementation"
---

# Tasks: Matriz Comparativa e Fronteira de Pareto (Dados)

**Input**: Design documents from `/specs/020c-matriz-comparativa-pareto/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Escopo**: Backend only (Django/DRF). Sem tasks de frontend — decisão de escopo registrada em spec.md.

**Tests**: Incluídos, mesmo critério das features anteriores (US-07, US-20a, US-20b, US-022a).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivo diferente, sem dependência de tasks incompletas)
- **[Story]**: US1, US2 ou US3 (spec.md)

## Path Conventions

Toda a feature fica em `Backend/`:
- `Backend/benchmarks/services/analytics_service.py`
- `Backend/benchmarks/services/comparative_matrix_service.py` (novo)
- `Backend/benchmarks/views/benchmark_viewset.py`
- `Backend/tests/benchmarks/test_analytics_io.py`
- `Backend/tests/benchmarks/test_comparative_matrix_service.py` (novo)
- `Backend/tests/benchmarks/test_api.py`

---

## Phase 1: Setup

- [X] T001 Confirmar branch `020c-matriz-comparativa-pareto` / `feature-US20a_20b_20c` ativa e venv de `Backend/` já instalado (reaproveita o venv das features anteriores)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Disponibilizar o agrupamento por combinação modelo × perfil (mais amplo que a "célula" de US-20a, que inclui prompt) — pré-requisito de toda a matriz (US1/US2/US3).

**⚠️ CRITICAL**: Nenhuma task de US1/US2/US3 deve começar antes desta fase estar completa.

- [X] T002 [P] Teste: `AnalyticsService.group_executions_by_model_hardware(executions)` agrupa execuções de vários prompts e repetições numa mesma chave `(model_id, hardware_profile_id)`, mantendo combinações diferentes separadas, em `Backend/tests/benchmarks/test_analytics_io.py`
- [X] T003 Implementar `AnalyticsService.group_executions_by_model_hardware(executions) -> dict[tuple, list[Execution]]` em `Backend/benchmarks/services/analytics_service.py`, ao lado de `group_executions_by_cell` já existente (depends on T002)

**Checkpoint**: Agrupamento por modelo × perfil disponível — US1 pode começar.

---

## Phase 3: User Story 1 - Consultar a matriz comparativa de um benchmark (Priority: P1) 🎯 MVP

**Goal**: `ComparativeMatrixService.build_matrix()` retorna uma célula por combinação modelo × perfil com latência (mediana), qualidade (média, quando avaliada) e recurso (RAM pico), exposta via `GET .../matriz-comparativa/`. `pareto_optimal` ainda não é calculado nesta fase (fica `null` em todas as células — Pareto é US2).

**Independent Test**: Benchmark com 2 modelos × 2 perfis (4 combinações), qualidade avaliada para algumas execuções; consultar a matriz e confirmar que as 4 combinações aparecem com suas métricas disponíveis.

### Tests for User Story 1 ⚠️

> Escrever estes testes PRIMEIRO — devem falhar antes de T009-T010.

- [X] T004 [P] [US1] Teste: `ComparativeMatrixService.build_matrix()` com 2 modelos × 2 perfis retorna exatamente 4 células, cada uma com `latency_seconds_median`, `quality_score_mean` e `resource_peak_ram_mb` corretos (agregados entre todos os prompts/repetições daquela combinação), em `Backend/tests/benchmarks/test_comparative_matrix_service.py` (novo arquivo)
- [X] T005 [P] [US1] Teste: célula cujas execuções nunca foram avaliadas por qualidade (US-22) retorna `quality_score_mean: null` — não erro, não zero (FR-003), em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T006 [P] [US1] Teste: célula cujas execuções são só cold start (sem amostra warm suficiente) retorna `latency_seconds_median: null` (research.md item 4), em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T007 [P] [US1] Teste: célula sem amostragem de recurso disponível (US-15b) retorna `resource_peak_ram_mb: null`, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T008 [US1] Teste: contrato HTTP de `GET .../{id}/matriz-comparativa/` — 200 com o formato de `contracts/matriz-comparativa.md` (`benchmark_id`, `pareto_axes`, `cells`), 404 para benchmark inexistente, em `Backend/tests/benchmarks/test_api.py`

### Implementation for User Story 1

- [X] T009 [US1] Implementar `ComparativeMatrixService.build_matrix(benchmark) -> dict` em `Backend/benchmarks/services/comparative_matrix_service.py` (novo arquivo): agrupa via `group_executions_by_model_hardware`, calcula `latency_seconds_median` (via `calculate_statistics`, `null` se `has_sufficient_warm_samples` for falso), `quality_score_mean` (via `ResponseEvaluation.objects.latest_per_execution`, `null` se nenhuma execução avaliada), `resource_peak_ram_mb` (via `aggregate_resource_usage`, `null` se indisponível); `pareto_optimal` fixo em `null` nesta fase; `pareto_axes` fixo em `[]` nesta fase (depends on T003, T004-T007 existirem como testes falhando)
- [X] T010 [US1] Adicionar ação `GET matriz-comparativa` (`detail=True`) em `BenchmarkViewSet`, chamando `ComparativeMatrixService.build_matrix()`, com 404 para benchmark inexistente (mesmo padrão das ações já existentes), em `Backend/benchmarks/views/benchmark_viewset.py` (depends on T009, T008 existir como teste falhando)
- [X] T011 [US1] Rodar `pytest tests/benchmarks/test_analytics_io.py tests/benchmarks/test_comparative_matrix_service.py tests/benchmarks/test_api.py` e confirmar que T004-T008 passam (depends on T009, T010) — 79/79 passando de primeira

**Checkpoint**: User Story 1 completa e testável de forma independente — MVP alcançado (matriz consultável, ainda sem marcação de Pareto).

---

## Phase 4: User Story 2 - Identificar quais combinações são Pareto-ótimas (Priority: P2)

**Goal**: `build_matrix()` passa a preencher `pareto_axes` (2 ou 3 eixos, conforme disponibilidade de qualidade no benchmark) e `pareto_optimal` (true/false para células participantes, `null` para as que ficam de fora do cálculo).

**Independent Test**: Duas combinações onde uma domina a outra nos 3 eixos; consultar a matriz e confirmar que só a dominante aparece `pareto_optimal: true`.

### Tests for User Story 2 ⚠️

- [X] T012 [P] [US2] Teste: `build_matrix()` com a combinação A melhor que B em latência, qualidade E recurso (dominância total) marca A `pareto_optimal: true` e B `pareto_optimal: false`, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T013 [P] [US2] Teste: `build_matrix()` com A e B em trade-off (A com latência menor, B com qualidade maior — nenhuma domina a outra) marca ambas `pareto_optimal: true`, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T014 [US2] Teste: benchmark onde nenhuma célula tem qualidade avaliada retorna `pareto_axes: ["latencia", "recurso"]`, com `pareto_optimal` calculado usando só esses 2 eixos para todas as células com esses dados, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T015 [US2] Teste: benchmark com avaliação parcial (algumas células com qualidade, outras sem) retorna `pareto_axes: ["latencia", "qualidade", "recurso"]`; células sem qualidade ficam `pareto_optimal: null` (fora do cálculo, `/speckit-clarify`), as demais são comparadas normalmente nos 3 eixos, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T016 [P] [US2] Teste: `build_matrix()` com duas células com métricas idênticas em todos os eixos de `pareto_axes` (empate exato, spec.md Edge Cases/FR-008) marca ambas `pareto_optimal: true` — achado E1 do `/speckit-analyze`, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T017 [US2] Teste: `build_matrix()` com uma matriz de uma única combinação modelo × perfil marca essa célula `pareto_optimal: true` sem erro (spec.md Edge Cases — trivialmente Pareto-ótima) — achado E2 do `/speckit-analyze`, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`
- [X] T018 [US2] Teste: `build_matrix()` com uma célula sem amostra warm suficiente (latência indisponível) ou sem recurso disponível, quando `pareto_axes` inclui esse eixo por causa de outras células, marca essa célula `pareto_optimal: null` (fora do cálculo — generalização de research.md item 4 pra além da qualidade) — achado E3 do `/speckit-analyze`, em `Backend/tests/benchmarks/test_comparative_matrix_service.py`

### Implementation for User Story 2

- [X] T019 [US2] Implementar em `ComparativeMatrixService` (`Backend/benchmarks/services/comparative_matrix_service.py`): decisão de `pareto_axes` (2 vs. 3 eixos, research.md item 3), conversão de cada eixo pra "pontuação de bondade" (research.md item 2), e cálculo de dominância O(n²) entre as células participantes (só as com todos os eixos de `pareto_axes` disponíveis, research.md itens 1 e 4 — dominância estrita, empate não exclui ninguém) — popula `pareto_axes` e `pareto_optimal` em `build_matrix()` (depends on T009, T012-T018 existirem como testes falhando). T004 (US1) teve sua asserção `pareto_optimal is None` removida — deixou de fazer sentido com o Pareto implementado, comportamento agora coberto por esta fase
- [X] T020 [US2] Rodar T012-T018 e confirmar que passam (depends on T019) — 12/12 em `test_comparative_matrix_service.py`

**Checkpoint**: User Stories 1 e 2 completas — matriz com marcação de Pareto funcionando.

---

## Phase 5: User Story 3 - Distinguir células sem dados (Priority: P3)

**Goal**: Combinações modelo × perfil sem nenhuma execução `COMPLETED` aparecem com `status: "sem_dados"`, todas as métricas `null`, e fora do cálculo de Pareto — sem serem omitidas nem confundidas com uma célula que só não tem qualidade avaliada.

**Independent Test**: Benchmark com uma combinação 100% falhada/timeout; consultar a matriz e confirmar que ela aparece com `status: "sem_dados"` e `pareto_optimal: null`.

### Tests for User Story 3 ⚠️

- [X] T021 [US3] Teste: `build_matrix()` com uma combinação modelo × perfil onde todas as execuções falharam ou tiveram timeout (zero `COMPLETED`) retorna essa célula com `status: "sem_dados"`, `latency_seconds_median`/`quality_score_mean`/`resource_peak_ram_mb`/`pareto_optimal` todos `null`, sem afetar as demais células do benchmark (FR-007), em `Backend/tests/benchmarks/test_comparative_matrix_service.py`

### Implementation for User Story 3

- [X] T022 [US3] Rodar T021 contra a implementação já existente de T009/T019 (que, seguindo `data-model.md`, já deveria tratar zero execuções `COMPLETED` como `status: "sem_dados"` e excluir a célula do cálculo de Pareto) e confirmar que passa sem código adicional; se falhar, ajustar `Backend/benchmarks/services/comparative_matrix_service.py` (depends on T009, T019, T021) — confirmado: passou de primeira, sem nenhum código adicional

**Checkpoint**: Todas as user stories completas.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T023 [P] Rodar a suíte completa (`cd Backend && venv\Scripts\python.exe -m pytest -q`) e confirmar zero regressão — em particular que nenhum endpoint/serviço já existente (US-20a/US-21/US-22) foi alterado — confirmado: 354 passed, 1 xfailed (era 339 passed, 1 xfailed antes desta feature — +15 testes novos, zero regressão)
- [X] T024 Rodar a validação completa de `quickstart.md`: os 4 cenários via testes automatizados equivalentes (depends on T001-T023); checagem manual via Postman/curl de `GET .../matriz-comparativa/` fica por sua conta, como de costume — cenário 1 = T004, cenário 2 = T012, cenário 3 = T014, cenário 4 = T021

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências.
- **Foundational (Phase 2)**: Depende do Setup — BLOQUEIA US1, US2 e US3 (`group_executions_by_model_hardware` é a base do agrupamento).
- **User Story 1 (Phase 3)**: Depende do Foundational. É o MVP — matriz consultável, sem Pareto ainda.
- **User Story 2 (Phase 4)**: Depende de US1 (T009, a estrutura da célula já precisa existir) — adiciona só o cálculo de Pareto por cima.
- **User Story 3 (Phase 5)**: Depende de US1 (T009) e US2 (T019, pra confirmar que `sem_dados` fica fora do Pareto) — não depende de nenhuma implementação nova própria.
- **Polish (Phase 6)**: Depende de US1, US2 e US3 completas.

### Within Each User Story

- Testes escritos e falhando antes da implementação (T004-T008 antes de T009-T010; T012-T018 antes de T019; T021 antes de T022).

### Parallel Opportunities

- T004-T007 (mesmo arquivo novo, casos independentes) podem ser escritos em paralelo entre si; T008 (arquivo diferente) também.
- T012-T013 e T016-T018 (mesmo arquivo, casos independentes) podem ser escritos em paralelo entre si.
- T023 (Polish, suíte completa) é o único candidato a `[P]` na fase final.

---

## Parallel Example: User Story 1

```bash
# Testes de US1 podem ser escritos em paralelo (casos independentes / arquivos diferentes):
Task: "Teste matriz com 4 células em test_comparative_matrix_service.py"
Task: "Teste qualidade nunca avaliada retorna null em test_comparative_matrix_service.py"
Task: "Teste contrato HTTP da nova ação em test_api.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 apenas)

1. Phase 1: Setup (T001)
2. Phase 2: Foundational (T002-T003) — CRÍTICO, bloqueia tudo
3. Phase 3: User Story 1 (T004-T011)
4. **PARAR e VALIDAR**: rodar T004-T008 isoladamente, conferir manualmente via Postman a matriz de um benchmark real
5. Esse ponto já é um incremento demonstrável (matriz comparativa consultável, mesmo sem a marcação de Pareto)

### Incremental Delivery

1. Setup + Foundational → agrupamento modelo × perfil disponível
2. User Story 1 → testar isoladamente → MVP (matriz sem Pareto)
3. User Story 2 → testar isoladamente → marcação de Pareto-ótimo
4. User Story 3 → testar isoladamente → células sem dados corretamente distinguidas
5. Polish (T023-T024) → confirma zero regressão nas features existentes e valida o quickstart completo
