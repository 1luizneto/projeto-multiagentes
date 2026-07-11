from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import OllamaMetric


@admin.register(OllamaMetric)
class OllamaMetricAdmin(admin.ModelAdmin):
    list_display = (
        "model_name",
        "repetition_number",
        "tokens_per_second",
        "ttft_ms",
        "has_missing_fields",
        "created_at",
    )
    list_filter = ("model_name", "has_missing_fields")
    search_fields = ("model_name",)
    readonly_fields = [f.name for f in OllamaMetric._meta.fields]