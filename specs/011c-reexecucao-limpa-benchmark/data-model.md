# Data Model: Reexecução Limpa de Benchmark

## Alterações de schema (com migração)

### `Execution` (`benchmarks/models/execution.py`)

| Campo novo | Tipo | Default | Descrição |
|---|---|---|---|
| `run_number` | `PositiveIntegerField` | `1` | A qual rodada de execução do benchmark esta execução pertence. Execuções já existentes no banco (antes desta feature) recebem `1` via default da migração — viram implicitamente "rodada 1". |

Nenhum outro campo de `Execution` muda. `attempt_number` continua identificando a repetição dentro de uma rodada (1..N); `run_number` identifica a rodada em si — os dois são independentes (uma reexecução recomeça `attempt_number` do 1 pra cada célula, dentro do novo `run_number`).

### `BenchmarkConfig` (`benchmarks/models/benchmark_config.py`)

| Campo novo | Tipo | Default | Descrição |
|---|---|---|---|
| `current_run_number` | `PositiveIntegerField` | `1` | Número da rodada mais recente deste benchmark. Só é incrementado por `BenchmarkExecutor.prepare_executions()`, e só quando já existiam execuções antes da chamada (reexecução genuína — research.md item 2). |

## Propriedade nova (não persistida)

### `BenchmarkConfig.current_run_executions` (`@property`)

```python
@property
def current_run_executions(self):
    return self.executions.filter(run_number=self.current_run_number)
```

Ponto único de leitura usado por todo serviço que precisa das execuções "atuais" de um benchmark (research.md itens 3-4). Não é uma migração nem um campo — é um atalho de queryset, computado a cada acesso a partir dos dois campos acima.

## Relações e invariantes

- `Execution.run_number` sempre é `<= BenchmarkConfig.current_run_number` do benchmark ao qual pertence — nunca existe uma execução com `run_number` maior que a rodada atual registrada (só `prepare_executions()` cria execuções, e sempre com `run_number = current_run_number` já atualizado).
- Execuções de `run_number < current_run_number` (rodadas anteriores) nunca são apagadas ou modificadas por esta feature — permanecem no banco indefinidamente (spec.md Assumptions — sem requisito de expurgo nesta versão).
- `ResponseEvaluation` e `ResourceUsageSample`/`OllamaMetric` associados a execuções de rodadas anteriores também nunca são apagados — `ResponseEvaluation` tem `on_delete=CASCADE` pra `Execution`, então preservar a `Execution` já preserva a avaliação automaticamente; `ResourceUsageSample`/`OllamaMetric` referenciam `Execution` por `execution_id` (string solta, sem FK) — como a `Execution` nunca é apagada, essas referências continuam válidas sem nenhuma ação extra.

## Migração

Uma única migração Django (`makemigrations benchmarks`), adicionando os dois campos acima com os defaults indicados — sem migração de dados customizada (os defaults já resolvem retrocompatibilidade: tudo que existe hoje vira "rodada 1" automaticamente).
