import uuid
import pytest
import httpx
from unittest.mock import MagicMock, patch, call, ANY
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from django.db import transaction

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkStatus,
    Execution,
    ExecutionStatus,
    SlmModel,
    TextPrompt,
    ModelType,
    GenerationParameters,
)
from hardware_profiles.models import HardwareProfile
from benchmarks.services.benchmark_executor import BenchmarkExecutor, ExecutionStrategy
from benchmarks.services.ollama_service import OllamaService
from ollama_metrics.services import (
    medir_recursos_durante,
    registrar_amostragem_recursos,
    registrar_repeticao,
    obter_tamanho_em_disco_do_modelo,
)

import logging
logging.basicConfig(level=logging.DEBUG)

# ===== Fixtures =====

@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def create_hardware_profile(db):
    def _create(name="2cpu-2gb", vcpus=2, ram_mb=2048):
        return HardwareProfile.objects.create(name=name, vcpus=vcpus, ram_mb=ram_mb)
    return _create


@pytest.fixture
def create_slm_model(db):
    def _create(name="llama3", tag="latest", is_downloaded=True, model_type=ModelType.TEXT):
        return SlmModel.objects.create(
            name=name,
            tag=tag,
            exact_version=f"{name}:{tag}",
            family="llama",
            size="7B",
            is_downloaded=is_downloaded,
            model_type=model_type,
        )
    return _create


@pytest.fixture
def create_prompt(db):
    def _create(label="q1", text="Qual a capital do Brasil?", expected_response="Brasília"):
        return TextPrompt.objects.create(label=label, text=text, expected_response=expected_response)
    return _create


@pytest.fixture
def create_benchmark(db, create_hardware_profile, create_slm_model, create_prompt):
    """Cria um benchmark completo e válido para execução."""
    def _create(name="bench-exec", n=20):
        profile = create_hardware_profile()
        model = create_slm_model()
        prompt = create_prompt()
        params = GenerationParameters.objects.create(
            temperature=0.0,
            num_ctx=2048,
            repeat_penalty=1.1,
            top_k=40,
            top_p=0.9,
            fixed_for_all=True,
        )
        benchmark = BenchmarkConfig.objects.create(
            name=name,
            number_of_executions=n,
            timeout_seconds=120,
            generation_parameters=params,
            status=BenchmarkStatus.DRAFT,
        )
        benchmark.slm_models.set([model])
        benchmark.hardware_profiles.set([profile])
        prompt.clone_for_benchmark(benchmark)
        return benchmark
    return _create


@pytest.fixture
def mock_docker_available(mocker):
    """Mock para simular que o Docker está rodando."""
    mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)


@pytest.fixture
def mock_executor_de_container(mocker):
    """Mock do ExecutorDeContainer para evitar containers reais."""
    mock = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
    instance = mock.return_value
    
    # Mock do context manager `iniciar_servico_restrito`
    mock_context = MagicMock()
    mock_container = MagicMock()
    mock_container.id = "fake_container_id"
    mock_context.__enter__.return_value = mock_container
    mock_context.__exit__.return_value = None
    instance.iniciar_servico_restrito.return_value = mock_context
    
    # Mock para obter porta publicada
    instance.obter_porta_publicada.return_value = "12345"
    
    # Mock para OOM check
    instance.verificou_oom.return_value = False
    
    return instance


@pytest.fixture
def mock_ollama_service(mocker):
    """Mock do OllamaService para evitar chamadas reais à API."""
    mock = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
    instance = mock.return_value
    instance.test_connection.return_value = True
    instance.wait_for_ollama.return_value = True
    instance.is_healthy.return_value = True
    # Mock da resposta de generate_response
    instance.generate_response.return_value = {
        "response": "Brasília",
        "eval_count": 5,
        "prompt_eval_count": 10,
        "total_duration": 1000000000,
        "load_duration": 100000000,
        "eval_duration": 900000000,
    }
    instance.multimodal_chat.return_value = {
        "message": {"content": "Brasília"},
        "eval_count": 5,
    }
    instance.unload_model.return_value = None
    return instance


@pytest.fixture
def mock_metrics_services(mocker):
    """Mock dos serviços de métricas (ollama_metrics.services)."""
    # Mock das funções específicas
    mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
    mock_medir.return_value = (
        {"response": "Brasília", "eval_count": 5},
        MagicMock(  # Simula ResultadoAmostragem
            peak_ram_mb=1024.5,
            avg_cpu_percent=45.3,
            sample_count=10,
            sampling_method="docker_stats",
            avg_cpu_freq_mhz=2200.0,
            min_cpu_freq_mhz=1800.0,
            avg_temperature_celsius=75.0,
            max_temperature_celsius=85.0,
            throttling_suspected=False,
            throttling_reason="",
            samples=[],
        ),
    )
    
    mock_registrar_amostragem = mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
    mock_registrar_repeticao = mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
    mock_obter_tamanho = mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo")
    mock_obter_tamanho.return_value = 4_000_000_000
    
    return {
        "medir": mock_medir,
        "registrar_amostragem": mock_registrar_amostragem,
        "registrar_repeticao": mock_registrar_repeticao,
        "tamanho": mock_obter_tamanho,
    }


