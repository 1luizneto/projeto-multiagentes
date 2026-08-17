---
description: "Task list for US-13b — Separar Cold Start de Warm Inference"
---

# Tasks: Separar Cold Start de Warm Inference

**Input**: Design documents from `specs/013b-cold-start-warm-inference/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | quickstart.md ✅ (sem contracts/ — não há endpoint novo)

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos distintos, ou mesmo arquivo/funções não sobrepostas, sem dependências incompletas)
- **[Story]**: A qual User Story pertence ([US1], [US2], [US3], [US4])

---

## Phase 1: Setup

**Purpose**: Corrigir a regressão pré-existente em `BenchmarkConfig.timeout_seconds` (research.md, Decisão 5) — hoje impede qualquer execução real de benchmark (`AttributeError`), e é pré-requisito pra testar esta feature de ponta a ponta. Incluída no escopo desta US por decisão do usuário (sessão de planejamento, 2026-08-11), embora não seja parte do critério de aceite da US-13b em si.

- [X] T001 Em `Backend/benchmarks/models/benchmark_config.py`: mover a declaração de `timeout_seconds` de dentro do método `clean()` (onde hoje é só uma variável local, nunca vira atributo real do model) para campo de classe de `BenchmarkConfig`, com a MESMA definição já registrada pela migration `0006_benchmarkconfig_timeout_seconds.py` (`models.PositiveIntegerField(default=120, help_text="Tempo máximo (em segundos) que uma inferência pode levar antes de ser abortada e marcada como TIMEOUT.")`); manter a validação `if self.timeout_seconds < 1` dentro de `clean()`, agora referenciando o atributo real
- [X] T002 [P] Confirmar que nenhuma migration nova é necessária: `cd Backend && python manage.py makemigrations benchmarks --check` deve reportar "No changes detected" (o grafo de migrations já tem o campo desde a 0006 — só o `models.py` estava desalinhado); depende de T001

**Checkpoint**: `cd Backend && .\.venv\Scripts\pytest tests/benchmarks/test_executor.py -v` — a suíte hoje quebrada no `main` (1 failed + 21 errors, todos `AttributeError: 'BenchmarkConfig' object has no attribute 'timeout_seconds'`) volta a passar 100% antes de qualquer código novo desta US ser escrito.

---

## Phase 2: Foundational

**Purpose**: `Execution.is_cold_start` é consultado/setado por todas as 4 user stories (US1 seta, US2 filtra, US3 depende da mesma variável de rastreamento que alimenta US1, US4 expõe) — precisa existir antes de qualquer uma delas.

**⚠️ CRITICAL**: Nenhuma user story pode começar antes desta fase.

- [X] T003 Em `Backend/benchmarks/models/execution.py`, `Execution`: adicionar `is_cold_start = models.BooleanField(null=True, blank=True)` (`True`=cold start, `False`=warm inference, `None`=não se aplica — ver data-model.md); depende de T001 (mesmo app, evita duas migrations concorrentes)
- [X] T004 Gerar a migration com `cd Backend && python manage.py makemigrations benchmarks`; revisar o arquivo gerado em `Backend/benchmarks/migrations/0007_execution_is_cold_start.py` e confirmar que só adiciona o campo `is_cold_start` (sem alteração de outros campos); depende de T003

**Checkpoint**: `python manage.py migrate` aplica limpo; `Execution.objects.create(..., is_cold_start=None)` funciona sem erro. User stories podem começar.

---

## Phase 3: User Story 1 — Identificar a primeira inferência de cada modelo como cold start (Priority: P1) 🎯 MVP

**Goal**: A primeira inferência bem-sucedida de cada modelo, dentro do ciclo de vida do container restrito do perfil, é marcada `is_cold_start=True`; as inferências seguintes do mesmo modelo, `is_cold_start=False`. Reinício de container (OOM/timeout, US-12) e falha na própria tentativa de cold start reclassificam a próxima chamada do modelo como cold novamente.

**Independent Test**: Rodar um benchmark com uma célula de N≥2 repetições para um único modelo; verificar que a primeira execução processada tem `is_cold_start=True` e as demais `False`. Rodar com dois modelos no mesmo perfil; verificar que a primeira execução do segundo modelo também é `True`.

### Implementação — US1

- [X] T005 [US1] Em `Backend/benchmarks/services/benchmark_executor.py`, `_run_profile_cells`: declarar `current_loaded_model: str | None = None` **dentro do `while remaining:`, logo antes do `with executor_container.iniciar_servico_restrito(...)`** — correção em relação ao texto original desta task, que dizia "fora do while"; `_run_profile_cells` é chamado só 1x por perfil (não 1x por container), então declarar fora do `while` resetaria uma vez só por perfil, não a cada recriação de container — o reset precisa estar dentro do `while` pra cobrir FR-003 de verdade; dentro do loop `for task in remaining:`, antes de despachar, calcular `is_cold = task["model_name"] != current_loaded_model` e repassar como novo argumento `is_cold_start=is_cold` para `_process_task` (depende de T003)
- [X] T006 [US1] Em `_process_task` (`benchmark_executor.py`): adicionar parâmetro `is_cold_start: bool | None = None`; no branch de sucesso (`return exec_id, {"status": ExecutionStatus.COMPLETED, ...}`), incluir `"is_cold_start": is_cold_start` no dict retornado; nos demais branches (OOM, timeout, falha de carregamento de modelo, falha genérica, skip) **não** incluir essa chave — `Execution.is_cold_start` permanece `None` por padrão do model, satisfazendo FR-009 (depende de T005)
- [X] T007 [US1] Em `_run_profile_cells`, logo após `Execution.objects.filter(pk=exec_id).update(**result_data)`: se `result_data.get("status") == ExecutionStatus.COMPLETED`, atualizar `current_loaded_model = task["model_name"]`; se a task falhou/timeout/skip, **não** atualizar `current_loaded_model` — garante que a próxima tentativa do mesmo modelo continue sendo candidata a cold start (Edge Case do spec.md: "primeira inferência de um modelo falha") (depende de T005, T006)

### Testes — US1

- [X] T008 [P] [US1] Em `Backend/tests/benchmarks/test_executor.py`: `test_primeira_execucao_de_um_modelo_e_cold_start_demais_warm` — célula com N=3 repetições de um único modelo (mock `generate_response` retornando sucesso 3x); assertar `Execution` da 1ª tentativa processada com `is_cold_start=True`, as outras duas `is_cold_start=False` (depende de T007)
- [X] T009 [P] [US1] Em `test_executor.py`: `test_troca_de_modelo_produz_novo_cold_start` — dois modelos no mesmo perfil, N≥1 cada; assertar que a primeira execução do 2º modelo tem `is_cold_start=True`, mesmo com o 1º modelo já tendo `is_cold_start=False` registrado (depende de T007)
- [X] T010 [P] [US1] Em `test_executor.py`: estender `test_oom_failure_has_no_retry_and_restarts_container` e `test_timeout_failure_has_no_retry_and_restarts_container` (já existentes, US-12) — assertar que a célula processada logo após o reinício do container tem `is_cold_start=True`, mesmo que o modelo já tivesse `is_cold_start=False` antes da falha (depende de T007)
- [X] T011 [P] [US1] Em `test_executor.py`: `test_falha_na_primeira_tentativa_mantem_proxima_como_cold_start` — mock de `generate_response` falha na 1ª chamada (erro genérico, dentro do retry de `_process_task`) e sucede na 2ª chamada da MESMA `Execution`; assertar que essa `Execution` (que só teve sucesso na 2ª tentativa interna) tem `is_cold_start=True` — o retry interno não conta como "warm", pois o modelo nunca chegou a carregar com sucesso antes (depende de T007)
- [X] T012 [P] [US1] Em `test_executor.py`: `test_execucao_falhada_pulada_ou_timeout_mantem_is_cold_start_none` — três casos no mesmo teste: uma `Execution` que termina `FAILED` (erro genérico esgotando retries), uma `TIMEOUT`, e uma `SKIPPED` (multimodal em modelo texto); assertar `is_cold_start is None` nas três — cobre FR-009 na própria execução afetada, não só na célula seguinte (já coberta por T010) (depende de T007)

**Checkpoint**: `pytest tests/benchmarks/test_executor.py -v` — classificação cold/warm correta e determinística; reinício de container e falha na 1ª tentativa continuam produzindo cold start na chamada seguinte; execuções que não completam nunca ficam marcadas cold nem warm. MVP entregável aqui.

---

## Phase 4: User Story 2 — Excluir cold start das estatísticas principais (Priority: P1)

**Goal**: `AnalyticsService.calculate_statistics` calcula `latency_seconds`/`throughput_tps` apenas sobre execuções `is_cold_start=False`; `success_rate`/`successful_executions` continuam contando cold+warm; quando não há amostra warm, o retorno sinaliza isso explicitamente em vez de expor zero disfarçado de estatística real.

**Independent Test**: Chamar `AnalyticsService.calculate_statistics(executions)` com uma lista de `Execution` (reais ou mockadas) contendo 1 `is_cold_start=True` e N-1 `is_cold_start=False`; conferir que `latency_seconds`/`throughput_tps` ignoram a cold. Chamar com uma lista onde a única execução bem-sucedida é `is_cold_start=True`; conferir `has_sufficient_warm_samples=False`.

### Implementação — US2

- [X] T013 [US2] Em `Backend/benchmarks/services/analytics_service.py`, `calculate_statistics`: manter `successful_runs` (filtro por `status=="COMPLETED"`) alimentando `sample_size`/`successful_executions`/`success_rate` sem alteração; adicionar `warm_runs = [e for e in successful_runs if (getattr(e, "is_cold_start", None) if not isinstance(e, dict) else e.get("is_cold_start")) is False]`; usar `warm_runs` (não `successful_runs`) para construir `times`/`tps_list`; adicionar ao dict de retorno `"cold_start_count": len(successful_runs) - len(warm_runs)`, `"warm_sample_size": len(warm_runs)`, `"has_sufficient_warm_samples": len(warm_runs) > 0` (depende de T003)

### Testes — US2

- [X] T014 [P] [US2] Em `Backend/tests/benchmarks/test_analytics_io.py`, `TestAnalyticsService`: `test_calculate_statistics_exclui_cold_start_da_latencia` — lista com 1 execução `is_cold_start=True` (response_time alto, ex. 10s) e 2 `is_cold_start=False` (response_time baixo, ex. 1s); assertar que `latency_seconds["mean"]`/`p95` refletem só as warm (não são puxados pra cima pela cold), e `cold_start_count == 1`, `warm_sample_size == 2` (depende de T013)
- [X] T015 [P] [US2] Em `test_analytics_io.py`: `test_calculate_statistics_sinaliza_amostra_warm_insuficiente` — lista com única execução `COMPLETED` e `is_cold_start=True` (célula com N=1); assertar `has_sufficient_warm_samples is False` e `warm_sample_size == 0` (depende de T013)
- [X] T016 [P] [US2] Em `test_analytics_io.py`: `test_success_rate_continua_incluindo_cold_start` — lista com execuções cold e warm, todas `COMPLETED`; assertar que `successful_executions`/`success_rate` contam todas (cold + warm), só `latency_seconds`/`throughput_tps` excluem a cold — regressão explícita pra não reduzir `success_rate` por engano (depende de T013)

**Checkpoint**: `pytest tests/benchmarks/test_analytics_io.py -v` — estatística principal de latência nunca contaminada por cold start; caso limite (só cold start, N=1) sinalizado sem erro nem zero enganoso.

---

## Phase 5: User Story 3 — Gerenciar a residência do modelo em memória (keep_alive) (Priority: P2)

**Goal**: Toda chamada de inferência despachada por `_run_profile_cells` passa `keep_alive=-1` explícito; ao trocar de modelo dentro do mesmo container, o sistema tenta descarregar explicitamente o modelo anterior (`keep_alive=0`, sem prompt) antes da primeira chamada do novo modelo — reduz o risco dos dois ficarem residentes ao mesmo tempo em perfis de hardware restritos (Clarifications, Q2), de forma best-effort (spec.md FR-004a, ver Assumptions sobre o risco residual se o descarregamento falhar).

**Independent Test**: Mockar `generate_response`/`multimodal_chat` e assertar `keep_alive=-1` em toda chamada despachada por uma célula. Rodar um benchmark com 2 modelos no mesmo perfil e assertar que `unload_model` é chamado com o nome do 1º modelo antes da 1ª chamada do 2º modelo.

### Implementação — US3

- [X] T017 [US3] Em `Backend/benchmarks/services/ollama_service.py`: adicionar parâmetro `keep_alive: float | str | None = None` em `generate_response` e `multimodal_chat`, repassado para `self.client.generate(...)`/`self.client.chat(...)`; adicionar método `unload_model(self, model_name: str) -> None` que chama `self.client.generate(model=model_name, keep_alive=0)` (sem `prompt`) — mecanismo documentado do Ollama pra descarregar um modelo sem rodar inferência; envolver em `try/except Exception as e: logger.warning(...)` — falha ao descarregar é best-effort, não deve propagar (depende de T001 apenas, arquivo independente das demais tasks desta fase)
- [X] T018 [US3] Em `_run_profile_cells` (`benchmark_executor.py`): nas chamadas a `svc.generate_response`/`svc.multimodal_chat` dentro de `_process_task` (via `medir_recursos_durante`), repassar `keep_alive=-1` sempre; antes de despachar uma task cuja `is_cold` é `True` **e** `current_loaded_model is not None` (ou seja, é troca de modelo, não o primeiro modelo do perfil), chamar `svc.unload_model(current_loaded_model)`. **Correção feita durante a T022**: essa chamada precisou de um `try/except` próprio em volta (não só o best-effort interno de `OllamaService.unload_model`, T017) — sem isso, uma falha no unload propagava até o `try/except` de `execute_all`, que trata como "falha de infraestrutura do perfil" e marca as células seguintes como `FAILED`, violando o "MUST seguir mesmo assim" do FR-004a (depende de T005, T007, T017)

### Testes — US3

- [X] T019 [P] [US3] Em `Backend/tests/benchmarks/test_core_services.py`, `TestOllamaService`: `test_generate_response_repassa_keep_alive` e `test_unload_model_chama_generate_com_keep_alive_zero` — assertar que `keep_alive` chega até `mock_ollama_module.generate`/`.chat` com o valor esperado, e que `unload_model` chama `generate(model=..., keep_alive=0)` sem `prompt` (depende de T017)
- [X] T020 [P] [US3] Em `test_executor.py`: `test_keep_alive_explicito_em_toda_chamada_de_inferencia` — célula com N≥2 repetições; assertar `mock_ollama_instance.generate_response.call_args` (todas as chamadas) inclui `keep_alive=-1` (depende de T018)
- [X] T021 [P] [US3] Em `test_executor.py`: `test_troca_de_modelo_descarrega_modelo_anterior_antes_de_trocar` — dois modelos no mesmo perfil; assertar `mock_ollama_instance.unload_model.assert_called_once_with(<nome_do_1º_modelo>)`, chamado antes da 1ª chamada de `generate_response` do 2º modelo (ordem via `mock.mock_calls`) (depende de T018)
- [X] T022 [P] [US3] Em `test_executor.py`: `test_falha_ao_descarregar_modelo_nao_interrompe_celula_seguinte` — `mock_ollama_instance.unload_model.side_effect = Exception("falha ao descarregar")`; assertar que a célula seguinte (do novo modelo) ainda é processada normalmente e vira `COMPLETED` — cobre explicitamente o comportamento best-effort documentado em FR-004a (depende de T018)

**Checkpoint**: `pytest tests/benchmarks/test_core_services.py tests/benchmarks/test_executor.py -v` — residência de modelo gerenciada explicitamente em toda chamada; troca de modelo tenta evitar os dois residentes ao mesmo tempo; falha ao descarregar não derruba a célula seguinte (risco residual aceito, ver spec.md Assumptions).

---

## Phase 6: User Story 4 — Consultar cold start e warm inference separados nos resultados (Priority: P2)

**Goal**: `is_cold_start` de cada `Execution` fica disponível na consulta dos resultados de uma célula (via `ExecutionSerializer`, já consumido pelos endpoints existentes de `BenchmarkViewSet`).

**Independent Test**: Serializar uma `Execution` com `is_cold_start=True`/`False`/`None` e conferir que a chave aparece no payload com o valor correto nos três casos.

### Implementação — US4

- [X] T023 [US4] Em `Backend/benchmarks/serializers/execution_serializer.py`, `ExecutionSerializer.Meta.fields`: adicionar `"is_cold_start"` à lista (já coberto por `read_only_fields = fields`, sem mudança adicional necessária) (depende de T003)

### Testes — US4

- [X] T024 [P] [US4] Em `Backend/tests/benchmarks/test_execution_serializer.py`: `test_execution_serializer_expoe_is_cold_start` — serializar `Execution` com `is_cold_start=True`, depois `False`, depois `None` (default); assertar que a chave `is_cold_start` aparece no `.data` com o valor correspondente nos três casos (depende de T023)
- [X] T025 [P] [US4] Em `Backend/tests/benchmarks/test_api.py`, `TestExecutionAPI`: `test_list_executions_inclui_is_cold_start` — requisitar a listagem de execuções via API e conferir que cada item do payload tem a chave `is_cold_start` (depende de T023)

**Checkpoint**: `pytest tests/benchmarks/test_execution_serializer.py tests/benchmarks/test_api.py -v` — cold/warm consultável por célula via API, sem quebrar consumidores existentes do contrato (chave aditiva).

---

## Phase Final: Polish & Cross-Cutting Concerns

- [X] T026 Rodar a suíte completa: `cd Backend && .\.venv\Scripts\pytest tests/ execucao_benchmark/tests.py ollama_metrics/tests.py -m "not integration"` — confirma que o bugfix de T001 realmente resolveu a regressão (suíte inteira volta a passar) e que nenhuma task desta US quebrou testes pré-existentes
- [X] T027 [P] Em `test_executor.py` (ou `test_model.py`): `test_prepare_executions_nao_gera_repeticao_extra_por_causa_do_cold_start` — regressão de FR-006a: benchmark com N configurado, assertar que `prepare_executions` continua gerando exatamente N `Execution` por célula (modelo × perfil × prompt), independente da classificação cold/warm introduzida por esta US — protege contra uma futura mudança acidental que tente compensar o cold start com uma repetição extra
- [X] T028 [P] Validar manualmente os cenários 1–3 de `specs/013b-cold-start-warm-inference/quickstart.md` (classificação cold/warm, troca de modelo, estatísticas excluindo cold start) contra um servidor Django real com Docker + Ollama ativos
- [X] T029 [P] Validar o cenário 4 do mesmo quickstart (reclassificação após reinício de container forçado) — **não praticável de ponta a ponta com o modelo/hardware disponíveis nesta validação**: `llama3.2:1b` leva ~16s pra carregar frio (medido no Cenário 1, T028) e ~2s quando warm; qualquer timeout curto o bastante pra forçar TIMEOUT na 1ª tentativa também força TIMEOUT em qualquer tentativa seguinte (que é cold de novo, pós-reinício de container) — não há janela de tempo em que "a 1ª trava, a 2ª cold-mas-com-tempo-de-sobra completa". Coberto de forma determinística (independente de timing real) por `test_oom_failure_has_no_retry_and_restarts_container`/`test_timeout_failure_has_no_retry_and_restarts_container` (T010), que usam mocks — mesma limitação já documentada no quickstart da US-12 pra esse tipo de cenário

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: Sem pré-requisitos — bloqueia tudo (nenhuma execução real funciona sem T001).
- **Phase 2 (Foundational)**: Depende de T001 (mesmo app `benchmarks`, evita duas migrations concorrentes). Bloqueia todas as 4 user stories.
- **Phase 3 (US1)**: Depende de Foundational (T003). É o MVP.
- **Phase 4 (US2)**: Depende de Foundational (T003) apenas — os testes constroem `Execution`s com `is_cold_start` via ORM diretamente, sem precisar da lógica de US1 já implementada, mas conceitualmente é o consumidor natural do que US1 produz em produção.
- **Phase 5 (US3)**: Depende de US1 (T005, T007) — reaproveita e estende a mesma variável `current_loaded_model` e o mesmo ponto de despacho em `_run_profile_cells`; sequencial por edição do mesmo arquivo, não por bloqueio de valor de negócio.
- **Phase 6 (US4)**: Depende de Foundational (T003) apenas — mudança aditiva isolada no serializer, independente de US2/US3.
- **Phase Final**: Depende de todas as fases anteriores.

### Dependências dentro de cada fase

```
T001 → T002 (bugfix → confirmação de que não gera migration nova)

