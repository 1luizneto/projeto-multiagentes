# API Contract: Comparar Benchmarks Distintos

**Base URL**: `/api/v1/benchmarks/`

Endpoint novo em `BenchmarkViewSet` (`benchmarks/urls.py` já registra o router — nenhuma rota nova precisa ser adicionada manualmente, só o `@action`).

---

## GET /api/v1/benchmarks/benchmarks/comparar/?benchmark_a=&lt;uuid&gt;&benchmark_b=&lt;uuid&gt;

Compara dois benchmarks salvos: métricas lado a lado (desempenho, consumo de recursos, qualidade, tamanho em disco) e diferenças de configuração.

**Query params**:

| Param | Tipo | Obrigatório | Observação |
|---|---|---|---|
| `benchmark_a` | UUID | Sim | Id de um dos dois benchmarks a comparar |
| `benchmark_b` | UUID | Sim | Id do outro benchmark |

**Response 200 OK**:

```json
{
  "benchmark_a": {"id": "<uuid>", "name": "bench-perfil-2gb"},
  "benchmark_b": {"id": "<uuid>", "name": "bench-perfil-4gb"},
  "metrics": {
    "performance": {
      "has_sufficient_warm_samples": {"a": true, "b": true},
      "latency_seconds_mean": {"a": 1.42, "b": 0.98, "favorable": "b"},
      "latency_seconds_p95": {"a": 1.9, "b": 1.1, "favorable": "b"},
      "throughput_tps_mean": {"a": 12.3, "b": 18.7, "favorable": "b"},
      "success_rate": {"a": 100.0, "b": 95.0, "favorable": "a"},
      "sample_size": {"a": 20, "b": 20}
    },
    "resources": {
      "available_a": true,
      "available_b": true,
      "peak_ram_mb": {"a": 1820.5, "b": 3510.2, "favorable": "a"},
      "avg_cpu_percent": {"a": 65.2, "b": 40.1, "favorable": "b"},
      "avg_cpu_freq_mhz": {"a": 2400.0, "b": 2600.0, "favorable": "b"},
      "avg_temperature_celsius": {"a": 61.0, "b": 58.5, "favorable": "b"},
      "throttling_suspected": {"a": false, "b": false}
    },
    "quality": {
      "available_a": true,
      "available_b": true,
      "avg_score": {"a": 0.8, "b": 0.9, "favorable": "b"}
    },
    "disk": {
      "models": [
        {"model_name": "llama3.2:1b", "a": 1300000000, "b": 1300000000}
      ]
    }
  },
  "config_diff": {
    "identical": false,
    "differences": [
      {"aspect": "number_of_executions", "a": 20, "b": 20},
      {"aspect": "generation_parameters.temperature", "a": 0.0, "b": 0.7}
    ],
    "models": {"common": ["llama3.2:1b"], "only_a": [], "only_b": []},
    "hardware_profiles": {"common": [], "only_a": ["2cpu-2gb"], "only_b": ["4cpu-4gb"]}
  }
}
```

**Disponibilidade parcial e amostra insuficiente** (achados A1/U1 do `/speckit-analyze`, 2026-08-17) — quando `benchmark_a` não tem amostra de recurso nem amostra warm suficiente, mas `benchmark_b` tem os dois:

```json
{
  "metrics": {
    "performance": {
      "has_sufficient_warm_samples": {"a": false, "b": true},
      "latency_seconds_mean": {"a": 0.0, "b": 0.98, "favorable": null},
      "success_rate": {"a": 100.0, "b": 95.0, "favorable": "a"}
    },
    "resources": {
      "available_a": false,
      "available_b": true,
      "peak_ram_mb": {"a": null, "b": 3510.2, "favorable": null}
    }
  }
}
```

Note que `success_rate` continua com `favorable` normal (FR-006a só afeta latência/throughput) e `latency_seconds_mean.a=0.0` (valor cru que `calculate_statistics` já retorna, US-13b) **não** é tratado como favorável — `favorable: null` deixa isso explícito. `metrics.resources.available_a=false` faz `peak_ram_mb.a` vir `null`, nunca `0` (FR-005a/SC-006).

Regra geral: sempre que `available_a`/`available_b` (FR-005a/FR-005b) ou `has_sufficient_warm_samples` (FR-006a) indicam ausência/insuficiência de dado em qualquer um dos dois lados para uma métrica específica, `favorable` dessa métrica vem `null` — nunca elegendo um vencedor com base em dado ausente ou zerado.

**Response 400 Bad Request** — mesmo benchmark nos dois lados (FR-002):

```json
{ "error": "Não é possível comparar um benchmark consigo mesmo." }
```

**Response 400 Bad Request** — um dos dois benchmarks sem nenhuma execução `COMPLETED` (FR-004):

```json
{ "error": "O benchmark '<nome>' (<uuid>) ainda não tem execuções concluídas para comparar." }
```

**Response 404 Not Found** — algum dos dois ids não corresponde a um benchmark existente (FR-003):

```json
{ "error": "Benchmark '<uuid>' não encontrado." }
```

**Response 400 Bad Request** — parâmetro ausente ou não é um UUID válido:

```json
{ "error": "Parâmetros 'benchmark_a' e 'benchmark_b' são obrigatórios e devem ser UUIDs válidos." }
```

---

## Notas

- Endpoint somente leitura (`GET`), sem efeito colateral — nada é persistido pela comparação em si (spec.md, Key Entities: "Resultado de Comparação... não é necessariamente persistido").
- `favorable` só aparece em métricas com direção conhecida de "melhor" (FR-006); `sample_size` e `disk.models` nunca têm `favorable`. Mesmo em métricas com direção conhecida, `favorable` vem `null` quando falta dado válido de um dos dois lados (FR-005a/FR-005b/FR-006a — ver exemplo de disponibilidade parcial acima).
- Ordem de `benchmark_a`/`benchmark_b` não importa para o resultado em si (a comparação é simétrica), só para saber qual lado é `"a"` e qual é `"b"` no payload.
- **Atualização (US-22, 2026-08-18)**: o bloco `metrics.quality` mudou de forma — `exact_match_rate`/`avg_jaccard_similarity` (proxy ingênuo de sobreposição de texto) foram substituídos por `avg_score` (média das avaliações correntes do juiz de IA/Gemini, `ResponseEvaluation`). `available_a`/`available_b` agora refletem se há pelo menos uma avaliação corrente naquele benchmark, não mais se há prompt com gabarito. Ver `specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md`.
