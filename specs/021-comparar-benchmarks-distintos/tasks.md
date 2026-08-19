---
description: "Task list — US-21 Comparar Benchmarks Distintos"
---

# Tasks: Comparar Benchmarks Distintos (US-21)

**Input**: Design documents from `specs/021-comparar-benchmarks-distintos/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅ | quickstart.md ✅

**Tests**: Incluídos — obrigatórios por constituição (Princípio II: Testes Automatizados no Core).
Seguir ciclo Red-Green-Refactor: escrever testes → confirmar falha → implementar → verde.

**Organization**: Tarefas agrupadas por user story (spec.md) para entrega e teste independentes.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: US1 = Métricas de desempenho lado a lado | US2 = Diferenças de configuração | US3 = Impedir comparação com dados insuficientes | US4 = Consumo de recursos e qualidade
- Caminhos absolutos a partir de `Backend/`

## Path Conventions

- **App**: `Backend/benchmarks/` (services, views, urls já existentes)
- **Tests**: `Backend/tests/benchmarks/`

---

## Phase 1: Foundational (Blocking Prerequisites)

**Purpose**: Infraestrutura mínima que DEVE existir antes de qualquer US poder ser implementada. Sem fase de Setup separada — esta US reaproveita 100% da infraestrutura já existente (app `benchmarks`, DRF router, pytest/pytest-django já configurados), nenhuma dependência ou migration nova (plan.md, Technical Context).

**⚠️ CRÍTICO**: Nenhuma US pode começar antes desta fase estar completa.

- [X] T001 Criar `BenchmarkComparisonService` (esqueleto) em `Backend/benchmarks/services/benchmark_comparison_service.py`: classe com método público `compare(self, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig) -> dict`, retornando por enquanto só `{"benchmark_a": {...}, "benchmark_b": {...}, "metrics": {}, "config_diff": {}}` (id/name dos dois benchmarks)
- [X] T002 [P] Exportar `BenchmarkComparisonService` em `Backend/benchmarks/services/__init__.py` (`__all__`, mesmo padrão de `AnalyticsService`/`BenchmarkExecutor`) (depende de T001)
- [X] T003 Adicionar `@action(detail=False, methods=["get"], url_path="comparar")` `compare(self, request)` em `Backend/benchmarks/views/benchmark_viewset.py`: lê `benchmark_a`/`benchmark_b` de `request.query_params`, faz lookup via `BenchmarkConfig.objects.get(pk=...)` (por ora sem tratamento de erro fino — só o suficiente pra US1/US2 funcionarem), chama `BenchmarkComparisonService().compare(...)` e retorna `Response(data)`, com `logger.info` estruturado da solicitação (ids comparados) — tratamento de 400/404 específico fica pra US3 (T019) (depende de T001)

**Checkpoint**: Endpoint `GET /api/v1/benchmarks/benchmarks/comparar/?benchmark_a=&benchmark_b=` responde 200 com payload vazio pra dois benchmarks válidos — pronto pra US1 preencher `metrics.performance`.

---

## Phase 2: User Story 1 — Comparar métricas de desempenho lado a lado (Priority: P1) 🎯 MVP

**Goal**: `metrics.performance` do payload traz latência/throughput/taxa de sucesso/tamanho de amostra dos dois benchmarks lado a lado, com `favorable` indicando o lado melhor em cada métrica (ou `"tie"` em empate).

**Independent Test**: Comparar dois benchmarks concluídos com latência/throughput diferentes; `GET .../comparar/` retorna `metrics.performance.latency_seconds_mean.favorable` apontando pro benchmark de menor latência.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 1

- [X] T004 [P] [US1] Escrever testes unitários do helper de direção favorável em `Backend/tests/benchmarks/test_benchmark_comparison_service.py` (novo arquivo): menor valor vence quando `higher_is_better=False` (latência), maior valor vence quando `higher_is_better=True` (throughput/taxa de sucesso), retorna `"tie"` em valores iguais, retorna `None` quando qualquer um dos dois valores é `None`/indisponível (achado A1/U1 do `/speckit-analyze` — usado depois por US4 também)
- [X] T005 [P] [US1] Escrever teste de contrato do bloco `metrics.performance` em `Backend/tests/benchmarks/test_api.py`: `GET .../comparar/?benchmark_a=&benchmark_b=` com dois benchmarks com execuções `COMPLETED` retorna 200 e `metrics.performance` com `has_sufficient_warm_samples`/`latency_seconds_mean`/`latency_seconds_p95`/`throughput_tps_mean`/`success_rate`/`sample_size`, cada um (exceto `sample_size`) com `favorable` em `{"a","b","tie",null}`; **caso FR-006a**: benchmark com todas as execuções cold start (`has_sufficient_warm_samples=False`) tem `favorable=null` em `latency_seconds_mean`/`latency_seconds_p95`/`throughput_tps_mean`, mas `success_rate` continua com `favorable` normal; **caso FR-011 (achado G1)**: dois benchmarks com conjuntos de modelo/perfil totalmente disjuntos ainda retornam `metrics.performance` completo

### Implementação para User Story 1

- [X] T006 [US1] Implementar `_favorable(value_a, value_b, higher_is_better) -> "a"|"b"|"tie"|None` em `benchmark_comparison_service.py` — retorna `None` quando `value_a`/`value_b` é `None` (depende de T004 falhando)
- [X] T007 [US1] Implementar `_compare_performance(benchmark_a, benchmark_b) -> dict` em `benchmark_comparison_service.py`, reaproveitando `AnalyticsService.calculate_statistics(benchmark.executions.all())` (mesmo método já usado por `BenchmarkExecutor.generate_results`) pra montar `has_sufficient_warm_samples`/`latency_seconds_mean`/`latency_seconds_p95`/`throughput_tps_mean`/`success_rate`/`sample_size`; **FR-006a**: quando `has_sufficient_warm_samples` de qualquer lado é `False`, forçar `favorable=None` (via T006) nas 3 métricas de latência/throughput antes de retornar, sem alterar o valor cru `a`/`b` (depende de T006)
- [X] T008 [US1] Integrar `metrics.performance` no retorno de `BenchmarkComparisonService.compare()` (depende de T007)
- [X] T009 [US1] Confirmar T005 passa (endpoint retorna `metrics.performance` correto de ponta a ponta, incluindo os casos FR-006a e FR-011) (depende de T003, T008)

**Checkpoint**: User Story 1 totalmente funcional e testável de forma independente.
Rodar: `pytest Backend/tests/benchmarks/test_benchmark_comparison_service.py Backend/tests/benchmarks/test_api.py -v -k performance`

---

## Phase 3: User Story 2 — Sinalizar diferenças de configuração (Priority: P1)

**Goal**: `config_diff` do payload sinaliza explicitamente quais aspectos de configuração (modelos, perfis, N, parâmetros de geração, timeout) divergem entre os dois benchmarks — e indica claramente quando não há nenhuma diferença.

**Independent Test**: Comparar dois benchmarks com `number_of_executions` diferente; `config_diff.differences` contém uma entrada `{"aspect": "number_of_executions", ...}`. Comparar um benchmark consigo mesmo em config (dois registros idênticos) resulta em `config_diff.identical=true`.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 2

- [X] T010 [P] [US2] Escrever testes unitários de diff de configuração em `test_benchmark_comparison_service.py`: `number_of_executions`/`timeout_seconds`/`generation_parameters.{temperature,seed,num_predict,num_ctx}` diferentes aparecem em `differences`; conjuntos de `slm_models`/`hardware_profiles` parcialmente diferentes retornam `common`/`only_a`/`only_b` corretos; configuração idêntica → `identical=True`, `differences=[]`
- [X] T011 [P] [US2] Escrever teste de contrato do bloco `config_diff` em `test_api.py`: dois benchmarks com parâmetros de geração diferentes retornam a diferença sinalizada; dois benchmarks com config idêntica retornam `identical=true`

### Implementação para User Story 2

- [X] T012 [US2] Implementar `_diff_scalar_fields(benchmark_a, benchmark_b) -> list[dict]` em `benchmark_comparison_service.py`: compara `number_of_executions`, `timeout_seconds` e os 4 campos de `generation_parameters` listados no FR-007, retornando só os que divergem (depende de T010 falhando)
- [X] T013 [US2] Implementar `_diff_sets(benchmark_a, benchmark_b) -> dict` em `benchmark_comparison_service.py`: monta `models` e `hardware_profiles` (`common`/`only_a`/`only_b`) a partir de `slm_models.all()`/`hardware_profiles.all()` dos dois benchmarks (depende de T010 falhando)
- [X] T014 [US2] Integrar `config_diff` (`differences` + `identical` computado a partir de `differences`/`only_a`/`only_b` vazios + `models` + `hardware_profiles`) no retorno de `compare()` (depende de T012, T013)

**Checkpoint**: User Stories 1 e 2 funcionam de forma independente — comparação traz métricas de desempenho **e** diferenças de configuração.

---

## Phase 4: User Story 3 — Impedir comparação com dados insuficientes (Priority: P2)

**Goal**: A comparação recusa, com mensagem clara, comparar um benchmark consigo mesmo, um benchmark inexistente, ou um benchmark sem nenhuma execução `COMPLETED`.

**Independent Test**: `GET .../comparar/?benchmark_a=<id>&benchmark_b=<id>` (mesmo id) retorna 400 com mensagem explicando o motivo. `GET .../comparar/` com um benchmark `PENDING` sem execuções retorna 400 dizendo qual benchmark não tem dados.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 3

- [X] T015 [P] [US3] Escrever testes unitários de validação em `test_benchmark_comparison_service.py`: `compare()` levanta `ValueError` quando `benchmark_a.pk == benchmark_b.pk` (FR-002); levanta `ValueError` quando um dos dois não tem nenhuma `Execution` `COMPLETED`, com o nome/id do benchmark afetado na mensagem (FR-004)
- [X] T016 [P] [US3] Escrever testes de contrato em `test_api.py`: 400 ao comparar benchmark consigo mesmo; 400 quando um benchmark não tem execução concluída; 404 quando um id não existe; 400 quando `benchmark_a`/`benchmark_b` está ausente ou não é UUID válido

### Implementação para User Story 3

- [X] T017 [US3] Implementar validação no início de `BenchmarkComparisonService.compare()`: `ValueError("Não é possível comparar um benchmark consigo mesmo.")` se mesmo pk (FR-002); `ValueError` citando nome/id do benchmark sem execuções `COMPLETED` (FR-004) — chamada antes de montar `metrics`/`config_diff` (depende de T015 falhando)
- [X] T018 [US3] Atualizar o action `compare` em `benchmark_viewset.py`: validar presença/formato UUID de `benchmark_a`/`benchmark_b` (400), capturar `BenchmarkConfig.DoesNotExist` → 404 com o id que faltou, capturar `ValueError` do serviço → 400 com `{"error": str(e)}`, `logger.warning` estruturado em cada rejeição (mesmo padrão do action `execute`) (depende de T003, T016 falhando, T017)

**Checkpoint**: User Stories 1, 2 e 3 funcionam de forma independente — comparação recusa corretamente entradas inválidas, sem quebrar os casos válidos já cobertos por US1/US2.

---

## Phase 5: User Story 4 — Comparar consumo de recursos e qualidade de resposta (Priority: P2)

**Goal**: `metrics.resources`, `metrics.quality` e `metrics.disk` trazem, respectivamente, RAM/CPU/clock/temperatura agregados, um indicador simplificado de qualidade de resposta e o tamanho em disco dos modelos usados — cada um sinalizando `available=false` quando não há dado, em vez de valor zerado.

**Independent Test**: Comparar dois benchmarks cujas execuções têm `ResourceUsageSample` e prompts com `expected_response`; `metrics.resources.available=true` e `metrics.quality.available=true`, com `favorable` correto. Comparar um benchmark sem nenhuma amostra de recurso retorna `metrics.resources.available=false` pra aquele lado.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 4

- [X] T019 [P] [US4] Escrever testes unitários de `AnalyticsService.aggregate_resource_usage` em `Backend/tests/benchmarks/test_analytics_io.py`: agrega `peak_ram_mb` (max), `avg_cpu_percent`/`avg_cpu_freq_mhz`/`avg_temperature_celsius` (média) a partir de `ResourceUsageSample`s simuladas; `throttling_suspected` vira `True` se qualquer amostra tiver `True`; retorna `{"available": False}` quando não há amostra (ou todas `sampling_method=unavailable`) — método chamado **uma vez por benchmark** (não recebe os dois de uma vez)
- [X] T020 [P] [US4] Escrever testes unitários de `AnalyticsService.aggregate_response_quality` em `test_analytics_io.py`: agrega `exact_match_rate`/`avg_jaccard_similarity` só sobre execuções cujo prompt tem `expected_response`; retorna `{"available": False}` quando nenhuma execução tem ground-truth — mesma observação de T019 (uma chamada por benchmark)
- [X] T021 [P] [US4] Escrever testes unitários dos blocos `metrics.resources`/`metrics.quality`/`metrics.disk` em `test_benchmark_comparison_service.py` (achado A1 do `/speckit-analyze`): `available_a`/`available_b` refletem corretamente o `available` retornado por cada chamada de T023/T024; `favorable` correto quando ambos disponíveis (RAM/CPU menor vence, clock/temperatura seguem FR-006, qualidade maior vence) e `None` quando só um lado disponível (`a`/`b` também vêm `None` para o lado sem dado); `disk.models` sem `favorable`
- [X] T022 [P] [US4] Escrever teste de contrato dos blocos `resources`/`quality`/`disk` em `test_api.py`, incluindo o caso de disponibilidade mista (`available_a=false`, `available_b=true`) — campos do lado sem dado vêm `null`, nunca `0` (FR-005a/FR-005b/SC-006), `favorable=null` nesse caso

### Implementação para User Story 4

- [X] T023 [US4] Implementar `AnalyticsService.aggregate_resource_usage(execution_ids: list[str]) -> dict` em `Backend/benchmarks/services/analytics_service.py`, consultando `ollama_metrics.models.ResourceUsageSample.objects.filter(execution_id__in=execution_ids)`, retornando `{"available": bool, ...}` de **um** benchmark por chamada (depende de T019 falhando)
- [X] T024 [US4] Implementar `AnalyticsService.aggregate_response_quality(executions) -> dict` em `analytics_service.py`, reaproveitando `analyze_response_quality` já existente, filtrando por `prompt.expected_response` preenchido, retornando `{"available": bool, ...}` de um benchmark por chamada (depende de T020 falhando)
- [X] T025 [US4] Implementar `_compare_resources`/`_compare_quality` em `benchmark_comparison_service.py`: chama os dois métodos novos de `AnalyticsService` uma vez pra `benchmark_a` e uma vez pra `benchmark_b`, monta `available_a`/`available_b` a partir dos dois retornos, e aplica `_favorable` (T006, já retorna `None` quando falta valor) em cada métrica — sem eleger vencedor quando `available_a` ou `available_b` é `False` (depende de T006, T023, T024)
- [X] T026 [US4] Implementar `_compare_disk(benchmark_a, benchmark_b) -> dict` em `benchmark_comparison_service.py`, a partir de `OllamaMetric.model_disk_size_bytes` mais recente por modelo (US-16) — sem `favorable`
- [X] T027 [US4] Integrar `metrics.resources`/`metrics.quality`/`metrics.disk` no retorno de `compare()` (depende de T025, T026)

**Checkpoint**: Todas as 4 User Stories completas e independentemente testáveis — comparação completa (desempenho + recursos + qualidade + disco + diff de configuração + validação de entrada).

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validação final, documentação da API, regressão.

- [X] T028 [P] Rodar a suíte desta US: `cd Backend && .\.venv\Scripts\pytest tests/benchmarks/test_benchmark_comparison_service.py tests/benchmarks/test_analytics_io.py tests/benchmarks/test_api.py -v`
- [X] T029 Rodar a suíte completa do backend (regressão): `cd Backend && .\.venv\Scripts\pytest -q`
- [X] T030 [P] Documentar o endpoint via `@extend_schema` (drf-spectacular) no action `compare` em `benchmark_viewset.py`, seguindo o padrão já usado em `executar`/`progresso`/`resultados` — summary, description, exemplos de erro (400×3, 404), `tags=["Benchmarks"]`
- [X] T031 Validar os 7 cenários de `specs/021-comparar-benchmarks-distintos/quickstart.md` manualmente (curl)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: Sem dependências — iniciar imediatamente. BLOQUEIA todas as US.
- **US1 (Phase 2)**: Depende de Phase 1 completa
- **US2 (Phase 3)**: Depende de Phase 1 completa — independente de US1 (bloco `config_diff` não depende de `metrics.performance`), mas ambas compartilham o mesmo `compare()` então integrar depois de US1 evita conflito de merge no mesmo método
- **US3 (Phase 4)**: Depende de Phase 1 completa; T018 também toca o action já criado em T003 (mesmo arquivo de US1/US2 na view, mas método/trecho diferente)
- **US4 (Phase 5)**: Depende de Phase 1 completa e de T006 (`_favorable`, criado em US1) — independente de US2/US3 em termos de dado, mas reaproveita o helper
- **Polish (Phase 6)**: Depende de todas as US desejadas estarem completas

### User Story Dependencies

- **US1 (P1)**: Pode começar após Phase 1 — sem dependência de outras US
- **US2 (P1)**: Pode começar após Phase 1 — sem dependência de dado de US1, mas ver nota de merge acima
- **US3 (P2)**: Pode começar após Phase 1 — validação independente do conteúdo de `metrics`/`config_diff`
- **US4 (P2)**: Pode começar após Phase 1 + T006 (US1) — bloco de métricas adicional, não depende de US2/US3

### Within Each User Story

- Testes (T004/T005, T010/T011, T015/T016, T019-T022) escritos e **falhando** antes da implementação
- Dentro de cada US: helper/agregação → composição do bloco → integração no `compare()` → confirmação do teste de contrato

### Parallel Opportunities

- T002 pode rodar em paralelo com o resto de T001 sendo finalizado (mesma dependência, arquivo diferente)
- T004/T005 (US1), T010/T011 (US2), T015/T016 (US3), T019/T020/T021/T022 (US4) — todos os testes de uma mesma US, arquivos diferentes ou blocos independentes dentro do mesmo arquivo de teste
- T023/T024 (US4) — métodos independentes em `analytics_service.py`, podem ser implementados em paralelo por pessoas diferentes antes de T025 depender dos dois

---

## Parallel Example: User Story 1

```bash
# Escrever os testes de US1 em paralelo (arquivos diferentes):
Task: T004 — test_benchmark_comparison_service.py (helper _favorable)
Task: T005 — test_api.py (contrato metrics.performance)
```

## Parallel Example: User Story 4

```bash
# Escrever os testes de US4 em paralelo (arquivos/blocos diferentes):
Task: T019 — test_analytics_io.py (aggregate_resource_usage)
Task: T020 — test_analytics_io.py (aggregate_response_quality)
Task: T021 — test_benchmark_comparison_service.py (blocos resources/quality/disk)
Task: T022 — test_api.py (contrato resources/quality/disk)

