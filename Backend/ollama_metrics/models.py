from django.db import models
from execucao_benchmark.models import ExecutionLog


class OllamaMetric(models.Model):
    """
    Armazena as métricas de latência e throughput de UMA única repetição
    de chamada à API do Ollama (US-14).

    Cada repetição de um benchmark gera um registro próprio aqui —
    não guardamos só o agregado.
    """

    execution_log = models.ForeignKey(
        ExecutionLog,
        on_delete=models.CASCADE,
        related_name="ollama_metrics",
        null=True,
        blank=True,
        help_text="Execução (container, execucao_benchmark) à qual esta chamada Ollama pertence, se houver.",
    )

    # Id da Execution (benchmarks.Execution) como texto — mesma convenção usada
    # em ResourceUsageSample, pra poder cruzar latência x consumo de recursos
    # pela mesma chave (célula = model+prompt, repetição = attempt_number).
    execution_id = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        db_index=True,
        help_text="ID da Execution (benchmarks.Execution) — identifica a célula (model+prompt) desta chamada.",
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

        # --- US-16b: tamanho em disco do modelo e resposta textual completa ---
    model_disk_size_bytes = models.BigIntegerField(
        null=True,
        blank=True,
        help_text="Tamanho do modelo em disco, em bytes, consultado via 'ollama list'.",
    )
    generated_response_text = models.TextField(
        blank=True,
        default="",
        help_text="Texto completo gerado pelo modelo nesta repetição.",
    )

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


class ResourceUsageSample(models.Model):
    """
    Armazena o RAM pico e o CPU% médio coletados durante UMA inferência
    (US-15), a partir de um loop de amostragem rodando em paralelo à
    chamada da API do Ollama.
    """

    class SamplingMethod(models.TextChoices):
        DOCKER_STATS = "docker_stats", "Docker stats"
        PSUTIL_HOST = "psutil_host", "Processo no host (psutil)"
        UNAVAILABLE = "unavailable", "Indisponível"

    # Guardamos o id da Execution (benchmarks.Execution) como texto, e não
    # como FK, pra não acoplar esse app à estrutura interna do app
    # benchmarks (que já trata o id da Execution como string em vários
    # pontos, ex: `exec_id = task["exec_id"]`).
    execution_id = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        db_index=True,
        help_text="ID da Execution (benchmarks.Execution) — identifica a célula (model+prompt) desta amostra.",
    )

    model_name = models.CharField(max_length=255, blank=True)

    repetition_number = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Número da repetição (attempt_number) dentro da célula.",
    )

    peak_ram_mb = models.FloatField(null=True, blank=True, help_text="Pico de RAM observado durante a inferência, em MB.")
    avg_cpu_percent = models.FloatField(null=True, blank=True, help_text="CPU% médio observado durante a inferência.")

    sample_count = models.PositiveIntegerField(default=0)
    sampling_interval_ms = models.PositiveIntegerField(
        default=200, help_text="Intervalo entre amostras, em milissegundos."
    )
    sampling_method = models.CharField(
        max_length=20,
        choices=SamplingMethod.choices,
        default=SamplingMethod.UNAVAILABLE,
    )
   # --- US-16: clock e temperatura da CPU, pra detectar throttling térmico ---
    avg_cpu_freq_mhz = models.FloatField(
        null=True, blank=True, help_text="Frequência média da CPU durante a inferência, em MHz."
    )
    min_cpu_freq_mhz = models.FloatField(
        null=True,
        blank=True,
        help_text="Menor frequência da CPU observada durante a inferência, em MHz (indício de throttling).",
    )
    avg_temperature_celsius = models.FloatField(
        null=True, blank=True, help_text="Temperatura média da CPU durante a inferência, em °C."
    )
    max_temperature_celsius = models.FloatField(
        null=True, blank=True, help_text="Temperatura máxima da CPU observada durante a inferência, em °C."
    )
    throttling_suspected = models.BooleanField(
        default=False,
        help_text="True se há indícios de throttling térmico (queda de clock e/ou temperatura alta) durante a amostra.",
    )
    throttling_reason = models.CharField(
        max_length=100,
        blank=True,
        help_text="Motivo(s) do throttling suspeito, ex: 'queda_de_clock,temperatura_alta'.",
    )
 
    # amostras brutas (opcional, útil pra depurar/plotar a curva de uso)
    raw_samples = models.JSONField(null=True, blank=True)
 
    created_at = models.DateTimeField(auto_now_add=True)
 
    class Meta:
        ordering = ["-created_at"]
 
    def __str__(self) -> str:
        ram = f"{self.peak_ram_mb:.1f}MB" if self.peak_ram_mb is not None else "N/A"
        cpu = f"{self.avg_cpu_percent:.1f}%" if self.avg_cpu_percent is not None else "N/A"
        return f"{self.model_name} (rep {self.repetition_number}) - pico {ram} / CPU méd {cpu}"

class OrchestratorOverheadSample(models.Model):
    """
    RNF-01: overhead do proprio processo orquestrador (o processo que roda
    o BenchmarkExecutor) durante uma celula, medido em paralelo e separado
    do consumo do container do modelo (ResourceUsageSample, US-15).

    Mesma convencao de ResourceUsageSample: o id da Execution
    (benchmarks.Execution) e guardado como texto, nao como FK, para nao
    acoplar este app a estrutura interna do app benchmarks.
    """

    execution_id = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        db_index=True,
        help_text="ID da Execution (benchmarks.Execution) da celula desta amostra.",
    )

    repetition_number = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Numero da repeticao (attempt_number) dentro da celula.",
    )

    peak_ram_mb = models.FloatField(
        null=True, blank=True, help_text="Pico de RSS do processo orquestrador durante a celula, em MB."
    )
    avg_cpu_percent = models.FloatField(
        null=True, blank=True, help_text="CPU% medio do processo orquestrador durante a celula."
    )

    sample_count = models.PositiveIntegerField(default=0)
    sampling_interval_ms = models.PositiveIntegerField(
        default=200, help_text="Intervalo entre amostras, em milissegundos."
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        cpu = f"{self.avg_cpu_percent:.2f}%" if self.avg_cpu_percent is not None else "N/A"
        ram = f"{self.peak_ram_mb:.1f}MB" if self.peak_ram_mb is not None else "N/A"
        return f"Overhead orquestrador (rep {self.repetition_number}) - CPU {cpu} / RAM {ram}"
