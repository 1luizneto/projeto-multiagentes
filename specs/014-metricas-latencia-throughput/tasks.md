---
description: "Task list (reconstrução retroativa) for US-14 — Coletar Métricas de Latência e Throughput"
---

# Tasks: Coletar Métricas de Latência e Throughput

**Input**: Design documents from `specs/014-metricas-latencia-throughput/`

**Nota**: Implementada por Arthur Taveira sem Spec Kit. Tasks reconstruídas retroativamente a partir de `Backend/ollama_metrics/` — todas já concluídas.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Foundational

- [X] T001 `Backend/ollama_metrics/models.py`: model `OllamaMetric` — campos brutos + calculados desta US
- [X] T002 `Backend/ollama_metrics/migrations/`: migrations do model (`0001_initial`, `0003_ollamametric_execution_id`, `0004_alter_ollamametric_execution_log`) (depende de T001)

---

## Phase 2: User Story 1 — Extrair os campos brutos de cada resposta (Priority: P1)

### Implementação — US1

- [X] T003 [US1] `Backend/ollama_metrics/services.py`: constante `CAMPOS_ESPERADOS` (tupla dos 5 nomes de campo) + `extrair_campos_brutos(resposta_ollama)`

### Testes — US1

- [X] T004 [P] [US1] `test_extrai_todos_os_campos_esperados`

**Checkpoint**: Campos brutos extraídos corretamente de uma resposta completa.

---

## Phase 3: User Story 2 — Calcular tokens/s e TTFT (Priority: P1)

### Implementação — US2

- [X] T005 [US2] `Backend/ollama_metrics/services.py`: dataclass `MetricasCalculadas` + `calcular_metricas(campos)` — tokens_per_second, ttft_ms (com descarte de TTFT negativo), has_missing_fields (depende de T003)

### Testes — US2

- [X] T006 [P] [US2] `test_calcula_tokens_por_segundo`
- [X] T007 [P] [US2] `test_calcula_ttft`
- [X] T008 [P] [US2] `test_nao_quebra_com_eval_duration_zero`

**Checkpoint**: Tokens/s e TTFT calculados corretamente a partir dos campos brutos.

---

## Phase 4: User Story 3 — Não quebrar com campos ausentes/nulos (Priority: P1)

### Implementação — US3

- [X] T009 [US3] `Backend/ollama_metrics/services.py`: `extrair_campos_brutos` trata `resposta_ollama=None` (`resposta_ollama or {}`) (depende de T003)
- [X] T010 [US3] `Backend/ollama_metrics/services.py`: `calcular_metricas` sinaliza `has_missing_fields=True` quando qualquer campo esperado está ausente (depende de T005)
- [X] T011 [US3] `Backend/ollama_metrics/services.py`: `registrar_repeticao` loga `warning` (não lança exceção) quando `resposta_ollama is None` (depende de T009)

### Testes — US3

- [X] T012 [P] [US3] `test_campos_ausentes_viram_none_sem_erro`
- [X] T013 [P] [US3] `test_resposta_none_nao_quebra`
- [X] T014 [P] [US3] `test_nao_quebra_com_campos_totalmente_ausentes`
- [X] T015 [P] [US3] `test_marca_missing_fields_quando_falta_um_campo`
- [X] T016 [P] [US3] `test_registra_repeticao_com_resposta_none_sem_quebrar`

**Checkpoint**: Coleta de métricas nunca lança exceção por causa de resposta incompleta/ausente.

---

## Phase 5: User Story 4 — Registrar cada repetição individualmente (Priority: P2)

### Implementação — US4

- [X] T017 [US4] `Backend/ollama_metrics/services.py`: `registrar_repeticao(...)` — cria um `OllamaMetric` por chamada, incluindo `raw_response` (depende de T001, T005)
- [X] T018 [P] [US4] `Backend/ollama_metrics/services.py`: `registrar_repeticoes_em_lote(...)` — utilitário pra registrar N respostas de uma vez (não usado pelo fluxo real, ver spec.md Assumptions) (depende de T017)

### Testes — US4

- [X] T019 [P] [US4] `test_registra_repeticao_individual_com_sucesso`
- [X] T020 [P] [US4] `test_duas_repeticoes_geram_dois_registros`

**Checkpoint**: N repetições geram N registros distintos de `OllamaMetric`, nunca um agregado.

---

## Notas

- Todas as 20 tasks acima já estavam concluídas antes desta documentação retroativa ser escrita.
