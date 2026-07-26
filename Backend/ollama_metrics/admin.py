from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import OllamaMetric, ResourceUsageSample


@admin.register(OllamaMetric)
class OllamaMetricAdmin(admin.ModelAdmin):
    list_display = (
        "model_name",
        "repetition_number",
        "tokens_per_second",
        "ttft_ms",
        "has_missing_fields",
        "model_disk_size_bytes",
        "created_at",
    )
    list_filter = ("model_name", "has_missing_fields")
    search_fields = ("model_name",)
    readonly_fields = [f.name for f in OllamaMetric._meta.fields]


@admin.register(ResourceUsageSample)
class ResourceUsageSampleAdmin(admin.ModelAdmin):
    list_display = (
        "model_name",
        "execution_id",
        "repetition_number",
        "peak_ram_mb",
        "avg_cpu_percent",
        "sampling_method",
        "sample_count",
        "min_cpu_freq_mhz",          # NOVO
        "max_temperature_celsius",   # NOVO
        "throttling_suspected",  
        "created_at",
    )
    list_filter = ("model_name", "sampling_method")
    search_fields = ("model_name", "execution_id")
    readonly_fields = [f.name for f in ResourceUsageSample._meta.fields]