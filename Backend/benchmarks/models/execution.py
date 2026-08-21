import uuid
from django.db import models

from .benchmark_config import BenchmarkConfig
from .slm_model import SlmModel
from .text_prompt_model import TextPrompt


class ExecutionStatus(models.TextChoices):
    PENDING = "PENDING", "Pendente"
    RUNNING = "RUNNING", "Em Execução"
    COMPLETED = "COMPLETED", "Concluído"
    FAILED = "FAILED", "Falha"
    CANCELLED = "CANCELLED", "Cancelado"
    TIMEOUT = "TIMEOUT", "Timeout"
    SKIPPED = "SKIPPED", "Pulada"


class Execution(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    benchmark = models.ForeignKey(
        BenchmarkConfig,
        on_delete=models.CASCADE,
        related_name="executions",
    )
    model = models.ForeignKey(SlmModel, on_delete=models.PROTECT)
    hardware_profile = models.ForeignKey(
        "hardware_profiles.HardwareProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="executions",
    )
    prompt = models.ForeignKey(TextPrompt, on_delete=models.CASCADE)
    attempt_number = models.IntegerField()
    run_number = models.PositiveIntegerField(
        default=1,
        help_text=(
            "011c: a qual rodada de execução do benchmark esta execução"
            " pertence. Execuções de rodadas anteriores nunca são apagadas"
            " numa reexecução — só passam a ficar fora de"
            " BenchmarkConfig.current_run_executions."
        ),
    )
    generated_response = models.TextField(null=True, blank=True)
    response_time = models.FloatField(
        null=True, blank=True, help_text="Tempo de resposta em segundos"
    )
    generated_tokens = models.IntegerField(null=True, blank=True)
    metrics = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=ExecutionStatus.choices,
        default=ExecutionStatus.PENDING,
    )
    error = models.TextField(null=True, blank=True)
    detailed_log = models.TextField(null=True, blank=True)
    is_cold_start = models.BooleanField(
        null=True,
        blank=True,
        help_text=(
            "True = primeira inferência bem-sucedida do modelo no ciclo de"
            " vida atual do container restrito do perfil (cold start)."
            " False = inferência bem-sucedida com o modelo já residente"
            " (warm inference). None = não se aplica (status diferente de"
            " COMPLETED)."
        ),
    )

    class Meta:
        verbose_name = "Execução"
        verbose_name_plural = "Execuções"
        ordering = ["created_at", "attempt_number"]

    def __str__(self):
        return f"{self.benchmark.name} [Tentativa {self.attempt_number}]"