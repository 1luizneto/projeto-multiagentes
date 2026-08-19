from unittest.mock import patch

import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ImageFormat,
    ModelType,
    MultimodalPrompt,
    ResponseEvaluation,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import QualityJudgeService
from hardware_profiles.models import HardwareProfile

TINY_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwAC"
    "TGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
)


@pytest.fixture(autouse=True)
def gemini_settings(settings):
    settings.GEMINI_API_KEY = "test-key"
    settings.GEMINI_MODEL = "gemini-2.5-flash"


@pytest.fixture
def benchmark_com_execucoes_variadas(db):
    """Um benchmark com: 1 execução elegível (COMPLETED + gabarito), 1 sem
    gabarito, 1 não concluída (TIMEOUT) — cobre as 3 categorias básicas de
    classificação (FR-002/FR-003/FR-004)."""
    params = GenerationParameters.objects.create(temperature=0.5)
    benchmark = BenchmarkConfig.objects.create(
        name="Bench Quality Judge", number_of_executions=3, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:qjs",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name="perfil-qjs", vcpus=2, ram_mb=2048)
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)

    prompt_com_gabarito = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Pergunta 1", expected_response="Gabarito 1"
    )
    prompt_sem_gabarito = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q2", text="Pergunta 2"
    )

    elegivel = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt_com_gabarito,
        attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Resposta 1",
    )
    sem_gabarito = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt_sem_gabarito,
        attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Resposta 2",
    )
    nao_concluida = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt_com_gabarito,
        attempt_number=2, status=ExecutionStatus.TIMEOUT,
    )

    return {
        "benchmark": benchmark,
        "elegivel": elegivel,
        "sem_gabarito": sem_gabarito,
        "nao_concluida": nao_concluida,
    }


@pytest.mark.django_db
class TestEvaluateBenchmarkClassification:
    """T007 (US1): FR-002/FR-003/FR-004/SC-002 — toda execução cai em
    exatamente uma categoria."""

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_classifica_elegivel_sem_gabarito_e_nao_concluida(
        self, mock_client_class, benchmark_com_execucoes_variadas
    ):
        mock_client = mock_client_class.return_value
        mock_client.judge.return_value = {
            "score": 0.9, "rationale": "Boa resposta.", "raw_response": {},
        }

        result = QualityJudgeService().evaluate_benchmark(
            benchmark_com_execucoes_variadas["benchmark"]
        )

        elegivel_id = str(benchmark_com_execucoes_variadas["elegivel"].id)
        sem_gabarito_id = str(benchmark_com_execucoes_variadas["sem_gabarito"].id)
        nao_concluida_id = str(benchmark_com_execucoes_variadas["nao_concluida"].id)

        assert elegivel_id in [e["execution_id"] for e in result["evaluated"]]
        assert sem_gabarito_id in result["missing_ground_truth"]
        assert nao_concluida_id in [e["execution_id"] for e in result["not_completed"]]
        assert result["kept"] == []
        assert result["failures"] == []
        # ResponseEvaluation persistida pra execução elegível.
        assert ResponseEvaluation.objects.filter(
            execution_id=benchmark_com_execucoes_variadas["elegivel"].id
        ).count() == 1

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_padrao_nao_reprocessa_execucao_ja_avaliada(
        self, mock_client_class, benchmark_com_execucoes_variadas
    ):
        elegivel = benchmark_com_execucoes_variadas["elegivel"]
        ResponseEvaluation.objects.create(
            execution=elegivel, score=0.4, rationale="Avaliação anterior", judge_model="gemini-2.5-flash",
        )
        mock_client = mock_client_class.return_value

        result = QualityJudgeService().evaluate_benchmark(
            benchmark_com_execucoes_variadas["benchmark"], force=False
        )

        assert not mock_client.judge.called
        elegivel_id = str(elegivel.id)
        assert elegivel_id in [e["execution_id"] for e in result["kept"]]
        assert elegivel_id not in [e["execution_id"] for e in result["evaluated"]]
        assert ResponseEvaluation.objects.filter(execution_id=elegivel.id).count() == 1

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_forcar_reavaliacao_reprocessa_e_soma_ao_historico(
        self, mock_client_class, benchmark_com_execucoes_variadas
    ):
        elegivel = benchmark_com_execucoes_variadas["elegivel"]
        ResponseEvaluation.objects.create(
            execution=elegivel, score=0.4, rationale="Avaliação anterior", judge_model="gemini-2.5-flash",
        )
        mock_client = mock_client_class.return_value
        mock_client.judge.return_value = {
            "score": 0.95, "rationale": "Reavaliação.", "raw_response": {},
        }

        result = QualityJudgeService().evaluate_benchmark(
            benchmark_com_execucoes_variadas["benchmark"], force=True
        )

        assert mock_client.judge.called
        elegivel_id = str(elegivel.id)
        assert elegivel_id in [e["execution_id"] for e in result["evaluated"]]
        assert result["kept"] == []
        # Histórico: as 2 avaliações continuam no banco (FR-008).
        assert ResponseEvaluation.objects.filter(execution_id=elegivel.id).count() == 2

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_falha_isolada_de_uma_execucao_nao_aborta_as_demais(
        self, mock_client_class, benchmark_com_execucoes_variadas
    ):
        """FR-006."""
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = benchmark_com_execucoes_variadas["benchmark"]
        model = SlmModel.objects.first()
        profile = HardwareProfile.objects.first()
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q3", text="Pergunta 3", expected_response="Gabarito 3"
        )
        segunda_elegivel = Execution.objects.create(
            benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Resposta 3",
        )

        mock_client = mock_client_class.return_value
        elegivel_id = str(benchmark_com_execucoes_variadas["elegivel"].id)

        def _judge_side_effect(prompt_text, expected_response, generated_response):
            if generated_response == "Resposta 1":
                raise RuntimeError("Erro de rede simulado.")
            return {"score": 0.8, "rationale": "OK", "raw_response": {}}

        mock_client.judge.side_effect = _judge_side_effect

        result = QualityJudgeService().evaluate_benchmark(benchmark)

        assert elegivel_id in [f["execution_id"] for f in result["failures"]]
        assert str(segunda_elegivel.id) in [e["execution_id"] for e in result["evaluated"]]
        assert not ResponseEvaluation.objects.filter(execution_id=elegivel_id).exists()
        assert ResponseEvaluation.objects.filter(execution_id=segunda_elegivel.id).exists()

    def test_recusa_sem_gemini_api_key(self, settings, benchmark_com_execucoes_variadas):
        settings.GEMINI_API_KEY = None

        with pytest.raises(Exception):
            QualityJudgeService().evaluate_benchmark(
                benchmark_com_execucoes_variadas["benchmark"]
            )

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_benchmark_sem_nenhuma_execucao_elegivel_retorna_vazio_sem_erro(
        self, mock_client_class, db
    ):
        """Edge case spec.md: nenhum gabarito/nenhuma execução concluída."""
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Sem Elegiveis", number_of_executions=1, generation_parameters=params
        )
        model = SlmModel.objects.create(
            name="model-x", tag="latest", exact_version="sha256:sem-eleg",
            model_type=ModelType.TEXT, family="ollama", size="1B",
        )
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q", text="Sem gabarito")
        Execution.objects.create(
            benchmark=benchmark, model=model, prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="R",
        )
        mock_client = mock_client_class.return_value

        result = QualityJudgeService().evaluate_benchmark(benchmark)

        assert result["evaluated"] == []
        assert not mock_client.judge.called

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_prompt_multimodal_com_gabarito_e_avaliado_como_textual(
        self, mock_client_class, db
    ):
        """Edge case spec.md: prompt multimodal com gabarito segue o mesmo
        caminho de um prompt textual."""
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Bench Multimodal", number_of_executions=1, generation_parameters=params
        )
        model = SlmModel.objects.create(
            name="model-vision", tag="latest", exact_version="sha256:mm",
            model_type=ModelType.VISION_LANGUAGE, family="ollama", size="7B",
        )
        prompt = MultimodalPrompt.objects.create(
            benchmark_config=benchmark, label="img1", text="Descreva a imagem",
            expected_response="Uma imagem de teste.", image_base64=TINY_PNG_BASE64,
            image_format=ImageFormat.PNG, image_size=len(TINY_PNG_BASE64),
        )
        execution = Execution.objects.create(
            benchmark=benchmark, model=model, prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED,
            generated_response="Uma imagem de teste gerada.",
        )
        mock_client = mock_client_class.return_value
        mock_client.judge.return_value = {"score": 0.9, "rationale": "OK", "raw_response": {}}

        result = QualityJudgeService().evaluate_benchmark(benchmark)

        assert str(execution.id) in [e["execution_id"] for e in result["evaluated"]]
        assert mock_client.judge.called


