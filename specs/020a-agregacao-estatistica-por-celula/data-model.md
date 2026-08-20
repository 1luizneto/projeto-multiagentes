# Data Model: Agregação Estatística de Repetições por Célula

Nenhuma entidade nova, nenhum campo novo em model. A feature é uma camada de agregação sobre `Execution`, já existente.

## Entrada: `Execution` (`Backend/benchmarks/models/execution.py`) — inalterada

Campos relevantes já existentes, usados como entrada da agregação:

| Campo | Uso na agregação |
|---|---|
| `model_id` | 1/3 da chave de agrupamento da célula |
| `hardware_profile_id` | 2/3 da chave de agrupamento (pode ser `null`, ver research.md item 4) |
| `prompt_id` | 3/3 da chave de agrupamento |
| `status` | só `COMPLETED` entra na agregação (comportamento já existente) |
| `is_cold_start` | só `False` (warm) entra na agregação principal (US-13b, já existente) |
| `response_time` | valor agregado (mediana, IQR, p95, mean, std_dev) |

## Camada nova: agrupamento por célula (`AnalyticsService`)

### `group_executions_by_cell(executions) -> dict[tuple, list[Execution]]`

Agrupa uma lista de `Execution` pela chave `(model_id, hardware_profile_id, prompt_id)`. Não filtra por status/cold-start — isso continua sendo responsabilidade de `calculate_statistics()`, chamado depois, por grupo.

### `calculate_statistics(executions) -> dict` — estendido

Mesma assinatura e mesmo filtro de entrada (COMPLETED + warm) já existentes. Novos campos no dict de latência retornado:

| Campo | Novo? | Descrição |
|---|---|---|
| `median` | **novo** | Mediana da latência (segundos) da amostra warm da célula |
| `iqr` | **novo** | `Q3 - Q1` da amostra warm |
| `q1`, `q3` | **novo** | Quartis usados pra compor o IQR (expostos separadamente por transparência) |
| `p95` | já existia | Inalterado |
| `mean`, `std_dev`, `min`, `max`, `confidence_interval_95` | já existiam | Mantidos, agora marcados como secundários na estrutura da resposta (ver contrato) |

## Saída: resposta de `GET /benchmarks/{id}/resultados/` — contrato estendido

Ver `contracts/resultados-por-celula.md` para o formato completo. Resumo da mudança estrutural:

- **Antes**: `{ benchmark_name, status, progress, analytics: { sample_size, ..., latency_seconds: {...} } }` — `latency_seconds` misturava todas as execuções do benchmark.
- **Depois**: `{ benchmark_name, status, progress, analytics: { sample_size, successful_executions, success_rate }, cells: [ { model_id, model_name, hardware_profile_id, hardware_profile_name, prompt_id, prompt_label, latency_seconds: { median, iqr, q1, q3, p95, secondary: { mean, std_dev, min, max, confidence_interval_95 } }, warm_sample_size, cold_start_count, has_sufficient_warm_samples }, ... ] }`
