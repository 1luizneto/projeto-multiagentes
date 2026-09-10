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
    MultimodalPrompt,
    ResponseEvaluation,
    SlmModel,
    TextPrompt,
)
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import OllamaMetric, ResourceUsageSample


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

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark_reaproveitando_prompt_da_biblioteca(
        self, mock_list_models, api_client, base_setup
    ):
        """T013 (006c/US2): item de `prompts` com `id` reaproveita um
        prompt existente da biblioteca, criando uma cópia pro benchmark."""
        mock_list_models.return_value = []
        library_prompt = TextPrompt.objects.create(
            label="da-biblioteca", text="Pergunta da biblioteca", expected_response="R"
        )

        url = reverse("benchmark-list")
        payload = {
            "name": "Bench Reuso API",
            "number_of_executions": 5,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"id": str(library_prompt.id)}],
        }

        response = api_client.post(url, data=json.dumps(payload), content_type="application/json")

        assert response.status_code == status.HTTP_201_CREATED
        assert len(response.data["prompts"]) == 1
        copia_id = response.data["prompts"][0]["id"]
        assert copia_id != str(library_prompt.id)
        assert response.data["prompts"][0]["text"] == "Pergunta da biblioteca"

        copia = TextPrompt.objects.get(id=copia_id)
        assert copia.source_prompt_id == library_prompt.id
        assert copia.benchmark_config.name == "Bench Reuso API"
        # o original da biblioteca continua livre.
        library_prompt.refresh_from_db()
        assert library_prompt.is_library_prompt is True

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark_prompt_inline_tambem_persiste_na_biblioteca(
        self, mock_list_models, api_client, base_setup
    ):
        """T013 (006c/US2, FR-008): prompt criado na hora (sem `id`)
        continua funcionando, e passa a existir na biblioteca também."""
        mock_list_models.return_value = []
        url = reverse("benchmark-list")
        payload = {
            "name": "Bench Prompt Inline API",
            "number_of_executions": 5,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"label": "inline1", "text": "Prompt criado na hora", "type": "TEXT"}],
        }

        response = api_client.post(url, data=json.dumps(payload), content_type="application/json")

        assert response.status_code == status.HTTP_201_CREATED
        assert TextPrompt.objects.library().filter(label="inline1").exists()

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark_com_id_de_prompt_inexistente_retorna_400(
        self, mock_list_models, api_client, base_setup
    ):
        mock_list_models.return_value = []
        url = reverse("benchmark-list")
        payload = {
            "name": "Bench Id Invalido",
            "number_of_executions": 5,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"id": "00000000-0000-0000-0000-000000000000"}],
        }

        response = api_client.post(url, data=json.dumps(payload), content_type="application/json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark_numero_execucoes_par_retorna_400(
        self, mock_list_models, api_client, base_setup
    ):
        """007 (US1, FR-001): número de execuções par é rejeitado na criação."""
        mock_list_models.return_value = []
        url = reverse("benchmark-list")
        payload = {
            "name": "Bench Execucoes Par",
            "number_of_executions": 10,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"label": "txt1", "text": "Responda", "type": "TEXT"}],
        }

        response = api_client.post(url, data=json.dumps(payload), content_type="application/json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "number_of_executions" in response.data
        assert "ímpar" in str(response.data["number_of_executions"]).lower()

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark_numero_execucoes_impar_abaixo_do_minimo_retorna_400(
        self, mock_list_models, api_client, base_setup
    ):
        """007 (US1, FR-002): número de execuções ímpar porém < 5 é rejeitado na criação."""
        mock_list_models.return_value = []
        url = reverse("benchmark-list")
        payload = {
            "name": "Bench Execucoes Abaixo Minimo",
            "number_of_executions": 3,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"label": "txt1", "text": "Responda", "type": "TEXT"}],
        }

        response = api_client.post(url, data=json.dumps(payload), content_type="application/json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "number_of_executions" in response.data
        assert "5" in str(response.data["number_of_executions"])

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_create_benchmark_numero_execucoes_impar_valido_retorna_201(
        self, mock_list_models, api_client, base_setup
    ):
        """007 (US1): número de execuções ímpar e >= 5 é aceito normalmente."""
        mock_list_models.return_value = []
        url = reverse("benchmark-list")

        for valor in (5, 7, 21):
            payload = {
                "name": f"Bench Execucoes Valido {valor}",
                "number_of_executions": valor,
                "slm_models": [str(base_setup["model"].id)],
                "hardware_profiles": [base_setup["profile"].id],
                "generation_parameters": {"temperature": 0.3},
                "prompts": [{"label": "txt1", "text": "Responda", "type": "TEXT"}],
            }

            response = api_client.post(url, data=json.dumps(payload), content_type="application/json")

            assert response.status_code == status.HTTP_201_CREATED, response.data
            assert response.data["number_of_executions"] == valor

    def test_update_benchmark_numero_execucoes_par_retorna_400(self, api_client, base_setup):
        """007 (US2, FR-003): a mesma regra vale ao editar number_of_executions."""
        url = reverse("benchmark-detail", kwargs={"pk": base_setup["benchmark"].id})

        response = api_client.patch(url, data={"number_of_executions": 4}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "number_of_executions" in response.data

    def test_update_benchmark_antigo_sem_tocar_numero_execucoes_retorna_200(
        self, api_client, base_setup
    ):
        """007 (US2, FR-004): benchmark antigo com number_of_executions
        inválido pra regra atual (base_setup usa 2, valor incidental de
        antes desta feature) continua editável em outros campos, sem exigir
        correção retroativa do campo antigo."""
        assert base_setup["benchmark"].number_of_executions == 2  # par, "antigo"
        url = reverse("benchmark-detail", kwargs={"pk": base_setup["benchmark"].id})

        response = api_client.patch(
            url, data={"description": "Descrição atualizada"}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["description"] == "Descrição atualizada"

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

    def test_list_executions_inclui_peak_ram_mb(self, api_client, base_setup):
        from ollama_metrics.models import ResourceUsageSample

        ResourceUsageSample.objects.create(
            execution_id=str(base_setup["execution"].id),
            model_name="llama3",
            peak_ram_mb=1440.0,
        )

        url = reverse("execucao-list")
        response = api_client.get(url, {"benchmark": str(base_setup["benchmark"].id)})

        assert response.status_code == status.HTTP_200_OK
        exec_item = next(
            i for i in response.data if str(i["id"]) == str(base_setup["execution"].id)
        )
        assert exec_item["peak_ram_mb"] == 1440.0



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


@pytest.fixture
def two_benchmarks_for_comparison(db):
    """US-21: dois benchmarks com execuções COMPLETED warm, cada um com seu
    próprio modelo/perfil/prompt (conjuntos totalmente disjuntos entre si —
    cobre FR-011 de brinde). B é mais rápido que A em latência e throughput;
    taxa de sucesso é 100% dos dois lados (empate)."""
    params_a = GenerationParameters.objects.create(temperature=0.7)
    benchmark_a = BenchmarkConfig.objects.create(
        name="Comparação A", number_of_executions=2, generation_parameters=params_a
    )
    model_a = SlmModel.objects.create(
        name="model-a", tag="latest", exact_version="sha256:aaa", model_type=ModelType.TEXT, family="ollama", size="7B"
    )
    profile_a = HardwareProfile.objects.create(name="perfil-a", vcpus=2, ram_mb=2048)
    prompt_a = TextPrompt.objects.create(benchmark_config=benchmark_a, label="qa", text="Pergunta A")
    benchmark_a.slm_models.add(model_a)
    benchmark_a.hardware_profiles.add(profile_a)
    for i in range(2):
        Execution.objects.create(
            benchmark=benchmark_a, model=model_a, hardware_profile=profile_a, prompt=prompt_a,
            attempt_number=i + 1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=2.0, generated_tokens=20,
        )

    params_b = GenerationParameters.objects.create(temperature=0.7)
    benchmark_b = BenchmarkConfig.objects.create(
        name="Comparação B", number_of_executions=2, generation_parameters=params_b
    )
    model_b = SlmModel.objects.create(
        name="model-b", tag="latest", exact_version="sha256:bbb", model_type=ModelType.TEXT, family="ollama", size="3B"
    )
    profile_b = HardwareProfile.objects.create(name="perfil-b", vcpus=4, ram_mb=4096)
    prompt_b = TextPrompt.objects.create(benchmark_config=benchmark_b, label="qb", text="Pergunta B")
    benchmark_b.slm_models.add(model_b)
    benchmark_b.hardware_profiles.add(profile_b)
    for i in range(2):
        Execution.objects.create(
            benchmark=benchmark_b, model=model_b, hardware_profile=profile_b, prompt=prompt_b,
            attempt_number=i + 1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=20,
        )

    return {"a": benchmark_a, "b": benchmark_b}


@pytest.mark.django_db
class TestBenchmarkComparisonAPI:
    def test_comparar_retorna_metrics_performance_lado_a_lado(
        self, api_client, two_benchmarks_for_comparison
    ):
        """T005 (US1): FR-005/FR-006 — métricas de desempenho lado a lado,
        com favorable correto. Conjuntos de modelo/perfil totalmente
        disjuntos entre os dois benchmarks não impedem a comparação
        (FR-011, achado G1)."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        benchmark_b = two_benchmarks_for_comparison["b"]
        url = reverse("benchmark-compare")

        response = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": str(benchmark_b.id)}
        )

        assert response.status_code == status.HTTP_200_OK
        performance = response.data["metrics"]["performance"]

        assert performance["has_sufficient_warm_samples"] == {"a": True, "b": True}
        # B é mais rápido (menor latência, maior throughput) -> "b" vence.
        assert performance["latency_seconds_mean"]["favorable"] == "b"
        assert performance["latency_seconds_p95"]["favorable"] == "b"
        assert performance["throughput_tps_mean"]["favorable"] == "b"
        # Taxa de sucesso 100% dos dois lados -> empate.
        assert performance["success_rate"]["favorable"] == "tie"
        # sample_size é só informativo, sem favorable.
        assert performance["sample_size"] == {"a": 2, "b": 2}
        assert "favorable" not in performance["sample_size"]

    def test_comparar_amostra_warm_insuficiente_omite_favorable_de_latencia(
        self, api_client, two_benchmarks_for_comparison
    ):
        """T005 (US1, FR-006a): benchmark com todas as execuções cold start
        não tem favorito em latência/throughput, mas success_rate continua
        normal."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        params_c = GenerationParameters.objects.create(temperature=0.7)
        benchmark_c = BenchmarkConfig.objects.create(
            name="Só Cold Start", number_of_executions=1, generation_parameters=params_c
        )
        model_c = SlmModel.objects.create(
            name="model-c", tag="latest", exact_version="sha256:ccc", model_type=ModelType.TEXT, family="ollama", size="1B"
        )
        profile_c = HardwareProfile.objects.create(name="perfil-c", vcpus=1, ram_mb=1024)
        prompt_c = TextPrompt.objects.create(benchmark_config=benchmark_c, label="qc", text="Pergunta C")
        benchmark_c.slm_models.add(model_c)
        benchmark_c.hardware_profiles.add(profile_c)
        Execution.objects.create(
            benchmark=benchmark_c, model=model_c, hardware_profile=profile_c, prompt=prompt_c,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=True,
            response_time=9.0, generated_tokens=10,
        )

        url = reverse("benchmark-compare")
        response = api_client.get(
            url, {"benchmark_a": str(benchmark_c.id), "benchmark_b": str(benchmark_a.id)}
        )

        assert response.status_code == status.HTTP_200_OK
        performance = response.data["metrics"]["performance"]

        assert performance["has_sufficient_warm_samples"] == {"a": False, "b": True}
        assert performance["latency_seconds_mean"]["favorable"] is None
        assert performance["latency_seconds_p95"]["favorable"] is None
        assert performance["throughput_tps_mean"]["favorable"] is None
        # success_rate não é afetado pela regra FR-006a.
        assert performance["success_rate"]["favorable"] == "tie"

    def test_comparar_sinaliza_diferencas_de_configuracao(
        self, api_client, two_benchmarks_for_comparison
    ):
        """T011 (US2): FR-007/FR-008/FR-009 — conjuntos de modelo/perfil
        totalmente disjuntos (fixture já garante isso) aparecem em
        only_a/only_b, sem nada em common."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        benchmark_b = two_benchmarks_for_comparison["b"]
        url = reverse("benchmark-compare")

        response = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": str(benchmark_b.id)}
        )

        assert response.status_code == status.HTTP_200_OK
        config_diff = response.data["config_diff"]

        assert config_diff["identical"] is False
        assert config_diff["models"]["common"] == []
        assert config_diff["hardware_profiles"]["common"] == []
        assert len(config_diff["models"]["only_a"]) == 1
        assert len(config_diff["models"]["only_b"]) == 1

    def test_comparar_configuracao_identica_retorna_identical_true(self, api_client):
        """T011 (US2, FR-010): mesma configuração nos dois lados -> nenhuma
        diferença sinalizada."""
        params_a = GenerationParameters.objects.create(temperature=0.5)
        params_b = GenerationParameters.objects.create(temperature=0.5)
        model = SlmModel.objects.create(
            name="llama3.2", tag="1b", exact_version="sha256:ddd", model_type=ModelType.TEXT, family="ollama", size="1B"
        )
        profile = HardwareProfile.objects.create(name="perfil-identico", vcpus=2, ram_mb=2048)

        benchmark_a = BenchmarkConfig.objects.create(
            name="Idêntico A", number_of_executions=10, timeout_seconds=90, generation_parameters=params_a
        )
        benchmark_a.slm_models.add(model)
        benchmark_a.hardware_profiles.add(profile)
        prompt_a = TextPrompt.objects.create(benchmark_config=benchmark_a, label="q", text="Oi")
        Execution.objects.create(
            benchmark=benchmark_a, model=model, hardware_profile=profile, prompt=prompt_a,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10,
        )

        benchmark_b = BenchmarkConfig.objects.create(
            name="Idêntico B", number_of_executions=10, timeout_seconds=90, generation_parameters=params_b
        )
        benchmark_b.slm_models.add(model)
        benchmark_b.hardware_profiles.add(profile)
        prompt_b = TextPrompt.objects.create(benchmark_config=benchmark_b, label="q", text="Oi")
        Execution.objects.create(
            benchmark=benchmark_b, model=model, hardware_profile=profile, prompt=prompt_b,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10,
        )

        url = reverse("benchmark-compare")
        response = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": str(benchmark_b.id)}
        )

        assert response.status_code == status.HTTP_200_OK
        config_diff = response.data["config_diff"]
        assert config_diff["identical"] is True
        assert config_diff["differences"] == []
        assert config_diff["models"]["only_a"] == []
        assert config_diff["models"]["only_b"] == []

    def test_comparar_benchmark_consigo_mesmo_retorna_400(
        self, api_client, two_benchmarks_for_comparison
    ):
        """T016 (US3, FR-002)."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        url = reverse("benchmark-compare")

        response = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": str(benchmark_a.id)}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in response.data

    def test_comparar_benchmark_sem_execucao_concluida_retorna_400(
        self, api_client, two_benchmarks_for_comparison
    ):
        """T016 (US3, FR-004)."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        params_pending = GenerationParameters.objects.create(temperature=0.5)
        benchmark_pending = BenchmarkConfig.objects.create(
            name="Ainda Não Rodou API", number_of_executions=5, generation_parameters=params_pending
        )
        url = reverse("benchmark-compare")

        response = api_client.get(
            url, {"benchmark_a": str(benchmark_pending.id), "benchmark_b": str(benchmark_a.id)}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Ainda Não Rodou API" in response.data["error"]

    def test_comparar_benchmark_inexistente_retorna_404(
        self, api_client, two_benchmarks_for_comparison
    ):
        """T016 (US3, FR-003)."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        url = reverse("benchmark-compare")

        response = api_client.get(
            url,
            {
                "benchmark_a": str(benchmark_a.id),
                "benchmark_b": "00000000-0000-0000-0000-000000000000",
            },
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "error" in response.data

    def test_comparar_sem_parametro_retorna_400(self, api_client, two_benchmarks_for_comparison):
        """T016 (US3): parâmetro ausente ou UUID inválido."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        url = reverse("benchmark-compare")

        response_ausente = api_client.get(url, {"benchmark_a": str(benchmark_a.id)})
        assert response_ausente.status_code == status.HTTP_400_BAD_REQUEST

        response_invalido = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": "nao-e-um-uuid"}
        )
        assert response_invalido.status_code == status.HTTP_400_BAD_REQUEST

    def test_comparar_retorna_resources_quality_disk_com_disponibilidade_mista(
        self, api_client
    ):
        """T022 (US4): FR-005a/FR-005b/FR-005c com disponibilidade só de um
        lado — nunca 0 enganoso, sempre available_a/available_b (achado A1)."""
        params_a = GenerationParameters.objects.create(temperature=0.7)
        benchmark_a = BenchmarkConfig.objects.create(
            name="Recursos A", number_of_executions=1, generation_parameters=params_a
        )
        model_a = SlmModel.objects.create(
            name="model-recursos-a", tag="latest", exact_version="sha256:r1",
            model_type=ModelType.TEXT, family="ollama", size="7B",
        )
        profile_a = HardwareProfile.objects.create(name="perfil-recursos-a", vcpus=2, ram_mb=2048)
        prompt_a = TextPrompt.objects.create(
            benchmark_config=benchmark_a, label="q", text="Pergunta", expected_response="Certo"
        )
        benchmark_a.slm_models.add(model_a)
        benchmark_a.hardware_profiles.add(profile_a)
        execution_a = Execution.objects.create(
            benchmark=benchmark_a, model=model_a, hardware_profile=profile_a, prompt=prompt_a,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10, generated_response="Certo",
        )
        ResourceUsageSample.objects.create(
            execution_id=str(execution_a.id), peak_ram_mb=1500.0, avg_cpu_percent=50.0,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )
        OllamaMetric.objects.create(
            execution_id=str(execution_a.id), model_name="model-recursos-a", repetition_number=1,
            model_disk_size_bytes=1_300_000_000,
        )

        params_b = GenerationParameters.objects.create(temperature=0.7)
        benchmark_b = BenchmarkConfig.objects.create(
            name="Recursos B", number_of_executions=1, generation_parameters=params_b
        )
        model_b = SlmModel.objects.create(
            name="model-recursos-b", tag="latest", exact_version="sha256:r2",
            model_type=ModelType.TEXT, family="ollama", size="3B",
        )
        profile_b = HardwareProfile.objects.create(name="perfil-recursos-b", vcpus=2, ram_mb=2048)
        prompt_b = TextPrompt.objects.create(benchmark_config=benchmark_b, label="q", text="Pergunta sem gabarito")
        benchmark_b.slm_models.add(model_b)
        benchmark_b.hardware_profiles.add(profile_b)
        Execution.objects.create(
            benchmark=benchmark_b, model=model_b, hardware_profile=profile_b, prompt=prompt_b,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10, generated_response="Algo",
        )

        # T021 (US-22/US3): quality vem de ResponseEvaluation (avaliação
        # real), não mais do proxy ingênuo — só o lado A tem avaliação.
        ResponseEvaluation.objects.create(
            execution=execution_a, score=0.9, rationale="Corresponde ao gabarito.",
            judge_model="gemini-2.5-flash",
        )

        url = reverse("benchmark-compare")
        response = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": str(benchmark_b.id)}
        )

        assert response.status_code == status.HTTP_200_OK
        metrics = response.data["metrics"]

        assert metrics["resources"]["available_a"] is True
        assert metrics["resources"]["available_b"] is False
        assert metrics["resources"]["peak_ram_mb"]["a"] == 1500.0
        assert metrics["resources"]["peak_ram_mb"]["b"] is None
        assert metrics["resources"]["peak_ram_mb"]["favorable"] is None

        assert metrics["quality"]["available_a"] is True
        assert metrics["quality"]["available_b"] is False
        assert metrics["quality"]["avg_score"]["a"] == 0.9
        assert metrics["quality"]["avg_score"]["favorable"] is None
        assert "exact_match_rate" not in metrics["quality"]

        disk_models = {m["model_name"]: m for m in metrics["disk"]["models"]}
        assert disk_models["model-recursos-a"]["a"] == 1_300_000_000
        assert "favorable" not in disk_models["model-recursos-a"]

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_comparar_nunca_chama_o_juiz_de_ia(
        self, mock_client_class, api_client, two_benchmarks_for_comparison
    ):
        """T021 (FR-009/SC-004): GET .../comparar/ só lê ResponseEvaluation
        já persistida — nunca dispara uma chamada ao Gemini."""
        benchmark_a = two_benchmarks_for_comparison["a"]
        benchmark_b = two_benchmarks_for_comparison["b"]
        url = reverse("benchmark-compare")

        response = api_client.get(
            url, {"benchmark_a": str(benchmark_a.id), "benchmark_b": str(benchmark_b.id)}
        )

        assert response.status_code == status.HTTP_200_OK
        assert not mock_client_class.return_value.judge_batch.called


@pytest.mark.django_db
class TestPromptLibraryAPI:
    """T007 (006c/US1): PromptViewSet — CRUD completo sobre a biblioteca,
    sempre sem restrição."""

    def test_criar_prompt_textual_na_biblioteca(self, api_client):
        url = reverse("prompt-list")
        response = api_client.post(
            url,
            data={"label": "q1", "text": "Qual a capital da França?", "expected_response": "Paris", "type": "TEXT"},
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["label"] == "q1"
        assert response.data["type"] == "TEXT"

    def test_criar_prompt_multimodal_na_biblioteca(self, api_client):
        tiny_png_base64 = (
            "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwAC"
            "TGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
        )
        url = reverse("prompt-list")
        response = api_client.post(
            url,
            data={
                "label": "img1", "text": "Descreva a imagem", "type": "MULTIMODAL",
                "image_base64": tiny_png_base64, "image_format": "PNG",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["type"] == "MULTIMODAL"
        assert response.data["image_base64"] == tiny_png_base64

    def test_listar_biblioteca(self, api_client):
        TextPrompt.objects.create(label="q1", text="Prompt 1")
        TextPrompt.objects.create(label="q2", text="Prompt 2")

        url = reverse("prompt-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 2

    def test_editar_prompt_da_biblioteca_sem_restricao(self, api_client):
        prompt = TextPrompt.objects.create(label="q1", text="Texto original")
        url = reverse("prompt-detail", kwargs={"pk": prompt.id})

        response = api_client.patch(url, data={"text": "Texto editado"}, format="json")

        assert response.status_code == status.HTTP_200_OK
        prompt.refresh_from_db()
        assert prompt.text == "Texto editado"

    def test_editar_prompt_multimodal_da_biblioteca(self, api_client):
        tiny_png_base64 = "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwACTGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
        outro_base64 = "R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
        prompt = MultimodalPrompt.objects.create(
            label="img1", text="Descreva", image_base64=tiny_png_base64,
            image_format="PNG", image_size=len(tiny_png_base64),
        )
        url = reverse("prompt-detail", kwargs={"pk": prompt.id})

        response = api_client.patch(
            url, data={"image_base64": outro_base64, "type": "MULTIMODAL"}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        prompt.refresh_from_db()
        assert prompt.multimodalprompt.image_base64 == outro_base64

    def test_excluir_prompt_da_biblioteca_sem_restricao(self, api_client):
        prompt = TextPrompt.objects.create(label="q1", text="Prompt a excluir")
        url = reverse("prompt-detail", kwargs={"pk": prompt.id})

        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not TextPrompt.objects.filter(id=prompt.id).exists()

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_editar_e_excluir_na_biblioteca_nao_afeta_benchmark_ja_criado(
        self, mock_list_models, api_client, base_setup
    ):
        """T020 (US3): ponta a ponta — criar prompt -> criar benchmark
        reaproveitando -> editar o original -> benchmark continua com o
        conteúdo antigo -> excluir o original -> benchmark continua
        funcionando."""
        mock_list_models.return_value = []

        create_prompt_url = reverse("prompt-list")
        prompt_response = api_client.post(
            create_prompt_url,
            data={"label": "e2e", "text": "Texto original e2e", "type": "TEXT"},
            format="json",
        )
        prompt_id = prompt_response.data["id"]

        create_benchmark_url = reverse("benchmark-list")
        benchmark_payload = {
            "name": "Bench E2E US3",
            "number_of_executions": 5,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"id": prompt_id}],
        }
        benchmark_response = api_client.post(
            create_benchmark_url, data=json.dumps(benchmark_payload), content_type="application/json"
        )
        benchmark_id = benchmark_response.data["id"]

        edit_url = reverse("prompt-detail", kwargs={"pk": prompt_id})
        edit_response = api_client.patch(edit_url, data={"text": "Texto editado e2e"}, format="json")
        assert edit_response.status_code == status.HTTP_200_OK

        detail_url = reverse("benchmark-detail", kwargs={"pk": benchmark_id})
        detail_response = api_client.get(detail_url)
        assert detail_response.data["prompts"][0]["text"] == "Texto original e2e"

        delete_url = reverse("prompt-detail", kwargs={"pk": prompt_id})
        delete_response = api_client.delete(delete_url)
        assert delete_response.status_code == status.HTTP_204_NO_CONTENT

        detail_after_delete = api_client.get(detail_url)
        assert detail_after_delete.status_code == status.HTTP_200_OK
        assert detail_after_delete.data["prompts"][0]["text"] == "Texto original e2e"

    @patch("benchmarks.services.ollama_service.OllamaService.list_models")
    def test_listar_biblioteca_inclui_prompts_ja_usados_por_benchmark(
        self, mock_list_models, api_client, base_setup
    ):
        """T022 (US4): GET /prompts/ inclui prompts já usados por algum
        benchmark — a biblioteca nunca "esconde" um prompt por estar em
        uso (não existe esse conceito de bloqueio)."""
        mock_list_models.return_value = []
        prompt = TextPrompt.objects.create(label="ja-usado", text="Prompt já usado")

        create_benchmark_url = reverse("benchmark-list")
        payload = {
            "name": "Bench Listagem US4",
            "number_of_executions": 5,
            "slm_models": [str(base_setup["model"].id)],
            "hardware_profiles": [base_setup["profile"].id],
            "generation_parameters": {"temperature": 0.3},
            "prompts": [{"id": str(prompt.id)}],
        }
        create_response = api_client.post(
            create_benchmark_url, data=json.dumps(payload), content_type="application/json"
        )
        assert create_response.status_code == status.HTTP_201_CREATED

        list_url = reverse("prompt-list")
        list_response = api_client.get(list_url)

        assert list_response.status_code == status.HTTP_200_OK
        ids_na_biblioteca = {item["id"] for item in list_response.data}
        assert str(prompt.id) in ids_na_biblioteca
        # a cópia do benchmark (id diferente) não deve aparecer na biblioteca.
        copia_id = create_response.data["prompts"][0]["id"]
        assert copia_id not in ids_na_biblioteca


@pytest.fixture
def benchmark_para_exportar(db):
    """T008 (US1): benchmark com 1 execução COMPLETED (métricas completas)
    e 1 TIMEOUT (sem métricas, sem perfil) — contrato do endpoint
    exportar-resultados/ (contracts/exportar-resultados.md)."""
    params = GenerationParameters.objects.create(temperature=0.5, seed=7)
    benchmark = BenchmarkConfig.objects.create(
        name="Bench Export API", number_of_executions=2, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:export-api",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name="perfil-export-api", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Qual a capital da França?",
        expected_response="Paris",
    )
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)

    completed = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
        attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=True,
        generated_response="Paris.", response_time=1.42, generated_tokens=18,
        metrics={"exact_match": True},
    )
    OllamaMetric.objects.create(
        execution_id=str(completed.id), model_name="llama3.2:1b", repetition_number=1,
        total_duration_ns=1_420_000_000, eval_count=18, tokens_per_second=18.4, ttft_ms=230.5,
    )
    ResourceUsageSample.objects.create(
        execution_id=str(completed.id), peak_ram_mb=1820.5, avg_cpu_percent=65.2,
        sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
    )
    Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=None, prompt=prompt,
        attempt_number=2, status=ExecutionStatus.TIMEOUT,
        error="Timeout: modelo não respondeu em 120s.",
    )

    return {"benchmark": benchmark, "completed": completed}


@pytest.mark.django_db
class TestResultsExportAPI:
    """T008 (US1): contrato HTTP de GET .../{id}/exportar-resultados/
    (contracts/exportar-resultados.md)."""

    def test_exportar_benchmark_completo_retorna_200_com_todas_as_secoes(
        self, api_client, benchmark_para_exportar
    ):
        benchmark = benchmark_para_exportar["benchmark"]
        completed = benchmark_para_exportar["completed"]
        # T021 (US-22/US3): quality_evaluation substitui quality_metrics.
        ResponseEvaluation.objects.create(
            execution=completed, score=0.85, rationale="Corresponde ao gabarito.",
            judge_model="gemini-2.5-flash",
        )

        response = api_client.get(f"/api/v1/benchmarks/benchmarks/{benchmark.id}/exportar-resultados/")

        assert response.status_code == status.HTTP_200_OK
        data = response.data
        assert data["benchmark"]["id"] == str(benchmark.id)
        assert data["config_source"] == "live"
        assert len(data["hardware_profiles"]) == 1
        assert len(data["results"]) == 2

        completed_entry = next(r for r in data["results"] if r["execution_id"] == str(completed.id))
        assert completed_entry["latency_metrics"]["tokens_per_second"] == 18.4
        assert completed_entry["resource_metrics"]["peak_ram_mb"] == 1820.5
        assert completed_entry["quality_evaluation"]["score"] == 0.85
        assert "quality_metrics" not in completed_entry

        timed_out_entry = next(r for r in data["results"] if r["status"] == ExecutionStatus.TIMEOUT)
        assert timed_out_entry["latency_metrics"] is None
        assert timed_out_entry["resource_metrics"] is None
        assert timed_out_entry["hardware_profile"] is None
        assert timed_out_entry["quality_evaluation"] is None

        # SC-004: o corpo inteiro precisa ser serializável em JSON puro.
        json.dumps(data)

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_exportar_nunca_chama_o_juiz_de_ia(
        self, mock_client_class, api_client, benchmark_para_exportar
    ):
        """T021 (FR-009/SC-004): GET .../exportar-resultados/ só lê
        ResponseEvaluation já persistida — nunca dispara chamada ao Gemini."""
        benchmark = benchmark_para_exportar["benchmark"]

        response = api_client.get(f"/api/v1/benchmarks/benchmarks/{benchmark.id}/exportar-resultados/")

        assert response.status_code == status.HTTP_200_OK
        assert not mock_client_class.return_value.judge_batch.called

    def test_exportar_benchmark_sem_execucoes_retorna_200_com_lista_vazia(self, api_client, db):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Bench Export Vazio", number_of_executions=1, generation_parameters=params
        )

        response = api_client.get(f"/api/v1/benchmarks/benchmarks/{benchmark.id}/exportar-resultados/")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["results"] == []

    def test_exportar_benchmark_inexistente_retorna_404(self, api_client):
        response = api_client.get(
            "/api/v1/benchmarks/benchmarks/00000000-0000-0000-0000-000000000000/exportar-resultados/"
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "não encontrado" in response.data["error"]


@pytest.fixture
def gemini_settings(settings):
    settings.GEMINI_API_KEY = "test-key"
    settings.GEMINI_MODEL = "gemini-2.5-flash"
    return settings


@pytest.fixture
def benchmark_para_avaliar(db):
    """T008/T015 (US1/US2): benchmark com 1 execução elegível (COMPLETED +
    gabarito) e 1 sem gabarito — contrato dos endpoints avaliar/avaliacoes
    (contracts/avaliar-qualidade.md)."""
    params = GenerationParameters.objects.create(temperature=0.5)
    benchmark = BenchmarkConfig.objects.create(
        name="Bench Avaliar API", number_of_executions=2, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:avaliar-api",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name="perfil-avaliar-api", vcpus=2, ram_mb=2048)
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)

    prompt_com_gabarito = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Qual a capital da França?",
        expected_response="Paris",
    )
    prompt_sem_gabarito = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q2", text="Pergunta sem gabarito",
    )

    elegivel = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt_com_gabarito,
        attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="A capital é Paris.",
    )
    sem_gabarito = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt_sem_gabarito,
        attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Qualquer coisa",
    )

    return {"benchmark": benchmark, "elegivel": elegivel, "sem_gabarito": sem_gabarito}


@pytest.mark.django_db
class TestQualityEvaluationAPI:
    """T008 (US1): contrato HTTP de POST .../{id}/avaliar/
    (contracts/avaliar-qualidade.md). FR-009/SC-004: GeminiJudgeClient só é
    chamado a partir deste endpoint."""

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_avaliar_com_corpo_vazio_retorna_200_com_as_5_listas(
        self, mock_client_class, api_client, gemini_settings, benchmark_para_avaliar
    ):
        mock_client = mock_client_class.return_value
        mock_client.judge_batch.side_effect = lambda items: {
            item["execution_id"]: {"score": 0.9, "rationale": "Correto.", "raw_response": {}}
            for item in items
        }
        benchmark = benchmark_para_avaliar["benchmark"]

        response = api_client.post(
            f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliar/", data={}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.data
        for key in ("evaluated", "kept", "missing_ground_truth", "not_completed", "failures"):
            assert key in data

        elegivel_id = str(benchmark_para_avaliar["elegivel"].id)
        sem_gabarito_id = str(benchmark_para_avaliar["sem_gabarito"].id)
        assert elegivel_id in [e["execution_id"] for e in data["evaluated"]]
        assert sem_gabarito_id in data["missing_ground_truth"]

        # 022a: exatamente uma chamada em lote ao juiz, só pra execução elegível.
        assert mock_client.judge_batch.call_count == 1

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_avaliar_com_forcar_reavaliacao_reprocessa(
        self, mock_client_class, api_client, gemini_settings, benchmark_para_avaliar
    ):
        mock_client = mock_client_class.return_value
        mock_client.judge_batch.side_effect = lambda items: {
            item["execution_id"]: {"score": 0.9, "rationale": "Correto.", "raw_response": {}}
            for item in items
        }
        benchmark = benchmark_para_avaliar["benchmark"]
        url = f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliar/"

        primeira = api_client.post(url, data={}, format="json")
        assert primeira.status_code == status.HTTP_200_OK

        segunda_sem_forcar = api_client.post(url, data={}, format="json")
        elegivel_id = str(benchmark_para_avaliar["elegivel"].id)
        assert elegivel_id in [e["execution_id"] for e in segunda_sem_forcar.data["kept"]]

        segunda_com_forcar = api_client.post(
            url, data={"forcar_reavaliacao": True}, format="json"
        )
        assert elegivel_id in [e["execution_id"] for e in segunda_com_forcar.data["evaluated"]]
        assert mock_client.judge_batch.call_count == 2

    def test_avaliar_sem_gemini_api_key_retorna_400(
        self, api_client, settings, benchmark_para_avaliar
    ):
        settings.GEMINI_API_KEY = None
        benchmark = benchmark_para_avaliar["benchmark"]

        response = api_client.post(
            f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliar/", data={}, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in response.data

    def test_avaliar_benchmark_inexistente_retorna_404(self, api_client, gemini_settings):
        response = api_client.post(
            "/api/v1/benchmarks/benchmarks/00000000-0000-0000-0000-000000000000/avaliar/",
            data={}, format="json",
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_avaliar_benchmark_sem_execucao_elegivel_retorna_200_vazio(
        self, mock_client_class, api_client, gemini_settings, db
    ):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Sem Elegiveis API", number_of_executions=1, generation_parameters=params
        )
        model = SlmModel.objects.create(
            name="model-vazio", tag="latest", exact_version="sha256:vazio-api",
            model_type=ModelType.TEXT, family="ollama", size="1B",
        )
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q", text="Sem gabarito")
        Execution.objects.create(
            benchmark=benchmark, model=model, prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="R",
        )

        response = api_client.post(
            f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliar/", data={}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["evaluated"] == []
        assert not mock_client_class.return_value.judge_batch.called


@pytest.mark.django_db
class TestQualityEvaluationsQueryAPI:
    """T015 (US2): contrato HTTP de GET .../{id}/avaliacoes/. SC-003:
    nenhuma chamada ao juiz de IA em nenhum dos casos."""

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_avaliacoes_depois_de_avaliar_retorna_current_preenchido(
        self, mock_client_class, api_client, gemini_settings, benchmark_para_avaliar
    ):
        mock_client = mock_client_class.return_value
        mock_client.judge_batch.side_effect = lambda items: {
            item["execution_id"]: {"score": 0.9, "rationale": "Correto.", "raw_response": {}}
            for item in items
        }
        benchmark = benchmark_para_avaliar["benchmark"]

        api_client.post(f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliar/", data={}, format="json")
        mock_client.judge_batch.reset_mock()

        response = api_client.get(f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliacoes/")

        assert response.status_code == status.HTTP_200_OK
        elegivel_id = str(benchmark_para_avaliar["elegivel"].id)
        current_by_id = {c["execution_id"]: c for c in response.data["current"]}
        assert current_by_id[elegivel_id]["score"] == 0.9
        assert not mock_client.judge_batch.called

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_avaliacoes_benchmark_nunca_avaliado_retorna_200_nao_e_erro(
        self, mock_client_class, api_client, gemini_settings, benchmark_para_avaliar
    ):
        benchmark = benchmark_para_avaliar["benchmark"]

        response = api_client.get(f"/api/v1/benchmarks/benchmarks/{benchmark.id}/avaliacoes/")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["current"] == []
        elegivel_id = str(benchmark_para_avaliar["elegivel"].id)
        assert elegivel_id in response.data["never_evaluated"]
        assert not mock_client_class.return_value.judge_batch.called

    def test_avaliacoes_benchmark_inexistente_retorna_404(self, api_client):
        response = api_client.get(
            "/api/v1/benchmarks/benchmarks/00000000-0000-0000-0000-000000000000/avaliacoes/"
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestComparativeMatrixAPI:
    """T008 (US1, 020c): contrato HTTP de GET .../{id}/matriz-comparativa/
    (contracts/matriz-comparativa.md)."""

    def test_matriz_comparativa_retorna_200_com_formato_esperado(
        self, api_client, benchmark_para_avaliar
    ):
        benchmark = benchmark_para_avaliar["benchmark"]

        response = api_client.get(
            f"/api/v1/benchmarks/benchmarks/{benchmark.id}/matriz-comparativa/"
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.data
        assert data["benchmark_id"] == str(benchmark.id)
        assert "pareto_axes" in data
        assert "cells" in data
        cell = data["cells"][0]
        for key in (
            "model_id", "model_name", "hardware_profile_id", "hardware_profile_name",
            "status", "latency_seconds_median", "quality_score_mean",
            "resource_peak_ram_mb", "pareto_optimal",
        ):
            assert key in cell

    def test_matriz_comparativa_benchmark_inexistente_retorna_404(self, api_client):
        response = api_client.get(
            "/api/v1/benchmarks/benchmarks/00000000-0000-0000-0000-000000000000/matriz-comparativa/"
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND