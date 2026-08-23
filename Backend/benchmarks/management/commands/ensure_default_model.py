import os

from django.core.management.base import BaseCommand

from benchmarks.models import SlmModel
from benchmarks.services import ModelFactory, OnDemandModelManager


class Command(BaseCommand):
    help = (
        "Garante o modelo padrão instalado (levanta o manager sob demanda,"
        " faz pull e registra no SQLite). Idempotente e não-fatal."
    )

    def handle(self, *args, **options):
        default_model = os.environ.get("OLLAMA_DEFAULT_MODEL", "llama3.2:1b")
        if ":" in default_model:
            name, tag = default_model.split(":", 1)
        else:
            name, tag = default_model, "latest"

        if SlmModel.objects.filter(
            name=name, tag=tag, is_downloaded=True
        ).exists():
            self.stdout.write(
                f"Pulado:  modelo padrão {default_model} já instalado."
            )
            return

        self.stdout.write(f"Provisionando modelo padrão: {default_model}...")
        try:
            manager = OnDemandModelManager()
            with manager.up() as svc:
                for _ in svc.pull_model(default_model):
                    pass
                ModelFactory(ollama_service=svc).create_ollama_model(default_model)
            self.stdout.write(
                self.style.SUCCESS(f"OK:  {default_model} instalado e registrado.")
            )
        except Exception as e:
            # Não-fatal: não deve impedir o backend de subir. O usuário pode
            # instalar pela tela de modelos depois.
            self.stderr.write(
                f"AVISO: falha ao provisionar {default_model} ({e})."
                " Instale pela tela de modelos."
            )
