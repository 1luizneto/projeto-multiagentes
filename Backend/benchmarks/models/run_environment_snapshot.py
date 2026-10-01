import uuid

from django.core.exceptions import ValidationError
from django.db import models

from .benchmark_config import BenchmarkConfig


class RunEnvironmentSnapshot(models.Model):
    """RNF-02 (FR-005/FR-006): o que efetivamente rodou numa rodada
    (`run_number`, 011c) de um benchmark — versões de Docker/Ollama e os
    parâmetros de geração usados naquele momento.

    Os parâmetros entram aqui porque `GenerationParameters` é uma única linha
    mutável do benchmark, sem histórico: sem esta cópia, duas rodadas
    pareceriam ter a mesma configuração-base mesmo que o benchmark tenha sido
    editado entre elas (FR-013, achado C1 do /speckit-analyze). Modelos,
    perfis e prompts não são duplicados — cada `Execution` já referencia o
    que foi usado na sua célula.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    benchmark = models.ForeignKey(
        BenchmarkConfig,
        on_delete=models.CASCADE,
        related_name="environment_snapshots",
    )
    run_number = models.PositiveIntegerField()
    docker_version = models.CharField(max_length=64, null=True, blank=True)
    docker_version_determined = models.BooleanField(
        default=True,
        help_text="False quando a versão do Docker não pôde ser lida (FR-008).",
    )
    ollama_version = models.CharField(max_length=64, null=True, blank=True)
    ollama_version_determined = models.BooleanField(
        default=True,
        help_text="False quando a versão do Ollama não pôde ser lida (FR-008).",
    )
    generation_parameters_snapshot = models.JSONField(
        help_text="GenerationParameters.to_dict() no início da rodada."
    )
    captured_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Snapshot de Ambiente da Rodada"
        verbose_name_plural = "Snapshots de Ambiente das Rodadas"
        constraints = [
            models.UniqueConstraint(
                fields=["benchmark", "run_number"],
                name="unique_environment_snapshot_per_run",
            )
        ]

    def save(self, *args, **kwargs):
        # FR-006: mesmo bloqueio de Value Object de BenchmarkConfiguration —
        # uma vez gravado, o snapshot nunca reflete mudanças posteriores.
        if self.pk and RunEnvironmentSnapshot.objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Snapshots de ambiente são imutáveis após a persistência."
            )
        super().save(*args, **kwargs)

    @classmethod
    def environment_block(cls, benchmark: BenchmarkConfig) -> dict | None:
        """Bloco `environment` de resultados/exportação
        (contracts/overhead-e-versoes.md) para a rodada atual. None quando a
        rodada não tem snapshot — ex.: benchmarks rodados antes do RNF-02 —,
        em vez de versões inventadas."""
        run_number = benchmark.current_run_number
        snapshot = cls.objects.filter(benchmark=benchmark, run_number=run_number).first()
        if snapshot is None:
            return None

        modelos = {}
        for execution in benchmark.current_run_executions.select_related("model"):
            modelos.setdefault(execution.model_id, execution.model)
        return {
            "run_number": run_number,
            "docker_version": snapshot.docker_version,
            "docker_version_determined": snapshot.docker_version_determined,
            "ollama_version": snapshot.ollama_version,
            "ollama_version_determined": snapshot.ollama_version_determined,
            "models": [
                {"name": m.get_ollama_reference(), "exact_version": m.get_exact_version()}
                for m in modelos.values()
            ],
        }

    def __str__(self):
        return f"{self.benchmark.name} [rodada {self.run_number}]"
