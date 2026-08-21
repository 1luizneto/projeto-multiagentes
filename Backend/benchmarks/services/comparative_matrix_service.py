"""
US-20c — Matriz Comparativa e Fronteira de Pareto (Dados).

Calcula, pra um benchmark, uma célula por combinação modelo x perfil de
hardware (agregando todos os prompts/repetições dessa combinação — mais
amplo que a "célula" de execução já usada em US-20a) com latência
(mediana), qualidade (nota média) e recurso (RAM pico), e sinaliza quais
combinações são Pareto-ótimas. Puramente leitura, nenhuma entidade nova.
Decisão de escopo (spec.md): só dados — nenhum gráfico/imagem é gerado
aqui, isso é responsabilidade do frontend. Ver
specs/020c-matriz-comparativa-pareto/.
"""

from typing import Any

from benchmarks.models import BenchmarkConfig, Execution, ExecutionStatus, ResponseEvaluation
from benchmarks.services.analytics_service import AnalyticsService


class ComparativeMatrixService:
    def build_matrix(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        """US1 (FR-001/FR-002/FR-003): monta a matriz comparativa — uma
        célula por combinação modelo x perfil presente no benchmark.
        `pareto_axes`/`pareto_optimal` ficam vazios/`None` nesta fase — o
        cálculo de Pareto é responsabilidade de `_apply_pareto` (US2)."""
        executions = list(
            benchmark.executions.select_related("model", "hardware_profile")
        )
        groups = AnalyticsService.group_executions_by_model_hardware(executions)

        cells = [
            self._build_cell(model_id, hardware_profile_id, group_executions)
            for (model_id, hardware_profile_id), group_executions in groups.items()
        ]

        return {
            "benchmark_id": str(benchmark.id),
            "pareto_axes": [],
            "cells": cells,
        }

    @staticmethod
    def _build_cell(
        model_id: Any, hardware_profile_id: Any, executions: list[Execution]
    ) -> dict[str, Any]:
        first = executions[0]
        base = {
            "model_id": str(model_id),
            "model_name": first.model.get_ollama_reference(),
            "hardware_profile_id": str(hardware_profile_id) if hardware_profile_id else None,
            "hardware_profile_name": (
                first.hardware_profile.name if hardware_profile_id else None
            ),
        }

        completed = [e for e in executions if e.status == ExecutionStatus.COMPLETED]
        if not completed:
            # FR-007: zero execuções concluídas -> sem dados, fora do Pareto.
            return {
                **base,
                "status": "sem_dados",
                "latency_seconds_median": None,
                "quality_score_mean": None,
                "resource_peak_ram_mb": None,
                "pareto_optimal": None,
            }

        stats = AnalyticsService.calculate_statistics(completed)
        # research.md item 4: sem amostra warm suficiente, latência fica
        # indisponível (não um 0.0 enganoso).
        latency = (
            stats["latency_seconds"]["median"]
            if stats["has_sufficient_warm_samples"]
            else None
        )

        execution_ids = [str(e.id) for e in completed]
        evaluations = ResponseEvaluation.objects.latest_per_execution(execution_ids)
        quality = (
            round(sum(e.score for e in evaluations.values()) / len(evaluations), 4)
            if evaluations
            else None
        )

        resource = AnalyticsService.aggregate_resource_usage(execution_ids)
        peak_ram_mb = resource["peak_ram_mb"] if resource["available"] else None

        return {
            **base,
            "status": "dados_disponiveis",
            "latency_seconds_median": latency,
            "quality_score_mean": quality,
            "resource_peak_ram_mb": peak_ram_mb,
            "pareto_optimal": None,
        }