# Depois dos testes falhando, implementação em paralelo:
Task: T023 — aggregate_resource_usage
Task: T024 — aggregate_response_quality
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Foundational
2. Completar Phase 2: User Story 1
3. **PARAR e VALIDAR**: `pytest Backend/tests/benchmarks/test_benchmark_comparison_service.py Backend/tests/benchmarks/test_api.py -v -k performance` + quickstart Cenário 1
4. Demo: comparar dois benchmarks reais via curl, conferir `metrics.performance`

### Incremental Delivery

1. Foundational → endpoint existe, payload vazio
2. US1 → métricas de desempenho lado a lado → checkpoint (MVP!)
3. US2 → diferenças de configuração → checkpoint
4. US3 → validação de entrada (recusa comparação inválida) → checkpoint
5. US4 → recursos + qualidade + disco → checkpoint final, US-21 completa
6. Polish → suíte completa verde, quickstart validado, doc OpenAPI

### Parallel Team Strategy

Com múltiplos desenvolvedores, após Phase 1:
- Dev A: US1 (desempenho) → depois US4 (depende do helper `_favorable` de US1)
- Dev B: US2 (config diff) — independente
- Dev C: US3 (validação) — independente, mas integra no mesmo action de US1/US2 (coordenar merge)

---

## Notes

- **Achados do `/speckit-analyze` (2026-08-17)** já incorporados nas tasks acima: A1 (disponibilidade `available_a`/`available_b` por lado, não um único `available`) em T021/T022/T023/T024/T025; U1 (favorito `null` quando amostra warm insuficiente, FR-006a) em T005/T006/T007/T009; G1 (cobertura de FR-011, conjuntos disjuntos) em T005. Ver spec.md, seção "Achados do `/speckit-analyze`".
- `[P]` = arquivos diferentes (ou blocos claramente independentes do mesmo arquivo de teste), sem dependências pendentes
- Testes DEVEM falhar antes da implementação (Red-Green-Refactor — Princípio II da constituição)
- Nenhuma migration nesta US — todos os dados já existem (`BenchmarkConfig`, `Execution`, `OllamaMetric`, `ResourceUsageSample`)
- `benchmark_comparison_service.py` e o action `compare` em `benchmark_viewset.py` são tocados por várias US (T001/T003 na Foundational, T018 em US3) — coordenar pra evitar conflito de merge se trabalhado em paralelo por pessoas diferentes
- Commit recomendado após cada checkpoint de US (T009 US1, T014 US2, T018 US3, T027 US4)
