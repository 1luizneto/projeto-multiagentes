from django.contrib import admin

from .models import HardwareProfile


@admin.register(HardwareProfile)
class HardwareProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "vcpus", "ram_display", "created_at")
    search_fields = ("name",)
    ordering = ("name",)
