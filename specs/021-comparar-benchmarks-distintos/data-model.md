# Phase 1 Data Model: Comparar Benchmarks Distintos

Nenhum model Django novo e nenhuma migration — todos os dados já existem persistidos (`BenchmarkConfig`, `Execution`, `ollama_metrics.OllamaMetric`, `ollama_metrics.ResourceUsageSample`). Esta US introduz apenas **contratos de saída computados sob demanda** (serviço → view → JSON), descritos abaixo.

## Entidades novas (não persistidas) — Key Entities do spec.md

### `BenchmarkComparisonService.compare(benchmark_a, benchmark_b) -> dict`

Estrutura de retorno (contrato interno do serviço, espelhado quase 1:1 no contrato HTTP — ver `contracts/comparar-benchmarks.md`):

```python
{
    "benchmark_a": {"id": str, "name": str},
    "benchmark_b": {"id": str, "name": str},
    "metrics": {
        "performance": { ... },  # ver "Bloco performance" abaixo
        "resources": { ... },    # ver "Bloco resources" abaixo
        "quality": { ... },      # ver "Bloco quality" abaixo
        "disk": { ... },         # ver "Bloco disk" abaixo
    },
    "config_diff": {
        "identical": bool,
        "differences": [ {"aspect": str, "a": Any, "b": Any} , ... ],
        "models": {"common": [str], "only_a": [str], "only_b": [str]},
        "hardware_profiles": {"common": [str], "only_a": [str], "only_b": [str]},
    },
}
```

### Bloco `metrics.performance` (FR-005/FR-006/FR-006a)

Uma entrada por métrica de `AnalyticsService.calculate_statistics()` já existente (`latency_seconds.mean`, `latency_seconds.p95`, `throughput_tps.mean`, `success_rate`, `sample_size`). Cada entrada:

| Campo | Tipo | Observação |
|---|---|---|
| `a` | `float \| int` | Valor do `benchmark_a` (tal como `calculate_statistics` retorna — inclusive `0.0` quando `has_sufficient_warm_samples=False`, US-13b) |
| `b` | `float \| int` | Valor do `benchmark_b`, mesma observação |
| `favorable` | `"a" \| "b" \| "tie" \| null` | FR-006 — direção conhecida (menor latência, maior throughput/taxa de sucesso são favoráveis). **`null`** para `latency_seconds_mean`/`latency_seconds_p95`/`throughput_tps_mean` quando `has_sufficient_warm_samples` é `False` para qualquer um dos dois lados (FR-006a) — o valor `0.0` correspondente não é tratado como favorável |

`sample_size` não recebe `favorable` (não tem direção de "melhor" — só informativo). Campo adicional no bloco:

| Campo | Tipo | Observação |
|---|---|---|
| `has_sufficient_warm_samples` | `{"a": bool, "b": bool}` | Espelha o campo homônimo de `calculate_statistics` de cada benchmark — presente sempre, permite ao cliente entender *por que* `favorable` veio `null` numa métrica de latência/throughput (FR-006a) |

### Bloco `metrics.resources` (FR-005a — `AnalyticsService.aggregate_resource_usage`, novo)

**Achado A1 do `/speckit-analyze`**: disponibilidade é **por lado**, não um único booleano do bloco — um benchmark pode ter amostra de recurso e o outro não. Por isso `available_a`/`available_b` são dois campos separados, não um `available` único.

| Campo | Tipo | Observação |
|---|---|---|
| `available_a` | `bool` | `False` quando nenhuma amostra de recurso existe para o `benchmark_a` (todas `sampling_method=unavailable` ou nenhuma amostra) |
| `available_b` | `bool` | Mesma regra, para `benchmark_b` |
| `peak_ram_mb` | `{a, b, favorable}` | `a`/`b` vêm `null` para o lado cujo `available_*` é `False`; `favorable` = menor valor, mas só quando `available_a` e `available_b` são ambos `True` — senão `null` (FR-006); agregação = `max()` das amostras do benchmark (pico do pico) |
| `avg_cpu_percent` | `{a, b, favorable}` | Mesma regra de disponibilidade; `favorable` = menor valor; agregação = média das médias por execução |
| `avg_cpu_freq_mhz` | `{a, b, favorable}` | Só populado quando amostrado (US-15b); mesma regra de disponibilidade; `favorable` = maior (menos throttling) |
| `avg_temperature_celsius` | `{a, b, favorable}` | Só populado quando amostrado; mesma regra de disponibilidade; `favorable` = menor |
| `throttling_suspected` | `{a: bool \| null, b: bool \| null}` | `True` se qualquer execução do benchmark teve `throttling_suspected=True`; `null` para o lado sem dado; sem `favorable` (é booleano informativo, não força ordenação) |

