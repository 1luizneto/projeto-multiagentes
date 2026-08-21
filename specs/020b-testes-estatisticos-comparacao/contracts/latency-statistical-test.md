# Contract: `GET /benchmarks/comparar/?benchmark_a=...&benchmark_b=...` (estendido)

Endpoint já existente (US-21, `benchmark_viewset.py::compare`, `BenchmarkComparisonService.compare()`) — não é rota nova, é campo novo em `metrics.performance`.

## Response — `200 OK` (trecho relevante, dentro de `metrics.performance`)

```json
{
  "metrics": {
    "performance": {
      "has_sufficient_warm_samples": { "a": true, "b": true },
      "latency_seconds_mean": { "a": 2.1, "b": 1.2, "favorable": "b" },
      "latency_seconds_p95": { "a": 2.9, "b": 1.5, "favorable": "b" },
      "latency_statistical_test": {
        "available": true,
        "statistic": 42.0,
        "p_value": 0.031,
        "effect_size": 0.68,
        "significant": true,
        "practical_difference": "B é 1.8× mais rápido que A na mediana"
      },
      "throughput_tps_mean": { "...": "inalterado" },
      "success_rate": { "...": "inalterado" },
      "sample_size": { "...": "inalterado" }
    }
  }
}
```

## Mudanças em relação ao contrato atual

| | Antes | Depois |
|---|---|---|
| `latency_seconds_mean.favorable`, `latency_seconds_p95.favorable` | Decidido só por comparação numérica bruta | **Inalterado** — continua exatamente igual (decisão de `/speckit-clarify`) |
| `latency_statistical_test` | Não existia | **Novo** — estatística, p-valor, tamanho de efeito, significância, descrição prática |

## Casos cobertos por este contrato (rastreio para os testes da Fase de tasks)

| Cenário | Esperado |
|---|---|
| Dois benchmarks com latências claramente diferentes (warm suficiente nos dois) | `latency_statistical_test.available: true`, `significant: true`, `practical_difference` com a razão entre medianas |
| Dois benchmarks com amostras de latência parecidas (mesma distribuição) | `available: true`, `significant: false` (tipicamente), `practical_difference` com mensagem fixa de "sem diferença detectável" (nunca `null`, achado U1) |
| Um dos dois sem NENHUMA execução warm | `available: false`, demais campos `null` |
| Um dos dois com **exatamente 1** execução warm (`has_sufficient_warm_samples: true`, mas `len < 2`) | `available: false` mesmo assim — `has_sufficient_warm_samples` sozinho não é gate suficiente (achado I1) |
| Amostras idênticas (mesmos valores) | `available: true` (se `len >= 2` nos dois lados), `p_value` alto, `effect_size` próximo de 0 |
| `favorable` de `latency_seconds_mean`/`latency_seconds_p95` em qualquer cenário acima | Idêntico ao comportamento já existente — nunca afetado pelo teste estatístico |

## Fora deste contrato (não muda)

- `metrics.resources`, `metrics.quality`, `metrics.disk`, `config_diff` — inalterados, sem teste estatístico (fora de escopo, spec.md).
- `throughput_tps_mean`, `success_rate`, `sample_size` dentro de `metrics.performance` — inalterados.
