import json
import uuid
from django.core.exceptions import ValidationError
from django.db import models
from .benchmark_config import BenchmarkConfig


class TextPromptQuerySet(models.QuerySet):
    def library(self):
        """Prompts da biblioteca (nunca pertenceram a um benchmark) —
        sempre editáveis/excluíveis, sem restrição (US-1, 006c)."""
        return self.filter(benchmark_config__isnull=True)


class TextPrompt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # 006c: opcional — None = prompt da biblioteca (reutilizável, sempre
    # editável/excluível); preenchido = cópia independente pertencente a um
    # único benchmark (nunca editada via API, mesmo comportamento de antes
    # desta mudança).
    benchmark_config = models.ForeignKey(
        BenchmarkConfig,
        on_delete=models.CASCADE,
        related_name='prompts',
        null=True,
        blank=True,
        help_text="Benchmark ao qual esta cópia pertence. Nulo = prompt da biblioteca."
    )

    # 006c: referência informativa (não vinculante) ao prompt da biblioteca
    # que originou esta cópia. SET_NULL: excluir o prompt de origem na
    # biblioteca nunca é bloqueado — a referência da cópia só fica vazia.
    source_prompt = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='copies',
        help_text="Prompt da biblioteca que originou esta cópia, se houver."
    )

    label = models.CharField(max_length=100)
    text = models.TextField(max_length=5000)
    expected_response = models.TextField(null=True, blank=True, help_text= "Ground-truth opicional para avaliação de qualidade")
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    objects = TextPromptQuerySet.as_manager()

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

    @property
    def is_library_prompt(self) -> bool:
        """006c: True quando este prompt nunca pertenceu a um benchmark
        (está na biblioteca, sempre editável/excluível)."""
        return self.benchmark_config_id is None

    def clone_for_benchmark(self, benchmark: BenchmarkConfig) -> "TextPrompt":
        """
        006c (US-2): cria uma cópia independente do conteúdo deste prompt
        (biblioteca ou outra cópia), pertencente exclusivamente a
        `benchmark`, com `source_prompt` apontando pra este (referência
        informativa — ver Clarifications da spec). Nunca altera `self`.
        """
        base_fields = {
            "benchmark_config": benchmark,
            "source_prompt": self,
            "label": self.label,
            "text": self.text,
            "expected_response": self.expected_response,
            "is_active": self.is_active,
        }
        if hasattr(self, "multimodalprompt"):
            from .multimodal_prompt import MultimodalPrompt
            mp = self.multimodalprompt
            return MultimodalPrompt.objects.create(
                **base_fields,
                image_base64=mp.image_base64,
                image_format=mp.image_format,
                image_size=mp.image_size,
                can_be_skipped=mp.can_be_skipped,
                skip_reason=mp.skip_reason,
            )
        return TextPrompt.objects.create(**base_fields)