T001 → T003 (mesmo app, evita migrations concorrentes)
T003 → T004 (model → migration)

T003 → T005 (is_cold_start precisa existir antes de ser setado)
T005 → T006 (is_cold computado → _process_task recebe e usa)
T005, T006 → T007 (result_data com is_cold_start → atualização de current_loaded_model)
T007 → T008, T009, T010, T011, T012 (testes de US1 dependem da implementação completa)

T003 → T013 (is_cold_start precisa existir antes de ser filtrado)
T013 → T014, T015, T016

T001 → T017 (ollama_service.py independente das demais tasks de execução)
T005, T007, T017 → T018 (precisa de current_loaded_model + unload_model já existindo)
T017 → T019
T018 → T020, T021, T022

T003 → T023
T023 → T024, T025
```

### Oportunidades de Paralelismo

- T002 pode ser conferido em paralelo com o início da Phase 2 (não bloqueia T003, só valida T001)
- T008, T009, T010, T011, T012 podem ser escritos em paralelo (funções de teste independentes, mesmo arquivo)
- T014, T015, T016 podem ser escritos em paralelo entre si
- T017 pode ser feito em paralelo com T003/T004 (arquivos diferentes: `ollama_service.py` vs `execution.py`/migrations)
- T019 pode ser escrito em paralelo com T005–T012 (arquivo/classe de teste diferente: `test_core_services.py` vs `test_executor.py`)
- T020, T021, T022 podem ser escritos em paralelo entre si
- T023 pode ser feito em paralelo com Phase 3/4/5 inteiras (arquivo isolado, só depende de T003)
- T024, T025 podem ser escritos em paralelo entre si
- T027 pode ser escrito em paralelo com o resto da Phase Final (arquivo/cenário isolado)
- T028 e T029 são validações manuais independentes (T029 fechada como não-praticável de ponta a ponta com timeout real — ver nota na task e em quickstart.md; coberta pelos testes automatizados de T010)

---

## Parallel Example: User Story 1

```
Sequencial: T005 → T006 → T007 (mesmo arquivo, mesma função/fluxo de dados)
Paralelo (depois de T007 pronto): T008, T009, T010, T011, T012 — testes independentes
```

---

## Implementation Strategy

### MVP (User Story 1 apenas)

1. Completar Phase 1: T001 → T002
2. Completar Phase 2: T003 → T004
3. Completar Phase 3: T005 → T006 → T007 → T008/T009/T010/T011/T012
4. **PARAR E VALIDAR**: `pytest tests/benchmarks/test_executor.py -v` — confirmar que a classificação cold/warm é determinística e sobrevive a troca de modelo e reinício de container (o problema central que a US-13b existe pra resolver)

### Entrega Incremental

1. Phase 1 → baseline funcional restaurada (bugfix)
2. Phase 2 → campo `is_cold_start` disponível
3. Phase 3 → US1 pronta (classificação cold/warm correta) → demo — **MVP aqui**
4. Phase 4 → US2 pronta (estatísticas de latência nunca contaminadas por cold start)
5. Phase 5 → US3 pronta (residência de memória gerenciada explicitamente, risco de OOM na troca de modelo reduzido de forma best-effort)
6. Phase 6 → US4 pronta (cold/warm consultável por API)
7. Polish → suíte completa + regressão de FR-006a + validação manual

---

## Notes

- `AnalyticsService.calculate_statistics` já existia antes desta US (calcula sobre a lista de execuções recebida, sem agrupar por célula internamente) — a agregação "por célula" de verdade (mediana/IQR/p95 formal) é escopo da US-20 (Sprint 4); esta US só garante que, qualquer que seja a lista passada, cold start nunca entra na amostra de latência (ver research.md, Decisão 4).
- A correção de `BenchmarkConfig.timeout_seconds` (T001) não é parte do critério de aceite oficial da US-13b — está aqui por decisão explícita do usuário, por ser pré-requisito bloqueante pra testar qualquer execução real (ver research.md, Decisão 5).
- `keep_alive=-1` (residência indefinida) é controlado inteiramente pelo executor via descarregamento explícito (T018) — não depende do timeout implícito do Ollama em nenhum momento do processamento de um perfil.
- O descarregamento explícito na troca de modelo (T017/T018) é best-effort por decisão explícita (spec.md FR-004a, atualizado após `/speckit-analyze` sinalizar a tensão entre a redação original "MUST NOT" e o design — ver spec.md Assumptions para o risco residual aceito); T022 testa exatamente esse caminho de falha.
