# Contrato interno: `GeminiJudgeClient.judge_batch`

Não há endpoint HTTP novo — o contrato público `POST /api/v1/.../avaliar/` (US-22)
não muda de formato (FR-007/SC-004). Este documento descreve o contrato **interno**
entre `QualityJudgeService` e `GeminiJudgeClient`, que é o que muda nesta feature.

## `GeminiJudgeClient.judge_batch(items: list[dict]) -> dict[str, dict]`

### Entrada

```python
items = [
    {
        "execution_id": "3f9a...-uuid",
        "prompt_text": "Qual a capital da França?",
        "expected_response": "Paris",
        "generated_response": "A capital é Paris.",
    },
    # ... até settings.GEMINI_JUDGE_BATCH_SIZE itens
]
```

- `items` MUST ter entre 1 e `settings.GEMINI_JUDGE_BATCH_SIZE` elementos — o
  chunking é responsabilidade do chamador (`QualityJudgeService`), não deste método.
- Todo `execution_id` MUST ser único dentro da lista.

### Saída (sucesso da requisição)

```python
{
    "3f9a...-uuid": {
        "score": 0.9,
        "rationale": "Corresponde ao gabarito.",
        "raw_response": {...},  # corpo bruto da resposta HTTP do lote inteiro
    },
    # apenas execution_ids com julgamento válido e reconhecido (research.md item 3)
}
```

- Um `execution_id` presente em `items` mas ausente do dict retornado significa:
  sem julgamento correspondente na resposta, formato inválido, ou score fora de
  `[0.0, 1.0]` — o chamador trata todos esses casos como uma única falha isolada
  daquela execução (FR-004), sem distinguir a causa.
- Um `execution_id` no dict retornado que **não** estava em `items` nunca ocorre —
  `judge_batch()` descarta esses antes de devolver (FR-009).

### Exceção (falha da requisição inteira)

`judge_batch()` levanta exceção (mesma política de `judge()` hoje: propaga, não
engole) quando:

- a requisição HTTP falha (erro de rede, HTTP 4xx/5xx diferente de 429, 429
  esgotado após `_post_with_429_retry`);
- o corpo da resposta não é um JSON parseável;
- o JSON é válido mas não é um array de objetos (estrutura inesperada —
  `/speckit-clarify`, FR-005).

Nesse caso, **nenhum** `execution_id` do lote recebe julgamento — o chamador MUST
tratar todas as execuções daquele lote como falha (FR-005/SC-003) e seguir para o
próximo lote.

## `QualityJudgeService.evaluate_benchmark` (comportamento observável — inalterado)

A assinatura e a forma da resposta pública não mudam:

```python
{
    "benchmark_id": "...",
    "forced_reevaluation": False,
    "evaluated": [{"execution_id": "...", "score": 0.9, "rationale": "..."}],
    "kept": [{"execution_id": "...", "score": 0.4}],
    "missing_ground_truth": ["..."],
    "not_completed": [{"execution_id": "...", "status": "TIMEOUT"}],
    "failures": [{"execution_id": "...", "error": "..."}],
}
```

O que muda é só **como** `evaluated`/`failures` são preenchidos internamente:
por lote (`judge_batch`) em vez de por execução individual (`judge`).
