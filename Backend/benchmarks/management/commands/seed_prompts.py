from django.core.management.base import BaseCommand

from benchmarks.models import TextPrompt

# 3 prompts de exemplo da biblioteca (benchmark_config=None), com gabarito
# em expected_response. Factuais curtos em PT-BR, adequados a um modelo 1B.
EXAMPLE_PROMPTS = [
    {
        "label": "Capital do Brasil",
        "text": "Qual é a capital do Brasil? Responda apenas com o nome da cidade.",
        "expected_response": "Brasília",
    },
    {
        "label": "Soma simples",
        "text": "Quanto é 7 + 5? Responda apenas com o número.",
        "expected_response": "12",
    },
    {
        "label": "Tradução curta",
        "text": "Traduza para o inglês a palavra 'cachorro'. Responda apenas com a tradução.",
        "expected_response": "dog",
    },
]


class Command(BaseCommand):
    help = "Cria 3 prompts de exemplo (biblioteca) com gabarito (idempotente)"

    def handle(self, *args, **options):
        for data in EXAMPLE_PROMPTS:
            # Prompts de biblioteca: benchmark_config=None. unique_together é
            # (label, benchmark_config), então (label, None) identifica o
            # registro de biblioteca de forma idempotente.
            obj, created = TextPrompt.objects.get_or_create(
                label=data["label"],
                benchmark_config=None,
                defaults={
                    "text": data["text"],
                    "expected_response": data["expected_response"],
                },
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Criado:  {obj.label}"))
            else:
                self.stdout.write(f"Pulado:  {obj.label} (já existe)")
