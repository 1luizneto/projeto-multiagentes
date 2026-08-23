import base64
import io
import pytest
from django.core.exceptions import ValidationError
from PIL import Image

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkConfiguration,
    Execution,
    FileFormat,
    GenerationParameters,
    MultimodalPrompt,
    SlmModel,
    TextPrompt,
)


def generate_dummy_base64_image(width: int, height: int) -> str:
    """Gera uma imagem Base64 em memória para os testes de dimensão."""
    image = Image.new("RGB", (width, height), color="blue")
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")


@pytest.fixture
def base_benchmark(db):
    """Fixture que fornece um BenchmarkConfig configurado para reaproveitamento nos testes."""
    params = GenerationParameters.objects.create(temperature=0.0)
    return BenchmarkConfig.objects.create(
        name="Test Bench", number_of_executions=5, generation_parameters=params
    )


@pytest.mark.django_db
class TestSlmModel:
    def test_valid_model_creation(self):
        model = SlmModel(name="llama3", tag="8b-instruct", exact_version = "SHA256", family = "ollama", size = "7B")
        model.full_clean()
        model.save()
        assert model.name == "llama3"

    def test_invalid_name_format_with_colon(self):
        model = SlmModel(name="llama3:8b", tag="latest")
        with pytest.raises(ValidationError) as exc_info:
            model.full_clean()
        assert "name" in exc_info.value.message_dict

    def test_is_valid_for_benchmark_logic(self):
        model = SlmModel(name="phi3", is_downloaded=True, exact_version="sha256:abc")
        assert model.is_valid_for_benchmark() is True

        model_pending = SlmModel(name="phi3", is_downloaded=False, exact_version="")
        assert model_pending.is_valid_for_benchmark() is False

    def test_get_exact_version_sem_hash_usa_tag(self):
        """Sem exact_version, cai no formato de tag normal (nome:tag)."""
        model = SlmModel(name="gemma3", tag="1b", exact_version="")
        assert model.get_exact_version() == "gemma3:1b"

    def test_get_exact_version_com_hash_sem_prefixo_usa_arroba(self):
        """Bug real: com exact_version só o hash cru (sem 'sha256:'), como o
        Ollama devolve em `ollama list`, o resultado precisa usar '@', não
        ':' — 'gemma3:<hash>' não existe como tag e o Ollama responde 404."""
        model = SlmModel(
            name="gemma3", tag="1b",
            exact_version="8648f39daa8fbf5b18c7b4e6a8fb4990c692751d49917417b8842ca5758e7ffc",
        )
        assert model.get_exact_version() == (
            "gemma3@sha256:8648f39daa8fbf5b18c7b4e6a8fb4990c692751d49917417b8842ca5758e7ffc"
        )

    def test_get_exact_version_com_hash_ja_prefixado(self):
        """Se exact_version já vier com o prefixo 'sha256:', não duplica."""
        model = SlmModel(name="phi3", tag="latest", exact_version="sha256:abc123")
        assert model.get_exact_version() == "phi3@sha256:abc123"

    def test_get_ollama_reference_sempre_usa_nome_tag(self):
        """get_ollama_reference() é a referência real pro Ollama aceitar em
        generate/chat -- sempre 'nome:tag', com ou sem exact_version
        preenchido (diferente de get_exact_version(), que usa '@sha256:'
        quando disponível, formato que o Ollama rejeita nessas chamadas)."""
        model = SlmModel(
            name="gemma3", tag="1b",
            exact_version="8648f39daa8fbf5b18c7b4e6a8fb4990c692751d49917417b8842ca5758e7ffc",
        )
        assert model.get_ollama_reference() == "gemma3:1b"

        model_sem_hash = SlmModel(name="gemma3", tag="1b", exact_version="")
        assert model_sem_hash.get_ollama_reference() == "gemma3:1b"


@pytest.mark.django_db
class TestGenerationParameters:
    def test_valid_parameters(self):
        params = GenerationParameters(temperature=0.7, top_p=0.9, num_ctx=4096)
        params.full_clean()
        params.save()
        assert params.temperature == 0.7

    def test_invalid_temperature_range(self):
        params = GenerationParameters(temperature=2.5)
        with pytest.raises(ValidationError) as exc_info:
            params.full_clean()
        assert "temperature" in exc_info.value.message_dict

    def test_invalid_negative_values(self):
        params = GenerationParameters(num_ctx=-100, seed=-1)
        with pytest.raises(ValidationError) as exc_info:
            params.full_clean()
        assert "num_ctx" in exc_info.value.message_dict
        assert "seed" in exc_info.value.message_dict


@pytest.mark.django_db
class TestTextPrompt:
    def test_valid_text_prompt(self, base_benchmark):
        prompt = TextPrompt(
            benchmark_config=base_benchmark, label="q1", text="Qual a capital do Brasil?"
        )
        prompt.full_clean()
        prompt.save()
        assert prompt.text == "Qual a capital do Brasil?"

    def test_empty_text_validation(self, base_benchmark):
        prompt = TextPrompt(benchmark_config=base_benchmark, label="q2", text="   ")
        with pytest.raises(ValidationError) as exc_info:
            prompt.full_clean()
        assert "text" in exc_info.value.message_dict

    def test_max_length_validation(self, base_benchmark):
        long_text = "A" * 5001
        prompt = TextPrompt(benchmark_config=base_benchmark, label="q3", text=long_text)
        with pytest.raises(ValidationError) as exc_info:
            prompt.full_clean()
        assert "text" in exc_info.value.message_dict


