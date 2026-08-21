import math
import statistics
from typing import Any

from ollama_metrics.models import ResourceUsageSample


class AnalyticsService:
    @staticmethod
    def calculate_mean_time(times: list[float]) -> float:
        valid_times = [t for t in times if t is not None and t > 0]
        if not valid_times:
            return 0.0
        return round(statistics.mean(valid_times), 4)

    @staticmethod
    def calculate_standard_deviation(values: list[float]) -> float:
        valid_values = [v for v in values if v is not None]
        if len(valid_values) < 2:
            return 0.0
        return round(statistics.stdev(valid_values), 4)

    @staticmethod
    def calculate_confidence_interval(
        values: list[float], z_score: float = 1.96
    ) -> dict[str, float]:
        """Calcula o intervalo de confiança de 95% para a média."""
        valid_values = [v for v in values if v is not None]
        n = len(valid_values)
        if n < 2:
            mean_val = valid_values[0] if n == 1 else 0.0
            return {
                "lower_bound": mean_val,
                "upper_bound": mean_val,
                "margin_of_error": 0.0,
            }

        mean_val = statistics.mean(valid_values)
        stdev_val = statistics.stdev(valid_values)
        margin = z_score * (stdev_val / math.sqrt(n))

        return {
            "lower_bound": round(mean_val - margin, 4),
            "upper_bound": round(mean_val + margin, 4),
            "margin_of_error": round(margin, 4),
        }

    @staticmethod
    def calculate_tokens_per_second(
        tokens: int | None, time_seconds: float | None
    ) -> float:
        if not tokens or not time_seconds or time_seconds <= 0:
            return 0.0
        return round(tokens / time_seconds, 2)

    @staticmethod
    def analyze_response_quality(
        generated: str | None, expected: str | None
    ) -> dict[str, Any]:
        if not generated:
            return {
                "exact_match": False,
                "contains_expected": False,
                "jaccard_similarity": 0.0,
            }

        gen_clean = generated.strip().lower()

        if not expected or not expected.strip():
            return {
                "exact_match": None,
                "contains_expected": None,
                "jaccard_similarity": None,
                "generated_length": len(gen_clean),
            }

        exp_clean = expected.strip().lower()
        gen_words = set(gen_clean.split())
        exp_words = set(exp_clean.split())

        intersection = gen_words.intersection(exp_words)
        union = gen_words.union(exp_words)
        jaccard = len(intersection) / len(union) if union else 0.0

        return {
            "exact_match": gen_clean == exp_clean,
            "contains_expected": exp_clean in gen_clean,
            "jaccard_similarity": round(jaccard, 4),
        }

    @staticmethod
    def mann_whitney_u(times_a: list[float], times_b: list[float]) -> dict[str, Any]:
        """020b (US1/US2, FR-001/FR-002/FR-003): teste não-paramétrico de
        Mann-Whitney U comparando duas amostras de latência, implementado
        com stdlib (sem scipy/numpy — research.md item 1). P-valor via
        aproximação normal (padrão da área, sem correção de empates por
        ora — research.md item 2). Tamanho de efeito: correlação
        rank-biserial. Pré-condição: `len(times_a) >= 2 and len(times_b)
        >= 2` (chamador garante isso, ver data-model.md)."""
        n1, n2 = len(times_a), len(times_b)

        # Combina as duas amostras, ordena e atribui rank médio em caso de
        # empate (research.md item 1).
        combined = sorted(
            [(t, "a") for t in times_a] + [(t, "b") for t in times_b],
            key=lambda pair: pair[0],
        )
        ranks = [0.0] * len(combined)
        i = 0
        while i < len(combined):
            j = i
            while j < len(combined) and combined[j][0] == combined[i][0]:
                j += 1
            avg_rank = (i + 1 + j) / 2.0  # ranks (i+1)..j, 1-indexados
            for k in range(i, j):
                ranks[k] = avg_rank
            i = j

        r1 = sum(rank for (_, group), rank in zip(combined, ranks) if group == "a")
        u1 = r1 - n1 * (n1 + 1) / 2
        u2 = n1 * n2 - u1
        u = min(u1, u2)

        mean_u = n1 * n2 / 2
        std_u = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
        z = (u - mean_u) / std_u if std_u > 0 else 0.0
        # CDF normal padrão via math.erf — sem scipy.stats.norm.
        normal_cdf = 0.5 * (1 + math.erf(abs(z) / math.sqrt(2)))
        p_value = min(2 * (1 - normal_cdf), 1.0)

        effect_size = (1 - (2 * u) / (n1 * n2)) if n1 * n2 else 0.0

        return {
            "statistic": round(u, 4),
            "p_value": round(p_value, 4),
            "effect_size": round(effect_size, 4),
            "significant": p_value < 0.05,
        }

    @staticmethod
    def get_warm_latencies(executions: list[Any]) -> list[float]:
        """020b (Foundational): extrai só os tempos de latência (segundos)
        das execuções `COMPLETED` e warm (não-cold-start) — o mesmo filtro
        que `calculate_statistics()` já aplicava internamente pra montar
        `times`, agora reaproveitável por quem precisa da amostra crua
        (não só do agregado), como `mann_whitney_u()` (US-20b)."""
        times = []
        for e in executions:
            status = (
                getattr(e, "status", None)
                if not isinstance(e, dict)
                else e.get("status")
            )
            if status != "COMPLETED":
                continue
            is_cold = (
                getattr(e, "is_cold_start", None)
                if not isinstance(e, dict)
                else e.get("is_cold_start")
            )
            if is_cold is not False:
                continue
            t = (
                getattr(e, "response_time", None)
                if not isinstance(e, dict)
                else e.get("response_time")
            )
            if t and t > 0:
                times.append(t)
        return times

    @classmethod
    def calculate_statistics(cls, executions: list[Any]) -> dict[str, Any]:
        if not executions:
            return {"error": "Nenhuma execução fornecida para análise."}

        total_runs = len(executions)
        successful_runs = []

        for e in executions:
            status = (
                getattr(e, "status", None)
                if not isinstance(e, dict)
                else e.get("status")
            )
            if status == "COMPLETED":
                successful_runs.append(e)

        # US-13b (FR-006/FR-006a): a amostra principal de latência/throughput
        # exclui execuções de cold start — só warm entra em times/tps_list.
        # successful_runs (acima) continua intacto para sample_size/
        # successful_executions/success_rate, que não distinguem cold/warm.
        def _is_cold_start(e: Any) -> Any:
            return (
                getattr(e, "is_cold_start", None)
                if not isinstance(e, dict)
                else e.get("is_cold_start")
            )

        warm_runs = [e for e in successful_runs if _is_cold_start(e) is False]

        # 020b: times agora vem do helper reaproveitável (mesmo filtro de
        # antes: COMPLETED + warm + response_time válido).
        times = cls.get_warm_latencies(warm_runs)
        tps_list = []

        for e in warm_runs:
            t = (
                getattr(e, "response_time", None)
                if not isinstance(e, dict)
                else e.get("response_time")
            )
            tok = (
                getattr(e, "generated_tokens", None)
                if not isinstance(e, dict)
                else e.get("generated_tokens")
            )
            if t and t > 0 and tok:
                tps_list.append(tok / t)

        p95_time = 0.0
        if len(times) >= 2:
            sorted_times = sorted(times)
            idx = int(math.ceil(0.95 * len(sorted_times))) - 1
            p95_time = sorted_times[max(0, min(idx, len(sorted_times) - 1))]
        elif times:
            p95_time = times[0]

        # 020a (FR-001/FR-002): mediana e IQR, representando a distribuição
        # em vez de um número único (mean é sensível a outliers, mediana não).
        median_time = 0.0
        q1_time = 0.0
        q3_time = 0.0
        if len(times) >= 2:
            median_time = statistics.median(times)
            q1_time, _, q3_time = statistics.quantiles(times, n=4)
        elif times:
            median_time = q1_time = q3_time = times[0]

        return {
            "sample_size": total_runs,
            "successful_executions": len(successful_runs),
            "success_rate": (
                round((len(successful_runs) / total_runs) * 100, 2)
                if total_runs > 0
                else 0.0
            ),
            "latency_seconds": {
                "median": round(median_time, 4),
                "iqr": round(q3_time - q1_time, 4),
                "q1": round(q1_time, 4),
                "q3": round(q3_time, 4),
                "p95": round(p95_time, 4),
                "mean": cls.calculate_mean_time(times),
                "std_dev": cls.calculate_standard_deviation(times),
                "min": round(min(times), 4) if times else 0.0,
                "max": round(max(times), 4) if times else 0.0,
                "confidence_interval_95": cls.calculate_confidence_interval(
                    times
                ),
            },
            "throughput_tps": {
                "mean": (
                    round(statistics.mean(tps_list), 2) if tps_list else 0.0
                ),
                "max": round(max(tps_list), 2) if tps_list else 0.0,
            },
            # US-13b (FR-006/FR-008): quantas execuções bem-sucedidas foram
            # excluídas da amostra acima por serem cold start, quantas
            # sobraram (warm) e se há amostra warm suficiente — quando
            # False, latency_seconds/throughput_tps acima ficam zerados,
            # mas esse flag deixa explícito que não é uma medição real.
            "cold_start_count": len(successful_runs) - len(warm_runs),
            "warm_sample_size": len(warm_runs),
            "has_sufficient_warm_samples": len(warm_runs) > 0,
        }

    @staticmethod
    def group_executions_by_cell(
        executions: list[Any],
    ) -> dict[tuple[Any, Any, Any], list[Any]]:
        """020a (US1, FR-004): agrupa execuções pela chave de "célula" usada
        desde a US-10 (modelo x perfil de hardware x prompt). hardware_profile_id
        pode ser None (perfil excluído após o fato, US-03) — forma uma
        célula própria normalmente, não é um caso de erro."""
        groups: dict[tuple[Any, Any, Any], list[Any]] = {}
        for execution in executions:
            key = (
                execution.model_id,
                execution.hardware_profile_id,
                execution.prompt_id,
            )
            groups.setdefault(key, []).append(execution)
        return groups

    @staticmethod
    def group_executions_by_model_hardware(
        executions: list[Any],
    ) -> dict[tuple[Any, Any], list[Any]]:
        """020c (Foundational, FR-001): agrupa execuções pela combinação
        modelo x perfil de hardware — mais ampla que a "célula" de
        `group_executions_by_cell` (US-20a), que inclui `prompt_id`.
        Agrega todos os prompts e repetições de uma mesma combinação numa
        única chave, base da "célula da matriz comparativa" (US-20c)."""
        groups: dict[tuple[Any, Any], list[Any]] = {}
        for execution in executions:
            key = (execution.model_id, execution.hardware_profile_id)
            groups.setdefault(key, []).append(execution)
        return groups

    @staticmethod
    def aggregate_resource_usage(execution_ids: list[str]) -> dict[str, Any]:
        """
        US-21 (T023): agrega RAM/CPU/clock/temperatura de UM benchmark a
        partir das `ResourceUsageSample` das suas execuções (US-15/15b).
        Chamado uma vez por benchmark — quem combina os dois lados numa
        comparação é `BenchmarkComparisonService._compare_resources`.
        """
        samples = list(
            ResourceUsageSample.objects.filter(
                execution_id__in=execution_ids
            ).exclude(sampling_method=ResourceUsageSample.SamplingMethod.UNAVAILABLE)
        )
        if not samples:
            return {"available": False}

        ram_values = [s.peak_ram_mb for s in samples if s.peak_ram_mb is not None]
        cpu_values = [s.avg_cpu_percent for s in samples if s.avg_cpu_percent is not None]
        freq_values = [s.avg_cpu_freq_mhz for s in samples if s.avg_cpu_freq_mhz is not None]
        temp_values = [
            s.avg_temperature_celsius for s in samples if s.avg_temperature_celsius is not None
        ]

        return {
            "available": True,
            "peak_ram_mb": max(ram_values) if ram_values else None,
            "avg_cpu_percent": (
                round(statistics.mean(cpu_values), 2) if cpu_values else None
            ),
            "avg_cpu_freq_mhz": (
                round(statistics.mean(freq_values), 2) if freq_values else None
            ),
            "avg_temperature_celsius": (
                round(statistics.mean(temp_values), 2) if temp_values else None
            ),
            "throttling_suspected": any(s.throttling_suspected for s in samples),
        }

