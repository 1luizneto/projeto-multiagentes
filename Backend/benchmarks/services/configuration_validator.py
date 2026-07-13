from typing import Any
from django.conf import settings
from django.core.exceptions import ValidationError

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkConfiguration,
    GenerationParameters,
    ModelType,
    MultimodalPrompt,
    SlmModel,
    TextPrompt,
)
from hardware_profiles.models import HardwareProfile


class ConfigurationValidator:
    @staticmethod
    def validate_3_models_limit(models: list[SlmModel] | Any) -> None:
        count = len(models) if isinstance(models, list) else models.count()
        if count > 3:
            raise ValidationError({
                "slm_models": (
                    "Violacão da US-05: O limite máximo permitido é de 3"
                    f" modelos por benchmark. Tentativa de alocação: {count}."
                )
            })
        if count < 1:
            raise ValidationError({
                "slm_models": (
                    "É obrigatório selecionar ao menos 1 modelo para o benchmark."
                )
            })

    @classmethod
    def validate_selected_models(cls, models: list[SlmModel]) -> None:
        cls.validate_3_models_limit(models)
        for model in models:
            if not model.is_valid_for_benchmark():
                raise ValidationError({
                    "slm_models": (
                        f"O modelo '{model.name}' não está apto para execução"
                        " (versão exata ausente ou download pendente)."
                    )
                })

    @staticmethod
    def validate_hardware_profiles(profiles: list[HardwareProfile] | Any) -> None:
        count = len(profiles) if isinstance(profiles, list) else profiles.count()
        max_profiles = settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK
        if count < 1:
            raise ValidationError({
                "hardware_profiles": (
                    "É obrigatório associar ao menos 1 perfil de hardware ao"
                    " benchmark."
                )
            })
        if count > max_profiles:
            raise ValidationError({
                "hardware_profiles": (
                    f"O benchmark deve possuir entre 1 e {max_profiles} perfis"
                    f" de hardware. Associados: {count}."
                )
            })

    @staticmethod
    def validate_executions_number(number_of_executions: int) -> list[str]:
        warnings = []
        if number_of_executions < 1:
            raise ValidationError({
                "number_of_executions": (
                    "O número de execuções deve ser estritamente maior ou"
                    " igual a 1."
                )
            })
        if number_of_executions < 20:
            warnings.append(
                "Aviso US-07: O número de execuções configurado"
                " (<20) está abaixo do limiar recomendado para significância"
                " estatística."
            )
        return warnings

    @staticmethod
    def validate_parameters(parameters: GenerationParameters) -> None:
        parameters.clean()

    @staticmethod
    def validate_images(prompts: list[TextPrompt]) -> None:
        for prompt in prompts:
            if isinstance(prompt, MultimodalPrompt):
                prompt.clean()

    @staticmethod
    def validate_prompts(prompts: list[TextPrompt]) -> None:
        if not prompts:
            raise ValidationError({
                "prompts": (
                    "O benchmark deve conter pelo menos um prompt cadastrado."
                )
            })
        labels = [p.label for p in prompts]
        if len(labels) != len(set(labels)):
            raise ValidationError({
                "prompts": (
                    "Existem rótulos (labels) duplicados na lista de prompts."
                )
            })

    @staticmethod
    def validate_models_compatibility(
        models: list[SlmModel], prompts: list[TextPrompt]
    ) -> None:
        has_multimodal_prompt = any(
            isinstance(p, MultimodalPrompt) and not p.can_be_skipped
            for p in prompts
        )
        if has_multimodal_prompt:
            for model in models:
                if model.model_type == ModelType.TEXT:
                    raise ValidationError({
                        "compatibility": (
                            "Violacão da US-06b: O modelo puramente textual"
                            f" '{model.name}' foi alocado em um benchmark com"
                            " prompts multimodais marcados como obrigatórios"
                            " (não puláveis)."
                        )
                    })

    @staticmethod
    def validate_file_integrity(snapshot: BenchmarkConfiguration) -> None:
        if not snapshot.validate_integrity():
            raise ValidationError({
                "snapshot": (
                    "Falha na verificação de redundância cíclica: O Checksum"
                    " SHA-256 do arquivo de configuração não corresponde ao"
                    " conteúdo estruturado."
                )
            })

    @classmethod
    def validate_full_benchmark(
        cls, benchmark: BenchmarkConfig
    ) -> dict[str, Any]:
        warnings: list[str] = []

        models = list(benchmark.slm_models.all())
        prompts = list(benchmark.prompts.all())

        cls.validate_selected_models(models)
        cls.validate_hardware_profiles(list(benchmark.hardware_profiles.all()))
        cls.validate_prompts(prompts)
        cls.validate_images(prompts)
        cls.validate_parameters(benchmark.generation_parameters)
        cls.validate_models_compatibility(models, prompts)

        exec_warnings = cls.validate_executions_number(
            benchmark.number_of_executions
        )
        warnings.extend(exec_warnings)

        if benchmark.snapshot:
            cls.validate_file_integrity(benchmark.snapshot)

        return {
            "is_valid": True,
            "benchmark_id": str(benchmark.id),
            "warnings": warnings,
        }