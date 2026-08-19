# Phase 1 Data Model: Avaliar Qualidade das Respostas

## Model novo: `benchmarks.ResponseEvaluation`

`Backend/benchmarks/models/response_evaluation.py` — 1 migration nova. FK real para `Execution` (research.md, Decisão 3 — mesmo app, sem a mesma razão de desacoplamento que motiva `execution_id` solto em `ollama_metrics`).

| Campo | Tipo | Observação |
|---|---|---|
| `id` | `UUIDField` (pk, `default=uuid.uuid4`) | Mesmo padrão de `Execution.id` |
| `execution` | `ForeignKey(Execution, on_delete=CASCADE, related_name="evaluations")` | Uma execução pode ter várias avaliações (histórico, FR-008) — sem `unique_together` |
| `score` | `FloatField` | 0.0–1.0, ver research.md Decisão 2 |
| `rationale` | `TextField` | Justificativa textual curta vinda do juiz |
| `judge_model` | `CharField(max_length=100)` | Ex: `"gemini-2.5-flash"` — snapshot do `GEMINI_MODEL` usado nessa avaliação específica (auditoria: mudar o modelo no `.env` não reescreve avaliações antigas) |
| `raw_response` | `JSONField` | Corpo bruto retornado pela API do Gemini, para depuração/auditoria — nunca usado por nenhuma lógica de negócio |
| `evaluated_at` | `DateTimeField(auto_now_add=True)` | Critério de desempate para "avaliação corrente" (FR-008) |

```python
class Meta:
    verbose_name = "Avaliação de Resposta"
    verbose_name_plural = "Avaliações de Resposta"
    ordering = ["-evaluated_at"]
```

Value Object imutável — nunca `UPDATE`, só `INSERT` (mesmo padrão de `BenchmarkConfiguration`, research.md Decisão 3).

### Manager/QuerySet: `latest_per_execution`

```python
class ResponseEvaluationQuerySet(models.QuerySet):
    def latest_per_execution(self, execution_ids: list[str]) -> dict[str, "ResponseEvaluation"]:
        ...
```

- **Input**: lista de `str(execution.id)`.
- **Lógica**: filtra `execution_id__in=execution_ids`, ordena por `evaluated_at` desc (já é o `ordering` padrão) e mantém só a primeira ocorrência por `execution_id` (`setdefault`, mesmo padrão já usado em `ResultsExportService._build_results_section` para `OllamaMetric`/`ResourceUsageSample` — evita N+1).
- **Retorno**: `dict[str, ResponseEvaluation]` — chave é `execution_id` (string), valor é a avaliação corrente daquela execução. Execuções sem nenhuma avaliação simplesmente não aparecem no dict (ausência explícita, FR-010).
- Reaproveitado por `QualityJudgeService` (US1, classificar `ja_avaliada`), pela view de consulta (US2), e por `BenchmarkComparisonService`/`ResultsExportService` (US3).

## Estrutura de retorno (não persistida): `QualityJudgeService.evaluate_benchmark(benchmark, force=False) -> dict`

Contrato interno do serviço, espelhado no contrato HTTP de `POST .../avaliar/` (ver `contracts/avaliar-qualidade.md`):

```python
{
    "benchmark_id": str,
    "forced_reevaluation": bool,
    "evaluated": [ {"execution_id": str, "score": float, "rationale": str} , ... ],
    "kept": [ {"execution_id": str, "score": float} , ... ],        # já avaliadas, mantidas (força=False)
    "missing_ground_truth": [ str, ... ],                            # execution_ids sem gabarito (FR-003)
    "not_completed": [ {"execution_id": str, "status": str} , ... ], # execution_ids não concluídas (FR-004)
    "failures": [ {"execution_id": str, "error": str} , ... ],       # falhas isoladas do juiz (FR-006)
}
```

research.md Decisão 4 — toda execução do benchmark cai em **exatamente uma** das cinco listas (`evaluated`/`kept`/`missing_ground_truth`/`not_completed`/`failures`), garantindo SC-002 por construção. `kept` só é populado quando `force=False`; com `force=True` essas execuções entram em `evaluated` (reprocessadas, resultado novo somado ao histórico).

## Estrutura de retorno (não persistida): view de consulta `GET .../avaliacoes/`

Mesma forma de `evaluate_benchmark`, mas sem `evaluated`/`failures` (nenhuma chamada ao juiz acontece) — em vez disso um único bloco `current` com a avaliação corrente por execução:

```python
{
    "benchmark_id": str,
    "current": [ {"execution_id": str, "score": float, "rationale": str, "judge_model": str, "evaluated_at": str} , ... ],
    "missing_ground_truth": [ str, ... ],
    "not_completed": [ {"execution_id": str, "status": str} , ... ],
    "never_evaluated": [ str, ... ],  # elegíveis mas sem nenhuma ResponseEvaluation ainda
}
```

## Alterações em `BenchmarkComparisonService._compare_quality` (FR-010/FR-011, US3)

Deixa de chamar `AnalyticsService.aggregate_response_quality` (removido, research.md Decisão 6) e passa a usar `ResponseEvaluation.objects.latest_per_execution(execution_ids)` dos dois benchmarks. Bloco `metrics.quality` muda de forma (quebra de contrato deliberada — o proxy antigo não existe mais):

| Campo | Tipo | Observação |
|---|---|---|
| `available_a` / `available_b` | `bool` | `False` quando nenhuma execução `COMPLETED` do lado tem avaliação corrente (nunca confundir com "sem gabarito" — ver `Notas` do contrato) |
| `avg_score` | `{a, b, favorable}` | Média de `score` das execuções com avaliação corrente; `favorable` = maior, só quando ambos `available_*` |

`exact_match_rate`/`avg_jaccard_similarity` (proxy antigo) somem do bloco `quality` — FR-011.

## Alterações em `ResultsExportService._build_results_section` (FR-010/FR-011, US3)

Cada entrada de `results` troca `"quality_metrics": execution.metrics` (proxy ingênuo) por:

```python
"quality_evaluation": {
    "score": float,
    "rationale": str,
    "judge_model": str,
    "evaluated_at": str,
} | None  # None quando a execução não tem nenhuma avaliação corrente (nunca zerado/inventado, FR-010)
```

Resolvido com a mesma técnica de duas queries `__in` já usada para `latency_by_id`/`resource_by_id` (sem N+1): uma chamada a `ResponseEvaluation.objects.latest_per_execution(execution_ids)` para todas as execuções do benchmark de uma vez.

## Nenhuma mudança em models existentes

`Execution`, `TextPrompt` (`expected_response` já existe, feature 006c), `BenchmarkConfig` — todos lidos como estão hoje, nenhum campo novo, nenhuma migration além de `ResponseEvaluation`.