### Bloco `metrics.quality` (FR-005b — `AnalyticsService.aggregate_response_quality`, novo)

Mesmo princípio do bloco `resources` acima (achado A1 — disponibilidade por lado):

| Campo | Tipo | Observação |
|---|---|---|
| `available_a` | `bool` | `False` quando nenhum prompt do `benchmark_a` tem `expected_response` preenchido |
| `available_b` | `bool` | Mesma regra, para `benchmark_b` |
| `exact_match_rate` | `{a, b, favorable}` | % de execuções com `exact_match=True` dentre as que têm ground-truth; `a`/`b` `null` quando `available_*` é `False`; `favorable` = maior, só quando ambos disponíveis |
| `avg_jaccard_similarity` | `{a, b, favorable}` | Média de `jaccard_similarity` dentre as execuções com ground-truth; mesma regra de disponibilidade/`favorable` |

Proxy simplificado — não é a US-22 (sem rubrica, sem LLM-as-judge). Ver spec.md Assumptions.

### Bloco `metrics.disk` (FR-005c)

| Campo | Tipo | Observação |
|---|---|---|
| `models` | `[{model_name, a: bytes\|None, b: bytes\|None}]` | Um item por modelo presente em pelo menos um dos dois benchmarks (via `OllamaMetric.model_disk_size_bytes`, mais recente por modelo); sem `favorable` — tamanho em disco não tem direção de "melhor" (FR-006) |

### Bloco `config_diff` (FR-007/FR-008/FR-009/FR-010)

`differences` é populado apenas para os aspectos que **de fato divergem**, na ordem: `number_of_executions`, `timeout_seconds`, `generation_parameters.temperature`, `generation_parameters.seed`, `generation_parameters.num_predict`, `generation_parameters.num_ctx`. Quando `differences == []` (e `models`/`hardware_profiles` sem `only_a`/`only_b`), `identical=True` (FR-010).

`models`/`hardware_profiles` são sempre populados (mesmo quando idênticos — nesse caso `only_a`/`only_b` vêm vazios e tudo cai em `common`), para satisfazer FR-009 sem exigir que o cliente da API infira a partir de `differences`.

## Método novo: `AnalyticsService.aggregate_resource_usage`

```python
@staticmethod
def aggregate_resource_usage(execution_ids: list[str]) -> dict[str, Any]:
    ...
```

- **Input**: lista de `str(execution.id)` das execuções `COMPLETED` do benchmark.
- **Fonte**: `ollama_metrics.models.ResourceUsageSample.objects.filter(execution_id__in=execution_ids)`.
- **Agregação**: `max(peak_ram_mb)`, `mean(avg_cpu_percent)`, `mean(avg_cpu_freq_mhz)` (ignorando `None`), `mean(avg_temperature_celsius)` (ignorando `None`), `any(throttling_suspected)`.
- Filtra implicitamente `sampling_method != unavailable` antes de agregar RAM/CPU/clock/temperatura (uma amostra `unavailable` não tem esses campos preenchidos de qualquer forma, mas o filtro deixa a intenção explícita no código).
- **Retorno**: `{"available": bool, ...}` — este método é chamado **uma vez por benchmark** (não recebe os dois de uma vez); `BenchmarkComparisonService._compare_resources` chama duas vezes (uma pra `benchmark_a`, uma pra `benchmark_b`) e é quem monta `available_a`/`available_b` no payload final (achado A1 — a combinação "por lado" acontece na camada de comparação, não dentro deste método de agregação de um único benchmark).

## Método novo: `AnalyticsService.aggregate_response_quality`

```python
@staticmethod
def aggregate_response_quality(executions: list[Execution]) -> dict[str, Any]:
    ...
```

- **Input**: `Execution`s `COMPLETED` do benchmark, já carregadas com `prompt` (via `select_related`).
- **Filtro**: só entram as execuções cujo `prompt.expected_response` está preenchido.
- Para cada uma, chama `analyze_response_quality(generated=execution.generated_response, expected=execution.prompt.expected_response)` (já existe, sem alteração de assinatura).
- **Agregação**: `exact_match_rate` = fração com `exact_match=True`; `avg_jaccard_similarity` = média de `jaccard_similarity`.
- **Retorno**: `{"available": bool, ...}` — mesma observação do método anterior: chamado uma vez por benchmark; `_compare_quality` combina os dois em `available_a`/`available_b` (achado A1).

## Nenhuma mudança em models existentes

`BenchmarkConfig`, `Execution`, `GenerationParameters`, `OllamaMetric`, `ResourceUsageSample` — todos lidos como estão hoje, nenhum campo novo, nenhuma migration.
