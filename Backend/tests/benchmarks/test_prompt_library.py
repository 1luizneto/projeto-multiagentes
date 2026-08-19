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
TINY_GIF_BASE64 = "R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="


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


@pytest.fixture
def benchmark(db):
    params = GenerationParameters.objects.create(temperature=0.5)
    return BenchmarkConfig.objects.create(
        name="Bench Clone Test", number_of_executions=1, generation_parameters=params
    )


@pytest.mark.django_db
class TestCloneForBenchmark:
    """T012 (US2): TextPrompt.clone_for_benchmark — cria cópia independente."""

    def test_clona_prompt_textual(self, benchmark):
        original = TextPrompt.objects.create(
            label="q1", text="Pergunta original", expected_response="Resposta"
        )

        copia = original.clone_for_benchmark(benchmark)

        assert copia.id != original.id
        assert copia.benchmark_config_id == benchmark.id
        assert copia.source_prompt_id == original.id
        assert copia.label == original.label
        assert copia.text == original.text
        assert copia.expected_response == original.expected_response
        # o original continua na biblioteca, intocado.
        original.refresh_from_db()
        assert original.benchmark_config_id is None

    def test_clona_prompt_multimodal(self, benchmark):
        original = MultimodalPrompt.objects.create(
            label="img1", text="Descreva", image_base64=TINY_PNG_BASE64,
            image_format=ImageFormat.PNG, image_size=len(TINY_PNG_BASE64),
            can_be_skipped=True,
        )

        copia = original.clone_for_benchmark(benchmark)

        assert copia.id != original.id
        assert copia.benchmark_config_id == benchmark.id
        assert copia.source_prompt_id == original.id
        assert hasattr(copia, "multimodalprompt")
        mp_copia = copia.multimodalprompt
        assert mp_copia.image_base64 == TINY_PNG_BASE64
        assert mp_copia.can_be_skipped is True

    def test_clonar_uma_copia_tambem_funciona(self, benchmark):
        """Clonar não exige que a origem seja necessariamente uma entrada
        de biblioteca "pura" — clonar uma cópia também funciona (spec não
        proíbe), source_prompt aponta pra ela mesma."""
        original = TextPrompt.objects.create(label="q1", text="Original")
        primeira_copia = original.clone_for_benchmark(benchmark)

        params = GenerationParameters.objects.create(temperature=0.1)
        outro_benchmark = BenchmarkConfig.objects.create(
            name="Outro Bench", number_of_executions=1, generation_parameters=params
        )
        segunda_copia = primeira_copia.clone_for_benchmark(outro_benchmark)

        assert segunda_copia.source_prompt_id == primeira_copia.id


@pytest.mark.django_db
class TestBibliotecaNaoAfetaCopiasExistentes:
    """T019 (US3): editar/excluir um prompt da biblioteca nunca afeta
    cópias já feitas por benchmarks anteriores."""

    def test_editar_prompt_da_biblioteca_nao_altera_copia_ja_feita(self, benchmark):
        original = TextPrompt.objects.create(label="q1", text="Texto original")
        copia = original.clone_for_benchmark(benchmark)

        original.text = "Texto editado depois da cópia"
        original.save()

        copia.refresh_from_db()
        assert copia.text == "Texto original"

    def test_excluir_prompt_da_biblioteca_nao_apaga_copia_e_zera_source_prompt(self, benchmark):
        original = TextPrompt.objects.create(label="q1", text="Texto original")
        copia = original.clone_for_benchmark(benchmark)
        original_id = original.id

        original.delete()

        copia.refresh_from_db()
        assert copia.text == "Texto original"
        assert copia.source_prompt_id is None
        assert not TextPrompt.objects.filter(id=original_id).exists()

    def test_editar_prompt_multimodal_da_biblioteca_nao_altera_copia(self, benchmark):
        original = MultimodalPrompt.objects.create(
            label="img1", text="Descreva", image_base64=TINY_PNG_BASE64,
            image_format=ImageFormat.PNG, image_size=len(TINY_PNG_BASE64),
        )
        copia = original.clone_for_benchmark(benchmark)

        original.multimodalprompt.image_base64 = TINY_GIF_BASE64
        original.multimodalprompt.image_size = len(TINY_GIF_BASE64)
        original.multimodalprompt.save()

        copia.refresh_from_db()
        assert copia.multimodalprompt.image_base64 == TINY_PNG_BASE64

    def test_excluir_prompt_multimodal_da_biblioteca_nao_apaga_copia(self, benchmark):
        original = MultimodalPrompt.objects.create(
            label="img1", text="Descreva", image_base64=TINY_PNG_BASE64,
            image_format=ImageFormat.PNG, image_size=len(TINY_PNG_BASE64),
        )
        copia = original.clone_for_benchmark(benchmark)

        original.delete()

        copia.refresh_from_db()
        assert copia.multimodalprompt.image_base64 == TINY_PNG_BASE64
        assert copia.source_prompt_id is None
