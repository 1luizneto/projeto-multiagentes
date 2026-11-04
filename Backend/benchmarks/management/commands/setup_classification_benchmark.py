from django.core.management.base import BaseCommand, CommandError

from benchmarks.classification.experiment import (
    DEFAULT_MODELS,
    DEFAULT_PROFILE,
    DEFAULT_TIMEOUT_SECONDS,
    GENERATION_SETTINGS,
    create_classification_benchmark,
    provision_models,
)


class Command(BaseCommand):
    help = (
        "Cria o benchmark de classificação de sentimento (B2W): 1 prompt com"
        " gabarito por avaliação, configuração de geração fixa, até 3 modelos"
        " e 1 perfil de hardware. Baixa os modelos que faltarem."
    )

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True, help="Nome do benchmark (único).")
        parser.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS))
        parser.add_argument("--profile", default=DEFAULT_PROFILE)
        parser.add_argument(
            "--limit", type=int, default=None,
            help="Usa só N itens balanceados da amostra (ex.: 30 para teste rápido).",
        )
        parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
        parser.add_argument("--num-predict", type=int, default=GENERATION_SETTINGS["num_predict"])
        parser.add_argument(
            "--no-pull", action="store_true",
            help="Não baixa modelos ausentes (falha se algum não estiver instalado).",
        )

    def handle(self, *args, **opts):
        try:
            benchmark = create_classification_benchmark(
                name=opts["name"],
                model_refs=opts["models"],
                profile_name=opts["profile"],
                limit=opts["limit"],
                timeout_seconds=opts["timeout"],
                generation_overrides={"num_predict": opts["num_predict"]},
                ensure_models=None if opts["no_pull"] else provision_models,
            )
        except ValueError as e:
            raise CommandError(str(e)) from e

        self.stdout.write(self.style.SUCCESS(f"Benchmark criado: {benchmark.name} ({benchmark.id})"))
        self.stdout.write(f"  itens: {benchmark.prompts.count()}")
        self.stdout.write(f"  modelos: {', '.join(str(m) for m in benchmark.slm_models.all())}")
        self.stdout.write(f"  perfil: {', '.join(p.name for p in benchmark.hardware_profiles.all())}")
        self.stdout.write(f"  execuções previstas: {benchmark.prompts.count() * benchmark.slm_models.count()}")
        self.stdout.write(
            f"Próximo passo: python manage.py run_classification_benchmark --name \"{benchmark.name}\""
        )
