from rest_framework import serializers
from benchmarks.models import GenerationParameters


class GenerationParametersSerializer(serializers.ModelSerializer):
    class Meta:
        model = GenerationParameters
        fields = [
            "id",
            "temperature",
            "seed",
            "num_predict",
            "num_ctx",
            "repeat_penalty",
            "top_k",
            "top_p",
            "fixed_for_all",
        ]
        read_only_fields = ["id"]