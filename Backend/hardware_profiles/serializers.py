import re

from rest_framework import serializers

from .models import HardwareProfile


class HostHardwareSerializer(serializers.Serializer):
    vcpus = serializers.IntegerField(read_only=True)
    ram_total_mb = serializers.IntegerField(read_only=True)
    ram_reserve_mb = serializers.IntegerField(read_only=True)
    ram_usable_mb = serializers.IntegerField(read_only=True)


class HardwareProfileSerializer(serializers.ModelSerializer):
    ram_value = serializers.IntegerField(write_only=True)
    ram_unit = serializers.ChoiceField(choices=["MB", "GB"], write_only=True)
    ram_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = HardwareProfile
        fields = ["id", "name", "vcpus", "ram_value", "ram_unit", "ram_display", "created_at"]
        read_only_fields = ["id", "ram_display", "created_at"]
        extra_kwargs = {"name": {"validators": []}}

    def get_ram_display(self, obj) -> str:
        return obj.ram_display

    def validate_name(self, value):
        pattern = r"^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]$"
        if not re.match(pattern, value):
            raise serializers.ValidationError(
                "Nome deve conter apenas letras minúsculas, números e hífens."
            )
        qs = HardwareProfile.objects.filter(name=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe um perfil com este nome.")
        return value

    def validate_vcpus(self, value):
        if value < 1:
            raise serializers.ValidationError(
                "vCPUs deve ser um inteiro positivo (mínimo 1)."
            )
        return value

    def validate_ram_value(self, value):
        if value < 1:
            raise serializers.ValidationError(
                "RAM deve ser um valor positivo (mínimo 1)."
            )
        return value

    def validate(self, attrs):
        has_value = "ram_value" in attrs
        has_unit = "ram_unit" in attrs
        if has_value != has_unit:
            raise serializers.ValidationError(
                {"ram_value": "ram_value e ram_unit devem ser enviados juntos."}
            )
        return attrs

    def create(self, validated_data):
        ram_value = validated_data.pop("ram_value")
        ram_unit = validated_data.pop("ram_unit")
        ram_mb = ram_value * 1024 if ram_unit == "GB" else ram_value
        return HardwareProfile.objects.create(ram_mb=ram_mb, **validated_data)

    def update(self, instance, validated_data):
        ram_value = validated_data.pop("ram_value", None)
        ram_unit = validated_data.pop("ram_unit", None)
        if ram_value is not None and ram_unit is not None:
            validated_data["ram_mb"] = ram_value * 1024 if ram_unit == "GB" else ram_value
        return super().update(instance, validated_data)
