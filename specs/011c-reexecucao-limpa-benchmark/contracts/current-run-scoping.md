# Contrato interno: `BenchmarkConfig.current_run_executions`

Não há endpoint HTTP novo nem mudança de formato de resposta em nenhum endpoint
já existente — todos os contratos públicos (`.../resultados/`, `.../progresso/`,
`.../matriz-comparativa/`, `.../comparar/`, `.../avaliar/`, `.../avaliacoes/`,
`.../exportar-resultados/`) continuam retornando exatamente o mesmo formato de
hoje. Este documento descreve o contrato **interno** que muda: de onde cada um
desses endpoints lê suas execuções.

## Antes (comportamento atual)

Cada serviço lê `benchmark.executions` (ou `benchmark_a.executions`/
`benchmark_b.executions`, em comparações) diretamente — todas as execuções já
registradas para aquele benchmark, de qualquer rodada.

## Depois (`BenchmarkConfig.current_run_executions`)

```python
benchmark.current_run_executions  # == benchmark.executions.filter(run_number=benchmark.current_run_number)
```

Todo serviço abaixo passa a ler daqui em vez de `benchmark.executions` direto:

| Serviço | Efeito observável |
|---|---|
| `BenchmarkExecutor.get_progress()` | Progresso (`.../progresso/`) conta só execuções da rodada atual |
| `BenchmarkExecutor.generate_results()` | Resultados (`.../resultados/`, US-20a) agregam só a rodada atual |
| `ComparativeMatrixService.build_matrix()` | Matriz comparativa (`.../matriz-comparativa/`, US-20c) só considera a rodada atual |
| `QualityJudgeService._classify()` | Avaliação de qualidade (`.../avaliar/`, `.../avaliacoes/`, US-22) só classifica/avalia a rodada atual |
| `ResultsExportService` | Exportação (`.../exportar-resultados/`, US-18/19) só exporta a rodada atual |
| `BenchmarkComparisonService` | Comparação (`.../comparar/`, US-21) usa só a rodada atual de cada um dos dois benchmarks |

## Garantia de não-regressão

Para um benchmark que **nunca foi reexecutado** (só tem uma rodada, `run_number
== current_run_number == 1` em todas as execuções), `current_run_executions`
devolve exatamente o mesmo conjunto que `benchmark.executions` devolvia antes —
nenhuma resposta de nenhum endpoint muda pra esse caso, o mais comum hoje.

## O que NÃO muda

- `BenchmarkExecutor.prepare_executions()`, `execute_next()`, `execute_all()`
  (filtros por `status=PENDING`) e `cancel_benchmark()` continuam operando sobre
  `benchmark.executions` diretamente — são pontos de escrita/controle da rodada
  sendo processada agora, não leituras que precisam ser isoladas por rodada
  (research.md item 5).
- Nenhum campo novo aparece em nenhuma resposta de API — `run_number`/
  `current_run_number` são detalhes internos, não expostos nesta versão
  (spec.md Assumptions — navegação por histórico de rodadas é trabalho futuro).
