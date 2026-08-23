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

        # Metadados do modelo via `show` — autoritativo por modelo e disponível
        # logo após o pull. (info só existe dentro do try; capabilities lidas
        # aqui para evitar NameError se o show falhar.)
        try:
            info = self.ollama.get_model_info(name_tag)
            details = info.get("details", {}) or {}
            family = details.get("family", "unknown")
            families = details.get("families", [family])
            raw_caps = info.get("capabilities") or []
        except Exception:
            details, family, families, raw_caps = {}, "unknown", [], []

        # Capabilities REAIS da variante instalada (fonte da verdade por
        # tamanho). "completion" é a base textual — removida por não ser badge.
        real_caps = [c for c in raw_caps if c and c.lower() != "completion"]

        # is_downloaded é AUTORITATIVO via `show` (verify_model): logo após um
        # pull fresco o `list_models` pode ainda não ter indexado o modelo — o
        # código antigo, baseado no list, gravava is_downloaded=False e o modelo
        # "sumia" dos instalados até reinstalar. O show reflete o manifesto na
        # hora, então é a fonte confiável de presença.
        try:
            is_downloaded = self.ollama.verify_model(name_tag)
        except Exception:
            is_downloaded = False

        # Digest/size (reprodutibilidade) — best-effort do list_models, que pode
        # estar defasado logo após o pull; se faltar agora, um sync_models
        # posterior completa. Não define is_downloaded.
        exact_version = ""
        size_str = details.get("parameter_size", "unknown")
        try:
            matched = next(
                (
                    m
                    for m in self.ollama.list_models()
                    if m.get("name") == name_tag or m.get("model") == name_tag
                ),
                None,
            )
        except Exception:
            matched = None
        if matched:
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

        model_type = self.determine_model_type(families, real_caps)

        defaults = {
            "exact_version": exact_version,
            "family": family,
            "size": str(size_str),
            "is_downloaded": is_downloaded,
            "downloaded_at": timezone.now() if is_downloaded else None,
            "model_type": model_type,
            "supported_formats": ["gguf"],
            # Por variante (não a flag de família do catálogo).
            "capabilities": real_caps,
        }

        # Do catálogo público, persistimos só o que é informativo de família:
        # descrição e a lista de tamanhos disponíveis. As capabilities vêm do
        # Ollama (acima), para não enganar a UX com "vision" numa variante
        # text-only.
        if catalog:
            if catalog.get("description") is not None:
                defaults["description"] = catalog["description"]
            if catalog.get("sizes") is not None:
                defaults["catalog_sizes"] = catalog["sizes"]

        instance, _ = SlmModel.objects.update_or_create(
            name=name,
            tag=tag,
            defaults=defaults,
        )

        return instance

    @staticmethod
    def determine_model_type(
        families: list[str], capabilities: list[str] | None = None
    ) -> ModelType:
        # Fonte primária: capabilities reais da variante (Ollama).
        caps = {c.lower() for c in (capabilities or []) if c}
        if caps & {"vision", "image"}:
            return ModelType.MULTIMODAL
        # Fallback: identificadores de visão nas famílias do modelo.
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