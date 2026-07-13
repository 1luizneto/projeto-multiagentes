from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import BenchmarkConfig
from benchmarks.serializers import BenchmarkSerializer
from benchmarks.services import BenchmarkExecutor, ConfigurationValidator


class BenchmarkViewSet(viewsets.ModelViewSet):
    queryset = BenchmarkConfig.objects.all()
    serializer_class = BenchmarkSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()

        val_result = ConfigurationValidator.validate_full_benchmark(instance)

        headers = self.get_success_headers(serializer.data)
        response_data = serializer.data
        response_data["validation_warnings"] = val_result.get("warnings", [])

        return Response(
            response_data, status=status.HTTP_201_CREATED, headers=headers
        )

    @action(detail=True, methods=["post"], url_path="executar")
    def execute(self, request, pk=None):
        benchmark = self.get_object()
        strategy = request.data.get("strategy", "SEQUENTIAL")

        executor = BenchmarkExecutor()
        try:
            progress_data = executor.execute_all(benchmark, strategy=strategy)
            return Response(progress_data, status=status.HTTP_200_OK)
        except RuntimeError as e:
            message = str(e)
            if "perfil de hardware" in message:
                return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)
            if "Docker indisponível" in message:
                return Response(
                    {"error": message}, status=status.HTTP_503_SERVICE_UNAVAILABLE
                )
            return Response({"error": message}, status=status.HTTP_409_CONFLICT)
        except Exception as e:
            return Response(
                {"error": f"Falha na execução: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=True, methods=["get"], url_path="progresso")
    def progress(self, request, pk=None):
        benchmark = self.get_object()
        data = BenchmarkExecutor().get_progress(benchmark)
        return Response(data)

    @action(detail=True, methods=["get"], url_path="resultados")
    def results(self, request, pk=None):
        benchmark = self.get_object()
        data = BenchmarkExecutor().generate_results(benchmark)
        return Response(data)