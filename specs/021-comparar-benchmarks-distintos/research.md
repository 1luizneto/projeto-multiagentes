# Phase 0 Research: Comparar Benchmarks Distintos

## Decisão 1 — Onde a lógica de comparação vive

**Decision**: Novo serviço `BenchmarkComparisonService` (`Backend/benchmarks/services/benchmark_comparison_service.py`), com um único método público `compare(benchmark_a, benchmark_b) -> dict`, que orquestra validação + as duas partes do resultado (métricas lado a lado, diferenças de configuração). Internamente reaproveita:
- `AnalyticsService.calculate_statistics(executions)` (já existe, US-14/17/13b) para as métricas de desempenho (FR-005).
- Dois métodos **novos** em `AnalyticsService` — `aggregate_resource_usage(execution_ids)` e `aggregate_response_quality(executions)` — para os dois grupos de métrica que ainda não têm agregação por benchmark (FR-005a/FR-005b, ver Decisão 2).

**Rationale**: Segue o padrão já estabelecido no app `benchmarks/services/` — um serviço por responsabilidade coesa (`AnalyticsService` = cálculo de estatística, `ConfigurationValidator`/`ConfigurationExporter`/`ConfigurationImporter` = ciclo de vida de configuração, `BenchmarkExecutor` = orquestração de execução). Comparação é uma responsabilidade nova e distinta o suficiente (validação de par + diff de config + composição de métricas de 3 fontes diferentes) para merecer seu próprio serviço, em vez de inchar `AnalyticsService` ou `BenchmarkExecutor` com uma responsabilidade que não é nem "calcular estatística de um benchmark" nem "executar um benchmark".

**Alternatives considered**:
- Colocar tudo dentro de `AnalyticsService` — rejeitado: misturaria "estatística de um benchmark" com "comparação entre dois benchmarks + diff de configuração", violando responsabilidade única sem necessidade real.
- Colocar a orquestração direto na view (`BenchmarkViewSet`) — rejeitado: a lógica de comparação/diff não é trivial o suficiente para caber numa view sem virar lógica de negócio na camada errada (Constitution, Princípio V, ainda que aqui seja dentro do próprio backend — o padrão do projeto é view fina chamando serviço).

## Decisão 2 — Agregação por benchmark de recursos e qualidade (dados que hoje só existem por execução)

**Decision**: `AnalyticsService.aggregate_resource_usage(execution_ids: list[str]) -> dict` consulta `ollama_metrics.models.ResourceUsageSample.objects.filter(execution_id__in=execution_ids)` e calcula agregados simples (max de `peak_ram_mb`, média de `avg_cpu_percent`/`avg_cpu_freq_mhz`/`avg_temperature_celsius`, `any()` de `throttling_suspected`). Retorna `{"available": False}` quando não há nenhuma amostra com `sampling_method != unavailable` (FR-005a, SC-006). `AnalyticsService.aggregate_response_quality(executions) -> dict` filtra execuções cujo `prompt.expected_response` está preenchido, roda `analyze_response_quality` (já existe) sobre cada uma e agrega taxa de `exact_match` + média de `jaccard_similarity`; retorna `{"available": False}` quando nenhuma execução do benchmark tem ground-truth (FR-005b, SC-006).

**Rationale**: `ResourceUsageSample` já guarda `execution_id` como string (não FK, por design — ver comentário em `ollama_metrics/models.py`, para não acoplar o app `ollama_metrics` à estrutura interna de `benchmarks`) exatamente para permitir esse tipo de cruzamento pela camada que já depende dos dois apps. `benchmarks` já importa de `ollama_metrics.services` (`benchmark_executor.py` faz isso desde a US-14/US-15) — a direção de dependência já está estabelecida, adicionar mais uma função consultada nesse sentido não introduz acoplamento novo. Reaproveitar `analyze_response_quality` evita duplicar a lógica de comparação texto-a-texto que já existe.

**Alternatives considered**:
- Persistir um novo model `BenchmarkResourceAggregate`/`BenchmarkQualityAggregate` — rejeitado por YAGNI (Constitution, Princípio VI): a agregação é barata de recalcular sob demanda (poucas dezenas/centenas de execuções por benchmark), não há necessidade real de cache persistido agora.
- Calcular a agregação de recursos dentro de `ollama_metrics` (que "dona" o model `ResourceUsageSample`) — rejeitado: exigiria `ollama_metrics` receber uma lista de `execution_id`s vinda de `benchmarks`, que é exatamente o padrão que o comentário no model já evita (a consulta cruzada fica do lado de quem já depende dos dois: `benchmarks`).

## Decisão 3 — Exposição via API

