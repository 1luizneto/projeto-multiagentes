from typing import Any, Optional
from rest_framework import serializers
from benchmarks.models import Execution


class ExecutionListSerializer(serializers.ListSerializer):
    """
    Otimiza a serialização de listas de execuções, pré-carregando
    as amostras de ResourceUsageSample (peak_ram_mb) em uma única
    query para evitar N+1 queries.
    """

    def to_representation(self, data: Any):
        items = list(data) if not isinstance(data, list) else data
        exec_ids = [str(item.id) for item in items if hasattr(item, "id")]

        cache: dict[str, Optional[float]] = {}
        if exec_ids:
            from ollama_metrics.models import ResourceUsageSample

            samples = (
                ResourceUsageSample.objects.filter(execution_id__in=exec_ids)
                .values("execution_id", "peak_ram_mb")
            )
            for s in samples:
                eid = s["execution_id"]
                val = s["peak_ram_mb"]
                if eid not in cache or (cache[eid] is None and val is not None):
                    cache[eid] = val

        self.child._peak_ram_cache = cache
        return super().to_representation(items)


class ExecutionSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source="model.name", read_only=True)
    prompt_label = serializers.CharField(source="prompt.label", read_only=True)
    hardware_profile_name = serializers.CharField(
        source="hardware_profile.name", read_only=True, default=None
    )
    peak_ram_mb = serializers.SerializerMethodField()

    class Meta:
        model = Execution
        list_serializer_class = ExecutionListSerializer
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
            "peak_ram_mb",
            "created_at",
            "status",
            "error",
            "detailed_log",
            "is_cold_start",
        ]
        read_only_fields = fields

    def get_peak_ram_mb(self, obj: Execution) -> Optional[float]:
        cache = getattr(self, "_peak_ram_cache", None)
        if cache is not None and str(obj.id) in cache:
            return cache[str(obj.id)]

        from ollama_metrics.models import ResourceUsageSample

        sample = (
            ResourceUsageSample.objects.filter(execution_id=str(obj.id))
            .filter(peak_ram_mb__isnull=False)
            .first()
        )
        val = sample.peak_ram_mb if sample else None
        if cache is not None:
            cache[str(obj.id)] = val
        return val