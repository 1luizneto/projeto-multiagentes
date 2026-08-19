---
description: "Task list — US-19 Exportar Resultados em JSON"
---

# Tasks: Exportar Resultados em JSON (US-19)

**Input**: Design documents from `specs/019-exportar-resultados-json/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅ | quickstart.md ✅

**Tests**: Incluídos — obrigatórios por constituição (Princípio II: Testes Automatizados no Core).
Seguir ciclo Red-Green-Refactor: escrever testes → confirmar falha → implementar → verde.

**Organization**: Esta US tem uma única user story (P1) — a spec não desmembra em US2/US3. As fases seguem o padrão do projeto (Foundational bloqueante → User Story → Polish) mesmo assim, pra manter marcos de commit pequenos e claros.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: US1 = Exportar resultados completos de um benchmark
- Caminhos absolutos a partir de `Backend/`

## Path Conventions

- **App**: `Backend/benchmarks/` (services, views, urls já existentes)
- **Tests**: `Backend/tests/benchmarks/`

---

## Phase 1: Foundational (Blocking Prerequisites)

**Purpose**: Infraestrutura mínima que DEVE existir antes da user story poder ser implementada. Sem fase de Setup separada — esta US reaproveita 100% da infraestrutura já existente (app `benchmarks`, DRF router, pytest/pytest-django já configurados), nenhuma dependência ou migration nova (plan.md, Technical Context).

**⚠️ CRÍTICO**: A user story não pode começar antes desta fase estar completa.

- [X] T001 Criar `ResultsExportService` (esqueleto) em `Backend/benchmarks/services/results_export_service.py`: classe com método público `build_export_dict(self, benchmark: BenchmarkConfig) -> dict`, retornando por enquanto só `{"benchmark": {"id": str(benchmark.id), "name": benchmark.name}, "config": {}, "config_source": None, "config_checksum": None, "hardware_profiles": [], "results": [], "exported_at": <iso timestamp>}`
- [X] T002 [P] Exportar `ResultsExportService` em `Backend/benchmarks/services/__init__.py` (`__all__`, mesmo padrão de `AnalyticsService`/`BenchmarkComparisonService`) (depende de T001)
- [X] T003 Adicionar `@action(detail=True, methods=["get"], url_path="exportar-resultados")` `export_results(self, request, pk=None)` em `Backend/benchmarks/views/benchmark_viewset.py`: busca `BenchmarkConfig.objects.get(pk=pk)` explicitamente (não `self.get_object()`) para poder capturar `BenchmarkConfig.DoesNotExist` → `logger.warning` estruturado + `Response({"error": f"Benchmark '{pk}' não encontrado."}, status=404)` — mesmo padrão de corpo de erro já usado por `compare()` (US-21), consistente com `contracts/exportar-resultados.md`; no caminho feliz, `logger.info` estruturado da solicitação (id do benchmark), chama `ResultsExportService().build_export_dict(benchmark)`, retorna `Response(data)` (depende de T001)

**Checkpoint**: `GET /api/v1/benchmarks/benchmarks/{id}/exportar-resultados/` responde 200 com payload mínimo pra um benchmark existente, e 404 pra um id inexistente — pronto pra US1 preencher as seções de verdade.

---

## Phase 2: User Story 1 — Exportar resultados completos de um benchmark (Priority: P1) 🎯 MVP

**Goal**: O endpoint retorna o documento JSON completo — configuração usada (do snapshot ou reconstruída ao vivo), perfis de hardware associados, e uma entrada por execução persistida com suas métricas de latência/throughput e consumo de recursos (ou `null` quando ausentes).

**Independent Test**: Exportar um benchmark com execuções `COMPLETED`, `FAILED`/`TIMEOUT` e sem nenhuma execução (três benchmarks diferentes) — cada caso descrito em spec.md, Acceptance Scenarios 1-4.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 1

- [X] T004 [P] [US1] Escrever testes unitários da seção de config em `Backend/tests/benchmarks/test_results_export_service.py` (novo arquivo): quando `benchmark.snapshot` existe, `config` == `snapshot.full_config`, `config_source == "snapshot"`, `config_checksum == snapshot.checksum`; quando não existe, `config` bate com `ConfigurationExporter.build_config_dict(benchmark)`, `config_source == "live"`, `config_checksum is None`; em ambos os casos, `BenchmarkConfiguration.objects.count()` não muda antes/depois da chamada (research.md, Decisão 2 — nenhum snapshot novo como efeito colateral)
- [X] T005 [P] [US1] Escrever testes unitários da lista de perfis de hardware em `test_results_export_service.py`: `hardware_profiles` reflete `benchmark.hardware_profiles.all()` (id/name/vcpus/ram_mb) tanto quando o benchmark tem snapshot quanto quando não tem — sempre ao vivo (research.md, Decisão 3)
- [X] T006 [P] [US1] Escrever testes unitários da montagem de `results` em `test_results_export_service.py`: uma entrada por `Execution` do benchmark, incluindo `model_name`/`prompt_label`/`hardware_profile`/`attempt_number`/`status`/`generated_response`/`response_time`/`generated_tokens`/`is_cold_start`/`error`/`quality_metrics` corretos; execução com `OllamaMetric`/`ResourceUsageSample` correspondente (mesmo `execution_id`) preenche `latency_metrics`/`resource_metrics` com os valores reais; execução sem registro correspondente (ex.: status `FAILED`/`TIMEOUT`/`SKIPPED`/`PENDING`) tem `latency_metrics: None` e `resource_metrics: None` — nunca campos zerados (spec.md FR-008); execução sem `hardware_profile` associado (`SET_NULL`) tem `"hardware_profile": None`
- [X] T007 [P] [US1] Escrever teste unitário de benchmark sem nenhuma execução em `test_results_export_service.py`: `results == []`, demais seções (`config`/`hardware_profiles`) preenchidas normalmente (spec.md, Acceptance Scenario 4)
- [X] T008 [P] [US1] Escrever testes de contrato em `Backend/tests/benchmarks/test_api.py`: `GET .../exportar-resultados/` de um benchmark com execuções `COMPLETED` + `FAILED` retorna 200 com todas as seções documentadas em `contracts/exportar-resultados.md` (incluindo o caso de bloco de métrica `null`) — incluir `json.dumps(response.data)` sem erro pra auditar SC-004 automaticamente, além da validação manual do quickstart; benchmark sem execuções retorna 200 com `results: []`; benchmark inexistente retorna 404 com corpo `{"error": "Benchmark '<uuid>' não encontrado."}` (não o `{"detail": "Not found."}` padrão do DRF — ver T003)

### Implementação para User Story 1

- [X] T009 [US1] Implementar `_build_config_section(benchmark) -> tuple[dict, str, str | None]` em `results_export_service.py`: usa `benchmark.snapshot.full_config`/`checksum` quando existir (`config_source="snapshot"`), senão chama `ConfigurationExporter.build_config_dict(benchmark)` (`config_source="live"`, `checksum=None`) — nunca chama `generate_snapshot`/`.save()` (depende de T004 falhando)
- [X] T010 [US1] Implementar `_hardware_profiles_section(benchmark) -> list[dict]` em `results_export_service.py`, a partir de `benchmark.hardware_profiles.all()` (depende de T005 falhando)
- [X] T011 [US1] Implementar `_build_results_section(benchmark) -> list[dict]` em `results_export_service.py`: busca `benchmark.executions.all()`, busca `OllamaMetric.objects.filter(execution_id__in=[...])` e `ResourceUsageSample.objects.filter(execution_id__in=[...])` de uma vez (evita N+1, research.md Decisão 4), monta dicionários indexados por `execution_id`, monta cada entrada de `results` com `latency_metrics`/`resource_metrics` = `None` quando não houver registro correspondente (depende de T006, T007 falhando)
- [X] T012 [US1] Integrar as três seções + bloco `benchmark` (id/name/description/status/number_of_executions) + `exported_at` no retorno de `ResultsExportService.build_export_dict()` (depende de T009, T010, T011)
- [X] T013 [US1] Confirmar T008 passa (endpoint retorna o documento completo de ponta a ponta) (depende de T003, T012)

**Checkpoint**: User Story 1 totalmente funcional e testável de forma independente — US-19 completa (única user story da spec).
Rodar: `pytest Backend/tests/benchmarks/test_results_export_service.py Backend/tests/benchmarks/test_api.py -v -k export`

---

## Phase 3: Polish & Cross-Cutting Concerns

**Purpose**: Validação final, documentação da API, regressão.

- [X] T014 [P] Rodar a suíte desta US: `cd Backend && .\.venv\Scripts\pytest tests/benchmarks/test_results_export_service.py tests/benchmarks/test_api.py -v`
- [X] T015 Rodar a suíte completa do backend (regressão): `cd Backend && .\.venv\Scripts\pytest -q`
- [X] T016 [P] Documentar o endpoint via `@extend_schema` (drf-spectacular) no action `export_results` em `benchmark_viewset.py`, seguindo o padrão já usado em `executar`/`progresso`/`resultados`/`comparar` — summary, description, exemplo de resposta 200, exemplo de 404, `tags=["Benchmarks"]`
- [X] T017 Validar os 7 cenários de `specs/019-exportar-resultados-json/quickstart.md` manualmente (curl)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: Sem dependências — iniciar imediatamente. BLOQUEIA a user story.
- **US1 (Phase 2)**: Depende de Phase 1 completa.
- **Polish (Phase 3)**: Depende da US1 completa.

### Within User Story 1

- Testes (T004-T008) escritos e **falhando** antes da implementação (T009-T013).
- Dentro da implementação: seções independentes (config, hardware_profiles, results) → integração → confirmação do teste de contrato.

### Parallel Opportunities

- T002 pode rodar em paralelo com o resto de T001 sendo finalizado (mesma dependência, arquivo diferente).
- T004/T005/T006/T007/T008 — todos os testes de US1, blocos independentes dentro dos mesmos dois arquivos (ou arquivo novo `test_results_export_service.py`), sem dependência entre si.
- T009/T010 — métodos independentes em `results_export_service.py` (config vs. hardware_profiles), podem ser implementados em paralelo antes de T011/T012 juntarem tudo.
- T014/T016 — suíte da US e documentação OpenAPI são independentes entre si.

---

## Parallel Example: User Story 1

```bash
# Escrever os testes de US1 em paralelo (arquivos/blocos diferentes):
Task: T004 — test_results_export_service.py (seção config: snapshot vs. live)
Task: T005 — test_results_export_service.py (seção hardware_profiles)
Task: T006 — test_results_export_service.py (seção results: métricas presentes/ausentes)
Task: T007 — test_results_export_service.py (benchmark sem execuções)
Task: T008 — test_api.py (contrato HTTP: 200/200 vazio/404)

