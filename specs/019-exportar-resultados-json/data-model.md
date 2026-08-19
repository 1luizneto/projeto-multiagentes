# Data Model: Exportar Resultados em JSON

Nenhum model novo, nenhuma migration. Esta feature só lê entidades já existentes e monta um documento (DTO) sob demanda — não persistido em nenhuma tabela nova.

## Entidades existentes consultadas (somente leitura)

| Entidade | App | Papel nesta feature |
|---|---|---|
| `BenchmarkConfig` | `benchmarks` | Ponto de entrada (`pk` da URL). Fonte de `name`, `description`, `status`, `number_of_executions`, `hardware_profiles` (M2M), `snapshot` (FK opcional). |
| `BenchmarkConfiguration` | `benchmarks` | Quando `benchmark.snapshot` existe, sua `full_config` (imutável, com `checksum`) é usada como a seção de config do export (research.md, Decisão 2). |
| `HardwareProfile` | `hardware_profiles` | Buscado ao vivo via `benchmark.hardware_profiles.all()` — nunca lido do snapshot (research.md, Decisão 3). |
| `Execution` | `benchmarks` | Uma entrada por repetição já persistida — fonte principal da seção `results`. |
| `OllamaMetric` | `ollama_metrics` | Joined em memória por `execution_id` (research.md, Decisão 4) — latência/throughput. |
| `ResourceUsageSample` | `ollama_metrics` | Joined em memória por `execution_id` — consumo de recursos/clock/temperatura. |

## Documento de Exportação (DTO, não persistido)

Estrutura retornada por `ResultsExportService.build_export_dict(benchmark) -> dict`:

```text
{
  "benchmark": {
    "id": str(UUID),
    "name": str,
    "description": str | null,
    "status": str,                      # BenchmarkStatus (DRAFT/READY/RUNNING/COMPLETED/CANCELLED)
    "number_of_executions": int,
  },
  "config": { ... },                    # full_config do snapshot OU build_config_dict() ao vivo (Decisão 2)
  "config_source": "snapshot" | "live",  # de onde veio o bloco acima — auditável
  "config_checksum": str | null,         # snapshot.checksum quando config_source == "snapshot", senão null
  "hardware_profiles": [
    { "id": str(int), "name": str, "vcpus": int, "ram_mb": int }, ...
  ],
  "results": [
    {
      "execution_id": str(UUID),
      "model_name": str,                 # SlmModel.get_exact_version()
      "prompt_label": str,
      "hardware_profile": { "id": str(int), "name": str } | null,   # null se a execução não tem perfil associado
      "attempt_number": int,
      "status": str,                     # ExecutionStatus
      "generated_response": str | null,
      "response_time": float | null,
      "generated_tokens": int | null,
      "is_cold_start": bool | null,
      "error": str | null,
      "quality_metrics": dict,           # Execution.metrics (as-is, já persistido)
      "latency_metrics": {               # de OllamaMetric — null se não houver registro pra essa execução
        "total_duration_ns": int | null,
        "load_duration_ns": int | null,
        "prompt_eval_count": int | null,
        "eval_count": int | null,
        "eval_duration_ns": int | null,
        "tokens_per_second": float | null,
        "ttft_ms": float | null,
      } | null,
      "resource_metrics": {              # de ResourceUsageSample — null se não houver registro pra essa execução
        "peak_ram_mb": float | null,
        "avg_cpu_percent": float | null,
        "avg_cpu_freq_mhz": float | null,
        "min_cpu_freq_mhz": float | null,
        "avg_temperature_celsius": float | null,
        "max_temperature_celsius": float | null,
        "throttling_suspected": bool,
        "throttling_reason": str,
      } | null,
    },
    ...
  ],
  "exported_at": str (ISO-8601),
}
```

## Regras de validação/consistência (derivadas dos FRs)

- `results` inclui **toda** execução persistida do benchmark (`benchmark.executions.all()`), independente de status — FR-003/FR-006/SC-002.
- Nenhum campo numérico de métrica é preenchido com `0` quando o dado não existe — sempre `null` (bloco inteiro `latency_metrics`/`resource_metrics` vira `null`) — FR-008 / research.md Decisão 5.
- `config` nunca inclui conteúdo binário de imagem — mesmo comportamento já existente em `ConfigurationExporter.build_config_dict` (prompts multimodais expõem `image_base64` no bloco de config por serem parte da configuração de entrada, não do resultado; a spec desta US restringe apenas o **resultado**, edge case 3 — o binário de entrada não é duplicado nas entradas de `results`).
- `benchmark` inexistente (pk não encontrado) → 404, sem nenhum corpo parcial — FR-007 (tratado pelo `get_object()` padrão do DRF, mesmo comportamento já usado em `resultados`/`executar`).
