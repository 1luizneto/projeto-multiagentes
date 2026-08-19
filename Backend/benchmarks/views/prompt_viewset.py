from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets

from benchmarks.models import TextPrompt
from benchmarks.serializers import PromptSerializer


@extend_schema_view(
    list=extend_schema(
        tags=["Prompts"],
        summary="Listar prompts da biblioteca (006c)",
        description=(
            "Retorna todos os prompts da biblioteca — inclusive os já usados por algum "
            "benchmark (uma cópia independente foi feita nesse caso; a biblioteca nunca "
            "trava). Não inclui as cópias pertencentes a benchmarks."
        ),
    ),
    create=extend_schema(tags=["Prompts"], summary="Criar prompt na biblioteca"),
    retrieve=extend_schema(tags=["Prompts"], summary="Detalhar um prompt da biblioteca"),
    update=extend_schema(
        tags=["Prompts"],
        summary="Editar um prompt da biblioteca (sempre permitido)",
        description=(
            "Edita o conteúdo de um prompt da biblioteca — sem nenhuma restrição baseada em "
            "quantos benchmarks já o usaram (US-3, FR-002/FR-006). Cópias já feitas por "
            "benchmarks anteriores nunca são afetadas."
        ),
    ),
    partial_update=extend_schema(tags=["Prompts"], summary="Editar parcialmente um prompt da biblioteca"),
    destroy=extend_schema(
        tags=["Prompts"],
        summary="Excluir um prompt da biblioteca (sempre permitido)",
        description=(
            "Exclui um prompt da biblioteca — sem nenhuma restrição, mesmo já usado por "
            "benchmarks anteriores (US-3, FR-003/FR-007). A referência informativa "
            "(`source_prompt`) das cópias já feitas simplesmente fica nula."
        ),
    ),
)
class PromptViewSet(viewsets.ModelViewSet):
    """
    006c: CRUD completo sobre a biblioteca de prompts — nunca expõe nem
    edita/exclui uma cópia pertencente a um benchmark (o queryset filtra
    isso estruturalmente; ver research.md, Decisão 5/8).
    """

    queryset = TextPrompt.objects.library()
    serializer_class = PromptSerializer
