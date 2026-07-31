# Phase 1 Data Model: Tratar Falhas Durante a Execução

Nenhuma entidade nova é criada. Esta feature estende uma entidade já existente (`Execution`) e formaliza um payload de leitura já existente (`get_progress`/`generate_results`). Sem migration de schema — apenas metadado de `choices` em um `CharField` já existente.

## Entidade: `Execution` (`Backend/benchmarks/models/execution.py`)

Nenhum campo novo. Mudança é exclusivamente na semântica de dois campos já existentes:

### `status` (`ExecutionStatus`, `CharField` com `choices`)

| Valor | Já existia? | Uso após esta US |
|---|---|---|
| `PENDING` | Sim | Inalterado |
| `RUNNING` | Sim | Inalterado |
| `COMPLETED` | Sim | Inalterado — inferência real, concluída com sucesso |
| `FAILED` | Sim | Passa a agregar: erro genérico de inferência (já existia), OOM (já existia, motivo com tag `"(OOM)"`), e falha de carregamento de modelo (**novo**, motivo com tag própria — ver abaixo) |
| `CANCELLED` | Sim | Inalterado |
| `TIMEOUT` | Sim, mas nunca atribuído em código | **Passa a ser atribuído**: célula cuja chamada de inferência excedeu 120s (FR-001). Não é reexecutada automaticamente (FR-002). |
| `SKIPPED` | **Novo** | Célula pulada por incompatibilidade (ex.: prompt multimodal em modelo somente-texto marcado como pulável). Substitui o uso anterior de `COMPLETED` + `metrics.skipped=True` para esse caso (FR-005). |

**Migration**: apenas adiciona `SKIPPED` às `choices` do campo — não altera o tipo da coluna (`CharField(max_length=20)`), já comporta o novo valor sem mudança de tamanho.

### `error` (`TextField`, motivo da falha)

Convenção de prefixo/tag textual, consistente com o padrão já em uso para OOM, para as categorias que permanecem sob `status=FAILED`:

| Categoria | Tag/prefixo no `error` | Exemplo |
|---|---|---|
| OOM | `(OOM)` (já existente, usado por `execute_all` via `"(OOM)" in error`) | `"Execução interrompida por limite de memória (OOM) imposto pelo perfil 'edge-2cpu-2gb'."` |
| Falha de carregamento de modelo | `"Falha ao carregar modelo"` (**novo**) | `"Falha ao carregar modelo 'modelo-inexistente:latest' no container restrito: <detalhe da exceção>"` |
| Erro de inferência genérico | (texto livre já existente, sem tag — mantém retry) | `"Falha de inferência após 3 retentativas: <detalhe da exceção>"` |

Timeout **não** usa tag no `error` — é identificado pelo próprio `status=TIMEOUT`. O campo `error` de uma célula com timeout ainda registra uma mensagem legível (ex.: `"Timeout: modelo não respondeu em 120s."`), mas a categorização programática é feita pelo status, não por parsing de texto.

## Contrato de leitura: `get_progress(benchmark)` / `generate_results(benchmark)`

(`Backend/benchmarks/services/benchmark_executor.py` — já expostos via `BenchmarkViewSet`, sem endpoint novo)

Payload atual (antes desta US):

```json
{
  "benchmark_id": "...",
  "status": "RUNNING",
  "percentage": 42.0,
  "total_executions": 24,
  "completed": 10,
  "failed": 0,
  "cancelled": 0,
  "pending": 14
}
```

Payload após esta US — mudança aditiva (chave nova `skipped`; `failed` passa a agregar `FAILED` + `TIMEOUT`):

```json
{
  "benchmark_id": "...",
  "status": "RUNNING",
  "percentage": 50.0,
  "total_executions": 24,
  "completed": 9,
  "skipped": 2,
  "failed": 1,
  "cancelled": 0,
  "pending": 12
}
```

- `completed`: células bem-sucedidas (status `COMPLETED`).
- `skipped`: células puladas por incompatibilidade (status `SKIPPED`) — **nova chave**.
- `failed`: soma de células com status `FAILED` (OOM, falha de carregamento de modelo, erro genérico) e `TIMEOUT` — cobre a categoria "falhada" exigida por FR-006 sem expor a distinção interna de motivo neste resumo agregado (a distinção fica disponível célula a célula, via `error`/`status` de cada `Execution`, conforme FR-004).
- `pending`, `cancelled`, `percentage`, `total_executions`: comportamento inalterado (percentage continua sendo `processed / total`, onde `processed` passa a incluir `skipped` além de `completed + failed + cancelled`).

Nenhum consumidor existente quebra: a única mudança de comportamento observável é que células que hoje nunca ocorrem de fato como `TIMEOUT` (porque o status nunca era atribuído) passam a existir e a contar dentro de `failed`, e uma célula pulada deixa de contar como `completed` para passar a contar como `skipped` — ambas mudanças são o objetivo explícito desta US (FR-005, FR-006), não regressões.
