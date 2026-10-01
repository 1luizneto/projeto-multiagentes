---

description: "Task list template for feature implementation"
---

# Tasks: Desempenho do Orquestrador e Reprodutibilidade dos Resultados (RNF-01 e RNF-02)

**Input**: Design documents from `/specs/rnf01-02-desempenho-reprodutibilidade/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Tests**: incluídas e obrigatórias — a constituição do projeto (Princípio II) exige testes automatizados em todo código do core (motor de execução, coleta de métricas, orquestração), o que cobre 100% do escopo desta feature.

**Organization**: tarefas agrupadas por user story (spec.md), na ordem de prioridade P1 → P1 → P2.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência entre si)
- **[Story]**: US1, US2 ou US3 (mapeiam para as user stories de spec.md)
- Caminhos de arquivo são relativos à raiz do repositório (prefixo `Backend/`)

---

## Phase 1: Setup

**Purpose**: configuração compartilhada mínima necessária antes de qualquer story.

- [X] T001 [P] Adicionar a configuração `ORCHESTRATOR_OVERHEAD_THRESHOLD_PERCENT = 5` (limiar padrão, FR-004/SC-002, sobrescrevível via variável de ambiente) em `Backend/config/settings.py`

---

## Phase 2: Foundational

**Purpose**: baseline antes de introduzir os models novos — nenhuma das três user stories depende de infraestrutura nova além do Setup (cada uma toca um app/model diferente e pode começar assim que o Setup terminar).

**⚠️ CRITICAL**: confirmar que não há migrations pendentes de trabalho anterior antes de gerar as migrations novas desta feature.

- [X] T002 Rodar `python manage.py makemigrations --check --dry-run` em `Backend/` e resolver qualquer pendência encontrada antes de prosseguir (baseline limpo para as migrations de `OrchestratorOverheadSample` e `RunEnvironmentSnapshot`)

**Checkpoint**: baseline pronto — US1 e US2 podem começar em paralelo (tocam apps diferentes: `ollama_metrics` e `benchmarks`); US3 depende de US2 (ver Dependencies).

---

## Phase 3: User Story 1 - Confiar que o overhead do orquestrador não distorce as métricas (Priority: P1) 🎯 MVP

**Goal**: medir o consumo de CPU/RAM do próprio processo orquestrador por célula, expressá-lo como % do orçamento do perfil daquela célula, e sinalizar quando ultrapassa o limiar aceitável (RNF-01, FR-001 a FR-004).

**Independent Test**: rodar um benchmark já configurado e, em `GET /api/v1/benchmarks/benchmarks/{id}/resultados/`, conferir que cada item de `cells[]` traz `orchestrator_overhead` com `avg_cpu_percent`, `peak_ram_mb`, `cpu_budget_percent`, `ram_budget_percent` e `threshold_exceeded` (quickstart.md, Cenário 1).

### Tests for User Story 1

> Escrever estes testes primeiro; devem falhar antes da implementação (constituição, Princípio II).

- [X] T003 [US1] Escrever testes do sampler de overhead do orquestrador (mede `psutil.Process(os.getpid())`, tolera falha sem quebrar a célula) e do model `OrchestratorOverheadSample` em `Backend/ollama_metrics/tests.py`

### Implementation for User Story 1

- [X] T004 [US1] Criar model `OrchestratorOverheadSample` em `Backend/ollama_metrics/models.py` (campos conforme data-model.md: `execution_id` texto — não FK, convenção do app —, `repetition_number`, `peak_ram_mb`, `avg_cpu_percent`, `sample_count`, `sampling_interval_ms`, `created_at`)
- [X] T005 [US1] Gerar a migration do model novo: `python manage.py makemigrations ollama_metrics` (depende de T004)
- [X] T006 [US1] Implementar o sampler do processo orquestrador (novo `SamplingMethod` "ORCHESTRATOR_SELF" e uma função `medir_overhead_orquestrador_durante(func, *args, **kwargs)` espelhando `medir_recursos_durante`) em `Backend/ollama_metrics/services.py` (depende de T004; deve satisfazer T003)
- [X] T007 [US1] Implementar `registrar_amostragem_overhead_orquestrador()` (persiste `OrchestratorOverheadSample`) e os cálculos derivados `cpu_budget_percent`/`ram_budget_percent`/`threshold_exceeded` (contra `ORCHESTRATOR_OVERHEAD_THRESHOLD_PERCENT` de T001 e o perfil da célula; retornar `None` para os três quando `execution.hardware_profile` for `None` — achado U1 do `/speckit-analyze`, perfil excluído após a execução via US-03) em `Backend/ollama_metrics/services.py` (depende de T006)
- [X] T008 [US1] Chamar `medir_overhead_orquestrador_durante` em paralelo à amostragem já existente do container (`medir_recursos_durante`) dentro de `BenchmarkExecutor._process_task` e persistir via `registrar_amostragem_overhead_orquestrador()`, em `Backend/benchmarks/services/benchmark_executor.py` (depende de T007)
- [X] T009 [P] [US1] Estender `BenchmarkExecutor.generate_results()` para incluir o bloco `orchestrator_overhead` por célula (ou `null` quando indisponível) em `Backend/benchmarks/services/benchmark_executor.py` (depende de T008)
- [X] T010 [P] [US1] Estender `ResultsExportService.build_export_dict()` para incluir `orchestrator_overhead` em cada item de `results[]` em `Backend/benchmarks/services/results_export_service.py` (depende de T008)
- [X] T011 [P] [US1] Logar aviso estruturado (RNF-05: `run_id`/`execution_id`, timestamp) quando `threshold_exceeded` for `True`, em `Backend/ollama_metrics/services.py` (depende de T007)
- [X] T012 [US1] Escrever teste de integração fim-a-fim: executar um benchmark e confirmar `orchestrator_overhead` presente em `resultados` e `exportar-resultados`, em `Backend/tests/integration/benchmarks/test_benchmark_executor.py` (depende de T009, T010)

**Checkpoint**: RNF-01 funcional e testável de forma independente (quickstart.md, Cenário 1).

---

## Phase 4: User Story 2 - Saber exatamente o que rodou em cada benchmark (Priority: P1)

**Goal**: registrar, por rodada de execução (`run_number`), as versões de Docker e Ollama, disponíveis junto das versões de modelo já existentes (RNF-02, FR-005 a FR-008).

**Independent Test**: rodar um benchmark e, em `GET .../resultados/` e `GET .../exportar-resultados/`, conferir o bloco `environment` com `docker_version`, `ollama_version` e a lista de modelos com `exact_version` (quickstart.md, Cenário 2).

### Tests for User Story 2

- [X] T013 [US2] Escrever testes do model `RunEnvironmentSnapshot` (imutabilidade após a 1ª escrita — incluindo `generation_parameters_snapshot` —, `unique_together` benchmark+run_number, flags `*_determined`) em `Backend/tests/benchmarks/test_run_environment_snapshot.py`

### Implementation for User Story 2

- [X] T014 [US2] Criar model `RunEnvironmentSnapshot` em `Backend/benchmarks/models/run_environment_snapshot.py` (campos conforme data-model.md, incluindo `generation_parameters_snapshot` JSONField — base para o gate de configuração-base de FR-009/FR-013 na US3, achado C1 do `/speckit-analyze`; `save()` sobrescrito para recusar update, mesmo padrão de `BenchmarkConfiguration`) e registrar em `Backend/benchmarks/models/__init__.py` (deve satisfazer T013)
- [X] T015 [US2] Gerar a migration do model novo: `python manage.py makemigrations benchmarks` (depende de T014)
- [X] T016 [US2] Implementar a captura de versão de Docker (`docker.from_env().version()["Version"]`) e de Ollama (`GET /api/version` no container restrito do perfil) com tratamento de falha → `*_determined=False` (FR-008), em `Backend/benchmarks/services/benchmark_executor.py` (depende de T015)
- [X] T017 [US2] Criar (ou reaproveitar, se já existir para a rodada) um `RunEnvironmentSnapshot` por `run_number` no início de `BenchmarkExecutor.execute_all()`/`_run_profile_cells()`, capturando junto `generation_parameters_snapshot = benchmark.generation_parameters.to_dict()` (método já existente) no mesmo instante, em `Backend/benchmarks/services/benchmark_executor.py` (depende de T016)
- [X] T018 [P] [US2] Estender `BenchmarkExecutor.generate_results()` para incluir o bloco `environment` (versões de Docker/Ollama da rodada atual + `exact_version` de cada modelo do benchmark) em `Backend/benchmarks/services/benchmark_executor.py` (depende de T017)
- [X] T019 [P] [US2] Estender `ResultsExportService.build_export_dict()` para incluir o bloco `environment` na raiz do documento exportado em `Backend/benchmarks/services/results_export_service.py` (depende de T017)
- [X] T020 [US2] Escrever teste de integração: executar um benchmark, reexecutá-lo (incrementa `run_number` via 011c), e confirmar dois `RunEnvironmentSnapshot` distintos corretamente surfaced em `resultados`/`exportar-resultados`, em `Backend/tests/integration/benchmarks/test_benchmark_executor.py` (depende de T018, T019)

**Checkpoint**: RNF-02 (parte 1) funcional e testável de forma independente (quickstart.md, Cenário 2). Pode ter sido desenvolvida em paralelo à User Story 1 (apps e arquivos-chave diferentes).

---

## Phase 5: User Story 3 - Verificar se repetir um benchmark reproduz os mesmos resultados (Priority: P2)

**Goal**: comparar duas rodadas (`run_number`) do mesmo benchmark em duas etapas (research.md Decisão 7): (1) gate bloqueante de configuração-base (FR-009/FR-013 — recusa se modelos, perfis, prompts ou parâmetros de geração/seed divergirem entre as rodadas); (2) se o gate passar, veredito de equivalência estatística de latência (reusando o teste de US-20b, FR-010) e sinalização não-bloqueante de divergência de ambiente Docker/Ollama (FR-011).

**Depends on**: User Story 2 completa (precisa de `RunEnvironmentSnapshot` com `generation_parameters_snapshot`, T014/T017).

**Independent Test**: reexecutar um benchmark já rodado e consultar `GET .../reprodutibilidade/`, conferindo `latency_equivalence.verdict` e `environment_diff`; editar o benchmark (ex.: seed) e reexecutar de novo, conferindo que a nova comparação é recusada com `400` (quickstart.md, Cenário 3).

### Tests for User Story 3

- [X] T021 [US3] Escrever testes de `ReproducibilityService.check()` cobrindo: (a) gate de configuração-base — recusa quando `run_a`/`run_b` têm conjuntos diferentes de model/perfil/prompt, ou `generation_parameters_snapshot` diferente entre as rodadas (FR-013); (b) com o gate passando, veredito "equivalent", veredito "divergent", e amostra warm insuficiente (`available: false`); (c) rodada inexistente (erro separado do caso (a), sem citar FR-013) — em `Backend/tests/benchmarks/test_reproducibility_service.py`

### Implementation for User Story 3

- [X] T022 [US3] Implementar `ReproducibilityService.check(benchmark, run_a, run_b)` em duas etapas — em `Backend/benchmarks/services/reproducibility_service.py` (depende de T014/T017; deve satisfazer T021):
  1. **Gate de configuração-base (FR-009/FR-013)**: compara os conjuntos de `model_id`/`hardware_profile_id`/`prompt_id` distintos entre `Execution.objects.filter(benchmark=benchmark, run_number=run_a)` e `...(run_number=run_b)`, e os dois `RunEnvironmentSnapshot.generation_parameters_snapshot`; se algo divergir, levanta `ConfigBaseMismatchError` listando os aspectos divergentes — **sem** calcular nada estatístico.
  2. **Comparação de resultado (FR-010/FR-011)**: só executada se o gate passar — reaproveita `AnalyticsService.get_warm_latencies`/`mann_whitney_u` (US-20b) para `latency_equivalence`, e compara `docker_version`/`ollama_version` dos dois `RunEnvironmentSnapshot` + `exact_version` dos modelos para `environment_diff` (mesmo formato de `_diff_config`, US-21) — aqui apenas informativo, nunca bloqueia.
- [X] T023 [P] [US3] Adicionar a ação `reprodutibilidade` (`GET`, query params `run_a`/`run_b` com defaults `current_run_number-1`/`current_run_number`) em `BenchmarkViewSet`, com **dois** casos de `400` distintos — (i) rodada inexistente/não concluída (validação de API, sem FR numerado) e (ii) `ConfigBaseMismatchError` de T022 traduzido para `400` com `config_base_diff` (este sim é FR-013, contracts/reprodutibilidade.md) —, e `404` para benchmark inexistente, em `Backend/benchmarks/views/benchmark_viewset.py` (depende de T022)
- [X] T024 [P] [US3] Logar estruturadamente (RNF-05: `benchmark_id`, `run_a`, `run_b`, veredito ou motivo da recusa do gate) cada verificação de reprodutibilidade em `Backend/benchmarks/services/reproducibility_service.py` (depende de T022)
- [X] T025 [US3] Escrever teste de integração do endpoint `GET .../reprodutibilidade/` cobrindo: veredito equivalente, divergência de ambiente (não bloqueia), rodada inválida (`400`, caso i) e configuração-base divergente após editar o benchmark entre rodadas (`400` com `config_base_diff`, caso ii, FR-013) — em `Backend/tests/integration/benchmarks/test_reproducibility_endpoint.py` (depende de T023)

**Checkpoint**: RNF-02 (parte 2) funcional e testável de forma independente (quickstart.md, Cenário 3). Todas as três user stories completas.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T026 [P] Atualizar `docs/arquitetura.md` (ou `docs/backend.md`) descrevendo o overhead do orquestrador e a verificação de reprodutibilidade
- [ ] T027 Executar manualmente os 3 cenários de `specs/rnf01-02-desempenho-reprodutibilidade/quickstart.md` contra um benchmark real
  - **Parcial (2026-10-01):** Cenário 1 e Cenário 2 executados com stack real (Docker 29.7.2, Ollama 0.32.14) — overhead e versões aparecem corretamente em `resultados`/`exportar-resultados`. Cenário 3 (reprodutibilidade com stack real) **não executado**; coberto só pelos testes automatizados (inclusive FR-013 ponta a ponta com Docker/Ollama mockados).
  - **Achado — SC-002 não atendida:** overhead do orquestrador medido em ~23% de um núcleo (11,5% do orçamento de CPU de um perfil 2 vCPU), acima do limiar de 5%; `threshold_exceeded: true` sinalizado corretamente. Hipótese não confirmada: o sampler de `docker stats` da US-15 (polling a cada 200ms no mesmo processo) é o principal custo. Fica como trabalho futuro.
- [X] T028 Rodar a suíte completa `pytest` em `Backend/` e confirmar 100% verde antes do merge (constituição, Princípio II)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sem dependências — T001 pode começar imediatamente.
- **Foundational (Phase 2)**: depende do Setup. Bloqueia a geração das migrations novas (T005, T015), mas não impede começar a escrever testes (T003, T013) antes disso.
- **User Stories (Phase 3-5)**: dependem do Foundational.
  - **US1** e **US2** são mutuamente independentes — podem ser desenvolvidas em paralelo (apps `ollama_metrics` vs. `benchmarks`, arquivos-chave diferentes, exceto pelo mesmo `benchmark_executor.py` tocado por ambas em pontos distintos — ver nota abaixo).
  - **US3** depende de **US2** (precisa de `RunEnvironmentSnapshot`, T014/T017) — não depende de US1.
- **Polish (Phase 6)**: depende de US1, US2 e US3 completas.

**Nota sobre conflito de arquivo**: US1 (T008, T009) e US2 (T017, T018) editam ambas `Backend/benchmarks/services/benchmark_executor.py`, em métodos diferentes (`_process_task` vs. `execute_all`/`_run_profile_cells`/`generate_results`). Se desenvolvidas em paralelo por pessoas diferentes, sincronizar antes de mergear para evitar conflito de merge nesse arquivo — não é uma dependência lógica, é um cuidado de execução simultânea.

### Within Each User Story

- Testes escritos e falhando antes da implementação (US1: T003; US2: T013; US3: T021).
- Model → migration → service/lógica → wiring no executor → exposição em `resultados`/`exportar-resultados` → teste de integração.

### Parallel Opportunities

- T001 (Setup) é o único da fase, mas não depende de nada — pode começar já.
- US1 e US2 (fases 3 e 4 inteiras) podem ser conduzidas em paralelo por pessoas diferentes (ver nota de conflito de arquivo acima).
- Dentro de US1: T009 e T010 (arquivos diferentes, mesma dependência T008) e T011 (arquivo próprio) podem rodar em paralelo entre si.
- Dentro de US2: T018 e T019 (arquivos diferentes, mesma dependência T017) podem rodar em paralelo.
- Dentro de US3: T023 e T024 (arquivos diferentes, mesma dependência T022) podem rodar em paralelo.

---

## Parallel Example: User Story 1

```bash
# Depois de T008 concluído, os dois pontos de exposição são independentes:
Task: "Estender generate_results() com orchestrator_overhead em Backend/benchmarks/services/benchmark_executor.py"
Task: "Estender build_export_dict() com orchestrator_overhead em Backend/benchmarks/services/results_export_service.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Completar Phase 1 (Setup) e Phase 2 (Foundational).
2. Completar Phase 3 (US1 — overhead do orquestrador).
3. **Validar independentemente** com o Cenário 1 de quickstart.md.
4. Esse é o MVP de RNF-01, entregável mesmo sem RNF-02.

### Incremental Delivery

1. Setup + Foundational → base pronta.
2. US1 → validar (Cenário 1) → RNF-01 entregue.
3. US2 → validar (Cenário 2) → metade de RNF-02 entregue (proveniência de versões).
4. US3 (depende de US2) → validar (Cenário 3) → RNF-02 completo.
5. Polish → docs atualizadas, suíte de testes 100% verde.

### Parallel Team Strategy

Com duas pessoas: uma conduz US1 (app `ollama_metrics`), outra conduz US2 (app `benchmarks`, models). US3 só começa depois que US2 estiver completa (dependência real de dado, não apenas de arquivo).

---

## Notes

- Nenhuma dependência nova de terceiros — tudo reaproveita `psutil`/`docker`/`ollama`/stdlib já presentes em `Backend/requirements.txt` (ver research.md, Sumário de dependências).
- `[P]` aqui significa arquivos diferentes E dependência satisfeita — não usar em duas tarefas que editam o mesmo arquivo.
- Commitar após cada tarefa ou grupo lógico; parar em qualquer checkpoint para validar a story isoladamente.
