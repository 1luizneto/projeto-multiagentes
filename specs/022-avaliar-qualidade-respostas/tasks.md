---
description: "Task list — US-22 Avaliar Qualidade das Respostas"
---

# Tasks: Avaliar Qualidade das Respostas (US-22)

**Input**: Design documents from `specs/022-avaliar-qualidade-respostas/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅ | quickstart.md ✅

**Tests**: Incluídos — obrigatórios por constituição (Princípio II: Testes Automatizados Obrigatórios).
Seguir ciclo Red-Green-Refactor: escrever testes → confirmar falha → implementar → verde. Nenhum teste automatizado faz chamada real ao Gemini (client HTTP sempre mockado, plan.md Testing).

**Organization**: Tarefas agrupadas por user story (spec.md) para entrega e teste independentes.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: US1 = Avaliar as respostas de um benchmark já concluído | US2 = Consultar avaliações já feitas sem gerar novo custo | US3 = Ver a nota de qualidade real na comparação e na exportação
- Caminhos absolutos a partir de `Backend/`

## Path Conventions

- **App**: `Backend/benchmarks/` (models, services, views, urls já existentes)
- **Tests**: `Backend/tests/benchmarks/`

---

## Phase 1: Foundational (Blocking Prerequisites)

**Purpose**: Infraestrutura mínima que DEVE existir antes de qualquer US poder ser implementada — o model novo, a migration, a configuração da chave, e o método de resolução de "avaliação corrente" reaproveitado pelas 3 US.

**⚠️ CRÍTICO**: Nenhuma US pode começar antes desta fase estar completa.

- [X] T001 Criar model `ResponseEvaluation` em `Backend/benchmarks/models/response_evaluation.py` (`id` UUIDField pk `default=uuid.uuid4`, mesmo padrão de `Execution.id`; FK `execution` → `Execution`, `on_delete=CASCADE`, `related_name="evaluations"`; `score` FloatField; `rationale` TextField; `judge_model` CharField(100); `raw_response` JSONField; `evaluated_at` DateTimeField `auto_now_add=True`; `Meta.ordering=["-evaluated_at"]`) e gerar a migration (`python manage.py makemigrations benchmarks`) — data-model.md
- [X] T002 [P] Exportar `ResponseEvaluation` em `Backend/benchmarks/models/__init__.py` (mesmo padrão de `Execution`/`TextPrompt`) (depende de T001)
- [X] T003 [P] Adicionar `GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")` e `GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")` em `Backend/config/settings.py` (research.md Decisão 8)
- [X] T004 [P] Escrever teste unitário de `ResponseEvaluation.objects.latest_per_execution(execution_ids)` em `Backend/tests/benchmarks/test_response_evaluation_model.py` (novo arquivo): retorna a avaliação mais recente por `execution_id` (critério `evaluated_at` desc); execuções sem nenhuma avaliação ficam ausentes do dict retornado; múltiplas avaliações da mesma execução (histórico, FR-008) resolvem pra só a mais recente (depende de T001; espera-se falhar — método ainda não existe)
- [X] T005 Implementar `ResponseEvaluationQuerySet.latest_per_execution` (+ `objects = ResponseEvaluationQuerySet.as_manager()`) em `response_evaluation.py`, mesma técnica `setdefault` já usada em `ResultsExportService._build_results_section` pra `OllamaMetric`/`ResourceUsageSample` (sem N+1) (depende de T004 falhando)

**Checkpoint**: Model + migration existem, `latest_per_execution` funciona isoladamente — pronto pra US1/US2/US3 consumirem.

---

## Phase 2: User Story 1 — Avaliar as respostas de um benchmark já concluído (Priority: P1) 🎯 MVP

**Goal**: `POST /benchmarks/{id}/avaliar/` compara cada execução elegível com o gabarito via Gemini e persiste `ResponseEvaluation`, classificando toda execução do benchmark em exatamente uma categoria (`evaluated`/`kept`/`missing_ground_truth`/`not_completed`/`failures`).

**Independent Test**: Executar um benchmark com pelo menos um prompt com gabarito cadastrado, disparar `POST .../avaliar/` e verificar que a execução elegível aparece em `evaluated` com `score`/`rationale`, e que um `ResponseEvaluation` foi persistido.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 1

- [X] T006 [P] [US1] Escrever testes unitários de `GeminiJudgeClient.judge(...)` em `Backend/tests/benchmarks/test_gemini_judge_client.py` (novo arquivo, `httpx` mockado): monta a requisição corretamente (URL `.../models/{model}:generateContent`, `key` como query param, `generationConfig.responseMimeType="application/json"`); parseia `score`/`rationale` de uma resposta 200 válida; levanta exceção em erro HTTP, timeout e JSON malformado na resposta do Gemini — research.md Decisão 1/2
- [X] T007 [P] [US1] Escrever testes unitários de `QualityJudgeService.evaluate_benchmark(benchmark, force=False)` em `Backend/tests/benchmarks/test_quality_judge_service.py` (novo arquivo, `GeminiJudgeClient` mockado): classifica corretamente em `evaluated`/`missing_ground_truth`/`not_completed`; execução com avaliação prévia entra em `kept` quando `force=False` e em `evaluated` (reprocessada) quando `force=True`; uma falha isolada do juiz numa execução vai pra `failures` sem abortar as demais elegíveis (FR-006); recusa (levanta exceção/retorna erro) quando `settings.GEMINI_API_KEY` está vazio — research.md Decisões 4/5/8. **Edge cases do spec.md**: (a) benchmark sem nenhuma execução elegível (todas em `missing_ground_truth`/`not_completed`) retorna `evaluated=[]` sem erro, mock do juiz nunca chamado; (b) execução cujo `prompt` é um `MultimodalPrompt` (não `TextPrompt`) com `expected_response` preenchido é classificada e avaliada da mesma forma que uma execução textual — chama `GeminiJudgeClient.judge` normalmente com o texto gerado
- [X] T008 [P] [US1] Escrever teste de contrato do endpoint em `Backend/tests/benchmarks/test_api.py`: `POST .../avaliar/` com corpo vazio retorna 200 com as 5 listas do contrato; com `{"forcar_reavaliacao": true}` reprocessa execuções já avaliadas; sem `GEMINI_API_KEY` no ambiente retorna 400 com mensagem clara (FR-005); benchmark inexistente retorna 404; benchmark sem nenhuma execução elegível retorna 200 com `evaluated=[]` (Edge Case spec.md) — `contracts/avaliar-qualidade.md`. **FR-009/SC-004**: com `GeminiJudgeClient.judge` mockado, assert que é chamado exatamente uma vez por execução elegível processada em `POST .../avaliar/`, e nunca a partir de nenhum outro endpoint deste teste

### Implementação para User Story 1

- [X] T009 [US1] Implementar `GeminiJudgeClient.judge(prompt_text, expected_response, generated_response) -> dict` em `Backend/benchmarks/services/gemini_judge_client.py`, via `httpx.Client` (`POST https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}`), retornando `{"score": float, "rationale": str, "raw_response": dict}` (depende de T006 falhando, T003)
- [X] T010 [US1] Implementar `QualityJudgeService.evaluate_benchmark(benchmark, force=False) -> dict` em `Backend/benchmarks/services/quality_judge_service.py`: valida `settings.GEMINI_API_KEY` no início (recusa cedo, FR-005); monta `benchmark.executions.select_related("prompt").all()`, classifica cada execução (`missing_ground_truth` se `prompt.expected_response` vazio, `not_completed` se `status != COMPLETED`, senão elegível); para cada elegível já com `ResponseEvaluation` e `force=False` → `kept` (usa `latest_per_execution`, T005); demais elegíveis chamam `GeminiJudgeClient.judge(...)` (T009) dentro de `try/except` por execução (FR-006), persistindo `ResponseEvaluation` em caso de sucesso e somando a `failures` em caso de erro (depende de T007 falhando, T009, T005)
- [X] T011 [P] [US1] Exportar `GeminiJudgeClient`, `QualityJudgeService` em `Backend/benchmarks/services/__init__.py` (mesmo padrão de `AnalyticsService`/`BenchmarkComparisonService`) (depende de T009, T010)
- [X] T012 [US1] Adicionar `@action(detail=True, methods=["post"], url_path="avaliar")` `avaliar(self, request, pk=None)` em `Backend/benchmarks/views/benchmark_viewset.py`: `get_object()` (404 automático do DRF), lê `forcar_reavaliacao` do body (default `False`), chama `QualityJudgeService().evaluate_benchmark(benchmark, force=...)`, retorna `Response(resultado)` ou 400 com mensagem clara quando o serviço recusa por falta de `GEMINI_API_KEY`, `logger.info` estruturado da solicitação (id do benchmark, `forced_reevaluation`) — mesmo padrão de `execute`/`compare` (depende de T010, T008 falhando)
- [X] T013 [US1] Confirmar T008 passa (endpoint ponta a ponta, incluindo os 4 cenários: sucesso, `forcar_reavaliacao`, sem chave, 404)

**Checkpoint**: User Story 1 totalmente funcional e testável de forma independente.
Rodar: `pytest Backend/tests/benchmarks/test_gemini_judge_client.py Backend/tests/benchmarks/test_quality_judge_service.py Backend/tests/benchmarks/test_api.py -v -k avaliar`

---

## Phase 3: User Story 2 — Consultar avaliações já feitas sem gerar novo custo (Priority: P2)

**Goal**: `GET /benchmarks/{id}/avaliacoes/` retorna o estado persistido (avaliação corrente por execução + motivo de inelegibilidade) sem nenhuma chamada ao Gemini.

**Independent Test**: Avaliar um benchmark (US1), depois consultar `GET .../avaliacoes/` numa chamada separada e confirmar que os mesmos dados aparecem, sem `GeminiJudgeClient.judge` ser chamado.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 2

- [X] T014 [P] [US2] Escrever testes unitários de `QualityJudgeService.get_current_evaluations(benchmark)` em `test_quality_judge_service.py`: `current` traz a avaliação mais recente por execução (via `latest_per_execution`, T005); `missing_ground_truth`/`not_completed` com a mesma classificação de `evaluate_benchmark` (T010); `never_evaluated` lista execuções elegíveis ainda sem nenhum `ResponseEvaluation`; nenhuma instância de `GeminiJudgeClient` é criada/chamada durante o método
- [X] T015 [P] [US2] Escrever teste de contrato do endpoint em `test_api.py`: `GET .../avaliacoes/` depois de uma avaliação prévia (US1) retorna `current` preenchido igual ao que foi persistido; benchmark nunca avaliado retorna 200 com `current=[]` e `never_evaluated` preenchido (não é erro, US2 Acceptance Scenario 2); benchmark inexistente retorna 404; mock de `httpx`/`GeminiJudgeClient` não é chamado em nenhum dos casos (SC-003) — `contracts/avaliar-qualidade.md`

### Implementação para User Story 2

- [X] T016 [US2] Implementar `QualityJudgeService.get_current_evaluations(benchmark) -> dict` em `quality_judge_service.py`, reaproveitando a mesma lógica de classificação de elegibilidade de `evaluate_benchmark` (extrair helper comum se necessário) e `ResponseEvaluation.objects.latest_per_execution` (T005) — nenhuma chamada a `GeminiJudgeClient` (depende de T014 falhando, T005)
- [X] T017 [US2] Adicionar `@action(detail=True, methods=["get"], url_path="avaliacoes")` `avaliacoes(self, request, pk=None)` em `benchmark_viewset.py`: `get_object()`, chama `QualityJudgeService().get_current_evaluations(benchmark)`, retorna `Response(resultado)` — endpoint somente leitura, sem `logger.info` de "solicitação com custo" (mesmo padrão de `progresso`/`resultados`) (depende de T016, T015 falhando)
- [X] T018 [US2] Confirmar T015 passa (endpoint ponta a ponta, incluindo benchmark nunca avaliado e 404)

**Checkpoint**: User Stories 1 e 2 funcionam de forma independente — dispara e consulta avaliações sem custo repetido.

---

## Phase 4: User Story 3 — Ver a nota de qualidade real na comparação e na exportação (Priority: P2)

**Goal**: `BenchmarkComparisonService._compare_quality` (US-21) e `ResultsExportService._build_results_section` (US-19) passam a refletir a avaliação real do Gemini (avaliação corrente por execução) em vez do proxy ingênuo, que se torna código morto e é removido.

**Independent Test**: Avaliar um benchmark (US1), depois comparar esse benchmark com outro (US-21) e exportá-lo (US-19); confirmar que os dois refletem `score`/`rationale` reais, e que uma execução sem avaliação aparece como ausência explícita (`null`), nunca zerada.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 3

- [X] T019 [P] [US3] Atualizar testes do bloco `metrics.quality` em `Backend/tests/benchmarks/test_benchmark_comparison_service.py`: passa a esperar `avg_score`/`available_a`/`available_b` a partir de `ResponseEvaluation` (fixtures criando avaliações diretamente, sem mockar Gemini); remover/substituir os asserts do proxy antigo (`exact_match_rate`/`avg_jaccard_similarity`) — data-model.md, "Alterações em `BenchmarkComparisonService._compare_quality`"
- [X] T020 [P] [US3] Atualizar testes de `ResultsExportService` em `Backend/tests/benchmarks/test_results_export_service.py`: `results[].quality_evaluation` substitui `quality_metrics`, populado a partir da avaliação corrente quando existe, `None` quando a execução não tem nenhuma `ResponseEvaluation` — data-model.md, "Alterações em `ResultsExportService`"
- [X] T021 [P] [US3] Atualizar testes de contrato em `test_api.py`: bloco `metrics.quality` de `GET .../comparar/` no novo formato (`avg_score`, sem `exact_match_rate`/`avg_jaccard_similarity`); `results[].quality_evaluation` de `GET .../exportar-resultados/` populado/`null` conforme o caso — `specs/021-comparar-benchmarks-distintos/contracts/comparar-benchmarks.md` e `specs/019-exportar-resultados-json/contracts/exportar-resultados.md` também devem ser atualizados pra refletir o novo formato (nota já deixada em `contracts/avaliar-qualidade.md`). **FR-009/SC-004**: com `GeminiJudgeClient`/`httpx` mockado, assert que nem `GET .../comparar/` nem `GET .../exportar-resultados/` chamam o juiz de IA em nenhuma circunstância — os dois só leem `ResponseEvaluation` já persistida
- [X] T022 [P] [US3] Remover os testes de `AnalyticsService.aggregate_response_quality` em `Backend/tests/benchmarks/test_analytics_io.py` (método vira código morto, research.md Decisão 6)

### Implementação para User Story 3

- [X] T023 [US3] Atualizar `BenchmarkComparisonService._compare_quality` em `Backend/benchmarks/services/benchmark_comparison_service.py`: trocar a chamada a `AnalyticsService.aggregate_response_quality` por `ResponseEvaluation.objects.latest_per_execution(execution_ids)` dos dois benchmarks; calcular `avg_score` (média dos `score`) e `favorable` (maior vence, reaproveitando `_favorable` já existente) só quando `available_a`/`available_b` ambos `True` (depende de T019 falhando, T005)
- [X] T024 [US3] Atualizar `ResultsExportService._build_results_section` em `Backend/benchmarks/services/results_export_service.py`: trocar `"quality_metrics": execution.metrics` por `"quality_evaluation"` montado a partir de uma única chamada a `latest_per_execution(execution_ids)` pra todas as execuções do benchmark (mesma técnica de duas queries `__in` já usada pra `latency_by_id`/`resource_by_id`, sem N+1) (depende de T020 falhando, T005)
- [X] T025 [US3] Remover `AnalyticsService.aggregate_response_quality` em `Backend/benchmarks/services/analytics_service.py` (código morto, research.md Decisão 6 — `analyze_response_quality`/`Execution.metrics` NÃO são tocados, plan.md Assumptions) (depende de T022, T023, T024 — confirmar que nenhum chamador restante existe antes de remover)
- [X] T026 [US3] Confirmar T021 passa (comparação e exportação refletem avaliação real ponta a ponta, incluindo o caso de execução sem avaliação)

**Checkpoint**: Todas as 3 User Stories completas e independentemente testáveis — US-22 fecha o critério oficial "a nota de qualidade integra a matriz comparativa".

---

## Phase 5: Polish & Cross-Cutting Concerns

**Purpose**: Validação final, documentação da API, regressão.

- [X] T027 [P] Rodar a suíte desta US: `cd Backend && .\.venv\Scripts\pytest tests/benchmarks/test_gemini_judge_client.py tests/benchmarks/test_quality_judge_service.py tests/benchmarks/test_response_evaluation_model.py tests/benchmarks/test_api.py tests/benchmarks/test_benchmark_comparison_service.py tests/benchmarks/test_results_export_service.py -v`
- [X] T028 Rodar a suíte completa do backend (regressão): `cd Backend && .\.venv\Scripts\pytest -q`
- [X] T029 [P] Documentar os dois endpoints novos via `@extend_schema` (drf-spectacular) em `avaliar`/`avaliacoes` no `benchmark_viewset.py`, seguindo o padrão já usado em `executar`/`comparar`/`exportar-resultados` — summary, description, exemplos de erro (400, 404), `tags=["Benchmarks"]`
- [ ] T030 Validar os 7 cenários de `specs/022-avaliar-qualidade-respostas/quickstart.md` manualmente (curl, com `GEMINI_API_KEY` real configurada)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: Sem dependências — iniciar imediatamente. BLOQUEIA todas as US.
- **US1 (Phase 2)**: Depende de Phase 1 completa
- **US2 (Phase 3)**: Depende de Phase 1 completa. Não depende de US1 em termos de dado (`get_current_evaluations` funciona mesmo que nada tenha sido avaliado ainda), mas o teste de integração mais natural encadeia depois de US1 (avaliar → consultar)
- **US3 (Phase 4)**: Depende de Phase 1 completa (`latest_per_execution`, T005) — não depende de US2, mas depende conceitualmente de haver dado real de avaliação pra validar (produzido por US1 nos testes)
- **Polish (Phase 5)**: Depende de todas as US desejadas estarem completas

### User Story Dependencies

- **US1 (P1)**: Pode começar após Phase 1 — sem dependência de outras US
- **US2 (P2)**: Pode começar após Phase 1 — independente de US1 (mesmo sem nenhuma avaliação feita, `never_evaluated`/`missing_ground_truth`/`not_completed` já são exercitáveis)
- **US3 (P2)**: Pode começar após Phase 1 — independente de US2; testado com fixtures de `ResponseEvaluation` diretas, não precisa do endpoint de US1 estar pronto

### Within Each User Story

- Testes (T006-T008, T014-T015, T019-T022) escritos e **falhando** antes da implementação
- Dentro de cada US: client/serviço → integração no `compare()`/`build_export_dict()` → action da view → confirmação do teste de contrato

### Parallel Opportunities

- T002/T003/T004 podem rodar em paralelo depois de T001 (arquivos diferentes)
- T006/T007/T008 (US1) — arquivos diferentes, todos os testes da mesma US
- T014/T015 (US2) — arquivos diferentes
- T019/T020/T021/T022 (US3) — arquivos diferentes
- T009/T011 podem ser preparados em paralelo com T010 sendo finalizado, mas T010 depende do resultado de T009 (`GeminiJudgeClient.judge`) — coordenar merge

---

## Parallel Example: User Story 1

```bash
# Escrever os testes de US1 em paralelo (arquivos diferentes):
Task: T006 — test_gemini_judge_client.py (client HTTP mockado)
Task: T007 — test_quality_judge_service.py (classificação/isolamento de falha)
Task: T008 — test_api.py (contrato do endpoint avaliar)
```

## Parallel Example: User Story 3

```bash
# Escrever os testes de US3 em paralelo (arquivos diferentes):
Task: T019 — test_benchmark_comparison_service.py (bloco metrics.quality)
Task: T020 — test_results_export_service.py (quality_evaluation)
Task: T021 — test_api.py (contratos comparar/exportar)
Task: T022 — test_analytics_io.py (remoção do proxy antigo)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Foundational
2. Completar Phase 2: User Story 1
3. **PARAR e VALIDAR**: `pytest Backend/tests/benchmarks/test_gemini_judge_client.py Backend/tests/benchmarks/test_quality_judge_service.py Backend/tests/benchmarks/test_api.py -v -k avaliar` + quickstart Cenário 1
4. Demo: avaliar um benchmark real via curl (com `GEMINI_API_KEY` de verdade), conferir `evaluated`/`missing_ground_truth`/`not_completed`

