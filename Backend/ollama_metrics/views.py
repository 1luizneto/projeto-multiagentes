from django.shortcuts import render

# Create your views here.
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import OllamaMetric
from .serializers import OllamaMetricSerializer


class OllamaMetricViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Endpoints somente-leitura para consultar as métricas já coletadas.

    A coleta em si é feita chamando services.registrar_repeticao()
    (ou registrar_repeticoes_em_lote()) no fluxo interno do benchmark,
    logo após receber a resposta da API do Ollama. Esse ViewSet só
    serve para consultar o que já foi salvo.
    """

    queryset = OllamaMetric.objects.all()
    serializer_class = OllamaMetricSerializer

    def get_queryset(self):
        qs = super().get_queryset()

        model_name = self.request.query_params.get("model_name")
        if model_name:
            qs = qs.filter(model_name=model_name)

        execution_log_id = self.request.query_params.get("execution_log")
        if execution_log_id:
            qs = qs.filter(execution_log_id=execution_log_id)

        return qs

    @action(detail=False, methods=["get"], url_path="resumo-por-modelo")
    def resumo_por_modelo(self, request):
        """
        Retorna um resumo (médias) de tokens/s e TTFT agrupado por modelo,
        além das repetições individuais que compõem cada média.
        """
        from django.db.models import Avg, Count

        resumo = (
            self.get_queryset()
            .values("model_name")
            .annotate(
                total_repeticoes=Count("id"),
                tokens_per_second_medio=Avg("tokens_per_second"),
                ttft_ms_medio=Avg("ttft_ms"),
            )
            .order_by("model_name")
        )
        return Response(list(resumo))