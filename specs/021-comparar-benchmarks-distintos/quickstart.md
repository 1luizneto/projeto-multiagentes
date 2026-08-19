# Quickstart: Validação de Comparar Benchmarks Distintos

## Pré-requisitos

- Django server ativo (`python manage.py runserver`), sem dependência de Docker/Ollama rodando **para a comparação em si** — a comparação lê apenas dados já persistidos de execuções passadas.
- Dois benchmarks já executados (ao menos parcialmente, com pelo menos 1 execução `COMPLETED` cada) — ex.: os benchmarks criados durante a validação da US-10/US-13b (`specs/010-iniciar-execucao-benchmark/quickstart.md`, `specs/013b-cold-start-warm-inference/quickstart.md`).
- Para exercitar `metrics.resources` com `available=true`: pelo menos um dos dois benchmarks precisa ter rodado **após** a correção do gap do `ResourceSampler` (`specs/015-metricas-consumo-recursos/spec.md`, "✅ Gap Resolvido", 2026-08-17) — benchmarks executados antes disso não têm amostra real de RAM/CPU.
- Para exercitar `metrics.quality` com `available=true`: pelo menos um prompt do benchmark precisa ter `expected_response` preenchido.

## Cenários de Validação

### 1. Comparar dois benchmarks com configuração diferente

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id_a>&benchmark_b=<id_b>"
```

**Resultado esperado**: `metrics.performance` traz `latency_seconds_mean`/`throughput_tps_mean`/`success_rate`/`sample_size` de cada benchmark lado a lado, cada métrica (exceto `sample_size`) com `favorable` indicando qual dos dois foi melhor. `config_diff.differences` lista os aspectos que de fato divergem entre os dois (ex.: perfil de hardware diferente).

---

### 2. Comparar dois benchmarks com exatamente a mesma configuração

Rodar o mesmo benchmark duas vezes (ou clonar a config sem alterar nada) e comparar os dois resultados.

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id_a>&benchmark_b=<id_b>"
```

**Resultado esperado**: `config_diff.identical=true`, `config_diff.differences=[]`, `config_diff.models.only_a`/`only_b` e `config_diff.hardware_profiles.only_a`/`only_b` vazios (FR-010, SC-003).

---

### 3. Comparar dois benchmarks com consumo de recursos e qualidade disponíveis

Requer benchmarks executados após a correção do `ResourceSampler` e com ao menos um prompt com `expected_response`.

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id_a>&benchmark_b=<id_b>"
```

**Resultado esperado**: `metrics.resources.available=true` com `peak_ram_mb`/`avg_cpu_percent` (e `avg_cpu_freq_mhz`/`avg_temperature_celsius` quando amostrados, US-15b) preenchidos dos dois lados; `metrics.quality.available=true` com `exact_match_rate`/`avg_jaccard_similarity` preenchidos.

---

### 4. Comparar um benchmark sem dado de recurso/qualidade

Um benchmark antigo (pré-correção do `ResourceSampler`) ou sem nenhum prompt com ground-truth.

**Resultado esperado**: `metrics.resources.available=false` (ou `metrics.quality.available=false`) para aquele lado — os campos de métrica vêm `null`, nunca `0`, e sem `favorable` (FR-005a/FR-005b, SC-006).

---

### 5. Tentar comparar um benchmark consigo mesmo

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id>&benchmark_b=<id>"
```

**Resultado esperado**: `400 Bad Request`, `{"error": "Não é possível comparar um benchmark consigo mesmo."}` (FR-002).

---

### 6. Tentar comparar um benchmark sem execuções concluídas

Usar um benchmark recém-criado, ainda `PENDING`, sem nenhuma execução `COMPLETED`.

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id_pendente>&benchmark_b=<id_com_resultado>"
```

**Resultado esperado**: `400 Bad Request`, mensagem indicando qual dos dois benchmarks não tem dados suficientes (FR-004).

---

### 7. Tentar comparar um benchmark inexistente

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id_valido>&benchmark_b=00000000-0000-0000-0000-000000000000"
```

**Resultado esperado**: `404 Not Found`, mensagem indicando qual id não foi encontrado (FR-003).

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_benchmark_comparison_service.py tests/benchmarks/test_api.py -v
```

Cobre, com fixtures de `BenchmarkConfig`/`Execution`/`ResourceUsageSample` (sem depender de Docker/Ollama real):

- Métricas de desempenho lado a lado com `favorable` correto nos dois sentidos (menor latência vence, maior throughput/taxa de sucesso vence).
- Empate numa métrica sinalizado como `"tie"`, nunca elegendo um lado arbitrariamente.
- Consumo de recursos e qualidade com `available=false` quando não há amostra/ground-truth, sem reportar `0` (regressão do achado do `ResourceSampler`, `specs/015-metricas-consumo-recursos/`).
- Diferenças de configuração corretamente detectadas (N, timeout, parâmetros de geração) e corretamente ausentes quando os dois benchmarks são idênticos.
- Modelos/perfis exclusivos de cada lado vs. comuns aos dois.
- Erros: mesmo benchmark nos dois lados (400), benchmark inexistente (404), benchmark sem execução concluída (400) — contrato do endpoint `GET .../comparar/`.
