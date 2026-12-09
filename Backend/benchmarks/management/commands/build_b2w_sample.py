from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from benchmarks.classification import (
    DEFAULT_SAMPLE_PATH,
    LABELS,
    build_balanced_sample,
    file_sha256,
    write_sample,
)


class Command(BaseCommand):
    help = (
        "Regenera a amostra balanceada do B2W-Reviews01 a partir do CSV"
        " completo (https://github.com/americanas-tech/b2w-reviews01)."
        " Determinístico: mesma semente e mesmo arquivo de origem geram a"
        " mesma amostra."
    )

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, help="Caminho do B2W-Reviews01.csv completo.")
        parser.add_argument("--per-class", type=int, default=100)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument("--out", default=str(DEFAULT_SAMPLE_PATH))

    def handle(self, *args, **options):
        source = Path(options["source"])
        if not source.exists():
            raise CommandError(f"Arquivo não encontrado: {source}")
        try:
            items = build_balanced_sample(
                source, per_class=options["per_class"], seed=options["seed"]
            )
        except ValueError as e:
            raise CommandError(str(e)) from e

        out = Path(options["out"])
        write_sample(items, out)
        counts = {label: sum(1 for i in items if i.label == label) for label in LABELS}
        self.stdout.write(self.style.SUCCESS(f"Amostra gravada em {out} ({len(items)} itens)."))
        self.stdout.write(f"  por rótulo: {counts}")
        self.stdout.write(f"  sha256 origem:  {file_sha256(source)}")
        self.stdout.write(f"  sha256 amostra: {file_sha256(out)}")
