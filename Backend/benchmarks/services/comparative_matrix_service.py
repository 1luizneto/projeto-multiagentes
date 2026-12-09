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

from benchmarks.classification.labels import LABELS, normalize_prediction
from benchmarks.models import BenchmarkConfig, Execution, ExecutionStatus, ResponseEvaluation
from benchmarks.services.analytics_service import AnalyticsService


def classification_accuracy(executions: list[Execution]) -> float | None:
    """Acurácia determinística quando o benchmark é de classificação, isto é,
    quando todo gabarito é um rótulo de `LABELS`. Resposta que não vira
    exatamente um rótulo conta como erro (mesma regra do relatório CSV).
    Retorna None se não for classificação."""
    if not executions:
        return None
    expected = [e.prompt.expected_response for e in executions]
    if not all(label in LABELS for label in expected):
        return None
    correct = sum(
        1
        for e, label in zip(executions, expected)
        if normalize_prediction(e.generated_response) == label
    )
    return round(correct / len(executions), 4)


class ComparativeMatrixService:
    # Eixo -> chave da métrica na célula, e se "menor é melhor" (research.md
    # item 2) — latência e recurso são "menor é melhor"; qualidade é "maior
    # é melhor".
    _AXIS_METRIC_KEYS = {
        "latencia": "latency_seconds_median",
        "qualidade": "quality_score_mean",
        "recurso": "resource_peak_ram_mb",
    }
    _LOWER_IS_BETTER = {"latencia", "recurso"}

    def build_matrix(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        """US1 (FR-001/FR-002/FR-003) + US2 (FR-004/FR-005/FR-006/FR-008):
        monta a matriz comparativa — uma célula por combinação modelo x
        perfil presente no benchmark — e sinaliza quais são Pareto-ótimas."""
        # 011c (FR-006): só a rodada atual — nunca mistura com rodadas
        # anteriores de uma reexecução.
        executions = list(
            benchmark.current_run_executions.select_related("model", "hardware_profile", "prompt")
        )
        groups = AnalyticsService.group_executions_by_model_hardware(executions)

        cells = [
            self._build_cell(model_id, hardware_profile_id, group_executions)
            for (model_id, hardware_profile_id), group_executions in groups.items()
        ]
        pareto_axes = self._apply_pareto(cells)

        return {
            "benchmark_id": str(benchmark.id),
            "pareto_axes": pareto_axes,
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
                "quality_source": None,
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
        # Classificação com gabarito: a qualidade é a acurácia exata, não a
        # nota do LLM juiz. Nos demais benchmarks, segue a nota média do juiz.
        quality = classification_accuracy(completed)
        quality_source = "acuracia" if quality is not None else None
        if quality is None and evaluations:
            quality = round(sum(e.score for e in evaluations.values()) / len(evaluations), 4)
            quality_source = "juiz"

        resource = AnalyticsService.aggregate_resource_usage(execution_ids)
        peak_ram_mb = resource["peak_ram_mb"] if resource["available"] else None

        return {
            **base,
            "status": "dados_disponiveis",
            "latency_seconds_median": latency,
            "quality_score_mean": quality,
            "quality_source": quality_source,
            "resource_peak_ram_mb": peak_ram_mb,
            "pareto_optimal": None,
        }

    @classmethod
    def _apply_pareto(cls, cells: list[dict[str, Any]]) -> list[str]:
        """US2 (FR-004/FR-005/FR-006): decide os eixos (2 ou 3, research.md
        item 3) e marca `pareto_optimal` em cada célula, em memória
        (mutação direta dos dicts já montados por `_build_cell`). Só
        participam do cálculo as células com todos os eixos escolhidos
        disponíveis (research.md item 4, generalizado além da qualidade) —
        as demais ficam com `pareto_optimal: None` (fora do cálculo, nunca
        `False`)."""
        axes = cls._determine_axes(cells)

        for cell in cells:
            if not cls._participates(cell, axes):
                cell["pareto_optimal"] = None
                continue
            dominated = any(
                other is not cell
                and cls._participates(other, axes)
                and cls._dominates(other, cell, axes)
                for other in cells
            )
            cell["pareto_optimal"] = not dominated

        return axes

    @classmethod
    def _determine_axes(cls, cells: list[dict[str, Any]]) -> list[str]:
        has_quality = any(
            cell["status"] == "dados_disponiveis" and cell["quality_score_mean"] is not None
            for cell in cells
        )
        if has_quality:
            return ["latencia", "qualidade", "recurso"]
        return ["latencia", "recurso"]

    @classmethod
    def _participates(cls, cell: dict[str, Any], axes: list[str]) -> bool:
        if cell["status"] != "dados_disponiveis":
            return False
        return all(cell[cls._AXIS_METRIC_KEYS[axis]] is not None for axis in axes)

    @classmethod
    def _goodness(cls, cell: dict[str, Any], axis: str) -> float:
        value = cell[cls._AXIS_METRIC_KEYS[axis]]
        return -value if axis in cls._LOWER_IS_BETTER else value

    @classmethod
    def _dominates(cls, a: dict[str, Any], b: dict[str, Any], axes: list[str]) -> bool:
        """`a` domina `b`: ao menos tão boa quanto `b` em todos os eixos, e
        estritamente melhor em pelo menos um (dominância estrita — um
        empate exato em todos os eixos NÃO é dominância, research.md
        item 2 / FR-008)."""
        at_least_as_good = all(
            cls._goodness(a, axis) >= cls._goodness(b, axis) for axis in axes
        )
        strictly_better_somewhere = any(
            cls._goodness(a, axis) > cls._goodness(b, axis) for axis in axes
        )
        return at_least_as_good and strictly_better_somewhere
