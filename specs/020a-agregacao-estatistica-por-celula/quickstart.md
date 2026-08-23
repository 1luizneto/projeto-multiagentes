# Quickstart: validar a feature

## Pré-requisitos

- Backend com dependências instaladas (`Backend/venv`, ver `007-numero-execucoes-impar/quickstart.md` se ainda não tiver o venv criado).
- Branch `020a-agregacao-estatistica-por-celula` / `feature-US20a_20b_20c` com a implementação aplicada.

## 1. Rodar a suíte automatizada

```bash
cd Backend
venv\Scripts\python.exe -m pytest tests/benchmarks/test_analytics_io.py tests/benchmarks/test_executor.py -v
```

**Esperado**: todos os testes passam, incluindo os novos casos de `AnalyticsService.calculate_statistics()` (mediana/IQR) e `AnalyticsService.group_executions_by_cell()`, e os de `generate_results()` com múltiplas células (ver `contracts/resultados-por-celula.md`, tabela de cenários).

Rodar a suíte completa por garantia de regressão (em especial `test_benchmark_comparison_service.py`, que reaproveita `calculate_statistics()`):

```bash
venv\Scripts\python.exe -m pytest -q
```

## 2. Validar manualmente via API (opcional)

Com um benchmark já executado (com pelo menos 2 modelos ou 2 perfis, pra ver a separação por célula de verdade):

```bash
curl -s http://localhost:8000/api/v1/benchmarks/benchmarks/{id}/resultados/ | python -m json.tool
```

**Esperado**: a resposta traz `"cells"` como uma lista, uma entrada por combinação modelo×perfil×prompt, cada uma com `median`/`iqr`/`p95` próprios — nunca um número só misturando modelos/perfis diferentes. `analytics` (topo) não tem mais `latency_seconds`/`throughput_tps`, só as contagens do benchmark inteiro.

## 3. Conferir que nada mais quebrou

`GET /benchmarks/{id}/comparar/?benchmark_a=...&benchmark_b=...` (US-21) deve continuar funcionando exatamente como antes — essa rota não foi tocada nesta feature.

## Fora do escopo desta validação

- Não há nada pra testar no `frontend/` — essa feature não expõe UI nova.
- Reexecução de benchmark com execuções antigas misturadas (gap de backlog, ver spec.md Clarifications) não é validada aqui — comportamento aceito como está.
