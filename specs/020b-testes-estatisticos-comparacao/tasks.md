---

description: "Task list template for feature implementation"
---

# Tasks: Testes Estatísticos de Comparação entre Benchmarks

**Input**: Design documents from `/specs/020b-testes-estatisticos-comparacao/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Escopo**: Backend only (Django/DRF). Sem tasks de frontend.

**Tests**: Incluídos, mesmo critério das duas features anteriores.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivo diferente, sem dependência de tasks incompletas)
- **[Story]**: US1, US2 ou US3 (spec.md)

## Path Conventions

Toda a feature fica em `Backend/`:
- `Backend/benchmarks/services/analytics_service.py`
- `Backend/benchmarks/services/benchmark_comparison_service.py`
- `Backend/tests/benchmarks/test_analytics_io.py`
- `Backend/tests/benchmarks/test_benchmark_comparison_service.py`

---

## Phase 1: Setup

- [X] T001 Confirmar branch `020b-testes-estatisticos-comparacao` / `feature-US20a_20b_20c` ativa e venv de `Backend/` já instalado (reaproveita o venv das features anteriores)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Extrair o filtro "COMPLETED + warm" de `calculate_statistics()` pra um helper reaproveitável — é a amostra crua que o teste estatístico (US1) precisa, e `calculate_statistics()` passa a usá-lo internamente também (sem duplicar lógica).

**⚠️ CRITICAL**: Nenhuma task de US1/US2/US3 deve começar antes desta fase estar completa.

- [X] T002 Teste: `AnalyticsService.get_warm_latencies()` retorna só os tempos de execuções `COMPLETED` e warm (mesmo filtro já testado indiretamente via `calculate_statistics`, agora testado no helper isolado), em `Backend/tests/benchmarks/test_analytics_io.py`
- [X] T003 Implementar `AnalyticsService.get_warm_latencies(executions) -> list[float]` e refatorar `calculate_statistics()` para usá-lo internamente (sem mudar comportamento — suíte de `calculate_statistics` já existente deve continuar passando sem alteração), em `Backend/benchmarks/services/analytics_service.py` (depends on T002) — suíte completa: 318 passed, 1 xfailed, sem regressão

**Checkpoint**: Amostra crua disponível — US1 pode começar.

---

## Phase 3: User Story 1 - Saber se a diferença de latência é estatisticamente significativa (Priority: P1) 🎯 MVP

**Goal**: `_compare_performance()` inclui um teste de Mann-Whitney U comparando as amostras de latência warm dos dois benchmarks, com estatística e p-valor — sinalizado como indisponível quando algum lado não tem amostra warm suficiente.

**Independent Test**: Comparar dois benchmarks com latências claramente diferentes e confirmar que a resposta traz `latency_statistical_test` com `available: true`, `statistic` e `p_value`; comparar com um lado sem amostra warm e confirmar `available: false`.

### Tests for User Story 1 ⚠️

> Escrever estes testes PRIMEIRO — devem falhar antes de T008-T009.

- [X] T004 [US1] Teste: `AnalyticsService.mann_whitney_u()` com duas amostras claramente diferentes (ex.: uma consistentemente mais lenta) retorna `significant: true` e `p_value` baixo, em `Backend/tests/benchmarks/test_analytics_io.py`
- [X] T005 [US1] Teste: `mann_whitney_u()` com duas amostras da mesma distribuição (sobrepostas, sem diferença real) retorna `significant: false` e `p_value` alto, em `Backend/tests/benchmarks/test_analytics_io.py`
- [X] T006 [US1] Dois testes de gate em `_compare_performance()` (per spec.md Edge Cases + data-model.md Pré-condição): (a) um dos dois benchmarks sem NENHUMA execução warm (`has_sufficient_warm_samples: false`) → `latency_statistical_test.available: false`; (b) um dos dois benchmarks com **exatamente 1** execução warm (`has_sufficient_warm_samples: true`, mas `len < 2`) → `latency_statistical_test.available` MUST continuar `false` — `has_sufficient_warm_samples` sozinho não é gate suficiente pro teste estatístico, que exige `len >= 2` de cada lado. Em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`
- [X] T007 [US1] Teste: `_compare_performance()` com amostra warm suficiente nos dois lados retorna `latency_statistical_test.available: true` com `statistic`/`p_value` presentes, **e** `latency_seconds_mean.favorable`/`latency_seconds_p95.favorable` continuam idênticos ao comportamento já existente (regressão do contrato — decisão de `/speckit-clarify`, FR-007), em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`

### Implementation for User Story 1

- [X] T008 [US1] Implementar `AnalyticsService.mann_whitney_u(times_a, times_b) -> dict` (ranks com empate em rank médio, `U = min(U1,U2)`, p-valor via aproximação normal com `math.erf`, ver research.md item 1) em `Backend/benchmarks/services/analytics_service.py` (depends on T004, T005; depends on T003 da fase Foundational)
- [X] T009 [US1] Em `_compare_performance()`: extrair amostras via `get_warm_latencies()` para os dois benchmarks, chamar `mann_whitney_u()` **só quando `len(times_a) >= 2 and len(times_b) >= 2`** (gate correto — `has_sufficient_warm_samples` sozinho, que é `len > 0`, NÃO é suficiente; achado I1 do `/speckit-analyze`), senão `latency_statistical_test.available = false`; adicionar o campo à resposta sem alterar `favorable` existente, em `Backend/benchmarks/services/benchmark_comparison_service.py` (depends on T008, T006-T007 existirem como testes falhando)
- [X] T010 [US1] Rodar `pytest tests/benchmarks/test_analytics_io.py tests/benchmarks/test_benchmark_comparison_service.py` e confirmar que T004-T007 passam (depends on T008, T009) — 43/43 passando de primeira. Suíte completa: 323 passed, 1 xfailed

**Checkpoint**: User Story 1 completa e testável de forma independente — MVP alcançado.

---

## Phase 4: User Story 2 - Ver o tamanho do efeito, não só a significância (Priority: P2)

**Goal**: O resultado do teste estatístico inclui `effect_size` (correlação rank-biserial), distinguindo uma diferença grande de uma pequena mesmo quando ambas são estatisticamente significativas.

**Independent Test**: Comparar `effect_size` de duas amostras com diferença grande contra duas amostras com diferença pequena (ambas significativas) e confirmar que o `effect_size` da diferença grande é maior em módulo.

### Tests for User Story 2 ⚠️

- [X] T011 [US2] Teste: `mann_whitney_u()` com uma diferença grande entre amostras retorna `effect_size` maior em módulo do que com uma diferença pequena (ambos os casos significativos), em `Backend/tests/benchmarks/test_analytics_io.py`

### Implementation for User Story 2

- [X] T012 [US2] Rodar T011 contra o `mann_whitney_u()` de T008 (que, seguindo research.md item 1, já deveria calcular `effect_size` via correlação rank-biserial) e confirmar que passa sem código adicional; se não, ajustar `Backend/benchmarks/services/analytics_service.py` (depends on T008, T011) — confirmado: passou de primeira. Suíte completa: 324 passed, 1 xfailed

**Checkpoint**: User Stories 1 e 2 completas.

---

## Phase 5: User Story 3 - Ver a diferença em termos práticos (Priority: P3)

**Goal**: Quando a diferença é significativa, a resposta inclui uma descrição em termos práticos (razão entre medianas, ex.: "B é 1.8× mais rápido que A na mediana"); quando não é significativa, não afirma superioridade nenhuma.

**Independent Test**: Comparar dois benchmarks com diferença significativa e confirmar que `practical_difference` é uma string com a razão entre medianas; comparar dois com diferença não significativa e confirmar `practical_difference: null`.

### Tests for User Story 3 ⚠️

- [X] T013 [US3] Teste: `_compare_performance()` com diferença de latência significativa retorna `latency_statistical_test.practical_difference` como string, calculada a partir da razão entre as medianas (`calculate_statistics()` já existente, US-20a) — não recalcula mediana do zero, em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`
- [X] T014 [US3] Teste: `_compare_performance()` com diferença não significativa retorna `latency_statistical_test.practical_difference` como mensagem fixa comunicando "sem diferença estatisticamente detectável" (nunca `null` — achado U1 do `/speckit-analyze`, AC2 da US3 pede que isso seja indicado ativamente) — sem afirmar superioridade nenhuma (FR-005), em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`

### Implementation for User Story 3

- [X] T015 [US3] Em `_compare_performance()`: quando `significant` for `true`, montar `practical_difference` a partir da razão entre as medianas já calculadas (`calculate_statistics()["latency_seconds"]["median"]` de cada lado, research.md item 4); quando `false`, `practical_difference` recebe uma mensagem fixa (ex.: `"Sem diferença estatisticamente detectável na latência"`), nunca `null`, em `Backend/benchmarks/services/benchmark_comparison_service.py` (depends on T009, T013-T014 existirem como testes falhando)
- [X] T016 [US3] Rodar T013-T014 e confirmar que passam (depends on T015) — 21/21 em test_benchmark_comparison_service.py. Suíte completa: 326 passed, 1 xfailed

**Checkpoint**: Todas as user stories completas.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T017 [P] Rodar a suíte completa (`cd Backend && venv\Scripts\python.exe -m pytest -q`) e confirmar que `test_analytics_io.py` (US-20a, `calculate_statistics`/`generate_results`) e `test_executor.py` continuam passando sem alteração — o refactor de T003 é aditivo/interno, sem mudança de comportamento observável — confirmado: 62/62 sem regressão, suíte completa 326 passed, 1 xfailed
- [X] T018 Rodar a validação completa de `quickstart.md`: suíte de testes + checagem manual via `curl` de `.../comparar/` (depends on T001-T017) — suíte e `makemigrations --check` confirmados automaticamente (sem campo de model novo, como esperado); checagem manual via curl/Postman fica por sua conta, como de costume

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências.
- **Foundational (Phase 2)**: Depende do Setup — BLOQUEIA US1, US2 e US3 (`get_warm_latencies()` é a base de tudo).
- **User Story 1 (Phase 3)**: Depende do Foundational. É o MVP.
- **User Story 2 (Phase 4)**: Depende de US1 (T008) — `effect_size` já sai calculado junto do resto em `mann_whitney_u()`, então US2 é sobretudo verificação, não implementação nova (mesmo padrão de `007`/`020a`).
- **User Story 3 (Phase 5)**: Depende de US1 (T009, a integração em `_compare_performance()` já precisa existir) — não depende de US2.
- **Polish (Phase 6)**: Depende de US1, US2 e US3 completas.

### Within Each User Story

- Testes escritos e falhando antes da implementação (T004-T007 antes de T008-T009; T011 antes de T012; T013-T014 antes de T015).

### Parallel Opportunities

- Pouco paralelismo real — a maioria das tasks compartilha `analytics_service.py`/`benchmark_comparison_service.py` ou os respectivos arquivos de teste, com dependência sequencial de TDD.
- T017 (Polish, suíte completa) é o único candidato a `[P]` — não depende de nenhuma outra task de Polish pra rodar.

---

## Implementation Strategy

### MVP First (User Story 1 apenas)

1. Phase 1: Setup (T001)
2. Phase 2: Foundational (T002-T003) — CRÍTICO, bloqueia tudo
3. Phase 3: User Story 1 (T004-T010)
4. **PARAR e VALIDAR**: rodar os testes de T004-T007 isoladamente, conferir a resposta de `.../comparar/` manualmente
5. Esse ponto já é um incremento demonstrável (teste estatístico de verdade, em vez de só comparar números brutos)

### Incremental Delivery

1. Setup + Foundational → amostra crua disponível
2. User Story 1 → testar isoladamente → MVP (Mann-Whitney U + p-valor)
3. User Story 2 → testar isoladamente → tamanho de efeito
4. User Story 3 → testar isoladamente → descrição em termos práticos
5. Polish (T017-T018) → confirma que US-20a/executor não quebraram e valida o quickstart completo

## Phase 6: Convergence

- [X] T019 Reforçar T006/T007 (ou um teste novo) em `Backend/tests/benchmarks/test_benchmark_comparison_service.py` pra assertar o shape completo de `latency_statistical_test`: `effect_size`, `significant` e `practical_difference` presentes quando `available: true`; todos os campos (`statistic`, `p_value`, `effect_size`, `significant`, `practical_difference`) `None` quando `available: false` — per spec.md SC-001 (partial) — passou de primeira, código já retornava o shape completo. Suíte completa: 326 passed, 1 xfailed
