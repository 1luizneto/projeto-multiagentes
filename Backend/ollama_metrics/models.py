from django.db import models

# Create your models here.
from django.db import models
from execucao_benchmark.models import ExecutionLog


class OllamaMetric(models.Model):
    """
    Armazena as métricas de latência e throughput de UMA única repetição
    de chamada à API do Ollama (US-14).

    Cada repetição de um benchmark gera um registro próprio
    não guarda só o agregado.
    """

    execution_log = models.ForeignKey(
        ExecutionLog,
        on_delete=models.CASCADE,
        related_name="ollama_metrics",
        null=True,
        blank=True,
        help_text="Execução (container) à qual esta chamada Ollama pertence, se houver.",
    )

    model_name = models.CharField(
        max_length=255, help_text="Nome do modelo Ollama testado (ex: llama3:8b)."
    )

    repetition_number = models.PositiveIntegerField(
        help_text="Número da repetição dentro do benchmark (1, 2, 3...)."
    )

    # --- campos brutos extraídos da resposta da API Ollama ---
    total_duration_ns = models.BigIntegerField(null=True, blank=True)
    load_duration_ns = models.BigIntegerField(null=True, blank=True)
    prompt_eval_count = models.IntegerField(null=True, blank=True)
    eval_count = models.IntegerField(null=True, blank=True)
    eval_duration_ns = models.BigIntegerField(null=True, blank=True)

    # --- métricas calculadas ---
    tokens_per_second = models.FloatField(null=True, blank=True)
    ttft_ms = models.FloatField(
        null=True, blank=True, help_text="Time To First Token, em milissegundos."
    )

    # resposta crua, útil para depuração/auditoria
    raw_response = models.JSONField(null=True, blank=True)

    has_missing_fields = models.BooleanField(
        default=False,
        help_text="True se algum campo esperado veio ausente/null na resposta.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        tps = f"{self.tokens_per_second:.2f}" if self.tokens_per_second is not None else "N/A"
        return f"{self.model_name} (rep {self.repetition_number}) - {tps} tok/s"