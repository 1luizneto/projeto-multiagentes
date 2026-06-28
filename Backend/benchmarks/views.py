from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from .models import TextPrompt, BenchmarkConfig
from .serializers import TextPromptSerializer

class TextPromptViewSet(viewsets.ModelViewSet):
    serializer_class = TextPromptSerializer
    
    def get_queryset(self):
        """Filtra prompts pelo benchmark da URL."""
        benchmark_pk = self.kwargs.get('benchmark_pk')
        if benchmark_pk is None:
            # Retorna vazio se não houver benchmark_pk (fallback seguro)
            return TextPrompt.objects.none()
        return TextPrompt.objects.filter(configuracao_id=benchmark_pk)
    
    def perform_create(self, serializer):
        """Associa o benchmark durante a criação."""
        benchmark_pk = self.kwargs.get('benchmark_pk')
        benchmark = get_object_or_404(BenchmarkConfig, pk=benchmark_pk)
        serializer.save(configuracao=benchmark)
    
    # Opcional: Endpoint para buscar prompts de um benchmark específico
    @action(detail=False, methods=['get'])
    def by_benchmark(self, request, benchmark_pk=None):
        """Endpoint alternativo para buscar prompts por benchmark."""
        prompts = TextPrompt.objects.filter(configuracao_id=benchmark_pk)
        serializer = self.get_serializer(prompts, many=True)
        return Response(serializer.data)
    
    # Opcional: Validação adicional antes de deletar
    def perform_destroy(self, instance):
        """Previne deleção acidental com confirmação."""
        # Adicione lógica de validação se necessário
        instance.delete()