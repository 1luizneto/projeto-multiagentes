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

        for p_data in prompts_data:
            prompt_type = p_data.pop("type", "TEXT")
            if prompt_type == "MULTIMODAL":
                raw_base64 = p_data.pop("image_base64", "")
                MultimodalPrompt.objects.create(
                    benchmark_config=benchmark,
                    image_base64=raw_base64,
                    image_size=len(raw_base64),
                    **p_data,
                )
            else:
                p_data.pop("image_base64", None)
                p_data.pop("image_format", None)
                p_data.pop("can_be_skipped", None)
                TextPrompt.objects.create(benchmark_config=benchmark, **p_data)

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