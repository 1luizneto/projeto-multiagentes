# API Contract: Biblioteca de Prompts

**Base URL**: `/api/v1/benchmarks/`

Endpoint novo (`PromptViewSet`) + extensão do contrato já existente de criação de benchmark.

---

## GET /api/v1/benchmarks/prompts/

Lista todos os prompts da biblioteca (`benchmark_config` nulo) — inclusive os já usados por algum benchmark (US1/US4, FR-009).

**Response 200 OK**:

```json
[
  {
    "id": "<uuid>",
    "label": "q1",
    "text": "Qual a capital da França?",
    "expected_response": "Paris",
    "is_active": true,
    "type": "TEXT"
  },
  {
    "id": "<uuid>",
    "label": "img1",
    "text": "Descreva a imagem",
    "expected_response": null,
    "is_active": true,
    "type": "MULTIMODAL",
    "image_base64": "...",
    "image_format": "PNG",
    "can_be_skipped": true
  }
]
```

---

## POST /api/v1/benchmarks/prompts/

Cria um prompt novo na biblioteca (US1, FR-001).

**Request body**:

```json
{ "label": "q2", "text": "Explique fotossíntese", "expected_response": null, "type": "TEXT" }
```

**Response 201 Created**: mesmo formato do item de listagem acima.

---

## PATCH /api/v1/benchmarks/prompts/{id}/

Edita um prompt da biblioteca — **sempre permitido**, mesmo que já tenha sido usado por benchmarks (US1/US3, FR-002/FR-006).

**Request body** (campos parciais):

```json
{ "text": "Explique fotossíntese em uma frase" }
```

**Response 200 OK**: prompt atualizado. Nenhuma cópia já feita por benchmarks anteriores é afetada (verificável comparando o benchmark antigo antes/depois desta chamada — seu prompt permanece inalterado).

**Response 404 Not Found**: id não corresponde a um prompt da biblioteca (ex.: é uma cópia de benchmark, não uma entrada de biblioteca — `PromptViewSet` só enxerga `benchmark_config__isnull=True`).

---

## DELETE /api/v1/benchmarks/prompts/{id}/

Exclui um prompt da biblioteca — **sempre permitido**, mesmo já usado por benchmarks anteriores (US1/US3, FR-003/FR-007).

**Response 204 No Content**. Cópias já criadas por benchmarks que usaram esse prompt continuam existindo normalmente; a referência informativa (`source_prompt`) de cada cópia fica nula.

---

## POST /api/v1/benchmarks/benchmarks/ (contrato estendido)

Cada item de `prompts` no payload de criação de benchmark passa a aceitar um `id` opcional (US2, FR-004/FR-005).

**Request body** (campo novo em negrito nos comentários):

```json
{
  "name": "bench-novo",
  "number_of_executions": 20,
  "slm_models": ["<uuid-modelo>"],
  "hardware_profiles": ["<id-perfil>"],
  "generation_parameters": { "temperature": 0.0 },
  "prompts": [
    { "id": "<uuid-prompt-existente-da-biblioteca>" },
    { "label": "novo-inline", "text": "Prompt criado na hora", "type": "TEXT" }
  ]
}
```

- Item **com** `id`: o sistema busca esse prompt na biblioteca e cria uma cópia pro benchmark (`clone_for_benchmark`) — demais campos do item são ignorados.
- Item **sem** `id`: comportamento atual preservado (cria um prompt com o conteúdo enviado) — mas agora esse prompt nasce na biblioteca primeiro, e uma cópia é feita pro benchmark em seguida (FR-008).

**Response 400 Bad Request** — `id` informado não corresponde a nenhum prompt da biblioteca:

```json
{ "prompts": ["Prompt '<uuid>' não encontrado na biblioteca."] }
```

**Response 201 Created**: representação do benchmark, `prompts` expandido mostrando o conteúdo de cada **cópia** criada (mesmo formato de hoje).

---

## Notas

- `PromptViewSet` nunca expõe nem permite editar/excluir uma **cópia** (`benchmark_config` preenchido) — só entradas de biblioteca. Não existe (nem existia antes desta mudança) nenhum endpoint que edite o prompt de um benchmark já criado.
- `GET /api/v1/benchmarks/benchmarks/{id}/` continua retornando `prompts` com o conteúdo das **cópias** do benchmark (inalterado) — biblioteca e benchmark são consultadas por rotas diferentes.
- Rótulos podem se repetir livremente entre prompts da biblioteca (FR-013) — a listagem (`GET /prompts/`) não aplica nenhuma deduplicação por rótulo.
