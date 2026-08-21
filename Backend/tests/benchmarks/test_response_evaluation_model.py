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
from hardware_profiles.models import HardwareProfile


@pytest.fixture
def two_executions(db):
    """T004 (Foundational): duas execuções COMPLETED de um mesmo benchmark,
    usadas pra testar `latest_per_execution` isoladamente do resto da US."""
    params = GenerationParameters.objects.create(temperature=0.5)
    benchmark = BenchmarkConfig.objects.create(
        name="Bench Evaluation Model", number_of_executions=2, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:eval-model",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name="perfil-eval", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
    )
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)

    exec_a = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
        attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Resposta A",
    )
    exec_b = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
        attempt_number=2, status=ExecutionStatus.COMPLETED, generated_response="Resposta B",
    )
    return {"a": exec_a, "b": exec_b}


@pytest.mark.django_db
class TestLatestPerExecution:
    """T004 (Foundational): ResponseEvaluation.objects.latest_per_execution."""

    def test_execucao_sem_avaliacao_fica_ausente_do_dict(self, two_executions):
        current = ResponseEvaluation.objects.latest_per_execution(
            [str(two_executions["a"].id), str(two_executions["b"].id)]
        )
        assert current == {}

    def test_resolve_avaliacao_mais_recente_por_execucao(self, two_executions):
        exec_a = two_executions["a"]
        exec_b = two_executions["b"]

        older = ResponseEvaluation.objects.create(
            execution=exec_a, score=0.4, rationale="Primeira avaliação", judge_model="gemini-2.5-flash",
        )
        newer = ResponseEvaluation.objects.create(
            execution=exec_a, score=0.9, rationale="Reavaliação melhor", judge_model="gemini-2.5-flash",
        )
        only_b = ResponseEvaluation.objects.create(
            execution=exec_b, score=0.5, rationale="Única avaliação de B", judge_model="gemini-2.5-flash",
        )

        current = ResponseEvaluation.objects.latest_per_execution(
            [str(exec_a.id), str(exec_b.id)]
        )

        # Histórico completo (older + newer) continua no banco (FR-008) —
        # só a mais recente é resolvida como "corrente".
        assert ResponseEvaluation.objects.filter(execution=exec_a).count() == 2
        assert current[str(exec_a.id)].id == newer.id
        assert current[str(exec_a.id)].score == 0.9
        assert current[str(exec_b.id)].id == only_b.id
        assert older.id != newer.id  # sanity: são registros distintos

    def test_ignora_execution_ids_fora_da_lista_pedida(self, two_executions):
        exec_a = two_executions["a"]
        exec_b = two_executions["b"]
        ResponseEvaluation.objects.create(
            execution=exec_b, score=0.5, rationale="B", judge_model="gemini-2.5-flash",
        )

        current = ResponseEvaluation.objects.latest_per_execution([str(exec_a.id)])

        assert str(exec_b.id) not in current
