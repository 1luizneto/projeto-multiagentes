# Phase 1 Data Model: Separar Cold Start de Warm Inference

## Entidade alterada: `Execution` (`Backend/benchmarks/models/execution.py`)

| Campo | Tipo | Observação |
|---|---|---|
| `is_cold_start` | `BooleanField(null=True, blank=True)` | **Novo**. `True` = primeira inferência bem-sucedida do modelo no ciclo de vida atual do container restrito do perfil (cold start). `False` = inferência bem-sucedida com o modelo já residente (warm inference). `None` = não se aplica — todo status diferente de `COMPLETED` (`PENDING`, `RUNNING`, `FAILED`, `TIMEOUT`, `SKIPPED`, `CANCELLED`), conforme FR-009. |

Nenhum outro campo de `Execution` muda. `Meta.ordering` (`["created_at", "attempt_number"]`) permanece — a ordem de processamento das tasks já é a base de que a classificação cold/warm depende (spec.md, Assumptions).

### Regra de preenchimento

- Setado apenas dentro de `BenchmarkExecutor._run_profile_cells`, no momento em que `_process_task` retorna `status=COMPLETED` para a task.
- **MUST NOT** ser setado (permanece `None`) quando o status final da execução é `FAILED`, `TIMEOUT`, `SKIPPED` ou `CANCELLED` — mesmo que a tentativa que falhou fosse, em tese, a candidata a cold start (a próxima tentativa bem-sucedida do mesmo modelo é quem herda a classificação cold start, ver spec.md Edge Cases).

### Transições relevantes (não são estados do campo em si, mas do rastreamento em memória que o alimenta)

```text
(novo container do perfil criado) → current_loaded_model = None
  │
  ▼
task.model_name == current_loaded_model?
  ├─ Não (inclui current_loaded_model=None) → is_cold_start candidato = True
  │     └─ Se current_loaded_model is not None (troca de modelo, não é o 1º modelo do perfil):
  │           OllamaService.unload_model(current_loaded_model)  [best-effort]
  └─ Sim → is_cold_start candidato = False

... _process_task executa a inferência com keep_alive=-1 ...

status == COMPLETED?
  ├─ Sim → Execution.is_cold_start = candidato; current_loaded_model = task.model_name
  └─ Não → Execution.is_cold_start permanece None; current_loaded_model inalterado
             (próxima tentativa do mesmo modelo continua candidata a cold start)

(container recriado por OOM/timeout, US-12) → current_loaded_model = None novamente
```

## Entidade alterada (contrato de saída, não persistida): `AnalyticsService.calculate_statistics(executions)`

Estrutura hoje retornada (`Backend/benchmarks/services/analytics_service.py`) e o que muda:

| Chave | Antes | Depois |
|---|---|---|
| `sample_size` | `len(executions)` | inalterado |
| `successful_executions` | `len(successful_runs)` (status COMPLETED) | inalterado — continua contando cold + warm |
| `success_rate` | `successful_executions / sample_size` | inalterado |
| `latency_seconds.*` (mean/std_dev/min/max/p95/CI 95%) | calculado sobre `times` de **todas** as `successful_runs` | calculado sobre `times` apenas das execuções `is_cold_start is False` (**warm_runs**) |
| `throughput_tps.*` | calculado sobre `tps_list` de todas as `successful_runs` | calculado sobre `tps_list` apenas de `warm_runs` |
| `cold_start_count` | — | **novo**: `len(successful_runs) - len(warm_runs)` |
| `warm_sample_size` | — | **novo**: `len(warm_runs)` |
| `has_sufficient_warm_samples` | — | **novo**: `warm_sample_size > 0` (FR-008 — quando `False`, `latency_seconds`/`throughput_tps` continuam no payload, zerados, mas este flag deixa explícito que não representam uma amostra real) |

Nenhuma mudança de assinatura do método (continua recebendo `list[Execution | dict]`, mesma tolerância a objetos e dicts já existente).

## Entidade alterada (contrato de saída, não persistida): `ExecutionSerializer`

`Meta.fields` (whitelist) ganha `"is_cold_start"` — mesma posição semântica de `status`/`error`, somente leitura (`read_only_fields = fields`, já cobre o campo novo automaticamente pois é definido sobre o *tuple* `fields`).

## Correção de regressão (fora da US-13b, incluída por decisão do usuário): `BenchmarkConfig`

Não é uma mudança de modelo de dados — é a correção de um campo que já deveria existir desde a migration `0006_benchmarkconfig_timeout_seconds.py`, mas nunca foi declarado em `models.py`:

```python
# ANTES (bug — dentro de clean(), nunca vira atributo real do model):
def clean(self):
    ...
    timeout_seconds = models.PositiveIntegerField(default=120, help_text="...")
    if self.timeout_seconds < 1:  # AttributeError em runtime
        ...

# DEPOIS (campo de classe, igual ao já registrado pela migration 0006):
class BenchmarkConfig(models.Model):
    ...
    timeout_seconds = models.PositiveIntegerField(
        default=120,
        help_text="Tempo máximo (em segundos) que uma inferência pode levar antes de ser abortada e marcada como TIMEOUT.",
    )

    def clean(self):
        ...
        if self.timeout_seconds < 1:
            ...
```

Nenhuma migration nova — ver research.md, Decisão 5.
