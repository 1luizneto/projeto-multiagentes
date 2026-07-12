import base64
import io
from django.core.exceptions import ValidationError
from django.db import models
from PIL import Image

from .slm_model import ModelType, SlmModel
from .text_prompt_model import TextPrompt


class ImageFormat(models.TextChoices):
    PNG = "PNG", "PNG"
    JPG = "JPG", "JPG"
    JPEG = "JPEG", "JPEG"
    GIF = "GIF", "GIF"
    WEBP = "WEBP", "WebP"


class MultimodalPrompt(TextPrompt):
    image_base64 = models.TextField()
    image_format = models.CharField(
        max_length=10, choices=ImageFormat.choices, default=ImageFormat.PNG
    )
    image_size = models.IntegerField(help_text="Tamanho em bytes")
    can_be_skipped = models.BooleanField(default=False)
    skip_reason = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        verbose_name = "Prompt Multimodal"
        verbose_name_plural = "Prompts Multimodais"

    def clean(self):
        super().clean()
        self.validate_image_format()
        self.validate_image_size()

        try:
            width, height = self.extract_image_dimensions()
            if width > 4096 or height > 4096:
                raise ValidationError({
                    "image_base64": (
                        f"As dimensões ({width}x{height}px) excedem o teto de"
                        " 4096x4096px."
                    )
                })
        except Exception as e:
            if isinstance(e, ValidationError):
                raise e
            raise ValidationError({
                "image_base64": (
                    "A string fornecida não é um Base64 de imagem decodificável."
                )
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def encode_image_base64(self, raw_bytes: bytes) -> str:
        encoded = base64.b64encode(raw_bytes).decode("utf-8")
        self.image_base64 = encoded
        self.image_size = len(raw_bytes)
        return encoded

    def validate_image_format(self):
        if self.image_format not in ImageFormat.values:
            raise ValidationError({
                "image_format": "Formato de arquivo de imagem não suportado."
            })

    def validate_image_size(self):
        limit_10mb = 10 * 1024 * 1024  # 10485760 bytes
        if self.image_size is not None and self.image_size > limit_10mb:
            raise ValidationError({
                "image_size": "O arquivo excede o limite estrito de 10MB."
            })

    def extract_image_dimensions(self) -> tuple[int, int]:
        decoded_bytes = base64.b64decode(self.image_base64)
        with Image.open(io.BytesIO(decoded_bytes)) as img:
            return img.size

    def get_ollama_payload(self) -> dict:
        return {"prompt": self.text, "images": [self.image_base64]}

    def check_model_compatibility(self, model: SlmModel) -> bool:
        return model.model_type in [
            ModelType.MULTIMODAL,
            ModelType.VISION_LANGUAGE,
        ]

    def __str__(self):
        return f"[Multimodal] {self.label}"