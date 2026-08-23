# Data Model: Matriz Comparativa e Fronteira de Pareto (Dados)

Nenhuma entidade de banco de dados nova ou alterada. Esta feature introduz apenas
estruturas de dados internas (em memória, não persistidas) computadas sob demanda
a partir de `Execution`, `ResponseEvaluation` e `ResourceUsageSample` já existentes.

## Entidades existentes (sem alteração de schema)

- **Execution**: fonte das execuções agrupadas por combinação modelo × perfil.
- **ResponseEvaluation**: resolvida via `latest_per_execution` (US-22) pra obter a
  nota de qualidade corrente de cada execução avaliada.
- **ResourceUsageSample**: resolvida via `AnalyticsService.aggregate_resource_usage`
  (US-15/US-21) pra obter RAM pico agregada.

## Estruturas internas novas (não persistidas)

### Célula da matriz comparativa (`ComparativeMatrixService.build_matrix` — item da lista `cells`)

| Campo | Tipo | Descrição |
|---|---|---|
| `model_id` | `str` | Id do `SlmModel` |
| `model_name` | `str` | Referência do modelo (`get_ollama_reference()`, mesmo padrão de US-20a) |
| `hardware_profile_id` | `str \| null` | Id do `HardwareProfile` (pode ser `null` — perfil excluído após o fato, mesmo tratamento de US-03/US-20a) |
| `hardware_profile_name` | `str \| null` | Nome do perfil, ou `null` |
| `status` | `"sem_dados" \| "dados_disponiveis"` | `sem_dados` quando zero execuções `COMPLETED` na combinação (FR-007) |
| `latency_seconds_median` | `float \| null` | Mediana de latência warm (research.md item 4 — `null` se não há amostra warm suficiente) |
| `quality_score_mean` | `float \| null` | Média das notas de qualidade correntes das execuções avaliadas da combinação; `null` se nenhuma foi avaliada (FR-003) |
| `resource_peak_ram_mb` | `float \| null` | RAM pico agregada da combinação; `null` se amostragem indisponível |
| `pareto_optimal` | `bool \| null` | `null` = não participou do cálculo (status `sem_dados` ou eixo faltando, research.md itens 3-4); `true`/`false` = resultado real da comparação entre as células participantes |

### Resposta completa (`ComparativeMatrixService.build_matrix` → dict)

| Campo | Tipo | Descrição |
|---|---|---|
| `benchmark_id` | `str` | Id do `BenchmarkConfig` consultado |
| `pareto_axes` | `list[str]` | `["latencia", "qualidade", "recurso"]` ou `["latencia", "recurso"]` (research.md item 3) — eixos efetivamente usados no cálculo de Pareto deste benchmark |
| `cells` | `list[Célula]` | Uma por combinação modelo × perfil presente no benchmark |

### Combinação modelo × perfil (`AnalyticsService.group_executions_by_model_hardware`)

Chave de agrupamento: `(model_id, hardware_profile_id)` — mais ampla do que a chave
de "célula" já usada por `group_executions_by_cell` (US-20a), que inclui `prompt_id`.
Não é uma entidade própria, é o resultado de um `dict[tuple, list[Execution]]` em
memória, análogo ao helper já existente.
