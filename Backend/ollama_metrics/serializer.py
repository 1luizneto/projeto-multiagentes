from rest_framework import serializers

from .models import OllamaMetric

class OllamaMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = OllamaMetric
        fields = [
            "id",
            "execution_log",
            "model_name",
            "repetition_number",
            "total_duration_ns",
            "load_duration_ns",
            "prompt_eval_count",
            "eval_count",
            "eval_duration_ns",
            "tokens_per_second",
            "ttft_ms",
            "has_missing_fields",
            "created_at",
        ]

        read_only_fields = fields