# API Contract: Avaliar Qualidade das Respostas

**Base URL**: `/api/v1/benchmarks/`

Duas actions novas em `BenchmarkViewSet` (`benchmarks/urls.py` já registra o router — nenhuma rota manual nova, só os dois `@action`).

---

## POST /api/v1/benchmarks/benchmarks/{id}/avaliar/

Dispara a avaliação de qualidade das respostas de um benchmark, comparando cada execução elegível com o gabarito do prompt via juiz de IA (US1). Ação com efeito colateral (custo, chamada externa) — nunca disparada por um `GET`.

**Path params**:

| Param | Tipo | Obrigatório | Observação |
|---|---|---|---|
| `id` | UUID | Sim | Id do benchmark a avaliar |

**Body** (opcional):

```json
{ "forcar_reavaliacao": false }
```

| Campo | Tipo | Obrigatório | Default | Observação |
|---|---|---|---|---|
| `forcar_reavaliacao` | bool | Não | `false` | Quando `true`, execuções já avaliadas também são reprocessadas (FR-012) — resultado novo soma ao histórico, nunca substitui (FR-008) |

**Response 200 OK**:

```json
{
  "benchmark_id": "<uuid>",
  "forced_reevaluation": false,
  "evaluated": [
    {"execution_id": "<uuid>", "score": 0.9, "rationale": "Resposta corresponde ao gabarito em conteúdo, com fraseamento diferente."}
  ],
  "kept": [
    {"execution_id": "<uuid>", "score": 0.4}
  ],
  "missing_ground_truth": ["<uuid>"],
  "not_completed": [
    {"execution_id": "<uuid>", "status": "TIMEOUT"}
  ],
  "failures": [
    {"execution_id": "<uuid>", "error": "Timeout ao chamar o juiz de IA."}
  ]
}
```

**Notas de contrato**:

- Toda execução do benchmark aparece em exatamente uma das cinco listas (`evaluated`/`kept`/`missing_ground_truth`/`not_completed`/`failures`) — nenhuma fica ambígua (SC-002, data-model.md).
- `kept` só é populado quando `forcar_reavaliacao=false` (padrão) — execuções que já tinham avaliação e não foram reprocessadas, com o `score` da avaliação corrente mantida. Com `forcar_reavaliacao=true`, essas execuções entram em `evaluated` em vez de `kept`.
- `missing_ground_truth` é uma lista simples de ids — o motivo já está implícito no nome do campo (FR-003).
- `failures` reporta cada falha isoladamente; nunca aborta as demais execuções elegíveis da mesma solicitação (FR-006).
- Uma execução malsucedida do lado do juiz (`failures`) **não** cria um registro `ResponseEvaluation` — só entradas de `evaluated`/`kept` correspondem a avaliações persistidas.

**Response 200 OK — benchmark sem nenhuma execução elegível** (Edge Case, spec.md):

```json
{
  "benchmark_id": "<uuid>",
  "forced_reevaluation": false,
  "evaluated": [],
  "kept": [],
  "missing_ground_truth": ["<uuid>", "<uuid>"],
  "not_completed": [],
  "failures": []
}
```

Não é um erro — resultado vazio com o motivo explícito por execução ignorada.

**Response 400 Bad Request** — Gemini não configurado (FR-005):

```json
{ "error": "Avaliação de qualidade indisponível: GEMINI_API_KEY não configurada no ambiente do backend." }
```

Recusa a solicitação inteira antes de processar qualquer execução — nunca avalia parcialmente sem a chave.

**Response 404 Not Found** — benchmark inexistente:

```json
{ "error": "Benchmark '<uuid>' não encontrado." }
```

---

## GET /api/v1/benchmarks/benchmarks/{id}/avaliacoes/

Consulta o estado persistido das avaliações de um benchmark — sem nenhuma chamada ao juiz de IA (US2).

**Path params**:

| Param | Tipo | Obrigatório | Observação |
|---|---|---|---|
| `id` | UUID | Sim | Id do benchmark a consultar |

**Response 200 OK**:

```json
{
  "benchmark_id": "<uuid>",
  "current": [
    {
      "execution_id": "<uuid>",
      "score": 0.9,
      "rationale": "Resposta corresponde ao gabarito em conteúdo, com fraseamento diferente.",
      "judge_model": "gemini-2.5-flash",
      "evaluated_at": "2026-08-18T14:32:00Z"
    }
  ],
  "missing_ground_truth": ["<uuid>"],
  "not_completed": [
    {"execution_id": "<uuid>", "status": "TIMEOUT"}
  ],
  "never_evaluated": ["<uuid>"]
}
```

**Notas de contrato**:

- `current` traz a avaliação **corrente** (mais recente) por execução — nunca uma antiga por engano, mesmo que o histórico completo tenha mais entradas (FR-008; ver `ResponseEvaluation.objects.latest_per_execution`, data-model.md).
- `never_evaluated` são execuções elegíveis (status concluído + prompt com gabarito) que ainda não têm nenhuma `ResponseEvaluation` — distinto de `missing_ground_truth` (inelegível por falta de gabarito) e de `not_completed` (inelegível por status).
- Benchmark nunca avaliado: `current=[]` e `never_evaluated` lista todas as execuções elegíveis — não é tratado como erro (US2, Acceptance Scenario 2).
- Endpoint somente leitura, sem efeito colateral — nenhum registro é criado, nenhuma chamada externa acontece (SC-003).

**Response 404 Not Found** — benchmark inexistente:

```json
{ "error": "Benchmark '<uuid>' não encontrado." }
```

---

## Notas gerais

- Mesmo padrão de erro 404 já usado por `resultados`/`progresso`/`comparar`/`exportar-resultados` no mesmo `BenchmarkViewSet` — o `get_object()` padrão do DRF já retorna 404 automaticamente quando o `pk` não existe.
- Separar disparo (`POST`, tem custo) de consulta (`GET`, sem custo) é deliberado — research.md, Decisão 7. Nenhum parâmetro em `GET .../avaliacoes/` dispara uma chamada ao Gemini, em nenhuma circunstância.
- `US3` (US-21/US-19 passam a refletir avaliação real) não introduz endpoint novo — altera a forma dos blocos `metrics.quality` (comparar) e `results[].quality_evaluation` (exportar) já existentes. Ver `data-model.md`, seções "Alterações em `BenchmarkComparisonService`/`ResultsExportService`", e os contratos já publicados de `comparar-benchmarks.md`/`exportar-resultados.md` (que passam a refletir esse novo formato a partir desta US).