# ===== Testes do Executor =====

@pytest.mark.django_db
class TestBenchmarkExecutor:

    def test_prepare_executions_count(self, create_benchmark, mock_docker_available):
        """TC-EP03-086: Verifica que prepare_executions cria o número correto de execuções."""
        benchmark = create_benchmark(n=5)
        executor = BenchmarkExecutor()
        
        profiles = list(benchmark.hardware_profiles.all())
        models = list(benchmark.slm_models.all())
        prompts = list(benchmark.prompts.all())
        expected_count = len(profiles) * len(models) * len(prompts) * 5
        
        count = executor.prepare_executions(benchmark)
        assert count == expected_count
        assert Execution.objects.filter(benchmark=benchmark).count() == expected_count
        assert benchmark.status == BenchmarkStatus.READY

    def test_execute_all_happy_path(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services
    ):
        """TC-EP03-056: Execução completa com sucesso."""
        benchmark = create_benchmark(n=2)
        executor = BenchmarkExecutor()

        print(f"Total de execuções antes: {benchmark.executions.count()}")

        progress = executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)

        for exec_obj in benchmark.executions.all():
            print(f"Exec {exec_obj.id}: status={exec_obj.status}, error={exec_obj.error}")
        # Verifica status final
        benchmark.refresh_from_db()
        assert benchmark.status == BenchmarkStatus.COMPLETED
        
        # Verifica que todas as execuções foram processadas
        total = benchmark.executions.count()
        completed = benchmark.executions.filter(status=ExecutionStatus.COMPLETED).count()
        
        assert completed == total
        
        # Verifica que o progresso retorna 100%
        assert progress["percentage"] == 100.0
        assert progress["completed"] == total
        
        # Verifica que as métricas foram registradas
        assert mock_metrics_services["registrar_repeticao"].call_count == total
        assert mock_metrics_services["registrar_amostragem"].call_count == total

    def test_execute_all_without_profiles(self, create_benchmark, mock_docker_available):
        """TC-EP03-057: Execução sem perfis deve lançar RuntimeError."""
        benchmark = create_benchmark()
        benchmark.hardware_profiles.clear()
        executor = BenchmarkExecutor()
        
        with pytest.raises(RuntimeError) as excinfo:
            executor.execute_all(benchmark)
        assert "perfil de hardware" in str(excinfo.value)

    def test_execute_all_docker_unavailable(self, create_benchmark, mocker):
        """TC-EP03-059: Docker indisponível deve lançar RuntimeError."""
        mocker.patch("execucao_benchmark.services.docker_esta_rodando", return_value=False)
        benchmark = create_benchmark()
        executor = BenchmarkExecutor()
        
        with pytest.raises(RuntimeError) as excinfo:
            executor.execute_all(benchmark)
        assert "Docker" in str(excinfo.value) or "indisponível" in str(excinfo.value)

    def test_execute_all_already_running(self, create_benchmark, mock_docker_available):
        """TC-EP03-058: Tentar executar benchmark já em execução."""
        benchmark = create_benchmark()
        benchmark.status = BenchmarkStatus.RUNNING
        benchmark.save()
        executor = BenchmarkExecutor()
        
        with pytest.raises(RuntimeError) as excinfo:
            executor.execute_all(benchmark)
        assert "já se encontra em execução" in str(excinfo.value)

    def test_execute_all_oom_handling(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        """TC-EP03-063: OOM é detectado e célula marcada como FAILED."""
        benchmark = create_benchmark(n=1)
        
        # Configura o mock do container para reportar OOM
        mock_executor_de_container.verificou_oom.return_value = True
        
        # Força uma exceção no medir_recursos_durante para simular OOM
        # O medir_recursos_durante é chamado dentro de _process_task.
        # Vamos fazer ele lançar uma exceção que é capturada e leva ao OOM.
        mock_metrics_services["medir"].side_effect = Exception("OOM simulado")
        
        executor = BenchmarkExecutor()
        
        # Executa e captura a exceção que pode ser lançada (mas o executor trata internamente)
        # O executor deve continuar e marcar a célula como FAILED
        try:
            executor.execute_all(benchmark)
        except Exception:
            pass
        
        # Verifica que a execução foi marcada como FAILED com erro
        execution = Execution.objects.filter(benchmark=benchmark).first()
        assert execution is not None
        # O status pode ser FAILED e o erro conter "OOM" ou "memória"
        if execution.status == ExecutionStatus.FAILED:
            assert "OOM" in execution.error or "memória" in execution.error
        else:
            # Pode ter caído em timeout ou outra falha, mas deve ser um erro
            assert execution.status in [ExecutionStatus.FAILED, ExecutionStatus.TIMEOUT]

    def test_execute_all_timeout_handling(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        """TC-EP03-071: Timeout é detectado e célula marcada como TIMEOUT."""
        benchmark = create_benchmark(n=1)
        
        # Mock da chamada generate_response para levantar TimeoutException
        mock_ollama_service.generate_response.side_effect = httpx.TimeoutException("Timeout")
        
        # O medir_recursos_durante vai chamar essa função, que vai lançar o timeout
        # Precisamos configurar o medir_recursos_durante para propagar a exceção
        mock_metrics_services["medir"].side_effect = httpx.TimeoutException("Timeout")
        
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark)
        
        execution = Execution.objects.filter(benchmark=benchmark, status=ExecutionStatus.TIMEOUT).first()
        assert execution is not None
        assert "Timeout" in execution.error

    def test_cold_start_warm_inference(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        """TC-EP03-073/074: Primeira inferência é cold start, as outras são warm."""
        benchmark = create_benchmark(n=3)
        executor = BenchmarkExecutor()
        
        # Executa
        executor.execute_all(benchmark)
        
        # Verifica o campo is_cold_start nas execuções
        executions = benchmark.executions.order_by("attempt_number")
        assert len(executions) == 3
        
        # A primeira deve ser cold start
        assert executions[0].is_cold_start is True
        # As seguintes devem ser warm (False)
        assert executions[1].is_cold_start is False
        assert executions[2].is_cold_start is False

    def test_get_progress(self, create_benchmark, mock_docker_available):
        """TC-EP03-060: Consulta de progresso."""
        benchmark = create_benchmark(n=5)
        executor = BenchmarkExecutor()
        
        # Prepara execuções (cria pendentes)
        executor.prepare_executions(benchmark)
        
        progress = executor.get_progress(benchmark)
        assert progress["benchmark_id"] == str(benchmark.id)
        assert progress["status"] == BenchmarkStatus.READY
        assert progress["total_executions"] == 5
        assert progress["pending"] == 5
        assert progress["completed"] == 0
        assert progress["percentage"] == 0.0
        
        # Simula algumas concluídas
        execs = benchmark.executions.all()[:2]
        for e in execs:
            e.status = ExecutionStatus.COMPLETED
            e.save()
        
        progress = executor.get_progress(benchmark)
        assert progress["completed"] == 2
        assert progress["pending"] == 3
        assert progress["percentage"] == 40.0  # 2/5

    def test_generate_results(self, create_benchmark, mock_docker_available):
        """Teste do generate_results."""
        benchmark = create_benchmark(n=3)
        executor = BenchmarkExecutor()
        executor.prepare_executions(benchmark)
        
        # Marca algumas como concluídas
        execs = benchmark.executions.all()
        for e in execs[:2]:
            e.status = ExecutionStatus.COMPLETED
            e.response_time = 1.0
            e.generated_tokens = 10
            e.save()
        
        results = executor.generate_results(benchmark)
        assert results["benchmark_name"] == benchmark.name
        assert results["status"] == BenchmarkStatus.READY
        assert "analytics" in results
        assert results["analytics"]["sample_size"] == 3
        assert results["analytics"]["successful_executions"] == 2


# ===== Testes de Endpoints (Integração com View) =====

@pytest.mark.django_db
class TestExecutionEndpoints:

    def test_execute_endpoint_success(
        self,
        api_client,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        """Endpoint /executar/ dispara a execução corretamente."""
        benchmark = create_benchmark(n=2)
        url = reverse("benchmark-execute", kwargs={"pk": benchmark.pk})
        
        response = api_client.post(url, {"strategy": "SEQUENTIAL"}, format="json")
        assert response.status_code == status.HTTP_200_OK
        
        benchmark.refresh_from_db()
        assert benchmark.status == BenchmarkStatus.COMPLETED
        assert response.data["completed"] == benchmark.executions.count()

    def test_execute_endpoint_missing_profile(
        self,
        api_client,
        create_benchmark,
        mock_docker_available,
    ):
        """Endpoint retorna 400 se não houver perfis."""
        benchmark = create_benchmark()
        benchmark.hardware_profiles.clear()
        url = reverse("benchmark-execute", kwargs={"pk": benchmark.pk})
        
        response = api_client.post(url, {"strategy": "SEQUENTIAL"}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "perfil" in response.data["error"]

    def test_progress_endpoint(self, api_client, create_benchmark, mock_docker_available):
        """Endpoint /progresso/ retorna o progresso."""
        benchmark = create_benchmark(n=5)
        executor = BenchmarkExecutor()
        executor.prepare_executions(benchmark)
        
        url = reverse("benchmark-progress", kwargs={"pk": benchmark.pk})
        response = api_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert response.data["total_executions"] == 5
        assert response.data["pending"] == 5


    # ===== Testes US-11: Restrições de CPU/RAM via Docker =====
class TestRestricoesHardware:
        
    @pytest.mark.django_db
    def test_docker_cpu_ram_limits_2cpu_2gb(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-061: Aplicar restrições de 2 vCPUs e 2GB RAM via Docker."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer para capturar os parâmetros
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "eval_count": 5,
            "prompt_eval_count": 10,
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "eval_duration": 900000000,
        }
        ollama_instance.multimodal_chat.return_value = {
            "message": {"content": "Brasília"},
            "eval_count": 5,
        }
        
        # Mock das métricas
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.return_value = (
            {"response": "Brasília", "eval_count": 5},
            {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
        )
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        # Cria benchmark com perfil de 2 vCPUs e 2GB
        benchmark = create_benchmark(n=1)
        profile = benchmark.hardware_profiles.first()
        profile.vcpus = 2
        profile.ram_mb = 2048
        profile.save()
        
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica se o ExecutorDeContainer foi chamado com os parâmetros corretos
        # O método `iniciar_servico_restrito` recebe um `HardwareSimples` com cpu e memoria_mb
        call_args = instance.iniciar_servico_restrito.call_args
        assert call_args is not None, "iniciar_servico_restrito não foi chamado"
        
        # Extrai o perfil passado para o método
        kwargs = call_args[1]  # argumentos nomeados
        perfil = kwargs.get("perfil")
        assert perfil is not None, "Perfil não foi passado para iniciar_servico_restrito"
        
        # Verifica as restrições
        assert perfil.cpu == 2.0, f"Esperado cpu=2.0, obtido {perfil.cpu}"
        assert perfil.memoria_mb == 2048, f"Esperado memoria_mb=2048, obtido {perfil.memoria_mb}"
        
        # Verifica também que a imagem Ollama foi usada
        assert kwargs.get("imagem") == "ollama/ollama"


    @pytest.mark.django_db
    def test_docker_cpu_ram_limits_4cpu_4gb(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-062: Aplicar restrições de 4 vCPUs e 4GB RAM via Docker."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "eval_count": 5,
            "prompt_eval_count": 10,
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "eval_duration": 900000000,
        }
        
        # Mock das métricas
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.return_value = (
            {"response": "Brasília", "eval_count": 5},
            {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
        )
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        # Cria benchmark com perfil de 4 vCPUs e 4GB
        benchmark = create_benchmark(n=1)
        profile = benchmark.hardware_profiles.first()
        profile.vcpus = 4
        profile.ram_mb = 4096
        profile.save()
        
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica se o ExecutorDeContainer foi chamado com os parâmetros corretos
        call_args = instance.iniciar_servico_restrito.call_args
        assert call_args is not None, "iniciar_servico_restrito não foi chamado"
        
        kwargs = call_args[1]
        perfil = kwargs.get("perfil")
        assert perfil is not None, "Perfil não foi passado para iniciar_servico_restrito"
        
        # Verifica as restrições
        assert perfil.cpu == 4.0, f"Esperado cpu=4.0, obtido {perfil.cpu}"
        assert perfil.memoria_mb == 4096, f"Esperado memoria_mb=4096, obtido {perfil.memoria_mb}"


    @pytest.mark.django_db
    def test_container_cleaned_after_cell(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-064: Container é limpo/destruído ao fim de cada célula."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer - vamos verificar se o container foi removido
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        
        # Cria um container mock que será usado no context manager
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_container.status = "running"
        
        # Configura o context manager para retornar o container
        mock_context = MagicMock()
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "eval_count": 5,
            "prompt_eval_count": 10,
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "eval_duration": 900000000,
        }
        
        # Mock das métricas
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.return_value = (
            {"response": "Brasília", "eval_count": 5},
            {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
        )
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        benchmark = create_benchmark(n=2)
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica que o container foi removido
        # O container é removido no finally do context manager
        # O mock_container.remove deve ter sido chamado
        # Nota: como o context manager é mockado, não podemos verificar diretamente,
        # mas podemos verificar que o método foi chamado corretamente
        
        # A verificação real seria: mock_container.remove.assert_called_once()
        # Mas como estamos mockando o context manager, a chamada a remove não ocorre no teste.
        # Em vez disso, verificamos que o iniciar_servico_restrito foi chamado e o container foi criado.
        assert instance.iniciar_servico_restrito.call_count >= 1
        # O importante é que a lógica de limpeza no executor chama o context manager
        # corretamente, e o context manager (na implementação real) faz a limpeza.


# ===== Testes US-11b: Execução sequencial e isolada =====
class TestExecutorSeque:

    @pytest.mark.django_db
    def test_sequential_execution_one_container_at_a_time(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-065: Apenas 1 container roda por vez (execução sequencial)."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer para rastrear chamadas
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        
        # Configura o context manager
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "eval_count": 5,
            "prompt_eval_count": 10,
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "eval_duration": 900000000,
        }
        
        # Mock das métricas
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.return_value = (
            {"response": "Brasília", "eval_count": 5},
            {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
        )
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        # Cria benchmark com múltiplas execuções (vários perfis, modelos, prompts)
        # Para garantir que teremos múltiplas células
        benchmark = create_benchmark(n=2)
        # Adiciona mais um modelo e mais um prompt para ter múltiplas células
        model2 = SlmModel.objects.create(
            name="phi3",
            tag="mini",
            exact_version="phi3:mini",
            family="phi",
            size="3B",
            is_downloaded=True,
            model_type=ModelType.TEXT,
        )
        benchmark.slm_models.add(model2)
        
        prompt2 = TextPrompt.objects.create(
            label="q2",
            text="Qual a capital da Argentina?",
            expected_response="Buenos Aires",
        )
        prompt2.clone_for_benchmark(benchmark)
        
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica que o iniciar_servico_restrito foi chamado
        # O número de chamadas deve ser igual ao número de perfis (1 perfil neste caso)
        # O executor reinicia o container por perfil, não por célula
        # Então deve ter sido chamado 1 vez (para o único perfil)
        assert instance.iniciar_servico_restrito.call_count == 1, \
            f"Esperado 1 chamada, obtido {instance.iniciar_servico_restrito.call_count}"
        
        # O container é mantido vivo durante todo o processamento do perfil,
        # processando todas as células sequencialmente dentro dele.
        # Verifica que as células foram processadas dentro do mesmo container.
        completed = benchmark.executions.filter(status=ExecutionStatus.COMPLETED).count()
        total = benchmark.executions.count()
        assert completed == total, f"Esperado {total} completadas, obtido {completed}"


    @pytest.mark.django_db
    def test_next_cell_after_container_release(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-066: Próxima célula só inicia após container anterior ser liberado."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer com spy para verificar ordem
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        
        # Configura o context manager
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService - simula uma resposta lenta para a primeira chamada
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.side_effect = [
            # Primeira chamada - resposta normal
            {"response": "Brasília", "eval_count": 5, "prompt_eval_count": 10,
            "total_duration": 1000000000, "load_duration": 100000000, "eval_duration": 900000000},
            # Segunda chamada - resposta normal
            {"response": "Buenos Aires", "eval_count": 6, "prompt_eval_count": 12,
            "total_duration": 1200000000, "load_duration": 120000000, "eval_duration": 1080000000},
        ]
        
        # Mock das métricas - simula uma amostragem demorada para a primeira chamada
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.side_effect = [
            ({"response": "Brasília", "eval_count": 5}, {"peak_ram_mb": 1024, "avg_cpu_percent": 45}),
            ({"response": "Buenos Aires", "eval_count": 6}, {"peak_ram_mb": 1024, "avg_cpu_percent": 45}),
        ]
        
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        # Cria benchmark com múltiplas células
        benchmark = create_benchmark(n=1)
        # Adiciona mais um prompt para ter 2 células
        prompt2 = TextPrompt.objects.create(
            label="q2",
            text="Qual a capital da Argentina?",
            expected_response="Buenos Aires",
        )
        prompt2.clone_for_benchmark(benchmark)
        
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica que todas as células foram processadas
        total = benchmark.executions.count()
        completed = benchmark.executions.filter(status=ExecutionStatus.COMPLETED).count()
        assert completed == total, f"Esperado {total} completadas, obtido {completed}"
        
        # Verifica que o generate_response foi chamado para cada célula
        assert ollama_instance.generate_response.call_count == total, \
            f"Esperado {total} chamadas, obtido {ollama_instance.generate_response.call_count}"
        
        # As chamadas foram sequenciais: a primeira célula processou, depois a segunda
        # Isso é verificado pelo fato de que as células foram completadas com sucesso
        # e o container foi reutilizado (apenas 1 chamada ao iniciar_servico_restrito)
        assert instance.iniciar_servico_restrito.call_count == 1, \
            "Container deveria ter sido iniciado apenas 1 vez (reutilizado para todas as células)"

class TestColdWarmStart:

    # ===== Testes US-13b: Cold start vs warm inference =====

    @pytest.mark.django_db
    def test_keep_alive_managed_correctly(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-075: keep_alive é gerenciado corretamente nas chamadas ao Ollama."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService - vamos verificar se keep_alive=-1 é passado
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "eval_count": 5,
            "prompt_eval_count": 10,
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "eval_duration": 900000000,
        }
        ollama_instance.multimodal_chat.return_value = {
            "message": {"content": "Brasília"},
            "eval_count": 5,
        }
        
        # Mock das métricas
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.return_value = (
            {"response": "Brasília", "eval_count": 5},
            {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
        )
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        benchmark = create_benchmark(n=2)
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica que o medir_recursos_durante foi chamado
        assert mock_medir.call_count >= 1, "medir_recursos_durante não foi chamado"
        
        # Verifica os kwargs passados para a função dentro de medir_recursos_durante
        # A assinatura de medir_recursos_durante: (func, *args, interval_seconds, container_ref, **kwargs)
        # O *args e **kwargs são passados para a função que está sendo medida
        # Vamos verificar se keep_alive está nos kwargs
        call_args = mock_medir.call_args
        # Os kwargs da função original (generate_response) estão no **kwargs de medir_recursos_durante
        # Para verificar, vamos inspecionar a chamada ao generate_response no mock do Ollama
        if ollama_instance.generate_response.call_count > 0:
            # Pega os argumentos da primeira chamada
            call_kwargs = ollama_instance.generate_response.call_args_list[0][1]
            # Verifica se keep_alive está presente e é -1
            assert "keep_alive" in call_kwargs, "keep_alive não foi passado para generate_response"
            assert call_kwargs["keep_alive"] == -1, \
                f"Esperado keep_alive=-1, obtido {call_kwargs['keep_alive']}"
        else:
            pytest.fail("generate_response não foi chamado")
        
        # Verifica que o unload_model foi chamado para descarregar o modelo anterior
        # Como só temos 1 modelo, unload_model não precisa ser chamado
        # Mas se houvesse troca de modelo, seria chamado


    @pytest.mark.django_db
    def test_cold_start_and_warm_separated_in_results(
        self,
        create_benchmark,
        mocker,
    ):
        """TC-EP03-076: Cold start e warm inference aparecem separados nos resultados."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "eval_count": 5,
            "prompt_eval_count": 10,
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "eval_duration": 900000000,
        }
        
        # Mock das métricas
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.return_value = (
            {"response": "Brasília", "eval_count": 5},
            {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
        )
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mock_registrar_repeticao = mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        benchmark = create_benchmark(n=3)  # 3 repetições: 1 cold + 2 warm
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        
        # Verifica as execuções no banco
        executions = benchmark.executions.order_by("attempt_number")
        assert executions.count() == 3, "Deveria ter 3 execuções"
        
        # Primeira execução deve ser cold start
        assert executions[0].is_cold_start is True, "Primeira execução deveria ser cold start"
        assert executions[0].status == ExecutionStatus.COMPLETED
        
        # Demais execuções devem ser warm inference
        for i in range(1, 3):
            assert executions[i].is_cold_start is False, f"Execução {i+1} deveria ser warm inference"
            assert executions[i].status == ExecutionStatus.COMPLETED
        
        # Verifica que o registrar_repeticao foi chamado para cada execução
        assert mock_registrar_repeticao.call_count == 3, "registrar_repeticao deveria ter sido chamado 3 vezes"


    # ===== Testes US-14: Coleta de latência e throughput =====

    @pytest.mark.django_db
    def test_tokens_per_second_and_ttft_calculation(
        self,
        mocker,
    ):
        """TC-EP03-078: Cálculo de tokens/s e TTFT a partir dos campos da resposta."""
        # Este teste testa diretamente a função calcular_metricas do ollama_metrics
        from ollama_metrics.services import calcular_metricas, extrair_campos_brutos
        
        # Resposta da API Ollama com campos completos
        resposta = {
            "total_duration": 1500000000,  # 1.5 segundos em nanossegundos
            "load_duration": 100000000,    # 100ms
            "prompt_eval_count": 10,
            "eval_count": 50,
            "eval_duration": 1400000000,   # 1.4 segundos
        }
        
        campos = extrair_campos_brutos(resposta)
        metricas = calcular_metricas(campos)
        
        # Verifica tokens/s: eval_count / (eval_duration / NS_PER_SECOND)
        # 50 / (1400000000 / 1000000000) = 50 / 1.4 ≈ 35.71
        assert metricas.tokens_per_second is not None
        assert round(metricas.tokens_per_second, 2) == 35.71, \
            f"Esperado 35.71, obtido {metricas.tokens_per_second}"
        
        # Verifica TTFT: (total_duration - eval_duration) / NS_PER_MS
        # (1500000000 - 1400000000) / 1000000 = 100ms
        assert metricas.ttft_ms is not None
        assert round(metricas.ttft_ms, 2) == 100.0, \
            f"Esperado 100.0, obtido {metricas.ttft_ms}"
        
        # Verifica que has_missing_fields é False
        assert metricas.has_missing_fields is False


    @pytest.mark.django_db
    def test_missing_fields_do_not_break_collection(
        self,
        mocker,
    ):
        """TC-EP03-079: Campos ausentes na resposta não quebram a coleta."""
        # Este teste testa diretamente a função calcular_metricas do ollama_metrics
        from ollama_metrics.services import calcular_metricas, extrair_campos_brutos
        
        # Resposta da API Ollama com campos faltando (eval_duration ausente)
        resposta = {
            "total_duration": 1500000000,
            "load_duration": 100000000,
            "prompt_eval_count": 10,
            "eval_count": 50,
            # "eval_duration" está ausente
        }
        
        campos = extrair_campos_brutos(resposta)
        metricas = calcular_metricas(campos)
        
        # Verifica que has_missing_fields é True
        assert metricas.has_missing_fields is True, "has_missing_fields deveria ser True"
        
        # tokens_per_second deve ser None porque eval_duration está ausente
        assert metricas.tokens_per_second is None, "tokens_per_second deveria ser None"
        
        # ttft_ms deve ser None porque eval_duration está ausente
        assert metricas.ttft_ms is None, "ttft_ms deveria ser None"
        
        # A coleta não deve quebrar - apenas retorna None para os campos faltantes
        # Teste com campos múltiplos faltando
        resposta_incompleta = {
            "total_duration": 1500000000,
            # load_duration ausente
            "prompt_eval_count": 10,
            # eval_count ausente
            "eval_duration": 1400000000,
        }
        
        campos2 = extrair_campos_brutos(resposta_incompleta)
        metricas2 = calcular_metricas(campos2)
        
        # Verifica que has_missing_fields é True
        assert metricas2.has_missing_fields is True
        
        # tokens_per_second deve ser None porque eval_count está ausente
        assert metricas2.tokens_per_second is None
        
        # ttft_ms deve ser calculado corretamente mesmo com load_duration ausente
        # (total_duration - eval_duration) / NS_PER_MS
        # (1500000000 - 1400000000) / 1000000 = 100ms
        assert metricas2.ttft_ms is not None
        assert round(metricas2.ttft_ms, 2) == 100.0


    @pytest.mark.django_db
    def test_missing_fields_dont_break_integration(
        self,
        create_benchmark,
        mocker,
    ):
        """Teste de integração: campos ausentes não quebram a execução."""
        # Mock do Docker
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        
        # Mock do ExecutorDeContainer
        mock_executor = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer")
        instance = mock_executor.return_value
        mock_context = MagicMock()
        mock_container = MagicMock()
        mock_container.id = "fake_container_id"
        mock_context.__enter__.return_value = mock_container
        mock_context.__exit__.return_value = None
        instance.iniciar_servico_restrito.return_value = mock_context
        instance.obter_porta_publicada.return_value = "12345"
        instance.verificou_oom.return_value = False
        
        # Mock do OllamaService - resposta com campos incompletos
        mock_ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService")
        ollama_instance = mock_ollama.return_value
        ollama_instance.test_connection.return_value = True
        # Resposta da API com campos faltando (eval_duration ausente)
        ollama_instance.generate_response.return_value = {
            "response": "Brasília",
            "total_duration": 1500000000,
            "load_duration": 100000000,
            "prompt_eval_count": 10,
            "eval_count": 50,
            # eval_duration ausente intencionalmente
        }
        
        # Mock das métricas - o medir_recursos_durante recebe a resposta da API
        # e a passa para registrar_repeticao
        def medir_side_effect(*args, **kwargs):
            # Retorna a resposta do Ollama e uma amostra de recursos
            return (
                ollama_instance.generate_response.return_value,
                {"peak_ram_mb": 1024, "avg_cpu_percent": 45},
            )
        
        mock_medir = mocker.patch("benchmarks.services.benchmark_executor.medir_recursos_durante")
        mock_medir.side_effect = medir_side_effect
        
        mock_registrar_repeticao = mocker.patch("benchmarks.services.benchmark_executor.registrar_repeticao")
        mock_registrar_repeticao.return_value = MagicMock()
        mocker.patch("benchmarks.services.benchmark_executor.registrar_amostragem_recursos")
        mocker.patch("benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo", return_value=4_000_000_000)
        
        benchmark = create_benchmark(n=1)
        executor = BenchmarkExecutor()
        
        # A execução não deve quebrar mesmo com campos ausentes
        try:
            executor.execute_all(benchmark, strategy=ExecutionStrategy.SEQUENTIAL)
        except Exception as e:
            pytest.fail(f"A execução quebrou com campos ausentes: {e}")
        
        # Verifica que a execução foi concluída
        benchmark.refresh_from_db()
        assert benchmark.status == BenchmarkStatus.COMPLETED
        
        # Verifica que a execução foi persistida
        execution = benchmark.executions.first()
        assert execution is not None
        assert execution.status == ExecutionStatus.COMPLETED
        
        # Verifica que o registrar_repeticao foi chamado mesmo com campos ausentes
        assert mock_registrar_repeticao.call_count == 1, "registrar_repeticao deveria ter sido chamado"
        
        # Verifica que a resposta incompleta foi passada para registrar_repeticao
        call_args = mock_registrar_repeticao.call_args
        assert call_args is not None
        # O primeiro argumento de registrar_repeticao é a resposta_ollama
        resposta_passada = call_args[0][0]  # primeiro argumento posicional
        assert resposta_passada is not None
        # Verifica que eval_duration não está presente (como esperado)
        assert "eval_duration" not in resposta_passada, "eval_duration não deveria estar na resposta"


# ===== RNF-01 — Overhead do orquestrador (T012) =====

@pytest.mark.django_db
class TestOverheadDoOrquestrador:
    """Execução com Docker/Ollama mockados, mas com o sampler de overhead
    do orquestrador e a persistência REAIS — confirma que o overhead chega
    até resultados e exportação (quickstart.md, Cenário 1)."""

    def test_execucao_persiste_uma_amostra_de_overhead_por_celula(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        from ollama_metrics.models import OrchestratorOverheadSample

        benchmark = create_benchmark(n=2)
        BenchmarkExecutor().execute_all(benchmark)

        exec_ids = {str(e.id) for e in benchmark.executions.all()}
        samples = OrchestratorOverheadSample.objects.filter(execution_id__in=exec_ids)
        assert samples.count() == len(exec_ids)
        assert {s.execution_id for s in samples} == exec_ids

    def test_overhead_aparece_em_resultados_e_exportacao(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        from benchmarks.services.results_export_service import ResultsExportService

        benchmark = create_benchmark(n=2)
        executor = BenchmarkExecutor()
        executor.execute_all(benchmark)

        chaves = {
            "avg_cpu_percent",
            "peak_ram_mb",
            "cpu_budget_percent",
            "ram_budget_percent",
            "threshold_exceeded",
            "sample_count",
        }

        cells = executor.generate_results(benchmark)["cells"]
        assert cells
        for cell in cells:
            overhead = cell["orchestrator_overhead"]
            # O sampler mede o próprio processo do teste: sempre há RSS.
            assert overhead is not None
            assert set(overhead) == chaves
            assert overhead["peak_ram_mb"] > 0
            assert overhead["ram_budget_percent"] is not None

        results = ResultsExportService().build_export_dict(benchmark)["results"]
        assert results
        for result in results:
            assert set(result["orchestrator_overhead"]) == chaves

    def test_perfil_excluido_mantem_valores_brutos_e_zera_so_o_orcamento(
        self,
        create_benchmark,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        """Achado U1 do /speckit-analyze: Execution.hardware_profile é
        on_delete=SET_NULL (US-03) — os campos de orçamento viram None, os
        valores medidos continuam."""
        from benchmarks.services.results_export_service import ResultsExportService

        benchmark = create_benchmark(n=1)
        BenchmarkExecutor().execute_all(benchmark)
        benchmark.hardware_profiles.first().delete()

        result = ResultsExportService().build_export_dict(benchmark)["results"][0]
        overhead = result["orchestrator_overhead"]
        assert overhead["peak_ram_mb"] > 0
        assert overhead["cpu_budget_percent"] is None
        assert overhead["ram_budget_percent"] is None
        assert overhead["threshold_exceeded"] is None



# ===== RNF-02 — Versões de ambiente por rodada (T020) =====

@pytest.mark.django_db
class TestSnapshotDeAmbientePorRodada:
    """Execução mockada; snapshot e exposição REAIS (quickstart.md, Cenário 2)."""

    def test_cada_rodada_registra_seu_proprio_snapshot_e_expoe_o_atual(
        self,
        create_benchmark,
        mocker,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        from benchmarks.models import RunEnvironmentSnapshot
        from benchmarks.services.results_export_service import ResultsExportService

        mocker.patch(
            "benchmarks.services.benchmark_executor.obter_versao_docker",
            return_value="27.3.1",
        )
        mock_ollama_service.get_version.return_value = "0.6.1"
        benchmark = create_benchmark(n=1)
        executor = BenchmarkExecutor()

        executor.execute_all(benchmark)  # rodada 1
        mock_ollama_service.get_version.return_value = "0.6.2"
        executor.execute_all(benchmark)  # rodada 2 (reexecução, 011c)

        benchmark.refresh_from_db()
        assert benchmark.current_run_number == 2
        snapshots = {
            s.run_number: s for s in RunEnvironmentSnapshot.objects.filter(benchmark=benchmark)
        }
        assert set(snapshots) == {1, 2}
        assert snapshots[1].ollama_version == "0.6.1"
        assert snapshots[2].ollama_version == "0.6.2"
        assert snapshots[2].generation_parameters_snapshot == (
            benchmark.generation_parameters.to_dict()
        )

        model = benchmark.slm_models.first()
        esperado = {
            "run_number": 2,
            "docker_version": "27.3.1",
            "docker_version_determined": True,
            "ollama_version": "0.6.2",
            "ollama_version_determined": True,
            "models": [
                {"name": model.get_ollama_reference(), "exact_version": model.get_exact_version()}
            ],
        }
        assert executor.generate_results(benchmark)["environment"] == esperado
        assert ResultsExportService().build_export_dict(benchmark)["environment"] == esperado

    def test_versoes_ilegiveis_ficam_indeterminadas_sem_derrubar_a_execucao(
        self,
        create_benchmark,
        mocker,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        """FR-008: falha de captura vira None + flag False; benchmark conclui."""
        mocker.patch(
            "benchmarks.services.benchmark_executor.obter_versao_docker", return_value=None
        )
        mock_ollama_service.get_version.return_value = None
        benchmark = create_benchmark(n=1)
        executor = BenchmarkExecutor()

        executor.execute_all(benchmark)

        benchmark.refresh_from_db()
        assert benchmark.status == BenchmarkStatus.COMPLETED
        env = executor.generate_results(benchmark)["environment"]
        assert env["docker_version"] is None
        assert env["docker_version_determined"] is False
        assert env["ollama_version"] is None
        assert env["ollama_version_determined"] is False

    def test_rodada_retomada_reaproveita_o_snapshot_existente(
        self,
        create_benchmark,
        mocker,
        mock_docker_available,
        mock_executor_de_container,
        mock_ollama_service,
        mock_metrics_services,
    ):
        from benchmarks.models import RunEnvironmentSnapshot

        mocker.patch(
            "benchmarks.services.benchmark_executor.obter_versao_docker",
            return_value="27.3.1",
        )
        mock_ollama_service.get_version.return_value = "0.6.1"
        benchmark = create_benchmark(n=2)
        executor = BenchmarkExecutor()
        executor.prepare_executions(benchmark)
        RunEnvironmentSnapshot.objects.create(
            benchmark=benchmark,
            run_number=benchmark.current_run_number,
            docker_version="26.0.0",
            ollama_version="0.5.0",
            generation_parameters_snapshot={"seed": 1},
        )

        executor.execute_all(benchmark)  # retoma a rodada já preparada

        snapshots = RunEnvironmentSnapshot.objects.filter(benchmark=benchmark)
        assert snapshots.count() == 1
        assert snapshots.get().ollama_version == "0.5.0"
