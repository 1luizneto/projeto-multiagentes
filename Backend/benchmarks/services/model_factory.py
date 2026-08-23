from django.utils import timezone
from benchmarks.models import ModelType, SlmModel
from benchmarks.services.ollama_service import OllamaService


class ModelFactory:
    def __init__(self, ollama_service: OllamaService | None = None):
        self.ollama = ollama_service or OllamaService()

    def create_ollama_model(
        self, name_tag: str, catalog: dict | None = None
    ) -> SlmModel:
        if ":" in name_tag:
            name, tag = name_tag.split(":", 1)
        else:
            name, tag = name_tag, "latest"
            name_tag = f"{name}:{tag}"

        try:
            info = self.ollama.get_model_info(name_tag)
            details = info.get("details", {})
            family = details.get("family", "unknown")
            families = details.get("families", [family])
        except Exception:
            details, family, families = {}, "unknown", []

        installed = self.ollama.list_models()
        matched = next(
            (
                m
                for m in installed
                if m.get("name") == name_tag or m.get("model") == name_tag
            ),
            None,
        )

        exact_version = ""
        size_str = details.get("parameter_size", "unknown")
        is_downloaded = False

        if matched:
            is_downloaded = True
            raw_digest = matched.get("digest", "")
            exact_version = (
                raw_digest
                if not raw_digest or raw_digest.startswith("sha256:")
                else f"sha256:{raw_digest}"
            )
            raw_size = matched.get("size", 0)
            if raw_size > 0:
                size_str = (
                    details.get("parameter_size")
                    or f"{raw_size / (1024**3):.2f}GB"
                )

        model_type = self.determine_model_type(families)

        defaults = {
            "exact_version": exact_version,
            "family": family,
            "size": str(size_str),
            "is_downloaded": is_downloaded,
            "downloaded_at": timezone.now() if is_downloaded else None,
            "model_type": model_type,
            "supported_formats": ["gguf"],
        }

        # Metadados do catálogo público (descrição/capabilities/tamanhos),
        # quando fornecidos pela tela ao instalar. Só sobrescreve o que veio —
        # preserva o existente numa re-sincronização sem catálogo.
        if catalog:
            if catalog.get("description") is not None:
                defaults["description"] = catalog["description"]
            if catalog.get("capabilities") is not None:
                defaults["capabilities"] = catalog["capabilities"]
            if catalog.get("sizes") is not None:
                defaults["catalog_sizes"] = catalog["sizes"]

        instance, _ = SlmModel.objects.update_or_create(
            name=name,
            tag=tag,
            defaults=defaults,
        )

        return instance

    @staticmethod
    def determine_model_type(families: list[str]) -> ModelType:
        vision_identifiers = {
            "clip",
            "mllama",
            "vision",
            "llava",
            "bakllava",
            "minicpm-v",
        }
        if any(f.lower() in vision_identifiers for f in families if f):
            return ModelType.MULTIMODAL
        return ModelType.TEXT

    def create_huggingface_model(self, *args, **kwargs):
        raise NotImplementedError("Implementação agendada para release futura.")

    def create_custom_model(self, *args, **kwargs):
        raise NotImplementedError("Implementação agendada para release futura.")