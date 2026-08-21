# Contrato: `GET /api/v1/benchmarks/benchmarks/{id}/matriz-comparativa/`

Endpoint novo (nenhum endpoint existente é alterado). Só leitura — não dispara
nenhuma execução, avaliação ou chamada externa.

## Request

`GET /api/v1/benchmarks/benchmarks/{id}/matriz-comparativa/`

Sem parâmetros de query. `{id}` é o `BenchmarkConfig.id`.

## Response — 200 OK

```json
{
  "benchmark_id": "b3f9...-uuid",
  "pareto_axes": ["latencia", "qualidade", "recurso"],
  "cells": [
    {
      "model_id": "m1...-uuid",
      "model_name": "llama3.2:1b",
      "hardware_profile_id": "hp1...-uuid",
      "hardware_profile_name": "2cpu-2gb",
      "status": "dados_disponiveis",
      "latency_seconds_median": 1.42,
      "quality_score_mean": 0.87,
      "resource_peak_ram_mb": 1820.5,
      "pareto_optimal": true
    },
    {
      "model_id": "m2...-uuid",
      "model_name": "qwen2.5:3b",
      "hardware_profile_id": "hp1...-uuid",
      "hardware_profile_name": "2cpu-2gb",
      "status": "dados_disponiveis",
      "latency_seconds_median": 3.1,
      "quality_score_mean": null,
      "resource_peak_ram_mb": 2900.0,
      "pareto_optimal": null
    },
    {
      "model_id": "m2...-uuid",
      "model_name": "qwen2.5:3b",
      "hardware_profile_id": "hp2...-uuid",
      "hardware_profile_name": "4cpu-4gb",
      "status": "sem_dados",
      "latency_seconds_median": null,
      "quality_score_mean": null,
      "resource_peak_ram_mb": null,
      "pareto_optimal": null
    }
  ]
}
```

- `pareto_axes` reflete o que foi de fato usado no cálculo pra ESTE benchmark
  (research.md item 3): 2 eixos se nenhuma célula tem qualidade, 3 eixos se ao
  menos uma tem.
- `pareto_optimal: null` significa "não participou do cálculo" — status
  `sem_dados`, ou faltou pelo menos um dos eixos de `pareto_axes` pra essa célula
  (segundo exemplo acima: falta `quality_score_mean`, mas `pareto_axes` inclui
  qualidade porque outra célula do benchmark tem essa nota).
- Uma célula só recebe `pareto_optimal: true` ou `false` quando teve TODOS os
  eixos de `pareto_axes` disponíveis e efetivamente entrou na comparação.

## Errors

- **404**: `benchmark_id` não existe — mesmo padrão de erro já usado pelas demais
  ações de `BenchmarkViewSet` (`.../resultados/`, `.../avaliar/`).
- Nenhum outro caso de erro é esperado — um benchmark sem nenhuma execução ainda
  retorna 200 com `cells: []` (nenhuma combinação modelo × perfil existe ainda).

## Garantias de compatibilidade

- Não altera a resposta de nenhum endpoint já existente (`.../resultados/`,
  `.../comparar/`, `.../avaliar/`, `.../avaliacoes/`, `.../exportar-resultados/`).
- Não introduz nenhum parâmetro novo em endpoints existentes.
