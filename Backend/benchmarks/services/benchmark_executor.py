import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from django.db import transaction

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkStatus,
    Execution,
    ExecutionStatus,
    ModelType,
)
from benchmarks.services.analytics_service import AnalyticsService
from benchmarks.services.ollama_service import OllamaService

logger = logging.getLogger(__name__)

from ollama_metrics.services import (
    medir_recursos_durante,
    obter_tamanho_em_disco_do_modelo,
    registrar_amostragem_recursos,
    registrar_repeticao,
)

class ExecutionStrategy:
    SEQUENTIAL = "SEQUENTIAL"
    PARALLEL_2 = "PARALLEL_2"
    PARALLEL_4 = "PARALLEL_4"
    PARALLEL_MAX = "PARALLEL_MAX"


class BenchmarkExecutor:
    def __init__(
        self,
        ollama_service: OllamaService | None = None,
        analytics_service: AnalyticsService | None = None,
    ):
        self.ollama = ollama_service or OllamaService()
        self.analytics = analytics_service or AnalyticsService()

    @transaction.atomic
    def prepare_executions(self, benchmark: BenchmarkConfig) -> int:
        benchmark.executions.filter(status=ExecutionStatus.PENDING).delete()

        executions_to_create = []
        models = list(benchmark.slm_models.all())
        prompts = list(benchmark.prompts.all())
        total_attempts = benchmark.number_of_executions

        for model in models:
            for prompt in prompts:
                for attempt in range(1, total_attempts + 1):
                    executions_to_create.append(
                        Execution(
                            benchmark=benchmark,
                            model=model,
                            prompt=prompt,
                            attempt_number=attempt,
                            status=ExecutionStatus.PENDING,
                        )
                    )

        Execution.objects.bulk_create(executions_to_create)
        benchmark.status = BenchmarkStatus.READY
        benchmark.save()
        return len(executions_to_create)

    def execute_next(self, benchmark: BenchmarkConfig) -> Execution | None:
        next_exec = (
            benchmark.executions.filter(status=ExecutionStatus.PENDING)
            .select_related("model", "prompt")
            .first()
        )
        if not next_exec:
            return None

        task = self._build_task_payload(next_exec)
        options = benchmark.generation_parameters.get_ollama_payload()

        exec_id, result_data = self._process_task(task, options)
        Execution.objects.filter(pk=exec_id).update(**result_data)

        next_exec.refresh_from_db()
        return next_exec

    def execute_all(
        self,
        benchmark: BenchmarkConfig,
        strategy: str = ExecutionStrategy.SEQUENTIAL,
    ) -> dict[str, Any]:
        if benchmark.status == BenchmarkStatus.RUNNING:
            raise RuntimeError("Este benchmark já se encontra em execução.")

        pending_qs = benchmark.executions.filter(status=ExecutionStatus.PENDING)
        if not pending_qs.exists():
            self.prepare_executions(benchmark)
            pending_qs = benchmark.executions.filter(status=ExecutionStatus.PENDING)

        benchmark.status = BenchmarkStatus.RUNNING
        benchmark.save()

        options = benchmark.generation_parameters.get_ollama_payload()
        workers_map = {
            ExecutionStrategy.SEQUENTIAL: 1,
            ExecutionStrategy.PARALLEL_2: 2,
            ExecutionStrategy.PARALLEL_4: 4,
            ExecutionStrategy.PARALLEL_MAX: 8,
        }
        max_workers = workers_map.get(strategy.upper(), 1)

        tasks_payload = [
            self._build_task_payload(exec_obj)
            for exec_obj in pending_qs.select_related("model", "prompt")
        ]

        if max_workers == 1:
            for task in tasks_payload:
                benchmark.refresh_from_db()
                if benchmark.status != BenchmarkStatus.RUNNING:
                    break

                exec_id, result_data = self._process_task(task, options)
                Execution.objects.filter(pk=exec_id).update(**result_data)
        else:
            # Isolamento de concorrência: Threads executam apenas I/O de rede HTTP.
            # Escritas no SQLite ocorrem estritamente na thread principal para evitar Database Locked.
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_task = {
                    executor.submit(self._process_task, task, options): task
                    for task in tasks_payload
                }

                for future in as_completed(future_to_task):
                    benchmark.refresh_from_db()
                    if benchmark.status != BenchmarkStatus.RUNNING:
                        for f in future_to_task:
                            f.cancel()
                        break

                    exec_id, result_data = future.result()
                    Execution.objects.filter(pk=exec_id).update(**result_data)

        benchmark.refresh_from_db()
        if benchmark.status == BenchmarkStatus.RUNNING:
            benchmark.status = BenchmarkStatus.COMPLETED
            benchmark.save()

        return self.get_progress(benchmark)

    def cancel_benchmark(self, benchmark: BenchmarkConfig) -> None:
        benchmark.status = BenchmarkStatus.CANCELLED
        benchmark.save()
        benchmark.executions.filter(
            status__in=[ExecutionStatus.PENDING, ExecutionStatus.RUNNING]
        ).update(status=ExecutionStatus.CANCELLED)

    def pause_benchmark(self, benchmark: BenchmarkConfig) -> None:
        if benchmark.status == BenchmarkStatus.RUNNING:
            benchmark.status = BenchmarkStatus.READY
            benchmark.save()

    def resume_benchmark(
        self,
        benchmark: BenchmarkConfig,
        strategy: str = ExecutionStrategy.SEQUENTIAL,
    ) -> dict[str, Any]:
        return self.execute_all(benchmark, strategy)

    def get_progress(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        total = benchmark.executions.count()
        if total == 0:
            return {
                "benchmark_id": str(benchmark.id),
                "status": benchmark.status,
                "percentage": 0.0,
                "total": 0,
            }

        completed = benchmark.executions.filter(
            status=ExecutionStatus.COMPLETED
        ).count()
        failed = benchmark.executions.filter(
            status=ExecutionStatus.FAILED
        ).count()
        cancelled = benchmark.executions.filter(
            status=ExecutionStatus.CANCELLED
        ).count()
        pending = benchmark.executions.filter(
            status=ExecutionStatus.PENDING
        ).count()

        processed = completed + failed + cancelled
        percentage = round((processed / total) * 100, 2)

        return {
            "benchmark_id": str(benchmark.id),
            "status": benchmark.status,
            "percentage": percentage,
            "total_executions": total,
            "completed": completed,
            "failed": failed,
            "cancelled": cancelled,
            "pending": pending,
        }

    def generate_results(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        executions = list(benchmark.executions.all())
        stats = self.analytics.calculate_statistics(executions)
        return {
            "benchmark_name": benchmark.name,
            "status": benchmark.status,
            "progress": self.get_progress(benchmark),
            "analytics": stats,
        }

    @staticmethod
    def _build_task_payload(exec_obj: Execution) -> dict[str, Any]:
        is_mm = hasattr(exec_obj.prompt, "multimodalprompt")
        return {
            "exec_id": str(exec_obj.id),
            "attempt_number": exec_obj.attempt_number,
            "model_name": exec_obj.model.get_exact_version(),
            "model_type": exec_obj.model.model_type,
            "prompt_text": exec_obj.prompt.text,
            "expected_response": exec_obj.prompt.expected_response,
            "is_multimodal": is_mm,
            "image_base64": (
                exec_obj.prompt.multimodalprompt.image_base64 if is_mm else None
            ),
            "can_be_skipped": (
                exec_obj.prompt.multimodalprompt.can_be_skipped if is_mm else False
            ),
        }

    def _process_task(
        self, task: dict[str, Any], options: dict[str, Any]
    ) -> tuple[str, dict[str, Any]]:
        exec_id = task["exec_id"]

        if task["is_multimodal"] and task["model_type"] == ModelType.TEXT:
            if task["can_be_skipped"]:
                return exec_id, {
                    "status": ExecutionStatus.COMPLETED,
                    "generated_response": (
                        "[SKIPPED] O modelo não possui suporte a visão"
                        " computacional."
                    ),
                    "response_time": 0.0,
                    "generated_tokens": 0,
                    "metrics": {
                        "skipped": True,
                        "reason": "Model incompatible with multimodal prompt",
                    },
                }
            return exec_id, {
                "status": ExecutionStatus.FAILED,
                "error": (
                    "Violacão US-06b: Modelo textual alocado em prompt"
                    " multimodal obrigatório."
                ),
            }

        max_retries = 3
        for attempt in range(max_retries + 1):
            try:
                start_t = time.perf_counter()
                if task["is_multimodal"]:
                    res, amostragem = medir_recursos_durante(
                        self.ollama.multimodal_chat,
                        model_name=task["model_name"],
                        prompt=task["prompt_text"],
                        images_base64=[task["image_base64"]],
                        options=options,
                    )
                    raw_text = res.get("message", {}).get("content", "")
                else:
                    res, amostragem = medir_recursos_durante(
                    self.ollama.generate_response,
                    model_name=task["model_name"],
                    prompt=task["prompt_text"],
                    options=options,
                )
                raw_text = res.get("response", "")

                registrar_amostragem_recursos(
                amostragem,
                execution_id=exec_id,
                model_name=task["model_name"],
                repetition_number=task["attempt_number"],
                )
                registrar_repeticao(          # <-- NOVO
                res,
                model_name=task["model_name"],
                repetition_number=task["attempt_number"],
                execution_id=exec_id,
                generated_response_text=raw_text,                                              # NOVO
                model_disk_size_bytes=obter_tamanho_em_disco_do_modelo(self.ollama, task["model_name"]),  # NOVO
                )

                elapsed = time.perf_counter() - start_t
                tokens = (
                    res.get("eval_count") or res.get("prompt_eval_count") or 0
                )
                metrics = self.analytics.analyze_response_quality(
                    raw_text, task["expected_response"]
                )

                return exec_id, {
                    "status": ExecutionStatus.COMPLETED,
                    "generated_response": raw_text,
                    "response_time": round(elapsed, 4),
                    "generated_tokens": tokens,
                    "metrics": metrics,
                }
            except Exception as e:
                if attempt == max_retries:
                    return exec_id, {
                        "status": ExecutionStatus.FAILED,
                        "error": (
                            f"Falha de inferência após {max_retries}"
                            f" retentativas: {str(e)}"
                        ),
                    }
                time.sleep(2**attempt)

        return exec_id, {
            "status": ExecutionStatus.FAILED,
            "error": "Erro desconhecido no loop de inferência.",
        }