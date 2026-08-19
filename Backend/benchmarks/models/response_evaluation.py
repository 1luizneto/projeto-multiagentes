import uuid

from django.db import models

from .execution import Execution


class ResponseEvaluationQuerySet(models.QuerySet):
    def latest_per_execution(
        self, execution_ids: list[str]
    ) -> dict[str, "ResponseEvaluation"]:
        """US-22: resolve a "avaliação corrente" (mais recente, FR-008) por
        execução. `Meta.ordering=["-evaluated_at"]` já entrega mais recente
        primeiro — `setdefault` mantém só a primeira ocorrência por
        `execution_id`, mesma técnica já usada em
        `ResultsExportService._build_results_section` pra `OllamaMetric`/
        `ResourceUsageSample` (sem N+1). Execuções sem nenhuma avaliação
        simplesmente não aparecem no dict retornado."""
        current: dict[str, ResponseEvaluation] = {}
        queryset = self.filter(execution_id__in=execution_ids).select_related(
            "execution"
        )
        for evaluation in queryset:
            current.setdefault(str(evaluation.execution_id), evaluation)
        return current


class ResponseEvaluation(models.Model):
    """US-22: julgamento de qualidade de uma resposta gerada, feito por um
    LLM externo (Gemini) comparando-a com o gabarito do prompt
    (`TextPrompt.expected_response`). Value Object imutável — nunca UPDATE,
    só INSERT (mesmo padrão de `BenchmarkConfiguration`); uma execução pode
    ter várias avaliações ao longo do tempo (histórico completo, FR-008),
    resolvidas pra "a corrente" via `latest_per_execution` acima."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    execution = models.ForeignKey(
        Execution,
        on_delete=models.CASCADE,
        related_name="evaluations",
    )
    score = models.FloatField(help_text="0.0-1.0, onde 1.0 = corresponde totalmente ao gabarito.")
    rationale = models.TextField(help_text="Justificativa textual curta vinda do juiz.")
    judge_model = models.CharField(
        max_length=100,
        help_text="Snapshot do modelo usado (ex: gemini-2.5-flash) — auditoria.",
    )
    raw_response = models.JSONField(
        default=dict, help_text="Corpo bruto retornado pelo juiz, para depuração/auditoria."
    )
    evaluated_at = models.DateTimeField(auto_now_add=True)

    objects = ResponseEvaluationQuerySet.as_manager()

    class Meta:
        verbose_name = "Avaliação de Resposta"
        verbose_name_plural = "Avaliações de Resposta"
        ordering = ["-evaluated_at"]

    def __str__(self):
        return f"Avaliação de {self.execution_id} — score={self.score}"
