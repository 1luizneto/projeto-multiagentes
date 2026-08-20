---

description: "Task list template for feature implementation"
---

# Tasks: Agregação Estatística de Repetições por Célula

**Input**: Design documents from `/specs/020a-agregacao-estatistica-por-celula/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Escopo**: Backend only (Django/DRF). Sem tasks de frontend.

**Tests**: Incluídos, mesmo critério da feature anterior (Constitution Principle II + contracts já definem os casos a cobrir).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivo diferente, sem dependência de tasks incompletas)
- **[Story]**: US1 ou US2 (spec.md)

## Path Conventions

Toda a feature fica em `Backend/`:
- `Backend/benchmarks/services/analytics_service.py`
- `Backend/benchmarks/services/benchmark_executor.py`
- `Backend/benchmarks/views/benchmark_viewset.py`
- `Backend/tests/benchmarks/test_analytics_io.py`
- `Backend/tests/benchmarks/test_executor.py`

---

## Phase 1: Setup

- [X] T001 Confirmar branch `020a-agregacao-estatistica-por-celula` / `feature-US20a_20b_20c` ativa e venv de `Backend/` já instalado (reaproveita o venv criado em `007-numero-execucoes-impar`, sem reinstalação necessária)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Estender `calculate_statistics()` com mediana/IQR antes de qualquer trabalho de agrupamento por célula — é a base estatística que tanto US1 quanto US2 dependem.

**⚠️ CRITICAL**: Nenhuma task de US1/US2 deve começar antes desta fase estar completa.

- [X] T002 Teste: `AnalyticsService.calculate_statistics()` retorna `median`, `iqr`, `q1`, `q3` corretos para uma amostra warm conhecida, em `Backend/tests/benchmarks/test_analytics_io.py`
- [X] T003 Implementar `median`/`iqr`/`q1`/`q3` em `AnalyticsService.calculate_statistics()` usando `statistics.median`/`statistics.quantiles` (ver research.md item 1), em `Backend/benchmarks/services/analytics_service.py` (depends on T002)

**Checkpoint**: Estatística por amostra completa — US1 pode começar.

---

## Phase 3: User Story 1 - Ver estatísticas de latência separadas por célula (Priority: P1) 🎯 MVP

**Goal**: `GET /benchmarks/{id}/resultados/` retorna `cells[]`, uma entrada por combinação modelo×perfil×prompt, cada uma com mediana/IQR/p95 calculados só a partir das execuções daquela célula — sem misturar células diferentes.

**Independent Test**: Criar um benchmark com 2 modelos (ou 2 perfis), execuções `COMPLETED` warm pra cada, consultar `.../resultados/` e confirmar que `cells` tem 2 entradas distintas, cada uma com estatísticas só da sua própria célula.

### Tests for User Story 1 ⚠️

> Escrever estes testes PRIMEIRO — devem falhar antes de T009-T011.

- [X] T004 [US1] Teste: `AnalyticsService.group_executions_by_cell()` agrupa uma lista de execuções corretamente pela chave (model_id, hardware_profile_id, prompt_id), em `Backend/tests/benchmarks/test_analytics_io.py`
- [X] T005 [US1] Teste: `generate_results()` de um benchmark com 2 modelos (1 perfil, 1 prompt) retorna `cells` com 2 entradas, cada uma só com as execuções do seu modelo; uma das células deve incluir 1 execução de cold start junto com as warm, verificando que `cold_start_count`/`warm_sample_size` refletem isso e que a estatística da célula (median/iqr/p95) ignora a cold start (FR-005, integrada ao fluxo de agrupamento, não só testada isoladamente em `calculate_statistics()`), em `Backend/tests/benchmarks/test_executor.py`
- [X] T006 [US1] Teste: `generate_results()` de um benchmark com 2 perfis de hardware (1 modelo, 1 prompt) retorna `cells` com 2 entradas separadas por perfil, em `Backend/tests/benchmarks/test_executor.py`
- [X] T007 [US1] Teste: célula sem nenhuma execução warm válida aparece em `cells` com `has_sufficient_warm_samples: false`, não é omitida, em `Backend/tests/benchmarks/test_executor.py`
- [X] T008 [US1] Teste: execução com `hardware_profile=None` (perfil excluído, US-03) forma sua própria célula em `cells`, com `hardware_profile_id: null`, em `Backend/tests/benchmarks/test_executor.py`

### Implementation for User Story 1

- [X] T009 [US1] Implementar `AnalyticsService.group_executions_by_cell(executions)` em `Backend/benchmarks/services/analytics_service.py` (depends on T004; depends on T003 da fase Foundational)
- [X] T010 [US1] Reescrever `BenchmarkExecutor.generate_results()` para agrupar por célula (T009) e chamar `calculate_statistics()` por grupo, montando `cells[]` conforme `contracts/resultados-por-celula.md`; `analytics` de topo passa a ter só `sample_size`/`successful_executions`/`success_rate` (depends on T009, T005-T008 existirem como testes falhando) — já implementado com `mean`/`std_dev`/`min`/`max`/CI agrupados sob `latency_seconds.secondary`, adiantando a US2
- [X] T011 [US1] Atualizar o docstring de `results()`/`resultados` em `Backend/benchmarks/views/benchmark_viewset.py` — remover a afirmação de que a rota "não inclui resultados por célula" (deixou de ser verdade) (depends on T010)
- [X] T012 [US1] Rodar `pytest tests/benchmarks/test_analytics_io.py tests/benchmarks/test_executor.py` e confirmar que T004-T008 passam; incluir asserção explícita de que `analytics.latency_seconds` e `analytics.throughput_tps` **não existem mais** no nível de topo da resposta (depends on T009, T010, T011) — 55/55 passando; suíte completa: 311 passed, 1 xfailed, sem regressão em `test_benchmark_comparison_service.py` (US-21)

**Checkpoint**: User Story 1 completa — MVP alcançado, célula nunca mais mistura estatística de outra.

---

## Phase 4: User Story 2 - Mediana como referência principal, média como secundária (Priority: P2)

**Goal**: Na resposta de cada célula, a mediana aparece como a estatística principal de latência; `mean`/`std_dev`/`min`/`max`/`confidence_interval_95` ficam agrupados sob `secondary`, não soltos no mesmo nível.

**Independent Test**: Inspecionar a resposta de uma célula com um outlier na amostra e confirmar que `median`/`iqr`/`p95` estão no nível superior de `latency_seconds`, e `mean` (mais afetado pelo outlier) está dentro de `latency_seconds.secondary`.

### Tests for User Story 2 ⚠️

- [X] T013 [US2] Teste: numa célula com uma repetição outlier (latência muito acima das demais), a resposta de `generate_results()` traz `latency_seconds.median` pouco afetado pelo outlier, e `latency_seconds.secondary.mean` presente mas claramente agrupado à parte, em `Backend/tests/benchmarks/test_executor.py`

### Implementation for User Story 2

- [X] T014 [US2] Rodar T013 contra a estrutura de resposta já montada em T010 (que, seguindo `data-model.md`, já deveria agrupar mean/std_dev/min/max/CI sob `secondary`) e confirmar que passa sem código adicional; se a estrutura não estiver assim, ajustar `Backend/benchmarks/services/benchmark_executor.py` (depends on T010, T013) — confirmado: passou de primeira, nenhum ajuste necessário. Suíte completa: 312 passed, 1 xfailed

**Checkpoint**: User Stories 1 e 2 completas.

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T015 [P] Rodar a suíte completa (`cd Backend && venv\Scripts\python.exe -m pytest -q`) e confirmar que `test_benchmark_comparison_service.py` (US-21, que reaproveita `calculate_statistics()`) continua passando sem alteração — nenhuma mudança de código esperada aqui, só confirmação de que a extensão foi aditiva — confirmado: 16/16 em US-21, suíte completa 312 passed, 1 xfailed
- [X] T016 Rodar a validação completa de `quickstart.md`: suíte de testes + checagem manual via `curl` de `.../resultados/` (depends on T001-T015) — suíte e `makemigrations --check` confirmados automaticamente (sem migration nova, como esperado — feature é só agregação, sem campo novo); checagem manual via curl/Postman fica por sua conta, como de costume, com o servidor local rodando

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências.
- **Foundational (Phase 2)**: Depende do Setup — BLOQUEIA US1 e US2 (mediana/IQR precisa existir em `calculate_statistics()` antes de agrupar por célula).
- **User Story 1 (Phase 3)**: Depende do Foundational. É o MVP.
- **User Story 2 (Phase 4)**: Depende de US1 estar implementada (T010) — a estrutura de resposta que US2 valida só existe depois que US1 monta `cells[]`. Diferente de `007-numero-execucoes-impar`, aqui a dependência entre stories é real, não só de teste.
- **Polish (Phase 5)**: Depende de US1 e US2 completas.

### Within Each User Story

- Testes escritos e falhando antes da implementação (T004-T008 antes de T009-T011; T013 antes de T014).

### Parallel Opportunities

- T002 (Foundational) é isolado, mas é o único da fase — sem paralelismo real ali.
- T004-T008 (testes de US1) podem ser escritos em paralelo entre si até certo ponto, mas T005-T008 compartilham o mesmo arquivo (`test_executor.py`) — não marcados `[P]` por segurança (mesmo critério usado em `007-numero-execucoes-impar`).
- T015 (Polish, suíte completa) pode rodar em paralelo com a escrita de T016 (checagem manual), já que T016 depende só da suíte já estar verde, não de T015 em si terminar por último.

---

## Implementation Strategy

### MVP First (User Story 1 apenas)

1. Phase 1: Setup (T001)
2. Phase 2: Foundational (T002-T003) — CRÍTICO, bloqueia tudo
3. Phase 3: User Story 1 (T004-T012)
4. **PARAR e VALIDAR**: rodar T004-T008 isoladamente, conferir a resposta de `.../resultados/` manualmente
5. Esse ponto já é um incremento demonstrável (nunca mais mistura estatística de células diferentes)

### Incremental Delivery

1. Setup + Foundational → mediana/IQR disponíveis por amostra
2. User Story 1 → testar isoladamente → MVP (agregação por célula)
3. User Story 2 → testar isoladamente → mediana em destaque, média secundária
4. Polish (T015-T016) → confirma que US-21 não quebrou e valida o quickstart completo

## Phase 6: Convergence

- [X] T017 Adicionar teste confirmando que uma amostra/célula com exatamente 1 execução warm retorna `median == q1 == q3 == valor único` e `iqr == 0`, em `Backend/tests/benchmarks/test_analytics_io.py` per spec.md Edge Cases ("célula com só 1 execução warm válida") (partial) — passou de primeira, código já estava correto
- [X] T018 Adicionar teste de `generate_results()` com uma célula cuja única execução é cold start `COMPLETED` (zero execuções warm), confirmando que ela aparece em `cells` com `has_sufficient_warm_samples: false`, em `Backend/tests/benchmarks/test_executor.py` per spec.md Edge Cases ("célula que só tem a execução de cold start completa") (partial) — passou de primeira. Suíte completa: 314 passed, 1 xfailed
