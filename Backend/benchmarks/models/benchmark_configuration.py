import hashlib
import json
import uuid
import yaml
from django.core.exceptions import ValidationError
from django.db import models


class FileFormat(models.TextChoices):
    JSON = "JSON", "JSON"
    YAML = "YAML", "YAML"


class BenchmarkConfiguration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    identifier = models.CharField(max_length=100, unique=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    full_config = models.JSONField()
    file_format = models.CharField(
        max_length=10, choices=FileFormat.choices, default=FileFormat.JSON
    )
    checksum = models.CharField(max_length=64, editable=False)
    description = models.TextField(null=True, blank=True)
    version = models.CharField(max_length=32, default="1.0.0")

    class Meta:
        verbose_name = "Configuração de Benchmark (Snapshot)"
        verbose_name_plural = "Configurações de Benchmark"

    def clean(self):
        super().clean()
        if not self.full_config:
            raise ValidationError({
                "full_config": "O dicionário de configuração não pode estar vazio."
            })

    def save(self, *args, **kwargs):
        # Travamento de mutabilidade (Padrão Value Object)
        if self.pk and BenchmarkConfiguration.objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Violacão de Value Object: Snapshots de configuração são imutáveis"
                " após a persistência."
            )

        if not self.checksum:
            self.checksum = self.generate_checksum()

        self.full_clean()
        super().save(*args, **kwargs)

    def generate_checksum(self) -> str:
        canonical_dump = json.dumps(
            self.full_config, sort_keys=True, ensure_ascii=False
        )
        return hashlib.sha256(canonical_dump.encode("utf-8")).hexdigest()

    def validate_integrity(self) -> bool:
        return self.checksum == self.generate_checksum()

    def export_json(self) -> str:
        return json.dumps(self.full_config, indent=2, ensure_ascii=False)

    def export_yaml(self) -> str:
        return yaml.dump(
            self.full_config, allow_unicode=True, sort_keys=False
        )

    @classmethod
    def import_json(cls, json_string: str) -> dict:
        return json.loads(json_string)

    @classmethod
    def import_yaml(cls, yaml_string: str) -> dict:
        return yaml.safe_load(yaml_string)

    def compare_configurations(
        self, other: "BenchmarkConfiguration"
    ) -> dict:
        self_keys = set(self.full_config.keys())
        other_keys = set(other.full_config.keys())
        return {
            "is_identical": self.checksum == other.checksum,
            "symmetric_diff_keys": list(self_keys ^ other_keys),
        }

    def verify_version(self, target_version: str) -> bool:
        return self.version == target_version

    def __str__(self):
        return f"Snapshot {self.identifier} [{self.checksum[:8]}]"