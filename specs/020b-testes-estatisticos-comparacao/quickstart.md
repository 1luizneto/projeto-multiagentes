# Quickstart: validar a feature

## Pré-requisitos

- Backend com venv já instalado (`Backend/venv`, reaproveitado das features anteriores).
- Branch `020b-testes-estatisticos-comparacao` / `feature-US20a_20b_20c` com a implementação aplicada.

## 1. Rodar a suíte automatizada

```bash
cd Backend
venv\Scripts\python.exe -m pytest tests/benchmarks/test_analytics_io.py tests/benchmarks/test_benchmark_comparison_service.py -v
```

**Esperado**: todos os testes passam, incluindo os novos casos de `mann_whitney_u()` (amostras diferentes → significativo; amostras parecidas → não significativo; amostras idênticas → efeito ~0) e de `_compare_performance()` com `latency_statistical_test` (ver `contracts/latency-statistical-test.md`).

Suíte completa por garantia de regressão:

```bash
venv\Scripts\python.exe -m pytest -q
```

## 2. Validar manualmente via API (opcional)

Com dois benchmarks já executados (execuções `COMPLETED` warm nos dois):

```bash
curl -s "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a={id_a}&benchmark_b={id_b}" | python -m json.tool
```

**Esperado**: `metrics.performance.latency_statistical_test` presente, com `p_value`/`effect_size`/`significant`; `favorable` de `latency_seconds_mean`/`latency_seconds_p95` idêntico ao que já era antes desta feature.

## 3. Conferir que nada mais quebrou

`GET /benchmarks/{id}/resultados/` (US-20a) deve continuar funcionando exatamente como antes — essa rota não foi tocada nesta feature.

## Fora do escopo desta validação

- Não há nada pra testar no `frontend/`.
- Comparação por célula (modelo × perfil × prompt) não é validada aqui — a comparação continua no nível do benchmark inteiro (ver spec.md Assumptions).
