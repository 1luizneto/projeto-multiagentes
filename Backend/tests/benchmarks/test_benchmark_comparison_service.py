import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import BenchmarkComparisonService
from hardware_profiles.models import HardwareProfile


class TestFavorable:
    """T004 (US1): helper puro _favorable — sem necessidade de banco."""

    def test_menor_valor_vence_quando_higher_is_better_false(self):
        assert BenchmarkComparisonService._favorable(1.0, 2.0, higher_is_better=False) == "a"
        assert BenchmarkComparisonService._favorable(2.0, 1.0, higher_is_better=False) == "b"

    def test_maior_valor_vence_quando_higher_is_better_true(self):
        assert BenchmarkComparisonService._favorable(2.0, 1.0, higher_is_better=True) == "a"
        assert BenchmarkComparisonService._favorable(1.0, 2.0, higher_is_better=True) == "b"

    def test_empate_retorna_tie(self):
        assert BenchmarkComparisonService._favorable(1.0, 1.0, higher_is_better=True) == "tie"
        assert BenchmarkComparisonService._favorable(0.0, 0.0, higher_is_better=False) == "tie"

    def test_valor_ausente_retorna_none(self):
        """Achado A1/U1 do /speckit-analyze: nunca elege vencedor com base
        em dado ausente."""
        assert BenchmarkComparisonService._favorable(None, 2.0, higher_is_better=True) is None
        assert BenchmarkComparisonService._favorable(1.0, None, higher_is_better=True) is None
        assert BenchmarkComparisonService._favorable(None, None, higher_is_better=True) is None


@pytest.fixture
def two_benchmarks_same_config(db):
    """Dois benchmarks com configuração idêntica (mesmo modelo/perfil,
    mesmos parâmetros de geração) — usado pra provar identical=True."""
    params_a = GenerationParameters.objects.create(
        temperature=0.7, seed=42, num_predict=256, num_ctx=2048
    )
    params_b = GenerationParameters.objects.create(
        temperature=0.7, seed=42, num_predict=256, num_ctx=2048
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:aaa", model_type=ModelType.TEXT, family="ollama", size="1B"
    )
    profile = HardwareProfile.objects.create(name="perfil-unico", vcpus=2, ram_mb=2048)

    benchmark_a = BenchmarkConfig.objects.create(
        name="Config Igual A", number_of_executions=20, timeout_seconds=120, generation_parameters=params_a
    )
    benchmark_a.slm_models.add(model)
    benchmark_a.hardware_profiles.add(profile)

    benchmark_b = BenchmarkConfig.objects.create(
        name="Config Igual B", number_of_executions=20, timeout_seconds=120, generation_parameters=params_b
    )
    benchmark_b.slm_models.add(model)
    benchmark_b.hardware_profiles.add(profile)

    return {"a": benchmark_a, "b": benchmark_b, "model": model, "profile": profile}


@pytest.mark.django_db
class TestDiffScalarFields:
    """T010 (US2): FR-007/FR-008 — diferenças de configuração."""

    def test_configuracao_identica_nao_gera_diferencas(self, two_benchmarks_same_config):
        differences = BenchmarkComparisonService._diff_scalar_fields(
            two_benchmarks_same_config["a"], two_benchmarks_same_config["b"]
        )
        assert differences == []

    def test_number_of_executions_diferente_aparece_em_differences(self, two_benchmarks_same_config):
        benchmark_b = two_benchmarks_same_config["b"]
        benchmark_b.number_of_executions = 30
        benchmark_b.save()

        differences = BenchmarkComparisonService._diff_scalar_fields(
            two_benchmarks_same_config["a"], benchmark_b
        )

        assert {"aspect": "number_of_executions", "a": 20, "b": 30} in differences

    def test_temperature_diferente_aparece_em_differences(self, two_benchmarks_same_config):
        benchmark_b = two_benchmarks_same_config["b"]
        benchmark_b.generation_parameters.temperature = 0.9
        benchmark_b.generation_parameters.save()

        differences = BenchmarkComparisonService._diff_scalar_fields(
            two_benchmarks_same_config["a"], benchmark_b
        )

        assert {
            "aspect": "generation_parameters.temperature", "a": 0.7, "b": 0.9,
        } in differences


@pytest.mark.django_db
class TestDiffSets:
    """T010 (US2): FR-009 — modelos/perfis exclusivos vs. comuns."""

    def test_conjuntos_identicos_ficam_todos_em_common(self, two_benchmarks_same_config):
        diff = BenchmarkComparisonService._diff_sets(
            two_benchmarks_same_config["a"], two_benchmarks_same_config["b"]
        )
        model_exact_version = two_benchmarks_same_config["model"].get_exact_version()

        assert diff["models"]["common"] == [model_exact_version]
        assert diff["models"]["only_a"] == []
        assert diff["models"]["only_b"] == []
        assert diff["hardware_profiles"]["common"] == ["perfil-unico"]

    def test_modelo_exclusivo_de_um_lado(self, two_benchmarks_same_config):
        benchmark_b = two_benchmarks_same_config["b"]
        extra_model = SlmModel.objects.create(
            name="phi3", tag="latest", exact_version="sha256:ccc", model_type=ModelType.TEXT, family="ollama", size="3B"
        )
        benchmark_b.slm_models.add(extra_model)

        diff = BenchmarkComparisonService._diff_sets(two_benchmarks_same_config["a"], benchmark_b)

        assert diff["models"]["only_b"] == [extra_model.get_exact_version()]
        assert diff["models"]["only_a"] == []


@pytest.mark.django_db
class TestCompareValidation:
    """T015 (US3): FR-002/FR-004 — compare() recusa entradas inválidas."""

    def test_recusa_comparar_benchmark_consigo_mesmo(self, two_benchmarks_same_config):
        benchmark_a = two_benchmarks_same_config["a"]

        with pytest.raises(ValueError, match="consigo mesmo"):
            BenchmarkComparisonService().compare(benchmark_a, benchmark_a)

    def test_recusa_benchmark_sem_execucao_concluida(self, two_benchmarks_same_config):
        benchmark_a = two_benchmarks_same_config["a"]
        prompt = TextPrompt.objects.create(benchmark_config=benchmark_a, label="q", text="Oi")
        Execution.objects.create(
            benchmark=benchmark_a, model=two_benchmarks_same_config["model"],
            hardware_profile=two_benchmarks_same_config["profile"], prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10,
        )
        params_pending = GenerationParameters.objects.create(temperature=0.5)
        benchmark_pending = BenchmarkConfig.objects.create(
            name="Ainda Não Rodou", number_of_executions=5, generation_parameters=params_pending
        )

        with pytest.raises(ValueError, match="Ainda Não Rodou"):
            BenchmarkComparisonService().compare(benchmark_pending, benchmark_a)
