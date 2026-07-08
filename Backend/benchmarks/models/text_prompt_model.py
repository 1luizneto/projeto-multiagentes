import json
import uuid
from django.core.exceptions import ValidationError
from django.db import models
from .benchmark_config import BenchmarkConfig


class TextPrompt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    benchmark_config = models.ForeignKey(
        BenchmarkConfig,
        on_delete=models.CASCADE,
        related_name='prompts',
        help_text="Benchmark configuration this prompt belongs to"
    )

    label = models.CharField(max_length=100)
    text = models.TextField(max_length=5000)
    expected_response = models.TextField(null=True, blank=True, help_text= "Ground-truth opicional para avaliação de qualidade")
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

   

    class Meta:
        verbose_name = "Prompt Textual"
        verbose_name_plural = "Prompts Textuais"
        unique_together = ['label', 'benchmark_config']
        indexes = [
            models.Index(fields=['benchmark_config', 'is_active']),
            models.Index(fields=['created_at']),
        ]

    def clean(self):
        super().clean()
        if not self.text or not self.text.strip():
            raise ValidationError({
                "text": "O conteúdo do prompt não pode estar vazio."
            })
        
        if len(self.text) > 5000:
            raise ValidationError({
                "text": (
                    "O prompt excede o limite máximo de 5000 caracteres."
                )
            })
        
        if not self.benchmark_config_id:
            raise ValidationError({
                "benchmark_config": "A benchmark configuration is required."
            })

    def save(self, *args, **kwargs):
        self.validate_content()
        super().save(*args, **kwargs)

    def validate_content(self):
        self.full_clean()

    def get_context(self) -> str:
        return self.text

    def to_json(self) -> str:
        return json.dumps(
            {
                "id": str(self.id),
                "label": self.label,
                "text": self.text,
                "expected_response": self.expected_response,
                "is_active": self.is_active,
            },
            ensure_ascii=False,
        )

    def __str__(self):
        return self.label
    
    def is_multimodal(self) -> bool:
        return False