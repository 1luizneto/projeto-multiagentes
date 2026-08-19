from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("benchmarks", "0005_alter_execution_status"),
    ]

    operations = [
        migrations.AddField(
            model_name="benchmarkconfig",
            name="timeout_seconds",
            field=models.PositiveIntegerField(
                default=120,
                help_text="Tempo máximo (em segundos) que uma inferência pode levar antes de ser abortada e marcada como TIMEOUT.",
            ),
        ),
    ]