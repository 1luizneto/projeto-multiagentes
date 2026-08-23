import uuid
from django.core.exceptions import ValidationError
from django.db import models

from .benchmark_configuration import BenchmarkConfiguration
from .generation_parameters import GenerationParameters
from .slm_model import SlmModel


class BenchmarkStatus(models.TextChoices):
    DRAFT = "DRAFT", "Rascunho"
    READY = "READY", "Pronto"
    RUNNING = "RUNNING", "Executando"
    COMPLETED = "COMPLETED", "Concluído"
    CANCELLED = "CANCELLED", "Cancelado"


class BenchmarkConfig(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)
    number_of_executions = models.IntegerField(default=21)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=BenchmarkStatus.choices,
        default=BenchmarkStatus.DRAFT,
    )

    slm_models = models.ManyToManyField(SlmModel, related_name="benchmarks")
    hardware_profiles = models.ManyToManyField(
        "hardware_profiles.HardwareProfile", related_name="benchmarks"
    )
    generation_parameters = models.OneToOneField(
        GenerationParameters, on_delete=models.PROTECT
    )
    snapshot = models.OneToOneField(
        BenchmarkConfiguration,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    timeout_seconds = models.PositiveIntegerField(
        default=300,
        help_text=(
            "Tempo máximo (em segundos) que uma inferência pode levar antes"
            " de ser abortada e marcada como TIMEOUT. Default são para"
            " inferência CPU-only (edge simulado), que é lenta."
        ),
    )
    current_run_number = models.PositiveIntegerField(
        default=1,
        help_text=(
            "011c: número da rodada de execução mais recente deste"
            " benchmark. Só é incrementado por"
            " BenchmarkExecutor.prepare_executions() numa reexecução"
            " genuína (research.md item 2) — nunca decrementado, nunca"
            " alterado em nenhum outro lugar."
        ),
    )

    class Meta:
        verbose_name = "Configuração de Benchmark"
        verbose_name_plural = "Configurações de Benchmark"

    def clean(self):
        super().clean()
        if self.number_of_executions < 1:
            raise ValidationError({
                "number_of_executions": (
                "O número de execuções deve ser maior ou igual a 1."
                )
            })

        if self.timeout_seconds < 1:
            raise ValidationError({
                "timeout_seconds": (
                "O timeout deve ser maior ou igual a 1 segundo."
                )
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def validate_models_limit(self):
        # Campos M2M só podem ser validados após a existência da PK no banco
        count = self.slm_models.count()
        if not (1 <= count <= 3):
            raise ValidationError(
                f"O benchmark deve possuir entre 1 e 3 modelos. Alocados: {count}."
            )

    @property
    def current_run_executions(self):
        """011c (contracts/current-run-scoping.md): ponto único de leitura
        das execuções da rodada mais recente — todo serviço que precisa das
        execuções "atuais" (resultados, matriz, progresso, comparação,
        avaliação, exportação) usa isto em vez de `self.executions`
        diretamente, pra nunca misturar rodadas de uma reexecução."""
        return self.executions.filter(run_number=self.current_run_number)

    def __str__(self):
        return self.name