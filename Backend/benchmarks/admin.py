from django.contrib import admin
from .models import BenchmarkConfig, TextPrompt
# Register your models here.

admin.site.register(BenchmarkConfig)
admin.site.register(TextPrompt)


