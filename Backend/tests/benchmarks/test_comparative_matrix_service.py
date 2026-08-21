import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    ResponseEvaluation,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import ComparativeMatrixService
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import ResourceUsageSample


def _criar_modelo(name):
    return SlmModel.objects.create(
        name=name, tag="latest", exact_version=f"sha256:{name}",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )


def _criar_perfil(name):
    return HardwareProfile.objects.create(name=name, vcpus=2, ram_mb=2048)


def _criar_benchmark(nome="Bench Matriz", n=5):
    params = GenerationParameters.objects.create(temperature=0.5)
    return BenchmarkConfig.objects.create(
        name=nome, number_of_executions=n, generation_parameters=params
    )


def _criar_execucao(
    benchmark, model, perfil, prompt, attempt=1, status=ExecutionStatus.COMPLETED,
    response_time=1.0, is_cold_start=False, generated_response="R",
):
    return Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=perfil, prompt=prompt,
        attempt_number=attempt, status=status, response_time=response_time,
        generated_tokens=10 if status == ExecutionStatus.COMPLETED else None,
        is_cold_start=is_cold_start, generated_response=generated_response,
    )


def _avaliar(execution, score=0.8):
    return ResponseEvaluation.objects.create(
        execution=execution, score=score, rationale="OK", judge_model="gemini-2.5-flash",
    )


def _amostrar_recurso(execution, peak_ram_mb=1500.0):
    return ResourceUsageSample.objects.create(
        execution_id=str(execution.id), peak_ram_mb=peak_ram_mb, avg_cpu_percent=50.0,
        sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
    )


def _cell(result, model, perfil):
    return next(
        c for c in result["cells"]
        if c["model_id"] == str(model.id) and c["hardware_profile_id"] == str(perfil.id)
    )


@pytest.mark.django_db
class TestBuildMatrixBasic:
    """T004-T007 (US1): ComparativeMatrixService.build_matrix — matriz por
    combinação modelo x perfil, sem marcação de Pareto ainda (US2)."""

    def test_matriz_com_2x2_combinacoes_traz_metricas_corretas(self):
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil_x, perfil_y = _criar_perfil("perfil-x"), _criar_perfil("perfil-y")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil_x, perfil_y)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        combos = [(model_a, perfil_x), (model_a, perfil_y), (model_b, perfil_x), (model_b, perfil_y)]
        executions_by_combo = {}
        for model, perfil in combos:
            execs = [
                _criar_execucao(benchmark, model, perfil, prompt, attempt=i + 1, response_time=1.0 + i)
                for i in range(2)
            ]
            executions_by_combo[(model.id, perfil.id)] = execs

        alvo = executions_by_combo[(model_a.id, perfil_x.id)]
        for e in alvo:
            _avaliar(e, score=0.8)
            _amostrar_recurso(e, peak_ram_mb=1500.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert result["benchmark_id"] == str(benchmark.id)
        assert len(result["cells"]) == 4

        cell = _cell(result, model_a, perfil_x)
        assert cell["status"] == "dados_disponiveis"
        assert cell["latency_seconds_median"] == 1.5  # mediana de 1.0 e 2.0
        assert cell["quality_score_mean"] == 0.8
        assert cell["resource_peak_ram_mb"] == 1500.0
        assert cell["pareto_optimal"] is None  # fase US1 — Pareto ainda não calculado

    def test_qualidade_nunca_avaliada_retorna_null(self):
        """FR-003: célula nunca avaliada por qualidade fica null, não erro/zero."""
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )
        _criar_execucao(benchmark, model, perfil, prompt)

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell = _cell(result, model, perfil)
        assert cell["status"] == "dados_disponiveis"
        assert cell["quality_score_mean"] is None

    def test_celula_so_com_cold_start_retorna_latencia_null(self):
        """research.md item 4: sem amostra warm suficiente, latência fica null."""
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="Pergunta")
        _criar_execucao(benchmark, model, perfil, prompt, is_cold_start=True)

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell = _cell(result, model, perfil)
        assert cell["status"] == "dados_disponiveis"
        assert cell["latency_seconds_median"] is None

    def test_celula_sem_amostragem_de_recurso_retorna_null(self):
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="Pergunta")
        _criar_execucao(benchmark, model, perfil, prompt)
        # Nenhuma ResourceUsageSample criada pra essa execução.

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell = _cell(result, model, perfil)
        assert cell["resource_peak_ram_mb"] is None
