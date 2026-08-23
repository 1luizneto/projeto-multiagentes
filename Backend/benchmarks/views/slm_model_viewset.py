import json
from django.conf import settings
from django.http import StreamingHttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import SlmModel
from benchmarks.serializers import SlmModelSerializer
from benchmarks.services import ModelFactory, OllamaService


class SlmModelViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SlmModel.objects.all()
    serializer_class = SlmModelSerializer

    def list(self, request, *args, **kwargs):
        try:
            factory = ModelFactory()
            installed = OllamaService(
                host=settings.OLLAMA_MANAGER_URL
            ).list_models()
            for m in installed:
                name = m.get("name") or m.get("model")
                if name:
                    factory.create_ollama_model(name)
        except Exception:
            pass

        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=["post"], url_path="baixar")
    def pull(self, request):
        model_name = request.data.get("name") or request.data.get("model")
        if not model_name:
            return Response(
                {"error": "O atributo 'name' é obrigatório no payload."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = OllamaService(host=settings.OLLAMA_MANAGER_URL)

        def event_stream():
            try:
                for chunk in service.pull_model(model_name):
                    yield f"{json.dumps(chunk)}\n"
                ModelFactory().create_ollama_model(model_name)
            except Exception as e:
                yield f"{json.dumps({'error': str(e)})}\n"

        return StreamingHttpResponse(
            event_stream(), content_type="application/x-ndjson"
        )

    @action(detail=False, methods=["get"], url_path="status")
    def download_status(self, request):
        models = self.get_queryset()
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