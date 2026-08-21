import httpx
import pytest
from ollama import ResponseError
from unittest.mock import MagicMock, patch
from django.core.exceptions import ValidationError

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkStatus,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    MultimodalPrompt,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import BenchmarkExecutor, ExecutionStrategy
from benchmarks.services.benchmark_executor import INFERENCE_TIMEOUT_SECONDS
from hardware_profiles.models import HardwareProfile
from ollama_metrics.services import ResultadoAmostragem


@pytest.fixture
def executor_setup(db):
    """Fixture que prepara o terreno com 1 Modelo Textual, 1 Perfil de Hardware, 1 Prompt e 2 Execuções exigidas."""
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name="Motor Test", number_of_executions=2, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="sha256:111", model_type=ModelType.TEXT, family = "ollama", size = "7B"
    )
    benchmark.slm_models.add(model)
    profile = HardwareProfile.objects.create(name="2cpu-2gb-test", vcpus=2, ram_mb=2048)
    benchmark.hardware_profiles.add(profile)
    TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Olá mundo", expected_response="Olá"
    )
    return benchmark


@pytest.mark.django_db
class TestBenchmarkExecutor:
    def test_prepare_executions_creates_bulk(self, executor_setup):
        executor = BenchmarkExecutor()
        
        # Act
        created_count = executor.prepare_executions(executor_setup)
        
        # Assert
        # 1 Modelo * 1 Prompt * 2 Execuções = 2 instâncias de Execution
        assert created_count == 2
        assert executor_setup.executions.count() == 2
        assert executor_setup.status == BenchmarkStatus.READY
        assert all(e.status == ExecutionStatus.PENDING for e in executor_setup.executions.all())

    def test_reexecucao_incrementa_run_number_e_nao_duplica_por_celula(self, executor_setup):
        """011c (US1, T006): 2ª chamada de prepare_executions() (reexecução
        genuína — já existem execuções) incrementa current_run_number, e a
        contagem da rodada atual por célula continua batendo exatamente com
        number_of_executions (SC-001 — não duplica/acumula, achado F3 do
        /speckit-analyze)."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)  # rodada 1
        executor_setup.refresh_from_db()
        assert executor_setup.current_run_number == 1

        executor.prepare_executions(executor_setup)  # reexecução -> rodada 2
        executor_setup.refresh_from_db()

        assert executor_setup.current_run_number == 2
        current = list(executor_setup.current_run_executions)
        assert len(current) == executor_setup.number_of_executions
        assert all(e.run_number == 2 for e in current)

    def test_reexecucoes_sucessivas_preservam_todas_as_rodadas_distintas(self, executor_setup):
        """011c (Convergence, T028): 3ª e 4ª rodadas seguem incrementando
        run_number normalmente, e TODAS as rodadas anteriores (não só a
        imediatamente anterior) continuam preservadas e distinguíveis entre
        si — spec.md Edge Cases ("reexecutado múltiplas vezes seguidas"),
        achado F1 do /speckit-converge."""
        executor = BenchmarkExecutor()
        ids_por_rodada = {}
        for rodada_esperada in range(1, 5):  # 4 rodadas: 1ª execução + 3 reexecuções
            executor.prepare_executions(executor_setup)
            executor_setup.refresh_from_db()
            assert executor_setup.current_run_number == rodada_esperada
            ids_por_rodada[rodada_esperada] = set(
                str(e.id) for e in executor_setup.current_run_executions
            )

        # Cada rodada tem seu próprio conjunto de ids, sem sobreposição —
        # todas as 4 continuam no banco, nunca reaproveitadas/misturadas.
        todos_os_ids = set()
        for ids_da_rodada in ids_por_rodada.values():
            assert not (ids_da_rodada & todos_os_ids)
            todos_os_ids |= ids_da_rodada

        assert executor_setup.executions.count() == 4 * executor_setup.number_of_executions
        for rodada, ids_esperados in ids_por_rodada.items():
            ids_no_banco = set(
                str(e.id) for e in executor_setup.executions.filter(run_number=rodada)
            )
            assert ids_no_banco == ids_esperados

    def test_primeira_execucao_nao_incrementa_run_number(self, executor_setup):
        """011c (US1, T007): 1ª chamada (benchmark nunca executou) mantém
        current_run_number == 1 — mesmo comportamento de hoje."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)
        executor_setup.refresh_from_db()

        assert executor_setup.current_run_number == 1

    def test_reexecucao_preserva_execucoes_avaliacoes_e_recursos_da_rodada_anterior(
        self, executor_setup
    ):
        """011c (US1, T008): reexecutar não apaga nem altera as execuções da
        rodada anterior — nem as avaliações de qualidade/amostras de
        recurso associadas a elas (FR-004/SC-004)."""
        from benchmarks.models import ResponseEvaluation
        from ollama_metrics.models import ResourceUsageSample

        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)  # rodada 1
        execucao_antiga = executor_setup.executions.first()
        execucao_antiga.status = ExecutionStatus.COMPLETED
        execucao_antiga.generated_response = "Resposta da rodada 1"
        execucao_antiga.save()
        ResponseEvaluation.objects.create(
            execution=execucao_antiga, score=0.8, rationale="OK",
            judge_model="gemini-2.5-flash",
        )
        ResourceUsageSample.objects.create(
            execution_id=str(execucao_antiga.id), peak_ram_mb=1500.0,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )

        executor.prepare_executions(executor_setup)  # reexecução -> rodada 2

        execucao_antiga.refresh_from_db()
        assert execucao_antiga.run_number == 1
        assert execucao_antiga.generated_response == "Resposta da rodada 1"
        assert ResponseEvaluation.objects.filter(execution=execucao_antiga).exists()
        assert ResourceUsageSample.objects.filter(
            execution_id=str(execucao_antiga.id)
        ).exists()

    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_resume_nao_cria_rodada_nova_quando_ha_pending(
        self, mock_docker_running, executor_setup, monkeypatch
    ):
        """011c (US2, T023): benchmark com execuções COMPLETED e PENDING
        (execução interrompida no meio) — disparar de novo NÃO chama
        prepare_executions() (não cria rodada nova), só continua
        processando as PENDING já existentes da mesma rodada."""
        mock_docker_running.return_value = True

        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)  # rodada 1: 2 execuções
        execucoes = list(executor_setup.executions.all())
        execucoes[0].status = ExecutionStatus.COMPLETED
        execucoes[0].save()
        # execucoes[1] continua PENDING -> execução interrompida no meio.

        chamadas_prepare = []
        original_prepare = executor.prepare_executions
        def _spy_prepare(benchmark):
            chamadas_prepare.append(benchmark)
            return original_prepare(benchmark)
        monkeypatch.setattr(executor, "prepare_executions", _spy_prepare)
        monkeypatch.setattr(executor, "_run_profile_cells", lambda *a, **k: None)

        executor.execute_all(executor_setup)

        assert chamadas_prepare == []
        executor_setup.refresh_from_db()
        assert executor_setup.current_run_number == 1
        assert executor_setup.executions.count() == 2

    def test_get_progress_ignora_rodada_anterior(self, two_profile_setup):
        """011c (US1, T009): get_progress() conta só execuções da rodada
        atual — reexecutar não soma o total da rodada anterior."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(two_profile_setup)  # rodada 1: 4 execuções
        for execution in two_profile_setup.executions.all():
            execution.status = ExecutionStatus.COMPLETED
            execution.save()

        executor.prepare_executions(two_profile_setup)  # rodada 2: mais 4 (PENDING)

        progress = executor.get_progress(two_profile_setup)

        assert progress["total_executions"] == 4
        assert progress["pending"] == 4
        assert progress["completed"] == 0

    @patch("benchmarks.services.ollama_service.Client")
    def test_execute_all_sequential_success(self, mock_client_class, executor_setup):
        mock_client = mock_client_class.return_value
        mock_client.generate.return_value = {
            "response": "Olá!", "eval_count": 15
        }

        executor = BenchmarkExecutor()
        
        # Act
        progress = executor.execute_all(executor_setup, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Assert
        executor_setup.refresh_from_db()
        assert executor_setup.status == BenchmarkStatus.COMPLETED
        assert executor_setup.executions.filter(status=ExecutionStatus.COMPLETED).count() == 2
        
        first_exec = executor_setup.executions.first()
        assert first_exec.generated_response == "Olá!"
        assert first_exec.generated_tokens == 15
        assert first_exec.response_time > 0.0
        assert mock_client.generate.call_count == 2
        assert progress["percentage"] == 100.0

    @patch("benchmarks.services.ollama_service.Client")
    def test_multimodal_soft_skip_for_text_model(self, mock_client_class, executor_setup):
        # Adicionar um prompt multimodal pulável a um modelo estritamente textual
        tiny_png_base64 = (
            "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwAC"
            "TGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
        )
        MultimodalPrompt.objects.create(
            benchmark_config=executor_setup,
            label="img1",
            text="Analise",
            image_base64=tiny_png_base64,
            image_size=len(tiny_png_base64),
            can_be_skipped=True
        )

        mock_client = mock_client_class.return_value
        mock_client.generate.return_value = {"response": "Texto OK", "eval_count": 5}
        
        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup, strategy=ExecutionStrategy.SEQUENTIAL)
        
        executor_setup.refresh_from_db()
        # Teremos 4 execuções (1 TextPrompt * 2 + 1 MultimodalPrompt * 2)
        assert executor_setup.executions.count() == 4
        
        skipped_executions = executor_setup.executions.filter(
            prompt__multimodalprompt__isnull=False
        )
        
        for skipped in skipped_executions:
            assert skipped.status == ExecutionStatus.SKIPPED
            assert "[SKIPPED]" in skipped.generated_response
            assert skipped.metrics.get("skipped") is True
            
        # O Client (API do Ollama) só deve ter sido chamado 2 vezes (para o TextPrompt)
        assert mock_client.generate.call_count == 2
        # MultimodalChat NÃO deve ter sido chamado, pois deu soft-skip antes
        assert mock_client.chat.call_count == 0

    @patch("benchmarks.services.ollama_service.Client")
    @patch("time.sleep") # Mock do sleep para o teste não demorar 7 segundos (1+2+4)
    def test_exponential_backoff_and_failure(self, mock_sleep, mock_client_class, executor_setup):
        mock_client = mock_client_class.return_value
        mock_client.generate.side_effect = Exception("Falha de Conexão Simulada")
        
        executor = BenchmarkExecutor()
        
        # Act
        executor.execute_all(executor_setup, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Assert
        executor_setup.refresh_from_db()
        assert executor_setup.status == BenchmarkStatus.COMPLETED
        
        first_exec = executor_setup.executions.first()
        assert first_exec.status == ExecutionStatus.FAILED
        assert "Falha de inferência após 3 retentativas" in first_exec.error
        
        # 2 execuções totais. Cada execução tenta 4 vezes (1 original + 3 retries)
        # O Client do ollama deve ser chamado 8 vezes totais, falhando todas
        assert mock_client.generate.call_count == 8
        # O sleep (backoff) deve ter sido chamado 6 vezes (3 para cada execução)
        assert mock_sleep.call_count == 6

    def test_cancel_benchmark(self, executor_setup):
        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)

        # Act
        executor.cancel_benchmark(executor_setup)

        # Assert
        executor_setup.refresh_from_db()
        assert executor_setup.status == BenchmarkStatus.CANCELLED
        assert all(e.status == ExecutionStatus.CANCELLED for e in executor_setup.executions.all())


@pytest.fixture
def two_profile_setup(db):
    """2 Modelos, 2 Perfis de Hardware, 1 Prompt, N=1 (matriz 2x2x1x1 = 4 células)."""
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name="Multi Perfil Test", number_of_executions=1, generation_parameters=params
    )
    model_a = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="sha256:aaa", model_type=ModelType.TEXT, family="ollama", size="7B"
    )
    model_b = SlmModel.objects.create(
        name="phi3", tag="latest", exact_version="sha256:bbb", model_type=ModelType.TEXT, family="ollama", size="3B"
    )
    benchmark.slm_models.add(model_a, model_b)
    profile_1 = HardwareProfile.objects.create(name="perfil-1", vcpus=2, ram_mb=2048)
    profile_2 = HardwareProfile.objects.create(name="perfil-2", vcpus=4, ram_mb=4096)
    benchmark.hardware_profiles.add(profile_1, profile_2)
    TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Olá mundo", expected_response="Olá"
    )
    return benchmark


@pytest.fixture
def two_models_one_profile_setup(db):
    """2 Modelos, 1 Perfil de Hardware, 1 Prompt, N=2 (matriz 2x1x1x2 = 4
    células, ambos os modelos no mesmo container restrito) — US-13b."""
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name="Dois Modelos Um Perfil Test", number_of_executions=2, generation_parameters=params
    )
    model_a = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="sha256:aaa", model_type=ModelType.TEXT, family="ollama", size="7B"
    )
    model_b = SlmModel.objects.create(
        name="phi3", tag="latest", exact_version="sha256:bbb", model_type=ModelType.TEXT, family="ollama", size="3B"
    )
    benchmark.slm_models.add(model_a, model_b)
    profile = HardwareProfile.objects.create(name="perfil-unico", vcpus=2, ram_mb=2048)
    benchmark.hardware_profiles.add(profile)
    TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Olá mundo", expected_response="Olá"
    )
    return benchmark


def _mock_container_cm(container_mock):
    """Constrói um mock de context manager, como o retorno de iniciar_servico_restrito."""
    cm = MagicMock()
    cm.__enter__.return_value = container_mock
    cm.__exit__.return_value = False
    return cm


class _TrackingContainerCM:
    """Context manager que registra entrada/saída num tracker compartilhado
    (US-11b), pra provar formalmente que `execute_all` nunca tem mais de um
    container restrito ativo ao mesmo tempo — mesmo mecanismo de
    `_mock_container_cm`, mas instrumentado."""

    def __init__(self, container_mock, tracker):
        self._container = container_mock
        self._tracker = tracker

    def __enter__(self):
        self._tracker["active"] += 1
        self._tracker["snapshots"].append(self._tracker["active"])
        self._tracker["events"].append(("enter", self._container.id))
        return self._container

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._tracker["active"] -= 1
        self._tracker["snapshots"].append(self._tracker["active"])
        self._tracker["events"].append(("exit", self._container.id))
        return False


@pytest.mark.django_db
class TestBenchmarkExecutorHardwareProfiles:
    def test_prepare_executions_creates_full_matrix_with_profiles(self, two_profile_setup):
        executor = BenchmarkExecutor()

        created_count = executor.prepare_executions(two_profile_setup)

        # 2 modelos * 2 perfis * 1 prompt * 1 execução = 4
        assert created_count == 4
        assert two_profile_setup.executions.count() == 4
        profile_ids_used = set(
            two_profile_setup.executions.values_list("hardware_profile_id", flat=True)
        )
        assert profile_ids_used == set(
            two_profile_setup.hardware_profiles.values_list("id", flat=True)
        )

    def test_prepare_executions_nao_gera_repeticao_extra_por_causa_do_cold_start(
        self, executor_setup
    ):
        """US-13b (FR-006a, achado E2 do /speckit-analyze): o cold start
        consome uma das N repetições configuradas — prepare_executions
        continua gerando exatamente N Execution por célula, sem nenhuma
        repetição extra pra compensar a exclusão do cold start das
        estatísticas (US2). Regressão contra uma futura mudança acidental
        em prepare_executions que tente "compensar" isso."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        executor = BenchmarkExecutor()

        created_count = executor.prepare_executions(executor_setup)

        assert created_count == executor_setup.number_of_executions == 2
        assert executor_setup.executions.count() == 2
        attempt_numbers = sorted(
            executor_setup.executions.values_list("attempt_number", flat=True)
        )
        assert attempt_numbers == [1, 2]

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_execute_all_forces_sequential_when_profiles_present(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, two_profile_setup
    ):
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _mock_container_cm(container_1),
            _mock_container_cm(container_2),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 3
        }

        executor = BenchmarkExecutor()

        # strategy PARALLEL_4 é solicitada, mas deve ser ignorada por completo
        progress = executor.execute_all(two_profile_setup, strategy="PARALLEL_4")

        assert progress["percentage"] == 100.0
        # Um container por perfil (2 perfis) — nunca simultâneos, pois
        # `iniciar_servico_restrito` só é chamado de novo depois do `with`
        # anterior já ter saído (mock context manager síncrono).
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 2

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_oom_failure_has_no_retry_and_restarts_container(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _mock_container_cm(container_1),
            _mock_container_cm(container_2),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]
        mock_executor_instance.verificou_oom.return_value = True

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        # Primeira chamada (célula 1) falha -> vira OOM; segunda (célula 2) sucede
        mock_ollama_instance.generate_response.side_effect = [
            Exception("conexão perdida - servidor morreu"),
            {"response": "ok", "eval_count": 7},
        ]

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        executor_setup.refresh_from_db()
        executions = list(executor_setup.executions.order_by("attempt_number"))
        assert len(executions) == 2

        failed = [e for e in executions if e.status == ExecutionStatus.FAILED]
        completed = [e for e in executions if e.status == ExecutionStatus.COMPLETED]
        assert len(failed) == 1
        assert len(completed) == 1
        assert "(OOM)" in failed[0].error
        # US-13b (FR-003): a célula que falhou não fica marcada cold nem
        # warm (FR-009); a célula seguinte, processada já no container
        # recriado, volta a ser cold start — o modelo não estava residente
        # nesse container novo, mesmo sendo o mesmo modelo de antes.
        assert failed[0].is_cold_start is None
        assert completed[0].is_cold_start is True

        # Sem retry: só 1 chamada ao client para a célula que falhou + 1 para a que sucedeu
        assert mock_ollama_instance.generate_response.call_count == 2
        # Container reiniciado: iniciar_servico_restrito chamado 2 vezes
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 2

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_timeout_failure_has_no_retry_and_restarts_container(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        """US-12 (US1): uma célula cuja chamada ao Ollama estoura o timeout
        fica TIMEOUT, sem retry, e o container do perfil é recriado antes da
        próxima célula (FR-001/FR-002/FR-007)."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _mock_container_cm(container_1),
            _mock_container_cm(container_2),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]
        # Sem OOM neste cenário — precisa ser explícito, pois um MagicMock
        # não configurado é truthy por padrão e mascararia o caminho de
        # timeout com o de OOM.
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        # Primeira chamada (célula 1) trava -> vira TIMEOUT; segunda (célula 2) sucede
        mock_ollama_instance.generate_response.side_effect = [
            httpx.ReadTimeout("timed out"),
            {"response": "ok", "eval_count": 7},
        ]

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        executor_setup.refresh_from_db()
        executions = list(executor_setup.executions.order_by("attempt_number"))
        assert len(executions) == 2

        timed_out = [e for e in executions if e.status == ExecutionStatus.TIMEOUT]
        completed = [e for e in executions if e.status == ExecutionStatus.COMPLETED]
        assert len(timed_out) == 1
        assert len(completed) == 1
        assert "Timeout" in timed_out[0].error
        # US-13b (FR-003): mesmo raciocínio do teste de OOM acima — a célula
        # travada não fica marcada cold nem warm (FR-009); a célula seguinte
        # é cold start de novo, pois o container foi recriado.
        assert timed_out[0].is_cold_start is None
        assert completed[0].is_cold_start is True

        # Sem retry: só 1 chamada ao client para a célula travada + 1 para a que sucedeu
        assert mock_ollama_instance.generate_response.call_count == 2
        # Container reiniciado: iniciar_servico_restrito chamado 2 vezes
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 2

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_falha_na_primeira_tentativa_mantem_proxima_como_cold_start(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        """US-13b (US1, Edge Case): quando a 1ª tentativa de uma célula
        falha com erro genérico e só sucede numa retentativa interna do
        próprio _process_task, essa Execution continua sendo cold start —
        o modelo só chegou a carregar de verdade na tentativa que teve
        sucesso, então o retry não vira "warm" por engano."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        # Célula 1: falha na 1ª tentativa (erro genérico), sucede na retry
        # interna seguinte. Célula 2: sucede de primeira.
        mock_ollama_instance.generate_response.side_effect = [
            Exception("erro transitório de rede"),
            {"response": "ok", "eval_count": 5},
            {"response": "ok2", "eval_count": 6},
        ]

        executor = BenchmarkExecutor()
        with patch("time.sleep"):
            executor.execute_all(executor_setup)

        executor_setup.refresh_from_db()
        executions = list(executor_setup.executions.order_by("attempt_number"))
        assert len(executions) == 2
        assert all(e.status == ExecutionStatus.COMPLETED for e in executions)

        # A célula 1 só teve sucesso na 2ª tentativa interna, mas continua
        # cold start (era a 1ª vez que o modelo carregava com sucesso).
        assert executions[0].is_cold_start is True
        # A célula 2 é warm — o modelo já estava residente desde a célula 1.
        assert executions[1].is_cold_start is False

        # 3 chamadas ao client: 2 pra célula 1 (1 falha + 1 retry) + 1 pra célula 2
        assert mock_ollama_instance.generate_response.call_count == 3
        # Nenhuma falha chega a derrubar o container (erro genérico não é
        # OOM nem timeout) -> container nunca recriado.
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 1

    @patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_process_task_repassa_container_id_real_para_o_resource_sampler(
        self,
        mock_docker_running,
        mock_executor_class,
        mock_ollama_class,
        mock_medir_recursos,
        executor_setup,
    ):
        """US-15/US-15b (T019): o container.id real do perfil (retornado por
        iniciar_servico_restrito) é repassado como container_ref para
        medir_recursos_durante, pra que o ResourceSampler consiga de fato
        resolver a estratégia docker_stats no fluxo real de execução — sem
        isso, _resolve_target() sempre caía em "unavailable" (gap
        documentado em specs/015-metricas-consumo-recursos, Gap Conhecido)."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="container-real-abc123")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True

        mock_medir_recursos.return_value = (
            {"response": "ok", "eval_count": 5},
            ResultadoAmostragem(
                peak_ram_mb=None,
                avg_cpu_percent=None,
                sample_count=0,
                sampling_method="unavailable",
                samples=[],
            ),
        )

        executor = BenchmarkExecutor()
        with patch("time.sleep"):
            executor.execute_all(executor_setup)

        # 2 células -> 2 chamadas a medir_recursos_durante, ambas com o
        # container.id real do container recém-criado para o perfil.
        assert mock_medir_recursos.call_count == 2
        for call in mock_medir_recursos.call_args_list:
            assert call.kwargs["container_ref"] == "container-real-abc123"

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_primeira_execucao_de_um_modelo_e_cold_start_demais_warm(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        """US-13b (US1): a primeira execução bem-sucedida de um modelo,
        dentro do ciclo de vida do container do perfil, é cold start; as
        seguintes do mesmo modelo (mesmo container) são warm."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _mock_container_cm(container_1),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111"]
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 7
        }

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        executor_setup.refresh_from_db()
        executions = list(executor_setup.executions.order_by("attempt_number"))
        assert len(executions) == 2
        assert executions[0].status == ExecutionStatus.COMPLETED
        assert executions[1].status == ExecutionStatus.COMPLETED
        assert executions[0].is_cold_start is True
        assert executions[1].is_cold_start is False

        # Nenhuma falha nesse cenário -> container nunca precisa ser
        # recriado; as duas células rodam no mesmo container.
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 1

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_keep_alive_explicito_em_toda_chamada_de_inferencia(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        """US-13b (US3): toda chamada de inferência despachada por
        _run_profile_cells passa keep_alive=-1 explícito (FR-004) — não
        depende do timeout implícito de residência do Ollama."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 7
        }

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        assert mock_ollama_instance.generate_response.call_count == 2
        for call in mock_ollama_instance.generate_response.call_args_list:
            assert call.kwargs["keep_alive"] == -1

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_troca_de_modelo_descarrega_modelo_anterior_antes_de_trocar(
        self, mock_docker_running, mock_executor_class, mock_ollama_class,
        two_models_one_profile_setup,
    ):
        """US-13b (US3, FR-004a): ao trocar de modelo dentro do mesmo
        container, o modelo anterior é descarregado explicitamente antes
        da 1ª chamada do novo modelo."""
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 7
        }

        executor = BenchmarkExecutor()
        executor.execute_all(two_models_one_profile_setup)

        two_models_one_profile_setup.refresh_from_db()
        executions = list(
            two_models_one_profile_setup.executions.order_by("created_at", "attempt_number")
        )
        # task["model_name"] (o que chega em generate_response/unload_model)
        # é get_ollama_reference() (nome:tag) — get_exact_version()
        # (nome@sha256:hash) é só metadado de reprodutibilidade, o Ollama
        # rejeita esse formato em generate/chat com 400 "invalid model name".
        first_model_name = executions[0].model.get_ollama_reference()
        second_model_name = next(
            e.model.get_ollama_reference()
            for e in executions
            if e.model.get_ollama_reference() != first_model_name
        )

        # unload_model chamado exatamente 1x — só na troca (1º->2º modelo);
        # nunca ao trocar entre repetições do MESMO modelo, nem no fim.
        mock_ollama_instance.unload_model.assert_called_once_with(first_model_name)

        # Ordem: o unload do 1º modelo acontece antes da 1ª chamada de
        # generate_response cujo model_name já é o 2º modelo.
        unload_call_index = None
        first_call_of_second_model_index = None
        for i, call in enumerate(mock_ollama_instance.mock_calls):
            name = call[0]
            if name == "unload_model" and unload_call_index is None:
                unload_call_index = i
            if (
                name == "generate_response"
                and call.kwargs.get("model_name") == second_model_name
                and first_call_of_second_model_index is None
            ):
                first_call_of_second_model_index = i
        assert unload_call_index is not None
        assert first_call_of_second_model_index is not None
        assert unload_call_index < first_call_of_second_model_index

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_falha_ao_descarregar_modelo_nao_interrompe_celula_seguinte(
        self, mock_docker_running, mock_executor_class, mock_ollama_class,
        two_models_one_profile_setup,
    ):
        """US-13b (US3, FR-004a): unload_model é best-effort — se falhar,
        a célula seguinte (do novo modelo) ainda é processada normalmente,
        em vez de derrubar o processamento do perfil."""
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 7
        }
        mock_ollama_instance.unload_model.side_effect = Exception(
            "falha ao descarregar"
        )

        executor = BenchmarkExecutor()
        # A própria falha do unload_model não deve propagar até aqui —
        # OllamaService.unload_model já é best-effort (T017), mas o
        # executor não deveria precisar de proteção extra pra isso.
        executor.execute_all(two_models_one_profile_setup)

        two_models_one_profile_setup.refresh_from_db()
        executions = list(two_models_one_profile_setup.executions.all())
        assert len(executions) == 4
        assert all(e.status == ExecutionStatus.COMPLETED for e in executions)
        # Container nunca precisou ser recriado — a falha do unload não é
        # tratada como OOM/timeout.
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 1

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_troca_de_modelo_produz_novo_cold_start(
        self, mock_docker_running, mock_executor_class, mock_ollama_class,
        two_models_one_profile_setup,
    ):
        """US-13b (US1): a primeira execução do 2º modelo é cold start,
        mesmo que o 1º modelo já tivesse execuções warm registradas antes
        da troca (spec.md, Acceptance Scenario 3)."""
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _mock_container_cm(container_1),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111"]
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 7
        }

        executor = BenchmarkExecutor()
        executor.execute_all(two_models_one_profile_setup)

        two_models_one_profile_setup.refresh_from_db()
        executions = list(
            two_models_one_profile_setup.executions.order_by("created_at", "attempt_number")
        )
        assert len(executions) == 4
        assert all(e.status == ExecutionStatus.COMPLETED for e in executions)

        # Não assume qual modelo é processado primeiro — só que a ordem de
        # processamento agrupa as 2 tentativas de cada modelo, e que cada
        # grupo começa cold e termina warm, mesmo o 2º grupo (2º modelo)
        # vindo depois de o 1º já estar warm.
        first_model_name = executions[0].model.name
        group_1 = sorted(
            (e for e in executions if e.model.name == first_model_name),
            key=lambda e: e.attempt_number,
        )
        group_2 = sorted(
            (e for e in executions if e.model.name != first_model_name),
            key=lambda e: e.attempt_number,
        )
        assert len(group_1) == 2
        assert len(group_2) == 2
        assert group_1[0].is_cold_start is True
        assert group_1[1].is_cold_start is False
        assert group_2[0].is_cold_start is True
        assert group_2[1].is_cold_start is False

        # Nenhuma falha -> container nunca recriado, os dois modelos
        # processados no mesmo container restrito.
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 1

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_execucao_falhada_pulada_ou_timeout_mantem_is_cold_start_none(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, db
    ):
        """US-13b (US1, FR-009 — achado E1 do /speckit-analyze): uma
        execução que termina FAILED, TIMEOUT ou SKIPPED nunca fica marcada
        cold nem warm nela mesma (diferente de T010, que só verifica a
        célula SEGUINTE ao reinício)."""
        mock_docker_running.return_value = True

        params = GenerationParameters.objects.create(temperature=0.7)
        benchmark = BenchmarkConfig.objects.create(
            name="FR-009 Test", number_of_executions=1, generation_parameters=params
        )
        model = SlmModel.objects.create(
            name="llama3", tag="latest", exact_version="sha256:fr009",
            model_type=ModelType.TEXT, family="ollama", size="7B",
        )
        benchmark.slm_models.add(model)
        profile = HardwareProfile.objects.create(name="perfil-fr009", vcpus=2, ram_mb=2048)
        benchmark.hardware_profiles.add(profile)
        TextPrompt.objects.create(
            benchmark_config=benchmark, label="falha", text="prompt que falha"
        )
        TextPrompt.objects.create(
            benchmark_config=benchmark, label="trava", text="prompt que trava"
        )
        tiny_png_base64 = (
            "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwAC"
            "TGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
        )
        MultimodalPrompt.objects.create(
            benchmark_config=benchmark,
            label="pulavel",
            text="Analise",
            image_base64=tiny_png_base64,
            image_size=len(tiny_png_base64),
            can_be_skipped=True,
        )

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        def _fake_generate_response(*, model_name, prompt, options=None, **_kwargs):
            # side_effect por conteúdo do prompt, não por posição — não
            # depende da ordem de iteração entre os 3 prompts.
            if prompt == "prompt que falha":
                raise Exception("erro genérico transitório")
            if prompt == "prompt que trava":
                raise httpx.ReadTimeout("timed out")
            return {"response": "não deveria chegar aqui", "eval_count": 1}

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.side_effect = _fake_generate_response

        executor = BenchmarkExecutor()
        with patch("time.sleep"):
            executor.execute_all(benchmark)

        benchmark.refresh_from_db()
        by_label = {e.prompt.label: e for e in benchmark.executions.select_related("prompt")}
        assert by_label["falha"].status == ExecutionStatus.FAILED
        assert by_label["trava"].status == ExecutionStatus.TIMEOUT
        assert by_label["pulavel"].status == ExecutionStatus.SKIPPED

        assert by_label["falha"].is_cold_start is None
        assert by_label["trava"].is_cold_start is None
        assert by_label["pulavel"].is_cold_start is None

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_model_load_failure_reason_e_distinguivel(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        """US-12 (US3): uma falha de carregamento de modelo (404 do daemon
        Ollama) gera um motivo distinguível de um erro de inferência
        genérico (FR-008)."""
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "1111"
        mock_executor_instance.verificou_oom.return_value = False

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.side_effect = ResponseError(
            "model 'inexistente' not found, try pulling it first",
            status_code=404,
        )

        executor = BenchmarkExecutor()
        with patch("time.sleep"):
            executor.execute_all(executor_setup)

        executor_setup.refresh_from_db()
        failed = list(
            executor_setup.executions.filter(status=ExecutionStatus.FAILED)
        )
        assert len(failed) == 2
        for execution in failed:
            assert "Falha ao carregar modelo" in execution.error
            assert "Falha de inferência após" not in execution.error

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_ollama_service_targets_profile_container_port(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        mock_executor_instance.iniciar_servico_restrito.return_value = _mock_container_cm(
            container_1
        )
        mock_executor_instance.obter_porta_publicada.return_value = "32768"

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 1
        }

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        mock_ollama_class.assert_any_call(
            host="http://localhost:32768", timeout=INFERENCE_TIMEOUT_SECONDS
        )

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_results_persist_after_container_teardown(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        cm = _mock_container_cm(container_1)
        mock_executor_instance.iniciar_servico_restrito.return_value = cm
        mock_executor_instance.obter_porta_publicada.return_value = "1111"

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "resposta final", "eval_count": 9
        }

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        # O container "saiu" do context manager (teardown ocorreu)
        cm.__exit__.assert_called()

        # Os resultados continuam íntegros consultando direto do banco
        persisted = list(Execution.objects.filter(benchmark=executor_setup))
        assert len(persisted) == 2
        for execution in persisted:
            assert execution.status == ExecutionStatus.COMPLETED
            assert execution.generated_response == "resposta final"
            assert execution.generated_tokens == 9
            assert execution.hardware_profile is not None

    def test_execute_all_without_profile_raises_clear_error(self, db):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Sem Perfil", number_of_executions=1, generation_parameters=params
        )
        model = SlmModel.objects.create(
            name="llama3", tag="latest", exact_version="sha256:noprofile",
            model_type=ModelType.TEXT, family="ollama", size="7B",
        )
        benchmark.slm_models.add(model)
        TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="oi"
        )

        executor = BenchmarkExecutor()
        with pytest.raises(RuntimeError, match="perfil de hardware"):
            executor.execute_all(benchmark)

    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_execute_all_with_docker_unavailable_raises_clear_error(
        self, mock_docker_running, executor_setup
    ):
        mock_docker_running.return_value = False

        executor = BenchmarkExecutor()
        with pytest.raises(RuntimeError, match="indisponível"):
            executor.execute_all(executor_setup)

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_nunca_mais_de_um_container_ativo_simultaneamente(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, two_profile_setup
    ):
        """US-11b (US1/T004): com 2 perfis e 2 modelos, o contador de
        containers ativos nunca pode passar de 1 durante toda a execução."""
        mock_docker_running.return_value = True

        tracker = {"active": 0, "snapshots": [], "events": []}
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")

        mock_executor_instance = mock_executor_class.return_value
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _TrackingContainerCM(container_1, tracker),
            _TrackingContainerCM(container_2, tracker),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 3
        }

        executor = BenchmarkExecutor()
        executor.execute_all(two_profile_setup)

        assert tracker["snapshots"], "nenhuma entrada/saída de container foi registrada"
        assert max(tracker["snapshots"]) <= 1
        assert tracker["active"] == 0
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 2

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_nunca_mais_de_um_container_ativo_com_reinicio_por_oom(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, executor_setup
    ):
        """US-11b (US1/T005): mesma garantia de T004, mas cobrindo o
        reinício de container no meio de um perfil por OOM — o contador de
        containers ativos não pode passar de 1 nem durante a troca."""
        # executor_setup: 1 perfil, 1 modelo, 1 prompt, N=2 -> 2 células
        mock_docker_running.return_value = True

        tracker = {"active": 0, "snapshots": [], "events": []}
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")

        mock_executor_instance = mock_executor_class.return_value
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _TrackingContainerCM(container_1, tracker),
            _TrackingContainerCM(container_2, tracker),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]
        mock_executor_instance.verificou_oom.return_value = True

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        # Primeira chamada (célula 1) falha -> vira OOM, força reinício; segunda sucede
        mock_ollama_instance.generate_response.side_effect = [
            Exception("conexão perdida - servidor morreu"),
            {"response": "ok", "eval_count": 7},
        ]

        executor = BenchmarkExecutor()
        executor.execute_all(executor_setup)

        assert tracker["snapshots"], "nenhuma entrada/saída de container foi registrada"
        assert max(tracker["snapshots"]) <= 1
        assert tracker["active"] == 0
        # Reinício por OOM: 2 containers criados para o mesmo perfil
        assert mock_executor_instance.iniciar_servico_restrito.call_count == 2

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_celula_so_comeca_apos_persistencia_da_celula_anterior(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, two_profile_setup
    ):
        """US-11b (US2/T006): a próxima célula só começa a ser processada
        depois que o resultado da célula anterior foi persistido — nunca há
        duas células "abertas" (iniciada mas não persistida) ao mesmo tempo."""
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _mock_container_cm(container_1),
            _mock_container_cm(container_2),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 3
        }

        events: list[tuple[str, str]] = []

        original_process_task = BenchmarkExecutor._process_task

        def tracking_process_task(self, task, options, **kwargs):
            events.append(("start", task["exec_id"]))
            return original_process_task(self, task, options, **kwargs)

        real_filter = Execution.objects.filter

        def tracking_filter(*args, **kwargs):
            qs = real_filter(*args, **kwargs)
            pk = kwargs.get("pk")
            original_update = qs.update

            def tracking_update(**update_kwargs):
                result = original_update(**update_kwargs)
                events.append(("persist", pk))
                return result

            qs.update = tracking_update
            return qs

        executor = BenchmarkExecutor()
        with patch.object(BenchmarkExecutor, "_process_task", tracking_process_task), \
             patch.object(Execution.objects, "filter", side_effect=tracking_filter):
            executor.execute_all(two_profile_setup)

        # 4 células no total (2 perfis x 2 modelos x 1 prompt x 1 execução)
        assert len(events) == 8

        open_exec_id = None
        for kind, exec_id in events:
            if kind == "start":
                assert open_exec_id is None, (
                    "célula "
                    f"{exec_id} começou antes da persistência da célula anterior"
                )
                open_exec_id = exec_id
            else:
                assert open_exec_id == str(exec_id), (
                    "persistência não corresponde à célula em processamento"
                )
                open_exec_id = None
        assert open_exec_id is None

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_container_do_perfil_anterior_encerra_antes_do_proximo_iniciar(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, two_profile_setup
    ):
        """US-11b (US2/T007): o container do perfil A encerra (exit) antes
        do container do perfil B iniciar (enter) — sem sobreposição na
        troca de perfil."""
        mock_docker_running.return_value = True

        tracker = {"active": 0, "snapshots": [], "events": []}
        container_1 = MagicMock(id="c1")
        container_2 = MagicMock(id="c2")

        mock_executor_instance = mock_executor_class.return_value
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            _TrackingContainerCM(container_1, tracker),
            _TrackingContainerCM(container_2, tracker),
        ]
        mock_executor_instance.obter_porta_publicada.side_effect = ["1111", "2222"]

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 3
        }

        executor = BenchmarkExecutor()
        executor.execute_all(two_profile_setup)

        # Um container por perfil, sem reinício por OOM: encerra o de "c1"
        # completamente antes de abrir o de "c2".
        assert tracker["events"] == [
            ("enter", "c1"), ("exit", "c1"),
            ("enter", "c2"), ("exit", "c2"),
        ]

    @patch("benchmarks.services.benchmark_executor.OllamaService")
    @patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_falha_de_infraestrutura_do_perfil_nao_trava_execucao(
        self, mock_docker_running, mock_executor_class, mock_ollama_class, two_profile_setup
    ):
        """US-12 (US1, Edge Case do spec.md): se o container restrito de um
        perfil nunca fica pronto (falha de infraestrutura, não de uma célula
        específica), as células pendentes desse perfil são marcadas FAILED
        e a execução segue normalmente para o próximo perfil (FR-003)."""
        mock_docker_running.return_value = True

        mock_executor_instance = mock_executor_class.return_value
        container_2 = MagicMock(id="c2")
        mock_executor_instance.iniciar_servico_restrito.side_effect = [
            RuntimeError("Container Ollama restrito não ficou pronto a tempo"),
            _mock_container_cm(container_2),
        ]
        mock_executor_instance.obter_porta_publicada.return_value = "2222"

        mock_ollama_instance = mock_ollama_class.return_value
        mock_ollama_instance.test_connection.return_value = True
        mock_ollama_instance.generate_response.return_value = {
            "response": "ok", "eval_count": 3
        }

        executor = BenchmarkExecutor()
        progress = executor.execute_all(two_profile_setup)

        # two_profile_setup: 2 modelos * 2 perfis * 1 prompt * 1 execução = 4 células
        assert progress["percentage"] == 100.0

        failed = list(
            two_profile_setup.executions.filter(status=ExecutionStatus.FAILED)
        )
        completed = list(
            two_profile_setup.executions.filter(status=ExecutionStatus.COMPLETED)
        )
        # 2 células do perfil que nunca ficou pronto -> FAILED
        assert len(failed) == 2
        assert all("Falha de infraestrutura" in e.error for e in failed)
        # 2 células do outro perfil processadas normalmente
        assert len(completed) == 2


@pytest.mark.django_db
class TestBenchmarkExecutorProgressWithProfiles:
    def test_get_progress_reflects_matrix_with_profiles(self, two_profile_setup):
        executor = BenchmarkExecutor()
        executor.prepare_executions(two_profile_setup)

        # two_profile_setup: 2 modelos * 2 perfis * 1 prompt * 1 execução = 4 células
        assert two_profile_setup.executions.count() == 4

        # Marca metade como concluída manualmente, simulando execução parcial
        half = list(two_profile_setup.executions.all()[:2])
        for execution in half:
            execution.status = ExecutionStatus.COMPLETED
            execution.save()

        progress = executor.get_progress(two_profile_setup)

        assert progress["total_executions"] == 4
        assert progress["completed"] == 2
        assert progress["percentage"] == 50.0

    def test_get_progress_conta_timeout_como_falha(self, two_profile_setup):
        """US-12 (US1): células TIMEOUT contam como falha no resumo de
        progresso (FR-006), mesmo sem terem sido geradas por _process_task
        nesta chamada — status setado direto via ORM."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(two_profile_setup)

        executions = list(two_profile_setup.executions.all())
        executions[0].status = ExecutionStatus.TIMEOUT
        executions[0].save()
        executions[1].status = ExecutionStatus.FAILED
        executions[1].save()

        progress = executor.get_progress(two_profile_setup)

        assert progress["failed"] == 2
        assert progress["pending"] == 2

    def test_get_progress_conta_pulada_separado_de_completa(self, two_profile_setup):
        """US-12 (US2): células SKIPPED contam separadamente de COMPLETED no
        resumo de progresso (FR-006), inclusive no caso limite de um
        benchmark inteiramente pulável (Edge Case do spec.md)."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(two_profile_setup)

        executions = list(two_profile_setup.executions.all())
        executions[0].status = ExecutionStatus.SKIPPED
        executions[0].save()
        executions[1].status = ExecutionStatus.COMPLETED
        executions[1].save()

        progress = executor.get_progress(two_profile_setup)

        assert progress["skipped"] == 1
        assert progress["completed"] == 1

        # Caso limite: todas as células puladas -> 100% pulada, 0% completa/falhada
        for execution in two_profile_setup.executions.all():
            execution.status = ExecutionStatus.SKIPPED
            execution.save()

        progress_all_skipped = executor.get_progress(two_profile_setup)
        assert progress_all_skipped["skipped"] == 4
        assert progress_all_skipped["completed"] == 0
        assert progress_all_skipped["failed"] == 0
        assert progress_all_skipped["percentage"] == 100.0


@pytest.mark.django_db
class TestGenerateResultsPorCelula:
    """020a (US1): generate_results() agrega latência por célula (modelo x
    perfil x prompt) em vez de misturar o benchmark inteiro num só bloco."""

    def test_generate_results_ignora_rodada_anterior(self, executor_setup):
        """011c (US1, T010): generate_results() (US-20a) agrega estatísticas
        só com execuções da rodada atual — latência da rodada anterior não
        entra na mediana."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)  # rodada 1
        for execution in executor_setup.executions.all():
            execution.status = ExecutionStatus.COMPLETED
            execution.response_time = 100.0
            execution.is_cold_start = False
            execution.generated_tokens = 10
            execution.save()

        executor.prepare_executions(executor_setup)  # reexecução -> rodada 2
        for execution in executor_setup.current_run_executions:
            execution.status = ExecutionStatus.COMPLETED
            execution.response_time = 1.0
            execution.is_cold_start = False
            execution.generated_tokens = 10
            execution.save()

        results = executor.generate_results(executor_setup)

        cell = results["cells"][0]
        assert cell["latency_seconds"]["median"] == 1.0

    def test_duas_celulas_por_modelo_nao_se_misturam(self, two_models_one_profile_setup):
        """T005 (FR-004, SC-001): 2 modelos, 1 perfil, 1 prompt -> 2 células
        separadas. Uma delas tem 1 execução cold start junto com as warm
        (FR-005): a estatística da célula deve ignorá-la."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(two_models_one_profile_setup)

        model_a, model_b = two_models_one_profile_setup.slm_models.all().order_by("name")
        execs_a = list(
            two_models_one_profile_setup.executions.filter(model=model_a)
        )
        # Célula do model_a: 1 cold start (10s) + 1 warm (1.0s).
        execs_a[0].status = ExecutionStatus.COMPLETED
        execs_a[0].is_cold_start = True
        execs_a[0].response_time = 10.0
        execs_a[0].save()
        execs_a[1].status = ExecutionStatus.COMPLETED
        execs_a[1].is_cold_start = False
        execs_a[1].response_time = 1.0
        execs_a[1].save()

        execs_b = list(
            two_models_one_profile_setup.executions.filter(model=model_b)
        )
        # Célula do model_b: 2 warm bem mais lentas que a do model_a.
        for e, t in zip(execs_b, (5.0, 5.4)):
            e.status = ExecutionStatus.COMPLETED
            e.is_cold_start = False
            e.response_time = t
            e.save()

        results = executor.generate_results(two_models_one_profile_setup)

        assert len(results["cells"]) == 2
        cell_a = next(c for c in results["cells"] if c["model_id"] == str(model_a.id))
        cell_b = next(c for c in results["cells"] if c["model_id"] == str(model_b.id))

        # Cold start da célula A não contamina a estatística dela.
        assert cell_a["cold_start_count"] == 1
        assert cell_a["warm_sample_size"] == 1
        assert cell_a["latency_seconds"]["median"] == 1.0

        # Célula B não é afetada pelos números da célula A (nem vice-versa).
        assert cell_b["latency_seconds"]["median"] == 5.2
        assert cell_a["latency_seconds"]["median"] != cell_b["latency_seconds"]["median"]

        # Contrato: bloco de topo não tem mais latência agregada global.
        assert "latency_seconds" not in results["analytics"]
        assert "throughput_tps" not in results["analytics"]

    def test_duas_celulas_por_perfil_nao_se_misturam(self, two_profile_setup):
        """T006 (FR-004): perfis diferentes do mesmo modelo formam células
        separadas — não só modelos diferentes."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(two_profile_setup)

        model_a = two_profile_setup.slm_models.all().order_by("name").first()
        profile_1, profile_2 = two_profile_setup.hardware_profiles.all().order_by("name")

        exec_p1 = two_profile_setup.executions.get(model=model_a, hardware_profile=profile_1)
        exec_p1.status = ExecutionStatus.COMPLETED
        exec_p1.is_cold_start = False
        exec_p1.response_time = 2.0
        exec_p1.save()

        exec_p2 = two_profile_setup.executions.get(model=model_a, hardware_profile=profile_2)
        exec_p2.status = ExecutionStatus.COMPLETED
        exec_p2.is_cold_start = False
        exec_p2.response_time = 3.0
        exec_p2.save()

        results = executor.generate_results(two_profile_setup)

        cell_p1 = next(
            c for c in results["cells"]
            if c["model_id"] == str(model_a.id) and c["hardware_profile_id"] == profile_1.id
        )
        cell_p2 = next(
            c for c in results["cells"]
            if c["model_id"] == str(model_a.id) and c["hardware_profile_id"] == profile_2.id
        )
        assert cell_p1["latency_seconds"]["median"] == 2.0
        assert cell_p2["latency_seconds"]["median"] == 3.0

    def test_celula_sem_amostra_warm_e_sinalizada_nao_omitida(self, executor_setup):
        """T007 (FR-007, SC-003): célula sem execução COMPLETED/warm continua
        aparecendo em `cells`, sinalizada como amostra insuficiente."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)

        for e in executor_setup.executions.all():
            e.status = ExecutionStatus.FAILED
            e.save()

        results = executor.generate_results(executor_setup)

        assert len(results["cells"]) == 1
        cell = results["cells"][0]
        assert cell["has_sufficient_warm_samples"] is False
        assert cell["warm_sample_size"] == 0

    def test_celula_com_perfil_nulo_forma_celula_propria(self, executor_setup):
        """T008 (edge case, US-03): execuções cujo hardware_profile virou
        None (perfil excluído após o fato) continuam formando uma célula
        válida, não são descartadas nem misturadas com outra célula."""
        executor = BenchmarkExecutor()
        executor.prepare_executions(executor_setup)

        for e in executor_setup.executions.all():
            e.status = ExecutionStatus.COMPLETED
            e.is_cold_start = False
            e.response_time = 1.5
            e.hardware_profile = None
            e.save()

        results = executor.generate_results(executor_setup)

        assert len(results["cells"]) == 1
        cell = results["cells"][0]
        assert cell["hardware_profile_id"] is None

    def test_mediana_reflete_tipico_media_fica_secundaria(self, executor_setup):
        """020a (US2, T013, FR-006): um outlier pontual distorce a média,
        mas não a mediana — e a média só aparece dentro de `secondary`,
        não solta no mesmo nível de `median`/`iqr`/`p95`."""
        model = executor_setup.slm_models.first()
        profile = executor_setup.hardware_profiles.first()
        prompt = executor_setup.prompts.first()

        # 4 execuções típicas (~1s) + 1 outlier bem mais lento (20s).
        for i, t in enumerate((1.0, 1.0, 1.1, 1.2, 20.0), start=1):
            Execution.objects.create(
                benchmark=executor_setup,
                model=model,
                hardware_profile=profile,
                prompt=prompt,
                attempt_number=i,
                status=ExecutionStatus.COMPLETED,
                is_cold_start=False,
                response_time=t,
            )

        executor = BenchmarkExecutor()
        results = executor.generate_results(executor_setup)

        cell = results["cells"][0]
        latency = cell["latency_seconds"]

        # Mediana e p95 continuam no nível superior de latency_seconds.
        assert "median" in latency
        assert "p95" in latency
        # Média fica só dentro de "secondary", não solta no nível superior.
        assert "mean" not in latency
        assert "mean" in latency["secondary"]

        # A mediana reflete o comportamento típico (pouco afetada pelo
        # outlier); a média (dentro de secondary) fica bem mais alta.
        assert latency["median"] == 1.1
        assert latency["secondary"]["mean"] > 4.0

    def test_celula_so_com_cold_start_e_sinalizada_nao_omitida(self, executor_setup):
        """020a (Convergence T018, Edge Case spec.md): célula cuja única
        execução COMPLETED é a de cold start (nenhuma warm) continua
        aparecendo em `cells`, sinalizada como amostra insuficiente — não
        confundir com o caso "tudo FAILED" (T007), aqui a execução teve
        sucesso, só não é uma medição warm válida."""
        model = executor_setup.slm_models.first()
        profile = executor_setup.hardware_profiles.first()
        prompt = executor_setup.prompts.first()

        Execution.objects.create(
            benchmark=executor_setup,
            model=model,
            hardware_profile=profile,
            prompt=prompt,
            attempt_number=1,
            status=ExecutionStatus.COMPLETED,
            is_cold_start=True,
            response_time=8.5,
        )

        executor = BenchmarkExecutor()
        results = executor.generate_results(executor_setup)

        assert len(results["cells"]) == 1
        cell = results["cells"][0]
        assert cell["cold_start_count"] == 1
        assert cell["warm_sample_size"] == 0
        assert cell["has_sufficient_warm_samples"] is False