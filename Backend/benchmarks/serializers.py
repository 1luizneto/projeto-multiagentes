from rest_framework import serializers
from .models import TextPrompt, BenchmarkConfig

class TextPromptSerializer(serializers.ModelSerializer):
    # O campo configuracao é marcado como read_only pois será injetado 
    # automaticamente através da URL da API, evitando escolha global pelo usuário.
    configuracao = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = TextPrompt
        fields = ['id', 'rotulo', 'texto', 'resposta_esperada', 'configuracao']