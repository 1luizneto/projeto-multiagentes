"""
US-21 — Comparar Benchmarks Distintos.

Orquestra a comparação de dois `BenchmarkConfig` salvos: métricas de
desempenho/recursos/qualidade/disco lado a lado (com indicação de qual
lado foi mais favorável em cada uma) e diferenças de configuração entre
os dois. Nenhum model novo, nenhuma migration — tudo computado sob
demanda a partir de dados já persistidos (ver
specs/021-comparar-benchmarks-distintos/).
"""

import statistics
from typing import Any, Optional

from benchmarks.models import BenchmarkConfig, ExecutionStatus, ResponseEvaluation
from benchmarks.services.analytics_service import AnalyticsService
from ollama_metrics.models import OllamaMetric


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
                "resources": self._compare_resources(benchmark_a, benchmark_b),
                "quality": self._compare_quality(benchmark_a, benchmark_b),
                "disk": self._compare_disk(benchmark_a, benchmark_b),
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
        # Nome legível (name:tag, ex.: "llama3.2:1b") em vez do digest exato
        # (name@sha256:...), para exibição na tela/PDF de comparação.
        models_a = {m.get_ollama_reference() for m in benchmark_a.slm_models.all()}
        models_b = {m.get_ollama_reference() for m in benchmark_b.slm_models.all()}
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
            # 011c (FR-006): só a rodada atual — uma rodada atual ainda sem
            # nenhuma COMPLETED recusa a comparação, mesmo com rodada
            # anterior completa.
            has_completed = benchmark.current_run_executions.filter(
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
        # 011c (FR-006): só a rodada atual de cada benchmark.
        executions_a = list(benchmark_a.current_run_executions)
        executions_b = list(benchmark_b.current_run_executions)
        stats_a = AnalyticsService.calculate_statistics(executions_a)
        stats_b = AnalyticsService.calculate_statistics(executions_b)

        # FR-006a: quando qualquer um dos dois lados não tem amostra warm
        # suficiente, o 0.0 que calculate_statistics já retorna pra
        # latência/throughput não é uma medição real — não pode decidir
        # favorito. success_rate/sample_size não são afetados.
        warm_a = stats_a["has_sufficient_warm_samples"]
        warm_b = stats_b["has_sufficient_warm_samples"]
        insufficient_warm_sample = not (warm_a and warm_b)

        # 020b (US1, FR-001/FR-006): teste de Mann-Whitney U na latência.
        # Gate correto é len >= 2 de cada lado — has_sufficient_warm_samples
        # sozinho é só len > 0 e NÃO basta (achado I1 do /speckit-analyze).
        times_a = AnalyticsService.get_warm_latencies(executions_a)
        times_b = AnalyticsService.get_warm_latencies(executions_b)
        if len(times_a) >= 2 and len(times_b) >= 2:
            mw_result = AnalyticsService.mann_whitney_u(times_a, times_b)
            # 020b (US3, FR-004/FR-005): descrição em termos práticos —
            # reaproveita a mediana já calculada em calculate_statistics()
            # (research.md item 4), não recalcula do zero. Quando NÃO
            # significativo, mensagem explícita em vez de `null` — informa
            # ativamente que não há diferença detectável (achado U1 do
            # /speckit-analyze), sem afirmar superioridade nenhuma (FR-005).
            if mw_result["significant"]:
                median_a = stats_a["latency_seconds"]["median"]
                median_b = stats_b["latency_seconds"]["median"]
                if median_a <= median_b:
                    faster, slower, ratio = benchmark_a.name, benchmark_b.name, median_b / median_a
                else:
                    faster, slower, ratio = benchmark_b.name, benchmark_a.name, median_a / median_b
                practical_difference = (
                    f"{faster} é {round(ratio, 1)}× mais rápido que {slower} na mediana"
                )
            else:
                practical_difference = "Sem diferença estatisticamente detectável na latência"
            latency_statistical_test = {
                "available": True,
                **mw_result,
                "practical_difference": practical_difference,
            }
        else:
            latency_statistical_test = {
                "available": False,
                "practical_difference": None,
                "statistic": None,
                "p_value": None,
                "effect_size": None,
                "significant": None,
            }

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
            # 020b: campo aditivo — nunca influencia o `favorable` acima
            # (decisão de /speckit-clarify, FR-007).
            "latency_statistical_test": latency_statistical_test,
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

    @staticmethod
    def _execution_ids(benchmark: BenchmarkConfig) -> list[str]:
        # 011c (FR-006): só a rodada atual.
        return [str(pk) for pk in benchmark.current_run_executions.values_list("id", flat=True)]

    def _compare_resources(
        self, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        """FR-005a: RAM/CPU/clock/temperatura lado a lado. Disponibilidade
        é por lado (`available_a`/`available_b`, achado A1 do
        /speckit-analyze) — cada chamada de `aggregate_resource_usage` é de
        UM benchmark; a combinação dos dois acontece aqui."""
        res_a = AnalyticsService.aggregate_resource_usage(self._execution_ids(benchmark_a))
        res_b = AnalyticsService.aggregate_resource_usage(self._execution_ids(benchmark_b))
        available_a = res_a["available"]
        available_b = res_b["available"]

        def _entry(field: str, higher_is_better: bool) -> dict[str, Any]:
            value_a = res_a.get(field) if available_a else None
            value_b = res_b.get(field) if available_b else None
            return {
                "a": value_a,
                "b": value_b,
                "favorable": self._favorable(value_a, value_b, higher_is_better),
            }

        return {
            "available_a": available_a,
            "available_b": available_b,
            "peak_ram_mb": _entry("peak_ram_mb", higher_is_better=False),
            "avg_cpu_percent": _entry("avg_cpu_percent", higher_is_better=False),
            # Menos throttling (clock mais alto/estável) é favorável.
            "avg_cpu_freq_mhz": _entry("avg_cpu_freq_mhz", higher_is_better=True),
            "avg_temperature_celsius": _entry("avg_temperature_celsius", higher_is_better=False),
            "throttling_suspected": {
                "a": res_a.get("throttling_suspected") if available_a else None,
                "b": res_b.get("throttling_suspected") if available_b else None,
            },
        }

    def _compare_quality(
        self, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        """US-22 (FR-010/FR-011): qualidade real do juiz de IA lado a lado
        — `ResponseEvaluation` (avaliação corrente por execução) em vez do
        proxy ingênuo de sobreposição de texto (removido, research.md
        Decisão 6). Mesma regra de disponibilidade por lado do
        `_compare_resources`: `available_a`/`available_b` refletem se há
        pelo menos uma avaliação corrente naquele benchmark."""
        current_a = ResponseEvaluation.objects.latest_per_execution(
            self._execution_ids(benchmark_a)
        )
        current_b = ResponseEvaluation.objects.latest_per_execution(
            self._execution_ids(benchmark_b)
        )
        available_a = bool(current_a)
        available_b = bool(current_b)

        avg_a = (
            round(statistics.mean(e.score for e in current_a.values()), 4)
            if available_a
            else None
        )
        avg_b = (
            round(statistics.mean(e.score for e in current_b.values()), 4)
            if available_b
            else None
        )

        return {
            "available_a": available_a,
            "available_b": available_b,
            "avg_score": {
                "a": avg_a,
                "b": avg_b,
                "favorable": self._favorable(avg_a, avg_b, higher_is_better=True),
            },
        }

    @staticmethod
    def _model_disk_sizes(benchmark: BenchmarkConfig) -> dict[str, int]:
        """Tamanho em disco mais recente por modelo (US-16), a partir dos
        `OllamaMetric` das execuções deste benchmark."""
        # 011c (FR-006, achado F1 do /speckit-analyze): ponto de leitura
        # distinto de _execution_ids() — precisa do mesmo filtro por rodada.
        execution_ids = [
            str(pk) for pk in benchmark.current_run_executions.values_list("id", flat=True)
        ]
        metrics = (
            OllamaMetric.objects.filter(
                execution_id__in=execution_ids, model_disk_size_bytes__isnull=False
            )
            .order_by("model_name", "-created_at")
        )
        sizes: dict[str, int] = {}
        for metric in metrics:
            sizes.setdefault(metric.model_name, metric.model_disk_size_bytes)
        return sizes

    def _compare_disk(
        self, benchmark_a: BenchmarkConfig, benchmark_b: BenchmarkConfig
    ) -> dict[str, Any]:
        """FR-005c: tamanho em disco por modelo — sem `favorable` (não há
        direção de "melhor" pra tamanho em disco, FR-006)."""
        sizes_a = self._model_disk_sizes(benchmark_a)
        sizes_b = self._model_disk_sizes(benchmark_b)
        model_names = sorted(set(sizes_a) | set(sizes_b))

        return {
            "models": [
                {"model_name": name, "a": sizes_a.get(name), "b": sizes_b.get(name)}
                for name in model_names
            ]
        }
