# API Contract: Exportar Resultados em JSON

**Base URL**: `/api/v1/benchmarks/`

Endpoint novo em `BenchmarkViewSet` (`benchmarks/urls.py` já registra o router — nenhuma rota nova precisa ser adicionada manualmente, só o `@action`).

---

## GET /api/v1/benchmarks/benchmarks/{id}/exportar-resultados/

Exporta os resultados completos de um benchmark — configuração usada + todas as execuções já registradas, com suas métricas de latência/throughput e consumo de recursos — como um único documento JSON estruturado.

**Path params**:

| Param | Tipo | Obrigatório | Observação |
|---|---|---|---|
| `id` | UUID | Sim | Id do benchmark a exportar |

**Response 200 OK** (benchmark com execuções concluídas e sem execuções — ambos válidos, ver data-model.md):

```json
{
  "benchmark": {
    "id": "<uuid>",
    "name": "bench-perfil-2gb",
    "description": "Benchmark de validação do perfil 2cpu-2gb",
    "status": "COMPLETED",
    "number_of_executions": 20
  },
  "config": {
    "version": "1.0.0",
    "benchmark_name": "bench-perfil-2gb",
    "description": "Benchmark de validação do perfil 2cpu-2gb",
    "number_of_executions": 20,
    "generation_parameters": {"temperature": 0.0, "seed": 42, "num_predict": null, "num_ctx": 2048, "repeat_penalty": 1.1, "top_k": 40, "top_p": 0.9},
    "models": [{"name": "llama3.2", "tag": "1b", "exact_version": "llama3.2:1b@sha256:..."}],
    "prompts": [{"label": "q1", "text": "Qual a capital da França?", "expected_response": "Paris", "type": "TEXT"}]
  },
  "config_source": "snapshot",
  "config_checksum": "3f2a9c...",
  "hardware_profiles": [
    {"id": "1", "name": "2cpu-2gb", "vcpus": 2, "ram_mb": 2048}
  ],
  "results": [
    {
      "execution_id": "<uuid>",
      "model_name": "llama3.2:1b",
      "prompt_label": "q1",
      "hardware_profile": {"id": "1", "name": "2cpu-2gb"},
      "attempt_number": 1,
      "status": "COMPLETED",
      "generated_response": "A capital da França é Paris.",
      "response_time": 1.42,
      "generated_tokens": 18,
      "is_cold_start": true,
      "error": null,
      "quality_evaluation": {"score": 0.9, "rationale": "Corresponde ao gabarito.", "judge_model": "gemini-2.5-flash", "evaluated_at": "2026-08-18T14:32:00Z"},
      "latency_metrics": {
        "total_duration_ns": 1420000000,
        "load_duration_ns": 210000000,
        "prompt_eval_count": 12,
        "eval_count": 18,
        "eval_duration_ns": 980000000,
        "tokens_per_second": 18.4,
        "ttft_ms": 230.5
      },
      "resource_metrics": {
        "peak_ram_mb": 1820.5,
        "avg_cpu_percent": 65.2,
        "avg_cpu_freq_mhz": 2400.0,
        "min_cpu_freq_mhz": 2200.0,
        "avg_temperature_celsius": 61.0,
        "max_temperature_celsius": 68.0,
        "throttling_suspected": false,
        "throttling_reason": ""
      }
    },
    {
      "execution_id": "<uuid>",
      "model_name": "llama3.2:1b",
      "prompt_label": "q2",
      "hardware_profile": {"id": "1", "name": "2cpu-2gb"},
      "attempt_number": 1,
      "status": "TIMEOUT",
      "generated_response": null,
      "response_time": null,
      "generated_tokens": null,
      "is_cold_start": null,
      "error": "Timeout: modelo não respondeu em 120s.",
      "quality_evaluation": null,
      "latency_metrics": null,
      "resource_metrics": null
    }
  ],
  "exported_at": "2026-08-18T14:32:00Z"
}
```

**Notas de contrato**:

- `config_source` é `"snapshot"` quando `benchmark.snapshot` existe (config vem de `BenchmarkConfiguration.full_config`, imutável) ou `"live"` quando reconstruída na hora (`ConfigurationExporter.build_config_dict`) — ver research.md, Decisão 2.
- `config_checksum` só é preenchido quando `config_source == "snapshot"`; caso contrário é `null`.
- `hardware_profiles` é sempre buscado ao vivo, independente de `config_source` — research.md, Decisão 3.
- `results` é uma lista vazia (`[]`) quando o benchmark ainda não tem nenhuma execução — não é um erro (spec.md, Acceptance Scenario 4).
- `latency_metrics`/`resource_metrics` são `null` (bloco inteiro, nunca campos zerados) quando não há registro correspondente pra aquela execução — spec.md FR-008.
- `hardware_profile` de uma entrada de `results` é `null` se a execução não tiver perfil associado (`Execution.hardware_profile` é `SET_NULL`).
- **Atualização (US-22, 2026-08-18)**: `quality_metrics` (proxy ingênuo de sobreposição de texto, sempre presente ainda que vazio `{}`) foi substituído por `quality_evaluation` — a avaliação corrente do juiz de IA (`ResponseEvaluation`), ou `null` (bloco inteiro, nunca campo zerado) quando a execução ainda não foi avaliada. Ver `specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md`.

**Response 404 Not Found** (benchmark inexistente):

```json
{"error": "Benchmark '<uuid>' não encontrado."}
```

Mesmo padrão de erro já usado por `resultados`/`progresso`/`comparar` no mesmo `BenchmarkViewSet` — o `get_object()` padrão do DRF já retorna 404 automaticamente quando o `pk` não existe.
