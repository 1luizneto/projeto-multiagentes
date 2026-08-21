# Data Model: Avaliação de Qualidade em Lote

Nenhuma entidade de banco de dados nova ou alterada. Esta feature introduz apenas
estruturas de dados internas (em memória, não persistidas) usadas para agrupar e
processar execuções em lote.

## Entidades existentes (sem alteração de schema)

- **Execution** (`benchmarks.models.Execution`): fonte das execuções elegíveis;
  nenhum campo novo. O agrupamento em lotes não altera nenhum dado próprio da
  execução.
- **ResponseEvaluation** (`benchmarks.models.ResponseEvaluation`): continua sendo
  criado exatamente um por execução avaliada com sucesso — `execution`, `score`,
  `rationale`, `judge_model`, `raw_response`. Em modo lote, `raw_response` passa a
  conter o corpo completo da resposta do lote (compartilhado entre todas as
  `ResponseEvaluation` daquele lote), não mais um corpo exclusivo de uma única
  execução — mudança de conteúdo, não de schema.

## Estruturas internas novas (não persistidas)

### Item de lote (entrada de `judge_batch`)

Dicionário passado por execução dentro de uma lista, para montar a requisição:

| Campo | Tipo | Descrição |
|---|---|---|
| `execution_id` | `str` | `Execution.id` como string — identificador ecoado na resposta (research.md item 2) |
| `prompt_text` | `str` | Texto do prompt original (`Execution.prompt.text`) |
| `expected_response` | `str` | Gabarito (`Execution.prompt.expected_response`) |
| `generated_response` | `str` | Resposta gerada pelo modelo avaliado (`Execution.generated_response`) |

### Julgamento de lote (saída de `judge_batch`)

`judge_batch()` devolve `dict[str, dict]`, chave = `execution_id`, valor:

| Campo | Tipo | Descrição |
|---|---|---|
| `score` | `float` | Nota do juiz, `[0.0, 1.0]` — mesma validação de hoje |
| `rationale` | `str` | Justificativa curta |
| `raw_response` | `dict` | Corpo bruto da resposta HTTP do lote inteiro (não só do item) |

Somente `execution_id`s com julgamento válido aparecem neste dict (research.md item 3)
— um `execution_id` do lote ausente do dict é tratado pelo chamador como falha
isolada daquela execução, sem informação de causa específica exposta pelo cliente.

### Lote de avaliação (interno a `QualityJudgeService.evaluate_benchmark`)

Fatiamento em memória da lista de execuções que precisam de julgamento (elegíveis,
menos as `kept`), em grupos de até `settings.GEMINI_JUDGE_BATCH_SIZE` execuções
(padrão 10) — não é uma classe/entidade própria, apenas o resultado de um chunking
sequencial da lista já existente. Não sobrevive além da execução de
`evaluate_benchmark()`.

## Configuração nova

- **`GEMINI_JUDGE_BATCH_SIZE`** (`config/settings.py`): inteiro, padrão `10`, lido de
  variável de ambiente — mesmo padrão de `GEMINI_MODEL` (research.md item 4).
