from rest_framework import serializers
from benchmarks.models import Execution


class ExecutionSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source="model.name", read_only=True)
    prompt_label = serializers.CharField(source="prompt.label", read_only=True)
    hardware_profile_name = serializers.CharField(
        source="hardware_profile.name", read_only=True, default=None
    )

    class Meta:
        model = Execution
        fields = [
            "id",
            "benchmark",
            "model",
            "model_name",
            "hardware_profile",
            "hardware_profile_name",
            "prompt",
            "prompt_label",
            "attempt_number",
            "generated_response",
            "response_time",
            "generated_tokens",
            "metrics",
            "created_at",
            "status",
            "error",
            "detailed_log",
            "is_cold_start",
        ]
        read_only_fields = fields