**Decision**: Nova `@action(detail=False, methods=["get"], url_path="comparar")` em `BenchmarkViewSet`, aceitando dois query params (`benchmark_a`, `benchmark_b`, UUIDs). `GET /api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<uuid>&benchmark_b=<uuid>`.

**Rationale**: Segue exatamente o padrão já usado por `executar`/`progresso`/`resultados` no mesmo ViewSet (`@action` com `url_path` em português, view fina delegando pro serviço). Como a comparação não é sobre *um* benchmark específico (`detail=True` não se aplica — não há um "benchmark dono" da comparação), `detail=False` com os dois IDs em query param é o formato mais direto, sem exigir um novo recurso/rota aninhada.

**Alternatives considered**:
- `POST /benchmarks/{id}/comparar/` com o segundo ID no body — rejeitado: é uma operação de leitura pura (sem efeito colateral), então `GET` é semanticamente mais correto; e tratar um dos dois benchmarks como "principal" (`{id}`) e o outro como parâmetro é arbitrário — os dois são simétricos na comparação.
- Rota totalmente nova fora do `BenchmarkViewSet` (ex.: `/comparacoes/`) — rejeitado por YAGNI: não há necessidade de tratar "comparação" como um recurso persistente com CRUD próprio (ver spec.md, Key Entities — "Resultado de Comparação... não é necessariamente persistido").

## Decisão 4 — Tratamento de erro (benchmark inexistente, mesmo id, sem dados)

**Decision**: `BenchmarkComparisonService.compare()` recebe os dois `BenchmarkConfig` já resolvidos (lookup e 404 ficam na view, via `BenchmarkConfig.objects.get(pk=...)` + `except BenchmarkConfig.DoesNotExist`, padrão Django direto). Dentro do serviço, `ValueError` é levantado com mensagem descritiva para os casos FR-002 (mesmo benchmark) e FR-004 (sem execução `COMPLETED`); a view mapeia `ValueError` para `400 Bad Request` com `{"error": str(e)}`.

**Rationale**: Mantém consistência com o único outro action do `BenchmarkViewSet` que já trata erro de negócio (`execute()`), que também levanta/captura exceção e mapeia pra status HTTP na própria view — não introduz uma hierarquia de exceções nova só para esta US (YAGNI). "Não encontrado" via `DoesNotExist` é o padrão Django/DRF mais direto para 404, sem precisar de tratamento especial no serviço.

**Alternatives considered**:
- Exceção customizada `BenchmarkComparisonError` com `status_code` — rejeitado por YAGNI: só esta US precisaria dela, `ValueError` + checagem de conteúdo já resolve com o padrão existente no arquivo.

## Decisão 5 — Diferenças de configuração (FR-007/008/009/010)

**Decision**: Comparação campo a campo direta entre os dois `BenchmarkConfig` nos aspectos listados no FR-007 (`number_of_executions`, `timeout_seconds`, `slm_models` (set), `hardware_profiles` (set), e os 4 campos do `GenerationParameters` relacionado: `temperature`, `seed`, `num_predict`, `num_ctx`). Nenhuma biblioteca de diff genérico — é uma lista fixa e pequena de campos conhecidos, comparados um a um.

**Rationale**: A lista de aspectos é pequena, estável e já foi fechada na spec (FR-007) — um diff genérico (ex.: serializar os dois benchmarks inteiros em JSON e diffar) traria ruído (IDs, timestamps, campos irrelevantes pra comparabilidade de métricas) e violaria a decisão consciente de excluir prompts do escopo (spec.md, Assumptions).

**Alternatives considered**: Diff genérico via serializer completo — rejeitado pelo motivo acima (ruído + escopo maior que o decidido).

## Resumo das dependências (sem nada novo)

| Dependência | Já existe? | Uso nesta US |
|---|---|---|
| `AnalyticsService.calculate_statistics` | Sim (US-14/17/13b) | Reaproveitado sem alteração para métricas de desempenho |
| `AnalyticsService.analyze_response_quality` | Sim | Reaproveitado, chamado por execução dentro do novo `aggregate_response_quality` |
| `ollama_metrics.models.ResourceUsageSample` | Sim (US-15/15b) | Consultado por `execution_id__in=[...]` no novo `aggregate_resource_usage` |
| `Execution.model.get_exact_version()` / `model_disk_size_bytes` (via `Execution.metrics`/`OllamaMetric`) | Sim (US-16) | Reaproveitado para FR-005c |
| Django REST Framework `@action` | Sim (já usado em `executar`/`progresso`/`resultados`) | Novo action `comparar` no mesmo `BenchmarkViewSet` |

Nenhuma dependência nova de terceiros. Nenhuma migration nova.
