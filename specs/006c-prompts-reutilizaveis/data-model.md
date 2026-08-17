# Phase 1 Data Model: Prompts Reutilizáveis

## Entidade alterada: `TextPrompt` (`Backend/benchmarks/models/text_prompt_model.py`)

| Campo | Tipo | Antes | Depois |
|---|---|---|---|
| `benchmark_config` | `ForeignKey(BenchmarkConfig, on_delete=CASCADE, related_name='prompts')` | Obrigatório | **Nullable** (`null=True, blank=True`). `None` = prompt da biblioteca; preenchido = cópia de um benchmark (inalterado no significado) |
| `source_prompt` | — | — | **Novo**: `ForeignKey('self', null=True, blank=True, on_delete=SET_NULL, related_name='copies')`. Só é preenchido em cópias (aponta pro prompt da biblioteca que a originou); `None` numa entrada de biblioteca, ou numa cópia cujo prompt de origem já foi excluído |

Nenhum outro campo muda. `unique_together = ['label', 'benchmark_config']` permanece — com `NULL` tratado como distinto pelo SQL, isso já resolve FR-013 sem alteração (research.md, Decisão 3).

### Regra de preenchimento de `source_prompt`

- Setado apenas por `TextPrompt.clone_for_benchmark(benchmark)` (novo método), no momento em que um prompt da biblioteca é escolhido pra um benchmark (US2) — nunca setado manualmente em outro lugar.
- **MUST** virar `None` automaticamente quando o prompt de origem é excluído (`on_delete=SET_NULL`) — sem lógica customizada.

### `clean()` — mudança de validação

```python
# ANTES:
def clean(self):
    ...
    if not self.benchmark_config_id:
        raise ValidationError({"benchmark_config": "A benchmark configuration is required."})

# DEPOIS: validação removida — benchmark_config=None é um estado válido (prompt de biblioteca).
```

### Métodos novos

```python
def clone_for_benchmark(self, benchmark: "BenchmarkConfig") -> "TextPrompt":
    """
    US2/FR-005: cria uma cópia independente deste prompt (biblioteca ou
    outra cópia) pertencente exclusivamente a `benchmark`, com
    source_prompt=self. Lida com o caso multimodal via o mesmo padrão
    hasattr(self, "multimodalprompt") já usado em PromptSerializer/
    configuration_exporter.py.
    """
```

Propriedade de conveniência (usada por serializers/testes, não obrigatória para a lógica de negócio):

```python
@property
def is_library_prompt(self) -> bool:
    return self.benchmark_config_id is None
```

### Manager/queryset — conveniência

```python
class TextPromptQuerySet(models.QuerySet):
    def library(self):
        return self.filter(benchmark_config__isnull=True)
```

Usado pelo `PromptViewSet.queryset` (`TextPrompt.objects.library()`).

## Entidade inalterada (herda tudo acima): `MultimodalPrompt`

Continua subclasse multi-tabela de `TextPrompt` (`Backend/benchmarks/models/multimodal_prompt.py`) — `benchmark_config` e `source_prompt` são herdados automaticamente, nenhuma mudança de campo própria. `clone_for_benchmark` trata a cópia dos campos multimodais (`image_base64`, `image_format`, `image_size`, `can_be_skipped`, `skip_reason`) explicitamente.

## Migration de schema (`0008_textprompt_source_prompt_and_more.py`)

- `AlterField`: `TextPrompt.benchmark_config` → `null=True, blank=True`.
- `AddField`: `TextPrompt.source_prompt` (FK auto-referente, `null=True, blank=True, on_delete=SET_NULL, related_name='copies'`).

## Migration de dados (`0009_backfill_prompt_library.py`, `RunPython`)

Para cada `TextPrompt` existente (`benchmark_config` preenchido, já que hoje 100% das linhas são assim):

1. Se for uma instância de `MultimodalPrompt` (`hasattr(prompt, "multimodalprompt")` ou consulta direta ao model filho): cria uma nova `MultimodalPrompt` com `benchmark_config=None`, mesmo `label`/`text`/`expected_response`/campos multimodais.
2. Senão: cria um novo `TextPrompt` com `benchmark_config=None`, mesmo `label`/`text`/`expected_response`.
3. Seta `source_prompt` da linha **original** (a cópia já existente, que continua com `benchmark_config` preenchido) apontando pra essa nova linha de biblioteca recém-criada.

Nenhuma linha existente é removida, movida ou tem `benchmark_config` alterado — só linhas **novas** são inseridas (research.md, Decisão 4). `reverse_code` (migration reversa): apaga as linhas com `benchmark_config IS NULL` que têm `copies.exists()` apontando pra elas (i.e., as criadas por esta migration especificamente — identificáveis por não terem `source_prompt` e serem alvo de pelo menos um `copies` cuja origem é esta migration; na prática, basta reverter também limpando `source_prompt` das cópias antes de apagar, já que `SET_NULL` cuidaria disso automaticamente de qualquer forma).

## Entidade alterada (contrato de entrada): `PromptSerializer` (dentro de `BenchmarkSerializer.create()`)

| Campo | Antes | Depois |
|---|---|---|
| `id` | Não existia (sempre `read_only`, nunca aceito na criação) | **Novo, opcional, write-only na entrada de `BenchmarkSerializer`**: quando informado, o sistema busca o prompt da biblioteca com esse id e cria uma cópia via `clone_for_benchmark` — os demais campos (`text`, `expected_response`, etc.) são ignorados nesse caso. Quando ausente, comportamento atual: cria um prompt novo — mas agora **na biblioteca primeiro**, depois clonado pro benchmark (FR-008) |

## Entidade nova (contrato de saída/entrada): `PromptViewSet` (`/api/v1/benchmarks/prompts/`)

CRUD completo sobre `TextPrompt.objects.library()` (`benchmark_config__isnull=True`) — ver `contracts/prompts-biblioteca.md`. Nenhum model novo — é uma view nova sobre o model já existente, filtrado.

## Entidade alterada: `ConfigurationImporter._process_import`

Cada prompt do manifesto importado passa pelo mesmo mecanismo da Decisão 6 (research.md): criado primeiro como entrada de biblioteca (`benchmark_config=None`), depois clonado pro benchmark importado via `clone_for_benchmark` — em vez de `TextPrompt.objects.create(benchmark_config=benchmark, ...)` direto.
