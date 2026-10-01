"""
US-19 — Exportar Resultados em JSON.

Monta, sob demanda, um documento JSON estruturado com a configuração usada
num benchmark (do snapshot imutável quando existir, ou reconstruída ao
vivo) e todas as execuções já persistidas com suas métricas de
latência/throughput e consumo de recursos. Nenhum model novo, nenhuma
migration, nenhum efeito colateral de escrita (ver
specs/019-exportar-resultados-json/).
"""

from datetime import datetime, timezone
from typing import Any, Optional

from benchmarks.models import BenchmarkConfig, ResponseEvaluation, RunEnvironmentSnapshot
from benchmarks.services.configuration_exporter import ConfigurationExporter
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import (
    OllamaMetric,
    OrchestratorOverheadSample,
    ResourceUsageSample,
)
from ollama_metrics.services import agregar_overhead_orquestrador


class ResultsExportService:
    def build_export_dict(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        config, config_source, config_checksum = self._build_config_section(benchmark)

        return {
            "benchmark": {
                "id": str(benchmark.id),
                "name": benchmark.name,
                "description": benchmark.description,
                "status": benchmark.status,
                "number_of_executions": benchmark.number_of_executions,
            },
            "config": config,
            "config_source": config_source,
            "config_checksum": config_checksum,
            # RNF-02 (FR-007): versões de Docker/Ollama/modelos da rodada atual.
            "environment": RunEnvironmentSnapshot.environment_block(benchmark),
            "hardware_profiles": self._hardware_profiles_section(benchmark),
            "results": self._build_results_section(benchmark),
            "exported_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def _build_config_section(
        benchmark: BenchmarkConfig,
    ) -> tuple[dict[str, Any], str, Optional[str]]:
        """FR-009 / research.md Decisão 2: usa o snapshot imutável já
        persistido quando existir (config_source="snapshot", com
        checksum verificável); senão reconstrói ao vivo com o mesmo
        helper já usado pela US-09 (config_source="live") — nunca cria
        um snapshot novo como efeito colateral desta leitura."""
        if benchmark.snapshot_id:
            snapshot = benchmark.snapshot
            return snapshot.full_config, "snapshot", snapshot.checksum
        return ConfigurationExporter.build_config_dict(benchmark), "live", None

    @staticmethod
    def _hardware_profiles_section(benchmark: BenchmarkConfig) -> list[dict[str, Any]]:
        """research.md Decisão 3: sempre buscado ao vivo — perfis de
        hardware nunca fizeram parte do formato de snapshot (US-09)."""
        return [
            {
                "id": str(profile.id),
                "name": profile.name,
                "vcpus": profile.vcpus,
                "ram_mb": profile.ram_mb,
            }
            for profile in benchmark.hardware_profiles.all()
        ]

    @staticmethod
    def _hardware_profile_ref(profile: Optional[HardwareProfile]) -> Optional[dict[str, Any]]:
        if profile is None:
            return None
        return {"id": str(profile.id), "name": profile.name}

    @staticmethod
    def _latency_metrics(metric: Optional[OllamaMetric]) -> Optional[dict[str, Any]]:
        if metric is None:
            return None
        return {
            "total_duration_ns": metric.total_duration_ns,
            "load_duration_ns": metric.load_duration_ns,
            "prompt_eval_count": metric.prompt_eval_count,
            "eval_count": metric.eval_count,
            "eval_duration_ns": metric.eval_duration_ns,
            "tokens_per_second": metric.tokens_per_second,
            "ttft_ms": metric.ttft_ms,
        }

    @staticmethod
    def _quality_evaluation(evaluation: Optional[ResponseEvaluation]) -> Optional[dict[str, Any]]:
        """US-22 (FR-010/FR-011): avaliação real do juiz de IA, não mais o
        proxy ingênuo de `Execution.metrics` — bloco inteiro `None` (nunca
        campo zerado/inventado) quando a execução não tem nenhuma avaliação
        corrente."""
        if evaluation is None:
            return None
        return {
            "score": evaluation.score,
            "rationale": evaluation.rationale,
            "judge_model": evaluation.judge_model,
            "evaluated_at": evaluation.evaluated_at.isoformat(),
        }

    @staticmethod
    def _resource_metrics(sample: Optional[ResourceUsageSample]) -> Optional[dict[str, Any]]:
        if sample is None:
            return None
        return {
            "peak_ram_mb": sample.peak_ram_mb,
            "avg_cpu_percent": sample.avg_cpu_percent,
            "avg_cpu_freq_mhz": sample.avg_cpu_freq_mhz,
            "min_cpu_freq_mhz": sample.min_cpu_freq_mhz,
            "avg_temperature_celsius": sample.avg_temperature_celsius,
            "max_temperature_celsius": sample.max_temperature_celsius,
            "throttling_suspected": sample.throttling_suspected,
            "throttling_reason": sample.throttling_reason,
        }

    def _build_results_section(self, benchmark: BenchmarkConfig) -> list[dict[str, Any]]:
        """FR-003/FR-004/FR-005/FR-008 — uma entrada por execução já
        persistida, com latência/recursos correspondentes via
        `execution_id` (research.md Decisão 4: duas queries com
        `__in`, sem N+1) ou `None` (bloco inteiro, nunca campo
        zerado — research.md Decisão 5) quando não há registro."""
        # 011c (FR-007): só a rodada atual — nunca exporta uma mistura de
        # rodadas de uma reexecução.
        executions = list(
            benchmark.current_run_executions.select_related(
                "model", "prompt", "hardware_profile"
            )
        )
        execution_ids = [str(execution.id) for execution in executions]

        # Ordenação padrão dos dois models é "-created_at" — setdefault
        # mantém o primeiro (mais recente) por execution_id, defensivamente,
        # caso exista mais de um registro pra um mesmo id.
        latency_by_id: dict[str, OllamaMetric] = {}
        for metric in OllamaMetric.objects.filter(execution_id__in=execution_ids):
            latency_by_id.setdefault(metric.execution_id, metric)

        resource_by_id: dict[str, ResourceUsageSample] = {}
        for sample in ResourceUsageSample.objects.filter(execution_id__in=execution_ids):
            resource_by_id.setdefault(sample.execution_id, sample)

        # RNF-01 (FR-002): overhead do orquestrador por execução, mesma
        # técnica __in + setdefault (mais recente) de resource_by_id.
        overhead_by_id: dict[str, OrchestratorOverheadSample] = {}
        for sample in OrchestratorOverheadSample.objects.filter(execution_id__in=execution_ids):
            overhead_by_id.setdefault(sample.execution_id, sample)

        # US-22 (T024): avaliação corrente por execução, uma única chamada
        # pra todas as execuções do benchmark — mesma técnica de query
        # __in de latency_by_id/resource_by_id acima, sem N+1.
        quality_by_id = ResponseEvaluation.objects.latest_per_execution(execution_ids)

        results = []
        for execution in executions:
            exec_id = str(execution.id)
            results.append({
                "execution_id": exec_id,
                "model_name": execution.model.get_exact_version(),
                "prompt_label": execution.prompt.label,
                "hardware_profile": self._hardware_profile_ref(execution.hardware_profile),
                "attempt_number": execution.attempt_number,
                "status": execution.status,
                "generated_response": execution.generated_response,
                "response_time": execution.response_time,
                "generated_tokens": execution.generated_tokens,
                "is_cold_start": execution.is_cold_start,
                "error": execution.error,
                "quality_evaluation": self._quality_evaluation(quality_by_id.get(exec_id)),
                "latency_metrics": self._latency_metrics(latency_by_id.get(exec_id)),
                "resource_metrics": self._resource_metrics(resource_by_id.get(exec_id)),
                "orchestrator_overhead": agregar_overhead_orquestrador(
                    [overhead_by_id[exec_id]] if exec_id in overhead_by_id else [],
                    execution.hardware_profile,
                ),
            })
        return results
