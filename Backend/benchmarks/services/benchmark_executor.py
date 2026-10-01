import logging
import os
import time
from typing import Any
import httpx
from django.db import transaction
from ollama import ResponseError
from execucao_benchmark.services import (
    ExecutorDeContainer,
    HardwareSimples,
    docker_esta_rodando,
    obter_versao_docker,
)
from ollama_metrics.models import OrchestratorOverheadSample
from ollama_metrics.services import (
    agregar_overhead_orquestrador,
    calcular_overhead_orquestrador_percentual,
    medir_overhead_orquestrador_durante,
    medir_recursos_durante,
    obter_tamanho_em_disco_do_modelo,
    registrar_amostragem_overhead_orquestrador,
    registrar_amostragem_recursos,
)
from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkStatus,
    Execution,
    ExecutionStatus,
    ModelType,
    RunEnvironmentSnapshot,
)
from benchmarks.services.analytics_service import AnalyticsService
from benchmarks.services.ollama_service import OllamaService
from ollama_metrics.services import registrar_repeticao

logger = logging.getLogger(__name__)

# Timeout padrão de fallback (usado só se, por algum motivo, uma lista de
# tasks vazia chegar em _run_profile_cells). O valor efetivo, configurável
# por benchmark, vem de BenchmarkConfig.timeout_seconds (US-17).
INFERENCE_TIMEOUT_SECONDS = 300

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
        # 011c (FR-001, research.md item 2): reexecução genuína só quando já
        # existem execuções de alguma rodada anterior — nunca incrementa na
        # 1ª execução de um benchmark (nada a distinguir ainda).
        if benchmark.executions.exists():
            benchmark.current_run_number += 1

        # Rede de segurança de idempotência (comportamento já existente,
        # agora escopado à rodada atual) — na prática nunca encontra nada,
        # já que quem chama só invoca prepare_executions() quando não há
        # PENDING restante de nenhuma rodada.
        benchmark.executions.filter(
            run_number=benchmark.current_run_number, status=ExecutionStatus.PENDING
        ).delete()

        executions_to_create = []
        models = list(benchmark.slm_models.all())
        profiles = list(benchmark.hardware_profiles.all())
        prompts = list(benchmark.prompts.all())
        total_attempts = benchmark.number_of_executions

        for profile in profiles:
            for model in models:
                for prompt in prompts:
                    for attempt in range(1, total_attempts + 1):
                        executions_to_create.append(
                            Execution(
                                benchmark=benchmark,
                                model=model,
                                hardware_profile=profile,
                                prompt=prompt,
                                attempt_number=attempt,
                                status=ExecutionStatus.PENDING,
                                run_number=benchmark.current_run_number,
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
        # `strategy` é aceito por compatibilidade com o contrato da API, mas é
        # ignorado a partir da US-10: com perfil de hardware associado (agora
        # obrigatório, FR-002), a execução é sempre estritamente sequencial —
        # nunca dois containers restritos rodando ao mesmo tempo no host
        # (ver research.md, Decisões 1 e 7).
        if benchmark.status == BenchmarkStatus.RUNNING:
            raise RuntimeError("Este benchmark já se encontra em execução.")

        profiles = list(benchmark.hardware_profiles.all())
        if not profiles:
            raise RuntimeError(
                "É necessário associar ao menos um perfil de hardware antes de"
                " iniciar a execução."
            )
        if not docker_esta_rodando():
            raise RuntimeError(
                "Ambiente de restrição de hardware (Docker) indisponível —"
                " não é possível iniciar a execução."
            )

        # Garante que os modelos do benchmark existam no volume compartilhado
        # (baixando via ollama-images-manager se faltarem) antes de subir os
        # containers restritos — que apenas leem o volume compartilhado.
        self._ensure_models_available(list(benchmark.slm_models.all()))

        pending_qs = benchmark.executions.filter(status=ExecutionStatus.PENDING)
        if not pending_qs.exists():
            self.prepare_executions(benchmark)
            pending_qs = benchmark.executions.filter(status=ExecutionStatus.PENDING)

        benchmark.status = BenchmarkStatus.RUNNING
        benchmark.save()
        logger.info(
            "Iniciando execução do benchmark",
            extra={
                "benchmark_id": str(benchmark.id),
                "profiles": len(profiles),
                "run_number": benchmark.current_run_number,
            },
        )

        options = benchmark.generation_parameters.get_ollama_payload()
        # RNF-02 (T017): o que vale para a rodada é capturado aqui, no mesmo
        # instante em que `options` é montado; o snapshot é gravado quando o
        # primeiro container da rodada fica pronto (é quando dá para ler a
        # versão do Ollama).
        snapshot_context = {
            "benchmark": benchmark,
            "run_number": benchmark.current_run_number,
            "docker_version": obter_versao_docker(),
            "generation_parameters": benchmark.generation_parameters.to_dict(),
        }

        for profile in profiles:
            benchmark.refresh_from_db()
            if benchmark.status != BenchmarkStatus.RUNNING:
                break

            profile_tasks = [
                self._build_task_payload(exec_obj)
                for exec_obj in pending_qs.filter(
                    hardware_profile=profile
                ).select_related("model", "prompt", "hardware_profile")
            ]
            if not profile_tasks:
                continue

            try:
                self._run_profile_cells(
                    profile, profile_tasks, options, snapshot_context=snapshot_context
                )
            except Exception as e:
                # Falha de infraestrutura (container não sobe, timeout de
                # prontidão, etc.) para este perfil — não deve travar o
                # benchmark em RUNNING para sempre nem impedir os demais
                # perfis de rodar. As células pendentes deste perfil são
                # marcadas como falha; a execução segue para o próximo perfil.
                logger.warning(
                    "Falha de infraestrutura ao processar perfil; células"
                    " pendentes marcadas como falha.",
                    extra={"hardware_profile_id": profile.id, "error": str(e)},
                )
                pending_qs.filter(hardware_profile=profile).update(
                    status=ExecutionStatus.FAILED,
                    error=f"Falha de infraestrutura no perfil '{profile.name}': {e}",
                )

        # Nenhum container chegou a ficar pronto (ex.: falha de infra em todos
        # os perfis): ainda assim a rodada fica registrada, com o Ollama
        # explicitamente indeterminado (FR-008).
        self._registrar_snapshot_ambiente(snapshot_context, ollama_service=None)

        benchmark.refresh_from_db()
        if benchmark.status == BenchmarkStatus.RUNNING:
            benchmark.status = BenchmarkStatus.COMPLETED
            benchmark.save()

        logger.info(
            "Execução do benchmark finalizada",
            extra={"benchmark_id": str(benchmark.id), "status": benchmark.status},
        )
        return self.get_progress(benchmark)

    def _run_profile_cells(
        self,
        profile,
        tasks: list[dict[str, Any]],
        options: dict[str, Any],
        snapshot_context: dict[str, Any] | None = None,
    ) -> None:
        perfil_simples = HardwareSimples(cpu=profile.vcpus, memoria_mb=profile.ram_mb)
        executor_container = ExecutorDeContainer()
        remaining = list(tasks)

        logger.info(
            "Iniciando processamento das células do perfil",
            extra={"hardware_profile_id": profile.id, "hardware_profile": profile.name},
        )

        while remaining:
            # US-13b (FR-003): resetado a cada (re)criação do container —
            # um container novo não tem nenhum modelo residente em memória,
            # então a próxima chamada de qualquer modelo aqui é cold start.
            current_loaded_model: str | None = None
            # Nome determinístico por perfil (ex.: ollama-2cpu-2gb). O container
            # é reusado entre as células deste perfil (mede cold/warm start) e
            # recriado após OOM/timeout.
            container_name = f"ollama-{profile.name}"
            # Rede e volume compartilhados do compose: o container entra na
            # mesma rede do backend (alcançável por nome) e monta o volume de
            # modelos gerido pelo ollama-images-manager (reaproveita downloads).
            bench_network = os.environ.get("BENCH_NETWORK", "edge-net")
            models_volume = os.environ.get("OLLAMA_MODELS_VOLUME", "ollama_models")
            with executor_container.iniciar_servico_restrito(
                imagem="ollama/ollama",
                perfil=perfil_simples,
                name=container_name,
                network=bench_network,
                volumes={
                    # rw: o processo `ollama serve` precisa gravar em
                    # /root/.ollama mesmo sem baixar modelo novo (ex.: gera
                    # sua chave de identidade `id_ed25519` na primeira vez) —
                    # montagem somente leitura faz o container morrer no
                    # startup (validado empiricamente durante a US-10).
                    models_volume: {
                        "bind": "/root/.ollama",
                        "mode": "rw",
                    }
                },
            ) as container:
                # US-17: timeout configurável por benchmark, em vez do
                # INFERENCE_TIMEOUT_SECONDS fixo da US-12. Todas as tasks
                # deste perfil pertencem ao mesmo benchmark, logo têm o
                # mesmo timeout_seconds.
                timeout_seconds = (
                    tasks[0]["timeout_seconds"] if tasks else INFERENCE_TIMEOUT_SECONDS
                )
                # Comunicação por nome na rede compartilhada — sem porta
                # publicada no host nem host.docker.internal/localhost.
                svc = OllamaService(
                    host=f"http://{container_name}:11434",
                    timeout=timeout_seconds,
                )
                self._wait_for_service_ready(svc)
                if snapshot_context is not None:
                    self._registrar_snapshot_ambiente(snapshot_context, svc)

                processed = []
                for task in remaining:
                    is_cold = task["model_name"] != current_loaded_model
                    if is_cold and current_loaded_model is not None:
                        # US-13b (FR-004a): troca de modelo dentro do mesmo
                        # container — descarrega o modelo anterior antes de
                        # carregar o novo, pra reduzir o risco de os dois
                        # ficarem residentes ao mesmo tempo em perfis de
                        # hardware restritos. Best-effort de ponta a ponta:
                        # OllamaService.unload_model já protege a chamada
                        # real ao Ollama (T017), mas o próprio ponto de
                        # despacho também precisa tolerar uma falha aqui
                        # (ex.: um client customizado que não seja o
                        # OllamaService padrão) — sem isso, uma exceção
                        # nesse passo de housekeeping derrubaria o perfil
                        # inteiro como se fosse falha de infraestrutura.
                        try:
                            svc.unload_model(current_loaded_model)
                        except Exception as e:
                            logger.warning(
                                "Falha ao descarregar modelo anterior ao"
                                " trocar; seguindo mesmo assim.",
                                extra={
                                    "hardware_profile_id": profile.id,
                                    "model_name": current_loaded_model,
                                    "error": str(e),
                                },
                            )
                    exec_id, result_data = self._process_task(
                        task,
                        options,
                        ollama_service=svc,
                        oom_check=lambda c=container: executor_container.verificou_oom(c),
                        is_cold_start=is_cold,
                        # US-15/US-15b (T019): container.id real do perfil,
                        # repassado ao ResourceSampler pra que a estratégia
                        # docker_stats consiga de fato resolver o container —
                        # sem isso, _resolve_target() sempre cai em
                        # "unavailable" (ver specs/015-metricas-consumo-recursos).
                        container_ref=container.id,
                        hardware_profile=profile,
                    )
                    Execution.objects.filter(pk=exec_id).update(**result_data)
                    processed.append(task)

                    # US-13b (FR-001/FR-002): só atualiza o modelo residente
                    # quando a célula realmente completou — se falhou/expirou
                    # timeout/foi pulada, o modelo não chegou a carregar com
                    # sucesso, então a próxima tentativa do mesmo modelo
                    # continua candidata a cold start (spec.md, Edge Cases).
                    if result_data.get("status") == ExecutionStatus.COMPLETED:
                        current_loaded_model = task["model_name"]
                    logger.info(
                        "Célula processada",
                        extra={
                            "hardware_profile_id": profile.id,
                            "execution_id": exec_id,
                            "status": result_data.get("status"),
                        },
                    )

                    cell_status = result_data.get("status")
                    is_oom = cell_status == ExecutionStatus.FAILED and (
                        "(OOM)" in (result_data.get("error") or "")
                    )
                    is_timeout = cell_status == ExecutionStatus.TIMEOUT
                    if is_oom or is_timeout:
                        # US-12 (FR-007): tanto OOM quanto timeout podem
                        # deixar o container/serviço restrito num estado
                        # indeterminado — reinicia antes da próxima célula
                        # em vez de arriscar herdar esse estado.
                        logger.warning(
                            "Container do perfil reiniciado após falha"
                            f" ({cell_status}); reiniciando para as células"
                            " restantes.",
                            extra={
                                "hardware_profile_id": profile.id,
                                "execution_id": exec_id,
                                "status": cell_status,
                            },
                        )
                        break

                remaining = [t for t in remaining if t not in processed]

    @staticmethod
    def _registrar_snapshot_ambiente(
        snapshot_context: dict[str, Any], ollama_service: OllamaService | None
    ) -> None:
        """RNF-02 (FR-005/FR-006/FR-008): grava, uma única vez por rodada,
        o snapshot de ambiente. Reaproveita o existente (rodada retomada, ou
        perfis seguintes da mesma rodada). Nunca derruba o benchmark."""
        benchmark = snapshot_context["benchmark"]
        run_number = snapshot_context["run_number"]
        try:
            if RunEnvironmentSnapshot.objects.filter(
                benchmark=benchmark, run_number=run_number
            ).exists():
                return
            docker_version = snapshot_context["docker_version"]
            ollama_version = ollama_service.get_version() if ollama_service else None
            if not isinstance(ollama_version, str) or not ollama_version:
                ollama_version = None
            RunEnvironmentSnapshot.objects.create(
                benchmark=benchmark,
                run_number=run_number,
                docker_version=docker_version,
                docker_version_determined=docker_version is not None,
                ollama_version=ollama_version,
                ollama_version_determined=ollama_version is not None,
                generation_parameters_snapshot=snapshot_context["generation_parameters"],
            )
            if docker_version is None or ollama_version is None:
                logger.warning(
                    "Versão de ambiente indeterminada nesta rodada.",
                    extra={
                        "benchmark_id": str(benchmark.id),
                        "run_number": run_number,
                        "docker_version_determined": docker_version is not None,
                        "ollama_version_determined": ollama_version is not None,
                    },
                )
        except Exception as e:
            logger.warning(
                "Falha ao registrar o snapshot de ambiente da rodada.",
                extra={
                    "benchmark_id": str(benchmark.id),
                    "run_number": run_number,
                    "error": str(e),
                },
            )

    def _ensure_models_available(self, models: list) -> None:
        """SQLite é a fonte de verdade: modelos marcados como instalados
        (is_downloaded=True) estão no volume compartilhado e não exigem tocar
        no manager. Só para os que faltam, levanta o ollama-images-manager sob
        demanda, baixa e registra — evitando subir o manager à toa."""
        if not models:
            return
        faltantes = [m for m in models if not m.is_downloaded]
        if not faltantes:
            return

        from benchmarks.services.model_manager_service import OnDemandModelManager
        from benchmarks.services.model_factory import ModelFactory

        manager = OnDemandModelManager()
        with manager.up() as svc:
            for model in faltantes:
                referencia = model.get_ollama_reference()
                if not svc.verify_model(referencia):
                    logger.info(
                        "Modelo ausente; baixando via manager sob demanda.",
                        extra={"model": referencia},
                    )
                    for _ in svc.pull_model(referencia):
                        pass
                ModelFactory(ollama_service=svc).create_ollama_model(referencia)
                model.refresh_from_db()

    @staticmethod
    def _wait_for_service_ready(
        ollama_service: OllamaService,
        timeout_seconds: int = 30,
        interval_seconds: int = 1,
    ) -> None:
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            if ollama_service.test_connection():
                return
            time.sleep(interval_seconds)
        raise RuntimeError(
            "Container Ollama restrito não ficou pronto a tempo (timeout de"
            f" {timeout_seconds}s)."
        )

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
        # 011c (FR-006): só a rodada atual — reexecutar não deve somar o
        # total/contagens da rodada anterior ao progresso exibido.
        current_run = benchmark.current_run_executions
        total = current_run.count()
        if total == 0:
            return {
                "benchmark_id": str(benchmark.id),
                "status": benchmark.status,
                "percentage": 0.0,
                "total": 0,
            }

        completed = current_run.filter(
            status=ExecutionStatus.COMPLETED
        ).count()
        # US-12 (FR-006): timeout é uma subcategoria de falha para efeito de
        # relatório — o motivo detalhado continua disponível célula a célula
        # (Execution.error/status), ver data-model.md.
        failed = current_run.filter(
            status__in=[ExecutionStatus.FAILED, ExecutionStatus.TIMEOUT]
        ).count()
        skipped = current_run.filter(
            status=ExecutionStatus.SKIPPED
        ).count()
        cancelled = current_run.filter(
            status=ExecutionStatus.CANCELLED
        ).count()
        pending = current_run.filter(
            status=ExecutionStatus.PENDING
        ).count()

        processed = completed + skipped + failed + cancelled
        percentage = round((processed / total) * 100, 2)

        return {
            "benchmark_id": str(benchmark.id),
            "status": benchmark.status,
            "percentage": percentage,
            "total_executions": total,
            "completed": completed,
            "skipped": skipped,
            "failed": failed,
            "cancelled": cancelled,
            "pending": pending,
        }

    def generate_results(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        # 020a (US1, FR-004): latência é agregada por célula (modelo x
        # perfil x prompt), nunca misturando células diferentes — só as
        # contagens em "analytics" (sample_size/successful_executions/
        # success_rate) fazem sentido agregadas pro benchmark inteiro.
        # 011c (FR-006): só a rodada atual — nunca mistura com rodadas
        # anteriores de uma reexecução.
        executions = list(
            benchmark.current_run_executions.select_related(
                "model", "hardware_profile", "prompt"
            )
        )
        overall_stats = self.analytics.calculate_statistics(executions)
        cell_groups = self.analytics.group_executions_by_cell(executions)

        # RNF-01 (FR-002/FR-003): overhead do orquestrador, uma única query
        # __in pra todas as execuções da rodada (sem N+1).
        overhead_by_exec: dict[str, list] = {}
        for sample in OrchestratorOverheadSample.objects.filter(
            execution_id__in=[str(e.id) for e in executions]
        ):
            overhead_by_exec.setdefault(sample.execution_id, []).append(sample)

        cells = []
        for (model_id, hardware_profile_id, prompt_id), cell_executions in cell_groups.items():
            cell_stats = self.analytics.calculate_statistics(cell_executions)
            latency = cell_stats["latency_seconds"]
            first = cell_executions[0]
            cells.append({
                "model_id": str(model_id),
                "model_name": first.model.get_ollama_reference(),
                "hardware_profile_id": hardware_profile_id,
                "hardware_profile_name": (
                    first.hardware_profile.name if hardware_profile_id else None
                ),
                "prompt_id": str(prompt_id),
                "prompt_label": first.prompt.label,
                "latency_seconds": {
                    "median": latency["median"],
                    "iqr": latency["iqr"],
                    "q1": latency["q1"],
                    "q3": latency["q3"],
                    "p95": latency["p95"],
                    # 020a (US2, FR-006): mean/std_dev/min/max/CI continuam
                    # disponíveis, mas agrupados à parte — mediana é a
                    # estatística principal de latência, não a média.
                    "secondary": {
                        "mean": latency["mean"],
                        "std_dev": latency["std_dev"],
                        "min": latency["min"],
                        "max": latency["max"],
                        "confidence_interval_95": latency["confidence_interval_95"],
                    },
                },
                "throughput_tps": cell_stats["throughput_tps"],
                "cold_start_count": cell_stats["cold_start_count"],
                "warm_sample_size": cell_stats["warm_sample_size"],
                "has_sufficient_warm_samples": cell_stats["has_sufficient_warm_samples"],
                # RNF-01: comparado ao orçamento do perfil desta célula;
                # None quando não houve amostra útil.
                "orchestrator_overhead": agregar_overhead_orquestrador(
                    [
                        sample
                        for execution in cell_executions
                        for sample in overhead_by_exec.get(str(execution.id), [])
                    ],
                    first.hardware_profile,
                ),
            })

        return {
            "benchmark_name": benchmark.name,
            "status": benchmark.status,
            "progress": self.get_progress(benchmark),
            # RNF-02 (FR-007): versões de Docker/Ollama/modelos da rodada atual.
            "environment": RunEnvironmentSnapshot.environment_block(benchmark),
            "analytics": {
                "sample_size": overall_stats["sample_size"],
                "successful_executions": overall_stats["successful_executions"],
                "success_rate": overall_stats["success_rate"],
            },
            "cells": cells,
        }

    @staticmethod
    def _build_task_payload(exec_obj: Execution) -> dict[str, Any]:
        is_mm = hasattr(exec_obj.prompt, "multimodalprompt")
        return {
            "exec_id": str(exec_obj.id),
            "attempt_number": exec_obj.attempt_number,
            # get_exact_version() (nome@sha256:hash) é só metadado de
            # reprodutibilidade — o Ollama rejeita esse formato em
            # generate/chat com 400 "invalid model name". Pra rodar de
            # verdade, precisa ser a referência por tag mesmo.
            "model_name": exec_obj.model.get_ollama_reference(),
            "model_type": exec_obj.model.model_type,
            "hardware_profile_id": (
                str(exec_obj.hardware_profile_id)
                if exec_obj.hardware_profile_id
                else None
            ),
            "profile_name": (
                exec_obj.hardware_profile.name if exec_obj.hardware_profile else None
            ),
            "prompt_text": exec_obj.prompt.text,
            "expected_response": exec_obj.prompt.expected_response,
            "is_multimodal": is_mm,
            "image_base64": (
                exec_obj.prompt.multimodalprompt.image_base64 if is_mm else None
            ),
            "can_be_skipped": (
                exec_obj.prompt.multimodalprompt.can_be_skipped if is_mm else False
            ),
            "timeout_seconds": exec_obj.benchmark.timeout_seconds,
        }

    @staticmethod
    def _log_overhead_acima_do_limiar(overhead_sample, hardware_profile) -> None:
        """RNF-01 (FR-004, RNF-05): avisa uma vez, no momento da célula,
        quando o overhead do orquestrador passa do limiar aceitável —
        não a cada consulta de resultados."""
        percentual = calcular_overhead_orquestrador_percentual(
            overhead_sample, hardware_profile
        )
        if percentual["threshold_exceeded"]:
            logger.warning(
                "Overhead do orquestrador acima do limiar aceitável; métricas"
                " desta célula podem estar contaminadas.",
                extra={
                    "execution_id": overhead_sample.execution_id,
                    "repetition_number": overhead_sample.repetition_number,
                    "cpu_budget_percent": percentual["cpu_budget_percent"],
                    "ram_budget_percent": percentual["ram_budget_percent"],
                },
            )

    def _process_task(
        self,
        task: dict[str, Any],
        options: dict[str, Any],
        ollama_service: OllamaService | None = None,
        oom_check: Any = None,
        is_cold_start: bool | None = None,
        container_ref: str | None = None,
        hardware_profile: Any = None,
    ) -> tuple[str, dict[str, Any]]:
        exec_id = task["exec_id"]
        svc = ollama_service or self.ollama

        if task["is_multimodal"] and task["model_type"] == ModelType.TEXT:
            if task["can_be_skipped"]:
                return exec_id, {
                    "status": ExecutionStatus.SKIPPED,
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
                # US-13b (FR-004): keep_alive=-1 -> residência indefinida,
                # controlada só pelo executor (unload_model explícito ao
                # trocar de modelo), nunca pelo timeout implícito do Ollama.
                # RNF-01 (FR-001): o overhead do processo orquestrador é
                # amostrado em paralelo à amostragem do container, ao redor
                # da MESMA chamada de inferência — a composição chama
                # medir_recursos_durante (e portanto a inferência) uma vez só.
                if task["is_multimodal"]:
                    (res, amostragem), overhead = medir_overhead_orquestrador_durante(
                        medir_recursos_durante,
                        svc.multimodal_chat,
                        model_name=task["model_name"],
                        prompt=task["prompt_text"],
                        images_base64=[task["image_base64"]],
                        options=options,
                        keep_alive=-1,
                        container_ref=container_ref,
                    )
                    raw_text = res.get("message", {}).get("content", "")
                else:
                    (res, amostragem), overhead = medir_overhead_orquestrador_durante(
                        medir_recursos_durante,
                        svc.generate_response,
                        model_name=task["model_name"],
                        prompt=task["prompt_text"],
                        options=options,
                        keep_alive=-1,
                        container_ref=container_ref,
                    )
                    raw_text = res.get("response", "")

                registrar_amostragem_recursos(
                    amostragem,
                    execution_id=exec_id,
                    model_name=task["model_name"],
                    repetition_number=task["attempt_number"],
                )
                overhead_sample = registrar_amostragem_overhead_orquestrador(
                    overhead,
                    execution_id=exec_id,
                    repetition_number=task["attempt_number"],
                )
                self._log_overhead_acima_do_limiar(overhead_sample, hardware_profile)
                registrar_repeticao(
                    res,
                    model_name=task["model_name"],
                    repetition_number=task["attempt_number"],
                    execution_id=exec_id,
                    generated_response_text=raw_text,
                    model_disk_size_bytes=obter_tamanho_em_disco_do_modelo(
                        svc, task["model_name"]
                    ),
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
                    # US-13b (FR-005/FR-009): só a execução que efetivamente
                    # completou carrega a classificação cold/warm — os demais
                    # branches (OOM, timeout, skip, falha genérica) não
                    # incluem essa chave, deixando Execution.is_cold_start no
                    # default None do model.
                    "is_cold_start": is_cold_start,
                }

            except Exception as e:
                if oom_check is not None and oom_check():
                    profile_name = task.get("profile_name") or "?"
                    return exec_id, {
                        "status": ExecutionStatus.FAILED,
                        "error": (
                            "Execução interrompida por limite de memória (OOM)"
                            f" imposto pelo perfil '{profile_name}'."
                        ),
                    }
                elif isinstance(e, httpx.TimeoutException):
                    # US-12/US-17: timeout não é retentado — uma chamada que
                    # já travou tende a travar de novo. O limite vem da
                    # configuração do benchmark (timeout_seconds), não mais
                    # de um valor fixo.
                    return exec_id, {
                        "status": ExecutionStatus.TIMEOUT,
                        "error": (
                            "Timeout: modelo não respondeu em"
                            f" {task['timeout_seconds']}s."
                        ),
                    }
                elif isinstance(e, ResponseError) and getattr(e, "status_code", None) in (400, 404):
                    # Erros de cliente (imagem/entrada inválida = 400, modelo
                    # não encontrado = 404) NÃO se resolvem com retry — falha
                    # rápido com mensagem clara, em vez de deixar a célula
                    # "aguardando" reprocessando (relevante em multimodal, onde
                    # cada tentativa recarrega um modelo grande).
                    if e.status_code == 404:
                        error_message = (
                            f"Modelo '{task['model_name']}' não encontrado no"
                            " container restrito (não está no volume compartilhado)."
                        )
                    else:
                        error_message = (
                            "Requisição de inferência inválida (400) — verifique"
                            f" o prompt/imagem: {str(e)[:200]}"
                        )
                    return exec_id, {
                        "status": ExecutionStatus.FAILED,
                        "error": error_message,
                    }
                if attempt == max_retries:
                    if isinstance(e, ResponseError) and e.status_code == 404:
                        error_message = (
                            f"Falha ao carregar modelo '{task['model_name']}'"
                            f" no container restrito: {e}"
                        )
                    else:
                        error_message = (
                            f"Falha de inferência após {max_retries}"
                            f" retentativas: {str(e)}"
                        )
                    return exec_id, {
                        "status": ExecutionStatus.FAILED,
                        "error": error_message,
                    }
                time.sleep(2**attempt)

        return exec_id, {
            "status": ExecutionStatus.FAILED,
            "error": "Erro desconhecido no loop de inferência.",
        }