from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ollama_metrics", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ResourceUsageSample",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "execution_id",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        help_text="ID da Execution (benchmarks.Execution) — identifica a célula (model+prompt) desta amostra.",
                        max_length=64,
                        null=True,
                    ),
                ),
                ("model_name", models.CharField(blank=True, max_length=255)),
                (
                    "repetition_number",
                    models.PositiveIntegerField(
                        blank=True,
                        help_text="Número da repetição (attempt_number) dentro da célula.",
                        null=True,
                    ),
                ),
                (
                    "peak_ram_mb",
                    models.FloatField(
                        blank=True, help_text="Pico de RAM observado durante a inferência, em MB.", null=True
                    ),
                ),
                (
                    "avg_cpu_percent",
                    models.FloatField(
                        blank=True, help_text="CPU% médio observado durante a inferência.", null=True
                    ),
                ),
                ("sample_count", models.PositiveIntegerField(default=0)),
                (
                    "sampling_interval_ms",
                    models.PositiveIntegerField(default=200, help_text="Intervalo entre amostras, em milissegundos."),
                ),
                (
                    "sampling_method",
                    models.CharField(
                        choices=[
                            ("docker_stats", "Docker stats"),
                            ("psutil_host", "Processo no host (psutil)"),
                            ("unavailable", "Indisponível"),
                        ],
                        default="unavailable",
                        max_length=20,
                    ),
                ),
                ("raw_samples", models.JSONField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
    ]
