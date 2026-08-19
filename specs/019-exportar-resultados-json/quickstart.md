# Quickstart: Validação de Exportar Resultados em JSON

## Pré-requisitos

- Django server ativo (`python manage.py runserver`), sem dependência de Docker/Ollama rodando **para a exportação em si** — ela lê apenas dados já persistidos.
- Um benchmark já criado — idealmente com pelo menos uma execução `COMPLETED` (para exercitar `latency_metrics`/`resource_metrics` preenchidos) e, opcionalmente, uma execução `FAILED`/`TIMEOUT`/`SKIPPED` (para exercitar os blocos `null`).
- Para exercitar `config_source: "snapshot"`: um benchmark que já teve sua config exportada ao menos uma vez (`POST /configuracoes/exportar/`) ou que foi importado de um manifesto (`POST /configuracoes/importar/`).
- Para exercitar `config_source: "live"`: um benchmark criado direto pela API, nunca exportado/importado (sem `snapshot`).

## Cenários de Validação

### 1. Exportar um benchmark totalmente concluído

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/"
```

**Resultado esperado**: JSON com `benchmark`, `config`, `hardware_profiles` e `results` preenchidos — uma entrada em `results` por execução persistida, cada uma com `latency_metrics`/`resource_metrics` preenchidos quando a execução foi `COMPLETED` (FR-001 a FR-005).

---

### 2. Exportar um benchmark com execuções falhas/puladas/timeout

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/"
```

**Resultado esperado**: as entradas de `results` correspondentes a status diferente de `COMPLETED` aparecem com `latency_metrics: null` e `resource_metrics: null` (bloco inteiro nulo, nunca campos zerados) e `error` preenchido quando houver — FR-008.

---

### 3. Exportar um benchmark recém-criado, sem nenhuma execução

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/"
```

**Resultado esperado**: `200 OK`, `results: []` — não é tratado como erro (spec.md, Acceptance Scenario 4).

---

### 4. Exportar um benchmark que já tem snapshot de config persistido

Exportar a config do benchmark primeiro (`POST /configuracoes/exportar/` com esse `benchmark_id`), depois:

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/"
```

**Resultado esperado**: `config_source: "snapshot"`, `config_checksum` preenchido com o checksum do `BenchmarkConfiguration` existente — nenhum snapshot novo é criado (comparar contagem de `BenchmarkConfiguration` antes/depois da chamada).

---

### 5. Exportar um benchmark sem snapshot de config

Um benchmark criado direto pela API, nunca exportado/importado.

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/"
```

**Resultado esperado**: `config_source: "live"`, `config_checksum: null`, `config` reconstruída ao vivo (mesmos valores que `ConfigurationExporter.build_config_dict(benchmark)` produziria) — e nenhum `BenchmarkConfiguration` novo é criado como efeito colateral (research.md, Decisão 2).

---

### 6. Tentar exportar um benchmark inexistente

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/00000000-0000-0000-0000-000000000000/exportar-resultados/"
```

**Resultado esperado**: `404 Not Found` (FR-007).

---

### 7. Validar que o JSON exportado é parseável e completo

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/" | python -m json.tool
```

**Resultado esperado**: parsing sem erro (SC-004); número de entradas em `results` bate exatamente com `Execution.objects.filter(benchmark_id=<id>).count()` (SC-002).

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_results_export_service.py tests/benchmarks/test_api.py -v
```

Cobre, com fixtures de `BenchmarkConfig`/`Execution`/`OllamaMetric`/`ResourceUsageSample` (sem depender de Docker/Ollama real):

- Montagem completa do documento para um benchmark com execuções `COMPLETED` (todas as seções preenchidas).
- `config_source`/`config_checksum` corretos nos dois casos (com e sem `benchmark.snapshot` existente) — e que nenhum `BenchmarkConfiguration` novo é criado em nenhum dos dois casos.
- `hardware_profiles` sempre presente e correto, independente de `config_source`.
- Execuções sem `OllamaMetric`/`ResourceUsageSample` correspondente → blocos `null`, nunca zerados.
- Benchmark sem nenhuma execução → `results: []`, `200 OK`.
- Contrato HTTP do endpoint `GET .../exportar-resultados/`: 200 nos casos acima, 404 para benchmark inexistente.
