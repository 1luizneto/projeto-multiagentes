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
        return (
            f"{self.name}:{self.exact_version if self.exact_version else self.tag}"
        )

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