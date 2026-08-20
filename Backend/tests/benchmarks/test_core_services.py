import pytest
from unittest.mock import MagicMock, patch
from django.core.exceptions import ValidationError

from PIL import Image
from io import BytesIO
import base64

from benchmarks.models import (
    BenchmarkConfig,
    GenerationParameters,
    ModelType,
    MultimodalPrompt,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import (
    ConfigurationValidator,
    ModelFactory,
    OllamaService,
)


def create_valid_base64_image():
    """Cria uma imagem PNG simples e retorna como Base64"""
    # Criar uma imagem simples
    image = Image.new('RGB', (800, 600), color='red')
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    image_bytes = buffer.getvalue()
    return base64.b64encode(image_bytes).decode('utf-8')

class TestOllamaService:
    @patch("benchmarks.services.ollama_service.ollama")
    def test_list_models(self, mock_ollama_module):
        mock_ollama_module.list.return_value = {"models": [{"name": "llama3:latest"}]}
        
        
        service = OllamaService()
        models = service.list_models()
        
        assert len(models) == 1
        assert models[0]["name"] == "llama3:latest"
        mock_ollama_module.list.assert_called_once()

    @patch("benchmarks.services.ollama_service.ollama")
    def test_generate_response(self, mock_ollama_module):
        mock_ollama_module.generate.return_value = {"response": "Olá!", "eval_count": 5}
        
        service = OllamaService()
        response = service.generate_response("llama3:latest", "Diga oi")
        
        assert response["response"] == "Olá!"
        assert response["eval_count"] == 5
        # US-13b: keep_alive agora é sempre repassado explicitamente
        # (None por padrão, quando o chamador não especifica).
        mock_ollama_module.generate.assert_called_once_with(
            model="llama3:latest", prompt="Diga oi", options={}, stream=False,
            keep_alive=None,
        )

    @patch("benchmarks.services.ollama_service.ollama")
    def test_generate_response_repassa_keep_alive(self, mock_ollama_module):
        """US-13b (US3): quando o chamador especifica keep_alive, ele chega
        até o client do Ollama sem alteração."""
        mock_ollama_module.generate.return_value = {"response": "Olá!", "eval_count": 5}

        service = OllamaService()
        service.generate_response("llama3:latest", "Diga oi", keep_alive=-1)

        mock_ollama_module.generate.assert_called_once_with(
            model="llama3:latest", prompt="Diga oi", options={}, stream=False,
            keep_alive=-1,
        )

    @patch("benchmarks.services.ollama_service.ollama")
    def test_unload_model_chama_generate_com_keep_alive_zero(self, mock_ollama_module):
        """US-13b (FR-004a): unload_model descarrega o modelo sem rodar
        inferência — generate com keep_alive=0 e sem prompt."""
        service = OllamaService()
        service.unload_model("llama3:latest")

        mock_ollama_module.generate.assert_called_once_with(
            model="llama3:latest", keep_alive=0,
        )

    @patch("benchmarks.services.ollama_service.ollama")
    def test_unload_model_falha_e_best_effort(self, mock_ollama_module):
        """US-13b (FR-004a): uma falha ao descarregar não deve propagar —
        best-effort, só loga e segue."""
        mock_ollama_module.generate.side_effect = Exception("modelo já descarregado")

        service = OllamaService()
        service.unload_model("llama3:latest")  # não deve levantar exceção


@pytest.mark.django_db
class TestModelFactory:
    @patch("benchmarks.services.model_factory.OllamaService")
    def test_create_text_model(self, mock_service_class):
        mock_service = mock_service_class.return_value
        mock_service.get_model_info.return_value = {
            "details": {"family": "llama", "families": ["llama"]}
        }
        mock_service.list_models.return_value = [
            {"name": "llama3:latest", "digest": "sha256:123", "size": 4000000000}
        ]

        factory = ModelFactory(ollama_service=mock_service)
        model = factory.create_ollama_model("llama3:latest")

        assert model.name == "llama3"
        assert model.tag == "latest"
        assert model.model_type == ModelType.TEXT
        assert model.is_downloaded is True
        assert model.exact_version == "sha256:123"

    @patch("benchmarks.services.model_factory.OllamaService")
    def test_create_model_normaliza_digest_sem_prefixo_sha256(self, mock_service_class):
        """Bug real: em produção o `ollama list()` devolve o digest SEM o
        prefixo 'sha256:' (visto em teste manual). O ModelFactory precisa
        normalizar isso na gravação, senão SlmModel.get_exact_version()
        monta uma referência de modelo inválida pro Ollama (404 na hora de
        executar o benchmark)."""
        mock_service = mock_service_class.return_value
        mock_service.get_model_info.return_value = {
            "details": {"family": "gemma3", "families": ["gemma3"]}
        }
        mock_service.list_models.return_value = [
            {"name": "gemma3:1b", "digest": "8648f39daa8fbf5b18c7b4e6a8fb4990c692751d49917417b8842ca5758e7ffc", "size": 999890000}
        ]

        factory = ModelFactory(ollama_service=mock_service)
        model = factory.create_ollama_model("gemma3:1b")

        assert model.exact_version == (
            "sha256:8648f39daa8fbf5b18c7b4e6a8fb4990c692751d49917417b8842ca5758e7ffc"
        )
        assert model.get_exact_version() == (
            "gemma3@sha256:8648f39daa8fbf5b18c7b4e6a8fb4990c692751d49917417b8842ca5758e7ffc"
        )

    @patch("benchmarks.services.model_factory.OllamaService")
    def test_create_multimodal_model(self, mock_service_class):
        mock_service = mock_service_class.return_value
        # Injetando uma família de visão computacional ("llava")
        mock_service.get_model_info.return_value = {
            "details": {"family": "llava", "families": ["llama", "clip", "llava"]}
        }
        mock_service.list_models.return_value = [
            {"name": "llava:13b", "digest": "sha256:abc", "size": 7000000000}
        ]

        factory = ModelFactory(ollama_service=mock_service)
        model = factory.create_ollama_model("llava:13b")

        assert model.model_type == ModelType.MULTIMODAL


@pytest.mark.django_db
class TestConfigurationValidator:
    def test_validate_executions_number(self):
        # Falha crítica (US-07: mínimo 1)
        with pytest.raises(ValidationError):
            ConfigurationValidator.validate_executions_number(0)

        # Aviso (Soft-Warning) para < 20
        warnings = ConfigurationValidator.validate_executions_number(5)
        assert len(warnings) == 1
        assert "abaixo do limiar recomendado" in warnings[0]

        # Ideal (Sem avisos)
        warnings_clean = ConfigurationValidator.validate_executions_number(25)
        assert len(warnings_clean) == 0

    def test_validate_selected_models_invalid_status(self):
        model_pending = SlmModel.objects.create(
            name="llama3", tag="latest", is_downloaded=False, exact_version = "sha256", family="llama", size="7B"
        )
        
        with pytest.raises(ValidationError) as exc_info:
            ConfigurationValidator.validate_selected_models([model_pending])
        
        assert "não está apto para execução" in exc_info.value.message_dict["slm_models"][0]

    def test_validate_models_compatibility_us06b(self):
        model_text = SlmModel.objects.create(
            name="llama3", tag="latest", model_type=ModelType.TEXT, exact_version = "sha256", family="llama", size="7B"
        )
        params = GenerationParameters.objects.create(temperature=0.0)
        benchmark = BenchmarkConfig.objects.create(
            name="Test MM", generation_parameters=params
        )
        with patch.object(MultimodalPrompt, 'extract_image_dimensions') as mock_extract:
        # Configurar o mock para retornar dimensões válidas
            mock_extract.return_value = (800, 600)
            prompt_mm = MultimodalPrompt.objects.create(
                benchmark_config=benchmark,
                label="img1",
                text="O que tem na imagem?",
                image_base64="fakebase64",
                image_size = 1024,
                can_be_skipped=False # Obrigatório
            )

        with pytest.raises(ValidationError) as exc_info:
            ConfigurationValidator.validate_models_compatibility([model_text], [prompt_mm])
        
        assert "compatibility" in exc_info.value.message_dict
        assert "Violacão da US-06b" in exc_info.value.message_dict["compatibility"][0]

    def test_validate_models_compatibility_skipped_allowed(self):
        model_text = SlmModel.objects.create(
            name="llama3", tag="latest", model_type=ModelType.TEXT, exact_version = "sha256", family="llama", size="7B"
        )
        params = GenerationParameters.objects.create(temperature=0.0)
        benchmark = BenchmarkConfig.objects.create(
            name="Test MM 2", generation_parameters=params
        )
        valid64 = create_valid_base64_image
        with patch.object(MultimodalPrompt, 'extract_image_dimensions') as mock_extract:
        # Configurar o mock para retornar dimensões válidas
            mock_extract.return_value = (800, 600)
            prompt_mm = MultimodalPrompt.objects.create(
                benchmark_config=benchmark,
                label="img1",
                text="O que tem na imagem?",
                image_base64=valid64, 
                image_size=1024,
                can_be_skipped=True # Permite pular
            )

            # Não deve lançar exceção
            try:
                ConfigurationValidator.validate_models_compatibility([model_text], [prompt_mm])
            except ValidationError:
                pytest.fail("A validação falhou indevidamente em um prompt marcado como 'can_be_skipped'.")