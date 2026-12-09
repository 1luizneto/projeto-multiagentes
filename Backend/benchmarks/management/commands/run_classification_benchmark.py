import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from benchmarks.classification.experiment import capture_model_details, is_classification_benchmark
from benchmarks.classification.output import default_out_dir, format_summary
from benchmarks.classification.report import write_report
from benchmarks.models import BenchmarkConfig, BenchmarkStatus
from benchmarks.services import BenchmarkExecutor


class Command(BaseCommand):
    help = (
        "Executa o benchmark de classificação com o executor existente"
        " (containers restritos por perfil, cold/warm, timeout) e gera o"
        " relatório CSV da rodada. Precisa rodar onde o backend alcança o"
        " Docker e a rede edge-net — normalmente:"
        " docker compose exec backend python manage.py run_classification_benchmark ..."
    )

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)
        parser.add_argument("--out", default=None, help="Pasta do relatório (padrão: reports/<nome>/run-<n>).")
        parser.add_argument(
            "--skip-model-details", action="store_true",
            help="Não consulta quantização/formato dos modelos via `ollama show`.",
        )

    def handle(self, *args, **opts):
        try:
            benchmark = BenchmarkConfig.objects.get(name=opts["name"])
        except BenchmarkConfig.DoesNotExist as e:
            raise CommandError(f"Benchmark '{opts['name']}' não existe.") from e
        if not is_classification_benchmark(benchmark):
            raise CommandError("Este benchmark não foi criado por setup_classification_benchmark.")
        if benchmark.status == BenchmarkStatus.COMPLETED:
            self.stdout.write(self.style.WARNING(
                "Benchmark já concluído: esta execução cria uma nova rodada."
            ))

        details = {}
        if not opts["skip_model_details"]:
            self.stdout.write("Lendo quantização/formato dos modelos...")
            details = capture_model_details(benchmark.slm_models.all())

        self.stdout.write("Executando (pode levar bastante tempo em CPU)...")
        started = time.perf_counter()
        try:
            progress = BenchmarkExecutor().execute_all(benchmark)
        except RuntimeError as e:
            raise CommandError(str(e)) from e
        elapsed = time.perf_counter() - started
        self.stdout.write(f"Execução terminada em {elapsed / 60:.1f} min: {progress}")

        benchmark.refresh_from_db()
        out_dir = Path(opts["out"]) if opts["out"] else default_out_dir(benchmark)
        report = write_report(
            benchmark,
            out_dir,
            model_details=details,
            run_info={"duracao_total_s": round(elapsed, 1), "progresso": progress},
        )

        self.stdout.write("")
        self.stdout.write(format_summary(report["summary"]))
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(f"Relatório em {out_dir}"))