@pytest.mark.django_db
class TestMultimodalPrompt:
    def test_valid_image_dimensions(self, base_benchmark):
        b64_img = generate_dummy_base64_image(800, 600)
        prompt = MultimodalPrompt(
            benchmark_config=base_benchmark,
            label="img1",
            text="Descreva a imagem.",
            image_base64=b64_img,
            image_size=len(b64_img),
        )
        prompt.full_clean()
        prompt.save()
        assert prompt.pk is not None

    def test_exceeds_max_dimensions(self, base_benchmark):
        b64_img = generate_dummy_base64_image(4097, 100)
        prompt = MultimodalPrompt(
            benchmark_config=base_benchmark,
            label="img2",
            text="Descreva.",
            image_base64=b64_img,
            image_size=len(b64_img),
        )
        with pytest.raises(ValidationError) as exc_info:
            prompt.full_clean()
        assert "image_base64" in exc_info.value.message_dict


@pytest.mark.django_db
class TestBenchmarkConfiguration:
    def test_value_object_immutability(self):
        config_data = {"test": "data"}
        snapshot = BenchmarkConfiguration(
            identifier="snap_001",
            full_config=config_data,
            file_format=FileFormat.JSON
        )
        snapshot.save()
        
        # Testar a geração automática do checksum
        assert snapshot.checksum is not None
        assert snapshot.validate_integrity() is True

        # Testar a trava de mutabilidade (Value Object)
        snapshot.description = "Tentativa de alteração maliciosa"
        with pytest.raises(ValidationError, match="Violacão de Value Object"):
            snapshot.save()


@pytest.mark.django_db
class TestBenchmarkConfig:
    def test_models_limit_validation(self, base_benchmark):
        model1 = SlmModel.objects.create(name="m1", tag="latest",  exact_version = "SHA256", family = "ollama", size = "7B")
        model2 = SlmModel.objects.create(name="m2", tag="latest",  exact_version = "SHA256", family = "ollama", size = "7B")
        model3 = SlmModel.objects.create(name="m3", tag="latest",  exact_version = "SHA256", family = "ollama", size = "7B")
        model4 = SlmModel.objects.create(name="m4", tag="latest",  exact_version = "SHA256", family = "ollama", size = "7B")

        # Testar estouro do limite (Violacão da US-05)
        base_benchmark.slm_models.set([model1, model2, model3, model4])
        with pytest.raises(ValidationError) as exc_info:
            base_benchmark.validate_models_limit()
        
        assert "entre 1 e 3 modelos" in str(exc_info.value)

        # Testar alocação válida
        base_benchmark.slm_models.set([model1, model2])
        try:
            base_benchmark.validate_models_limit()
        except ValidationError:
            pytest.fail("validate_models_limit() disparou erro inesperado para 2 modelos.")

    def test_current_run_number_default_e_1(self, base_benchmark):
        """011c (Foundational, T002): campo novo, valor padrão 1 — benchmark
        recém-criado (nunca reexecutado) está implicitamente na rodada 1."""
        assert base_benchmark.current_run_number == 1

    def test_execution_run_number_default_e_1(self, base_benchmark):
        """011c (Foundational, T002): mesma lógica, agora em Execution —
        execuções existentes antes desta feature viram "rodada 1" via
        default da migração (data-model.md)."""
        model = SlmModel.objects.create(
            name="m-run-default", tag="latest", exact_version="sha256:run-default",
            family="ollama", size="7B",
        )
        prompt = TextPrompt.objects.create(
            benchmark_config=base_benchmark, label="q1", text="Pergunta"
        )
        execution = Execution.objects.create(
            benchmark=base_benchmark, model=model, prompt=prompt, attempt_number=1,
        )
        assert execution.run_number == 1

    def test_current_run_executions_ignora_rodada_anterior(self, base_benchmark):
        """011c (Foundational, T003): current_run_executions filtra só as
        execuções cujo run_number bate com current_run_number do benchmark
        — execuções de outra rodada (mesmo benchmark) ficam de fora."""
        model = SlmModel.objects.create(
            name="m-current-run", tag="latest", exact_version="sha256:current-run",
            family="ollama", size="7B",
        )
        prompt = TextPrompt.objects.create(
            benchmark_config=base_benchmark, label="q1", text="Pergunta"
        )
        execucao_rodada_1 = Execution.objects.create(
            benchmark=base_benchmark, model=model, prompt=prompt, attempt_number=1,
            run_number=1,
        )
        execucao_rodada_2 = Execution.objects.create(
            benchmark=base_benchmark, model=model, prompt=prompt, attempt_number=1,
            run_number=2,
        )
        base_benchmark.current_run_number = 2
        base_benchmark.save()

        current = list(base_benchmark.current_run_executions)

        assert current == [execucao_rodada_2]
        assert execucao_rodada_1 not in current