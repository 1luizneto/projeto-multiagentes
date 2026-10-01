# API Contract: Overhead do Orquestrador e Versões de Ambiente (extensões aditivas)

**Base URL**: `/api/v1/benchmarks/`

Nenhuma rota nova — estende dois payloads já existentes (`resultados` e `exportar-resultados`) de forma aditiva, seguindo o mesmo padrão já usado por US-20b (novo campo ao lado do que já existe, nada é removido ou renomeado).

---

## GET /api/v1/benchmarks/benchmarks/{id}/resultados/ (extensão)

Cada item de `cells[]` (já existente, US-20a) ganha um novo bloco `orchestrator_overhead`:

```json
{
  "cells": [
    {
      "model_id": "...",
      "model_name": "llama3.2:1b",
      "hardware_profile_id": "...",
      "hardware_profile_name": "2cpu-2gb",
      "prompt_id": "...",
      "latency_seconds": { "...": "..." },
      "orchestrator_overhead": {
        "avg_cpu_percent": 1.8,
        "peak_ram_mb": 42.3,
        "cpu_budget_percent": 0.9,
        "ram_budget_percent": 2.1,
        "threshold_exceeded": false,
        "sample_count": 12
      }
    }
  ]
}
```

Quando a amostragem do overhead não foi possível para nenhuma repetição da célula, `orchestrator_overhead` é `null` (mesmo padrão de "indisponível, não zero" já usado por `resource_metrics`/US-16).

Quando `avg_cpu_percent`/`peak_ram_mb` existem mas a célula pertence a um perfil de hardware que já foi excluído (achado U1 do `/speckit-analyze`: `Execution.hardware_profile` é `on_delete=SET_NULL`, US-03 garante que excluir um perfil não apaga execuções antigas), `orchestrator_overhead` continua presente com `avg_cpu_percent`/`peak_ram_mb`/`sample_count`, mas `cpu_budget_percent`, `ram_budget_percent` e `threshold_exceeded` vêm como `null` — não é possível expressar "% do orçamento de um perfil que não existe mais":

```json
{
  "orchestrator_overhead": {
    "avg_cpu_percent": 1.8,
    "peak_ram_mb": 42.3,
    "cpu_budget_percent": null,
    "ram_budget_percent": null,
    "threshold_exceeded": null,
    "sample_count": 12
  }
}
```

O bloco `benchmark` na raiz da resposta ganha `environment`:

```json
{
  "environment": {
    "run_number": 2,
    "docker_version": "27.3.1",
    "docker_version_determined": true,
    "ollama_version": "0.6.2",
    "ollama_version_determined": true,
    "models": [
      {"name": "llama3.2:1b", "exact_version": "llama3.2:1b@sha256:abc123"}
    ]
  }
}
```

Quando alguma versão não pôde ser determinada (FR-008): `"docker_version": null, "docker_version_determined": false`.

---

## GET /api/v1/benchmarks/benchmarks/{id}/exportar-resultados/ (extensão)

Mesma extensão de `environment` na raiz do documento (ao lado de `config`/`hardware_profiles`, já existentes na US-19), e o mesmo bloco `orchestrator_overhead` dentro de cada item de `results[]`, ao lado de `resource_metrics` já existente.
