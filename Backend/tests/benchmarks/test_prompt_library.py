import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ImageFormat,
    ModelType,
    MultimodalPrompt,
    SlmModel,
    TextPrompt,
)
from hardware_profiles.models import HardwareProfile

TINY_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwAC"
    "TGCSAQANHQEDgslx/wAAAABJRU5ErkJggg=="
)


@pytest.mark.django_db
class TestLibraryPromptCreation:
    """T008 (US1): benchmark_config=None é um estado válido — regressão do
    clean() antigo, que exigia benchmark_config."""

    def test_criar_prompt_textual_sem_benchmark_config(self):
        prompt = TextPrompt.objects.create(
            label="q1", text="Qual a capital da França?", expected_response="Paris"
        )
        assert prompt.benchmark_config_id is None
        assert prompt.is_library_prompt is True

    def test_criar_prompt_multimodal_sem_benchmark_config(self):
        prompt = MultimodalPrompt.objects.create(
            label="img1",
            text="Descreva a imagem",
            image_base64=TINY_PNG_BASE64,
            image_format=ImageFormat.PNG,
            image_size=len(TINY_PNG_BASE64),
        )
        assert prompt.benchmark_config_id is None
        assert prompt.is_library_prompt is True

    def test_prompt_com_benchmark_config_nao_e_library_prompt(self, db):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Bench Teste", number_of_executions=1, generation_parameters=params
        )
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta"
        )
        assert prompt.is_library_prompt is False


@pytest.mark.django_db
class TestLibraryQuerySet:
    """T008 (US1): TextPrompt.objects.library() só retorna entradas sem benchmark."""

    def test_library_retorna_so_prompts_sem_benchmark(self):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Bench Library Test", number_of_executions=1, generation_parameters=params
        )
        livre = TextPrompt.objects.create(label="livre", text="Prompt livre")
        TextPrompt.objects.create(benchmark_config=benchmark, label="copia", text="Cópia de benchmark")

        library_ids = set(TextPrompt.objects.library().values_list("id", flat=True))

        assert livre.id in library_ids
        assert len(library_ids) == 1

    def test_rotulos_repetidos_na_biblioteca_nao_geram_erro(self):
        """FR-013: unicidade de rótulo só entre cópias do mesmo benchmark —
        NULL é distinto em UNIQUE, então a biblioteca permite repetição."""
        TextPrompt.objects.create(label="mesmo-rotulo", text="Versão 1")
        TextPrompt.objects.create(label="mesmo-rotulo", text="Versão 2")

        assert TextPrompt.objects.library().filter(label="mesmo-rotulo").count() == 2
