from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ollama_metrics", "0002_resourceusagesample"),
    ]

    operations = [
        migrations.AddField(
            model_name="ollamametric",
            name="execution_id",
            field=models.CharField(
                blank=True,
                db_index=True,
                help_text="ID da Execution (benchmarks.Execution) — identifica a célula (model+prompt) desta chamada.",
                max_length=64,
                null=True,
            ),
        ),
    ]
