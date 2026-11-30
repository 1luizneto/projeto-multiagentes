import csv
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from benchmarks.classification.planning import (
    ExhaustivePolicy,
    RacingPolicy,
    ReplayEnvironment,
    SuccessiveHalvingPolicy,
    simulate,
    summarize,
)


class Command(BaseCommand):
    help = (
        "Compara estratégias de planejamento (exaustivo, halving, racing)"
        " reproduzindo uma rodada exaustiva já gravada (execucoes.csv), sem"
        " rodar modelos. Grava simulacao.csv (por semente) e"
        " simulacao_resumo.csv (por estratégia) ao lado do arquivo de entrada."
    )

    def add_arguments(self, parser):
        parser.add_argument("execucoes", help="Caminho do execucoes.csv de uma rodada exaustiva.")
        parser.add_argument("--profile", default=None, help="Perfil a usar, se a rodada tiver mais de um.")
        parser.add_argument("--seeds", type=int, default=30, help="Quantas ordens de itens sortear (padrão 30).")
        parser.add_argument("--batch", type=int, default=20, help="Lote inicial (halving) e lote fixo (racing).")
        parser.add_argument("--min-items", type=int, default=40, help="Amostra mínima antes de o racing eliminar.")
        parser.add_argument("--out", default=None, help="Pasta de saída (padrão: a do execucoes.csv).")

    def handle(self, *args, **opts):
        path = Path(opts["execucoes"])
        if not path.exists():
            raise CommandError(f"Arquivo não encontrado: {path}")
        try:
            env = ReplayEnvironment.from_csv(path, opts["profile"])
        except ValueError as e:
            raise CommandError(str(e)) from e

        policies = [
            ExhaustivePolicy(),
            SuccessiveHalvingPolicy(initial_batch=opts["batch"]),
            RacingPolicy(batch=opts["batch"], min_items=opts["min_items"]),
        ]
        results = simulate(env, policies, range(opts["seeds"]))
        summary = summarize(results)

        out_dir = Path(opts["out"]) if opts["out"] else path.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        per_seed = [r.as_row() for r in results]
        _write_csv(out_dir / "simulacao.csv", per_seed)
        _write_csv(out_dir / "simulacao_resumo.csv", summary)
        (out_dir / "simulacao_decisoes.json").write_text(
            json.dumps(
                [{"estrategia": r.policy, "semente": r.seed, "decisoes": r.decisions} for r in results],
                ensure_ascii=False, indent=2,
            ),
            encoding="utf-8",
        )

        self.stdout.write(f"{len(env.models())} modelos × {len(env.items())} itens, {opts['seeds']} sementes")
        header = f"{'estratégia':<11} {'escolha ok':>10} {'perda média':>11} {'testes':>8} {'economia':>9} {'tempo s':>9}"
        self.stdout.write(header)
        self.stdout.write("-" * len(header))
        for s in summary:
            self.stdout.write(
                f"{s['estrategia']:<11} {s['taxa_escolha_correta']:>10.0%} {s['perda_acuracia_media']:>11.4f}"
                f" {s['testes_medio']:>8.0f} {s['economia_testes_pct_media']:>8.1f}% {s['tempo_inferencia_s_medio']:>9.0f}"
            )
        self.stdout.write(self.style.SUCCESS(f"Resultados em {out_dir}"))


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
