from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("ollama_metrics", "0004_alter_ollamametric_execution_log"),
        ("ollama_metrics", "0005_ollamametric_disk_size_and_response_text"),
    ]

    operations = []