# Depois dos testes falhando, implementação em paralelo:
Task: T009 — _build_config_section
Task: T010 — _hardware_profiles_section
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Foundational.
2. Completar Phase 2: User Story 1.
3. **PARAR e VALIDAR**: `pytest Backend/tests/benchmarks/test_results_export_service.py Backend/tests/benchmarks/test_api.py -v` + quickstart Cenário 1.
4. Demo: exportar um benchmark real via curl, conferir as 4 seções do JSON.

### Incremental Delivery

1. Foundational → endpoint existe, payload mínimo.
2. US1 → documento completo (config + perfis + resultados com métricas) → checkpoint (MVP! — única user story, US-19 completa aqui).
3. Polish → suíte completa verde, quickstart validado, doc OpenAPI.

---

## Notes

- `[P]` = arquivos diferentes (ou blocos claramente independentes do mesmo arquivo de teste), sem dependências pendentes.
- Testes DEVEM falhar antes da implementação (Red-Green-Refactor — Princípio II da constituição).
- Nenhuma migration nesta US — todos os dados já existem (`BenchmarkConfig`, `BenchmarkConfiguration`, `Execution`, `HardwareProfile`, `OllamaMetric`, `ResourceUsageSample`).
- Commit recomendado após cada checkpoint: Foundational (T003), US1 (T013), Polish (T017) — 3 marcos, consistente com a instrução de ir separando os marcos de commit ao longo da implementação.
