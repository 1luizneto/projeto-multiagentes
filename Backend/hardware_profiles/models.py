import re

from django.core.exceptions import ValidationError
from django.db import models


def validate_profile_name(value):
    pattern = r"^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]$"
    if not re.match(pattern, value):
        raise ValidationError(
            "Nome deve conter apenas letras minúsculas, números e hífens."
        )


class HardwareProfile(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        validators=[validate_profile_name],
    )
    vcpus = models.PositiveIntegerField()
    ram_mb = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def ram_display(self):
        if self.ram_mb >= 1024 and self.ram_mb % 1024 == 0:
            return f"{self.ram_mb // 1024} GB"
        return f"{self.ram_mb} MB"

    def clean(self):
        if self.vcpus is not None and self.vcpus < 1:
            raise ValidationError(
                {"vcpus": "vCPUs deve ser um inteiro positivo (mínimo 1)."}
            )
        if self.ram_mb is not None and self.ram_mb < 1:
            raise ValidationError(
                {"ram_mb": "RAM deve ser um valor positivo (mínimo 1 MB)."}
            )
