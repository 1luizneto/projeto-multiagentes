# API Contract: Verificação de Reprodutibilidade

**Base URL**: `/api/v1/benchmarks/`

Endpoint novo em `BenchmarkViewSet`, mesmo padrão de `comparar` (US-21) e `matriz-comparativa` (US-20c) — nenhuma rota manual nova, só o `@action`.

---

## GET /api/v1/benchmarks/benchmarks/{id}/reprodutibilidade/

Compara duas rodadas (`run_number`) do mesmo benchmark. Primeiro valida se as duas compartilham a mesma configuração-base (FR-013 — bloqueante); se compartilharem, reporta se as métricas de latência são estatisticamente equivalentes e sinaliza divergências de ambiente (Docker/Ollama, FR-011 — apenas informativo) entre as duas rodadas.

**Path params**:

| Param | Tipo | Obrigatório | Observação |
|---|---|---|---|
| `id` | UUID | Sim | Id do `BenchmarkConfig` |

**Query params**:

| Param | Tipo | Obrigatório | Observação |
|---|---|---|---|
| `run_a` | int | Não | Default: `benchmark.current_run_number - 1` |
| `run_b` | int | Não | Default: `benchmark.current_run_number` |

**Response 200 OK**:

```json
{
  "benchmark": {"id": "<uuid>", "name": "bench-perfil-2gb"},
  "run_a": 1,
  "run_b": 2,
  "latency_equivalence": {
    "available": true,
    "statistic": 132.0,
    "p_value": 0.42,
    "effect_size": 0.05,
    "significant": false,
    "verdict": "equivalent"
  },
  "environment_diff": {
    "identical": false,
    "differences": [
      {"aspect": "ollama_version", "run_a": "0.6.1", "run_b": "0.6.2"}
    ]
  }
}
```

- `latency_equivalence.verdict` é `"equivalent"` quando `significant` é `false` (mesmo critério de significância de US-20b — ver research.md Decisão 7 e a ressalva estatística documentada nas Assumptions do spec), `"divergent"` quando `significant` é `true`, e `latency_equivalence.available=false` (demais campos `null`) quando alguma das duas rodadas não tem amostra warm suficiente (mesmo gate de US-20b/US-21).
- `environment_diff` segue o mesmo formato de `config_diff` de US-21 (`identical` + lista de `differences`), comparando **apenas** `docker_version`/`ollama_version` das duas rodadas (FR-011 — divergência de ambiente, não bloqueia a resposta). Distinto do gate de configuração-base abaixo (FR-013 — bloqueia antes de chegar aqui). Modelos não entram aqui: o gate já garante que as duas rodadas usaram exatamente os mesmos (`exact_version`).

**Response 400 Bad Request — dois casos distintos, não confundir um com o outro:**

**(a) Rodada indisponível** (validação de API, sem FR numerado dedicado): rodada inexistente, ainda em andamento, sem nenhuma execução concluída, sem snapshot de ambiente (executada antes do RNF-02), `run_a == run_b`, ou parâmetro que não é inteiro positivo:

```json
{ "error": "A rodada 3 não existe para este benchmark, ou ainda não foi concluída." }
```

**(b) Configuração-base divergente entre `run_a` e `run_b`** (FR-013 — modelos, perfis, prompts ou parâmetros de geração/seed diferentes entre as duas rodadas, ex.: o benchmark foi editado entre uma rodada e outra):

```json
{
  "error": "As rodadas 1 e 2 não compartilham a mesma configuração-base — a verificação de reprodutibilidade foi recusada.",
  "config_base_diff": {
    "differences": [
      {"aspect": "generation_parameters.seed", "run_a": 42, "run_b": 7}
    ]
  }
}
```

Este caso é verificado **antes** de qualquer cálculo estatístico (research.md Decisão 7, etapa 1) — quando ocorre, nem `latency_equivalence` nem `environment_diff` chegam a ser computados.

**Response 404 Not Found**: benchmark com o `id` informado não existe (mesmo padrão de `comparar`/US-21).