@pytest.mark.django_db
class TestGetCurrentEvaluations:
    """T014 (US2): QualityJudgeService.get_current_evaluations — nenhuma
    chamada ao juiz de IA."""

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_current_traz_avaliacao_mais_recente_por_execucao(
        self, mock_client_class, benchmark_com_execucoes_variadas
    ):
        elegivel = benchmark_com_execucoes_variadas["elegivel"]
        ResponseEvaluation.objects.create(
            execution=elegivel, score=0.4, rationale="Antiga", judge_model="gemini-2.5-flash",
        )
        newer = ResponseEvaluation.objects.create(
            execution=elegivel, score=0.9, rationale="Recente", judge_model="gemini-2.5-flash",
        )

        result = QualityJudgeService().get_current_evaluations(
            benchmark_com_execucoes_variadas["benchmark"]
        )

        current_by_id = {c["execution_id"]: c for c in result["current"]}
        assert current_by_id[str(elegivel.id)]["score"] == 0.9
        assert current_by_id[str(elegivel.id)]["rationale"] == "Recente"
        assert not mock_client_class.return_value.judge.called

    @patch("benchmarks.services.quality_judge_service.GeminiJudgeClient")
    def test_classifica_missing_ground_truth_not_completed_never_evaluated(
        self, mock_client_class, benchmark_com_execucoes_variadas
    ):
        result = QualityJudgeService().get_current_evaluations(
            benchmark_com_execucoes_variadas["benchmark"]
        )

        elegivel_id = str(benchmark_com_execucoes_variadas["elegivel"].id)
        sem_gabarito_id = str(benchmark_com_execucoes_variadas["sem_gabarito"].id)
        nao_concluida_id = str(benchmark_com_execucoes_variadas["nao_concluida"].id)

        assert result["current"] == []
        assert elegivel_id in result["never_evaluated"]
        assert sem_gabarito_id in result["missing_ground_truth"]
        assert nao_concluida_id in [e["execution_id"] for e in result["not_completed"]]
        assert not mock_client_class.return_value.judge.called
