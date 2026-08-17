from rest_framework import serializers
from benchmarks.models import ImageFormat, MultimodalPrompt, TextPrompt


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

    def create(self, validated_data):
        # 006c (US1): cria diretamente na biblioteca — validated_data nunca
        # inclui benchmark_config aqui (não é um campo do serializer), então
        # o TextPrompt/MultimodalPrompt criado nasce com benchmark_config=
        # None automaticamente. Mesma lógica de TEXT/MULTIMODAL já usada em
        # BenchmarkSerializer.create()/ConfigurationImporter.
        prompt_type = validated_data.pop("type", "TEXT")
        image_base64 = validated_data.pop("image_base64", "")
        image_format = validated_data.pop("image_format", ImageFormat.PNG)
        can_be_skipped = validated_data.pop("can_be_skipped", False)

        if prompt_type == "MULTIMODAL":
            return MultimodalPrompt.objects.create(
                image_base64=image_base64,
                image_format=image_format,
                image_size=len(image_base64),
                can_be_skipped=can_be_skipped,
                **validated_data,
            )
        return TextPrompt.objects.create(**validated_data)

    def update(self, instance, validated_data):
        # 006c (US1): edição de prompt da biblioteca — sempre permitida,
        # sem nenhuma checagem de uso. Campos multimodais (write_only,
        # não existem em TextPrompt puro) são aplicados na sub-instância
        # `multimodalprompt` quando existir, mesmo padrão de hasattr já
        # usado em to_representation()/BenchmarkSerializer.create().
        validated_data.pop("type", None)
        image_base64 = validated_data.pop("image_base64", None)
        image_format = validated_data.pop("image_format", None)
        can_be_skipped = validated_data.pop("can_be_skipped", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if hasattr(instance, "multimodalprompt"):
            mp = instance.multimodalprompt
            if image_base64 is not None:
                mp.image_base64 = image_base64
                mp.image_size = len(image_base64)
            if image_format is not None:
                mp.image_format = image_format
            if can_be_skipped is not None:
                mp.can_be_skipped = can_be_skipped
            mp.save()

        return instance