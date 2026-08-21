# Research: Reexecução Limpa de Benchmark

## 1. Onde armazenar "qual é a rodada atual"

**Decision**: Campo `current_run_number` (inteiro, padrão 1) em `BenchmarkConfig`, atualizado só quando `prepare_executions()` cria uma rodada nova — não computado via `Max(run_number)` sobre `Execution` a cada leitura.

**Rationale**: O número de leituras (resultados, matriz, progresso, comparação, avaliação, exportação) é muito maior do que o número de escritas (só quando uma rodada nova começa) — armazenar evita uma agregação `MAX()` extra em toda leitura, e o valor só pode mudar num lugar do código (`prepare_executions()`), então o risco de inconsistência é baixo.

**Alternatives considered**:
- Computar via `Execution.objects.filter(benchmark=benchmark).aggregate(Max("run_number"))` sob demanda — mais simples de implementar (sem campo novo em `BenchmarkConfig`), mas adiciona uma query a mais em cada um dos ~7 pontos de leitura já mapeados, sem necessidade real.

## 2. Quando incrementar `current_run_number`

**Decision**: `prepare_executions()` incrementa `current_run_number` **somente quando `benchmark.executions.exists()` já é verdadeiro** no momento da chamada — ou seja, só numa reexecução genuína, nunca na primeira vez que o benchmark roda.

**Rationale**: `prepare_executions()` já só é chamado por `execute_all()` quando não há nenhuma execução `PENDING` (`if not pending_qs.exists()`) — isso cobre dois casos hoje indistinguíveis no código atual: primeira execução (nenhuma execução existe) e reexecução (rodada anterior terminou, só `COMPLETED`/`FAILED` restam). A checagem `benchmark.executions.exists()` já basta pra diferenciar os dois sem precisar de nenhum estado adicional — na primeira execução ela é falsa (nada pra incrementar), na reexecução é verdadeira.

**Alternatives considered**:
- Sinalizar "reexecução" explicitamente via um parâmetro novo passado de `execute_all()` pra `prepare_executions()` — redundante, a informação já está disponível checando se existem execuções.

## 3. Ponto único de leitura: `BenchmarkConfig.current_run_executions`

**Decision**: Uma `@property` em `BenchmarkConfig` que devolve `self.executions.filter(run_number=self.current_run_number)`. Os 5 serviços afetados trocam `benchmark.executions` por `benchmark.current_run_executions` nos pontos de leitura (nunca nos pontos de escrita/limpeza de `PENDING`, que continuam operando sobre `benchmark.executions` diretamente dentro de `prepare_executions()`/`execute_all()`, já que esses são inerentemente sobre a rodada sendo criada/processada agora).

**Rationale**: Evita duplicar `filter(run_number=...)` em 7+ call sites espalhados por 5 arquivos — centraliza a definição de "rodada atual" num lugar só, testável isoladamente (`test_model.py`). Reduz o risco de esquecer um ponto de leitura (o que já quase aconteceu nesta sessão — `get_progress()` só foi percebido durante o `/speckit-plan`, não durante o `/speckit-specify`).

**Alternatives considered**:
- Um manager/queryset customizado em `Execution` (`Execution.objects.current_run(benchmark)`) — funcionalmente equivalente, mas o conceito de "rodada atual" pertence semanticamente ao benchmark (é ele quem sabe qual é a rodada atual), não à execução — a property em `BenchmarkConfig` é a modelagem mais direta.

## 4. Pontos de leitura de execuções que precisam do filtro (mapeamento completo)

**Decision**: 8 pontos de leitura em 5 arquivos de serviço, todos trocando `benchmark(_a/_b)?.executions` por `.current_run_executions`:

| Arquivo | Método | US afetada |
|---|---|---|
| `benchmark_executor.py` | `get_progress()` | Acompanhamento de progresso (achado durante o plan, FR-006) |
| `benchmark_executor.py` | `generate_results()` | US-20a |
| `comparative_matrix_service.py` | `build_matrix()` | US-20c |
| `quality_judge_service.py` | `_classify()` | US-22 |
| `results_export_service.py` | (montagem da seção de resultados) | US-18/US-19 |
| `benchmark_comparison_service.py` | `_validate()`, `_compare_performance()`, `_execution_ids()` (reaproveitada por comparação de recurso e de qualidade) | US-21 |
| `benchmark_comparison_service.py` | `_model_disk_sizes()` — ponto de leitura **distinto**, não reaproveita `_execution_ids()` (achado F1 do `/speckit-analyze`: estava listado erroneamente como "execution_ids de comparação de qualidade" na primeira versão deste documento) | US-16/US-21 |

**Rationale**: Mapeamento feito lendo o código atual (`grep` por `.executions.` em `benchmarks/services/*.py`) — não é uma lista especulativa, é o inventário real de call sites afetados hoje. `_model_disk_sizes()` foi inicialmente confundida com a comparação de qualidade por usar o mesmo padrão de código (`values_list("id", flat=True)`) sem reaproveitar `_execution_ids()` — o `/speckit-analyze` pegou essa mistura.

**Alternatives considered**: N/A — é um levantamento, não uma decisão de design.

## 5. Pontos que NÃO precisam do filtro

**Decision**: `execute_next()`, `execute_all()` (filtros por `status=PENDING`), e `cancel_benchmark()` (filtro por `status__in=[PENDING, RUNNING]`) **não precisam** ser alterados — execuções de rodadas anteriores nunca estão em `PENDING`/`RUNNING` (encerraram como `COMPLETED`/`FAILED`/`TIMEOUT` antes de uma rodada nova poder começar), então esses filtros por status já isolam a rodada atual como efeito colateral correto, sem precisar do filtro explícito por `run_number`.

**Rationale**: Evita mudança desnecessária em código que já está correto por construção — Princípio VI (não adicionar filtro onde ele não muda o resultado).

**Alternatives considered**: Adicionar o filtro por `run_number` ali também "por consistência" — rejeitado: seria código morto (nunca filtra nada a mais na prática) e aumentaria a superfície de mudança sem benefício.
