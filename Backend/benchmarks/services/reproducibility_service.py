"""
RNF-02 (US3) — Verificação de reprodutibilidade.

Compara duas rodadas (`run_number`, 011c) do MESMO benchmark em duas etapas
(specs/rnf01-02-desempenho-reprodutibilidade/research.md, Decisão 7):

1. Gate de configuração-base (FR-009/FR-013), bloqueante: modelos, perfis,
   prompts e parâmetros de geração efetivamente usados em cada rodada
   precisam ser iguais. Um benchmark pode ser editado entre rodadas, então
   "mesmo benchmark" não basta — compara-se o que cada rodada registrou.
2. Comparação de resultado, só se o gate passar: equivalência estatística de
   latência reaproveitando o Mann-Whitney U de US-20b (FR-010) e divergência
   de versão Docker/Ollama, apenas informativa (FR-011).

Nada é persistido — calculado sob demanda, como BenchmarkComparisonService.
"""

import logging
from typing import Any, Optional

from benchmarks.models import (
    BenchmarkConfig,
    ExecutionStatus,
    RunEnvironmentSnapshot,
)
from benchmarks.services.analytics_service import AnalyticsService

logger = logging.getLogger(__name__)

_RODADA_EM_ANDAMENTO = (ExecutionStatus.PENDING, ExecutionStatus.RUNNING)
# O id do GenerationParameters não faz parte da configuração-base: um objeto
# recriado com os mesmos valores não muda o experimento.
_PARAMETROS_IGNORADOS = {"id"}


class ReproducibilityError(ValueError):
    """Base dos motivos de recusa da verificação."""


class RunNotAvailableError(ReproducibilityError):
    """Rodada inexistente, não concluída ou sem snapshot — validação de API,
    distinta do gate de FR-013."""


class ConfigBaseMismatchError(ReproducibilityError):
    """FR-013: as duas rodadas não compartilham a mesma configuração-base."""

    def __init__(self, run_a: int, run_b: int, differences: list[dict[str, Any]]):
        self.differences = differences
        super().__init__(
            f"As rodadas {run_a} e {run_b} não compartilham a mesma"
            " configuração-base — a verificação de reprodutibilidade foi recusada."
        )


