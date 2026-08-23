import json

import httpx
from django.http import StreamingHttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import SlmModel
from benchmarks.serializers import SlmModelSerializer
from benchmarks.services import ModelFactory, OnDemandModelManager, catalog_service


class SlmModelViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SlmModel.objects.all()
    serializer_class = SlmModelSerializer

    def get_queryset(self):
        # SQLite é a fonte de verdade: por padrão lista os modelos instalados;
        # ?all=1 lista todos os registros (inclui os removidos/soft).
        qs = SlmModel.objects.all()
        if self.request.query_params.get("all") not in ("1", "true", "True"):
            qs = qs.filter(is_downloaded=True)
        return qs.order_by("name", "tag")

    # list/retrieve leem APENAS do SQLite (sem sincronizar com o daemon).

    @action(detail=False, methods=["get"], url_path="buscar")
    def search(self, request):
        query = (request.query_params.get("q") or "").strip()
        if not query:
            return Response([])
        try:
            resultados = catalog_service.search_catalog(query)
        except httpx.HTTPError as e:
            return Response(
                {"error": f"Falha ao consultar o catálogo do Ollama: {e}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(resultados)

    @action(detail=False, methods=["post"], url_path="baixar")
    def pull(self, request):
        model_name = request.data.get("name") or request.data.get("model")
        if not model_name:
            return Response(
                {"error": "O atributo 'name' é obrigatório no payload."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Metadados do catálogo (opcionais) enviados pela tela ao instalar —
        # persistidos para exibir no card de instalados.
        catalog = {
            "description": request.data.get("description"),
            "capabilities": request.data.get("capabilities"),
            "sizes": request.data.get("sizes"),
        }

        manager = OnDemandModelManager()

        def event_stream():
            # O manager fica de pé durante todo o stream do pull e é derrubado
            # ao final (context manager). Ao concluir, registra no SQLite.
            try:
                with manager.up() as svc:
                    for chunk in svc.pull_model(model_name):
                        yield f"{json.dumps(chunk)}\n"
                    ModelFactory(ollama_service=svc).create_ollama_model(
                        model_name, catalog=catalog
                    )
            except Exception as e:
                yield f"{json.dumps({'error': str(e)})}\n"

        return StreamingHttpResponse(
            event_stream(), content_type="application/x-ndjson"
        )

    @action(detail=True, methods=["post"], url_path="remover")
    def remove(self, request, pk=None):
        model = self.get_object()
        referencia = model.get_ollama_reference()
        manager = OnDemandModelManager()
        try:
            with manager.up() as svc:
                svc.delete_model(referencia)
        except Exception as e:
            return Response(
                {"error": f"Falha ao remover o modelo: {e}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        # Soft remove: mantém a linha (Execution.model é PROTECT), só marca
        # como não instalado. exact_version é preservado (evita full_clean
        # de campo em branco) — o que importa para "instalado" é is_downloaded.
        model.is_downloaded = False
        model.downloaded_at = None
        model.save()
        return Response(SlmModelSerializer(model).data)

    @action(detail=False, methods=["get"], url_path="status")
    def download_status(self, request):
        models = SlmModel.objects.all()
        data = [
            {
                "id": str(m.id),
                "name": m.name,
                "tag": m.tag,
                "is_downloaded": m.is_downloaded,
                "exact_version": m.exact_version,
            }
            for m in models
        ]
        return Response(data)
