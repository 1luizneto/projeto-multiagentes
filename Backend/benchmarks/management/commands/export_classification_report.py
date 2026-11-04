from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from benchmarks.classification.experiment import is_classification_benchmark
from benchmarks.classification.output import default_out_dir, format_summary
from benchmarks.classification.report import write_report
from benchmarks.models import BenchmarkConfig


class Command(BaseCommand):
    help = "Regera o relatório CSV da rodada atual de um benchmark de classificação (sem executar nada)."

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)
        parser.add_argument("--out", default=None)

    def handle(self, *args, **opts):
        try:
            benchmark = BenchmarkConfig.objects.get(name=opts["name"])
        except BenchmarkConfig.DoesNotExist as e:
            raise CommandError(f"Benchmark '{opts['name']}' não existe.") from e
        if not is_classification_benchmark(benchmark):
            raise CommandError("Este benchmark não foi criado por setup_classification_benchmark.")

        out_dir = Path(opts["out"]) if opts["out"] else default_out_dir(benchmark)
        report = write_report(benchmark, out_dir)
        self.stdout.write(format_summary(report["summary"]))
        self.stdout.write(self.style.SUCCESS(f"Relatório em {out_dir}"))
