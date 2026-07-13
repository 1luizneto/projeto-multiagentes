import pytest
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
from hardware_profiles.models import HardwareProfile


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
        MultimodalPrompt.objects.create(
            benchmark_config=executor_setup,
            label="img1",
            text="Analise",
            image_base64="fake",
            image_size=4,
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
            assert skipped.status == ExecutionStatus.COMPLETED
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