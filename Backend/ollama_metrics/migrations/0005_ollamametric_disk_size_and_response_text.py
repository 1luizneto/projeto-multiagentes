from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ollama_metrics", "0004_resourceusagesample_clock_temp_throttling"),
    ]

    operations = [
        migrations.AddField(
            model_name="ollamametric",
            name="model_disk_size_bytes",
            field=models.BigIntegerField(
                blank=True,
                help_text="Tamanho do modelo em disco, em bytes, consultado via 'ollama list'.",
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="ollamametric",
            name="generated_response_text",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Texto completo gerado pelo modelo nesta repetição.",
            ),
        ),
    ]