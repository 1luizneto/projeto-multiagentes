import uuid
from django.core.exceptions import ValidationError
from django.db import models


class ModelType(models.TextChoices):
    TEXT = "TEXT", "Textual"
    MULTIMODAL = "MULTIMODAL", "Multimodal"
    VISION_LANGUAGE = "VISION_LANGUAGE", "Vision Language"


class SlmModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    tag = models.CharField(max_length=50, default="latest")
    exact_version = models.CharField(
        max_length=128, help_text="Hash SHA256 ou versão semântica exata"
    )
    family = models.CharField(max_length=100)
    size = models.CharField(
        max_length=64, help_text="Ex: 7B, 3.8GB ou valor bruto em bytes"
    )
    downloaded_at = models.DateTimeField(null=True, blank=True)
    is_downloaded = models.BooleanField(default=False)
    model_type = models.CharField(
        max_length=20, choices=ModelType.choices, default=ModelType.TEXT
    )
    supported_formats = models.JSONField(default=list, blank =True)
    # Metadados do catálogo público (ollama.com), persistidos ao instalar para
    # exibir no card de modelos instalados (descrição, capabilities e os
    # tamanhos disponíveis da família, ex.: ["1b", "3b"]).
    description = models.TextField(blank=True, default="")
    capabilities = models.JSONField(default=list, blank=True)
    catalog_sizes = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "Modelo SLM"
        verbose_name_plural = "Modelos SLM"
        unique_together = ("name", "tag")

    def clean(self):
        super().clean()
        if not self.name or ":" in self.name:
            raise ValidationError({
                "name": (
                    "O nome deve seguir o padrão Ollama sem a tag (ex:"
                    " 'llama3')."
                )
            })
        if not self.tag:
            raise ValidationError({"tag": "A tag não pode ser vazia."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def get_exact_version(self) -> str:
        """Identificador de reprodutibilidade (RNF-02) — usado em export,
        comparação de benchmarks e snapshots de configuração. NÃO deve ser
        usado como o `model` literal enviado ao Ollama em generate/chat: o
        Ollama aceita "nome@sha256:hash" pra localizar/carregar o modelo,
        mas rejeita esse formato nas chamadas reais de inferência com 400
        "invalid model name" — pra isso, ver get_ollama_reference()."""
        # Sem exact_version (modelo ainda não sincronizado/baixado): cai no
        # formato de tag normal (ex: "gemma3:1b").
        if not self.exact_version:
            return f"{self.name}:{self.tag}"

        # Com exact_version (hash SHA256 do Ollama): referência por digest
        # usa "@", não ":" — "gemma3:8648f39d..." não existe como tag e o
        # Ollama responde 404 ("model not found") se você tentar carregar
        # assim. O formato correto é "gemma3@sha256:8648f39d...". Normaliza
        # o prefixo "sha256:" aqui pra não depender de quem populou o campo
        # já ter incluído.
        digest = self.exact_version
        if not digest.startswith("sha256:"):
            digest = f"sha256:{digest}"
        return f"{self.name}@{digest}"

    def get_ollama_reference(self) -> str:
        """Referência que o Ollama de fato aceita nas chamadas reais de
        generate/chat — sempre "nome:tag". Ao contrário de
        get_exact_version() (usado só como metadado de reprodutibilidade),
        esta é a que deve ser passada como o parâmetro `model` da API."""
        return f"{self.name}:{self.tag}"

    def is_valid_for_benchmark(self) -> bool:
        return bool(self.is_downloaded and self.exact_version)

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "tag": self.tag,
            "exact_version": self.exact_version,
            "family": self.family,
            "size": self.size,
            "is_downloaded": self.is_downloaded,
            "model_type": self.model_type,
            "supported_formats": self.supported_formats,
        }

    @classmethod
    def list_available_models(cls):
        raise NotImplementedError(
            "Method coupled to the service layer (Phase 3)."
        )

    def pull_model(self):
        raise NotImplementedError(
            "Method coupled to the service layer (Phase 3)."
        )

    def check_download_status(self):
        raise NotImplementedError(
            "Method coupled to the service layer (Phase 3)."
        )

    def __str__(self):
        return f"{self.name}:{self.tag}"