class ReproducibilityService:
    def check(
        self,
        benchmark: BenchmarkConfig,
        run_a: Optional[int] = None,
        run_b: Optional[int] = None,
    ) -> dict[str, Any]:
        if run_b is None:
            run_b = benchmark.current_run_number
        if run_a is None:
            run_a = run_b - 1

        log_extra = {"benchmark_id": str(benchmark.id), "run_a": run_a, "run_b": run_b}
        try:
            if run_a == run_b:
                raise RunNotAvailableError(
                    "Escolha duas rodadas diferentes para verificar a reprodutibilidade."
                )
            executions_a, snapshot_a = self._load_run(benchmark, run_a)
            executions_b, snapshot_b = self._load_run(benchmark, run_b)

            differences = self._diff_config_base(
                executions_a, snapshot_a, executions_b, snapshot_b
            )
            if differences:
                raise ConfigBaseMismatchError(run_a, run_b, differences)
        except ReproducibilityError as e:
            # T024 (RNF-05): recusa também fica auditável.
            logger.info(
                "Verificação de reprodutibilidade recusada.",
                extra={**log_extra, "reason": type(e).__name__, "error": str(e)},
            )
            raise

        result = {
            "benchmark": {"id": str(benchmark.id), "name": benchmark.name},
            "run_a": run_a,
            "run_b": run_b,
            "latency_equivalence": self._latency_equivalence(executions_a, executions_b),
            "environment_diff": self._diff_environment(snapshot_a, snapshot_b),
        }
        logger.info(
            "Verificação de reprodutibilidade concluída.",
            extra={
                **log_extra,
                "verdict": result["latency_equivalence"]["verdict"],
                "environment_identical": result["environment_diff"]["identical"],
            },
        )
        return result

    # --- carregamento e validação de rodada ---

    @staticmethod
    def _load_run(benchmark: BenchmarkConfig, run_number: int):
        executions = list(
            benchmark.executions.filter(run_number=run_number).select_related(
                "model", "hardware_profile", "prompt"
            )
        )
        if not executions:
            raise RunNotAvailableError(
                f"A rodada {run_number} não existe para este benchmark."
            )
        if any(e.status in _RODADA_EM_ANDAMENTO for e in executions):
            raise RunNotAvailableError(f"A rodada {run_number} ainda não foi concluída.")
        if not any(e.status == ExecutionStatus.COMPLETED for e in executions):
            raise RunNotAvailableError(
                f"A rodada {run_number} não tem nenhuma execução concluída com sucesso."
            )

        snapshot = RunEnvironmentSnapshot.objects.filter(
            benchmark=benchmark, run_number=run_number
        ).first()
        if snapshot is None:
            raise RunNotAvailableError(
                f"A rodada {run_number} não tem configuração-base registrada"
                " (executada antes do registro de reprodutibilidade) e não pode"
                " ser verificada."
            )
        return executions, snapshot

    # --- etapa 1: gate de configuração-base (FR-009/FR-013) ---

    @classmethod
    def _diff_config_base(cls, executions_a, snapshot_a, executions_b, snapshot_b):
        differences = []
        for aspect, describe in (
            ("models", lambda e: e.model.get_exact_version()),
            ("hardware_profiles", cls._profile_label),
            ("prompts", lambda e: f"{e.prompt.label} ({e.prompt_id})"),
        ):
            set_a = {describe(e) for e in executions_a}
            set_b = {describe(e) for e in executions_b}
            if set_a != set_b:
                differences.append(
                    {"aspect": aspect, "run_a": sorted(set_a), "run_b": sorted(set_b)}
                )

        params_a = snapshot_a.generation_parameters_snapshot or {}
        params_b = snapshot_b.generation_parameters_snapshot or {}
        for key in sorted((params_a.keys() | params_b.keys()) - _PARAMETROS_IGNORADOS):
            if params_a.get(key) != params_b.get(key):
                differences.append({
                    "aspect": f"generation_parameters.{key}",
                    "run_a": params_a.get(key),
                    "run_b": params_b.get(key),
                })
        return differences

    @staticmethod
    def _profile_label(execution) -> str:
        if execution.hardware_profile is None:
            return f"(perfil excluído #{execution.hardware_profile_id})"
        return execution.hardware_profile.name

    # --- etapa 2: comparação de resultado (FR-010/FR-011) ---

    @staticmethod
    def _latency_equivalence(executions_a, executions_b) -> dict[str, Any]:
        times_a = AnalyticsService.get_warm_latencies(executions_a)
        times_b = AnalyticsService.get_warm_latencies(executions_b)
        # Mesmo gate de US-20b: Mann-Whitney exige ao menos 2 de cada lado.
        if len(times_a) < 2 or len(times_b) < 2:
            return {
                "available": False,
                "statistic": None,
                "p_value": None,
                "effect_size": None,
                "significant": None,
                "verdict": None,
            }
        mw = AnalyticsService.mann_whitney_u(times_a, times_b)
        # "equivalente" = sem diferença estatisticamente significativa — proxy
        # aceito conscientemente, não teste de equivalência formal (spec.md,
        # Assumptions).
        return {
            "available": True,
            **mw,
            "verdict": "divergent" if mw["significant"] else "equivalent",
        }

    @staticmethod
    def _diff_environment(snapshot_a, snapshot_b) -> dict[str, Any]:
        differences = [
            {"aspect": field, "run_a": getattr(snapshot_a, field), "run_b": getattr(snapshot_b, field)}
            for field in ("docker_version", "ollama_version")
            if getattr(snapshot_a, field) != getattr(snapshot_b, field)
        ]
        return {"identical": not differences, "differences": differences}
