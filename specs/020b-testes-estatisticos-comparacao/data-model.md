# Data Model: Testes Estatísticos de Comparação entre Benchmarks

Nenhuma entidade nova, nenhum campo de model novo. Camada de cálculo sob demanda, mesmo padrão do resto de `BenchmarkComparisonService`.

## Refactor pequeno de apoio: `AnalyticsService.get_warm_latencies(executions) -> list[float]`

Extrai o filtro "`status == COMPLETED` e `is_cold_start is False`" que hoje já vive dentro de `calculate_statistics()`, pra um helper reaproveitável — `calculate_statistics()` passa a chamar esse helper internamente (mesmo comportamento, sem duplicar a lógica), e o teste estatístico novo também o usa pra pegar a amostra crua de tempos que precisa (Mann-Whitney precisa dos valores individuais, não só do agregado).

## Novo: `AnalyticsService.mann_whitney_u(times_a, times_b) -> dict`

**Entrada**: duas listas de `float` (tempos de latência warm, em segundos) — tipicamente o retorno de `get_warm_latencies()` para cada benchmark.

**Saída**:

| Campo | Tipo | Descrição |
|---|---|---|
| `statistic` | float | `U = min(U1, U2)` (research.md item 1) |
| `p_value` | float | Via aproximação normal (research.md item 1) |
| `effect_size` | float | Correlação rank-biserial, -1 a 1 (research.md item 1) |
| `significant` | bool | `p_value < 0.05` |

**Pré-condição**: `len(times_a) >= 2 and len(times_b) >= 2` — chamado só quando as duas amostras têm pelo menos 2 valores (spec.md, Edge Cases). Chamador (`_compare_performance`) é responsável por checar isso antes de chamar (mesmo padrão já usado para `has_sufficient_warm_samples`).

## Alterado: `BenchmarkComparisonService._compare_performance()` — novo campo na resposta

```json
{
  "latency_statistical_test": {
    "available": true,
    "statistic": 42.0,
    "p_value": 0.031,
    "effect_size": 0.68,
    "significant": true,
    "practical_difference": "Modelo B é 1.8× mais rápido que Modelo A na mediana"
  }
}
```

- `available: false` (demais campos `null`) quando `has_sufficient_warm_samples` for `false` de algum dos lados (FR-006) — mesmo gate que `insufficient_warm_sample` já usa hoje para os campos de latência bruta.
- `practical_difference`: string sempre presente quando `available: true` — quando `significant` for `true`, a razão entre medianas (`median_maior / median_menor`, arredondada a 1 casa decimal); quando `false`, uma mensagem fixa indicando que não há diferença detectável (ex.: `"Sem diferença estatisticamente detectável na latência"`) em vez de `null` — comunica isso ativamente, como o AC2 da US3 pede (achado U1 do `/speckit-analyze`), não deixa a informação implícita só em `significant: false`.
- **Não afeta** `favorable` de `latency_seconds_mean`/`latency_seconds_p95` — esses continuam calculados exatamente como hoje (decisão de `/speckit-clarify`).
