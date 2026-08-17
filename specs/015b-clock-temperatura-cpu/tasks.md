---
description: "Task list (reconstrução retroativa) for US-15b — Registrar Clock/Temperatura da CPU"
---

# Tasks: Registrar Clock/Temperatura da CPU

**Input**: Design documents from `specs/015b-clock-temperatura-cpu/`

**Nota**: Implementada por Arthur Taveira sem Spec Kit. Tasks reconstruídas retroativamente — todas já concluídas. Ver `specs/015-metricas-consumo-recursos/tasks.md`, T019, pro gap de integração real compartilhado (não duplicado aqui) — **resolvido em 2026-08-17**.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Foundational

- [X] T001 `Backend/ollama_metrics/models.py`: `ResourceUsageSample` — + `avg_cpu_freq_mhz`, `min_cpu_freq_mhz`, `avg_temperature_celsius`, `max_temperature_celsius`, `throttling_suspected`, `throttling_reason`
- [X] T002 `Backend/ollama_metrics/migrations/0004_resourceusagesample_clock_temp_throttling.py` (depende de T001)

---

## Phase 2: User Story 1 — Ler clock/temperatura tolerando plataforma (Priority: P1)

### Implementação — US1

- [X] T003 [US1] `Backend/ollama_metrics/services.py`: `_ler_clock_e_temperatura()` — `psutil.cpu_freq()` + `psutil.sensors_temperatures()`, com `try/except` por leitura (`AttributeError` explícito pra plataformas sem suporte a sensores, `Exception` genérico como rede de segurança)
- [X] T004 [US1] `Backend/ollama_metrics/services.py`: `AmostraRecurso`/`ResultadoAmostragem` — + campos `cpu_freq_mhz`/`temperature_celsius` (por amostra) e agregados (depende de T003)
- [X] T005 [US1] `Backend/ollama_metrics/services.py`: `_amostrar_docker`/`_amostrar_psutil` — chamam `_ler_clock_e_temperatura()` a cada amostra (depende de T003, T004)

### Testes — US1

- [X] T006 [P] [US1] `test_nao_lanca_excecao_independente_da_plataforma`

**Checkpoint**: Leitura de clock/temperatura tolerante a qualquer plataforma, sem exceção.

---

## Phase 3: User Story 2 — Persistir clock/temperatura junto das amostras (Priority: P1)

### Implementação — US2

- [X] T007 [US2] `Backend/ollama_metrics/services.py`: `ResourceSampler.stop()` — agrega `avg_cpu_freq_mhz`/`min_cpu_freq_mhz`/`avg_temperature_celsius`/`max_temperature_celsius` a partir das amostras (depende de T004)
- [X] T008 [US2] `Backend/ollama_metrics/services.py`: `registrar_amostragem_recursos` — persiste os campos extras no `ResourceUsageSample` (depende de T001, T007)

### Testes — US2

- [X] T009 [P] [US2] `test_stop_calcula_agregados_de_clock_e_temperatura`
- [X] T010 [P] [US2] `test_stop_sem_amostras_de_clock_ou_temperatura_nao_quebra`
- [X] T011 [P] [US2] `test_persiste_clock_temperatura_e_flag_de_throttling`
- [X] T012 [P] [US2] `test_valores_padrao_quando_nao_informados`

**Checkpoint**: Clock/temperatura persistidos corretamente junto do mesmo registro de amostragem.

---

## Phase 4: User Story 3 — Sinalizar amostras suspeitas de throttling (Priority: P2)

### Implementação — US3

- [X] T013 [US3] `Backend/ollama_metrics/services.py`: constantes `CPU_THROTTLING_CLOCK_RATIO_THRESHOLD` (0.7) e `CPU_THROTTLING_TEMPERATURE_THRESHOLD_C` (85.0)
- [X] T014 [US3] `Backend/ollama_metrics/services.py`: `ResourceSampler._detectar_throttling(min_cpu_freq_mhz, max_temperature_celsius)` — retorna `(throttling_suspected, throttling_reason)` (depende de T013)

### Testes — US3

- [X] T015 [P] [US3] `test_detecta_queda_de_clock`
- [X] T016 [P] [US3] `test_detecta_temperatura_alta`
- [X] T017 [P] [US3] `test_detecta_ambos_os_motivos_juntos`
- [X] T018 [P] [US3] `test_nao_sinaliza_throttling_quando_tudo_normal`
- [X] T019 [P] [US3] `test_nao_quebra_quando_clock_maximo_nominal_indisponivel`
- [X] T020 [P] [US3] `test_persiste_sem_throttling_quando_resultado_nao_indica`

**Checkpoint**: Throttling detectado e sinalizado corretamente pelos limiares definidos.

---

## Notas

- Todas as 20 tasks acima já estavam concluídas antes desta documentação retroativa ser escrita.
- Gap de integração real: ver `specs/015-metricas-consumo-recursos/tasks.md`, T019 (compartilhado entre US-15 e US-15b) — **resolvido em 2026-08-17**.
