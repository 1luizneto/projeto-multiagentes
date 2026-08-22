# Data Model: Usabilidade da Interface Web (RNF-04)

Nenhum model novo, nenhuma migration — esta feature é inteiramente de leitura/exibição no frontend, sobre entidades já persistidas pelo backend. As "entidades" abaixo são os formatos de dado (view-models) que cada tela nova recebe do backend, não novas tabelas.

## Benchmark Finalizado (lista, `/resultados`)

Recorte de `GET /benchmarks/benchmarks/` (já existente), filtrado no cliente por `status === "COMPLETED"` (research.md, Decisão 2).

| Campo | Origem | Observação |
|---|---|---|
| `id` | `BenchmarkConfig.id` | usado para montar o link para `/resultados/{id}` |
| `name` | `BenchmarkConfig.name` | |
| `status` | `BenchmarkConfig.status` | só `COMPLETED` chega na lista |
| `created_at` / `updated_at` | `BenchmarkConfig` | usado para ordenar/exibir data |
| `number_of_executions` | `BenchmarkConfig.number_of_executions` | contagem exibida no card |

## Resultado de Execução (detalhe, `/resultados/[id]`)

Um item de `results[]` de `GET /benchmarks/{id}/exportar-resultados/` (US-19, contrato completo em `specs/019-exportar-resultados-json/contracts/`). Substitui, nesta tela, o uso atual de `GET /benchmarks/execucoes/`.

| Bloco | Campos relevantes | Observação |
|---|---|---|
| Identificação | `execution_id`, `model_name`, `prompt_label`, `hardware_profile`, `attempt_number`, `status` | igual ao que a tela já exibe hoje |
| Resposta | `generated_response`, `error`, `is_cold_start` | igual ao que a tela já exibe hoje |
| `latency_metrics` | `tokens_per_second`, `ttft_ms` (+ campos brutos: `total_duration_ns`, `eval_count`, etc.) | **substitui** o uso indevido de `response_time` como TTFT (FR-003) — bloco inteiro `null` quando não há métrica, nunca campo zerado |
| `resource_metrics` | `peak_ram_mb`, `avg_cpu_percent`, `avg_cpu_freq_mhz`, `min_cpu_freq_mhz`, `avg_temperature_celsius`, `max_temperature_celsius`, `throttling_suspected`, `throttling_reason` | **substitui** o uso indevido de `metrics.ram_peak_gb`/`metrics.ram_gb` (chaves que nunca existiam) — bloco inteiro `null` quando a amostragem não foi possível (FR-004) |
| `quality_evaluation` | `score`, `rationale`, `judge_model`, `evaluated_at` | avaliação corrente (mais recente) — `null` até a US2 (Avaliar Qualidade) rodar pela primeira vez |

## Célula da Matriz Comparativa (detalhe, `/resultados/[id]`)

Um item de `cells[]` de `GET /benchmarks/{id}/matriz-comparativa/` (US-20c, contrato completo em `specs/020c-matriz-comparativa-pareto/contracts/matriz-comparativa.md`).

| Campo | Observação |
|---|---|
| `model_id` / `model_name` | eixo modelo da matriz |
| `hardware_profile_id` / `hardware_profile_name` | eixo perfil da matriz |
| `status` | `"dados_disponiveis"` ou `"sem_dados"` |
| `latency_seconds_median`, `quality_score_mean`, `resource_peak_ram_mb` | métricas agregadas da combinação — cada uma pode ser `null` |
| `pareto_optimal` | `true`/`false` quando a célula participou do cálculo, `null` quando não (ver regra completa no contrato original) |

## Avaliação de Qualidade — ação e consulta (`/resultados/[id]`, US2)

- **Disparo**: `POST /benchmarks/{id}/avaliar/` com `{ "forcar_reavaliacao": boolean }` (default `false`). Resposta traz `evaluated[]`, `kept[]`, `missing_ground_truth[]`, `not_completed[]`, `failures[]` — contrato completo em `specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md`.
- **Consulta sem custo**: `GET /benchmarks/{id}/avaliacoes/` — mesmo formato de resposta, sem disparar nenhuma chamada ao juiz externo (US2, "Independent Test").
- A tela não precisa modelar essas notas como uma entidade própria — elas chegam embutidas em `quality_evaluation` dentro de cada execução via `exportar-resultados/` depois de avaliadas (ver tabela acima); as duas rotas acima existem só para a ação de disparar/confirmar, não para popular a lista principal.

## Comparação entre Benchmarks (`/comparar`, US3)

Payload de `GET /benchmarks/benchmarks/comparar/?benchmark_a=<uuid>&benchmark_b=<uuid>` (US-21, contrato completo em `specs/021-comparar-benchmarks-distintos/contracts/comparar-benchmarks.md`): `benchmark_a`/`benchmark_b` (id+nome), `metrics.performance`/`metrics.resources`/`metrics.quality`/`metrics.disk` (cada métrica com `a`, `b`, e `favorable` quando aplicável), `config_diff` (diferenças de configuração, modelos/perfis comuns vs. exclusivos de cada lado).

A tela não recalcula `favorable` nem nenhuma outra derivação — só exibe o que o backend já decidiu (Princípio V).
