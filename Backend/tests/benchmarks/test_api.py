import json
import pytest
from unittest.mock import patch
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    SlmModel,
    TextPrompt,
)
from hardware_profiles.models import HardwareProfile


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base_setup(db):
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name="API Bench", number_of_executions=2, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="sha256:api123", model_type=ModelType.TEXT, family = "ollama", size = "7B",
        is_downloaded=True,
    )
    benchmark.slm_models.add(model)
    profile = HardwareProfile.objects.create(name="api-bench-profile", vcpus=2, ram_mb=2048)
    benchmark.hardware_profiles.add(profile)
    prompt = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Teste API", expected_response="OK"
    )
    execution = Execution.objects.create(
        benchmark=benchmark,
        model=model,
        hardware_profile=profile,
        prompt=prompt,
        attempt_number=1,
        status=ExecutionStatus.PENDING,
    )
    return {
        "benchmark": benchmark,
        "model": model,
        "profile": profile,
        "prompt": prompt,
        "execution": execution,
    }


@pytest.mark.django_db
class TestBenchmarkAPI:
    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark(self, mock_list_models, api_client, base_setup):
        mock_list_models.return_value = []
        
        url = reverse("benchmark-list")
        tiny_png_base64 = (
            "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwAC"
            "TGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
        )
        payload = {
            "name": "Novo Benchmark API",
            "description": "Teste de criação via DRF",
            "number_of_executions": 5,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {
                "temperature": 0.3,
                "num_ctx": 1024
            },
            "prompts": [
                {"label": "img1", "text": "Descreva", "type": "MULTIMODAL", "image_base64": tiny_png_base64, "can_be_skipped": True},
                {"label": "txt1", "text": "Responda", "type": "TEXT"}
            ]
        }

        response = api_client.post(url, data=json.dumps(payload), content_type="application/json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["name"] == "Novo Benchmark API"
        assert len(response.data["prompts"]) == 2
        assert "validation_warnings" in response.data

    @patch("benchmarks.services.benchmark_executor.BenchmarkExecutor.execute_all")
    def test_execute_benchmark_action(self, mock_execute_all, api_client, base_setup):
        mock_execute_all.return_value = {"percentage": 100.0, "status": "COMPLETED"}
        
        url = reverse("benchmark-execute", kwargs={"pk": base_setup["benchmark"].id})
        response = api_client.post(url, data={"strategy": "PARALLEL_2"}, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["percentage"] == 100.0
        mock_execute_all.assert_called_once()


@pytest.mark.django_db
class TestSlmModelAPI:
    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    @patch("benchmarks.services.ollama_service.OllamaService.test_connection")
    def test_list_models(self, mock_test_connection, mock_list_models, api_client, base_setup):
        mock_test_connection.return_value = True
        mock_list_models.return_value = [{"name": "llama3:latest"}]
        
        url = reverse("modelo-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        assert response.data[0]["name"] == "llama3"


@pytest.mark.django_db
class TestExecutionAPI:
    def test_cancel_execution(self, api_client, base_setup):
        exec_id = base_setup["execution"].id
        url = reverse("execucao-cancel", kwargs={"pk": exec_id})
        
        response = api_client.post(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "CANCELLED"
        
        base_setup["execution"].refresh_from_db()
        assert base_setup["execution"].status == ExecutionStatus.CANCELLED

    def test_cancel_execution_invalid_state(self, api_client, base_setup):
        execution = base_setup["execution"]
        execution.status = ExecutionStatus.COMPLETED
        execution.save()

        url = reverse("execucao-cancel", kwargs={"pk": execution.id})
        response = api_client.post(url)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_list_executions_filters_by_benchmark_query_param(self, api_client, base_setup):
        other_params = GenerationParameters.objects.create(temperature=0.5)
        other_benchmark = BenchmarkConfig.objects.create(
            name="Outro Benchmark", number_of_executions=1, generation_parameters=other_params
        )
        other_benchmark.hardware_profiles.add(base_setup["profile"])
        Execution.objects.create(
            benchmark=other_benchmark,
            model=base_setup["model"],
            hardware_profile=base_setup["profile"],
            prompt=base_setup["prompt"],
            attempt_number=1,
            status=ExecutionStatus.PENDING,
        )

        url = reverse("execucao-list")
        response = api_client.get(url, {"benchmark": str(base_setup["benchmark"].id)})

        assert response.status_code == status.HTTP_200_OK
        returned_benchmark_ids = {str(item["benchmark"]) for item in response.data}
        assert returned_benchmark_ids == {str(base_setup["benchmark"].id)}

    def test_list_executions_inclui_is_cold_start(self, api_client, base_setup):
        """US-13b (US4): a chave is_cold_start aparece em cada item do
        payload de listagem de execuções — mudança aditiva, não quebra o
        contrato existente."""
        url = reverse("execucao-list")
        response = api_client.get(url, {"benchmark": str(base_setup["benchmark"].id)})

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        for item in response.data:
            assert "is_cold_start" in item
        # A execução do fixture está PENDING -> is_cold_start default é None.
        assert response.data[0]["is_cold_start"] is None


@pytest.mark.django_db
class TestConfigurationAPI:
    def test_export_configuration(self, api_client, base_setup):
        url = reverse("configuracao-export")
        payload = {
            "benchmark_id": str(base_setup["benchmark"].id),
            "format": "JSON"
        }
        
        response = api_client.post(url, data=payload, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert "snapshot_id" in response.data
        assert "checksum" in response.data
        assert "content" in response.data

    @patch("benchmarks.services.configuration_importer.ConfigurationImporter.import_from_json")
    def test_import_configuration(self, mock_import, api_client, base_setup):
        mock_import.return_value = base_setup["benchmark"]
        
        url = reverse("configuracao-import-config")
        payload = {
            "content": '{"dummy": "json"}',
            "format": "JSON"
        }
        
        response = api_client.post(url, data=payload, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert "benchmark_id" in response.data
        mock_import.assert_called_once_with('{"dummy": "json"}')