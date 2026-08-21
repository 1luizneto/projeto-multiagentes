import json
from unittest.mock import patch

import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from benchmarks.models import BenchmarkConfig, GenerationParameters, SlmModel, ModelType, TextPrompt
from hardware_profiles.models import HardwareProfile


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def profile_setup(db):
    model = SlmModel.objects.create(
        name="llama3",
        tag="latest",
        exact_version="sha256:hwprofile123",
        model_type=ModelType.TEXT,
        family="ollama",
        size="7B",
        is_downloaded=True,
    )
    profiles = [
        HardwareProfile.objects.create(name=f"perfil-{i}", vcpus=2, ram_mb=2048)
        for i in range(6)
    ]
    return {"model": model, "profiles": profiles}


def _payload(model_id, profile_ids):
    return {
        "name": "Bench com Perfis",
        "number_of_executions": 5,
        "slm_models": [str(model_id)],
        "hardware_profiles": profile_ids,
        "generation_parameters": {"temperature": 0.5},
        "prompts": [{"label": "p1", "text": "Diga oi"}],
    }


@pytest.mark.django_db
class TestBenchmarkHardwareProfiles:
    def test_create_with_one_profile_returns_201_expanded(self, api_client, profile_setup):
        url = reverse("benchmark-list")
        profile = profile_setup["profiles"][0]
        payload = _payload(profile_setup["model"].id, [profile.id])

        response = api_client.post(
            url, data=json.dumps(payload), content_type="application/json"
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert len(response.data["hardware_profiles"]) == 1
        assert response.data["hardware_profiles"][0]["id"] == profile.id
        assert response.data["hardware_profiles"][0]["name"] == profile.name

    def test_create_with_multiple_profiles_returns_201(self, api_client, profile_setup):
        url = reverse("benchmark-list")
        chosen = profile_setup["profiles"][:3]
        payload = _payload(profile_setup["model"].id, [p.id for p in chosen])

        response = api_client.post(
            url, data=json.dumps(payload), content_type="application/json"
        )

        assert response.status_code == status.HTTP_201_CREATED
        returned_ids = {p["id"] for p in response.data["hardware_profiles"]}
        assert returned_ids == {p.id for p in chosen}

    def test_create_without_profiles_returns_400(self, api_client, profile_setup):
        url = reverse("benchmark-list")
        payload = _payload(profile_setup["model"].id, [])

        response = api_client.post(
            url, data=json.dumps(payload), content_type="application/json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "hardware_profiles" in response.data

    @override_settings(MAX_HARDWARE_PROFILES_PER_BENCHMARK=5)
    def test_create_with_more_than_max_profiles_returns_400(self, api_client, profile_setup):
        url = reverse("benchmark-list")
        all_six = profile_setup["profiles"]
        payload = _payload(profile_setup["model"].id, [p.id for p in all_six])

        response = api_client.post(
            url, data=json.dumps(payload), content_type="application/json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "hardware_profiles" in response.data


@pytest.mark.django_db
class TestExecuteEndpointHardwareProfileErrors:
    def test_execute_without_profile_returns_400(self, api_client, db):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Sem Perfil Via API", number_of_executions=1, generation_parameters=params
        )
        model = SlmModel.objects.create(
            name="llama3", tag="latest", exact_version="sha256:semperfil",
            model_type=ModelType.TEXT, family="ollama", size="7B", is_downloaded=True,
        )
        benchmark.slm_models.add(model)
        TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="oi")

        url = reverse("benchmark-execute", kwargs={"pk": benchmark.id})
        response = api_client.post(url, data={}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "perfil de hardware" in response.data["error"]

    @patch("benchmarks.services.benchmark_executor.docker_esta_rodando")
    def test_execute_with_docker_unavailable_returns_503(
        self, mock_docker_running, api_client, profile_setup
    ):
        mock_docker_running.return_value = False

        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Docker Indisponível Via API",
            number_of_executions=1,
            generation_parameters=params,
        )
        benchmark.slm_models.add(profile_setup["model"])
        benchmark.hardware_profiles.add(profile_setup["profiles"][0])
        TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="oi")

        url = reverse("benchmark-execute", kwargs={"pk": benchmark.id})
        response = api_client.post(url, data={}, format="json")

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
