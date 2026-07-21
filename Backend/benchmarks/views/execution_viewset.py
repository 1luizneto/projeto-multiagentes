from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import Execution, ExecutionStatus
from benchmarks.serializers import ExecutionSerializer

INVALID_CANCEL_STATE_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="A execução não está em um estado cancelável (só PENDING ou RUNNING podem ser cancelados).",
    examples=[
        OpenApiExample(
            "Estado inválido",
            value={"error": "Não é possível cancelar uma execução no estado COMPLETED."},
        )
    ],
)


@extend_schema_view(
    list=extend_schema(
        tags=["Execuções"],
        summary="Listar execuções (células) de benchmarks",
        description=(
            "Retorna as execuções individuais (uma por célula modelo × perfil de hardware × prompt "
            "× repetição, US-10). Cada item referencia explicitamente o perfil de hardware sob o "
            "qual rodou (`hardware_profile`/`hardware_profile_name`), satisfazendo FR-007 — inclusive "
            "para células que falharam por OOM."
        ),
        parameters=[
            OpenApiParameter(
                name="benchmark",
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filtra as execuções retornadas para apenas as do benchmark informado. Sem este parâmetro, retorna execuções de todos os benchmarks.",
            ),
        ],
    ),
    retrieve=extend_schema(
        tags=["Execuções"],
        summary="Detalhar uma execução (célula)",
    ),
)
class ExecutionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Execution.objects.all()
    serializer_class = ExecutionSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        benchmark_id = self.request.query_params.get("benchmark")
        if benchmark_id:
            queryset = queryset.filter(benchmark_id=benchmark_id)
        return queryset

    @extend_schema(
        tags=["Execuções"],
        summary="Cancelar uma execução pendente/em andamento",
        responses={
            200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Cancelada com sucesso.", examples=[OpenApiExample("Cancelada", value={"status": "CANCELLED"})]),
            400: INVALID_CANCEL_STATE_RESPONSE,
        },
    )
    @action(detail=True, methods=["post"], url_path="cancelar")
    def cancel(self, request, pk=None):
        execution = self.get_object()
        if execution.status in [
            ExecutionStatus.PENDING,
            ExecutionStatus.RUNNING,
        ]:
            execution.status = ExecutionStatus.CANCELLED
            execution.save()
            return Response(
                {"status": "CANCELLED"}, status=status.HTTP_200_OK
            )

        return Response(
            {
                "error": (
                    "Não é possível cancelar uma execução no estado"
                    f" {execution.status}."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )