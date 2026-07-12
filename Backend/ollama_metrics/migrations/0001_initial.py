import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("execucao_benchmark", "0002_alter_executionlog_profile"),
    ]

    operations = [
        migrations.CreateModel(
            name="OllamaMetric",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("model_name", models.CharField(help_text="Nome do modelo Ollama testado (ex: llama3:8b).", max_length=255)),
                ("repetition_number", models.PositiveIntegerField(help_text="Número da repetição dentro do benchmark (1, 2, 3...).")),
                ("total_duration_ns", models.BigIntegerField(blank=True, null=True)),
                ("load_duration_ns", models.BigIntegerField(blank=True, null=True)),
                ("prompt_eval_count", models.IntegerField(blank=True, null=True)),
                ("eval_count", models.IntegerField(blank=True, null=True)),
                ("eval_duration_ns", models.BigIntegerField(blank=True, null=True)),
                ("tokens_per_second", models.FloatField(blank=True, null=True)),
                ("ttft_ms", models.FloatField(blank=True, help_text="Time To First Token, em milissegundos.", null=True)),
                ("raw_response", models.JSONField(blank=True, null=True)),
                ("has_missing_fields", models.BooleanField(default=False, help_text="True se algum campo esperado veio ausente/null na resposta.")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "execution_log",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ollama_metrics",
                        to="execucao_benchmark.executionlog",
                    ),
                ),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
    ]