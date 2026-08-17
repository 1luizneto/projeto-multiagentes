---
description: "Task list (reconstrução retroativa) for US-15 — Coletar Métricas de Consumo de Recursos"
---

# Tasks: Coletar Métricas de Consumo de Recursos

**Input**: Design documents from `specs/015-metricas-consumo-recursos/`

**Nota**: Implementada por Arthur Taveira sem Spec Kit. Tasks reconstruídas retroativamente — todas já concluídas. Ver spec.md/plan.md pra o gap de integração real não resolvido (T999, ao final, é a única task NÃO concluída — descoberta nesta documentação, não fazia parte do trabalho original).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Foundational

- [X] T001 `Backend/ollama_metrics/models.py`: model `ResourceUsageSample`
- [X] T002 `Backend/ollama_metrics/migrations/0002_resourceusagesample.py` (depende de T001)
- [X] T003 Adicionar `psutil` como dependência em `Backend/requirements.txt`

---

## Phase 2: User Story 1 — Amostrar RAM/CPU sem travar o fluxo (Priority: P1)

### Implementação — US1

- [X] T004 [US1] `Backend/ollama_metrics/services.py`: dataclasses `AmostraRecurso`/`ResultadoAmostragem`
- [X] T005 [US1] `Backend/ollama_metrics/services.py`: `ResourceSampler.start()`/`stop()` — gerencia thread de amostragem em paralelo (depende de T004)
- [X] T006 [US1] `Backend/ollama_metrics/services.py`: `ResourceSampler._loop()` — loop de amostragem a cada `interval_seconds`, roda até `_stop_event` (depende de T005)
- [X] T007 [US1] `Backend/ollama_metrics/services.py`: `medir_recursos_durante(func, ...)` — executa `func` enquanto amostra em paralelo; repropaga exceção da função monitorada via `finally` (depende de T005, T006)
- [X] T008 [P] [US1] `Backend/ollama_metrics/services.py`: `amostrar_recursos(...)` — variante contextmanager de `medir_recursos_durante`, não usada pelo fluxo real (depende de T005)

### Testes — US1

- [X] T009 [P] [US1] `test_medir_recursos_durante_executa_a_funcao_e_retorna_amostragem`
- [X] T010 [P] [US1] `test_medir_recursos_durante_repropaga_excecao_da_funcao`

**Checkpoint**: Amostragem roda em paralelo sem bloquear nem mascarar exceções da inferência monitorada.

---

## Phase 3: User Story 2 — Calcular pico de RAM e média de CPU (Priority: P1)

### Implementação — US2

- [X] T011 [US2] `Backend/ollama_metrics/services.py`: `ResourceSampler.stop()` — calcula `peak_ram_mb` (max) e `avg_cpu_percent` (média) a partir das amostras coletadas (depende de T004, T005)
- [X] T012 [US2] `Backend/ollama_metrics/services.py`: `ResourceSampler._resolve_target()` — cascata `docker_stats` → `psutil_host` → `unavailable` (depende de T004)
- [X] T013 [US2] `Backend/ollama_metrics/services.py`: `_amostrar_docker`/`_amostrar_psutil` — coleta efetiva por fonte, sem lançar exceção em caso de falha pontual de leitura (depende de T012)

### Testes — US2

- [X] T014 [P] [US2] `test_calcula_pico_e_media_a_partir_de_amostras_simuladas`
- [X] T015 [P] [US2] `test_nao_quebra_quando_nenhuma_fonte_disponivel`

**Checkpoint**: Pico de RAM e CPU% médio calculados corretamente a partir das amostras coletadas.

---

## Phase 4: User Story 3 — Associar métricas à célula e repetição corretas (Priority: P1)

### Implementação — US3

- [X] T016 [US3] `Backend/ollama_metrics/services.py`: `registrar_amostragem_recursos(resultado, execution_id, model_name, repetition_number, ...)` (depende de T001, T011)

### Testes — US3

- [X] T017 [P] [US3] `test_registra_amostra_associada_a_celula_e_repeticao`
- [X] T018 [P] [US3] `test_cada_repeticao_gera_um_registro_proprio`

**Checkpoint**: Cada amostragem persistida referencia corretamente sua célula/repetição.

---

## Phase Final: Gap Conhecido (resolvido em 2026-08-17)

- [X] T019 Integrar `benchmark_executor.py` com `ResourceSampler` passando o `container.id` real do container do perfil como `container_ref`, para que `_resolve_target()` consiga de fato resolver `docker_stats` no fluxo real de execução — ver spec.md "✅ Gap Resolvido" e plan.md "Complexity Tracking". Implementado em `_run_profile_cells`/`_process_task` (`Backend/benchmarks/services/benchmark_executor.py`), coberto por `test_process_task_repassa_container_id_real_para_o_resource_sampler` em `Backend/tests/benchmarks/test_executor.py`.

---

## Notas

- Tasks T001–T018 já estavam concluídas antes desta documentação retroativa ser escrita.
- T019 foi **descoberta** durante a sessão de documentação retroativa (2026-08-11), deliberadamente deixada como não concluída naquele momento (fora do escopo do trabalho de documentação), e **implementada separadamente em 2026-08-17**.
