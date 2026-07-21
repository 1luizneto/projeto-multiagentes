from rest_framework import serializers
from benchmarks.models import ImageFormat, TextPrompt


class PromptSerializer(serializers.ModelSerializer):
    type = serializers.ChoiceField(
        choices=["TEXT", "MULTIMODAL"], write_only=True, default="TEXT"
    )
    image_base64 = serializers.CharField(
        required=False, allow_blank=True, write_only=True
    )
    image_format = serializers.ChoiceField(
        choices=ImageFormat.choices,
        required=False,
        default=ImageFormat.PNG,
        write_only=True,
    )
    can_be_skipped = serializers.BooleanField(
        required=False, default=False, write_only=True
    )

    class Meta:
        model = TextPrompt
        fields = [
            "id",
            "label",
            "text",
            "expected_response",
            "is_active",
            "type",
            "image_base64",
            "image_format",
            "can_be_skipped",
        ]
        read_only_fields = ["id"]

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        if hasattr(instance, "multimodalprompt"):
            mp = instance.multimodalprompt
            rep["type"] = "MULTIMODAL"
            rep["image_base64"] = mp.image_base64
            rep["image_format"] = mp.image_format
            rep["can_be_skipped"] = mp.can_be_skipped
        else:
            rep["type"] = "TEXT"
        return rep