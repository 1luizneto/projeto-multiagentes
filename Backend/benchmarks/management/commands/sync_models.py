import os

from django.core.management.base import BaseCommand
from django.db.models import ProtectedError

from benchmarks.models import SlmModel
from benchmarks.services import ModelFactory, OnDemandModelManager


class Command(BaseCommand):
    help = (
        "Reconcilia o SQLite com os modelos realmente baixados no Ollama"
        " (fonte da verdade). Cria no banco o que está baixado e falta; remove"
        " (ou marca como não instalado, se houver histórico) o que está no banco"
        " mas não está baixado. Garante o modelo padrão. Idempotente e não-fatal."
    )

    def handle(self, *args, **options):
        default_model = os.environ.get("OLLAMA_DEFAULT_MODEL", "llama3.2:1b")
        try:
            manager = OnDemandModelManager()
            with manager.up() as svc:
                # 1. Garante o modelo padrão presente (pronto pra uso).
                if not svc.verify_model(default_model):
                    self.stdout.write(f"Baixando modelo padrão {default_model}...")
                    for _ in svc.pull_model(default_model):
                        pass

                # 2. Fonte da verdade: o que o Ollama REALMENTE tem no volume.
                installed = svc.list_models()
                factory = ModelFactory(ollama_service=svc)
                actual_refs: set[str] = set()
                for m in installed:
                    name = m.get("name") or m.get("model")
                    if not name:
                        continue
                    actual_refs.add(name)
                    # Baixado mas ausente/desatualizado no banco → cria/atualiza.
                    factory.create_ollama_model(name)

                # 3. No banco como baixado, mas não existe de fato → remover.
                for row in SlmModel.objects.filter(is_downloaded=True):
                    if row.get_ollama_reference() in actual_refs:
                        continue
                    ref = row.get_ollama_reference()
                    try:
                        row.delete()
                        self.stdout.write(f"Removido do banco (não baixado): {ref}")
                    except ProtectedError:
                        # Tem execuções (Execution.model é PROTECT): preserva a
                        # linha pro histórico, mas marca como não instalado.
                        row.is_downloaded = False
                        row.downloaded_at = None
                        row.save()
                        self.stdout.write(
                            f"Marcado como não instalado (tem histórico): {ref}"
                        )

            self.stdout.write(
                self.style.SUCCESS("Reconciliação de modelos concluída.")
            )
        except Exception as e:
            # Não-fatal: não deve impedir o backend de subir.
            self.stderr.write(f"AVISO: reconciliação de modelos falhou ({e}).")
