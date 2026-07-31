from rest_framework import serializers

from .models import OllamaMetric, ResourceUsageSample


class OllamaMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = OllamaMetric
        fields = [
            "id",
            "execution_log",
            "execution_id",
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
            "generated_response_text",
            "model_disk_size_bytes",
            "created_at",
        ]
        # essa API só expõe o que o services.py já calculou e salvou;
        # a coleta em si não acontece via POST direto do cliente.
        read_only_fields = fields


class ResourceUsageSampleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourceUsageSample
        fields = [
            "id",
            "execution_id",
            "model_name",
            "repetition_number",
            "peak_ram_mb",
            "avg_cpu_percent",
            "sample_count",
            "sampling_interval_ms",
            "sampling_method",
            "created_at"
            "avg_cpu_freq_mhz",
            "min_cpu_freq_mhz",
            "avg_temperature_celsius",
            "max_temperature_celsius",
            "throttling_suspected",
            "throttling_reason",
        ]
        read_only_fields = fields