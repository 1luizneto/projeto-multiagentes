"""
US-21 — Comparar Benchmarks Distintos.

Orquestra a comparação de dois `BenchmarkConfig` salvos: métricas de
desempenho/recursos/qualidade/disco lado a lado (com indicação de qual
lado foi mais favorável em cada uma) e diferenças de configuração entre
os dois. Nenhum model novo, nenhuma migration — tudo computado sob
demanda a partir de dados já persistidos (ver
specs/021-comparar-benchmarks-distintos/).
"""

from typing import Any, Optional

from benchmarks.models import BenchmarkConfig, ExecutionStatus
from benchmarks.services.analytics_service import AnalyticsService


class BenchmarkComparisonService:
    def compare(
        self, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        self._validate(benchmark_a, benchmark_b)
        return {
            "benchmark_a": {"id": str(benchmark_a.id), "name": benchmark_a.name},
            "benchmark_b": {"id": str(benchmark_b.id), "name": benchmark_b.name},
            "metrics": {
                "performance": self._compare_performance(benchmark_a, benchmark_b),
            },
            "config_diff": self._diff_config(benchmark_a, benchmark_b),
        }

    # --- FR-007/FR-008/FR-009/FR-010: diferenças de configuração ---

    # Aspectos escalares comparados (FR-007) — (rótulo, getter a partir do
    # benchmark). Ordem estável, a mesma documentada em data-model.md.
    _SCALAR_ASPECTS = (
        ("number_of_executions", lambda b: b.number_of_executions),
        ("timeout_seconds", lambda b: b.timeout_seconds),
        ("generation_parameters.temperature", lambda b: b.generation_parameters.temperature),
        ("generation_parameters.seed", lambda b: b.generation_parameters.seed),
        ("generation_parameters.num_predict", lambda b: b.generation_parameters.num_predict),
        ("generation_parameters.num_ctx", lambda b: b.generation_parameters.num_ctx),
    )

    @classmethod
    def _diff_scalar_fields(
        cls, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> list[dict[str, Any]]:
        differences = []
        for aspect, getter in cls._SCALAR_ASPECTS:
            value_a = getter(benchmark_a)
            value_b = getter(benchmark_b)
            if value_a != value_b:
                differences.append({"aspect": aspect, "a": value_a, "b": value_b})
        return differences

    @staticmethod
    def _diff_sets(
        benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        models_a = {m.get_exact_version() for m in benchmark_a.slm_models.all()}
        models_b = {m.get_exact_version() for m in benchmark_b.slm_models.all()}
        profiles_a = {p.name for p in benchmark_a.hardware_profiles.all()}
        profiles_b = {p.name for p in benchmark_b.hardware_profiles.all()}

        def _split(set_a: set, set_b: set) -> dict[str, list[str]]:
            return {
                "common": sorted(set_a & set_b),
                "only_a": sorted(set_a - set_b),
                "only_b": sorted(set_b - set_a),
            }

        return {
            "models": _split(models_a, models_b),
            "hardware_profiles": _split(profiles_a, profiles_b),
        }

    @classmethod
    def _diff_config(
        cls, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        differences = cls._diff_scalar_fields(benchmark_a, benchmark_b)
        sets_diff = cls._diff_sets(benchmark_a, benchmark_b)

        # FR-010: idêntico só quando não há diferença escalar nenhuma E os
        # conjuntos de modelos/perfis são exatamente os mesmos dos dois lados.
        identical = (
            not differences
            and not sets_diff["models"]["only_a"]
            and not sets_diff["models"]["only_b"]
            and not sets_diff["hardware_profiles"]["only_a"]
            and not sets_diff["hardware_profiles"]["only_b"]
        )

        return {
            "identical": identical,
            "differences": differences,
            "models": sets_diff["models"],
            "hardware_profiles": sets_diff["hardware_profiles"],
        }

    @staticmethod
    def _validate(benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig) -> None:
        """FR-002/FR-004: recusa a comparação antes de montar métricas/diff
        (T017). "Não encontrado" (FR-003) e formato de parâmetro ficam na
        view (T018) — aqui os dois já chegam resolvidos como BenchmarkConfig."""
        if benchmark_a.pk == benchmark_b.pk:
            raise ValueError("Não é possível comparar um benchmark consigo mesmo.")

        for benchmark in (benchmark_a, benchmark_b):
            has_completed = benchmark.executions.filter(
                status=ExecutionStatus.COMPLETED
            ).exists()
            if not has_completed:
                raise ValueError(
                    f"O benchmark '{benchmark.name}' ({benchmark.pk}) ainda não"
                    " tem execuções concluídas para comparar."
                )

    @staticmethod
    def _favorable(
        value_a: Optional[float],
        value_b: Optional[float],
        higher_is_better: bool,
    ) -> Optional[str]:
        """
        FR-006/FR-006a: retorna qual lado teve o valor mais favorável
        ("a"/"b"), `"tie"` em empate, ou `None` quando qualquer um dos dois
        valores não está disponível — nunca elege vencedor com base em dado
        ausente/não-representativo (achado A1/U1 do /speckit-analyze).
        """
        if value_a is None or value_b is None:
            return None
        if value_a == value_b:
            return "tie"
        if higher_is_better:
            return "a" if value_a > value_b else "b"
        return "a" if value_a < value_b else "b"

    def _compare_performance(
        self, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        """FR-005/FR-006/FR-006a: métricas de desempenho lado a lado,
        reaproveitando AnalyticsService.calculate_statistics (US-14/17/13b)
        sem recalcular nada do zero."""
        stats_a = AnalyticsService.calculate_statistics(list(benchmark_a.executions.all()))
        stats_b = AnalyticsService.calculate_statistics(list(benchmark_b.executions.all()))

        # FR-006a: quando qualquer um dos dois lados não tem amostra warm
        # suficiente, o 0.0 que calculate_statistics já retorna pra
        # latência/throughput não é uma medição real — não pode decidir
        # favorito. success_rate/sample_size não são afetados.
        warm_a = stats_a["has_sufficient_warm_samples"]
        warm_b = stats_b["has_sufficient_warm_samples"]
        insufficient_warm_sample = not (warm_a and warm_b)

        def _favorable_perf(value_a, value_b, higher_is_better):
            if insufficient_warm_sample:
                return None
            return self._favorable(value_a, value_b, higher_is_better)

        return {
            "has_sufficient_warm_samples": {"a": warm_a, "b": warm_b},
            "latency_seconds_mean": {
                "a": stats_a["latency_seconds"]["mean"],
                "b": stats_b["latency_seconds"]["mean"],
                "favorable": _favorable_perf(
                    stats_a["latency_seconds"]["mean"],
                    stats_b["latency_seconds"]["mean"],
                    higher_is_better=False,
                ),
            },
            "latency_seconds_p95": {
                "a": stats_a["latency_seconds"]["p95"],
                "b": stats_b["latency_seconds"]["p95"],
                "favorable": _favorable_perf(
                    stats_a["latency_seconds"]["p95"],
                    stats_b["latency_seconds"]["p95"],
                    higher_is_better=False,
                ),
            },
            "throughput_tps_mean": {
                "a": stats_a["throughput_tps"]["mean"],
                "b": stats_b["throughput_tps"]["mean"],
                "favorable": _favorable_perf(
                    stats_a["throughput_tps"]["mean"],
                    stats_b["throughput_tps"]["mean"],
                    higher_is_better=True,
                ),
            },
            "success_rate": {
                "a": stats_a["success_rate"],
                "b": stats_b["success_rate"],
                # Não afetado pela regra FR-006a (sucesso é independente de
                # cold/warm — mesma decisão já tomada em calculate_statistics).
                "favorable": self._favorable(
                    stats_a["success_rate"], stats_b["success_rate"], higher_is_better=True
                ),
            },
            "sample_size": {
                "a": stats_a["sample_size"],
                "b": stats_b["sample_size"],
            },
        }
