import logging

from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import HardwareProfile
from .serializers import HardwareProfileSerializer, HostHardwareSerializer
from .services import HardwareDetectionError, get_host_hardware

logger = logging.getLogger("hardware_profiles")


class HardwareProfileListCreateView(generics.ListCreateAPIView):
    queryset = HardwareProfile.objects.all()
    serializer_class = HardwareProfileSerializer

    def perform_create(self, serializer):
        profile_name = self.request.data.get("name", "")

        try:
            host = get_host_hardware()
        except HardwareDetectionError as exc:
            logger.error(
                "create_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "create_profile",
                    "profile_name": profile_name,
                    "result": "error",
                    "reason": str(exc.detail),
                },
            )
            raise

        requested_vcpus = serializer.validated_data.get("vcpus")
        requested_ram_mb = (
            serializer.validated_data.get("ram_value", 0) * 1024
            if serializer.validated_data.get("ram_unit") == "GB"
            else serializer.validated_data.get("ram_value", 0)
        )

        errors = {}
        if requested_vcpus > host["vcpus"]:
            errors["vcpus"] = [
                f"Excede a capacidade do host. Disponível: {host['vcpus']} vCPUs."
            ]
        if requested_ram_mb > host["ram_usable_mb"]:
            errors["ram_value"] = [
                f"Excede a RAM utilizável do host. Disponível: {host['ram_usable_mb']} MB."
            ]

        if errors:
            logger.warning(
                "create_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "create_profile",
                    "profile_name": profile_name,
                    "requested_vcpus": requested_vcpus,
                    "requested_ram_mb": requested_ram_mb,
                    "host_vcpus": host["vcpus"],
                    "host_ram_usable_mb": host["ram_usable_mb"],
                    "ram_reserve_mb": host["ram_reserve_mb"],
                    "result": "error",
                    "reason": "exceeds_host_capacity",
                },
            )
            raise ValidationError(errors)

        try:
            instance = serializer.save()
            logger.info(
                "create_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "create_profile",
                    "profile_name": instance.name,
                    "requested_vcpus": requested_vcpus,
                    "requested_ram_mb": requested_ram_mb,
                    "host_vcpus": host["vcpus"],
                    "host_ram_usable_mb": host["ram_usable_mb"],
                    "ram_reserve_mb": host["ram_reserve_mb"],
                    "result": "success",
                },
            )
        except ValidationError as exc:
            logger.warning(
                "create_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "create_profile",
                    "profile_name": profile_name,
                    "result": "error",
                    "reason": str(exc.detail),
                },
            )
            raise


class HardwareProfileDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = HardwareProfile.objects.all()
    serializer_class = HardwareProfileSerializer

    def destroy(self, request, *args, **kwargs):
        if request.query_params.get("confirm") != "true":
            logger.warning(
                "delete_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "delete_profile",
                    "profile_id": kwargs.get("pk"),
                    "confirm_provided": False,
                    "result": "error",
                    "reason": "confirmation_required",
                },
            )
            return Response(
                {"detail": "Confirmação obrigatória: envie o parâmetro confirm=true para excluir este perfil."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        instance = self.get_object()
        profile_id, profile_name = instance.pk, instance.name
        self.perform_destroy(instance)
        logger.info(
            "delete_profile",
            extra={
                "component": "hardware_profiles",
                "operation": "delete_profile",
                "profile_id": profile_id,
                "profile_name": profile_name,
                "confirm_provided": True,
                "result": "success",
            },
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    def perform_update(self, serializer):
        profile = serializer.instance

        requested_vcpus = serializer.validated_data.get("vcpus", profile.vcpus)
        rv = serializer.validated_data.get("ram_value")
        ru = serializer.validated_data.get("ram_unit")
        requested_ram_mb = (rv * 1024 if ru == "GB" else rv) if rv is not None and ru is not None else profile.ram_mb

        try:
            host = get_host_hardware()
        except HardwareDetectionError as exc:
            logger.error(
                "update_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "update_profile",
                    "profile_id": profile.pk,
                    "old_name": profile.name,
                    "requested_name": serializer.validated_data.get("name", profile.name),
                    "old_vcpus": profile.vcpus,
                    "requested_vcpus": requested_vcpus,
                    "old_ram_mb": profile.ram_mb,
                    "requested_ram_mb": requested_ram_mb,
                    "result": "error",
                    "reason": str(exc.detail),
                },
            )
            raise

        errors = {}
        if requested_vcpus > host["vcpus"]:
            errors["vcpus"] = [
                f"Excede a capacidade do host. Disponível: {host['vcpus']} vCPUs."
            ]
        if requested_ram_mb > host["ram_usable_mb"]:
            errors["ram_value"] = [
                f"Excede a RAM utilizável do host. Disponível: {host['ram_usable_mb']} MB."
            ]

        if errors:
            logger.warning(
                "update_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "update_profile",
                    "profile_id": profile.pk,
                    "old_name": profile.name,
                    "new_name": serializer.validated_data.get("name", profile.name),
                    "old_vcpus": profile.vcpus,
                    "new_vcpus": requested_vcpus,
                    "old_ram_mb": profile.ram_mb,
                    "new_ram_mb": requested_ram_mb,
                    "host_vcpus": host["vcpus"],
                    "host_ram_usable_mb": host["ram_usable_mb"],
                    "result": "error",
                    "reason": "exceeds_host_capacity",
                },
            )
            raise ValidationError(errors)

        instance = serializer.save()
        logger.info(
            "update_profile",
            extra={
                "component": "hardware_profiles",
                "operation": "update_profile",
                "profile_id": profile.pk,
                "old_name": profile.name,
                "new_name": instance.name,
                "old_vcpus": profile.vcpus,
                "new_vcpus": instance.vcpus,
                "old_ram_mb": profile.ram_mb,
                "new_ram_mb": instance.ram_mb,
                "host_vcpus": host["vcpus"],
                "host_ram_usable_mb": host["ram_usable_mb"],
                "result": "success",
            },
        )


class HostInfoView(APIView):
    def get(self, request):
        try:
            host = get_host_hardware()
        except HardwareDetectionError as exc:
            logger.error(
                "get_host_info",
                extra={
                    "component": "hardware_profiles",
                    "operation": "get_host_info",
                    "result": "error",
                    "reason": str(exc.detail),
                },
            )
            raise

        serializer = HostHardwareSerializer(host)
        logger.info(
            "get_host_info",
            extra={
                "component": "hardware_profiles",
                "operation": "get_host_info",
                "vcpus": host["vcpus"],
                "ram_total_mb": host["ram_total_mb"],
                "ram_reserve_mb": host["ram_reserve_mb"],
                "ram_usable_mb": host["ram_usable_mb"],
                "result": "success",
            },
        )
        return Response(serializer.data, status=status.HTTP_200_OK)
