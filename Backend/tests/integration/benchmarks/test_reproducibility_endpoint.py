"""RNF-02 (US3, T025): GET /benchmarks/{id}/reprodutibilidade/ fim a fim
(quickstart.md, Cenário 3)."""

from unittest.mock import MagicMock

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    RunEnvironmentSnapshot,
    SlmModel,
    TextPrompt,
)
from benchmarks.services.benchmark_executor import BenchmarkExecutor
from hardware_profiles.models import HardwareProfile

LATENCIAS = [1.00, 1.02, 0.98, 1.01, 0.99, 1.03, 0.97, 1.00]


def _url(benchmark, **query):
    url = reverse("benchmark-reproducibility", kwargs={"pk": benchmark.pk})
    if query:
        url += "?" + "&".join(f"{k}={v}" for k, v in query.items())
    return url


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def benchmark(db):
    params = GenerationParameters.objects.create(temperature=0.0, seed=42, num_ctx=2048)
    bench = BenchmarkConfig.objects.create(
        name="bench-endpoint-repro", number_of_executions=2, timeout_seconds=120,
        generation_parameters=params,
    )
    model = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="llama3:latest", family="llama",
        size="7B", is_downloaded=True, model_type=ModelType.TEXT,
    )
    bench.slm_models.set([model])
    bench.hardware_profiles.set([HardwareProfile.objects.create(name="2cpu-2gb", vcpus=2, ram_mb=2048)])
    TextPrompt.objects.create(label="q1", text="Capital do Brasil?", benchmark_config=bench)
    return bench


def _rodada_persistida(benchmark, run_number, latencias=LATENCIAS, ollama_version="0.6.2"):
    """Rodada já concluída, montada direto no banco — permite controlar as
    latências (com Ollama mockado elas ficam ~0 e caem fora da amostra warm)."""
    model = benchmark.slm_models.first()
    profile = benchmark.hardware_profiles.first()
    prompt = benchmark.prompts.first()
    for i, latencia in enumerate(latencias, start=1):
        Execution.objects.create(
            benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
            attempt_number=i, run_number=run_number, status=ExecutionStatus.COMPLETED,
            response_time=latencia, is_cold_start=(i == 1),
        )
    RunEnvironmentSnapshot.objects.create(
        benchmark=benchmark, run_number=run_number, docker_version="27.3.1",
        ollama_version=ollama_version,
        generation_parameters_snapshot=benchmark.generation_parameters.to_dict(),
    )
    BenchmarkConfig.objects.filter(pk=benchmark.pk).update(current_run_number=run_number)
    benchmark.refresh_from_db()


@pytest.mark.django_db
class TestReproducibilityEndpoint:
    def test_rodadas_equivalentes(self, api_client, benchmark):
        _rodada_persistida(benchmark, 1)
        _rodada_persistida(benchmark, 2, [t + 0.001 for t in LATENCIAS])

        response = api_client.get(_url(benchmark))

        assert response.status_code == status.HTTP_200_OK
        assert (response.data["run_a"], response.data["run_b"]) == (1, 2)
        assert response.data["latency_equivalence"]["verdict"] == "equivalent"
        assert response.data["environment_diff"]["identical"] is True

    def test_divergencia_de_ambiente_nao_bloqueia(self, api_client, benchmark):
        _rodada_persistida(benchmark, 1, ollama_version="0.6.1")
        _rodada_persistida(benchmark, 2, ollama_version="0.6.2")

        response = api_client.get(_url(benchmark, run_a=1, run_b=2))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["environment_diff"]["differences"] == [
            {"aspect": "ollama_version", "run_a": "0.6.1", "run_b": "0.6.2"}
        ]

    def test_rodada_inexistente_retorna_400_sem_config_base_diff(self, api_client, benchmark):
        _rodada_persistida(benchmark, 1)

        response = api_client.get(_url(benchmark, run_a=1, run_b=99))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "não existe" in response.data["error"]
        assert "config_base_diff" not in response.data

    @pytest.mark.parametrize("valor", ["abc", "0", "-1"])
    def test_parametro_invalido_retorna_400(self, api_client, benchmark, valor):
        response = api_client.get(_url(benchmark, run_a=valor))

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_benchmark_inexistente_retorna_404(self, api_client, db):
        url = reverse(
            "benchmark-reproducibility", kwargs={"pk": "00000000-0000-0000-0000-000000000000"}
        )

        assert api_client.get(url).status_code == status.HTTP_404_NOT_FOUND

    def test_benchmark_editado_entre_rodadas_e_recusado(self, api_client, benchmark, mocker):
        """FR-013 ponta a ponta: as duas rodadas rodam pelo executor real
        (Docker/Ollama mockados), o seed é editado entre elas, e o endpoint
        recusa com o aspecto divergente — em vez de comparar como se fossem
        a mesma configuração."""
        mocker.patch("benchmarks.services.benchmark_executor.docker_esta_rodando", return_value=True)
        mocker.patch("benchmarks.services.benchmark_executor.obter_versao_docker", return_value="27.3.1")
        container = mocker.patch("benchmarks.services.benchmark_executor.ExecutorDeContainer").return_value
        contexto = MagicMock()
        contexto.__enter__.return_value = MagicMock(id="fake")
        container.iniciar_servico_restrito.return_value = contexto
        container.verificou_oom.return_value = False
        ollama = mocker.patch("benchmarks.services.benchmark_executor.OllamaService").return_value
        ollama.test_connection.return_value = True
        ollama.get_version.return_value = "0.6.2"
        ollama.generate_response.return_value = {"response": "Brasília", "eval_count": 5}

        executor = BenchmarkExecutor()
        executor.execute_all(benchmark)  # rodada 1, seed 42

        params = benchmark.generation_parameters
        params.seed = 7
        params.save()
        executor.execute_all(benchmark)  # rodada 2, seed 7

        response = api_client.get(_url(benchmark))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert {"aspect": "generation_parameters.seed", "run_a": 42, "run_b": 7} in (
            response.data["config_base_diff"]["differences"]
        )
        assert "latency_equivalence" not in response.data
