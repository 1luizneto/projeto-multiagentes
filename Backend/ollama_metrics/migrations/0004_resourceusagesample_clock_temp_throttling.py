from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ollama_metrics", "0003_ollamametric_execution_id"),
    ]

    operations = [
        migrations.AddField(
            model_name="resourceusagesample",
            name="avg_cpu_freq_mhz",
            field=models.FloatField(blank=True, help_text="Frequência média da CPU durante a inferência, em MHz.", null=True),
        ),
        migrations.AddField(
            model_name="resourceusagesample",
            name="min_cpu_freq_mhz",
            field=models.FloatField(blank=True, help_text="Menor frequência da CPU observada durante a inferência, em MHz (indício de throttling).", null=True),
        ),
        migrations.AddField(
            model_name="resourceusagesample",
            name="avg_temperature_celsius",
            field=models.FloatField(blank=True, help_text="Temperatura média da CPU durante a inferência, em °C.", null=True),
        ),
        migrations.AddField(
            model_name="resourceusagesample",
            name="max_temperature_celsius",
            field=models.FloatField(blank=True, help_text="Temperatura máxima da CPU observada durante a inferência, em °C.", null=True),
        ),
        migrations.AddField(
            model_name="resourceusagesample",
            name="throttling_suspected",
            field=models.BooleanField(default=False, help_text="True se há indícios de throttling térmico (queda de clock e/ou temperatura alta) durante a amostra."),
        ),
        migrations.AddField(
            model_name="resourceusagesample",
            name="throttling_reason",
            field=models.CharField(blank=True, help_text="Motivo(s) do throttling suspeito, ex: 'queda_de_clock,temperatura_alta'.", max_length=100),
        ),
    ]