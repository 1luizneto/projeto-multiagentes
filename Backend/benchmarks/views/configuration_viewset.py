from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkConfiguration,
    FileFormat,
)
from benchmarks.services import ConfigurationExporter, ConfigurationImporter


class ConfigurationViewSet(viewsets.ViewSet):
    def retrieve(self, request, pk=None):
        try:
            snapshot = BenchmarkConfiguration.objects.get(pk=pk)
            return Response({
                "id": str(snapshot.id),
                "identifier": snapshot.identifier,
                "timestamp": snapshot.timestamp,
                "file_format": snapshot.file_format,
                "checksum": snapshot.checksum,
                "version": snapshot.version,
                "full_config": snapshot.full_config,
            })
        except BenchmarkConfiguration.DoesNotExist:
            return Response(
                {"error": "Snapshot não encontrado."},
                status=status.HTTP_404_NOT_FOUND,
            )

    @action(detail=False, methods=["post"], url_path="exportar")
    def export(self, request):
        benchmark_id = request.data.get("benchmark_id")
        file_format = request.data.get("format", "JSON").upper()

        if not benchmark_id:
            return Response(
                {"error": "O atributo 'benchmark_id' é obrigatório."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            benchmark = BenchmarkConfig.objects.get(pk=benchmark_id)
            fmt_enum = (
                FileFormat.YAML if file_format == "YAML" else FileFormat.JSON
            )

            snapshot = ConfigurationExporter.generate_snapshot(
                benchmark, fmt_enum
            )
            content = (
                snapshot.export_yaml()
                if fmt_enum == FileFormat.YAML
                else snapshot.export_json()
            )

            return Response({
                "snapshot_id": str(snapshot.id),
                "identifier": snapshot.identifier,
                "checksum": snapshot.checksum,
                "format": fmt_enum,
                "content": content,
            })
        except BenchmarkConfig.DoesNotExist:
            return Response(
                {"error": "Benchmark não encontrado."},
                status=status.HTTP_404_NOT_FOUND,
            )

    @action(detail=False, methods=["post"], url_path="importar")
    def import_config(self, request):
        content = request.data.get("content")
        file_format = request.data.get("format", "JSON").upper()

        if not content:
            return Response(
                {"error": "O corpo deve conter o manifesto 'content'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        importer = ConfigurationImporter()
        try:
            if file_format == "YAML":
                benchmark = importer.import_from_yaml(content)
            else:
                benchmark = importer.import_from_json(content)

            return Response(
                {
                    "message": "Benchmark importado com sucesso.",
                    "benchmark_id": str(benchmark.id),
                    "benchmark_name": benchmark.name,
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_400_BAD_REQUEST
            )