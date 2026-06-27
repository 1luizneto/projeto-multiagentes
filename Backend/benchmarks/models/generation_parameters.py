import uuid
from django.core.exceptions import ValidationError
from django.db import models


class GenerationParameters(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    temperature = models.FloatField(default=0.0)
    seed = models.IntegerField(null=True, blank=True)
    num_predict = models.IntegerField(null=True, blank=True)
    num_ctx = models.IntegerField(default=2048)
    repeat_penalty = models.FloatField(default=1.1)
    top_k = models.IntegerField(default=40)
    top_p = models.FloatField(default=0.9)
    fixed_for_all = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Parâmetro de Geração"
        verbose_name_plural = "Parâmetros de Geração"

    def clean(self):
        super().clean()
        errors = {}
        if not (0.0 <= self.temperature <= 2.0):
            errors["temperature"] = (
                "A temperatura deve estar no intervalo [0, 2]."
            )
        if self.seed is not None and self.seed < 0:
            errors["seed"] = "A semente (seed) deve ser maior ou igual a 0."
        if self.num_predict is not None and self.num_predict < 0:
            errors["num_predict"] = (
                "O num_predict deve ser maior ou igual a 0."
            )
        if self.num_ctx < 0:
            errors["num_ctx"] = "O num_ctx deve ser maior ou igual a 0."
        if not (0.0 <= self.top_p <= 1.0):
            errors["top_p"] = "O top_p deve estar no intervalo [0, 1]."
        if self.top_k < 0:
            errors["top_k"] = "O top_k deve ser maior ou igual a 0."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.validate_parameters()
        super().save(*args, **kwargs)

    def validate_parameters(self):
        self.full_clean()

    def apply_to_all_models(self) -> dict:
        return self.get_ollama_payload()

    def get_ollama_payload(self) -> dict:
        payload = {
            "temperature": self.temperature,
            "num_ctx": self.num_ctx,
            "repeat_penalty": self.repeat_penalty,
            "top_k": self.top_k,
            "top_p": self.top_p,
        }
        if self.seed is not None:
            payload["seed"] = self.seed
        if self.num_predict is not None:
            payload["num_predict"] = self.num_predict
        return payload

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "temperature": self.temperature,
            "seed": self.seed,
            "num_predict": self.num_predict,
            "num_ctx": self.num_ctx,
            "repeat_penalty": self.repeat_penalty,
            "top_k": self.top_k,
            "top_p": self.top_p,
            "fixed_for_all": self.fixed_for_all,
        }

    @classmethod
    def create_default_values(cls):
        return cls(
            temperature=0.0,
            num_ctx=2048,
            repeat_penalty=1.1,
            top_k=40,
            top_p=0.9,
            fixed_for_all=True,
        )

    def __str__(self):
        return f"Parameters({self.id}) - Temp: {self.temperature}"