from rest_framework import serializers
from benchmarks.models import SlmModel


class SlmModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = SlmModel
        fields = [
            "id",
            "name",
            "tag",
            "exact_version",
            "family",
            "size",
            "downloaded_at",
            "is_downloaded",
            "model_type",
            "supported_formats",
            "description",
            "capabilities",
            "catalog_sizes",
        ]
        read_only_fields = [
            "id",
            "exact_version",
            "family",
            "size",
            "downloaded_at",
            "is_downloaded",
            "model_type",
            "supported_formats",
            "description",
            "capabilities",
            "catalog_sizes",
        ]