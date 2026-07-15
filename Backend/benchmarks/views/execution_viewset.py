from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import Execution, ExecutionStatus
from benchmarks.serializers import ExecutionSerializer


class ExecutionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Execution.objects.all()
    serializer_class = ExecutionSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        benchmark_id = self.request.query_params.get("benchmark")
        if benchmark_id:
            queryset = queryset.filter(benchmark_id=benchmark_id)
        return queryset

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