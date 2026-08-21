"""
US-22 — Avaliar Qualidade das Respostas.

Orquestra a avaliação de qualidade de um `BenchmarkConfig`: classifica
cada execução (elegível / sem gabarito / não concluída / já avaliada),
chama `GeminiJudgeClient` só para as elegíveis que ainda precisam de
julgamento, persiste `ResponseEvaluation` por sucesso e isola falhas por
execução (FR-006) — nunca aborta a solicitação inteira. Também resolve o
estado persistido (avaliação corrente) pra consulta sem custo (US2,
`get_current_evaluations`). Ver specs/022-avaliar-qualidade-respostas/.
"""

import logging
from typing import Any

from django.conf import settings

from benchmarks.models import BenchmarkConfig, Execution, ExecutionStatus, ResponseEvaluation
from benchmarks.services.gemini_judge_client import GeminiJudgeClient

logger = logging.getLogger(__name__)


class QualityJudgeService:
    def _require_api_key(self) -> None:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError(
                "Avaliação de qualidade indisponível: GEMINI_API_KEY não"
                " configurada no ambiente do backend."
            )

    @staticmethod
    def _classify(
        benchmark: BenchmarkConfig,
    ) -> tuple[list[Execution], list[str], list[dict[str, Any]]]:
        """Classifica as execuções do benchmark em 3 grupos de base
        (research.md Decisão 4): elegíveis (status concluído + prompt com
        gabarito), sem gabarito, e não concluídas. "Já avaliada"/"nunca
        avaliada" é resolvido depois, por quem chama, com
        `latest_per_execution` — essa distinção não depende do benchmark
        em si, só do histórico de `ResponseEvaluation`."""
        eligible: list[Execution] = []
        missing_ground_truth: list[str] = []
        not_completed: list[dict[str, Any]] = []

        # 011c (FR-008): só a rodada atual — execuções elegíveis de rodada
        # anterior nunca entram em nenhuma das 5 listas.
        for execution in benchmark.current_run_executions.select_related("prompt"):
            if execution.status != ExecutionStatus.COMPLETED:
                not_completed.append(
                    {"execution_id": str(execution.id), "status": execution.status}
                )
                continue
            expected = getattr(execution.prompt, "expected_response", None)
            if not expected or not expected.strip():
                missing_ground_truth.append(str(execution.id))
                continue
            eligible.append(execution)

        return eligible, missing_ground_truth, not_completed

    def evaluate_benchmark(
        self, benchmark: BenchmarkConfig, force: bool = False
    ) -> dict[str, Any]:
        """US1 (FR-001/FR-002/FR-003/FR-004/FR-005/FR-006/FR-008/FR-012):
        dispara a avaliação. Toda execução do benchmark cai em exatamente
        uma das 5 listas retornadas (SC-002).

        022a: as execuções que precisam de julgamento (elegíveis menos
        `kept`) são agrupadas em lotes de até `GEMINI_JUDGE_BATCH_SIZE`
        (FR-001/FR-008) — uma chamada a `judge_batch()` por lote, em vez de
        uma chamada a `judge()` por execução. A falha da requisição de um
        lote inteiro é isolada daquele lote (FR-005); a ausência/invalidez
        de um item específico dentro de um lote bem-sucedido é isolada
        daquela execução (FR-004) — ambas viram entradas em `failures`,
        sem abortar o restante do processamento."""
        self._require_api_key()

        eligible, missing_ground_truth, not_completed = self._classify(benchmark)
        eligible_ids = [str(e.id) for e in eligible]
        current_evaluations = ResponseEvaluation.objects.latest_per_execution(eligible_ids)

        evaluated: list[dict[str, Any]] = []
        kept: list[dict[str, Any]] = []
        failures: list[dict[str, Any]] = []
        client = GeminiJudgeClient()

        to_judge: list[Execution] = []
        for execution in eligible:
            execution_id = str(execution.id)
            existing = current_evaluations.get(execution_id)
            if existing is not None and not force:
                kept.append({"execution_id": execution_id, "score": existing.score})
                continue
            to_judge.append(execution)

        batch_size = settings.GEMINI_JUDGE_BATCH_SIZE
        for i in range(0, len(to_judge), batch_size):
            batch = to_judge[i : i + batch_size]
            items = [
                {
                    "execution_id": str(execution.id),
                    "prompt_text": execution.prompt.text,
                    "expected_response": execution.prompt.expected_response,
                    "generated_response": execution.generated_response,
                }
                for execution in batch
            ]

            try:
                judged_by_id = client.judge_batch(items)
            except Exception as e:  # FR-005: falha do lote inteiro isolada dele.
                batch_execution_ids = [str(execution.id) for execution in batch]
                logger.warning(
                    "Falha ao avaliar lote de execuções",
                    extra={"execution_ids": batch_execution_ids, "error": str(e)},
                )
                failures.extend(
                    {"execution_id": execution_id, "error": str(e)}
                    for execution_id in batch_execution_ids
                )
                continue

            for execution in batch:
                execution_id = str(execution.id)
                judged = judged_by_id.get(execution_id)
                if judged is None:  # FR-004: item ausente/inválido, falha isolada.
                    failures.append(
                        {
                            "execution_id": execution_id,
                            "error": "Julgamento ausente ou inválido na resposta do lote.",
                        }
                    )
                    continue

                ResponseEvaluation.objects.create(
                    execution=execution,
                    score=judged["score"],
                    rationale=judged["rationale"],
                    judge_model=settings.GEMINI_MODEL,
                    raw_response=judged["raw_response"],
                )
                evaluated.append(
                    {
                        "execution_id": execution_id,
                        "score": judged["score"],
                        "rationale": judged["rationale"],
                    }
                )

        return {
            "benchmark_id": str(benchmark.id),
            "forced_reevaluation": force,
            "evaluated": evaluated,
            "kept": kept,
            "missing_ground_truth": missing_ground_truth,
            "not_completed": not_completed,
            "failures": failures,
        }

    def get_current_evaluations(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        """US2 (FR-007, SC-003): estado persistido, sem nenhuma chamada ao
        juiz de IA — reaproveita a mesma classificação de elegibilidade de
        `evaluate_benchmark`."""
        eligible, missing_ground_truth, not_completed = self._classify(benchmark)
        eligible_ids = [str(e.id) for e in eligible]
        current_evaluations = ResponseEvaluation.objects.latest_per_execution(eligible_ids)

        current: list[dict[str, Any]] = []
        never_evaluated: list[str] = []
        for execution_id in eligible_ids:
            evaluation = current_evaluations.get(execution_id)
            if evaluation is None:
                never_evaluated.append(execution_id)
                continue
            current.append(
                {
                    "execution_id": execution_id,
                    "score": evaluation.score,
                    "rationale": evaluation.rationale,
                    "judge_model": evaluation.judge_model,
                    "evaluated_at": evaluation.evaluated_at.isoformat(),
                }
            )

        return {
            "benchmark_id": str(benchmark.id),
            "current": current,
            "missing_ground_truth": missing_ground_truth,
            "not_completed": not_completed,
            "never_evaluated": never_evaluated,
        }
