import logging

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import HardwareProfile
from .serializers import HardwareProfileSerializer, HostHardwareSerializer
from .services import HardwareDetectionError, get_host_hardware

logger = logging.getLogger("hardware_profiles")

HARDWARE_DETECTION_ERROR_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="Falha ao detectar o hardware do host (US-04) — nenhuma alteração é persistida.",
    examples=[
        OpenApiExample(
            "Detecção indisponível",
            value={"detail": "Não foi possível detectar o hardware do host. Verifique as permissões do sistema."},
        )
    ],
)

EXCEEDS_HOST_CAPACITY_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="vCPUs e/ou RAM solicitados excedem a capacidade real do host (US-04).",
    examples=[
        OpenApiExample(
            "Excede vCPUs e RAM",
            value={
                "vcpus": ["Excede a capacidade do host. Disponível: 4 vCPUs."],
                "ram_value": ["Excede a RAM utilizável do host. Disponível: 7373 MB."],
            },
        )
    ],
)

NOT_FOUND_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="Perfil de hardware inexistente.",
    examples=[
        OpenApiExample(
            "Perfil não encontrado",
            value={"detail": "No HardwareProfile matches the given query."},
        )
    ],
)


@extend_schema_view(
    get=extend_schema(
        tags=["Hardware Profiles"],
        summary="Listar perfis de hardware (US-01)",
        description="Retorna todos os perfis de hardware cadastrados, em ordem alfabética por nome.",
    ),
    post=extend_schema(
        tags=["Hardware Profiles"],
        summary="Criar perfil de hardware (US-01)",
        description=(
            "Cria um novo perfil de hardware. O nome deve ser único e seguir o formato slug "
            "(letras minúsculas, números e hífens). Os valores de vCPUs e RAM são validados "
            "contra o hardware real do host antes de persistir (US-04) — uma margem de reserva "
            "para o SO é subtraída da RAM total ao calcular a RAM utilizável."
        ),
        responses={
            201: HardwareProfileSerializer,
            400: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Dados inválidos: nome duplicado/formato inválido, vCPUs/RAM inválidos, ou excede a capacidade do host.",
                examples=[
                    OpenApiExample("Nome duplicado", value={"name": ["Já existe um perfil com este nome."]}),
                    OpenApiExample(
                        "Formato de nome inválido",
                        value={"name": ["Nome deve conter apenas letras minúsculas, números e hífens."]},
                    ),
                    OpenApiExample(
                        "Excede capacidade do host",
                        value={
                            "vcpus": ["Excede a capacidade do host. Disponível: 4 vCPUs."],
                            "ram_value": ["Excede a RAM utilizável do host. Disponível: 7373 MB."],
                        },
                    ),
                ],
            ),
            503: HARDWARE_DETECTION_ERROR_RESPONSE,
        },
    ),
)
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


@extend_schema_view(
    get=extend_schema(
        tags=["Hardware Profiles"],
        summary="Detalhar perfil de hardware",
        description="Retorna os dados de um perfil de hardware específico.",
        responses={200: HardwareProfileSerializer, 404: NOT_FOUND_RESPONSE},
    ),
    put=extend_schema(
        tags=["Hardware Profiles"],
        summary="Substituir perfil de hardware (US-02)",
        description=(
            "Substitui todos os campos editáveis do perfil (nome, vCPUs, RAM). "
            "As mesmas validações de formato, unicidade e capacidade do host da criação (US-01/US-04) "
            "são reaplicadas. A edição não afeta execuções de benchmark já registradas."
        ),
        responses={
            200: HardwareProfileSerializer,
            400: EXCEEDS_HOST_CAPACITY_RESPONSE,
            404: NOT_FOUND_RESPONSE,
            503: HARDWARE_DETECTION_ERROR_RESPONSE,
        },
    ),
    patch=extend_schema(
        tags=["Hardware Profiles"],
        summary="Atualizar parcialmente perfil de hardware (US-02)",
        description=(
            "Atualiza apenas os campos enviados (nome, vCPUs e/ou RAM). "
            "`ram_value` e `ram_unit` devem ser enviados juntos. Mesmas validações do PUT."
        ),
        responses={
            200: HardwareProfileSerializer,
            400: EXCEEDS_HOST_CAPACITY_RESPONSE,
            404: NOT_FOUND_RESPONSE,
            503: HARDWARE_DETECTION_ERROR_RESPONSE,
        },
    ),
    delete=extend_schema(
        tags=["Hardware Profiles"],
        summary="Excluir perfil de hardware (US-03)",
        description=(
            "Exclui permanentemente um perfil de hardware. Exige o parâmetro de query "
            "`confirm=true` na própria requisição — sem ele (ou com qualquer outro valor), "
            "a exclusão é rejeitada e o perfil permanece intacto. Excluir um perfil não remove "
            "registros de execução de benchmark (`ExecutionLog`) que o referenciaram; "
            "apenas o vínculo direto com o perfil excluído é anulado."
        ),
        parameters=[
            OpenApiParameter(
                name="confirm",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=True,
                description='Deve ser exatamente a string "true" para confirmar a exclusão.',
            ),
        ],
        responses={
            204: OpenApiResponse(description="Perfil excluído com sucesso. Corpo vazio."),
            400: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Confirmação ausente ou inválida — o perfil NÃO foi alterado.",
                examples=[
                    OpenApiExample(
                        "Confirmação obrigatória",
                        value={"detail": "Confirmação obrigatória: envie o parâmetro confirm=true para excluir este perfil."},
                    )
                ],
            ),
            404: NOT_FOUND_RESPONSE,
        },
    ),
)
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
    @extend_schema(
        tags=["Hardware Profiles"],
        summary="Detectar hardware real do host (US-04)",
        description=(
            "Retorna vCPUs e RAM total detectados no host, e a RAM efetivamente utilizável "
            "após subtrair a margem de reserva para o SO (10% da RAM total, mínimo 512 MB). "
            "Use estes valores para orientar o usuário sobre os limites reais antes de criar/editar um perfil."
        ),
        responses={200: HostHardwareSerializer, 503: HARDWARE_DETECTION_ERROR_RESPONSE},
    )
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
