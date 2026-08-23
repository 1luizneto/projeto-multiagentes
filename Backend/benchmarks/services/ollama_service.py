import logging
from typing import Any, Generator
import ollama
from ollama import Client, ResponseError

logger = logging.getLogger(__name__)


def _as_plain_dict(response: Any) -> dict[str, Any]:
    """Normaliza a resposta do client `ollama` (Pydantic `GenerateResponse`/
    `ChatResponse` numa chamada real) para um dict plano — necessário porque
    esses objetos suportam `.get()` (parecem dict), mas não são
    JSON-serializáveis diretamente (`OllamaMetric.raw_response`, US-14,
    quebra com "Object of type GenerateResponse is not JSON serializable"
    numa chamada real; mocks em teste já retornam dict puro e passam por
    aqui sem alteração)."""
    if hasattr(response, "model_dump"):
        return response.model_dump()
    return response


class OllamaService:
    def __init__(self, host: str | None = None, timeout: float | None = None):
        self.client = Client(host=host, timeout=timeout) if host else ollama

    def test_connection(self) -> bool:
        try:
            self.client.list()
            return True
        except Exception as e:
            logger.error(f"Falha na conexão com daemon do Ollama: {e}")
            return False

    def list_models(self) -> list[dict[str, Any]]:
        try:
            response = self.client.list()
            return response.get("models", [])
        except Exception as e:
            logger.error(f"Erro ao listar modelos locais do Ollama: {e}")
            raise

    def get_model_info(self, model_name: str) -> dict[str, Any]:
        try:
            return self.client.show(model_name)
        except ResponseError as e:
            logger.error(f"Modelo {model_name} não encontrado no daemon: {e}")
            raise

    def pull_model(
        self, model_name: str
    ) -> Generator[dict[str, Any], None, None]:
        """Gera um fluxo contínuo (stream) do progresso de download. Cada
        chunk é normalizado para dict puro (o client devolve objetos Pydantic
        `ProgressResponse`, que não são JSON-serializáveis diretamente)."""
        try:
            stream = self.client.pull(model_name, stream=True)
            for chunk in stream:
                yield _as_plain_dict(chunk)
        except Exception as e:
            logger.error(f"Erro durante o pull do modelo {model_name}: {e}")
            raise

    def verify_model(self, model_name: str) -> bool:
        try:
            self.client.show(model_name)
            return True
        except ResponseError:
            return False

    def generate_response(
        self,
        model_name: str,
        prompt: str,
        options: dict[str, Any] | None = None,
        keep_alive: float | str | None = None,
    ) -> dict[str, Any]:
        response = self.client.generate(
            model=model_name,
            prompt=prompt,
            options=options or {},
            stream=False,
            keep_alive=keep_alive,
        )
        return _as_plain_dict(response)

    def multimodal_chat(
        self,
        model_name: str,
        prompt: str,
        images_base64: list[str],
        options: dict[str, Any] | None = None,
        keep_alive: float | str | None = None,
    ) -> dict[str, Any]:
        message = {
            "role": "user",
            "content": prompt,
            "images": images_base64,
        }
        response = self.client.chat(
            model=model_name,
            messages=[message],
            options=options or {},
            stream=False,
            keep_alive=keep_alive,
        )
        return _as_plain_dict(response)

    def unload_model(self, model_name: str) -> None:
        """US-13b (FR-004a): descarrega um modelo da memória sem rodar
        inferência (chamada de `generate` sem `prompt`, com `keep_alive=0`
        — mecanismo documentado do Ollama). Best-effort: uma falha aqui não
        deve propagar e derrubar o processamento da célula seguinte (spec.md
        FR-004a — o risco residual de os dois modelos ficarem brevemente
        residentes ao mesmo tempo, nesse cenário específico de falha, é
        aceito; ver Assumptions)."""
        try:
            self.client.generate(model=model_name, keep_alive=0)
        except Exception as e:
            logger.warning(
                f"Falha ao descarregar o modelo '{model_name}' da memória"
                f" (best-effort, seguindo mesmo assim): {e}"
            )

    def get_installed_models(self) -> list[str]:
        models = self.list_models()
        return [m.get("name", "") for m in models if m.get("name")]

    def delete_model(self, model_name: str) -> None:
        """Remove o blob do modelo do volume (`ollama rm`)."""
        self.client.delete(model_name)