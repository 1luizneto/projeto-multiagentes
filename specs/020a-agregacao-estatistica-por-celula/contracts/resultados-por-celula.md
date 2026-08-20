# Contract: `GET /benchmarks/{id}/resultados/` (estendido)

Endpoint já existente (`benchmark_viewset.py::results`, action `resultados`) — não é uma rota nova, é uma mudança de contrato de resposta.

## Request

Sem mudança: `GET /api/v1/benchmarks/benchmarks/{id}/resultados/`, sem corpo, sem query params novos.

## Response — `200 OK`

```json
{
  "benchmark_name": "Comparação Gemma vs Qwen",
  "status": "COMPLETED",
  "progress": { "...": "inalterado (get_progress existente)" },
  "analytics": {
    "sample_size": 30,
    "successful_executions": 28,
    "success_rate": 93.33
  },
  "cells": [
    {
      "model_id": "93764851-...",
      "model_name": "gemma3:1b",
      "hardware_profile_id": 1,
      "hardware_profile_name": "2cpu-1gb",
      "prompt_id": "93a8a5f9-...",
      "prompt_label": "p1",
      "latency_seconds": {
        "median": 1.842,
        "iqr": 0.215,
        "q1": 1.730,
        "q3": 1.945,
        "p95": 2.103,
        "secondary": {
          "mean": 1.867,
          "std_dev": 0.198,
          "min": 1.612,
          "max": 2.310,
          "confidence_interval_95": { "lower_bound": 1.79, "upper_bound": 1.94, "margin_of_error": 0.075 }
        }
      },
      "throughput_tps": { "mean": 12.4, "max": 15.1 },
      "cold_start_count": 1,
      "warm_sample_size": 4,
      "has_sufficient_warm_samples": true
    }
  ]
}
```

## Mudanças em relação ao contrato atual

| | Antes | Depois |
|---|---|---|
| `analytics.latency_seconds` | Existia, misturava todas as células | **Removido** daqui — vira `cells[].latency_seconds`, por célula |
| `analytics.throughput_tps` | Existia, misturado | **Removido** daqui — vira `cells[].throughput_tps` |
| `analytics.sample_size` / `successful_executions` / `success_rate` | Existiam | Mantidos (contagens do benchmark inteiro fazem sentido agregadas) |
| `cells` | Não existia | **Novo** — lista de estatísticas por célula |
| `cells[].latency_seconds.median`, `.iqr`, `.q1`, `.q3` | Não existiam | **Novos** |
| `cells[].latency_seconds.secondary.*` | `mean`/`std_dev`/etc. existiam soltos no nível de `analytics.latency_seconds` | Reagrupados sob `secondary`, dentro de cada célula |

## Casos cobertos por este contrato (rastreio para os testes da Fase de tasks)

| Cenário | Esperado |
|---|---|
| Benchmark com 2 modelos, 1 perfil, 1 prompt, execuções warm completas | `cells` com 2 entradas, cada uma só com as execuções do seu modelo |
| Benchmark com 1 modelo, 2 perfis, 1 prompt | `cells` com 2 entradas, uma por perfil |
| Célula sem nenhuma execução warm válida | Entrada presente em `cells`, com `has_sufficient_warm_samples: false` e `latency_seconds` zerado/nulo, não omitida |
| Célula com execução de perfil `null` (perfil excluído, US-03) | Entrada presente em `cells` com `hardware_profile_id: null` |
| Benchmark com só 1 célula | `cells` com 1 entrada só — mesmo comportamento, sem caso especial |

## Fora deste contrato (não muda)

- `GET /execucoes/?benchmark={id}` — continua trazendo as execuções individuais cruas, sem mudança.
- `benchmark_comparison_service.py` (US-21) — continua chamando `calculate_statistics()` da forma como já chama hoje (todas as execuções do benchmark juntas); não foi migrado pra usar `cells` nesta feature (fora de escopo, ver spec.md Clarifications).
