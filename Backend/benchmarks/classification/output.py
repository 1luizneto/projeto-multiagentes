"""Pasta de saída dos relatórios e impressão do resumo no terminal."""

import os
import re
from pathlib import Path

from django.conf import settings

from benchmarks.models import BenchmarkConfig


def reports_root() -> Path:
    """`CLASSIFICATION_REPORTS_DIR` (no compose: /reports, montado em ./reports
    do repositório) ou `<Backend>/reports` ao rodar fora do Docker."""
    return Path(os.environ.get("CLASSIFICATION_REPORTS_DIR") or Path(settings.BASE_DIR) / "reports")


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "benchmark"


def default_out_dir(benchmark: BenchmarkConfig) -> Path:
    return reports_root() / slugify(benchmark.name) / f"run-{benchmark.current_run_number}"


def format_summary(summary: list[dict]) -> str:
    header = f"{'modelo':<30} {'perfil':<10} {'acur.':>6} {'F1':>6} {'inval.':>6} {'falhas':>6} {'warm p50 s':>10} {'cold s':>7} {'RAM MB':>7}"
    lines = [header, "-" * len(header)]

    def fmt(value, spec):
        return format(value, spec) if value is not None and value != "" else "-"

    for s in summary:
        lines.append(
            f"{s['modelo']:<30} {str(s['perfil']):<10}"
            f" {fmt(s['acuracia'], '6.3f'):>6} {fmt(s['f1_macro'], '6.3f'):>6}"
            f" {s['respostas_invalidas']:>6} {s['falhas'] + s['timeouts']:>6}"
            f" {fmt(s['latencia_warm_mediana_s'], '10.3f'):>10}"
            f" {fmt(s['latencia_cold_media_s'], '7.2f'):>7}"
            f" {fmt(s['pico_ram_mb_max'], '7.0f'):>7}"
        )
    return "\n".join(lines)
