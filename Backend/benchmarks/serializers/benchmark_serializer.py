from django.conf import settings
from django.db import transaction
from rest_framework import serializers

from benchmarks.models import (
    BenchmarkConfig,
    GenerationParameters,
    MultimodalPrompt,
    SlmModel,
    TextPrompt,
)
from hardware_profiles.models import HardwareProfile
from hardware_profiles.serializers import HardwareProfileSerializer
from .generation_parameters_serializer import GenerationParametersSerializer
from .prompt_serializer import PromptSerializer
from .slm_model_serializer import SlmModelSerializer


class BenchmarkSerializer(serializers.ModelSerializer):
    slm_models = serializers.PrimaryKeyRelatedField(
        many=True, queryset=SlmModel.objects.all()
    )
    hardware_profiles = serializers.PrimaryKeyRelatedField(
        many=True, queryset=HardwareProfile.objects.all()
    )
    generation_parameters = GenerationParametersSerializer()
    prompts = PromptSerializer(many=True)

    number_of_executions = serializers.IntegerField(
        min_value=1,
        error_messages={
            "min_value": "O número de execuções deve ser maior ou igual a 1."
        }
    )
    class Meta:
        model = BenchmarkConfig
        fields = [
            "id",
            "name",
            "description",
            "number_of_executions",
            "created_at",
            "updated_at",
            "is_active",
            "status",
            "slm_models",
            "hardware_profiles",
            "generation_parameters",
            "prompts",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "status"]

    def validate_slm_models(self, value):
        if not (1 <= len(value) <= 3):
            raise serializers.ValidationError(
                "O benchmark deve possuir entre 1 e 3 modelos alocados."
            )
        return value

    def validate_hardware_profiles(self, value):
        max_profiles = settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK
        if not (1 <= len(value) <= max_profiles):
            raise serializers.ValidationError(
                f"O benchmark deve possuir entre 1 e {max_profiles} perfis de"
                " hardware associados."
            )
        return value


    def validate_number_of_executions(self, value):
        # 007 (US1/US2, FR-001/FR-002): validado aqui (entrada da API via
        # create/update), não em BenchmarkConfig.clean() — não deve afetar
        # registros antigos nem o import de configuração salva (FR-007/FR-008).
        if value % 2 == 0:
            raise serializers.ValidationError(
                "O número de execuções deve ser ímpar."
            )
        if value < 5:
            raise serializers.ValidationError(
                "O número de execuções deve ser no mínimo 5."
            )
        return value


    def validate_generation_parameters(self, value):
        if isinstance(value, dict) and "temperature" in value:
            temp = value["temperature"]
            if not (0 <= temp <= 2.0):
                raise serializers.ValidationError(
                    "A temperatura deve estar no intervalo [0, 2]."
                )
        return value

    @transaction.atomic
    def create(self, validated_data):
        models_data = validated_data.pop("slm_models")
        hardware_profiles_data = validated_data.pop("hardware_profiles")
        params_data = validated_data.pop("generation_parameters")
        prompts_data = validated_data.pop("prompts")

        gen_params = GenerationParameters.objects.create(**params_data)

        benchmark = BenchmarkConfig.objects.create(
            generation_parameters=gen_params, **validated_data
        )
        benchmark.slm_models.set(models_data)
        benchmark.hardware_profiles.set(hardware_profiles_data)

        # 006c (US2): cada item de `prompts` ou reaproveita um prompt já
        # existente na biblioteca (via `id`) ou cria um prompt novo — que
        # também nasce na biblioteca primeiro (FR-008), unificando os dois
        # caminhos no mesmo mecanismo (clone_for_benchmark). Nenhum dos
        # dois cria a cópia do benchmark diretamente com benchmark_config=
        # benchmark; a cópia sempre vem de clone_for_benchmark.
        for p_data in prompts_data:
            prompt_id = p_data.pop("id", None)
            if prompt_id:
                try:
                    library_prompt = TextPrompt.objects.library().get(id=prompt_id)
                except TextPrompt.DoesNotExist:
                    raise serializers.ValidationError(
                        {"prompts": [f"Prompt '{prompt_id}' não encontrado na biblioteca."]}
                    )
            else:
                prompt_type = p_data.pop("type", "TEXT")
                if prompt_type == "MULTIMODAL":
                    raw_base64 = p_data.pop("image_base64", "")
                    library_prompt = MultimodalPrompt.objects.create(
                        image_base64=raw_base64,
                        image_size=len(raw_base64),
                        **p_data,
                    )
                else:
                    p_data.pop("image_base64", None)
                    p_data.pop("image_format", None)
                    p_data.pop("can_be_skipped", None)
                    library_prompt = TextPrompt.objects.create(**p_data)

            library_prompt.clone_for_benchmark(benchmark)

        return benchmark

    def update(self, instance, validated_data):
        validated_data.pop("slm_models", None)
        validated_data.pop("hardware_profiles", None)
        validated_data.pop("generation_parameters", None)
        validated_data.pop("prompts", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        rep["slm_models"] = SlmModelSerializer(
            instance.slm_models.all(), many=True
        ).data
        rep["hardware_profiles"] = HardwareProfileSerializer(
            instance.hardware_profiles.all(), many=True
        ).data
        return rep