### Incremental Delivery

1. Foundational → model + `latest_per_execution` prontos
2. US1 → dispara avaliação, persiste `ResponseEvaluation` → checkpoint (MVP!)
3. US2 → consulta sem custo novo → checkpoint
4. US3 → US-21/US-19 refletem avaliação real, proxy ingênuo removido → checkpoint final, US-22 completa
5. Polish → suíte completa verde, quickstart validado, doc OpenAPI

### Parallel Team Strategy

Com múltiplos desenvolvedores, após Phase 1:
- Dev A: US1 (client Gemini + serviço + endpoint disparar) — a mais longa/central
- Dev B: US2 (consulta) — independente, pode usar fixtures de `ResponseEvaluation` sem esperar US1 terminar
- Dev C: US3 (US-21/US-19) — independente, mesma observação de fixtures diretas

---

## Notes

- `[P]` = arquivos diferentes (ou blocos claramente independentes do mesmo arquivo de teste), sem dependências pendentes
- Testes DEVEM falhar antes da implementação (Red-Green-Refactor — Princípio II da constituição)
- Nenhum teste automatizado chama o Gemini de verdade — `GeminiJudgeClient`/`httpx` sempre mockado (plan.md Testing) — só a validação manual do quickstart (T030) usa uma chave real
- 1 migration nesta US (`ResponseEvaluation`, T001) — nenhuma outra mudança de schema
- `benchmark_viewset.py` é tocado por US1 (T012) e US2 (T017) em actions diferentes — sem conflito de merge esperado
- `benchmark_comparison_service.py`/`results_export_service.py` (US3) só devem ser tocados depois de T005 (Foundational) estar pronto — dependência real, não só de conveniência
- T025 (remover `aggregate_response_quality`) só depois de T023/T024 confirmados — não remover o método enquanto ainda houver chamador
- Commit recomendado após cada checkpoint de US (T013 US1, T018 US2, T026 US3)
